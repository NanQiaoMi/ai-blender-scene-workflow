"""Standalone asset builder: ext_facade_north_south_ends (10.00 x 0.24 x 7.20 m).

Upgraded with real recessed multi-pane gable windows on both floors, concrete sills,
lintels, pilasters, and belt courses so the south/north end facades look architectural.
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

ASSET_ID = "ext_facade_north_south_ends"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()
    wx, dy, hz = 10.00, 0.24, 7.20

    # Two-story red-brick end wall (SLOT_BRICK_RED = 0)
    add_box_bottom(bm, 0.0, 0.0, 0.0, wx, dy, hz, mat_idx=0)

    # Concrete belt course, eaves cornice & vertical brick pilasters (SLOT_CONCRETE_AGED = 1)
    add_box_bottom(bm, 0.0, -dy * 0.5 - 0.03, 3.48, wx + 0.10, 0.07, 0.20, bevel=0.006, mat_idx=1)
    add_box_bottom(
        bm, 0.0, -dy * 0.5 - 0.04, hz - 0.22, wx + 0.14, 0.09, 0.22, bevel=0.006, mat_idx=1
    )
    for px in (-4.82, -1.65, 1.65, 4.82):
        add_box_bottom(bm, px, -dy * 0.5 - 0.03, 0.0, 0.36, 0.06, hz, bevel=0.006, mat_idx=0)

    # Recessed architectural gable windows on BOTH floors (3 bays x 2 floors)
    for floor_z in (0.95, 4.55):
        for wx_c in (-3.22, 0.0, 3.22):
            ow, oh = 1.68, 1.72
            # Concrete sill & lintel
            add_box_bottom(
                bm,
                wx_c,
                -dy * 0.5 - 0.06,
                floor_z - 0.10,
                ow + 0.16,
                0.13,
                0.11,
                bevel=0.005,
                mat_idx=1,
            )
            add_box_bottom(
                bm,
                wx_c,
                -dy * 0.5 - 0.03,
                floor_z + oh,
                ow + 0.20,
                0.07,
                0.14,
                bevel=0.005,
                mat_idx=1,
            )
            # Dark interior depth & reflective glass (mat_idx=3 dark, mat_idx=2 green mullions)
            add_box_bottom(bm, wx_c, -dy * 0.5 - 0.008, floor_z, ow, 0.015, oh, mat_idx=3)
            for dx_m in (-0.82, -0.41, 0.0, 0.41, 0.82):
                add_box_bottom(
                    bm, wx_c + dx_m, -dy * 0.5 - 0.025, floor_z, 0.042, 0.045, oh, mat_idx=2
                )
            for dz_m in (0.02, 0.45, 0.90, 1.32, oh - 0.04):
                add_box_bottom(
                    bm, wx_c, -dy * 0.5 - 0.025, floor_z + dz_m, ow, 0.045, 0.042, mat_idx=2
                )

    return build_mesh_object(
        ASSET_ID,
        bm,
        ["SLOT_BRICK_RED", "SLOT_CONCRETE_AGED", "SLOT_DADO_GREEN", "SLOT_CHALKBOARD"],
        uv_scale=0.5,
    )


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
