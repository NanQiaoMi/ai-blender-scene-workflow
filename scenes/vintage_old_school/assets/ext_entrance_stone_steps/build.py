"""Standalone asset builder: ext_entrance_stone_steps (3.00 x 1.40 x 0.45 m)."""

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

ASSET_ID = "ext_entrance_stone_steps"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()
    wx, dy, hz = 3.00, 1.40, 0.45

    # Three wide precast stone/concrete entrance steps + low flanking cheek curbs
    for i in range(3):
        step_h = hz / 3.0
        step_d = dy - i * 0.34
        cy = (dy - step_d) * 0.5
        add_box_bottom(bm, 0.0, cy, i * step_h, wx - 0.24, step_d, step_h, bevel=0.008, mat_idx=0)

    for sx in (-wx * 0.5 + 0.08, wx * 0.5 - 0.08):
        add_box_bottom(bm, sx, 0.0, 0.0, 0.16, dy, hz + 0.08, bevel=0.008, mat_idx=0)

    return build_mesh_object(ASSET_ID, bm, ["SLOT_CONCRETE_AGED"], uv_scale=0.8)


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
