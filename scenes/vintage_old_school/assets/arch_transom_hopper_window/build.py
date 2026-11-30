"""Standalone asset builder: arch_transom_hopper_window (0.08 x 1.80 x 0.48 m)."""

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

ASSET_ID = "arch_transom_hopper_window"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()
    wx, dy, hz = 0.08, 1.80, 0.48
    rail = 0.045
    mull = 0.024

    # Outer hopper frame (SLOT_WOOD_DESK = index 0)
    add_box_bottom(bm, 0.0, 0.0, 0.0, wx, dy, rail, bevel=0.003, mat_idx=0)
    add_box_bottom(bm, 0.0, 0.0, hz - rail, wx, dy, rail, bevel=0.003, mat_idx=0)
    for sign in (-1.0, 1.0):
        add_box_bottom(
            bm,
            0.0,
            sign * (dy * 0.5 - rail * 0.5),
            rail,
            wx,
            rail,
            hz - 2 * rail,
            bevel=0.003,
            mat_idx=0,
        )

    # 3-pane vertical mullions
    inner_y = dy - 2 * rail
    for frac in (-1.0 / 6.0, 1.0 / 6.0):
        add_box_bottom(
            bm,
            0.0,
            inner_y * frac,
            rail,
            wx * 0.65,
            mull,
            hz - 2 * rail,
            bevel=0.002,
            mat_idx=0,
        )

    # Glass sheet (SLOT_GLASS_CLEAR = index 1)
    add_box_bottom(bm, 0.0, 0.0, rail * 0.8, 0.008, dy - 1.6 * rail, hz - 1.6 * rail, mat_idx=1)

    obj = build_mesh_object(ASSET_ID, bm, ["SLOT_WOOD_DESK", "SLOT_GLASS_CLEAR"], uv_scale=1.2)
    add_pivot_empty("PIVOT_WINDOW_TRANSOM", (0.0, 0.0, 0.24), parent=obj)
    return obj


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
