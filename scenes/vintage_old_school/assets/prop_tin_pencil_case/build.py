"""Standalone asset builder: prop_tin_pencil_case (0.21 x 0.08 x 0.035 m)."""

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
    add_pivot_empty,
    build_mesh_object,
    run_build_and_save,
)

ASSET_ID = "prop_tin_pencil_case"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()
    wx, dy, _hz = 0.21, 0.08, 0.035

    # Lower rounded-edge tin tray (z = 0.00 .. 0.024)
    add_box_bottom(bm, 0.0, 0.0, 0.0, wx, dy, 0.024, bevel=0.005, bevel_segments=2, mat_idx=0)
    # Embossed hinged lid sitting on top (z = 0.023 .. 0.035)
    add_box_bottom(
        bm, 0.0, 0.0, 0.023, wx + 0.004, dy + 0.004, 0.012, bevel=0.004, bevel_segments=2, mat_idx=0
    )
    # Rear hinge barrels along +Y
    for hx in (-0.065, 0.065):
        add_cylinder(
            bm,
            (hx, dy * 0.5 + 0.002, 0.024),
            0.003,
            0.003,
            0.022,
            segments=8,
            rot_deg=(0.0, 90.0, 0.0),
            mat_idx=0,
        )

    obj = build_mesh_object(ASSET_ID, bm, ["SLOT_METAL_IRON"], uv_scale=4.0)
    add_pivot_empty("PIVOT_PENCIL_LID", (0.0, 0.04, 0.025), parent=obj, axis_display_size=0.04)
    return obj


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
