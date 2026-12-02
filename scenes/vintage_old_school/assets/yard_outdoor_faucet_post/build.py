"""Standalone asset builder: yard_outdoor_faucet_post (0.56 x 0.56 x 0.95 m).

Detailed 1980s campus drinking/washing water post: rimmed concrete splash basin with
slatted iron drain grate, upright concrete pillar, brass gooseneck pipe & T-handle tap,
and a classic cream-and-green enamel water bucket resting on the basin rim.
"""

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
    add_lathe,
    build_mesh_object,
    run_build_and_save,
)

ASSET_ID = "yard_outdoor_faucet_post"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()

    # 1. Rimmed concrete splash basin (SLOT_CONCRETE_AGED = 0)
    add_box_bottom(bm, 0.0, 0.0, 0.0, 0.56, 0.56, 0.08, bevel=0.008, mat_idx=0)
    # Four low splash curbs creating recessed wet catch basin
    add_box_bottom(bm, 0.0, -0.24, 0.08, 0.56, 0.08, 0.08, bevel=0.006, mat_idx=0)
    add_box_bottom(bm, 0.0, 0.24, 0.08, 0.56, 0.08, 0.08, bevel=0.006, mat_idx=0)
    add_box_bottom(bm, -0.24, 0.0, 0.08, 0.08, 0.40, 0.08, bevel=0.006, mat_idx=0)
    add_box_bottom(bm, 0.24, 0.0, 0.08, 0.08, 0.40, 0.08, bevel=0.006, mat_idx=0)

    # Slatted iron drain grate centered in basin floor (SLOT_METAL_IRON = 1)
    for gi in range(-2, 3):
        add_box_bottom(bm, gi * 0.036, -0.05, 0.078, 0.014, 0.18, 0.014, mat_idx=1)

    # Upright concrete tap pillar with beveled cap
    add_box_bottom(bm, 0.0, 0.14, 0.08, 0.22, 0.22, 0.80, bevel=0.008, mat_idx=0)
    add_box_bottom(bm, 0.0, 0.14, 0.88, 0.26, 0.26, 0.05, bevel=0.006, mat_idx=0)

    # Brass/iron water pipe elbow, spout & T-handle bibcock valve (SLOT_METAL_IRON = 1)
    add_cylinder(
        bm, (0.0, -0.04, 0.74), 0.016, 0.016, 0.18, segments=10, rot_deg=(90.0, 0.0, 0.0), mat_idx=1
    )
    add_cylinder(bm, (0.0, -0.12, 0.70), 0.013, 0.013, 0.075, segments=10, mat_idx=1)
    add_cylinder(bm, (0.0, -0.08, 0.785), 0.009, 0.009, 0.045, segments=8, mat_idx=1)
    add_box_bottom(bm, 0.0, -0.08, 0.805, 0.075, 0.016, 0.016, bevel=0.003, mat_idx=1)

    # Vintage galvanized metal/enamel water bucket sitting beside basin (x = 0.44, y = -0.10)
    add_lathe(
        bm,
        [
            (0.0, 0.0),
            (0.105, 0.0),
            (0.135, 0.24),
            (0.142, 0.25),
            (0.128, 0.25),
            (0.098, 0.02),
            (0.0, 0.02),
        ],
        segments=18,
        center=(0.44, -0.10, 0.0),
        close_top=False,
        mat_idx=1,
    )

    return build_mesh_object(ASSET_ID, bm, ["SLOT_CONCRETE_AGED", "SLOT_METAL_IRON"], uv_scale=2.0)


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
