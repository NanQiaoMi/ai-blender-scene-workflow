"""Standalone asset builder: furn_pendant_enamel_lamp (0.40 x 0.40 x 0.82 m)."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import bmesh  # noqa: E402
import bpy  # noqa: E402

from scenes.vintage_old_school.assets._geo_utils import (  # noqa: E402
    add_cylinder,
    add_lathe,
    add_sphere,
    build_mesh_object,
    run_build_and_save,
)

ASSET_ID = "furn_pendant_enamel_lamp"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()

    # Ceiling rose canopy (z = 0.76 .. 0.82)
    add_lathe(
        bm,
        [(0.016, 0.76), (0.044, 0.79), (0.056, 0.82)],
        segments=20,
        close_top=True,
        mat_idx=0,
    )
    # Cloth-wrapped electrical drop cord (z = 0.22 .. 0.78)
    add_cylinder(bm, (0.0, 0.0, 0.50), 0.006, 0.006, 0.56, segments=10, mat_idx=0)

    # Spun industrial green-enamel wide dome shade with rolled rim (z = 0.05 .. 0.24)
    add_lathe(
        bm,
        [
            (0.020, 0.245),
            (0.036, 0.225),
            (0.042, 0.195),
            (0.095, 0.165),
            (0.165, 0.115),
            (0.200, 0.068),
            (0.204, 0.056),
            (0.194, 0.054),
            (0.158, 0.106),
            (0.088, 0.155),
            (0.034, 0.188),
        ],
        segments=32,
        mat_idx=0,
    )

    # Ceramic lamp socket & incandescent glass bulb hanging inside shade (z = 0.0 .. 0.13)
    add_cylinder(bm, (0.0, 0.0, 0.135), 0.020, 0.018, 0.055, segments=14, mat_idx=0)
    add_sphere(bm, (0.0, 0.0, 0.065), 0.042, u_segments=18, v_segments=12, mat_idx=0)

    return build_mesh_object(ASSET_ID, bm, ["SLOT_METAL_IRON"], uv_scale=2.0, smooth_angle_deg=35.0)


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
