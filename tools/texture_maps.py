"""Derive subtle Bump, Roughness, and seamless-blended maps from hand-painted Albedo images."""

from __future__ import annotations

import argparse
import importlib.util
import os
import sys
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter


@dataclass(frozen=True)
class DerivedTexturePaths:
    """Paths produced by `derive_texture_set`."""

    albedo_path: Path
    bump_path: Path
    roughness_path: Path
    seamless_albedo_path: Path | None = None
    normal_path: Path | None = None
    alpha_path: Path | None = None
    calibrated_albedo_path: Path | None = None


def _to_luminance(image: Image.Image) -> np.ndarray:
    rgb = np.asarray(image.convert("RGB"), dtype=np.float32)
    return 0.299 * rgb[..., 0] + 0.587 * rgb[..., 1] + 0.114 * rgb[..., 2]


def derive_bump_map(
    albedo: Image.Image,
    *,
    strength: float = 1.0,
    blur_radius: float = 1.0,
) -> Image.Image:
    """Derive a grayscale Bump map centered at mid-gray (128) from painterly Albedo."""
    if strength < 0.0:
        raise ValueError("`strength` must be >= 0.0")
    if blur_radius < 0.0:
        raise ValueError("`blur_radius` must be >= 0.0")

    base_img = albedo.convert("RGB")
    if blur_radius > 0.0:
        base_img = base_img.filter(ImageFilter.GaussianBlur(radius=blur_radius))

    lum = _to_luminance(base_img)
    centered = 128.0 + (lum - float(np.mean(lum))) * strength
    clamped = np.clip(centered, 0.0, 255.0).astype(np.uint8)
    return Image.fromarray(clamped, mode="L")


def derive_roughness_map(
    albedo: Image.Image,
    *,
    min_roughness: float = 0.45,
    max_roughness: float = 0.88,
    invert_luminance: bool = True,
) -> Image.Image:
    """Derive a stylized Roughness map bounded within `[min_roughness, max_roughness]`."""
    if not (0.0 <= min_roughness <= max_roughness <= 1.0):
        raise ValueError(
            "Roughness bounds must satisfy 0.0 <= min_roughness <= max_roughness <= 1.0"
        )

    lum = _to_luminance(albedo)
    lum_min = float(np.min(lum))
    lum_max = float(np.max(lum))
    if lum_max - lum_min < 1e-5:
        norm = np.full_like(lum, 0.5, dtype=np.float32)
    else:
        norm = (lum - lum_min) / (lum_max - lum_min)

    if invert_luminance:
        norm = 1.0 - norm

    rough = min_roughness + norm * (max_roughness - min_roughness)
    gray = np.clip(rough * 255.0, 0.0, 255.0).astype(np.uint8)
    return Image.fromarray(gray, mode="L")


