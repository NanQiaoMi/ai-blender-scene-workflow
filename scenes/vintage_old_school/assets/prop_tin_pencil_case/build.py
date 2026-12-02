"""Standalone asset builder: prop_tin_pencil_case (0.28 x 0.15 x 0.075 m).

Detailed 1980s student stationery set: hinged green tin pencil box (`PIVOT_PENCIL_LID`),
fountain pen (钢笔) with brass clip/ring, wooden 20 cm ruler, white rubber eraser,
and square vintage glass ink bottle (墨水瓶) with screw cap resting beside the case.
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
    add_box_bottom,
    add_cylinder,
    add_pivot_empty,
    build_mesh_object,
    run_build_and_save,
)

ASSET_ID = "prop_tin_pencil_case"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()
    wx, dy = 0.21, 0.08

    # 1. Hinged embossed tin pencil case (SLOT_METAL_IRON = 0)
    add_box_bottom(bm, 0.0, 0.0, 0.0, wx, dy, 0.024, bevel=0.005, bevel_segments=2, mat_idx=0)
    add_box_bottom(
        bm, 0.0, 0.0, 0.023, wx + 0.004, dy + 0.004, 0.011, bevel=0.004, bevel_segments=2, mat_idx=0
    )
    add_box_bottom(bm, 0.0, 0.0, 0.034, wx - 0.024, dy - 0.020, 0.003, bevel=0.001, mat_idx=2)
    for hx in (-0.065, 0.065):
        add_cylinder(
            bm,
            (hx, dy * 0.5 + 0.002, 0.024),
            0.003,
            0.003,
            0.022,
            segments=8,
            rot_deg=(0.0, 90.0, 0.0),
            mat_idx=0,
        )

    # 2. Classic 1980s hero fountain pen (钢笔) with brass trim resting at y = -0.064
    px, py = -0.015, -0.064
    add_cylinder(
        bm, (px, py, 0.007), 0.0062, 0.0052, 0.135, segments=12, rot_deg=(0.0, 90.0, 5.0), mat_idx=1
    )
    add_cylinder(
        bm,
        (px + 0.018, py + 0.0015, 0.007),
        0.0068,
        0.0068,
        0.006,
        segments=12,
        rot_deg=(0.0, 90.0, 5.0),
        mat_idx=2,
    )
    add_box_bottom(bm, px + 0.042, py + 0.003, 0.013, 0.036, 0.003, 0.0025, mat_idx=2)

    # 3. Wooden 20 cm school ruler + white rubber eraser in front of case
    add_box_bottom(bm, 0.005, -0.095, 0.0, 0.195, 0.026, 0.004, rot_deg=(0.0, 0.0, -3.0), mat_idx=3)
    add_box_bottom(
        bm,
        -0.088,
        -0.064,
        0.0,
        0.036,
        0.018,
        0.011,
        rot_deg=(0.0, 0.0, 14.0),
        bevel=0.002,
        mat_idx=4,
    )

    # 4. Square vintage glass ink bottle (墨水瓶) with Bakelite screw cap at x = +0.136
    ix, iy = 0.136, -0.015
    add_box_bottom(bm, ix, iy, 0.0, 0.042, 0.042, 0.046, bevel=0.004, mat_idx=1)
    add_cylinder(bm, (ix, iy, 0.052), 0.014, 0.014, 0.014, segments=14, mat_idx=1)
    add_cylinder(bm, (ix, iy, 0.062), 0.016, 0.016, 0.016, segments=14, mat_idx=1)

    obj = build_mesh_object(
        ASSET_ID,
        bm,
        [
            "SLOT_METAL_IRON",
            "SLOT_CHALKBOARD",
            "SLOT_METAL_IRON",
            "SLOT_WOOD_DESK",
            "SLOT_WALL_PLASTER",
        ],
        uv_scale=4.0,
    )
    add_pivot_empty("PIVOT_PENCIL_LID", (0.0, 0.04, 0.025), parent=obj, axis_display_size=0.04)
    return obj


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
