"""Standalone asset builder: prop_open_textbook (0.38 x 0.27 x 0.045 m).

Detailed open school textbook resting slightly atop an exercise notebook (作业本) with
layered arched page blocks, spine valley, and a red ribbon bookmark.
"""

from __future__ import annotations

import math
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

ASSET_ID = "prop_open_textbook"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()
    wx, dy = 0.36, 0.25

    # 1. Closed vintage blue/green-cover exercise notebook (作业本) tucked underneath (-x, -y)
    add_box_bottom(
        bm, -0.06, -0.02, 0.0, 0.19, 0.25, 0.008, rot_deg=(0.0, 0.0, -11.0), bevel=0.001, mat_idx=2
    )
    add_box_bottom(
        bm, -0.06, -0.02, 0.002, 0.184, 0.242, 0.005, rot_deg=(0.0, 0.0, -11.0), mat_idx=0
    )

    # 2. Open textbook dark cover boards elevated atop the notebook edge
    z0 = 0.008
    add_box_bottom(bm, -wx * 0.25, 0.0, z0, wx * 0.50, dy, 0.005, bevel=0.001, mat_idx=1)
    add_box_bottom(bm, wx * 0.25, 0.0, z0, wx * 0.50, dy, 0.005, bevel=0.001, mat_idx=1)

    # Gently arched left & right open page blocks forming a natural spine valley (mat_idx=0 paper)
    segs = 8
    half_w = wx * 0.47
    for side in (-1.0, 1.0):
        for i in range(segs):
            u0 = i / segs
            u1 = (i + 1) / segs
            um = 0.5 * (u0 + u1)
            seg_w = (half_w / segs) * 1.04
            px = side * (0.006 + um * half_w)
            arch_h = 0.012 + 0.020 * math.sin(um * math.pi * 0.85)
            tilt = side * math.degrees(
                math.atan2(0.020 * math.pi * 0.85 * math.cos(um * math.pi * 0.85), half_w)
            )
            add_box_bottom(
                bm,
                px,
                0.0,
                z0 + 0.004,
                seg_w,
                dy - 0.012,
                arch_h,
                rot_deg=(0.0, -tilt * 0.35, 0.0),
                mat_idx=0,
            )

    # 3. Red silk ribbon bookmark draped down from spine (mat_idx=3 -> red cloth)
    add_box_bottom(bm, 0.008, -0.02, z0 + 0.016, 0.010, dy + 0.035, 0.003, mat_idx=3)

    return build_mesh_object(
        ASSET_ID,
        bm,
        ["SLOT_WALL_PLASTER", "SLOT_WOOD_DESK", "SLOT_DADO_GREEN", "SLOT_FABRIC_CURTAIN"],
        uv_scale=3.0,
    )


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
