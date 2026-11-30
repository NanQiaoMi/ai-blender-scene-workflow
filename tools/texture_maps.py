"""Derive subtle Bump, Roughness, and seamless-blended maps from hand-painted Albedo images."""

from __future__ import annotations

import argparse
import sys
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


def derive_normal_map(
    albedo: Image.Image,
    *,
    strength: float = 2.0,
    blur_radius: float = 0.5,
    invert_y: bool = False,
) -> Image.Image:
    """Derive a tangent-space OpenGL Normal Map (RGB) via 3x3 Sobel gradients."""
    if strength < 0.0:
        raise ValueError("`strength` must be >= 0.0")
    if blur_radius < 0.0:
        raise ValueError("`blur_radius` must be >= 0.0")

    base_img = albedo.convert("RGB")
    if blur_radius > 0.0:
        base_img = base_img.filter(ImageFilter.GaussianBlur(radius=blur_radius))

    lum = _to_luminance(base_img) / 255.0
    padded = np.pad(lum, pad_width=1, mode="wrap")

    # 3x3 Sobel horizontal (gx) and vertical (gy) derivatives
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
    derive_alpha_cutout: bool = False,
    alpha_bg_threshold: float = 240.0,
    alpha_feather: float = 12.0,
    alpha_erode_px: int = 0,
) -> DerivedTexturePaths:
    """Derive Bump, Roughness, and optional seamless/Normal/Alpha files from an input texture."""
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = _base_stem(albedo_path)

    with Image.open(albedo_path) as img:
        source_img = img.convert("RGB")

    seamless_path: Path | None = None
    working_img = source_img
    if make_seamless:
        working_img = make_seamless_blend(source_img)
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
    )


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
    p_derive.add_argument(
        "--normal", action="store_true", help="Derive tangent-space Sobel normal map."
    )
    p_derive.add_argument("--normal-strength", type=float, default=2.0)
    p_derive.add_argument(
        "--alpha-cutout",
        action="store_true",
        help="Extract white-background grayscale alpha cutout mask.",
    )
    p_derive.add_argument("--alpha-threshold", type=float, default=240.0)
    p_derive.add_argument("--alpha-feather", type=float, default=12.0)
    p_derive.add_argument("--alpha-erode-px", type=int, default=0)
    return parser


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint for texture derivation."""
    parser = _build_parser()
    args = parser.parse_args(argv)
    try:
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
            derive_alpha_cutout=args.alpha_cutout,
            alpha_bg_threshold=args.alpha_threshold,
            alpha_feather=args.alpha_feather,
            alpha_erode_px=args.alpha_erode_px,
        )
    except Exception as exc:  # noqa: BLE001
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 1

    print(f"[OK] Bump: {paths.bump_path}")
    print(f"[OK] Roughness: {paths.roughness_path}")
    if paths.seamless_albedo_path is not None:
        print(f"[OK] Seamless Albedo: {paths.seamless_albedo_path}")
    if paths.normal_path is not None:
        print(f"[OK] Normal: {paths.normal_path}")
    if paths.alpha_path is not None:
        print(f"[OK] Alpha Cutout: {paths.alpha_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
