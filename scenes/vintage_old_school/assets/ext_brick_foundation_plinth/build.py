"""Standalone asset builder: ext_brick_foundation_plinth (10.20 x 12.60 x 0.45 m)."""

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

ASSET_ID = "ext_brick_foundation_plinth"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()
    wx, dy, _hz = 10.20, 12.60, 0.45

    # Stepped concrete apron base (0.00 .. 0.14) + red-brick foundation skirt (0.14 .. 0.38)
    add_box_bottom(bm, 0.0, 0.0, 0.0, wx + 0.36, dy + 0.36, 0.14, bevel=0.01, mat_idx=1)
    add_box_bottom(bm, 0.0, 0.0, 0.14, wx, dy, 0.25, bevel=0.008, mat_idx=0)
    # Concrete drip water-table coping at top (0.39 .. 0.45)
    add_box_bottom(bm, 0.0, 0.0, 0.39, wx + 0.08, dy + 0.08, 0.06, bevel=0.008, mat_idx=1)

    return build_mesh_object(ASSET_ID, bm, ["SLOT_BRICK_RED", "SLOT_CONCRETE_AGED"], uv_scale=0.5)


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
