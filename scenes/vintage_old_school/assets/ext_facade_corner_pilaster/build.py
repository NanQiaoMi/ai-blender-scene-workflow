"""Standalone asset builder: ext_facade_corner_pilaster (0.42 x 0.42 x 7.20 m)."""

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

ASSET_ID = "ext_facade_corner_pilaster"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()
    wx, dy, hz = 0.42, 0.42, 7.20

    # Main brick corner pier shaft (SLOT_BRICK_RED = index 0)
    add_box_bottom(bm, 0.0, 0.0, 0.0, wx - 0.06, dy - 0.06, hz, bevel=0.008, mat_idx=0)
    # Concrete base plinth, mid-story belt cap & upper capital (SLOT_CONCRETE_AGED = index 1)
    add_box_bottom(bm, 0.0, 0.0, 0.0, wx, dy, 0.48, bevel=0.008, mat_idx=1)
    add_box_bottom(bm, 0.0, 0.0, 3.48, wx, dy, 0.22, bevel=0.008, mat_idx=1)
    add_box_bottom(bm, 0.0, 0.0, hz - 0.28, wx + 0.04, dy + 0.04, 0.28, bevel=0.008, mat_idx=1)

    return build_mesh_object(ASSET_ID, bm, ["SLOT_BRICK_RED", "SLOT_CONCRETE_AGED"], uv_scale=0.8)


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
