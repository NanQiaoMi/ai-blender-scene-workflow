"""Standalone asset builder: ext_window_concrete_sill (0.34 x 1.96 x 0.14 m)."""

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

ASSET_ID = "ext_window_concrete_sill"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()
    wx, dy, hz = 0.34, 1.96, 0.14

    # Weathered precast concrete exterior sill with drip-edge bevel
    add_box_bottom(bm, 0.0, 0.0, 0.0, wx, dy, hz * 0.65, bevel=0.006, mat_idx=0)
    add_box_bottom(
        bm, 0.02, 0.0, hz * 0.65, wx - 0.04, dy - 0.04, hz * 0.35, bevel=0.005, mat_idx=0
    )

    return build_mesh_object(ASSET_ID, bm, ["SLOT_CONCRETE_AGED"], uv_scale=1.5)


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
