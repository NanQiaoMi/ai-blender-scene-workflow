"""Standalone asset builder: tree_sycamore_hero_b (7.20 x 7.00 x 9.20 m)."""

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

ASSET_ID = "tree_sycamore_hero_b"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()

    p3 = Vector((-0.03, 0.02, 3.85))
    _add_welded_trunk(
        bm,
        [
            (Vector((0.0, 0.0, -0.05)), 0.50),
            (Vector((-0.04, 0.02, 0.52)), 0.36),
            (Vector((-0.09, 0.05, 1.45)), 0.29),
            (Vector((0.05, -0.04, 2.75)), 0.24),
            (p3, 0.19),
        ],
        segs=16,
        mat_idx=0,
    )

    seed = 41
    for i in range(5):
        ang = math.radians(24.0 + i * 72.0)
        ca, sa = math.cos(ang), math.sin(ang)
        reach = 2.45 + 0.35 * (i % 2)
        top_z = 6.10 + 0.45 * (i % 3)
        mid = p3 + Vector((ca * reach * 0.55, sa * reach * 0.55, (top_z - p3.z) * 0.56))
        tip = Vector((ca * reach, sa * reach, top_z))
        _add_branch(bm, p3, mid, 0.15, 0.10, segs=8, mat_idx=0)
        _add_branch(bm, mid, tip, 0.10, 0.045, segs=7, mat_idx=0)
        for sub_ang in (-0.42, 0.42):
            sub_tip = tip + Vector(
                (math.cos(ang + sub_ang) * 1.05, math.sin(ang + sub_ang) * 1.05, 0.85)
            )
            _add_branch(bm, mid, sub_tip, 0.065, 0.03, segs=6, mat_idx=0)
            _add_leaf_cluster(
                bm,
                sub_tip,
                1.18,
                1.12,
                0.88,
                seed,
                mat_idx=1,
                num_cards=36,
                card_scale=0.68,
                max_card_size=0.84,
            )
            seed += 1
        _add_leaf_cluster(
            bm,
            tip + Vector((0.0, 0.0, 0.5)),
            1.35,
            1.30,
            0.98,
            seed,
            mat_idx=1,
            num_cards=36,
            card_scale=0.68,
            max_card_size=0.84,
        )
        seed += 1
        if i in (0, 2, 4):
            spray_tip = tip + Vector((ca * 1.12, sa * 1.12, 1.08))
            _add_branch(bm, tip, spray_tip, 0.042, 0.020, segs=5, mat_idx=0)
            _add_leaf_cluster(
                bm,
                spray_tip,
                0.82,
                0.78,
                0.64,
                seed,
                mat_idx=1,
                num_cards=22,
                card_scale=0.68,
                max_card_size=0.74,
            )
            seed += 1

    for cx, cy, cz, cr in (
        (0.0, 0.0, 8.15, 1.55),
        (0.85, -0.70, 7.65, 1.32),
        (-0.85, 0.75, 7.75, 1.34),
    ):
        _add_leaf_cluster(
            bm,
            Vector((cx, cy, cz)),
            cr,
            cr * 0.95,
            cr * 0.72,
            seed,
            mat_idx=1,
            num_cards=36,
            card_scale=0.68,
            max_card_size=0.84,
        )
        seed += 1

    return _finalize_tree_mesh(ASSET_ID, bm, ["SLOT_BARK_TREE", "SLOT_FOLIAGE_LEAF"])


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
