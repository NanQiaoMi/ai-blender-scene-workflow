"""Standalone asset builder: prop_corridor_cage_lamp (0.26 x 0.26 x 0.24 m)."""

from __future__ import annotations

import math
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

ASSET_ID = "prop_corridor_cage_lamp"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()

    # Ceiling mount canopy & industrial conical shade (z = 0.14 .. 0.24)
    add_lathe(
        bm,
        [(0.045, 0.24), (0.045, 0.21), (0.125, 0.155), (0.130, 0.145), (0.122, 0.145)],
        segments=24,
        close_top=True,
        mat_idx=0,
    )
    # Frosted glass bulb globe & wire protective cage ribs
    add_sphere(bm, (0.0, 0.0, 0.09), 0.058, u_segments=16, v_segments=12, mat_idx=0)
    for i in range(6):
        ang = (2.0 * math.pi * i) / 6.0
        add_cylinder(
            bm,
            (0.068 * math.cos(ang), 0.068 * math.sin(ang), 0.095),
            0.004,
            0.004,
            0.12,
            segments=6,
            mat_idx=0,
        )

    return build_mesh_object(ASSET_ID, bm, ["SLOT_METAL_IRON"], uv_scale=3.0, smooth_angle_deg=35.0)


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
