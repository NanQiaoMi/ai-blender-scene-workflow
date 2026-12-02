"""Standalone asset builder: prop_street_bulletin_signpost (3.20 x 0.90 x 2.95 m).

1980s Chinese county-town street civic fixtures:
1) Red-brick & timber neighborhood committee propaganda blackboard (`红星街道宣传栏`)
   with corrugated clay-tile eaves cap (`_Board` -> `street_bulletin_decal.png`);
2) Iconic tall steel pole carrying a classic blue-and-white enamel street nameplate
   (`红星路 HONGXING LU`, `prop_street_bulletin_signpost_Sign` -> `street_sign_decal.png`);
3) Circular ribbed cast-iron road manhole cover & concrete curbstone bollards.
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
    add_box,
    add_box_bottom,
    add_cylinder,
    build_mesh_object,
    run_build_and_save,
)

ASSET_ID = "prop_street_bulletin_signpost"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    # Material indices:
    # 0 = SLOT_BRICK_RED (brick bulletin piers & plinth)
    # 1 = SLOT_CONCRETE_AGED (concrete cap, curb bollards, cast-iron ring surround)
    # 2 = SLOT_WOOD_DESK (blackboard wooden frame & roof rafters)
    # 3 = SLOT_ROOF_TILE (rebound in lookdev -> clay-tile eaves roof)
    # 4 = SLOT_METAL_IRON (street sign steel pole, brackets, cast-iron manhole cover)
    bm = bmesh.new()

    # 1. Brick-and-wood neighborhood propaganda bulletin kiosk (centered at x = -0.45)
    bx = -0.45
    add_box_bottom(bm, bx, 0.0, 0.0, 2.28, 0.42, 0.14, bevel=0.008, mat_idx=1)
    # Twin brick supporting piers
    for sx in (-0.98, 0.98):
        add_box_bottom(bm, bx + sx, 0.0, 0.14, 0.28, 0.28, 2.04, bevel=0.006, mat_idx=0)
        add_box_bottom(bm, bx + sx, 0.0, 2.18, 0.34, 0.34, 0.08, bevel=0.006, mat_idx=1)
    # Low brick apron wall & wooden frame surround
    add_box_bottom(bm, bx, 0.0, 0.14, 1.72, 0.22, 0.68, mat_idx=0)
    add_box_bottom(bm, bx, 0.0, 0.82, 1.82, 0.28, 0.08, bevel=0.005, mat_idx=1)
    # Wooden frame molding around blackboard panel (z = 0.90 .. 2.08)
    add_box_bottom(bm, bx, 0.0, 0.90, 1.72, 0.10, 1.18, bevel=0.005, mat_idx=2)

    # Double-pitched clay-tile rain roof cap over bulletin board (z = 2.24 .. 2.66)
    for side in (-1.0, 1.0):
        add_box(
            bm,
            (bx, side * 0.26, 2.42),
            (2.58, 0.56, 0.08),
            rot_deg=(-side * 22.0, 0.0, 0.0),
            bevel=0.006,
            mat_idx=3,
        )
        for ri in range(11):
            rx = bx - 1.20 + ri * 0.24
            add_box(
                bm,
                (rx, side * 0.26, 2.465),
                (0.048, 0.54, 0.042),
                rot_deg=(-side * 22.0, 0.0, 0.0),
                mat_idx=3,
            )
    add_box_bottom(bm, bx, 0.0, 2.54, 2.62, 0.16, 0.10, bevel=0.01, mat_idx=3)

    # 2. Classic 1980s Chinese blue-and-white enamel street sign pole (at x = +1.25)
    px = 1.25
    add_cylinder(bm, (px, 0.0, 0.12), 0.14, 0.12, 0.24, segments=12, mat_idx=1)
    add_cylinder(bm, (px, 0.0, 1.48), 0.032, 0.028, 2.76, segments=12, mat_idx=4)
    # Decorative finial ball at top of street sign pole
    add_cylinder(bm, (px, 0.0, 2.88), 0.048, 0.020, 0.08, segments=12, mat_idx=4)
    # Mounting collars & sign backing bracket
    for cz in (2.36, 2.72):
        add_cylinder(bm, (px, 0.0, cz), 0.042, 0.042, 0.04, segments=10, mat_idx=4)
    add_box_bottom(bm, px, 0.0, 2.34, 0.88, 0.045, 0.40, bevel=0.004, mat_idx=4)

    # 3. Circular ribbed cast-iron road manhole cover seated flush into asphalt edge (-Y = -1.95).
    # Sidewalk top is at world z=-0.045, roadway asphalt top is at world z=-0.080 (delta -0.035).
    # Embed collar base down to -0.050 so it never floats or casts a gap shadow.
    mx, my = 0.35, -1.95
    asphalt_z = -0.035
    add_cylinder(bm, (mx, my, asphalt_z - 0.004), 0.42, 0.42, 0.022, segments=24, mat_idx=1)
    add_cylinder(bm, (mx, my, asphalt_z + 0.004), 0.35, 0.35, 0.012, segments=24, mat_idx=4)
    for ri in range(6):
        ang = ri * 30.0
        add_box(
            bm,
            (mx, my, asphalt_z + 0.011),
            (0.64, 0.018, 0.005),
            rot_deg=(0.0, 0.0, ang),
            mat_idx=4,
        )

    root_obj = build_mesh_object(
        ASSET_ID,
        bm,
        [
            "SLOT_BRICK_RED",
            "SLOT_CONCRETE_AGED",
            "SLOT_WOOD_DESK",
            "SLOT_ROOF_TILE",
            "SLOT_METAL_IRON",
        ],
        uv_scale=0.8,
    )

    # Dedicated child blackboard decal panel facing -Y (`street_bulletin_decal.png`)
    bm_board = bmesh.new()
    add_box_bottom(bm_board, bx, -0.056, 0.96, 1.58, 0.02, 1.04, mat_idx=0)
    board_obj = build_mesh_object(f"{ASSET_ID}_Board", bm_board, ["SLOT_CHALKBOARD"], uv_scale=1.0)
    board_obj.parent = root_obj

    # Dedicated child street nameplate plaque facing -Y (`street_sign_decal.png`)
    bm_sign = bmesh.new()
    add_box_bottom(bm_sign, px, -0.032, 2.37, 0.82, 0.016, 0.34, mat_idx=0)
    sign_obj = build_mesh_object(f"{ASSET_ID}_Sign", bm_sign, ["SLOT_WALL_PLASTER"], uv_scale=1.0)
    sign_obj.parent = root_obj
    return root_obj


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
