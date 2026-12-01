"""Standalone asset builder: yard_pingpong_table_concrete (1.52 x 2.74 x 0.76 m)."""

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

ASSET_ID = "yard_pingpong_table_concrete"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()
    wx, dy, hz = 1.52, 2.74, 0.76

    # Two sturdy red-brick masonry support pedestal walls (SLOT_BRICK_RED = index 1)
    for sy in (-0.82, 0.82):
        add_box_bottom(bm, 0.0, sy, 0.0, 1.05, 0.24, hz - 0.075, bevel=0.008, mat_idx=1)

    # Thick smooth precast concrete ping-pong tabletop slab (SLOT_CONCRETE_AGED = index 0)
    add_box_bottom(bm, 0.0, 0.0, hz - 0.075, wx, dy, 0.075, bevel=0.008, mat_idx=0)

    # Central precast concrete net wall & end net posts
    add_box_bottom(bm, 0.0, 0.0, hz, wx + 0.08, 0.032, 0.145, bevel=0.005, mat_idx=0)

    return build_mesh_object(ASSET_ID, bm, ["SLOT_CONCRETE_AGED", "SLOT_BRICK_RED"], uv_scale=0.8)


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
