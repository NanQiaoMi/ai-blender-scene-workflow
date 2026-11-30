"""Standalone asset builder: prop_chalk_box_eraser (0.32 x 0.10 x 0.06 m)."""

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

    # Open wooden chalk box on the left (x = -0.08)
    add_box_bottom(bm, -0.08, 0.0, 0.0, 0.12, 0.085, 0.055, bevel=0.002, mat_idx=0)
    # Scattered chalk sticks resting beside the box
    for _i, (cx, cy, yaw) in enumerate(
        ((-0.01, -0.015, 18.0), (0.015, 0.01, -12.0), (0.0, 0.025, 42.0))
    ):
        add_cylinder(
            bm,
            (cx, cy, 0.006),
            0.005,
            0.005,
            0.068,
            segments=8,
            rot_deg=(0.0, 90.0, yaw),
            mat_idx=0,
        )

    # Felt-pad wooden chalkboard eraser on the right (x = +0.095)
    add_box_bottom(bm, 0.095, 0.0, 0.0, 0.125, 0.052, 0.022, bevel=0.002, mat_idx=0)
    add_box_bottom(bm, 0.095, 0.0, 0.022, 0.120, 0.044, 0.020, bevel=0.004, mat_idx=0)

    return build_mesh_object(ASSET_ID, bm, ["SLOT_WOOD_DESK"], uv_scale=4.0)


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
