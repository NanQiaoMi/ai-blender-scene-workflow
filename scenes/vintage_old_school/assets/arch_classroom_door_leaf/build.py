"""Standalone asset builder: arch_classroom_door_leaf (0.06 x 0.96 x 2.12 m)."""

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

ASSET_ID = "arch_classroom_door_leaf"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()
    wx, dy, hz = 0.06, 0.96, 2.12
    stile = 0.11

    # Left & right vertical stiles (SLOT_WOOD_DESK = index 0)
    for sign in (-1.0, 1.0):
        add_box_bottom(
            bm,
            0.0,
            sign * (dy * 0.5 - stile * 0.5),
            0.0,
            wx,
            stile,
            hz,
            bevel=0.004,
            mat_idx=0,
        )

    inner_y = dy - 2 * stile
    # Bottom rail, lock rail (z=0.95..1.10), top rail
    add_box_bottom(bm, 0.0, 0.0, 0.0, wx, inner_y, 0.18, bevel=0.003, mat_idx=0)
    add_box_bottom(bm, 0.0, 0.0, 0.95, wx, inner_y, 0.14, bevel=0.003, mat_idx=0)
    add_box_bottom(bm, 0.0, 0.0, hz - 0.13, wx, inner_y, 0.13, bevel=0.003, mat_idx=0)

    # Recessed lower wooden panel + center mullion
    add_box_bottom(bm, 0.0, 0.0, 0.18, wx * 0.45, inner_y, 0.77, mat_idx=0)
    add_box_bottom(bm, 0.0, 0.0, 0.18, wx * 0.82, 0.065, 0.77, bevel=0.003, mat_idx=0)

    # Upper 4-pane glass window with cross muntins (z = 1.09 .. 1.99)
    win_h = hz - 0.13 - 1.09
    add_box_bottom(bm, 0.0, 0.0, 1.09, 0.008, inner_y, win_h, mat_idx=1)
    add_box_bottom(bm, 0.0, 0.0, 1.09, wx * 0.65, 0.025, win_h, bevel=0.002, mat_idx=0)
    add_box_bottom(
        bm, 0.0, 0.0, 1.09 + win_h * 0.5 - 0.012, wx * 0.65, inner_y, 0.025, bevel=0.002, mat_idx=0
    )

    # Brass door lever handles on both sides at y = +0.38, z = 1.02
    for side in (-1.0, 1.0):
        add_box_bottom(
            bm, side * (wx * 0.5 + 0.008), 0.38, 0.94, 0.012, 0.045, 0.16, bevel=0.002, mat_idx=0
        )
        add_cylinder(
            bm,
            (side * (wx * 0.5 + 0.032), 0.38, 1.02),
            0.011,
            0.011,
            0.055,
            segments=10,
            rot_deg=(0.0, 90.0, 0.0),
            mat_idx=0,
        )
        add_box_bottom(
            bm, side * (wx * 0.5 + 0.055), 0.34, 1.01, 0.016, 0.11, 0.022, bevel=0.003, mat_idx=0
        )

    obj = build_mesh_object(ASSET_ID, bm, ["SLOT_WOOD_DESK", "SLOT_GLASS_CLEAR"], uv_scale=1.0)
    add_pivot_empty("PIVOT_DOOR_HINGE", (0.0, -0.48, 1.06), parent=obj)
    return obj


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
