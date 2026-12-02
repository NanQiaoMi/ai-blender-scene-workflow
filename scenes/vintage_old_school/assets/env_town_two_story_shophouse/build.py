"""Standalone asset builder: env_town_two_story_shophouse (10.0 x 8.2 x 7.6 m).

1980s county-town two-story shophouse (`临街二层骑楼商住老屋`):
- Ground floor (-Y): recessed shopfront with timber plank shutters, sloped striped awning,
  sidewalk noodle table + 2 stools + teapot, glowing bulb & Spring Festival couplets;
- Second floor: projecting wooden-railed balcony (`挑台`) with hanging sculpted clothes & quilt,
  bamboo birdcage, potted geraniums, shuttered mullioned glass windows & corrugated clay roof;
- Dedicated child `env_town_two_story_shophouse_Sign` (`town_shophouse_sign_decal.png`).
"""

from __future__ import annotations

import math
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
    add_sphere,
    build_mesh_object,
    run_build_and_save,
)
from scenes.vintage_old_school.assets._town_detail_utils import (  # noqa: E402
    add_bamboo_birdcage,
    add_botanical_flowerpot,
    add_sculpted_draped_quilt,
    add_sculpted_shirt,
)

ASSET_ID = "env_town_two_story_shophouse"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"

TOWN_MATERIALS = [
    "SLOT_BRICK_RED",
    "SLOT_CONCRETE_AGED",
    "SLOT_DADO_GREEN",
    "SLOT_GLASS_CLEAR",
    "SLOT_ROOF_TILE",
    "SLOT_WOOD_DESK",
    "SLOT_METAL_IRON",
    "SLOT_STUCCO_EXTERIOR",
    "SLOT_CHALKBOARD",
    "SLOT_WALL_PLASTER",
    "SLOT_WALL_PLASTER",
    "SLOT_BRICK_RED",
    "SLOT_DADO_GREEN",
    "SLOT_FABRIC_CURTAIN",
    "SLOT_FOLIAGE_LEAF",
]


