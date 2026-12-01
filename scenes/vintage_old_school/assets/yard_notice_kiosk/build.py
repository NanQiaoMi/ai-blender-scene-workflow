"""Standalone asset builder: yard_notice_kiosk (2.40 x 0.55 x 2.35 m)."""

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

ASSET_ID = "yard_notice_kiosk"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()
    wx = 2.40

    # Twin timber support posts with concrete footings (SLOT_WOOD_DESK = index 0)
    for sx in (-1.02, 1.02):
        add_box_bottom(bm, sx, 0.0, 0.0, 0.18, 0.18, 0.35, bevel=0.006, mat_idx=0)
        add_box_bottom(bm, sx, 0.0, 0.35, 0.11, 0.11, 1.72, bevel=0.004, mat_idx=0)

    # Glazed wooden bulletin display case (z = 0.85 .. 1.98)
    add_box_bottom(bm, 0.0, 0.0, 0.85, 1.96, 0.16, 1.12, bevel=0.005, mat_idx=0)
    add_box_bottom(bm, 0.0, -0.082, 0.90, 1.84, 0.008, 1.00, mat_idx=1)

    # Overhanging double-pitched mini pavilion roof (z = 2.02 .. 2.35)
    for side in (-1.0, 1.0):
        add_box(
            bm,
            (0.0, side * 0.22, 2.20),
            (wx + 0.12, 0.50, 0.055),
            rot_deg=(-side * 24.0, 0.0, 0.0),
            bevel=0.006,
            mat_idx=0,
        )
    add_box_bottom(bm, 0.0, 0.0, 2.27, wx + 0.16, 0.10, 0.08, bevel=0.01, mat_idx=0)

    return build_mesh_object(ASSET_ID, bm, ["SLOT_WOOD_DESK", "SLOT_GLASS_CLEAR"], uv_scale=1.0)


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
