"""Standalone asset builder: foliage_flowerbed_shrubs (3.20 x 1.90 x 0.85 m)."""

from __future__ import annotations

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

ASSET_ID = "foliage_flowerbed_shrubs"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()
    spots = [
        (-1.10, -0.45, 0.36, 0.45),
        (-0.35, 0.30, 0.42, 0.52),
        (0.45, -0.30, 0.38, 0.48),
        (1.15, 0.25, 0.35, 0.44),
        (0.0, -0.10, 0.46, 0.50),
        (-0.85, 0.40, 0.32, 0.40),
        (0.95, -0.45, 0.34, 0.42),
    ]
    for idx, (cx, cy, cz, r) in enumerate(spots):
        _add_leaf_cluster(bm, Vector((cx, cy, cz)), r, r * 0.92, r * 0.82, 310 + idx, mat_idx=0)
    return build_mesh_object(
        ASSET_ID, bm, ["SLOT_FOLIAGE_LEAF"], uv_scale=1.5, smooth_angle_deg=45.0
    )


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
