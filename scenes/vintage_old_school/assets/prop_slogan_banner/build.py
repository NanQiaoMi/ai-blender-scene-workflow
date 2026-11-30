"""Standalone asset builder: prop_slogan_banner (2.65 x 0.04 x 0.42 m)."""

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

ASSET_ID = "prop_slogan_banner"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()
    wx, dy, hz = 2.65, 0.04, 0.42
    trim = 0.028

    # Backing board for "团结紧张 严肃活泼" slogan decal/texture
    add_box_bottom(
        bm, 0.0, 0.006, trim, wx - 2 * trim + 0.01, 0.016, hz - 2 * trim + 0.01, mat_idx=0
    )

    # Thin beveled wooden perimeter frame
    add_box_bottom(bm, 0.0, 0.0, 0.0, wx, dy, trim, bevel=0.003, mat_idx=0)
    add_box_bottom(bm, 0.0, 0.0, hz - trim, wx, dy, trim, bevel=0.003, mat_idx=0)
    for sx in (-1.0, 1.0):
        add_box_bottom(
            bm,
            sx * (wx * 0.5 - trim * 0.5),
            0.0,
            trim,
            trim,
            dy,
            hz - 2 * trim,
            bevel=0.003,
            mat_idx=0,
        )

    return build_mesh_object(ASSET_ID, bm, ["SLOT_WOOD_DESK"], uv_scale=1.0)


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
