"""Standalone asset builder: yard_outdoor_faucet_post (0.48 x 0.48 x 0.92 m)."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import bmesh  # noqa: E402
import bpy  # noqa: E402

from scenes.vintage_old_school.assets._geo_utils import (  # noqa: E402
    add_box_bottom,
    add_cylinder,
    build_mesh_object,
    run_build_and_save,
)

ASSET_ID = "yard_outdoor_faucet_post"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()
    # Low square concrete splash basin + upright drinking-faucet pillar + spout
    add_box_bottom(bm, 0.0, 0.0, 0.0, 0.48, 0.48, 0.14, bevel=0.008, mat_idx=0)
    add_box_bottom(bm, 0.0, 0.10, 0.14, 0.22, 0.22, 0.78, bevel=0.008, mat_idx=0)
    add_cylinder(
        bm, (0.0, -0.06, 0.78), 0.015, 0.015, 0.16, segments=10, rot_deg=(90.0, 0.0, 0.0), mat_idx=0
    )
    add_cylinder(bm, (0.0, -0.13, 0.74), 0.012, 0.012, 0.06, segments=10, mat_idx=0)

    return build_mesh_object(ASSET_ID, bm, ["SLOT_CONCRETE_AGED"], uv_scale=2.0)


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
