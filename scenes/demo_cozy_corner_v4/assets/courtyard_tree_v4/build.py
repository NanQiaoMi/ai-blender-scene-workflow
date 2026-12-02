"""Standalone v4 asset builder for `courtyard_tree_v4` (4-level branching corner tree)."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[4]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def build_asset() -> list[Any]:
    """Build `courtyard_tree_v4` bottom-centered at `(0, 0, 0)`."""
    import bpy

    from blender_lib import env_details as ed

    tree_obj = ed.build_botanical_tree(
        "CourtyardTree_V4",
        seed=1988,
        trunk_height=2.25,
        trunk_radius=0.14,
        levels=4,
        leaf_clusters_per_tip=11,
        leaf_card_size=0.45,
        sky_hole_ratio=0.22,
        transfer_canopy_normals=True,
        normal_transfer_mix=0.80,
        bark_slot="SLOT_AGED_CEDAR",
        leaf_slot="SLOT_FOLIAGE_LEAF",
        collection=bpy.context.scene.collection,
    )
    # Center XY bottom footprint at (0, 0, 0) cleanly for standalone QA
    xs = [v.co.x for v in tree_obj.data.vertices]
    ys = [v.co.y for v in tree_obj.data.vertices]
    zs = [v.co.z for v in tree_obj.data.vertices]
    cx = 0.5 * (min(xs) + max(xs))
    cy = 0.5 * (min(ys) + max(ys))
    min_z = min(zs)
    for v in tree_obj.data.vertices:
        v.co.x -= cx
        v.co.y -= cy
        v.co.z -= min_z
    tree_obj.data.update()
    return [tree_obj]


def main() -> None:
    """Build standalone asset, run Gate 3 QA, and export `asset.blend`."""
    import bpy

    from blender_lib import asset_qa
    from blender_lib.geo_primitives import save_asset_blend

    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    objs = build_asset()
    qa = asset_qa.audit_standalone_asset(
        objs,
        min_poly_count=200,
    )
    if not qa["passed"]:
        raise RuntimeError(f"courtyard_tree_v4 failed Gate 3 QA: {qa['errors']}")
    save_asset_blend(Path(__file__).resolve().parent / "asset.blend")


if __name__ == "__main__":
    main()
