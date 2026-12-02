"""Standalone asset builder: tree_cypress_perimeter (2.20 x 2.20 x 5.40 m)."""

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
    add_cylinder,
    run_build_and_save,
)
from scenes.vintage_old_school.assets.tree_sycamore_hero_a.build import (  # noqa: E402
    _add_leaf_cluster,
    _finalize_tree_mesh,
)

ASSET_ID = "tree_cypress_perimeter"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()

    # Tapered cypress trunk (SLOT_BARK_TREE = 0)
    add_cylinder(bm, (0.0, 0.0, 1.60), 0.14, 0.06, 3.20, segments=10, mat_idx=0)

    # Tall conical evergreen cypress tiers (SLOT_FOLIAGE_LEAF = 1)
    tiers = [
        (1.45, 0.92, 0.82),
        (2.35, 0.82, 0.78),
        (3.25, 0.68, 0.74),
        (4.10, 0.50, 0.68),
        (4.85, 0.30, 0.56),
    ]
    for idx, (tz, r_xy, r_z) in enumerate(tiers):
        _add_leaf_cluster(
            bm,
            Vector((0.0, 0.0, tz)),
            r_xy,
            r_xy,
            r_z,
            130 + idx,
            mat_idx=1,
            num_cards=32,
            card_scale=0.72,
            max_card_size=0.62,
        )
        for sub in range(3):
            ang = math.radians(sub * 120.0 + idx * 45.0)
            _add_leaf_cluster(
                bm,
                Vector((r_xy * 0.38 * math.cos(ang), r_xy * 0.38 * math.sin(ang), tz - 0.15)),
                r_xy * 0.55,
                r_xy * 0.55,
                r_z * 0.65,
                160 + idx * 5 + sub,
                mat_idx=1,
                num_cards=32,
                card_scale=0.72,
                max_card_size=0.62,
            )

    return _finalize_tree_mesh(ASSET_ID, bm, ["SLOT_BARK_TREE", "SLOT_FOLIAGE_LEAF"])


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
