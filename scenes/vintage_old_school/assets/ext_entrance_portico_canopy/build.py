"""Standalone asset builder: ext_entrance_portico_canopy (3.20 x 1.85 x 3.40 m)."""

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

ASSET_ID = "ext_entrance_portico_canopy"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()
    wx, dy, hz = 3.20, 1.85, 3.40

    # Two square red-brick entrance columns with concrete base plinths & capitals
    for sx in (-1.28, 1.28):
        add_box_bottom(bm, sx, -dy * 0.5 + 0.28, 0.0, 0.44, 0.44, 0.36, bevel=0.008, mat_idx=0)
        add_box_bottom(
            bm, sx, -dy * 0.5 + 0.28, 0.36, 0.36, 0.36, hz - 0.72, bevel=0.006, mat_idx=1
        )
        add_box_bottom(
            bm, sx, -dy * 0.5 + 0.28, hz - 0.36, 0.46, 0.46, 0.14, bevel=0.008, mat_idx=0
        )

    # Reinforced-concrete flat portico canopy slab with molded drip rim (SLOT_CONCRETE_AGED = 0)
    add_box_bottom(bm, 0.0, 0.0, hz - 0.22, wx, dy, 0.22, bevel=0.010, mat_idx=0)
    add_box_bottom(bm, 0.0, 0.0, hz - 0.05, wx + 0.14, dy + 0.14, 0.08, bevel=0.008, mat_idx=0)

    return build_mesh_object(ASSET_ID, bm, ["SLOT_CONCRETE_AGED", "SLOT_BRICK_RED"], uv_scale=0.6)


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
