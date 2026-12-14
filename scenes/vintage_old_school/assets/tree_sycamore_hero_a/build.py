"""Standalone builder: tree_sycamore_hero_a (Nature Kit v2, 4-level + >= 6000 single leaves)."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from blender_lib.kits.nature import build_hero_broadleaf_object  # noqa: E402
from scenes.vintage_old_school.assets._geo_utils import run_build_and_save  # noqa: E402

ASSET_ID = "tree_sycamore_hero_a"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"
PARAMS = {
    "height": 8.0,
    "seed": 17,
    "levels": 4,
    "leaf_count": 6800,
    "leaf_size": 0.22,
}
SLOTS = ["SLOT_BARK_TREE", "SLOT_FOLIAGE_LEAF"]


def build():
    return build_hero_broadleaf_object(ASSET_ID, PARAMS, SLOTS)


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
