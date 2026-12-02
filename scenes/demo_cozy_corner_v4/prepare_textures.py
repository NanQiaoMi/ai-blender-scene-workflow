"""Calibrate v4/v5 PBR albedos, derive Normals/Roughness, and ensure clean decal alpha."""

from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from blender_lib.hero_projection import dilate_foreground_rgba  # noqa: E402
from tools import texture_maps as tm  # noqa: E402

SCENE_DIR = Path(__file__).resolve().parent
TEX_DIR = SCENE_DIR / "refs" / "textures"
DECAL_DIR = SCENE_DIR / "refs" / "decals"
JAR_REF_DIR = SCENE_DIR / "refs" / "assets" / "ceramic_tea_jar_hero"


def _apply_decal_alpha(
    path: Path, *, mode: str, bg_threshold: float, edge_fade_ratio: float
) -> None:
    if not path.is_file():
        return
    with Image.open(path) as img:
        out = tm.ensure_transparent_decal(
            img,
            mode=mode,
            bg_threshold=bg_threshold,
            edge_fade_ratio=edge_fade_ratio,
        )
    out.save(path, format="PNG")


def _apply_gobo_alpha(path: Path, *, white_threshold: float = 235.0) -> None:
    if not path.is_file():
        return
    with Image.open(path) as img:
        out = tm.ensure_alpha_gobo(img, white_threshold=white_threshold)
    out.save(path, format="PNG")


def prepare_all() -> None:
    """Run PBR calibration, normal/roughness derivation, and decal alpha cleanup."""
    pbr_tiles = (
        ("aged_cedar_v4", True, (0.45, 0.85), 2.2),
        ("weathered_plaster_v4", True, (0.62, 0.92), 1.8),
        ("mossy_cobble_v4", True, (0.28, 0.78), 2.8),
        ("clay_roof_tile_v4", True, (0.48, 0.84), 2.4),
        ("brick_garden_wall_v4", True, (0.58, 0.92), 2.4),
        ("tea_kiosk_signboard_v4", False, (0.38, 0.72), 1.8),
        ("stone_plinth_v5", True, (0.55, 0.90), 2.5),
        ("noren_cloth_v5", False, (0.72, 0.95), 1.4),
        ("chalkboard_menu_v5", False, (0.65, 0.88), 1.0),
        ("washi_paper_v5", True, (0.70, 0.92), 1.1),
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

    _apply_decal_alpha(
        DECAL_DIR / "rain_streak_decal.png", mode="stain", bg_threshold=238.0, edge_fade_ratio=0.08
    )
    _apply_decal_alpha(
        DECAL_DIR / "vintage_tea_poster.png",
        mode="cutout",
        bg_threshold=245.0,
        edge_fade_ratio=0.04,
    )
    _apply_gobo_alpha(DECAL_DIR / "tree_canopy_gobo.png", white_threshold=235.0)
    prepare_hero_jar_views()
    print("[OK] v4/v5 PBR calibration, normal derivation, and decal alpha prep complete.")


def prepare_hero_jar_views() -> None:
    """Strip white borders and dilate foreground stoneware/bamboo edges for clean projection."""
    for view_name in ("view_front.png", "view_back.png"):
        src = JAR_REF_DIR / view_name
        if not src.is_file():
            continue
        with Image.open(src) as img:
            rgb = img.convert("RGB")
            alpha_cut = tm.extract_alpha_cutout(rgb, bg_threshold=244.0, feather=4.0)
            dilated = dilate_foreground_rgba(rgb, alpha_cut, erode_px=2, dilate_px=28)
        dilated.save(JAR_REF_DIR / view_name.replace(".png", "_dilated.png"), format="PNG")

    front_path = JAR_REF_DIR / "view_front.png"
    if front_path.is_file():
        with Image.open(front_path) as img:
            w, h = img.size
            crop = img.convert("RGB").crop(
                (int(w * 0.36), int(h * 0.155), int(w * 0.64), int(h * 0.235))
            )
            swatch = crop.resize((512, 512), Image.Resampling.BICUBIC)
        swatch.save(JAR_REF_DIR / "view_top_lid.png", format="PNG")


if __name__ == "__main__":
    prepare_all()
