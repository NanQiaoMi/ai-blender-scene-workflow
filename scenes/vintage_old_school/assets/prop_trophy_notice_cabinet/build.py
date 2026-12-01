"""Standalone asset builder: prop_trophy_notice_cabinet (0.28 x 1.60 x 1.35 m)."""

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

ASSET_ID = "prop_trophy_notice_cabinet"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()
    wx, dy, hz = 0.28, 1.60, 1.35

    # Wooden cabinet box + molded crown top & bottom rail (SLOT_WOOD_DESK = index 0)
    add_box_bottom(bm, -wx * 0.42, 0.0, 0.04, 0.035, dy - 0.04, hz - 0.08, mat_idx=0)
    add_box_bottom(bm, 0.0, 0.0, 0.0, wx, dy, 0.055, bevel=0.004, mat_idx=0)
    add_box_bottom(bm, 0.0, 0.0, hz - 0.07, wx + 0.04, dy + 0.06, 0.07, bevel=0.005, mat_idx=0)
    for sy in (-1.0, 1.0):
        add_box_bottom(
            bm, 0.0, sy * (dy * 0.5 - 0.025), 0.05, wx, 0.05, hz - 0.12, bevel=0.004, mat_idx=0
        )

    # Interior pinned notice sheets on backboard
    for ny, nz, nw, nh in (
        (-0.42, 0.65, 0.34, 0.42),
        (0.0, 0.68, 0.36, 0.46),
        (0.42, 0.62, 0.32, 0.38),
        (-0.22, 0.20, 0.30, 0.34),
        (0.24, 0.22, 0.32, 0.32),
    ):
        add_box_bottom(bm, -wx * 0.32, ny, nz, 0.008, nw, nh, mat_idx=0)

    # Twin glazed front door frames on +X face (SLOT_GLASS_CLEAR = index 1)
    add_box_bottom(bm, wx * 0.5 - 0.02, 0.0, 0.06, 0.035, 0.05, hz - 0.13, bevel=0.003, mat_idx=0)
    add_box_bottom(bm, wx * 0.5 - 0.02, 0.0, 0.08, 0.008, dy - 0.12, hz - 0.18, mat_idx=1)

    return build_mesh_object(ASSET_ID, bm, ["SLOT_WOOD_DESK", "SLOT_GLASS_CLEAR"], uv_scale=1.2)


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
