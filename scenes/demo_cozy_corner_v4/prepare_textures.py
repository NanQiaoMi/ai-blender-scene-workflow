"""Calibrate v4 PBR albedos, derive multiscale Normals/Roughness, and ensure clean decal alpha."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tools import texture_maps as tm  # noqa: E402

SCENE_DIR = Path(__file__).resolve().parent
TEX_DIR = SCENE_DIR / "refs" / "textures"
DECAL_DIR = SCENE_DIR / "refs" / "decals"


def _ensure_stain_decal_alpha(path: Path) -> None:
    """Convert white-background rain stain into true RGBA transparent stain if alpha is opaque."""
    if not path.is_file():
        return
    with Image.open(path) as img:
        rgba = img.convert("RGBA")
        arr = np.asarray(rgba, dtype=np.float32)
    alpha = arr[..., 3]
    if float(np.min(alpha)) < 120.0:
        return
    luma = 0.299 * arr[..., 0] + 0.587 * arr[..., 1] + 0.114 * arr[..., 2]
    # Bright pixels become transparent; dark stain streaks stay opaque
    mask = np.clip((238.0 - luma) / 115.0, 0.0, 1.0)
    # Feather outer rectangle frame to zero so decals never show sharp card edges
    h, w = mask.shape
    yy, xx = np.mgrid[0:h, 0:w]
    edge_x = np.minimum(xx, w - 1 - xx) / max(1.0, 0.08 * w)
    edge_y = np.minimum(yy, h - 1 - yy) / max(1.0, 0.08 * h)
    frame_fade = np.clip(np.minimum(edge_x, edge_y), 0.0, 1.0)
    out = arr.copy()
    out[..., 3] = np.clip(mask * frame_fade * 255.0, 0.0, 255.0)
    Image.fromarray(out.astype(np.uint8), mode="RGBA").save(path, format="PNG")


def _ensure_cutout_poster_alpha(path: Path) -> None:
    """Ensure poster decal keeps opaque artwork center while clearing pure-white outer margin."""
    if not path.is_file():
        return
    with Image.open(path) as img:
        rgba = img.convert("RGBA")
        arr = np.asarray(rgba, dtype=np.float32)
    if float(np.min(arr[..., 3])) < 120.0:
        return
    alpha_img = tm.extract_alpha_cutout(rgba.convert("RGB"), bg_threshold=245.0, feather=10.0)
    # Also soften outer 6% rim just in case
    a = np.asarray(alpha_img, dtype=np.float32)
    h, w = a.shape
    yy, xx = np.mgrid[0:h, 0:w]
    edge = np.clip(
        np.minimum(np.minimum(xx, w - 1 - xx), np.minimum(yy, h - 1 - yy)) / max(1.0, 0.04 * w),
        0.0,
        1.0,
    )
    a = np.clip(a * edge, 0.0, 255.0)
    rgba.putalpha(
        Image.fromarray(a.astype(np.uint8), mode="L").filter(ImageFilter.GaussianBlur(0.8))
    )
    rgba.save(path, format="PNG")


def _ensure_gobo_alpha(path: Path) -> None:
    """Convert black-on-white gobo image into RGBA where dark foliage is opaque (`Alpha=255`)."""
    if not path.is_file():
        return
    with Image.open(path) as img:
        rgba = img.convert("RGBA")
        arr = np.asarray(rgba, dtype=np.float32)
    if float(np.min(arr[..., 3])) < 120.0:
        return
    luma = 0.299 * arr[..., 0] + 0.587 * arr[..., 1] + 0.114 * arr[..., 2]
    alpha = np.clip((235.0 - luma) / 170.0, 0.0, 1.0) * 255.0
    out = arr.copy()
    out[..., :3] = 15.0
    out[..., 3] = alpha
    Image.fromarray(out.astype(np.uint8), mode="RGBA").save(path, format="PNG")


def prepare_all() -> None:
    """Run PBR calibration, normal/roughness derivation, and decal alpha cleanup."""
    pbr_tiles = (
        ("aged_cedar_v4", True, (0.45, 0.85), 2.2),
        ("weathered_plaster_v4", True, (0.62, 0.92), 1.8),
        ("mossy_cobble_v4", True, (0.28, 0.78), 2.8),
        ("clay_roof_tile_v4", True, (0.48, 0.84), 2.4),
        ("brick_garden_wall_v4", True, (0.58, 0.92), 2.4),
        ("tea_kiosk_signboard_v4", False, (0.38, 0.72), 1.8),
    )
    for stem, seamless, (rmin, rmax), n_str in pbr_tiles:
        alb = TEX_DIR / f"{stem}_albedo.png"
        if not alb.is_file():
            raise FileNotFoundError(f"Missing generated texture: {alb}")
        tm.derive_texture_set(
            alb,
            TEX_DIR,
            bump_strength=1.2,
            min_roughness=rmin,
            max_roughness=rmax,
            make_seamless=seamless,
            derive_normal=True,
            normal_strength=n_str,
            normal_estimator="multiscale",
            calibrate_albedo=True,
            albedo_min_srgb=30,
            albedo_max_srgb=238,
        )

    leaf_alb = TEX_DIR / "sycamore_leaf_sprig_v4_albedo.png"
    if not leaf_alb.is_file():
        raise FileNotFoundError(f"Missing leaf sprig texture: {leaf_alb}")
    tm.derive_texture_set(
        leaf_alb,
        TEX_DIR,
        bump_strength=0.9,
        min_roughness=0.45,
        max_roughness=0.72,
        derive_normal=True,
        normal_strength=1.5,
        derive_alpha_cutout=True,
        alpha_bg_threshold=238.0,
        alpha_feather=12.0,
    )

    _ensure_stain_decal_alpha(DECAL_DIR / "rain_streak_decal.png")
    _ensure_cutout_poster_alpha(DECAL_DIR / "vintage_tea_poster.png")
    _ensure_gobo_alpha(DECAL_DIR / "tree_canopy_gobo.png")
    print("[OK] v4 PBR calibration, normal derivation, and decal alpha prep complete.")


if __name__ == "__main__":
    prepare_all()
