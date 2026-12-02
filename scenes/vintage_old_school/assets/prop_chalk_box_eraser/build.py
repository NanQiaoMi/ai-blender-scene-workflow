"""Standalone asset builder: prop_chalk_box_eraser (0.32 x 0.11 x 0.065 m).

Detailed wooden chalk box packed with white & yellow chalk sticks, loose chalk pieces
resting on the lectern ledge, and a 2-layer grooved wood + felt chalkboard eraser.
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
    build_mesh_object,
    run_build_and_save,
)

ASSET_ID = "prop_chalk_box_eraser"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()

    # 1. Hollow 4-walled open wooden chalk box on the left (x = -0.085, SLOT_WOOD_DESK = 0)
    bx, by = -0.085, 0.0
    bw, bd, bh, wt = 0.125, 0.088, 0.054, 0.007
    add_box_bottom(bm, bx, by, 0.0, bw, bd, wt, bevel=0.001, mat_idx=0)
    add_box_bottom(bm, bx, by - bd * 0.5 + wt * 0.5, wt, bw, wt, bh - wt, bevel=0.001, mat_idx=0)
    add_box_bottom(bm, bx, by + bd * 0.5 - wt * 0.5, wt, bw, wt, bh - wt, bevel=0.001, mat_idx=0)
    add_box_bottom(bm, bx - bw * 0.5 + wt * 0.5, by, wt, wt, bd - 2 * wt, bh - wt, mat_idx=0)
    add_box_bottom(bm, bx + bw * 0.5 - wt * 0.5, by, wt, wt, bd - 2 * wt, bh - wt, mat_idx=0)

    # Packed upright white & yellow cylindrical chalk sticks inside the open box
    for ix in range(4):
        for iy in range(4):
            cx = bx - 0.036 + ix * 0.024
            cy = by - 0.024 + iy * 0.016
            chalk_len = 0.058 + ((ix + iy) % 3) * 0.006
            mat = 2 if (ix == 3 and iy % 2 == 0) else 1  # white=1, yellow=2
            add_cylinder(
                bm,
                (cx, cy, wt + chalk_len * 0.5),
                0.0048,
                0.0044,
                chalk_len,
                segments=8,
                rot_deg=(((ix - 1.5) * 4.0), (iy - 1.5) * 3.0, 0.0),
                mat_idx=mat,
            )

    # 3 loose chalk sticks & stubs resting beside the box
    for cx, cy, clen, yaw, mat in (
        (-0.005, -0.018, 0.064, 18.0, 1),
        (0.015, 0.012, 0.046, -14.0, 2),
        (0.002, 0.028, 0.035, 42.0, 1),
    ):
        add_cylinder(
            bm,
            (cx, cy, 0.005),
            0.0048,
            0.0044,
            clen,
            segments=8,
            rot_deg=(0.0, 90.0, yaw),
            mat_idx=mat,
        )

    # 2. Felt-pad (mat_idx=3) + grooved wooden handle (mat_idx=0) chalkboard eraser at x = +0.098
    add_box_bottom(bm, 0.098, 0.0, 0.0, 0.130, 0.054, 0.020, bevel=0.002, mat_idx=3)
    add_box_bottom(bm, 0.098, 0.0, 0.020, 0.128, 0.050, 0.014, bevel=0.003, mat_idx=0)
    add_box_bottom(bm, 0.098, 0.0, 0.034, 0.122, 0.038, 0.012, bevel=0.004, mat_idx=0)

    return build_mesh_object(
        ASSET_ID,
        bm,
        ["SLOT_WOOD_DESK", "SLOT_WALL_PLASTER", "SLOT_WOOD_DESK", "SLOT_CHALKBOARD"],
        uv_scale=4.0,
    )


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
