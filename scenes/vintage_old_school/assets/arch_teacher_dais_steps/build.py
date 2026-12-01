"""Standalone asset builder: arch_teacher_dais_steps (4.60 x 1.50 x 0.26 m)."""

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

ASSET_ID = "arch_teacher_dais_steps"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()
    wx, dy, _hz = 4.60, 1.50, 0.26

    # Lower full-footprint wooden step tier (z = 0.00 .. 0.13)
    add_box_bottom(bm, 0.0, 0.0, 0.0, wx, dy, 0.11, bevel=0.004, mat_idx=0)
    # Overhanging nosing lip on lower step
    add_box_bottom(bm, 0.0, 0.0, 0.11, wx + 0.03, dy + 0.03, 0.022, bevel=0.004, mat_idx=0)

    # Upper main teacher dais platform (recessed 0.28 m from front -Y & sides)
    upper_wx = wx - 0.50
    upper_dy = dy - 0.28
    upper_cy = 0.14
    add_box_bottom(bm, 0.0, upper_cy, 0.13, upper_wx, upper_dy, 0.105, bevel=0.004, mat_idx=0)

    # Plank top deck on upper dais (z = 0.235 .. 0.26)
    num_planks = 8
    plank_d = upper_dy / num_planks
    for iy in range(num_planks):
        py = upper_cy - upper_dy * 0.5 + (iy + 0.5) * plank_d
        add_box_bottom(
            bm,
            0.0,
            py,
            0.235,
            upper_wx + 0.03,
            plank_d - 0.004,
            0.025,
            bevel=0.003,
            mat_idx=0,
        )

    return build_mesh_object(ASSET_ID, bm, ["SLOT_WOOD_FLOOR"], uv_scale=0.8)


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
