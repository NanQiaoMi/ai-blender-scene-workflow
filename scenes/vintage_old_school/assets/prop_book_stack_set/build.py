"""Standalone asset builder: prop_book_stack_set (0.28 x 0.20 x 0.14 m)."""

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

ASSET_ID = "prop_book_stack_set"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()
    # Stack of 4 slightly rotated vintage textbooks & exercise notebooks
    books = [
        (0.0, 0.0, 0.0, 0.27, 0.195, 0.036, 2.0),
        (0.005, -0.004, 0.036, 0.255, 0.185, 0.032, -5.5),
        (-0.006, 0.005, 0.068, 0.245, 0.180, 0.034, 4.0),
        (0.004, 0.002, 0.102, 0.220, 0.165, 0.026, -8.5),
    ]
    for cx, cy, zb, bw, bd, bh, yaw in books:
        add_box_bottom(bm, cx, cy, zb, bw, bd, bh, rot_deg=(0.0, 0.0, yaw), bevel=0.003, mat_idx=0)

    return build_mesh_object(ASSET_ID, bm, ["SLOT_WOOD_DESK"], uv_scale=3.0)


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
