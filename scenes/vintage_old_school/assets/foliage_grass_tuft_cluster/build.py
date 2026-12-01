"""Standalone asset builder: foliage_grass_tuft_cluster (0.45 x 0.45 x 0.24 m)."""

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
    add_box_bottom,
    build_mesh_object,
    run_build_and_save,
)

ASSET_ID = "foliage_grass_tuft_cluster"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()
    # Radial clump of 16 slender arched 3D grass blades (for GeoNodes courtyard-edge scatter)
    for i in range(16):
        ang = (2.0 * math.pi * i) / 16.0
        r = 0.04 + 0.12 * ((i * 7) % 4) / 3.0
        h = 0.14 + 0.10 * ((i * 3) % 5) / 4.0
        add_box_bottom(
            bm,
            r * math.cos(ang),
            r * math.sin(ang),
            0.0,
            0.018,
            0.004,
            h,
            rot_deg=(18.0 + (i % 3) * 8.0, 0.0, math.degrees(ang)),
            mat_idx=0,
        )
    return build_mesh_object(ASSET_ID, bm, ["SLOT_FOLIAGE_LEAF"], uv_scale=4.0)


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
