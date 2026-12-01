"""Standalone asset builder: context_distant_treeline_3d (310.0 x 310.0 x 42.0 m).

Upgraded into a lush 2-tier 360-degree foothill forest belt (160 multi-layer trees at radii
114..132 m and 136..162 m) seated directly onto `eval_basin_height(x, y)` so every tree
trunk roots cleanly on the rising terraced slopes of the surrounding mountain basin.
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
from scenes.vintage_old_school.assets.context_distant_hills_3d.build import (  # noqa: E402
    eval_basin_height,
)
from scenes.vintage_old_school.assets.tree_sycamore_hero_a.build import (  # noqa: E402
    _add_branch,
    _add_leaf_cluster,
    _finalize_tree_mesh,
)

ASSET_ID = "context_distant_treeline_3d"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()

    # Two staggered dense 360-deg rings hugging the valley perimeter & rising mountain foothills
    seed = 500
    for ring_idx, (num_trees, r_base, h_base) in enumerate(((72, 114.0, 14.5), (88, 136.0, 18.0))):
        for i in range(num_trees):
            ang = (2.0 * math.pi * (i + 0.35 * ring_idx)) / num_trees
            rad = r_base + 18.0 * ((i * 7 + ring_idx * 3) % 5) / 4.0
            tx = rad * math.cos(ang)
            ty = rad * math.sin(ang)
            # Seat each tree cleanly onto the exact mountain basin terrain height!
            tz = eval_basin_height(tx, ty) - 0.35
            h = h_base + 5.0 * ((i * 11) % 5) / 4.0
            cr = 3.8 + 2.0 * ((i * 5) % 4) / 3.0

            # Trunk (SLOT_BARK_TREE = 0)
            _add_branch(
                bm,
                Vector((tx, ty, tz)),
                Vector((tx, ty, tz + h * 0.48)),
                0.36,
                0.18,
                segs=6,
                mat_idx=0,
            )
            # Feathery alpha-cutout crown cluster (SLOT_FOLIAGE_LEAF = 1)
            _add_leaf_cluster(
                bm, Vector((tx, ty, tz + h * 0.68)), cr, cr, h * 0.38, seed, mat_idx=1
            )
            seed += 1

    return _finalize_tree_mesh(ASSET_ID, bm, ["SLOT_BARK_TREE", "SLOT_FOLIAGE_LEAF"])


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
