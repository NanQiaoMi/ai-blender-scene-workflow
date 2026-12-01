"""Standalone asset builder: env_corner_tuck_shop (5.60 x 4.20 x 3.60 m).

Authentic 1980s-1990s Chinese school-gate corner tuck shop & stationery store
("阳光小卖部 · 文具冷饮"): red-brick & cream-stucco walls, sloped corrugated rain awning,
wide sliding service counter window, horizontal signboard plaque, glass ice-cream freezer,
wooden stools, and soda crates outside.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import bmesh  # noqa: E402
import bpy  # noqa: E402

from scenes.vintage_old_school.assets._geo_utils import (  # noqa: E402
    add_box,
    add_box_bottom,
    add_cylinder,
    build_mesh_object,
    run_build_and_save,
)

ASSET_ID = "env_corner_tuck_shop"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()
    wx, dy = 5.60, 4.20

    # 1. Stepped concrete shop plinth (SLOT_CONCRETE_AGED = 4)
    add_box_bottom(bm, 0.0, 0.0, 0.0, wx + 0.30, dy + 0.45, 0.16, bevel=0.01, mat_idx=4)

    # 2. Main red-brick lower wall & cream-stucco upper facade (SLOT_BRICK_RED = 0, PLASTER = 1)
    add_box_bottom(bm, 0.0, 0.0, 0.16, wx, dy, 1.15, mat_idx=0)
    add_box_bottom(bm, 0.0, 0.0, 1.31, wx, dy, 1.72, mat_idx=1)

    # 3. Wide front sliding counter window + wooden shop door facing +Y (toward school gate)
    front_y = dy * 0.5
    # Recessed dark shop interior display + glass + vintage green window frame (SLOT_DADO_GREEN = 3)
    add_box_bottom(bm, -0.75, front_y + 0.01, 1.05, 2.55, 0.04, 1.25, mat_idx=2)
    for dx_m in (-2.00, -1.15, -0.35, 0.50):
        add_box_bottom(bm, dx_m, front_y + 0.03, 1.05, 0.05, 0.06, 1.25, mat_idx=3)
    add_box_bottom(bm, -0.75, front_y + 0.03, 1.05, 2.60, 0.06, 0.05, mat_idx=3)
    add_box_bottom(bm, -0.75, front_y + 0.03, 2.26, 2.60, 0.06, 0.05, mat_idx=3)
    # Protruding wooden service counter ledge for kids buying snacks & pencils
    add_box_bottom(bm, -0.75, front_y + 0.16, 0.98, 2.68, 0.32, 0.07, bevel=0.006, mat_idx=2)

    # Right-side shop wooden entrance door
    add_box_bottom(bm, 1.65, front_y + 0.02, 0.16, 1.08, 0.06, 2.15, bevel=0.005, mat_idx=2)

    # 4. Overhanging sloped corrugated awning canopy + steel support brackets (SLOT_METAL_IRON = 5)
    add_box(
        bm,
        (0.0, front_y + 0.62, 2.58),
        (wx + 0.24, 1.35, 0.06),
        rot_deg=(12.0, 0.0, 0.0),
        bevel=0.006,
        mat_idx=5,
    )
    for bx in (-2.35, 0.0, 2.35):
        add_cylinder(bm, (bx, front_y + 1.15, 1.32), 0.028, 0.028, 2.32, segments=10, mat_idx=5)

    # 5. Pitched clay-tile roof (z = 3.03 .. 3.72)
    for side in (-1.0, 1.0):
        add_box(
            bm,
            (0.0, side * 1.15, 3.36),
            (wx + 0.55, 2.45, 0.12),
            rot_deg=(-side * 16.0, 0.0, 0.0),
            bevel=0.01,
            mat_idx=0,
        )
    add_box_bottom(bm, 0.0, 0.0, 3.62, wx + 0.58, 0.18, 0.12, bevel=0.015, mat_idx=0)

    # 6. Storytelling props outside: ice-cream freezer chest, soda crates & two wooden stools
    add_box_bottom(bm, -1.65, front_y + 0.55, 0.16, 1.05, 0.62, 0.78, bevel=0.010, mat_idx=1)
    add_box_bottom(bm, 0.45, front_y + 0.52, 0.16, 0.44, 0.34, 0.32, bevel=0.005, mat_idx=3)
    add_box_bottom(
        bm,
        0.48,
        front_y + 0.50,
        0.48,
        0.44,
        0.34,
        0.32,
        rot_deg=(0.0, 0.0, 8.0),
        bevel=0.005,
        mat_idx=3,
    )
    for sx in (-0.35, -0.95):
        add_box_bottom(bm, sx, front_y + 0.78, 0.16, 0.30, 0.30, 0.42, bevel=0.005, mat_idx=2)

    shop_obj = build_mesh_object(
        ASSET_ID,
        bm,
        [
            "SLOT_BRICK_RED",
            "SLOT_WALL_PLASTER",
            "SLOT_WOOD_DESK",
            "SLOT_DADO_GREEN",
            "SLOT_CONCRETE_AGED",
            "SLOT_METAL_IRON",
        ],
        uv_scale=0.6,
    )

    # Dedicated child signboard plaque so `tuck_shop_sign_decal.png` maps 1:1 cleanly
    bm_sign = bmesh.new()
    add_box_bottom(bm_sign, 0.0, front_y + 0.22, 2.74, 3.60, 0.08, 0.82, bevel=0.006, mat_idx=0)
    sign_obj = build_mesh_object(f"{ASSET_ID}_Sign", bm_sign, ["SLOT_WOOD_DESK"], uv_scale=1.0)
    sign_obj.parent = shop_obj
    return shop_obj


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
