"""Standalone asset builder: tree_locust_old_courtyard (6.80 x 6.60 x 8.60 m)."""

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
    run_build_and_save,
)
from scenes.vintage_old_school.assets.tree_sycamore_hero_a.build import (  # noqa: E402
    _add_branch,
    _add_leaf_cluster,
    _add_welded_trunk,
    _finalize_tree_mesh,
)

ASSET_ID = "tree_locust_old_courtyard"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()

    # Gnarled welded courtyard scholar/locust tree (continuous organic trunk + flared root buttress)
    p3 = Vector((0.14, -0.02, 3.60))
    _add_welded_trunk(
        bm,
        [
            (Vector((0.0, 0.0, -0.05)), 0.48),
            (Vector((0.08, 0.04, 0.50)), 0.34),
            (Vector((0.18, 0.08, 1.40)), 0.28),
            (Vector((0.26, -0.06, 2.60)), 0.22),
            (p3, 0.17),
        ],
        segs=16,
        mat_idx=0,
    )

    seed = 97
    for i in range(5):
        ang = math.radians(10.0 + i * 72.0)
        ca, sa = math.cos(ang), math.sin(ang)
        reach = 2.40 + 0.30 * (i % 2)
        top_z = 5.65 + 0.40 * (i % 2)
        mid = p3 + Vector((ca * reach * 0.55, sa * reach * 0.55, (top_z - p3.z) * 0.55))
        tip = Vector((ca * reach, sa * reach, top_z))
        _add_branch(bm, p3, mid, 0.14, 0.09, segs=8, mat_idx=0)
        _add_branch(bm, mid, tip, 0.09, 0.04, segs=7, mat_idx=0)
        _add_leaf_cluster(
            bm,
            tip + Vector((0.0, 0.0, 0.45)),
            1.32,
            1.24,
            0.86,
            seed,
            mat_idx=1,
            num_cards=38,
            card_scale=0.65,
            max_card_size=0.78,
        )
        seed += 1
        _add_leaf_cluster(
            bm,
            mid + Vector((ca * 0.5, sa * 0.5, 1.1)),
            1.15,
            1.10,
            0.80,
            seed,
            mat_idx=1,
            num_cards=38,
            card_scale=0.65,
            max_card_size=0.78,
        )
        seed += 1
        # Delicate reaching umbrella bough & airy terminal foliage spray
        reach_ang = ang + (0.28 if i % 2 == 0 else -0.25)
        outer_tip = tip + Vector((math.cos(reach_ang) * 1.15, math.sin(reach_ang) * 1.15, 0.92))
        _add_branch(bm, tip, outer_tip, 0.042, 0.020, segs=5, mat_idx=0)
        _add_leaf_cluster(
            bm,
            outer_tip,
            0.90,
            0.86,
            0.66,
            seed,
            mat_idx=1,
            num_cards=24,
            card_scale=0.65,
            max_card_size=0.72,
        )
        seed += 1

    _add_leaf_cluster(
        bm,
        Vector((0.1, 0.0, 7.65)),
        1.55,
        1.48,
        0.95,
        seed,
        mat_idx=1,
        num_cards=38,
        card_scale=0.65,
        max_card_size=0.78,
    )

    return _finalize_tree_mesh(ASSET_ID, bm, ["SLOT_BARK_TREE", "SLOT_FOLIAGE_LEAF"])


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
