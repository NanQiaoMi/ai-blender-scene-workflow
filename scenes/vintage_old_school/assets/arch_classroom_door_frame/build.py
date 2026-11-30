"""Standalone asset builder: arch_classroom_door_frame (0.24 x 2.40 x 3.60 m)."""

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
    build_mesh_object,
    run_build_and_save,
)

ASSET_ID = "arch_classroom_door_frame"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()
    wx, dy, hz = 0.24, 2.40, 3.60
    door_w, door_h = 1.02, 2.16
    dado_h = 1.22
    pier_y = (dy - door_w) * 0.5  # 0.69 m each side

    # Left & right wall piers split at dado height
    for sign in (-1.0, 1.0):
        py = sign * (door_w * 0.5 + pier_y * 0.5)
        add_box_bottom(bm, 0.0, py, 0.0, wx, pier_y, dado_h, mat_idx=1)
        add_box_bottom(bm, 0.0, py, dado_h, wx, pier_y, hz - dado_h, mat_idx=0)
        # Dado rail & skirting on both sides
        for side_x in (-wx * 0.5 - 0.01, wx * 0.5 + 0.01):
            add_box_bottom(
                bm, side_x, py, dado_h - 0.03, 0.02, pier_y, 0.05, bevel=0.003, mat_idx=1
            )
            add_box_bottom(bm, side_x, py, 0.0, 0.02, pier_y, 0.11, bevel=0.003, mat_idx=1)

    # Lintel above doorway (z = 2.68 .. 3.60) leaving transom window gap at z = 2.16 .. 2.68
    add_box_bottom(bm, 0.0, 0.0, 2.68, wx, door_w, hz - 2.68, mat_idx=0)

    # Wooden door jamb & architrave casing (SLOT_WOOD_DESK = index 2)
    jamb_t = 0.055
    for sign in (-1.0, 1.0):
        add_box_bottom(
            bm,
            0.0,
            sign * (door_w * 0.5 - jamb_t * 0.5),
            0.0,
            wx + 0.03,
            jamb_t,
            2.68,
            bevel=0.004,
            mat_idx=2,
        )
    # Transom horizontal bar & head frame
    add_box_bottom(bm, 0.0, 0.0, door_h, wx + 0.03, door_w, 0.06, bevel=0.004, mat_idx=2)
    add_box_bottom(bm, 0.0, 0.0, 2.63, wx + 0.03, door_w, 0.05, bevel=0.004, mat_idx=2)

    return build_mesh_object(
        ASSET_ID,
        bm,
        ["SLOT_WALL_PLASTER", "SLOT_DADO_GREEN", "SLOT_WOOD_DESK"],
        uv_scale=0.6,
    )


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
