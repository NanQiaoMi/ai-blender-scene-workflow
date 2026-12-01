"""Standalone asset builder: arch_wall_back_solid (7.20 x 0.24 x 3.60 m)."""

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

ASSET_ID = "arch_wall_back_solid"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()
    wx, dy, hz = 7.20, 0.24, 3.60
    dado_h = 1.22

    # Lower dado skirt & upper lime plaster
    add_box_bottom(bm, 0.0, 0.0, 0.0, wx, dy, dado_h, mat_idx=1)
    add_box_bottom(bm, 0.0, 0.0, dado_h, wx, dy, hz - dado_h, mat_idx=0)

    # Dado rail & skirting facing interior (+Y)
    add_box_bottom(
        bm, 0.0, dy * 0.5 + 0.012, dado_h - 0.03, wx, 0.024, 0.055, bevel=0.004, mat_idx=1
    )
    add_box_bottom(bm, 0.0, dy * 0.5 + 0.01, 0.0, wx, 0.02, 0.11, bevel=0.003, mat_idx=1)

    # Rear classroom chalk/bulletin strip molding
    add_box_bottom(bm, 0.0, dy * 0.5 + 0.018, 1.32, 3.20, 0.035, 1.15, bevel=0.006, mat_idx=1)

    return build_mesh_object(ASSET_ID, bm, ["SLOT_WALL_PLASTER", "SLOT_DADO_GREEN"], uv_scale=0.5)


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
