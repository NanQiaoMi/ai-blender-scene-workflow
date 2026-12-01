"""Standalone asset builder: prop_vintage_school_bell (0.22 x 0.14 x 0.26 m)."""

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
    add_sphere,
    build_mesh_object,
    run_build_and_save,
)

ASSET_ID = "prop_vintage_school_bell"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()

    # Wall mounting bracket plate & cantilevered iron arm (-X wall to +X bell)
    add_box_bottom(bm, -0.095, 0.0, 0.08, 0.018, 0.055, 0.18, bevel=0.003, mat_idx=0)
    add_box_bottom(bm, -0.01, 0.0, 0.225, 0.17, 0.022, 0.022, bevel=0.003, mat_idx=0)
    add_box_bottom(bm, -0.04, 0.0, 0.15, 0.12, 0.016, 0.018, rot_deg=(0.0, -38.0, 0.0), mat_idx=0)

    # Flared spun brass bell dome hanging at x = +0.045 (z = 0.05 .. 0.22)
    add_lathe(
        bm,
        [
            (0.068, 0.055),
            (0.064, 0.068),
            (0.048, 0.115),
            (0.036, 0.165),
            (0.026, 0.200),
            (0.014, 0.220),
        ],
        segments=24,
        center=(0.045, 0.0, 0.0),
        close_top=True,
        mat_idx=0,
    )
    # Hanging clapper rod & ball
    add_cylinder(bm, (0.045, 0.0, 0.07), 0.005, 0.005, 0.10, segments=8, mat_idx=0)
    add_sphere(bm, (0.045, 0.0, 0.024), 0.016, u_segments=12, v_segments=8, mat_idx=0)

    return build_mesh_object(ASSET_ID, bm, ["SLOT_METAL_IRON"], uv_scale=4.0, smooth_angle_deg=35.0)


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
