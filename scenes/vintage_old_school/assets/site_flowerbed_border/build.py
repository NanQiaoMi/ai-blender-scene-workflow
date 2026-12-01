"""Standalone asset builder: site_flowerbed_border (3.80 x 2.40 x 0.42 m)."""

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

ASSET_ID = "site_flowerbed_border"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()
    wx, dy, hz = 3.80, 2.40, 0.42
    wall_t = 0.24

    # Raised red-brick curb (SLOT_BRICK_RED = 0) + concrete coping (SLOT_CONCRETE_AGED = 1)
    for sy in (-dy * 0.5 + wall_t * 0.5, dy * 0.5 - wall_t * 0.5):
        add_box_bottom(bm, 0.0, sy, 0.0, wx, wall_t, hz - 0.06, bevel=0.006, mat_idx=0)
        add_box_bottom(
            bm, 0.0, sy, hz - 0.06, wx + 0.04, wall_t + 0.04, 0.06, bevel=0.006, mat_idx=1
        )
    for sx in (-wx * 0.5 + wall_t * 0.5, wx * 0.5 - wall_t * 0.5):
        add_box_bottom(bm, sx, 0.0, 0.0, wall_t, dy - 2 * wall_t, hz - 0.06, bevel=0.006, mat_idx=0)
        add_box_bottom(
            bm,
            sx,
            0.0,
            hz - 0.06,
            wall_t + 0.04,
            dy - 2 * wall_t + 0.04,
            0.06,
            bevel=0.006,
            mat_idx=1,
        )

    # Interior soil mound
    add_box_bottom(bm, 0.0, 0.0, 0.0, wx - 2 * wall_t, dy - 2 * wall_t, hz - 0.12, mat_idx=0)

    return build_mesh_object(ASSET_ID, bm, ["SLOT_BRICK_RED", "SLOT_CONCRETE_AGED"], uv_scale=0.8)


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
