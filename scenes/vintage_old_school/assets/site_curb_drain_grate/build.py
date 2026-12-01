"""Standalone asset builder: site_curb_drain_grate (0.35 x 16.00 x 0.14 m)."""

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

ASSET_ID = "site_curb_drain_grate"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()
    wx, dy = 0.35, 16.00

    # Concrete drainage channel sides (SLOT_CONCRETE_AGED = 0)
    for sx in (-wx * 0.5 + 0.045, wx * 0.5 - 0.045):
        add_box_bottom(bm, sx, 0.0, 0.0, 0.09, dy, 0.14, bevel=0.005, mat_idx=0)
    # Cast-iron slotted drain grate bars along top (SLOT_METAL_IRON = 1)
    for i in range(64):
        gy = -dy * 0.5 + (i + 0.5) * (dy / 64.0)
        add_box_bottom(bm, 0.0, gy, 0.11, wx - 0.16, 0.045, 0.025, mat_idx=1)

    return build_mesh_object(ASSET_ID, bm, ["SLOT_CONCRETE_AGED", "SLOT_METAL_IRON"], uv_scale=1.0)


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
