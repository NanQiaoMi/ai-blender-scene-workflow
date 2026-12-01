"""Standalone asset builder: ext_roof_ridge_and_eaves (0.55 x 13.50 x 0.45 m)."""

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

ASSET_ID = "ext_roof_ridge_and_eaves"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()
    dy = 13.50

    # Raised masonry/clay ridge spine + rounded ridge-cap tile barrel along full roof length
    add_box_bottom(bm, 0.0, 0.0, 0.0, 0.36, dy, 0.24, bevel=0.015, mat_idx=0)
    add_cylinder(
        bm,
        (0.0, 0.0, 0.28),
        0.14,
        0.14,
        dy + 0.06,
        segments=14,
        rot_deg=(90.0, 0.0, 0.0),
        mat_idx=0,
    )
    # Decorative upturned gable end ridge finials
    for sy in (-dy * 0.5 + 0.16, dy * 0.5 - 0.16):
        add_box_bottom(bm, 0.0, sy, 0.22, 0.26, 0.32, 0.22, bevel=0.02, mat_idx=0)

    return build_mesh_object(ASSET_ID, bm, ["SLOT_WOOD_DESK"], uv_scale=0.8)


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
