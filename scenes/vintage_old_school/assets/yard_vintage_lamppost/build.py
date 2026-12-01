"""Standalone asset builder: yard_vintage_lamppost (0.65 x 0.65 x 4.20 m)."""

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

ASSET_ID = "yard_vintage_lamppost"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()

    # Cast-iron fluted base pedestal & tapered streetlamp pole (0.00 .. 3.90)
    add_lathe(
        bm,
        [(0.18, 0.0), (0.17, 0.16), (0.12, 0.36), (0.085, 0.75), (0.062, 0.85)],
        segments=16,
        close_bottom=True,
        mat_idx=0,
    )
    add_cylinder(bm, (0.0, 0.0, 2.35), 0.058, 0.036, 3.05, segments=14, mat_idx=0)

    # Top cantilevered lamp arm + wide enamel hood + glass bulb
    add_box_bottom(bm, 0.16, 0.0, 3.88, 0.42, 0.038, 0.038, rot_deg=(0.0, -14.0, 0.0), mat_idx=0)
    add_lathe(
        bm,
        [(0.03, 4.18), (0.08, 4.12), (0.20, 4.02), (0.21, 3.99)],
        segments=20,
        center=(0.34, 0.0, 0.0),
        close_top=True,
        mat_idx=0,
    )
    add_sphere(bm, (0.34, 0.0, 3.94), 0.075, u_segments=14, v_segments=10, mat_idx=0)

    return build_mesh_object(ASSET_ID, bm, ["SLOT_METAL_IRON"], uv_scale=1.5, smooth_angle_deg=35.0)


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
