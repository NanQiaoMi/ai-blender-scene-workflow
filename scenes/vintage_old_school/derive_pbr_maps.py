"""Derive seamless Albedo, Normal (OpenGL), Bump & Roughness PBR maps for vintage_old_school."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.texture_maps import derive_texture_set  # noqa: E402

TEX_DIR = Path(__file__).resolve().parent / "refs" / "textures"

# (filename, rough_min, rough_max, normal_strength, make_seamless)
TILING_SPECS: list[tuple[str, float, float, float, bool]] = [
    ("wood_desk_aged_albedo.png", 0.36, 0.72, 1.8, True),
    ("wood_floor_planks_albedo.png", 0.32, 0.68, 2.0, True),
    ("wall_plaster_aged_albedo.png", 0.68, 0.94, 1.6, True),
    ("wall_dado_green_albedo.png", 0.45, 0.78, 1.4, True),
    ("chalkboard_slate_albedo.png", 0.76, 0.96, 0.9, False),
    ("terrazzo_corridor_albedo.png", 0.18, 0.48, 1.2, True),
    ("brick_red_weathered_albedo.png", 0.65, 0.95, 2.6, True),
    ("concrete_aged_albedo.png", 0.68, 0.96, 2.0, True),
    ("metal_iron_aged_albedo.png", 0.28, 0.62, 1.5, True),
    ("curtain_linen_sheer_albedo.png", 0.72, 0.95, 0.8, True),
    ("bark_sycamore_albedo.png", 0.70, 0.96, 2.4, True),
    ("foliage_sycamore_leaf_albedo.png", 0.42, 0.75, 1.4, True),
    ("roof_tiles_clay_albedo.png", 0.62, 0.92, 2.5, True),
]


def main() -> None:
    count = 0
    for fname, r_min, r_max, n_str, seamless in TILING_SPECS:
        src = TEX_DIR / fname
        if not src.is_file():
            raise FileNotFoundError(f"Missing generated albedo texture: {src}")
        derive_texture_set(
            src,
            TEX_DIR,
            make_seamless=seamless,
            min_roughness=r_min,
            max_roughness=r_max,
            derive_normal=True,
            normal_strength=n_str,
        )
        count += 1

    sprig = TEX_DIR / "foliage_leaf_sprig_cutout.png"
    if sprig.is_file():
        derive_texture_set(
            sprig,
            TEX_DIR,
            make_seamless=False,
            derive_normal=True,
            normal_strength=1.2,
            derive_alpha_cutout=True,
            alpha_bg_threshold=238.0,
            alpha_feather=14.0,
            alpha_erode_px=1,
        )
        count += 1
    print(f"[OK] Derived seamless PBR Normal/Bump/Roughness/Alpha for {count} maps in {TEX_DIR}")


if __name__ == "__main__":
    main()
