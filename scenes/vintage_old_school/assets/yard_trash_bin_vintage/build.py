"""Standalone asset builder: yard_trash_bin_vintage (0.42 x 0.42 x 0.78 m)."""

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
    add_lathe,
    build_mesh_object,
    run_build_and_save,
)

ASSET_ID = "yard_trash_bin_vintage"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()
    # Vintage cylindrical iron schoolyard waste bin with domed rain hood
    add_lathe(
        bm,
        [(0.16, 0.0), (0.18, 0.56), (0.19, 0.58), (0.16, 0.58), (0.15, 0.02)],
        segments=20,
        close_bottom=True,
        mat_idx=0,
    )
    for sx in (-0.17, 0.17):
        add_box_bottom(bm, sx, 0.0, 0.56, 0.02, 0.03, 0.14, mat_idx=0)
    add_lathe(
        bm,
        [(0.20, 0.68), (0.17, 0.74), (0.04, 0.78)],
        segments=20,
        close_top=True,
        mat_idx=0,
    )

    return build_mesh_object(ASSET_ID, bm, ["SLOT_METAL_IRON"], uv_scale=2.5, smooth_angle_deg=35.0)


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
