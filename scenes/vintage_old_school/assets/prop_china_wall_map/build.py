"""Standalone asset builder: prop_china_wall_map (0.95 x 0.03 x 1.10 m)."""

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
    add_cylinder,
    build_mesh_object,
    run_build_and_save,
)

ASSET_ID = "prop_china_wall_map"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()
    wx, hz = 0.95, 1.10

    # Top & bottom wooden scroll dowels
    add_cylinder(
        bm,
        (0.0, 0.0, 0.014),
        0.012,
        0.012,
        wx + 0.06,
        segments=12,
        rot_deg=(0.0, 90.0, 0.0),
        mat_idx=0,
    )
    add_cylinder(
        bm,
        (0.0, 0.0, hz - 0.014),
        0.012,
        0.012,
        wx + 0.06,
        segments=12,
        rot_deg=(0.0, 90.0, 0.0),
        mat_idx=0,
    )

    # Hanging paper scroll sheet
    add_box_bottom(bm, 0.0, 0.0, 0.014, wx, 0.005, hz - 0.028, mat_idx=0)

    return build_mesh_object(ASSET_ID, bm, ["SLOT_WOOD_DESK"], uv_scale=1.0)


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
