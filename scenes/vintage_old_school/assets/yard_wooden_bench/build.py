"""Standalone asset builder: yard_wooden_bench (1.65 x 0.58 x 0.84 m)."""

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

ASSET_ID = "yard_wooden_bench"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()
    wx = 1.65

    # Cast-iron side bench frames with armrests (SLOT_METAL_IRON = index 1)
    for sx in (-0.68, 0.68):
        add_box_bottom(bm, sx, -0.22, 0.0, 0.045, 0.055, 0.62, bevel=0.005, mat_idx=1)
        add_box_bottom(
            bm, sx, 0.22, 0.0, 0.045, 0.055, 0.80, rot_deg=(-8.0, 0.0, 0.0), bevel=0.005, mat_idx=1
        )
        add_box_bottom(bm, sx, 0.0, 0.40, 0.042, 0.48, 0.045, mat_idx=1)
        add_box_bottom(bm, sx, 0.0, 0.58, 0.042, 0.48, 0.035, bevel=0.004, mat_idx=1)

    # Slatted timber seat & twin angled backrest slats (SLOT_WOOD_DESK = index 0)
    for sy in (-0.16, -0.04, 0.08):
        add_box_bottom(bm, 0.0, sy, 0.43, wx, 0.095, 0.028, bevel=0.004, mat_idx=0)
    for bz, by in ((0.56, 0.20), (0.71, 0.23)):
        add_box_bottom(
            bm, 0.0, by, bz, wx, 0.026, 0.11, rot_deg=(-10.0, 0.0, 0.0), bevel=0.004, mat_idx=0
        )

    return build_mesh_object(ASSET_ID, bm, ["SLOT_WOOD_DESK", "SLOT_METAL_IRON"], uv_scale=1.2)


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
