"""Standalone asset builder: arch_floor_plank_bay (7.20 x 9.60 x 0.12 m)."""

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

ASSET_ID = "arch_floor_plank_bay"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()
    wx, dy, _hz = 7.20, 9.60, 0.12

    # Structural subfloor slab (0.095 m thick)
    add_box_bottom(bm, 0.0, 0.0, 0.0, wx, dy, 0.095, mat_idx=0)

    # Individual beveled wooden floorboards running along Y (36 planks across 7.20 m)
    plank_w = 0.20
    seam = 0.004
    num_planks = int(round(wx / plank_w))
    for ix in range(num_planks):
        px = -wx * 0.5 + (ix + 0.5) * plank_w
        # Staggered butt joints per row for vintage authenticity
        joint_y = ((ix % 3) - 1) * 1.4
        seg1_len = (dy * 0.5 + joint_y) - seam
        seg2_len = (dy * 0.5 - joint_y) - seam
        if seg1_len > 0.2:
            add_box_bottom(
                bm,
                px,
                -dy * 0.5 + seg1_len * 0.5,
                0.095,
                plank_w - seam,
                seg1_len,
                0.025,
                bevel=0.002,
                mat_idx=0,
            )
        if seg2_len > 0.2:
            add_box_bottom(
                bm,
                px,
                dy * 0.5 - seg2_len * 0.5,
                0.095,
                plank_w - seam,
                seg2_len,
                0.025,
                bevel=0.002,
                mat_idx=0,
            )

    return build_mesh_object(ASSET_ID, bm, ["SLOT_WOOD_FLOOR"], uv_scale=0.65)


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
