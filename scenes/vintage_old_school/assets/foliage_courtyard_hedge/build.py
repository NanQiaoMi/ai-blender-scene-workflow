"""Standalone asset builder: foliage_courtyard_hedge (0.75 x 4.20 x 0.95 m)."""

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

ASSET_ID = "foliage_courtyard_hedge"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()
    # Sculpted evergreen courtyard privet hedge row made of overlapping organic puffs
    for i in range(9):
        py = -1.80 + i * 0.45
        _add_leaf_cluster(bm, Vector((0.0, py, 0.46)), 0.38, 0.36, 0.48, 200 + i, mat_idx=0)
    return build_mesh_object(
        ASSET_ID, bm, ["SLOT_FOLIAGE_LEAF"], uv_scale=1.2, smooth_angle_deg=45.0
    )


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