def build() -> bpy.types.Object:
    bm = bmesh.new()
    wx, dy = 9.4, 7.6
    h_l1 = 3.05
    wall_h = 0.35 + h_l1 + 2.75  # 6.15 m
    roof_h = 1.55
    fy_front = -dy * 0.5

    # 1. Concrete plinth + two-story brick body + mid belt course + cornice
    add_box_bottom(bm, 0.0, 0.0, 0.0, wx + 0.18, dy + 0.18, 0.35, bevel=0.008, mat_idx=1)
    add_box_bottom(bm, 0.0, 0.0, 0.35, wx, dy, wall_h - 0.35, mat_idx=0)
    add_box_bottom(bm, 0.0, 0.0, 0.35 + h_l1 - 0.08, wx + 0.14, dy + 0.14, 0.14, mat_idx=1)
    add_box_bottom(bm, 0.0, 0.0, wall_h - 0.12, wx + 0.18, dy + 0.18, 0.14, mat_idx=1)

    # 2. Ground floor (-Y) recessed noodle & tailor shopfront + timber plank shutters + couplets
    add_box_bottom(bm, -1.65, fy_front - 0.015, 0.85, 3.3, 0.02, 1.85, mat_idx=9)
    add_box_bottom(bm, -1.65, fy_front - 0.04, 0.85, 3.3, 0.01, 1.85, mat_idx=3)
    add_box_bottom(bm, -1.65, fy_front - 0.065, 0.82, 3.45, 0.14, 0.08, mat_idx=1)
    for mx in (-3.25, -2.15, -1.10, -0.05):
        add_box_bottom(bm, mx, fy_front - 0.055, 0.85, 0.05, 0.05, 1.85, mat_idx=5)
    # Recessed wooden counter & plank shutters flanking shopfront
    add_box_bottom(bm, -3.72, fy_front - 0.04, 0.35, 0.48, 0.06, 2.35, mat_idx=5)
    add_box_bottom(bm, 1.95, fy_front - 0.03, 0.35, 1.38, 0.06, 2.25, bevel=0.004, mat_idx=5)
    for cx_s in (1.15, 2.75):
        add_box_bottom(bm, cx_s, fy_front - 0.05, 0.52, 0.11, 0.01, 1.65, mat_idx=11)
    add_box_bottom(bm, 1.95, fy_front - 0.05, 2.66, 0.82, 0.01, 0.11, mat_idx=11)

    # Sloped ground-floor awning + hanging warm bulb + sidewalk dining table & 2 stools
    add_box(
        bm,
        (0.0, fy_front - 0.56, 2.86),
        (8.4, 1.15, 0.06),
        rot_deg=(-16.0, 0.0, 0.0),
        mat_idx=12,
    )
    add_cylinder(bm, (0.0, fy_front - 0.85, 2.74), 0.12, 0.04, 0.04, segments=10, mat_idx=6)
    add_sphere(bm, (0.0, fy_front - 0.85, 2.67), 0.06, u_segments=8, v_segments=6, mat_idx=10)
    # Sidewalk wooden noodle table + 2 stools + teapot
    tx, ty = -1.65, fy_front - 1.35
    add_box_bottom(bm, tx, ty, 0.68, 0.92, 0.68, 0.04, bevel=0.004, mat_idx=5)
    for lx in (-0.38, 0.38):
        for ly in (-0.26, 0.26):
            add_box_bottom(bm, tx + lx, ty + ly, 0.0, 0.045, 0.045, 0.68, mat_idx=5)
    for sx_s in (tx - 0.68, tx + 0.68):
        add_box_bottom(bm, sx_s, ty, 0.38, 0.34, 0.28, 0.035, bevel=0.004, mat_idx=5)
        for lx in (-0.12, 0.12):
            for ly in (-0.09, 0.09):
                add_box_bottom(bm, sx_s + lx, ty + ly, 0.0, 0.03, 0.03, 0.38, mat_idx=5)

    # 3. 2F projecting timber-railed balcony (`挑台`) + laundry + birdcage + flowers
    add_box_bottom(bm, 0.0, fy_front - 0.48, 3.42, 7.6, 0.96, 0.12, mat_idx=1)
    add_box_bottom(bm, 0.0, fy_front - 0.92, 4.30, 7.6, 0.05, 0.05, mat_idx=5)
    for px_r in range(-7, 8):
        add_box_bottom(bm, px_r * 0.50, fy_front - 0.92, 3.54, 0.03, 0.03, 0.76, mat_idx=5)
    add_cylinder(
        bm,
        (-1.4, fy_front - 0.80, 5.10),
        0.015,
        0.015,
        3.2,
        segments=8,
        rot_deg=(0.0, 90.0, 0.0),
        mat_idx=5,
    )
    add_sculpted_draped_quilt(bm, (-1.95, fy_front - 0.80, 5.10), 0.78, 0.66, -1.0, 11, mat_trim=9)
    add_sculpted_shirt(bm, (-0.85, fy_front - 0.80, 5.10), -1.0, 13, 5, scale=0.92)
    add_bamboo_birdcage(bm, (2.45, fy_front - 0.72, 5.38), 5, 6)
    add_botanical_flowerpot(
        bm, (1.45, fy_front - 0.74, 3.54), 0.14, 0.24, 0, 14, mat_flower=11, seed=9
    )

    # 2F & rear windows with concrete sills & green frames
    for sy in (-1.0, 1.0):
        fy = sy * (dy * 0.5)
        levels = (4.18,) if sy < 0 else (1.05, 4.18)
        for wz in levels:
            for bx in (-2.6, 0.0, 2.6):
                add_box_bottom(
                    bm, bx, fy + sy * 0.012, wz, 1.38, 0.015, 1.35, mat_idx=9 if bx == 0 else 8
                )
                add_box_bottom(bm, bx, fy + sy * 0.030, wz, 1.38, 0.012, 1.35, mat_idx=3)
                add_box_bottom(bm, bx, fy + sy * 0.055, wz - 0.06, 1.54, 0.12, 0.08, mat_idx=1)
                for mx in (bx - 0.66, bx, bx + 0.66):
                    add_box_bottom(bm, mx, fy + sy * 0.045, wz, 0.045, 0.045, 1.35, mat_idx=2)

    # 4. Sealed brick gables, clay-tile pitched roof & brick chimney
    for sx in (-1.0, 1.0):
        gx = sx * (wx * 0.5 - 0.13)
        for gi in range(5):
            frac = (gi + 0.5) / 5.0
            gd = dy * (1.0 - frac * 0.90)
            gz = wall_h + gi * (roof_h / 5.0)
            add_box_bottom(bm, gx, 0.0, gz, 0.26, gd, roof_h / 5.0 + 0.04, mat_idx=0)
    half_y = (dy + 0.88) * 0.5
    slope_len = math.hypot(half_y, roof_h)
    pitch_deg = math.degrees(math.atan2(roof_h, half_y))
    for side in (-1.0, 1.0):
        add_box(
            bm,
            (0.0, side * half_y * 0.5, wall_h + roof_h * 0.5),
            (wx + 0.85, slope_len + 0.12, 0.12),
            rot_deg=(-side * pitch_deg, 0.0, 0.0),
            bevel=0.01,
            mat_idx=4,
        )
        for ri in range(12):
            rx = -(wx + 0.75) * 0.5 + ri * ((wx + 0.75) / 11.0)
            add_box(
                bm,
                (rx, side * half_y * 0.5, wall_h + roof_h * 0.5 + 0.07),
                (0.05, slope_len + 0.10, 0.045),
                rot_deg=(-side * pitch_deg, 0.0, 0.0),
                mat_idx=4,
            )
    add_box_bottom(bm, 0.0, 0.0, wall_h + roof_h - 0.04, wx + 0.88, 0.20, 0.15, mat_idx=4)
    add_box_bottom(bm, 2.8, 1.3, wall_h + 0.4, 0.52, 0.52, 1.75, mat_idx=0)

    root_obj = build_mesh_object(ASSET_ID, bm, TOWN_MATERIALS, uv_scale=0.55)

    bm_sign = bmesh.new()
    add_box_bottom(bm_sign, 0.0, fy_front - 0.98, 3.48, 5.20, 0.09, 0.82, bevel=0.008, mat_idx=0)
    sign_obj = build_mesh_object(f"{ASSET_ID}_Sign", bm_sign, ["SLOT_WOOD_DESK"], uv_scale=1.0)
    sign_obj.parent = root_obj
    return root_obj


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
