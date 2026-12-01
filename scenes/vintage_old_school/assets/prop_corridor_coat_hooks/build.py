"""Standalone asset builder: prop_corridor_coat_hooks (0.08 x 1.50 x 0.14 m)."""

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

ASSET_ID = "prop_corridor_coat_hooks"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()
    dy = 1.50

    # Beveled wooden wall rail strip
    add_box_bottom(bm, -0.02, 0.0, 0.0, 0.028, dy, 0.12, bevel=0.004, mat_idx=0)

    # 8 evenly spaced peg hooks along rail
    for i in range(8):
        py = -0.63 + i * 0.18
        add_cylinder(
            bm,
            (0.018, py, 0.065),
            0.008,
            0.011,
            0.055,
            segments=10,
            rot_deg=(0.0, 72.0, 0.0),
            mat_idx=0,
        )

    return build_mesh_object(ASSET_ID, bm, ["SLOT_WOOD_DESK"], uv_scale=2.0)


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
