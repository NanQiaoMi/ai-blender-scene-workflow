"""Standalone asset builder: site_stone_walkway (3.40 x 16.50 x 0.08 m)."""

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

ASSET_ID = "site_stone_walkway"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()
    wx, dy = 3.40, 16.50

    # Precast concrete flagstone pavers with side curb strips
    num_rows = 15
    row_d = dy / num_rows
    for r in range(num_rows):
        ry = -dy * 0.5 + (r + 0.5) * row_d
        for c in range(3):
            cx = -wx * 0.5 + 0.22 + (c + 0.5) * ((wx - 0.44) / 3.0)
            add_box_bottom(
                bm, cx, ry, 0.0, (wx - 0.52) / 3.0, row_d - 0.025, 0.06, bevel=0.006, mat_idx=0
            )
    for sx in (-wx * 0.5 + 0.09, wx * 0.5 - 0.09):
        add_box_bottom(bm, sx, 0.0, 0.0, 0.18, dy, 0.08, bevel=0.008, mat_idx=0)

    return build_mesh_object(ASSET_ID, bm, ["SLOT_CONCRETE_AGED"], uv_scale=0.5)


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
