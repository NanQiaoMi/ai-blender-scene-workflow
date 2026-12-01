"""Standalone asset builder: arch_corridor_floor_terrazzo (2.40 x 12.00 x 0.14 m)."""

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

ASSET_ID = "arch_corridor_floor_terrazzo"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()
    wx, dy = 2.40, 12.00

    # Structural concrete sub-slab (0.00 .. 0.11)
    add_box_bottom(bm, 0.0, 0.0, 0.0, wx, dy, 0.11, mat_idx=0)

    # Classic Chinese terrazzo floor tiles (2x10 grid of 1.20 x 1.20 m brass-divided slabs)
    tile = 1.20
    seam = 0.005
    for ix in range(2):
        for iy in range(10):
            tx = -wx * 0.5 + (ix + 0.5) * tile
            ty = -dy * 0.5 + (iy + 0.5) * tile
            add_box_bottom(
                bm,
                tx,
                ty,
                0.11,
                tile - seam,
                tile - seam,
                0.030,
                bevel=0.002,
                mat_idx=0,
            )

    return build_mesh_object(ASSET_ID, bm, ["SLOT_TERRAZZO_FLOOR"], uv_scale=0.5)


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
