"""Standalone asset builder: arch_corridor_exit_double_door (1.60 x 0.24 x 2.35 m)."""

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
    add_pivot_empty,
    build_mesh_object,
    run_build_and_save,
)

ASSET_ID = "arch_corridor_exit_double_door"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()
    wx, dy, hz = 1.60, 0.24, 2.35
    jamb = 0.075

    # Outer timber double-door frame (SLOT_WOOD_DESK = index 0)
    for sx in (-1.0, 1.0):
        add_box_bottom(
            bm, sx * (wx * 0.5 - jamb * 0.5), 0.0, 0.0, jamb, dy, hz, bevel=0.004, mat_idx=0
        )
    add_box_bottom(bm, 0.0, 0.0, hz - jamb, wx, dy, jamb, bevel=0.004, mat_idx=0)

    # Twin half-glazed wooden exit door leaves
    leaf_w = (wx - 2 * jamb - 0.012) * 0.5
    leaf_h = hz - jamb - 0.01
    for sx in (-1.0, 1.0):
        lx = sx * (leaf_w * 0.5 + 0.004)
        # Perimeter leaf stiles & rails
        for side in (-1.0, 1.0):
            add_box_bottom(
                bm,
                lx + side * (leaf_w * 0.5 - 0.05),
                0.0,
                0.0,
                0.10,
                0.055,
                leaf_h,
                bevel=0.003,
                mat_idx=0,
            )
        add_box_bottom(bm, lx, 0.0, 0.0, leaf_w, 0.055, 0.92, bevel=0.003, mat_idx=0)
        add_box_bottom(bm, lx, 0.0, leaf_h - 0.12, leaf_w, 0.055, 0.12, bevel=0.003, mat_idx=0)
        # Upper 4-pane glass + muntins (SLOT_GLASS_CLEAR = index 1)
        win_h = leaf_h - 0.12 - 0.92
        add_box_bottom(bm, lx, 0.0, 0.92, leaf_w - 0.18, 0.008, win_h, mat_idx=1)
        add_box_bottom(bm, lx, 0.0, 0.92, 0.025, 0.04, win_h, mat_idx=0)
        add_box_bottom(bm, lx, 0.0, 0.92 + win_h * 0.5, leaf_w - 0.18, 0.04, 0.025, mat_idx=0)
        # Vertical pull handle bar
        add_box_bottom(
            bm, lx - sx * (leaf_w * 0.36), -0.045, 0.96, 0.020, 0.032, 0.24, bevel=0.003, mat_idx=0
        )

    obj = build_mesh_object(ASSET_ID, bm, ["SLOT_WOOD_DESK", "SLOT_GLASS_CLEAR"], uv_scale=1.0)
    add_pivot_empty("PIVOT_DOOR_HINGE", (-0.78, 0.0, 1.15), parent=obj)
    return obj


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
