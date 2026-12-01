"""Standalone asset builder: prop_fire_extinguisher_box (0.24 x 0.56 x 0.72 m)."""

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

ASSET_ID = "prop_fire_extinguisher_box"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()
    wx, dy, hz = 0.24, 0.56, 0.72

    # Painted sheet-metal fire hydrant / extinguisher wall cabinet
    add_box_bottom(bm, 0.0, 0.0, 0.0, wx, dy, hz, bevel=0.006, mat_idx=0)
    # Recessed front door panel + vertical latch handle
    add_box_bottom(
        bm, -wx * 0.5 - 0.008, 0.0, 0.04, 0.016, dy - 0.07, hz - 0.08, bevel=0.003, mat_idx=0
    )
    add_box_bottom(bm, -wx * 0.5 - 0.024, 0.21, 0.30, 0.018, 0.022, 0.12, bevel=0.002, mat_idx=0)

    return build_mesh_object(ASSET_ID, bm, ["SLOT_METAL_IRON"], uv_scale=2.0)


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
