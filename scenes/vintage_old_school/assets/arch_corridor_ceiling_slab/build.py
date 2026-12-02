"""Standalone asset builder: arch_corridor_ceiling_slab (2.40 x 12.00 x 0.24 m)."""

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

ASSET_ID = "arch_corridor_ceiling_slab"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()
    wx, dy = 2.40, 12.00

    # Upper ceiling slab (0.12 .. 0.24) — stops at y = +3.40 (world Y = 4.60)
    # to leave an open stairwell shaft at the north end instead of blocking the upper flight.
    slab_dy = 9.40
    slab_cy = -dy * 0.5 + slab_dy * 0.5  # covers local y = -6.0 .. +3.4
    add_box_bottom(bm, 0.0, slab_cy, 0.12, wx, slab_dy, 0.12, mat_idx=0)

    # Transverse corridor concrete ribs every 2.40 m along the corridor span (5 ribs: -6.0 .. +3.6)
    for iy in range(5):
        by = -dy * 0.5 + iy * 2.40
        add_box_bottom(bm, 0.0, by, 0.0, wx, 0.20, 0.12, bevel=0.006, mat_idx=0)

    return build_mesh_object(ASSET_ID, bm, ["SLOT_WALL_PLASTER"], uv_scale=0.5)


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
