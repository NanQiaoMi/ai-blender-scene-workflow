"""Standalone asset builder: prop_cleaning_corner_set (0.55 x 0.40 x 1.15 m)."""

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
    add_lathe,
    build_mesh_object,
    run_build_and_save,
)

ASSET_ID = "prop_cleaning_corner_set"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()

    # Slots:
    # 0 = Bamboo/wooden handles & bucket grip (SLOT_WOOD_DESK)
    # 1 = Galvanized iron bucket, dustpan & mop clamp (SLOT_METAL_IRON)
    # 2 = Golden dried sorghum bristles (remapped to straw_mat)
    # 3 = Cotton mop head strands (remapped to enamel_mug_mat)
    # 4 = Red binding cord around broom collar (remapped to flag_red_mat)

    # 1. Galvanized metal bucket on right (x = +0.14) with rolled lip & arched bail handle
    bx, by = 0.14, 0.02
    add_lathe(
        bm,
        [
            (0.105, 0.0),
            (0.146, 0.268),
            (0.155, 0.280),
            (0.142, 0.280),
            (0.138, 0.265),
            (0.099, 0.012),
        ],
        segments=22,
        center=(bx, by, 0.0),
        close_bottom=True,
        mat_idx=1,
    )
    for sy_ear in (-0.146, 0.146):
        add_box(bm, (bx, by + sy_ear, 0.255), (0.026, 0.010, 0.032), bevel=0.002, mat_idx=1)
    # Arched wire bail handle tilted +32 deg to the front with turned wooden hand grip
    for i in range(9):
        t = (i + 0.5) / 9.0
        ang = t * math.pi
        hx = bx + 0.065 * math.sin(ang)
        hy = by + 0.148 * math.cos(ang)
        hz_b = 0.262 + 0.125 * math.sin(ang)
        rot_x = math.degrees(math.atan2(-0.148 * math.sin(ang), 0.125 * math.cos(ang)))
        add_cylinder(
            bm,
            (hx, hy, hz_b),
            0.004,
            0.004,
            0.056,
            segments=6,
            rot_deg=(rot_x, 0.0, 0.0),
            mat_idx=1,
        )
    add_cylinder(
        bm,
        (bx + 0.065, by, 0.387),
        0.011,
        0.011,
        0.095,
        segments=10,
        rot_deg=(90.0, 0.0, 0.0),
        mat_idx=0,
    )

    # 2. Classic 1980s bamboo-handle sorghum broom (高粱扫帚) on left (x = -0.15)
    add_cylinder(
        bm,
        (-0.145, 0.02, 0.65),
        0.012,
        0.010,
        0.96,
        segments=10,
        rot_deg=(-5.0, 4.0, 0.0),
        mat_idx=0,
    )
    for nz in (0.34, 0.56, 0.78, 1.00):
        add_cylinder(
            bm,
            (-0.150 + (nz - 0.65) * 0.07, 0.02, nz),
            0.0135,
            0.0135,
            0.010,
            segments=10,
            rot_deg=(-5.0, 4.0, 0.0),
            mat_idx=0,
        )
    # Fanned multi-bundle golden sorghum bristle head + crimson twine binding bands
    for b_idx in range(-2, 3):
        off_x = b_idx * 0.042
        yaw_tilt = b_idx * 5.0
        add_cylinder(
            bm,
            (-0.175 + off_x, 0.045, 0.125),
            0.032,
            0.016,
            0.25,
            segments=8,
            rot_deg=(-5.0, 4.0 + yaw_tilt, 0.0),
            mat_idx=2,
        )
    for cz in (0.20, 0.235):
        add_box(
            bm,
            (-0.172, 0.042, cz),
            (0.125, 0.048, 0.014),
            rot_deg=(-5.0, 4.0, 0.0),
            bevel=0.002,
            mat_idx=4,
        )

    # 3. Leaning white cotton-strand mop beside broom (x = -0.02, y = +0.09)
    add_cylinder(
        bm,
        (-0.02, 0.08, 0.62),
        0.012,
        0.011,
        1.06,
        segments=10,
        rot_deg=(-7.0, -3.0, 0.0),
        mat_idx=0,
    )
    add_box(bm, (-0.01, 0.145, 0.12), (0.14, 0.036, 0.028), rot_deg=(-7.0, -3.0, 0.0), mat_idx=1)
    for mi in range(-2, 3):
        add_cylinder(
            bm,
            (-0.01 + mi * 0.026, 0.152, 0.062),
            0.016,
            0.010,
            0.12,
            segments=7,
            rot_deg=(-7.0, -3.0 + mi * 4.0, 0.0),
            mat_idx=3,
        )

    # 4. Folded sheet-metal open dustpan (铁簸箕) in center-front
    dp_x, dp_y = 0.00, -0.09
    add_box_bottom(bm, dp_x, dp_y, 0.000, 0.24, 0.21, 0.006, mat_idx=1)
    add_box_bottom(bm, dp_x, dp_y + 0.10, 0.006, 0.24, 0.008, 0.075, mat_idx=1)
    for sx in (-0.116, 0.116):
        add_box_bottom(bm, dp_x + sx, dp_y + 0.01, 0.006, 0.008, 0.19, 0.055, mat_idx=1)
    add_cylinder(
        bm,
        (dp_x, dp_y + 0.08, 0.42),
        0.010,
        0.010,
        0.72,
        segments=8,
        rot_deg=(-5.0, 0.0, 0.0),
        mat_idx=0,
    )

    return build_mesh_object(
        ASSET_ID,
        bm,
        [
            "SLOT_WOOD_DESK",
            "SLOT_METAL_IRON",
            "SLOT_WALL_PLASTER",
            "SLOT_FABRIC_CURTAIN",
            "SLOT_BRICK_RED",
        ],
        uv_scale=2.0,
        smooth_angle_deg=35.0,
    )


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
