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

    # Outer round wooden clock casing (SLOT_WOOD_DESK = index 0)
    add_cylinder(
        bm, (0.0, 0.0, cz), radius, radius, 0.075, segments=32, rot_deg=(90.0, 0.0, 0.0), mat_idx=0
    )
    # Recessed clock dial face facing -Y
    add_cylinder(
        bm,
        (0.0, -0.038, cz),
        radius - 0.032,
        radius - 0.032,
        0.012,
        segments=32,
        rot_deg=(90.0, 0.0, 0.0),
        mat_idx=1,
    )

    # 12 raised hour tick markers around the dial (SLOT_METAL_IRON = index 1)
    for i in range(12):
        ang = (2.0 * math.pi * i) / 12.0
        tx = (radius - 0.062) * math.sin(ang)
        tz = cz + (radius - 0.062) * math.cos(ang)
        is_cardinal = (i % 3) == 0
        add_box(
            bm,
            (tx, -0.046, tz),
            (0.012 if is_cardinal else 0.007, 0.006, 0.034 if is_cardinal else 0.022),
            rot_deg=(0.0, math.degrees(ang), 0.0),
            mat_idx=1,
        )

    # Center pin hub + hour hand (~4:15 golden hour!) + minute hand
    add_cylinder(
        bm, (0.0, -0.048, cz), 0.014, 0.014, 0.016, segments=12, rot_deg=(90.0, 0.0, 0.0), mat_idx=1
    )
    # Hour hand pointing ~4:20 (130 deg clockwise)
    add_box(
        bm, (0.045, -0.050, cz - 0.036), (0.014, 0.005, 0.125), rot_deg=(0.0, 128.0, 0.0), mat_idx=1
    )
    # Minute hand pointing ~20 min (120 deg) or ~10 min (60 deg)
    add_box(
        bm, (0.068, -0.054, cz + 0.040), (0.009, 0.005, 0.165), rot_deg=(0.0, 58.0, 0.0), mat_idx=1
    )

    obj = build_mesh_object(ASSET_ID, bm, ["SLOT_WOOD_DESK", "SLOT_METAL_IRON"], uv_scale=2.0)
    add_pivot_empty("PIVOT_CLOCK_HOUR", (0.0, -0.050, cz), parent=obj, axis_display_size=0.06)
    add_pivot_empty("PIVOT_CLOCK_MINUTE", (0.0, -0.054, cz), parent=obj, axis_display_size=0.06)
    return obj


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
