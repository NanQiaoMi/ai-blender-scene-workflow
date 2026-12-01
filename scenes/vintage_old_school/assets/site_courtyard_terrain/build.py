"""Standalone asset builder: site_courtyard_terrain (44 x 46 m courtyard + 320 m world ground).

Upgraded with a full 320 m x 320 m continuous 3D ground skirt (grassy surrounding campus
meadow + outside asphalt street + raised sidewalks + courtyard concrete paving + painted
basketball court lines) so there is ZERO empty blue void in any 360-degree camera angle!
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
    build_mesh_object,
    run_build_and_save,
)

ASSET_ID = "site_courtyard_terrain"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()
    wx, dy = 44.00, 46.00

    # 1. Vast 320 x 320 m surrounding grassy ground plane (z = 0.00 .. 0.32, SLOT_FOLIAGE_LEAF = 1)
    add_box_bottom(bm, 0.0, 0.0, -0.08, 320.0, 320.0, 0.40, mat_idx=1)

    # 2. Outside asphalt street running east-west in front of school gate (y = -24 .. -33)
    add_box_bottom(bm, 0.0, -28.5, 0.32, 220.0, 8.6, 0.04, mat_idx=0)
    # Raised concrete sidewalks along both sides of the outside street
    add_box_bottom(bm, 0.0, -23.4, 0.32, 220.0, 1.8, 0.09, bevel=0.01, mat_idx=0)
    add_box_bottom(bm, 0.0, -33.6, 0.32, 220.0, 1.8, 0.09, bevel=0.01, mat_idx=0)

    # 3. Main 44 x 46 m schoolyard concrete paving slab (z = 0.00 .. 0.37, SLOT_CONCRETE_AGED = 0)
    add_box_bottom(bm, 0.0, 0.0, 0.0, wx, dy, 0.37, mat_idx=0)
    for ix in range(-4, 5):
        for iy in range(-4, 5):
            add_box_bottom(
                bm,
                ix * 4.4,
                iy * 4.6,
                0.37,
                4.36,
                4.56,
                0.03,
                bevel=0.006,
                mat_idx=0,
            )

    # 4. Crisp painted white basketball half-court boundary lines (SLOT_WALL_PLASTER = 2)
    cx, cy = -10.5, -10.0
    add_box_bottom(bm, cx, cy - 5.5, 0.401, 11.0, 0.09, 0.004, mat_idx=2)
    add_box_bottom(bm, cx, cy + 5.5, 0.401, 11.0, 0.09, 0.004, mat_idx=2)
    add_box_bottom(bm, cx - 5.5, cy, 0.401, 0.09, 11.0, 0.004, mat_idx=2)
    add_box_bottom(bm, cx + 5.5, cy, 0.401, 0.09, 11.0, 0.004, mat_idx=2)

    return build_mesh_object(
        ASSET_ID,
        bm,
        ["SLOT_CONCRETE_AGED", "SLOT_FOLIAGE_LEAF", "SLOT_WALL_PLASTER"],
        uv_scale=0.18,
    )


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
