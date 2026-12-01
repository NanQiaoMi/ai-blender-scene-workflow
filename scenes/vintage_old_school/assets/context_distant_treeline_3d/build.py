"""Standalone asset builder: context_distant_treeline_3d (350.0 x 350.0 x 48.0 m).

Lush dense 3-tier 360-degree mountain-foothill forest belt (280 overlapping trees at radii
126..172 m) hugging the valley town perimeter & lower foothill apron, seated deeply onto
`eval_basin_height(x, y)` so crowns form a continuous woodland fringe with zero floating trunks.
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

    # 3 dense staggered woodland belts wrapping town edge & lower foothills (126..172 m)
    rings = (
        (88, 126.0, 12.0, 14.5),
        (96, 139.0, 15.0, 17.5),
        (96, 154.0, 18.0, 20.0),
    )
    seed = 500
    for ring_idx, (num_trees, r_base, r_span, h_base) in enumerate(rings):
        for i in range(num_trees):
            jitter_ang = 0.24 * math.sin(i * 3.7 + ring_idx * 1.9)
            ang = (2.0 * math.pi * (i + 0.37 * ring_idx + jitter_ang)) / num_trees
            rad = r_base + r_span * (((i * 7 + ring_idx * 3) % 7) / 6.0)
            tx = rad * math.cos(ang)
            ty = rad * math.sin(ang)
            # Seat each trunk deeply into the rising foothill slope so crowns hug the terrain
            tz = eval_basin_height(tx, ty) - 1.65
            h = h_base + 6.0 * (((i * 11 + ring_idx * 5) % 6) / 5.0)
            cr = 5.4 + 2.6 * (((i * 5 + ring_idx * 2) % 5) / 4.0)

            # Trunk (SLOT_BARK_TREE = 0)
            _add_branch(
                bm,
                Vector((tx, ty, tz)),
                Vector((tx, ty, tz + h * 0.42)),
                0.42,
                0.20,
                segs=5,
                mat_idx=0,
            )
            # Broad overlapping woodland crown (SLOT_FOLIAGE_LEAF = 1)
            _add_leaf_cluster(
                bm, Vector((tx, ty, tz + h * 0.62)), cr, cr, h * 0.44, seed, mat_idx=1
            )
            seed += 1

    return _finalize_tree_mesh(ASSET_ID, bm, ["SLOT_BARK_TREE", "SLOT_FOLIAGE_LEAF"])


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
