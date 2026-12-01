"""Standalone asset builder: ext_facade_east_l2_wall (0.24 x 12.24 x 3.60 m)."""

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

ASSET_ID = "ext_facade_east_l2_wall"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()
    wx, dy, hz = 0.24, 12.24, 3.60
    sill_z, head_z = 1.05, 2.75

    # East L2 corridor facade with 5 open/glazed corridor gallery bays
    add_box_bottom(bm, 0.0, 0.0, 0.0, wx, dy, sill_z, mat_idx=0)
    add_box_bottom(bm, 0.0, 0.0, head_z, wx, dy, hz - head_z, mat_idx=0)
    for i in range(6):
        py = -6.0 + i * 2.40
        pw = 0.42 if i in (0, 5) else 0.56
        pc = py + (0.09 if i == 0 else (-0.09 if i == 5 else 0.0))
        add_box_bottom(bm, 0.0, pc, sill_z, wx, pw, head_z - sill_z, mat_idx=0)

    return build_mesh_object(ASSET_ID, bm, ["SLOT_BRICK_RED"], uv_scale=0.5)


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
