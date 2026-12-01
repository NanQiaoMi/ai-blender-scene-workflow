"""Standalone asset builder: yard_guard_booth_small (3.20 x 2.80 x 2.95 m)."""

from __future__ import annotations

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

ASSET_ID = "yard_guard_booth_small"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()
    wx, dy = 3.20, 2.80

    # Small red-brick school gatehouse / guard booth (0.00 .. 2.35)
    add_box_bottom(bm, 0.0, 0.0, 0.0, wx + 0.14, dy + 0.14, 0.18, bevel=0.008, mat_idx=0)
    add_box_bottom(bm, 0.0, 0.0, 0.18, wx, dy, 2.18, bevel=0.006, mat_idx=0)
    # Front ticket/check-in window sill & trim facing -Y
    add_box_bottom(bm, 0.0, -dy * 0.5 - 0.05, 0.98, 1.36, 0.12, 0.08, bevel=0.005, mat_idx=0)
    add_box_bottom(bm, 0.0, -dy * 0.5 - 0.03, 1.06, 1.24, 0.05, 0.96, bevel=0.004, mat_idx=0)

    # Overhanging pitched clay-tile roof (2.36 .. 2.95)
    for side in (-1.0, 1.0):
        add_box(
            bm,
            (0.0, side * 0.85, 2.66),
            (wx + 0.55, 1.85, 0.12),
            rot_deg=(side * 19.0, 0.0, 0.0),
            bevel=0.01,
            mat_idx=0,
        )
    add_box_bottom(bm, 0.0, 0.0, 2.85, wx + 0.58, 0.18, 0.12, bevel=0.015, mat_idx=0)

    return build_mesh_object(ASSET_ID, bm, ["SLOT_BRICK_RED"], uv_scale=0.6)


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
