"""Standalone asset builder: prop_ceramic_wash_trough (0.52 x 1.85 x 0.88 m)."""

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

ASSET_ID = "prop_ceramic_wash_trough"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()
    wx, dy = 0.52, 1.85

    # Two sturdy concrete/terrazzo support pedestal legs (0.00 .. 0.56)
    for sy in (-0.64, 0.64):
        add_box_bottom(bm, 0.0, sy, 0.0, 0.36, 0.14, 0.58, bevel=0.008, mat_idx=0)

    # Hollow rectangular washbasin trough (bottom + 4 thick rim walls, z = 0.56 .. 0.80)
    add_box_bottom(bm, 0.0, 0.0, 0.56, wx, dy, 0.065, bevel=0.006, mat_idx=0)
    wall_t = 0.065
    add_box_bottom(bm, wx * 0.5 - wall_t * 0.5, 0.0, 0.62, wall_t, dy, 0.18, bevel=0.006, mat_idx=0)
    add_box_bottom(
        bm, -wx * 0.5 + wall_t * 0.5, 0.0, 0.62, wall_t, dy, 0.26, bevel=0.006, mat_idx=0
    )
    for sy in (-1.0, 1.0):
        add_box_bottom(
            bm, 0.0, sy * (dy * 0.5 - wall_t * 0.5), 0.62, wx, wall_t, 0.18, bevel=0.006, mat_idx=0
        )

    # Three vintage brass/iron spigots with cross-handles along rear splashback (-X)
    for fy in (-0.55, 0.0, 0.55):
        add_cylinder(
            bm,
            (-wx * 0.5 + 0.11, fy, 0.84),
            0.014,
            0.014,
            0.14,
            segments=10,
            rot_deg=(0.0, 90.0, 0.0),
            mat_idx=0,
        )
        add_cylinder(bm, (-wx * 0.5 + 0.17, fy, 0.81), 0.011, 0.011, 0.06, segments=10, mat_idx=0)
        add_box_bottom(bm, -wx * 0.5 + 0.12, fy, 0.86, 0.055, 0.014, 0.016, mat_idx=0)
        add_box_bottom(bm, -wx * 0.5 + 0.12, fy, 0.86, 0.014, 0.055, 0.016, mat_idx=0)

    # Under-trough central drain pipe down to floor
    add_cylinder(bm, (0.0, 0.0, 0.28), 0.028, 0.028, 0.56, segments=12, mat_idx=0)

    return build_mesh_object(ASSET_ID, bm, ["SLOT_METAL_IRON"], uv_scale=1.2)


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
