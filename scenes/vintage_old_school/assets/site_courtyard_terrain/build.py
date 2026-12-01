"""Standalone asset builder: site_courtyard_terrain (44.00 x 46.00 x 0.40 m)."""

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

ASSET_ID = "site_courtyard_terrain"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()
    wx, dy = 44.00, 46.00

    # Solid concrete courtyard slab (z = 0.00 .. 0.40, positioned at z = -0.45 -> top at -0.05)
    add_box_bottom(bm, 0.0, 0.0, 0.0, wx, dy, 0.37, mat_idx=0)
    # Subtle expansion-joint concrete paving tiles across central courtyard
    for ix in range(-4, 5):
        for iy in range(-4, 5):
            add_box_bottom(
                bm,
                ix * 4.4,
                iy * 4.6,
                0.37,
                4.36,
                4.56,
                0.03,
                bevel=0.006,
                mat_idx=0,
            )

    return build_mesh_object(ASSET_ID, bm, ["SLOT_CONCRETE_AGED"], uv_scale=0.18)


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
