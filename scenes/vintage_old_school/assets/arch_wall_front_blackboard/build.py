"""Standalone asset builder: arch_wall_front_blackboard (7.20 x 0.24 x 3.60 m).

Includes dado rail trim, skirting baseboard, and a 1980s Bakelite wall electrical
switchboard panel (rotary fan speed controller + twin toggle switches + vertical conduit).
"""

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
    add_cylinder,
    build_mesh_object,
    run_build_and_save,
)

ASSET_ID = "arch_wall_front_blackboard"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()
    wx, dy, hz = 7.20, 0.24, 3.60
    dado_h = 1.22

    # Lower muted-green painted dado skirt (SLOT_DADO_GREEN = index 1)
    add_box_bottom(bm, 0.0, 0.0, 0.0, wx, dy, dado_h, mat_idx=1)

    # Upper aged lime plaster wall (SLOT_WALL_PLASTER = index 0)
    add_box_bottom(bm, 0.0, 0.0, dado_h, wx, dy, hz - dado_h, mat_idx=0)

    # Protruding dado rail molding & skirting baseboard facing classroom (-Y)
    add_box_bottom(
        bm, 0.0, -dy * 0.5 - 0.012, dado_h - 0.03, wx, 0.024, 0.055, bevel=0.004, mat_idx=1
    )
    add_box_bottom(bm, 0.0, -dy * 0.5 - 0.01, 0.0, wx, 0.02, 0.11, bevel=0.003, mat_idx=1)

    # 1980s Bakelite electrical switchboard + conduit near front classroom door (x = +3.32)
    sx, sy = 3.32, -dy * 0.5
    add_box_bottom(bm, sx, sy - 0.018, 1.32, 0.15, 0.028, 0.24, bevel=0.004, mat_idx=2)
    # Rotary ceiling-fan speed dial + twin rocker light switches
    add_cylinder(
        bm,
        (sx, sy - 0.036, 1.48),
        0.022,
        0.020,
        0.020,
        segments=12,
        rot_deg=(90.0, 0.0, 0.0),
        mat_idx=3,
    )
    for tx in (sx - 0.032, sx + 0.032):
        add_box_bottom(bm, tx, sy - 0.036, 1.36, 0.024, 0.014, 0.036, bevel=0.002, mat_idx=0)
    # Surface-mounted metal conduit running straight up to ceiling
    add_cylinder(bm, (sx, sy - 0.012, 2.55), 0.010, 0.010, 1.98, segments=8, mat_idx=3)

    return build_mesh_object(
        ASSET_ID,
        bm,
        ["SLOT_WALL_PLASTER", "SLOT_DADO_GREEN", "SLOT_WOOD_DESK", "SLOT_METAL_IRON"],
        uv_scale=0.5,
    )


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
