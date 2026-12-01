"""Standalone asset builder: env_alley_courtyard_house (11.50 x 8.20 x 5.20 m).

Traditional 1980s Chinese single-story/1.5-story red-brick & grey-stucco residential
courtyard house (平房院落) with pitched clay-tile roof, brick chimney, wooden courtyard
gate, and warm glowing neighborhood windows.
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import bmesh  # noqa: E402
import bpy  # noqa: E402

from scenes.vintage_old_school.assets._geo_utils import (  # noqa: E402
    add_box,
    add_box_bottom,
    build_mesh_object,
    run_build_and_save,
)

ASSET_ID = "env_alley_courtyard_house"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()
    wx, dy = 11.50, 8.20
    wall_h = 3.40
    roof_h = 1.85

    # Red-brick plinth + weathered plaster/brick house body
    add_box_bottom(bm, 0.0, 0.0, 0.0, wx + 0.18, dy + 0.18, 0.42, mat_idx=0)
    add_box_bottom(bm, 0.0, 0.0, 0.42, wx, dy, wall_h - 0.42, mat_idx=0)

    # Recessed front & back residential windows + wooden door
    for side_y in (-1.0, 1.0):
        fy = side_y * (dy * 0.5)
        for bx in (-3.6, -1.2, 1.6, 3.8):
            add_box_bottom(bm, bx, fy + side_y * 0.04, 0.95, 1.38, 0.10, 0.09, mat_idx=1)
            add_box_bottom(bm, bx, fy + side_y * 0.02, 1.04, 1.26, 0.03, 1.32, mat_idx=3)
            for dx_m in (-0.61, 0.0, 0.61):
                add_box_bottom(
                    bm, bx + dx_m, fy + side_y * 0.035, 1.04, 0.04, 0.04, 1.32, mat_idx=2
                )
            add_box_bottom(bm, bx, fy + side_y * 0.035, 1.68, 1.26, 0.04, 0.04, mat_idx=2)
        add_box_bottom(bm, 0.20, fy + side_y * 0.03, 0.12, 1.05, 0.06, 2.18, mat_idx=2)

    # Double-pitched clay-tile roof + brick chimney (mat_idx=4 -> clay roof tiles)
    half_y = (dy + 1.0) * 0.5
    slope_len = math.hypot(half_y, roof_h)
    pitch_deg = math.degrees(math.atan2(roof_h, half_y))
    for side in (-1.0, 1.0):
        add_box(
            bm,
            (0.0, side * half_y * 0.5, wall_h + roof_h * 0.5),
            (wx + 0.85, slope_len + 0.12, 0.14),
            rot_deg=(side * pitch_deg, 0.0, 0.0),
            bevel=0.01,
            mat_idx=4,
        )
    add_box_bottom(
        bm, 0.0, 0.0, wall_h + roof_h - 0.05, wx + 0.90, 0.24, 0.18, bevel=0.02, mat_idx=4
    )
    add_box_bottom(bm, 3.4, -1.2, wall_h + 0.5, 0.55, 0.55, 1.85, mat_idx=0)

    return build_mesh_object(
        ASSET_ID,
        bm,
        [
            "SLOT_BRICK_RED",
            "SLOT_CONCRETE_AGED",
            "SLOT_DADO_GREEN",
            "SLOT_CHALKBOARD",
            "SLOT_WOOD_DESK",
        ],
        uv_scale=0.5,
    )


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
