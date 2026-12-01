"""Standalone asset builder: prop_corridor_bench_wait (0.40 x 1.50 x 0.46 m)."""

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

ASSET_ID = "prop_corridor_bench_wait"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()
    wx, dy, hz = 0.40, 1.50, 0.46

    # Three longitudinal wooden seat planks
    for sx in (-0.125, 0.0, 0.125):
        add_box_bottom(bm, sx, 0.0, hz - 0.032, 0.115, dy, 0.032, bevel=0.004, mat_idx=0)

    # Sturdy A-frame timber bench legs & lower stretcher rail
    for sy in (-0.56, 0.56):
        add_box_bottom(bm, -0.14, sy, 0.0, 0.048, 0.048, hz - 0.032, bevel=0.003, mat_idx=0)
        add_box_bottom(bm, 0.14, sy, 0.0, 0.048, 0.048, hz - 0.032, bevel=0.003, mat_idx=0)
        add_box_bottom(bm, 0.0, sy, hz - 0.095, wx - 0.06, 0.036, 0.06, bevel=0.002, mat_idx=0)
        add_box_bottom(bm, 0.0, sy, 0.14, wx - 0.08, 0.032, 0.042, bevel=0.002, mat_idx=0)
    add_box_bottom(bm, 0.0, 0.0, 0.145, 0.036, 1.12, 0.042, bevel=0.002, mat_idx=0)

    return build_mesh_object(ASSET_ID, bm, ["SLOT_WOOD_DESK"], uv_scale=1.2)


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