def _sobel_xy(lum: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    padded = np.pad(lum, pad_width=1, mode="wrap")
    gx = (
        -padded[:-2, :-2]
        + padded[:-2, 2:]
        - 2.0 * padded[1:-1, :-2]
        + 2.0 * padded[1:-1, 2:]
        - padded[2:, :-2]
        + padded[2:, 2:]
    ) * 0.25
    gy = (
        -padded[:-2, :-2]
        - 2.0 * padded[:-2, 1:-1]
        - padded[:-2, 2:]
        + padded[2:, :-2]
        + 2.0 * padded[2:, 1:-1]
        + padded[2:, 2:]
    ) * 0.25
    return gx, gy


def _gradients_to_normal_image(
    gx: np.ndarray,
    gy: np.ndarray,
    *,
    strength: float,
    invert_y: bool,
) -> Image.Image:
    nx = -gx * strength
    # Image row index increases downward (-V), so dH/dV = -gy and OpenGL +Y (up) normal is +gy.
    ny = (-gy if invert_y else gy) * strength
    nz = np.ones_like(nx, dtype=np.float32)

    norm_len = np.sqrt(nx * nx + ny * ny + nz * nz)
    nx /= norm_len
    ny /= norm_len
    nz /= norm_len

    rgb = np.stack([nx * 0.5 + 0.5, ny * 0.5 + 0.5, nz * 0.5 + 0.5], axis=-1)
    out = np.clip(np.round(rgb * 255.0), 0.0, 255.0).astype(np.uint8)
    return Image.fromarray(out, mode="RGB")


class NormalEstimator(ABC):
    """Pluggable interface for estimating tangent-space normals from Albedo images."""

    name: str = "base"

    @abstractmethod
    def estimate(
        self,
        albedo: Image.Image,
        *,
        strength: float = 2.0,
        blur_radius: float = 0.5,
        invert_y: bool = False,
    ) -> Image.Image:
        """Estimate a tangent-space normal map from `albedo`."""


class SobelNormalEstimator(NormalEstimator):
    """Single-scale 3x3 Sobel normal estimator (fast v2 baseline)."""

    name = "sobel"

    def estimate(
        self,
        albedo: Image.Image,
        *,
        strength: float = 2.0,
        blur_radius: float = 0.5,
        invert_y: bool = False,
    ) -> Image.Image:
        base_img = albedo.convert("RGB")
        if blur_radius > 0.0:
            base_img = base_img.filter(ImageFilter.GaussianBlur(radius=blur_radius))
        lum = _to_luminance(base_img) / 255.0
        gx, gy = _sobel_xy(lum)
        return _gradients_to_normal_image(gx, gy, strength=strength, invert_y=invert_y)


class MultiScaleGradientNormalEstimator(NormalEstimator):
    """Zero-drift 3-scale Gaussian pyramid gradient solver (captures micro grain + macro relief)."""

    name = "multiscale"

    def __init__(
        self,
        sigmas: tuple[float, float, float] = (0.0, 1.5, 4.0),
        weights: tuple[float, float, float] = (0.55, 0.30, 0.15),
    ) -> None:
        self.sigmas = sigmas
        self.weights = weights

    def estimate(
        self,
        albedo: Image.Image,
        *,
        strength: float = 2.0,
        blur_radius: float = 0.5,
        invert_y: bool = False,
    ) -> Image.Image:
        base_img = albedo.convert("RGB")
        if blur_radius > 0.0:
            base_img = base_img.filter(ImageFilter.GaussianBlur(radius=blur_radius))
            # Respect pure linear/flat inputs at blur_radius=0 while keeping multi-band relief
        gx_acc = np.zeros((base_img.height, base_img.width), dtype=np.float32)
        gy_acc = np.zeros_like(gx_acc)

        total_w = 0.0
        for sigma, weight in zip(self.sigmas, self.weights, strict=True):
            eff_sigma = float(sigma) if blur_radius > 0.0 else 0.0
            band_img = (
                base_img.filter(ImageFilter.GaussianBlur(radius=eff_sigma))
                if eff_sigma > 0.0
                else base_img
            )
            lum = _to_luminance(band_img) / 255.0
            gx, gy = _sobel_xy(lum)
            gx_acc += gx * float(weight)
            gy_acc += gy * float(weight)
            total_w += float(weight)

        if total_w > 1e-6:
            gx_acc /= total_w
            gy_acc /= total_w
        return _gradients_to_normal_image(gx_acc, gy_acc, strength=strength, invert_y=invert_y)


class DeepBumpOnnxNormalEstimator(NormalEstimator):
    """Optional DeepBump ONNX backend (<1GB VRAM, Apache/MIT weights) with graceful fallback."""

    name = "deepbump"

    def __init__(self, model_path: Path | None = None, *, fallback: bool = True) -> None:
        env_path = os.getenv("DEEPBUMP_MODEL_PATH", "").strip()
        self.model_path = model_path or (Path(env_path) if env_path else None)
        self.fallback = fallback
        self._fallback_estimator = MultiScaleGradientNormalEstimator()

    def is_available(self) -> bool:
        return (
            importlib.util.find_spec("onnxruntime") is not None
            and self.model_path is not None
            and self.model_path.is_file()
        )

    def estimate(
        self,
        albedo: Image.Image,
        *,
        strength: float = 2.0,
        blur_radius: float = 0.5,
        invert_y: bool = False,
    ) -> Image.Image:
        if not self.is_available():
            if self.fallback:
                return self._fallback_estimator.estimate(
                    albedo, strength=strength, blur_radius=blur_radius, invert_y=invert_y
                )
            raise RuntimeError(
                "DeepBump ONNX backend unavailable: install `onnxruntime` and set "
                "`DEEPBUMP_MODEL_PATH` to a valid DeepBump `.onnx` model file."
            )

        import onnxruntime as ort  # type: ignore[import-not-found]

        lum = _to_luminance(albedo) / 255.0
        inp = lum[None, None, :, :].astype(np.float32)
        session = ort.InferenceSession(str(self.model_path), providers=["CPUExecutionProvider"])
        input_name = session.get_inputs()[0].name
        pred = session.run(None, {input_name: inp})[0]
        arr = np.squeeze(pred)
        if arr.ndim == 3 and arr.shape[0] in {3, 4}:
            arr = np.transpose(arr[:3], (1, 2, 0))
        elif arr.ndim == 2:
            gx, gy = _sobel_xy(arr.astype(np.float32))
            return _gradients_to_normal_image(gx, gy, strength=strength, invert_y=invert_y)

        norm = arr.astype(np.float32)
        if float(np.min(norm)) < 0.0:
            norm = norm * 0.5 + 0.5
        if invert_y:
            norm[..., 1] = 1.0 - norm[..., 1]
        out = np.clip(np.round(norm * 255.0), 0.0, 255.0).astype(np.uint8)
        return Image.fromarray(out, mode="RGB")


def get_normal_estimator(
    name: str = "multiscale",
    *,
    model_path: Path | None = None,
    fallback: bool = True,
) -> NormalEstimator:
    """Resolve a registered `NormalEstimator` backend (`multiscale`, `sobel`, `deepbump`)."""
    key = name.strip().lower()
    if key == "sobel":
        return SobelNormalEstimator()
    if key == "multiscale":
        return MultiScaleGradientNormalEstimator()
    if key == "deepbump":
        return DeepBumpOnnxNormalEstimator(model_path=model_path, fallback=fallback)
    raise ValueError(
        f"Unknown normal estimator `{name}`; expected `multiscale`, `sobel`, or `deepbump`."
    )


def derive_normal_map(
    albedo: Image.Image,
    *,
    strength: float = 2.0,
    blur_radius: float = 0.5,
    invert_y: bool = False,
    estimator: str = "multiscale",
    model_path: Path | None = None,
    fallback: bool = True,
) -> Image.Image:
    """Derive a tangent-space OpenGL/DirectX Normal Map via the selected `NormalEstimator`."""
    if strength < 0.0:
        raise ValueError("`strength` must be >= 0.0")
    if blur_radius < 0.0:
        raise ValueError("`blur_radius` must be >= 0.0")
    backend = get_normal_estimator(estimator, model_path=model_path, fallback=fallback)
    return backend.estimate(albedo, strength=strength, blur_radius=blur_radius, invert_y=invert_y)


def extract_alpha_cutout(
    image: Image.Image,
    *,
    bg_threshold: float = 240.0,
    feather: float = 12.0,
    erode_px: int = 0,
) -> Image.Image:
    """Extract a clean grayscale alpha cutout mask (`L`) from a white-background image."""
    if not (0.0 <= bg_threshold <= 255.0):
        raise ValueError("`bg_threshold` must be in [0.0, 255.0]")
    if feather < 0.0:
        raise ValueError("`feather` must be >= 0.0")
    if erode_px < 0:
        raise ValueError("`erode_px` must be >= 0")

    rgb = np.asarray(image.convert("RGB"), dtype=np.float32)
    min_channel = np.min(rgb, axis=-1)

    if feather <= 1e-5:
        alpha = np.where(min_channel >= bg_threshold, 0.0, 255.0)
    else:
        low = bg_threshold - feather
        alpha = np.clip((bg_threshold - min_channel) / feather, 0.0, 1.0) * 255.0
        alpha = np.where(min_channel <= low, 255.0, alpha)
        alpha = np.where(min_channel >= bg_threshold, 0.0, alpha)

    mask_img = Image.fromarray(np.clip(np.round(alpha), 0.0, 255.0).astype(np.uint8), mode="L")
    if erode_px > 0:
        mask_img = mask_img.filter(ImageFilter.MinFilter(size=2 * erode_px + 1))
    return mask_img


def _seam_blend_axis(arr: np.ndarray, axis: int, border_px: int) -> np.ndarray:
    """Shift half-period along `axis` and blend across the center seam with a cosine ramp."""
    length = arr.shape[axis]
    half = length // 2
    shifted = np.roll(arr, shift=half, axis=axis)

    band = max(2, min(border_px, half))
    # Weight = 1.0 near the center seam (where shifted is seamless) and 0.0 at edges
    # to restore original wrap continuity after rolling back.
    coords = np.arange(length, dtype=np.float32)
    dist_from_center = np.abs(coords - float(half))
    mask_1d = np.where(
        dist_from_center < float(band),
        0.5 * (1.0 + np.cos(np.pi * dist_from_center / float(band))),
        0.0,
    ).astype(np.float32)

    mask = mask_1d[None, :, None] if axis == 1 else mask_1d[:, None, None]

    # Blend shifted image across the seam with mirrored shifted image to equalize edge transitions
    mirrored = np.flip(shifted, axis=axis)
    blended_shifted = shifted * (1.0 - 0.5 * mask) + mirrored * (0.5 * mask)
    return np.roll(blended_shifted, shift=-half, axis=axis)


def make_seamless_blend(image: Image.Image, *, border_ratio: float = 0.12) -> Image.Image:
    """Smoothly equalize opposite edges on both axes to eliminate visible tiling seams."""
    if not (0.01 <= border_ratio <= 0.45):
        raise ValueError("`border_ratio` must be between 0.01 and 0.45")

    rgb = np.asarray(image.convert("RGB"), dtype=np.float32)
    height, width = rgb.shape[:2]

    arr = _seam_blend_axis(rgb, axis=1, border_px=max(2, int(width * border_ratio)))
    arr = _seam_blend_axis(arr, axis=0, border_px=max(2, int(height * border_ratio)))

    out = np.clip(arr, 0.0, 255.0).astype(np.uint8)
    return Image.fromarray(out, mode="RGB")


def roll_tile_half(image: Image.Image) -> Image.Image:
    """Shift a tileable texture by `(width // 2, height // 2)` so seams sit in the center `+`."""
    arr = np.asarray(image.convert("RGB"))
    h, w = arr.shape[:2]
    shifted = np.roll(arr, shift=(h // 2, w // 2), axis=(0, 1))
    return Image.fromarray(shifted, mode="RGB")


def unroll_tile_half(image: Image.Image) -> Image.Image:
    """Inverse of `roll_tile_half`, restoring corners after center-cross inpainting."""
    arr = np.asarray(image.convert("RGB"))
    h, w = arr.shape[:2]
    restored = np.roll(arr, shift=(-(h // 2), -(w // 2)), axis=(0, 1))
    return Image.fromarray(restored, mode="RGB")


def generate_cross_seamless_mask(
    width: int,
    height: int,
    *,
    band_ratio: float = 0.16,
    feather_px: int = 8,
) -> Image.Image:
    """Create an RGBA mask for OpenAI `images.edit(mask=...)` covering the centered `+` seam.

    Pixels inside the editable center cross have `alpha=0` (transparent for inpainting); outer
    quarters have `alpha=255` (preserved).
    """
    if width < 8 or height < 8:
        raise ValueError("`width` and `height` must be >= 8.")
    if not (0.04 <= band_ratio <= 0.45):
        raise ValueError("`band_ratio` must be in [0.04, 0.45].")

    half_band_x = max(2, int(round(width * band_ratio * 0.5)))
    half_band_y = max(2, int(round(height * band_ratio * 0.5)))
    cx, cy = width // 2, height // 2

    alpha = np.full((height, width), 255, dtype=np.uint8)
    alpha[:, max(0, cx - half_band_x) : min(width, cx + half_band_x)] = 0
    alpha[max(0, cy - half_band_y) : min(height, cy + half_band_y), :] = 0

    alpha_img = Image.fromarray(alpha, mode="L")
    if feather_px > 0:
        alpha_img = alpha_img.filter(ImageFilter.GaussianBlur(radius=float(feather_px)))

    rgba = Image.new("RGBA", (width, height), (0, 0, 0, 255))
    rgba.putalpha(alpha_img)
    return rgba


def calibrate_pbr_albedo(
    image: Image.Image,
    *,
    min_srgb: int = 30,
    max_srgb: int = 240,
    deshadow_strength: float = 0.0,
) -> tuple[Image.Image, dict[str, float]]:
    """Calibrate Albedo luminance into physical PBR bounds (`sRGB 30..240`) without desaturating."""
    if not (0 <= min_srgb < max_srgb <= 255):
        raise ValueError("`min_srgb` and `max_srgb` must satisfy 0 <= min_srgb < max_srgb <= 255")
    if not (0.0 <= deshadow_strength <= 1.0):
        raise ValueError("`deshadow_strength` must be in [0.0, 1.0]")

    base_img = image.convert("RGB")
    rgb = np.asarray(base_img, dtype=np.float32)
    lum = _to_luminance(base_img)

    orig_min = float(np.min(rgb))
    orig_max = float(np.max(rgb))
    pct_crushed = float(np.mean(lum < float(min_srgb)) * 100.0)
    pct_blown = float(np.mean(lum > float(max_srgb)) * 100.0)

    working = rgb.copy()
    if deshadow_strength > 0.0:
        blur_r = max(4.0, max(base_img.size) * 0.08)
        local_lum = _to_luminance(base_img.filter(ImageFilter.GaussianBlur(radius=blur_r)))
        global_mean = float(np.mean(lum))
        gain = (global_mean + 1e-3) / (local_lum + 1e-3)
        gain = np.clip(gain, 0.65, 1.5)
        blended_gain = 1.0 + deshadow_strength * (gain - 1.0)
        working = np.clip(working * blended_gain[..., None], 0.0, 255.0)

    # Luminance-preserving compression: only rescale pixels whose perceived luminance
    # violates [min_srgb, max_srgb], keeping saturated low-channel hues intact.
    work_lum = 0.299 * working[..., 0] + 0.587 * working[..., 1] + 0.114 * working[..., 2]
    low_mask = work_lum < float(min_srgb)
    high_mask = work_lum > float(max_srgb)

    if np.any(low_mask):
        near_black = low_mask & (work_lum < 1.0)
        tinted_dark = low_mask & (~near_black)
        working[near_black] = float(min_srgb)
        if np.any(tinted_dark):
            scale_up = float(min_srgb) / np.maximum(work_lum[tinted_dark], 1.0)
            working[tinted_dark] = np.clip(
                working[tinted_dark] * scale_up[..., None], 0.0, float(max_srgb)
            )

    if np.any(high_mask):
        scale_dn = float(max_srgb) / np.maximum(work_lum[high_mask], 1.0)
        working[high_mask] = np.clip(working[high_mask] * scale_dn[..., None], 0.0, 255.0)

    out_u8 = np.clip(np.round(working), 0.0, 255.0).astype(np.uint8)
    out_lum = 0.299 * out_u8[..., 0] + 0.587 * out_u8[..., 1] + 0.114 * out_u8[..., 2]
    cal_img = Image.fromarray(out_u8, mode="RGB")
    stats = {
        "orig_min": round(orig_min, 2),
        "orig_max": round(orig_max, 2),
        "pct_crushed_black": round(pct_crushed, 3),
        "pct_blown_white": round(pct_blown, 3),
        "calibrated_min": float(np.min(out_u8)),
        "calibrated_max": float(np.max(out_u8)),
        "calibrated_lum_min": round(float(np.min(out_lum)), 2),
        "calibrated_lum_max": round(float(np.max(out_lum)), 2),
    }
    return cal_img, stats


def _base_stem(albedo_path: Path) -> str:
    stem = albedo_path.stem
    if stem.endswith("_albedo"):
        return stem[: -len("_albedo")]
    return stem


def derive_texture_set(
    albedo_path: Path,
    out_dir: Path,
    *,
    bump_strength: float = 1.0,
    blur_radius: float = 1.0,
    min_roughness: float = 0.45,
    max_roughness: float = 0.88,
    make_seamless: bool = False,
    derive_normal: bool = False,
    normal_strength: float = 2.0,
    normal_estimator: str = "multiscale",
    deepbump_model: Path | None = None,
    derive_alpha_cutout: bool = False,
    alpha_bg_threshold: float = 240.0,
    alpha_feather: float = 12.0,
    alpha_erode_px: int = 0,
    calibrate_albedo: bool = False,
    albedo_min_srgb: int = 30,
    albedo_max_srgb: int = 240,
) -> DerivedTexturePaths:
    """Derive Bump, Roughness, and optional calibrated/seamless/Normal/Alpha files."""
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = _base_stem(albedo_path)

    with Image.open(albedo_path) as img:
        source_img = img.convert("RGB")

    calibrated_path: Path | None = None
    working_img = source_img
    if calibrate_albedo:
        working_img, _ = calibrate_pbr_albedo(
            source_img,
            min_srgb=albedo_min_srgb,
            max_srgb=albedo_max_srgb,
        )
        calibrated_path = out_dir / f"{stem}_albedo_calibrated.png"
        working_img.save(calibrated_path, format="PNG")

    seamless_path: Path | None = None
    if make_seamless:
        working_img = make_seamless_blend(working_img)
        seamless_path = out_dir / f"{stem}_albedo_seamless.png"
        working_img.save(seamless_path, format="PNG")

    bump_img = derive_bump_map(working_img, strength=bump_strength, blur_radius=blur_radius)
    rough_img = derive_roughness_map(
        working_img,
        min_roughness=min_roughness,
        max_roughness=max_roughness,
    )

    bump_path = out_dir / f"{stem}_bump.png"
    roughness_path = out_dir / f"{stem}_roughness.png"
    bump_img.save(bump_path, format="PNG")
    rough_img.save(roughness_path, format="PNG")

    normal_path: Path | None = None
    if derive_normal:
        normal_img = derive_normal_map(
            working_img,
            strength=normal_strength,
            blur_radius=min(blur_radius, 0.5),
            estimator=normal_estimator,
            model_path=deepbump_model,
        )
        normal_path = out_dir / f"{stem}_normal.png"
        normal_img.save(normal_path, format="PNG")

    alpha_path: Path | None = None
    if derive_alpha_cutout:
        alpha_img = extract_alpha_cutout(
            source_img,
            bg_threshold=alpha_bg_threshold,
            feather=alpha_feather,
            erode_px=alpha_erode_px,
        )
        alpha_path = out_dir / f"{stem}_alpha.png"
        alpha_img.save(alpha_path, format="PNG")

    return DerivedTexturePaths(
        albedo_path=albedo_path,
        bump_path=bump_path,
        roughness_path=roughness_path,
        seamless_albedo_path=seamless_path,
        normal_path=normal_path,
        alpha_path=alpha_path,
        calibrated_albedo_path=calibrated_path,
    )


def ensure_transparent_decal(
    image: Image.Image,
    *,
    mode: str = "stain",
    bg_threshold: float = 242.0,
    edge_fade_ratio: float = 0.06,
) -> Image.Image:
    """Convert white-background proxy-flattened decals into clean feathered RGBA PNGs."""
    rgba = image.convert("RGBA")
    arr = np.asarray(rgba, dtype=np.float32)
    if float(np.min(arr[..., 3])) < 120.0:
        return rgba

    style = mode.strip().lower()
    if style == "cutout":
        a_img = extract_alpha_cutout(rgba.convert("RGB"), bg_threshold=bg_threshold, feather=10.0)
        alpha = np.asarray(a_img, dtype=np.float32)
    elif style == "stain":
        luma = 0.299 * arr[..., 0] + 0.587 * arr[..., 1] + 0.114 * arr[..., 2]
        alpha = np.clip((bg_threshold - luma) / 115.0, 0.0, 1.0) * 255.0
    else:
        raise ValueError("`mode` must be `'stain'` or `'cutout'`.")

    if edge_fade_ratio > 0.0:
        h, w = alpha.shape
        yy, xx = np.mgrid[0:h, 0:w]
        fade_w = max(1.0, float(edge_fade_ratio) * w)
        fade_h = max(1.0, float(edge_fade_ratio) * h)
        ex = np.minimum(xx, w - 1 - xx) / fade_w
        ey = np.minimum(yy, h - 1 - yy) / fade_h
        alpha = alpha * np.clip(np.minimum(ex, ey), 0.0, 1.0)

    out = arr.copy()
    out[..., 3] = np.clip(alpha, 0.0, 255.0)
    return Image.fromarray(out.astype(np.uint8), mode="RGBA")


def ensure_alpha_gobo(
    image: Image.Image,
    *,
    white_threshold: float = 235.0,
) -> Image.Image:
    """Convert a black-leaves-on-white silhouette into opaque-shadow RGBA gobo (`Alpha=255`)."""
    rgba = image.convert("RGBA")
    arr = np.asarray(rgba, dtype=np.float32)
    if float(np.min(arr[..., 3])) < 120.0:
        return rgba
    luma = 0.299 * arr[..., 0] + 0.587 * arr[..., 1] + 0.114 * arr[..., 2]
    alpha = np.clip((white_threshold - luma) / 170.0, 0.0, 1.0) * 255.0
    out = arr.copy()
    out[..., :3] = 15.0
    out[..., 3] = alpha
    return Image.fromarray(out.astype(np.uint8), mode="RGBA")


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m tools.texture_maps",
        description=(
            "Derive Bump, Roughness, Normal, Alpha cutout, and seamless PNGs from Albedo maps."
        ),
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_derive = sub.add_parser(
        "derive", help="Derive Bump/Roughness/Normal/Alpha maps from albedo PNG."
    )
    p_derive.add_argument("albedo", type=Path, help="Input albedo image path.")
    p_derive.add_argument("--out-dir", type=Path, required=True, help="Output directory.")
    p_derive.add_argument("--bump-strength", type=float, default=1.0)
    p_derive.add_argument("--blur-radius", type=float, default=1.0)
    p_derive.add_argument("--min-roughness", type=float, default=0.45)
    p_derive.add_argument("--max-roughness", type=float, default=0.88)
    p_derive.add_argument("--make-seamless", action="store_true")
    p_derive.add_argument("--normal", action="store_true", help="Derive tangent-space normal map.")
    p_derive.add_argument("--normal-strength", type=float, default=2.0)
    p_derive.add_argument(
        "--normal-estimator",
        choices=("multiscale", "sobel", "deepbump"),
        default="multiscale",
        help="Normal map estimation backend.",
    )
    p_derive.add_argument(
        "--deepbump-model",
        type=Path,
        default=None,
        help="Optional DeepBump ONNX model path (used when `--normal-estimator deepbump`).",
    )
    p_derive.add_argument(
        "--alpha-cutout",
        action="store_true",
        help="Extract white-background grayscale alpha cutout mask.",
    )
    p_derive.add_argument("--alpha-threshold", type=float, default=240.0)
    p_derive.add_argument("--alpha-feather", type=float, default=12.0)
    p_derive.add_argument("--alpha-erode-px", type=int, default=0)
    p_derive.add_argument(
        "--calibrate-albedo",
        action="store_true",
        help="Clamp albedo into physical PBR luminance bounds (sRGB 30..240).",
    )
    p_derive.add_argument("--albedo-min-srgb", type=int, default=30)
    p_derive.add_argument("--albedo-max-srgb", type=int, default=240)

    p_decal = sub.add_parser(
        "prep-decal", help="Convert white-background opaque decal into feathered RGBA PNG."
    )
    p_decal.add_argument("input", type=Path)
    p_decal.add_argument("output", type=Path)
    p_decal.add_argument("--mode", choices=("stain", "cutout"), default="stain")
    p_decal.add_argument("--bg-threshold", type=float, default=242.0)

    p_gobo = sub.add_parser(
        "prep-gobo", help="Convert black-on-white gobo silhouette into alpha shadow card PNG."
    )
    p_gobo.add_argument("input", type=Path)
    p_gobo.add_argument("output", type=Path)
    p_gobo.add_argument("--white-threshold", type=float, default=235.0)
    return parser


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint for texture derivation."""
    parser = _build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "prep-decal":
            with Image.open(args.input) as im:
                out_im = ensure_transparent_decal(
                    im, mode=args.mode, bg_threshold=args.bg_threshold
                )
            args.output.parent.mkdir(parents=True, exist_ok=True)
            out_im.save(args.output, format="PNG")
            print(f"[OK] Decal RGBA saved -> {args.output}")
            return 0
        if args.command == "prep-gobo":
            with Image.open(args.input) as im:
                out_im = ensure_alpha_gobo(im, white_threshold=args.white_threshold)
            args.output.parent.mkdir(parents=True, exist_ok=True)
            out_im.save(args.output, format="PNG")
            print(f"[OK] Gobo RGBA saved -> {args.output}")
            return 0
        paths = derive_texture_set(
            args.albedo,
            args.out_dir,
            bump_strength=args.bump_strength,
            blur_radius=args.blur_radius,
            min_roughness=args.min_roughness,
            max_roughness=args.max_roughness,
            make_seamless=args.make_seamless,
            derive_normal=args.normal,
            normal_strength=args.normal_strength,
            normal_estimator=args.normal_estimator,
            deepbump_model=args.deepbump_model,
            derive_alpha_cutout=args.alpha_cutout,
            alpha_bg_threshold=args.alpha_threshold,
            alpha_feather=args.alpha_feather,
            alpha_erode_px=args.alpha_erode_px,
            calibrate_albedo=args.calibrate_albedo,
            albedo_min_srgb=args.albedo_min_srgb,
            albedo_max_srgb=args.albedo_max_srgb,
        )
    except Exception as exc:  # noqa: BLE001
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 1

    print(f"[OK] Bump: {paths.bump_path}")
    print(f"[OK] Roughness: {paths.roughness_path}")
    if paths.calibrated_albedo_path is not None:
        print(f"[OK] Calibrated Albedo: {paths.calibrated_albedo_path}")
    if paths.seamless_albedo_path is not None:
        print(f"[OK] Seamless Albedo: {paths.seamless_albedo_path}")
    if paths.normal_path is not None:
        print(f"[OK] Normal: {paths.normal_path}")
    if paths.alpha_path is not None:
        print(f"[OK] Alpha Cutout: {paths.alpha_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
