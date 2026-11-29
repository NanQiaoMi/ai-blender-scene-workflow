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
) -> DerivedTexturePaths:
    """Derive Bump, Roughness, and optional seamless Albedo files from an input texture."""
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

    return DerivedTexturePaths(
        albedo_path=albedo_path,
        bump_path=bump_path,
        roughness_path=roughness_path,
        seamless_albedo_path=seamless_path,
    )


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m tools.texture_maps",
        description="Derive Bump, Roughness, and optional seamless-blended PNGs from Albedo maps.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_derive = sub.add_parser("derive", help="Derive Bump and Roughness maps from an albedo PNG.")
    p_derive.add_argument("albedo", type=Path, help="Input albedo image path.")
    p_derive.add_argument("--out-dir", type=Path, required=True, help="Output directory.")
    p_derive.add_argument("--bump-strength", type=float, default=1.0)
    p_derive.add_argument("--blur-radius", type=float, default=1.0)
    p_derive.add_argument("--min-roughness", type=float, default=0.45)
    p_derive.add_argument("--max-roughness", type=float, default=0.88)
    p_derive.add_argument("--make-seamless", action="store_true")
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
        )
    except Exception as exc:  # noqa: BLE001
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 1

    print(f"[OK] Bump: {paths.bump_path}")
    print(f"[OK] Roughness: {paths.roughness_path}")
    if paths.seamless_albedo_path is not None:
        print(f"[OK] Seamless Albedo: {paths.seamless_albedo_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
