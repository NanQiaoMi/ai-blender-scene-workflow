"""Standalone asset builder: env_alley_courtyard_house (11.50 x 8.20 x 5.20 m).

Traditional 1980s Chinese single-story red-brick residential courtyard house (平房院落)
with sealed brick gable ends, corrugated clay-tile pitched roof, brick chimney with cap,
concrete eaves trim, wooden entry doors, and recessed multi-pane windows.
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

    # 1. Concrete plinth + red-brick house body + concrete eaves cornice
    add_box_bottom(bm, 0.0, 0.0, 0.0, wx + 0.18, dy + 0.18, 0.42, bevel=0.008, mat_idx=1)
    add_box_bottom(bm, 0.0, 0.0, 0.42, wx, dy, wall_h - 0.42, mat_idx=0)
    add_box_bottom(bm, 0.0, 0.0, wall_h - 0.18, wx + 0.14, dy + 0.14, 0.18, bevel=0.006, mat_idx=1)

    # Seal BOTH triangular brick gable ends (-X and +X) under the pitched roof (zero void!)
    for sx in (-1.0, 1.0):
        gx = sx * (wx * 0.5 - 0.12)
        for gi in range(6):
            frac = (gi + 0.5) / 6.0
            gw = dy * (1.0 - frac * 0.94)
            gz = wall_h + gi * (roof_h / 6.0)
            add_box_bottom(bm, gx, 0.0, gz, 0.24, gw, roof_h / 6.0 + 0.04, mat_idx=0)

    # 2. Recessed front & back residential windows + wooden door
    for side_y in (-1.0, 1.0):
        fy = side_y * (dy * 0.5)
        for bx in (-3.6, -1.2, 1.6, 3.8):
            add_box_bottom(
                bm, bx, fy + side_y * 0.05, 0.95, 1.42, 0.11, 0.09, bevel=0.004, mat_idx=1
            )
            add_box_bottom(
                bm, bx, fy + side_y * 0.04, 2.36, 1.46, 0.08, 0.11, bevel=0.004, mat_idx=1
            )
            add_box_bottom(bm, bx, fy + side_y * 0.02, 1.04, 1.26, 0.03, 1.32, mat_idx=3)
            for dx_m in (-0.61, 0.0, 0.61):
                add_box_bottom(
                    bm, bx + dx_m, fy + side_y * 0.035, 1.04, 0.04, 0.04, 1.32, mat_idx=2
                )
            add_box_bottom(bm, bx, fy + side_y * 0.035, 1.68, 1.26, 0.04, 0.04, mat_idx=2)
        add_box_bottom(bm, 0.20, fy + side_y * 0.03, 0.12, 1.05, 0.06, 2.18, bevel=0.004, mat_idx=2)

    # 3. Double-pitched corrugated clay-tile roof + brick chimney (SLOT_ROOF_TILE = 4)
    roof_wx = wx + 0.85
    half_y = (dy + 1.0) * 0.5
    slope_len = math.hypot(half_y, roof_h)
    pitch_deg = math.degrees(math.atan2(roof_h, half_y))
    for side in (-1.0, 1.0):
        add_box(
            bm,
            (0.0, side * half_y * 0.5, wall_h + roof_h * 0.5),
            (roof_wx, slope_len + 0.12, 0.14),
            rot_deg=(-side * pitch_deg, 0.0, 0.0),
            bevel=0.01,
            mat_idx=4,
        )
        num_ribs = int(roof_wx / 0.42)
        for ri in range(num_ribs + 1):
            rx = -roof_wx * 0.5 + ri * (roof_wx / num_ribs)
            add_box(
                bm,
                (rx, side * half_y * 0.5, wall_h + roof_h * 0.5 + 0.075),
                (0.06, slope_len + 0.10, 0.055),
                rot_deg=(-side * pitch_deg, 0.0, 0.0),
                mat_idx=4,
            )
    add_box_bottom(
        bm, 0.0, 0.0, wall_h + roof_h - 0.05, roof_wx + 0.06, 0.24, 0.20, bevel=0.02, mat_idx=4
    )
    # Brick chimney with concrete coping cap
    add_box_bottom(bm, 3.4, -1.2, wall_h + 0.5, 0.55, 0.55, 1.85, mat_idx=0)
    add_box_bottom(bm, 3.4, -1.2, wall_h + 2.35, 0.68, 0.68, 0.10, bevel=0.01, mat_idx=1)

    return build_mesh_object(
        ASSET_ID,
        bm,
        [
            "SLOT_BRICK_RED",
            "SLOT_CONCRETE_AGED",
            "SLOT_DADO_GREEN",
            "SLOT_CHALKBOARD",
            "SLOT_ROOF_TILE",
        ],
        uv_scale=0.5,
    )


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
