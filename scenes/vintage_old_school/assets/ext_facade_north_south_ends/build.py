"""Standalone asset builder: ext_facade_north_south_ends (10.00 x 0.24 x 7.20 m)."""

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

ASSET_ID = "ext_facade_north_south_ends"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()
    wx, dy, hz = 10.00, 0.24, 7.20

    # Two-story red-brick gable end wall (0.00 .. 7.20)
    add_box_bottom(bm, 0.0, 0.0, 0.0, wx, dy, hz, mat_idx=0)

    # Inter-story belt course at z=3.52 & eaves cornice at z=7.02
    add_box_bottom(bm, 0.0, -dy * 0.5 - 0.03, 3.48, wx + 0.08, 0.06, 0.18, bevel=0.006, mat_idx=0)
    add_box_bottom(
        bm, 0.0, -dy * 0.5 - 0.04, hz - 0.22, wx + 0.12, 0.08, 0.22, bevel=0.006, mat_idx=0
    )

    # Vertical brick pilasters dividing end wall into 3 architectural bays
    for px in (-4.80, -1.60, 1.60, 4.80):
        add_box_bottom(bm, px, -dy * 0.5 - 0.03, 0.0, 0.36, 0.06, hz, bevel=0.006, mat_idx=0)

    return build_mesh_object(ASSET_ID, bm, ["SLOT_BRICK_RED"], uv_scale=0.5)


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
