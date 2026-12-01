"""Standalone asset builder: env_alley_courtyard_house (12.00 x 9.40 x 5.65 m).

Richly detailed 1980s Chinese mountain-county single-story red-brick courtyard house
(老县城瓦房平房院落): sealed brick gable ends, corrugated clay-tile pitched roof with
front timber porch eaves & rafters, openable wooden window shutters, hanging bamboo laundry
pole with drying cloth, stone doorstep & potted flowers, side coal-storage lean-to with
stacked briquettes, brick chimney with concrete cap, galvanized rain downspout, & rooftop
Yagi TV antenna.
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
    add_cylinder,
    build_mesh_object,
    run_build_and_save,
)

ASSET_ID = "env_alley_courtyard_house"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    # Keep material slot 4 as SLOT_ROOF_TILE (rebound to HeroMat_ClayRoofTiles in lookdev!)
    # 0 = SLOT_BRICK_RED
    # 1 = SLOT_CONCRETE_AGED
    # 2 = SLOT_DADO_GREEN
    # 3 = SLOT_CHALKBOARD
    # 4 = SLOT_ROOF_TILE
    # 5 = SLOT_WOOD_DESK (timber eaves posts, rafters, shutters, bamboo pole)
    # 6 = SLOT_WALL_PLASTER (drying laundry cloth, house number plaque)
    # 7 = SLOT_METAL_IRON (downspout, rooftop TV aerial)
    bm = bmesh.new()
    wx, dy = 11.50, 8.20
    wall_h = 3.40
    roof_h = 1.85

    # 1. Concrete plinth + red-brick house body + concrete eaves cornice
    add_box_bottom(bm, 0.0, 0.0, 0.0, wx + 0.18, dy + 0.18, 0.42, bevel=0.008, mat_idx=1)
    add_box_bottom(bm, 0.0, 0.0, 0.42, wx, dy, wall_h - 0.42, mat_idx=0)
    add_box_bottom(bm, 0.0, 0.0, wall_h - 0.18, wx + 0.14, dy + 0.14, 0.18, bevel=0.006, mat_idx=1)

    # Seal BOTH triangular brick gable ends (-X and +X) under the pitched roof
    for sx in (-1.0, 1.0):
        gx = sx * (wx * 0.5 - 0.12)
        for gi in range(6):
            frac = (gi + 0.5) / 6.0
            gw = dy * (1.0 - frac * 0.94)
            gz = wall_h + gi * (roof_h / 6.0)
            add_box_bottom(bm, gx, 0.0, gz, 0.24, gw, roof_h / 6.0 + 0.04, mat_idx=0)

    # 2. Recessed front & back residential windows + louvered shutters + wooden door + doorstep
    for side_y in (-1.0, 1.0):
        fy = side_y * (dy * 0.5)
        for bx in (-3.6, -1.35, 1.65, 3.85):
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
            # Flanked open wooden shutters on front (+Y) windows
            if side_y > 0.0:
                for sh_s in (-1.0, 1.0):
                    add_box_bottom(
                        bm,
                        bx + sh_s * 0.84,
                        fy + side_y * 0.06,
                        1.04,
                        0.36,
                        0.035,
                        1.30,
                        rot_deg=(0.0, 0.0, sh_s * -10.0),
                        bevel=0.003,
                        mat_idx=5,
                    )
        # Double-leaf wooden house entry door + concrete threshold steps + house number plaque
        add_box_bottom(bm, 0.15, fy + side_y * 0.03, 0.14, 1.12, 0.06, 2.18, bevel=0.004, mat_idx=5)
        add_box_bottom(bm, 0.15, fy + side_y * 0.34, 0.0, 1.42, 0.62, 0.18, bevel=0.006, mat_idx=1)

    # Front (+Y) timber porch awning over entry & living facade, potted plants & laundry pole
    fy_pos = dy * 0.5
    add_box(
        bm, (0.15, fy_pos + 0.62, 2.74), (4.60, 1.32, 0.07), rot_deg=(14.0, 0.0, 0.0), mat_idx=4
    )
    for post_x in (-1.95, 2.25):
        add_cylinder(bm, (post_x, fy_pos + 1.16, 1.32), 0.065, 0.058, 2.52, segments=10, mat_idx=5)
        add_box_bottom(bm, post_x, fy_pos + 1.16, 0.0, 0.24, 0.24, 0.18, bevel=0.005, mat_idx=1)
    # Potted geraniums beside doorstep & house number plaque
    for px in (-0.82, 1.12):
        add_cylinder(bm, (px, fy_pos + 0.36, 0.16), 0.12, 0.16, 0.28, segments=12, mat_idx=0)
        add_cylinder(bm, (px, fy_pos + 0.36, 0.36), 0.16, 0.09, 0.18, segments=10, mat_idx=2)
    add_box_bottom(bm, -0.58, fy_pos + 0.04, 1.92, 0.26, 0.02, 0.14, mat_idx=6)

    # Protruding bamboo laundry pole with hanging drying towels/shirts on front-west wall
    add_cylinder(
        bm,
        (-3.6, fy_pos + 0.52, 2.48),
        0.018,
        0.016,
        2.45,
        segments=8,
        rot_deg=(0.0, 90.0, 0.0),
        mat_idx=5,
    )
    for cx_l, cw, ch, cmat in ((-4.2, 0.44, 0.60, 6), (-3.5, 0.38, 0.52, 2), (-2.9, 0.40, 0.48, 0)):
        add_box_bottom(bm, cx_l, fy_pos + 0.52, 2.46 - ch, cw, 0.03, ch, bevel=0.006, mat_idx=cmat)

    # Small brick & plank coal-storage lean-to against right (+X) gable wall
    add_box_bottom(bm, wx * 0.5 + 0.42, 1.4, 0.0, 0.85, 2.20, 1.05, bevel=0.006, mat_idx=0)
    add_box(
        bm, (wx * 0.5 + 0.46, 1.4, 1.14), (0.98, 2.30, 0.05), rot_deg=(0.0, 14.0, 0.0), mat_idx=5
    )

    # 3. Double-pitched corrugated clay-tile roof + brick chimney + downspout + TV aerial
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

    # Galvanized rainwater downspouts & rooftop Yagi TV antenna
    for sx in (-1.0, 1.0):
        add_cylinder(
            bm,
            (sx * (wx * 0.5 + 0.06), fy_pos - 0.14, wall_h * 0.5),
            0.042,
            0.042,
            wall_h,
            segments=8,
            mat_idx=7,
        )
    az_base = wall_h + roof_h - 0.10
    add_cylinder(bm, (-2.6, 0.25, az_base + 0.95), 0.020, 0.016, 1.90, segments=8, mat_idx=7)
    add_cylinder(
        bm,
        (-2.6, 0.25, az_base + 1.80),
        0.012,
        0.012,
        1.18,
        segments=8,
        rot_deg=(0.0, 90.0, 0.0),
        mat_idx=7,
    )
    for ex_off in (-0.42, -0.14, 0.14, 0.42):
        add_box_bottom(bm, -2.6 + ex_off, 0.25, az_base + 1.79, 0.015, 0.68, 0.015, mat_idx=7)

    return build_mesh_object(
        ASSET_ID,
        bm,
        [
            "SLOT_BRICK_RED",
            "SLOT_CONCRETE_AGED",
            "SLOT_DADO_GREEN",
            "SLOT_CHALKBOARD",
            "SLOT_ROOF_TILE",
            "SLOT_WOOD_DESK",
            "SLOT_WALL_PLASTER",
            "SLOT_METAL_IRON",
        ],
        uv_scale=0.5,
    )


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
