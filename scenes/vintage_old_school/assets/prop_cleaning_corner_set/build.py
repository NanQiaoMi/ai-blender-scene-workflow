"""Standalone asset builder: prop_cleaning_corner_set (0.55 x 0.40 x 1.15 m)."""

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
    add_lathe,
    build_mesh_object,
    run_build_and_save,
)

ASSET_ID = "prop_cleaning_corner_set"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()

    # 1. Galvanized metal bucket on right (SLOT_METAL_IRON = index 1)
    add_lathe(
        bm,
        [(0.105, 0.0), (0.145, 0.27), (0.152, 0.28), (0.140, 0.27), (0.100, 0.01)],
        segments=20,
        center=(0.14, 0.02, 0.0),
        close_bottom=True,
        mat_idx=1,
    )

    # 2. Bamboo-handle broom leaning on left (SLOT_WOOD_DESK = index 0)
    add_cylinder(
        bm,
        (-0.14, 0.02, 0.62),
        0.012,
        0.011,
        1.04,
        segments=10,
        rot_deg=(-6.0, 5.0, 0.0),
        mat_idx=0,
    )
    add_box_bottom(
        bm, -0.17, 0.06, 0.0, 0.24, 0.055, 0.22, rot_deg=(-6.0, 5.0, 0.0), bevel=0.008, mat_idx=0
    )

    # 3. Standing metal dustpan in center-back
    add_box_bottom(bm, -0.01, -0.06, 0.0, 0.24, 0.20, 0.045, bevel=0.003, mat_idx=1)
    add_cylinder(
        bm, (-0.01, 0.02, 0.42), 0.010, 0.010, 0.78, segments=8, rot_deg=(-4.0, 0.0, 0.0), mat_idx=0
    )

    return build_mesh_object(ASSET_ID, bm, ["SLOT_WOOD_DESK", "SLOT_METAL_IRON"], uv_scale=2.0)


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
