"""Standalone asset builder: context_distant_treeline_3d (120.0 x 120.0 x 16.0 m).

Upgraded into a dense 2-tier 360-degree surrounding forest belt (150 multi-layer trees
with trunks & feathery leaf clusters at radii 34..62 m) so every exterior & window camera
is framed by lush full-3D foliage instead of empty sky.
"""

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

from scenes.vintage_old_school.assets._geo_utils import run_build_and_save  # noqa: E402
from scenes.vintage_old_school.assets.tree_sycamore_hero_a.build import (  # noqa: E402
    _add_branch,
    _add_leaf_cluster,
    _finalize_tree_mesh,
)

ASSET_ID = "context_distant_treeline_3d"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()

    # Two staggered dense 360-deg rings (radius 54..62 m and 68..78 m, outside neighborhood street)
    seed = 500
    for ring_idx, (num_trees, r_base, h_base) in enumerate(((56, 54.0, 12.5), (64, 68.0, 16.0))):
        for i in range(num_trees):
            ang = (2.0 * math.pi * (i + 0.35 * ring_idx)) / num_trees
            rad = r_base + 7.5 * ((i * 7 + ring_idx * 3) % 5) / 4.0
            tx = rad * math.cos(ang)
            ty = rad * math.sin(ang)
            h = h_base + 4.5 * ((i * 11) % 5) / 4.0
            cr = 3.2 + 1.6 * ((i * 5) % 4) / 3.0

            # Trunk (SLOT_BARK_TREE = 0)
            _add_branch(
                bm, Vector((tx, ty, 0.0)), Vector((tx, ty, h * 0.48)), 0.32, 0.16, segs=6, mat_idx=0
            )
            # Feathery alpha-cutout crown cluster (SLOT_FOLIAGE_LEAF = 1)
            _add_leaf_cluster(bm, Vector((tx, ty, h * 0.68)), cr, cr, h * 0.36, seed, mat_idx=1)
            seed += 1

    return _finalize_tree_mesh(ASSET_ID, bm, ["SLOT_BARK_TREE", "SLOT_FOLIAGE_LEAF"])


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
