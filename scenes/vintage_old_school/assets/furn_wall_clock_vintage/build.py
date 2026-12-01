"""Standalone asset builder: furn_wall_clock_vintage (0.54 x 0.09 x 0.54 m)."""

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
    add_cylinder,
    add_pivot_empty,
    build_mesh_object,
    run_build_and_save,
)

ASSET_ID = "furn_wall_clock_vintage"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()
    radius = 0.27
    cz = radius

    # Slots:
    # 0 = Outer turned mahogany wood rim (SLOT_WOOD_DESK)
    # 1 = Printed vintage clock dial face ONLY (HeroDecal_ClockDial)
    # 2 = Dark iron hour & minute hands + outer 12 markers (SLOT_METAL_IRON)
    # 3 = Inner brass bezel & center nut & top hanging loop (brass_gold_mat)
    # 4 = Thin crimson sweep second hand (flag_red_mat)
    # 5 = Clear protective glass cover pane (SLOT_GLASS_CLEAR)

    # 1. Stepped turned wooden clock casing
    add_cylinder(
        bm,
        (0.0, 0.006, cz),
        radius,
        radius,
        0.068,
        segments=36,
        rot_deg=(90.0, 0.0, 0.0),
        mat_idx=0,
    )
    add_cylinder(
        bm,
        (0.0, -0.026, cz),
        radius - 0.008,
        radius - 0.016,
        0.024,
        segments=36,
        rot_deg=(90.0, 0.0, 0.0),
        mat_idx=0,
    )

    # Brass outer hanging ring + inner brass bezel ring (32-segment ring around dial)
    add_cylinder(
        bm,
        (0.0, 0.0, cz + radius + 0.018),
        0.018,
        0.018,
        0.008,
        segments=14,
        rot_deg=(90.0, 0.0, 0.0),
        mat_idx=3,
    )
    ring_r = radius - 0.032
    for i in range(28):
        a0 = (2.0 * math.pi * i) / 28.0
        a1 = (2.0 * math.pi * (i + 1)) / 28.0
        am = 0.5 * (a0 + a1)
        seg_len = 2.0 * ring_r * math.sin(math.pi / 28.0) * 1.06
        add_box(
            bm,
            (ring_r * math.sin(am), -0.039, cz + ring_r * math.cos(am)),
            (seg_len, 0.012, 0.011),
            rot_deg=(0.0, math.degrees(am), 0.0),
            mat_idx=3,
        )

    # 2. Recessed clock dial face ONLY on mat_idx=1 (facing -Y)
    add_cylinder(
        bm,
        (0.0, -0.035, cz),
        radius - 0.036,
        radius - 0.036,
        0.008,
        segments=36,
        rot_deg=(90.0, 0.0, 0.0),
        mat_idx=1,
    )

    # 3. Raised dark iron 3D tick markers & sculpted hands (hour, minute, crimson second, brass cap)
    for i in range(12):
        ang = (2.0 * math.pi * i) / 12.0
        tx = (radius - 0.064) * math.sin(ang)
        tz = cz + (radius - 0.064) * math.cos(ang)
        is_cardinal = (i % 3) == 0
        add_box(
            bm,
            (tx, -0.042, tz),
            (0.010 if is_cardinal else 0.006, 0.005, 0.026 if is_cardinal else 0.018),
            rot_deg=(0.0, math.degrees(ang), 0.0),
            mat_idx=2,
        )

    # Hour hand (~4:20)
    add_box(
        bm, (0.042, -0.046, cz - 0.034), (0.013, 0.004, 0.120), rot_deg=(0.0, 128.0, 0.0), mat_idx=2
    )
    # Minute hand (~10 min)
    add_box(
        bm, (0.066, -0.050, cz + 0.039), (0.008, 0.004, 0.165), rot_deg=(0.0, 58.0, 0.0), mat_idx=2
    )
    # Thin crimson sweep second hand (~42 sec)
    add_box(
        bm,
        (-0.062, -0.054, cz - 0.020),
        (0.0035, 0.003, 0.185),
        rot_deg=(0.0, -108.0, 0.0),
        mat_idx=4,
    )
    # Brass center cap nut
    add_cylinder(
        bm, (0.0, -0.053, cz), 0.012, 0.010, 0.010, segments=14, rot_deg=(90.0, 0.0, 0.0), mat_idx=3
    )

    # 4. Protective cover glass disc in front of hands
    add_cylinder(
        bm,
        (0.0, -0.060, cz),
        radius - 0.030,
        radius - 0.030,
        0.003,
        segments=36,
        rot_deg=(90.0, 0.0, 0.0),
        mat_idx=5,
    )

    obj = build_mesh_object(
        ASSET_ID,
        bm,
        [
            "SLOT_WOOD_DESK",
            "SLOT_WALL_PLASTER",
            "SLOT_METAL_IRON",
            "SLOT_CONCRETE_AGED",
            "SLOT_BRICK_RED",
            "SLOT_GLASS_CLEAR",
        ],
        uv_scale=2.0,
        smooth_angle_deg=35.0,
    )
    add_pivot_empty("PIVOT_CLOCK_HOUR", (0.0, -0.046, cz), parent=obj, axis_display_size=0.06)
    add_pivot_empty("PIVOT_CLOCK_MINUTE", (0.0, -0.050, cz), parent=obj, axis_display_size=0.06)
    return obj


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
