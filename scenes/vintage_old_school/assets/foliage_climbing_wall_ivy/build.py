"""Standalone asset builder: foliage_climbing_wall_ivy (0.28 x 3.20 x 5.20 m)."""

from __future__ import annotations

import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import bmesh  # noqa: E402
import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402

from scenes.vintage_old_school.assets._geo_utils import (  # noqa: E402
    build_mesh_object,
    run_build_and_save,
)
from scenes.vintage_old_school.assets.tree_sycamore_hero_a.build import (  # noqa: E402
    _add_leaf_cluster,
)

ASSET_ID = "foliage_climbing_wall_ivy"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()
    # Climbing Boston ivy vine clusters creeping organically up the red-brick facade corner
    seed = 250
    for vine in range(6):
        base_y = -1.25 + vine * 0.50
        for step in range(9):
            t = step / 8.0
            z = 0.35 + t * 4.65
            y = base_y + 0.32 * math.sin(t * 4.5 + vine)
            r = 0.24 - 0.08 * t
            _add_leaf_cluster(bm, Vector((0.0, y, z)), 0.12, r, r * 0.95, seed, mat_idx=0)
            seed += 1
    return build_mesh_object(
        ASSET_ID, bm, ["SLOT_FOLIAGE_LEAF"], uv_scale=1.5, smooth_angle_deg=45.0
    )


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
