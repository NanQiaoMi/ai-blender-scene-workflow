"""Standalone asset builder: ext_adjacent_school_wing (7.20 x 16.80 x 9.50 m).

Full 3D two-story red-brick & clay-tile adjacent L-wing visible through the classroom
windows and across the courtyard — zero 2D backdrop cards!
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
    add_box,
    add_box_bottom,
    build_mesh_object,
    run_build_and_save,
)

ASSET_ID = "ext_adjacent_school_wing"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()
    wx, dy = 7.20, 16.80
    wall_h = 7.20
    roof_h = 2.30

    # Main two-story red-brick volume (SLOT_BRICK_RED = index 0)
    add_box_bottom(bm, 0.0, 0.0, 0.0, wx, dy, wall_h, mat_idx=0)

    # Inter-story concrete belt course, eaves cornice & foundation plinth
    add_box_bottom(bm, 0.0, 0.0, 0.0, wx + 0.18, dy + 0.18, 0.42, bevel=0.01, mat_idx=0)
    add_box_bottom(bm, 0.0, 0.0, 3.48, wx + 0.14, dy + 0.14, 0.20, bevel=0.008, mat_idx=0)
    add_box_bottom(bm, 0.0, 0.0, wall_h - 0.22, wx + 0.18, dy + 0.18, 0.22, bevel=0.008, mat_idx=0)

    # 6 courtyard-facing (+X) bays on BOTH floors: brick pilasters, sills & multi-pane windows
    num_bays = 6
    bay_w = dy / num_bays
    for i in range(num_bays + 1):
        py = -dy * 0.5 + i * bay_w
        add_box_bottom(bm, wx * 0.5 + 0.04, py, 0.0, 0.08, 0.34, wall_h, bevel=0.006, mat_idx=0)

    for floor_idx in range(2):
        fz = floor_idx * 3.60
        for bay in range(num_bays):
            cy = -dy * 0.5 + (bay + 0.5) * bay_w
            ow, oh = 1.76, 1.76
            # Glazed window pane slightly proud of recessed reveal (SLOT_GLASS_CLEAR = index 1)
            add_box_bottom(bm, wx * 0.5 + 0.015, cy, fz + 0.88, 0.03, ow, oh, mat_idx=1)
            # Outer window trim + 2x3 mullions + concrete sill & lintel
            add_box_bottom(
                bm, wx * 0.5 + 0.06, cy, fz + 0.78, 0.12, ow + 0.16, 0.11, bevel=0.005, mat_idx=0
            )
            add_box_bottom(
                bm, wx * 0.5 + 0.04, cy, fz + 2.64, 0.08, ow + 0.20, 0.14, bevel=0.005, mat_idx=0
            )
            for dy_m in (-0.44, 0.0, 0.44):
                add_box_bottom(
                    bm, wx * 0.5 + 0.035, cy + dy_m, fz + 0.88, 0.045, 0.04, oh, mat_idx=0
                )
            for dz_m in (0.45, 0.90, 1.32):
                add_box_bottom(
                    bm, wx * 0.5 + 0.035, cy, fz + 0.88 + dz_m, 0.045, ow, 0.04, mat_idx=0
                )

    # Full 3D double-pitched overhanging clay-tile roof (z = 7.20 .. 9.50)
    roof_wx = wx + 1.10
    roof_dy = dy + 0.90
    half_x = roof_wx * 0.5
    slope_len = math.hypot(half_x, roof_h)
    pitch_deg = math.degrees(math.atan2(roof_h, half_x))
    for side in (-1.0, 1.0):
        add_box(
            bm,
            (side * half_x * 0.5, 0.0, wall_h + roof_h * 0.5),
            (slope_len + 0.15, roof_dy, 0.16),
            rot_deg=(0.0, side * pitch_deg, 0.0),
            bevel=0.01,
            mat_idx=0,
        )
    # Ridge beam
    add_box_bottom(
        bm, 0.0, 0.0, wall_h + roof_h - 0.08, 0.34, roof_dy + 0.06, 0.26, bevel=0.02, mat_idx=0
    )

    return build_mesh_object(ASSET_ID, bm, ["SLOT_BRICK_RED", "SLOT_GLASS_CLEAR"], uv_scale=0.45)


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
