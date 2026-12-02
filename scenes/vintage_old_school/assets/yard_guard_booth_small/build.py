"""Standalone asset builder: yard_guard_booth_small (3.20 x 2.80 x 2.95 m).

Upgraded 1980s Chinese school gatehouse / guard booth with multi-material brick walls,
concrete plinth/sills/lintels, recessed green-framed check-in windows with glass on both
street (-Y) and gate (-X) sides, courtyard wooden entry door (+Y), and ribbed clay-tile roof.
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
    add_sphere,
    build_mesh_object,
    run_build_and_save,
)

ASSET_ID = "yard_guard_booth_small"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    # Slots:
    # 0 = SLOT_BRICK_RED, 1 = SLOT_CONCRETE_AGED, 2 = SLOT_DADO_GREEN,
    # 3 = SLOT_GLASS_CLEAR (arch_glass_mat), 4 = SLOT_WOOD_DESK, 5 = SLOT_ROOF_TILE,
    # 6 = SLOT_METAL_IRON, 7 = warm_room_mat, 8 = laundry_cream_linen_mat, 9 = porch_bulb_glow_mat
    bm = bmesh.new()
    wx, dy = 3.20, 2.80
    wall_h = 2.38

    # 1. Concrete foundation plinth (SLOT_CONCRETE_AGED = 1) & red-brick body (SLOT_BRICK_RED = 0)
    add_box_bottom(bm, 0.0, 0.0, 0.0, wx + 0.16, dy + 0.16, 0.20, bevel=0.008, mat_idx=1)
    add_box_bottom(bm, 0.0, 0.0, 0.20, wx, dy, 2.18, bevel=0.006, mat_idx=0)
    # Concrete eaves cornice trim
    add_box_bottom(bm, 0.0, 0.0, 2.30, wx + 0.12, dy + 0.12, 0.10, bevel=0.006, mat_idx=1)

    # 2. Street-facing (-Y) check-in window: sill/lintel + warm interior + curtains + glass
    wy_s = -dy * 0.5
    add_box_bottom(bm, 0.0, wy_s - 0.06, 0.96, 1.48, 0.14, 0.09, bevel=0.005, mat_idx=1)
    add_box_bottom(bm, 0.0, wy_s - 0.04, 2.02, 1.52, 0.10, 0.11, bevel=0.005, mat_idx=1)
    add_box_bottom(bm, 0.0, wy_s - 0.004, 1.05, 1.32, 0.008, 0.97, mat_idx=7)
    for cx_off in (-0.44, 0.44):
        add_box_bottom(bm, cx_off, wy_s - 0.009, 1.08, 0.36, 0.012, 0.90, mat_idx=8)
    add_box_bottom(bm, 0.0, wy_s - 0.018, 1.05, 1.32, 0.016, 0.97, mat_idx=3)
    for mx in (-0.64, -0.22, 0.22, 0.64):
        add_box_bottom(bm, mx, wy_s - 0.03, 1.05, 0.045, 0.05, 0.97, mat_idx=2)
    for mz in (1.05, 1.52, 1.98):
        add_box_bottom(bm, 0.0, wy_s - 0.03, mz, 1.32, 0.05, 0.045, mat_idx=2)

    # 3. Gate-facing (-X) sliding pass-through window + wooden registration shelf & visitor logbook
    wx_w = -wx * 0.5
    add_box_bottom(bm, wx_w - 0.06, 0.0, 0.96, 0.14, 1.28, 0.09, bevel=0.005, mat_idx=1)
    add_box_bottom(bm, wx_w - 0.04, 0.0, 2.02, 0.10, 1.32, 0.11, bevel=0.005, mat_idx=1)
    add_box_bottom(bm, wx_w - 0.004, 0.0, 1.05, 0.008, 1.14, 0.97, mat_idx=7)
    for cy_off in (-0.38, 0.38):
        add_box_bottom(bm, wx_w - 0.009, cy_off, 1.08, 0.012, 0.32, 0.90, mat_idx=8)
    add_box_bottom(bm, wx_w - 0.018, 0.0, 1.05, 0.016, 1.14, 0.97, mat_idx=3)
    for my in (-0.55, 0.0, 0.55):
        add_box_bottom(bm, wx_w - 0.03, my, 1.05, 0.05, 0.045, 0.97, mat_idx=2)
    for mz in (1.05, 1.52, 1.98):
        add_box_bottom(bm, wx_w - 0.03, 0.0, mz, 0.05, 1.14, 0.045, mat_idx=2)
    # Protruding wooden check-in shelf (`门卫登记台`) + open cream visitor logbook
    add_box_bottom(bm, wx_w - 0.14, 0.0, 0.96, 0.24, 1.18, 0.045, bevel=0.004, mat_idx=4)
    add_box_bottom(
        bm,
        wx_w - 0.15,
        -0.12,
        1.005,
        0.16,
        0.26,
        0.022,
        rot_deg=(0.0, 0.0, 8.0),
        bevel=0.003,
        mat_idx=8,
    )

    # Caged glowing bulkhead porch lamps above -X gate window & +Y courtyard entry door
    add_cylinder(
        bm,
        (wx_w - 0.06, 0.0, 2.26),
        0.11,
        0.04,
        0.05,
        segments=12,
        rot_deg=(0.0, -90.0, 0.0),
        mat_idx=6,
    )
    add_sphere(bm, (wx_w - 0.11, 0.0, 2.24), 0.042, u_segments=8, v_segments=6, mat_idx=9)

    # 4. Courtyard-facing (+Y) wooden entry door (SLOT_WOOD_DESK = 4) & glowing bulkhead porch lamp
    wy_n = dy * 0.5
    add_box_bottom(bm, 0.45, wy_n + 0.02, 0.20, 0.92, 0.06, 2.02, bevel=0.004, mat_idx=2)
    add_box_bottom(bm, 0.45, wy_n + 0.035, 0.22, 0.80, 0.04, 1.94, bevel=0.004, mat_idx=4)
    add_cylinder(
        bm,
        (0.45, wy_n + 0.06, 2.26),
        0.11,
        0.04,
        0.05,
        segments=12,
        rot_deg=(-90.0, 0.0, 0.0),
        mat_idx=6,
    )
    add_sphere(bm, (0.45, wy_n + 0.11, 2.24), 0.042, u_segments=8, v_segments=6, mat_idx=9)

    # 5. Overhanging pitched clay-tile roof + wood rafters + eaves gutters + gable verge copings
    for side in (-1.0, 1.0):
        add_box(
            bm,
            (0.0, side * 0.85, 2.66),
            (wx + 0.58, 1.88, 0.10),
            rot_deg=(-side * 19.0, 0.0, 0.0),
            bevel=0.01,
            mat_idx=5,
        )
        for rx_i in range(-7, 8):
            add_box(
                bm,
                (rx_i * 0.25, side * 0.85, 2.71),
                (0.05, 1.86, 0.045),
                rot_deg=(-side * 19.0, 0.0, 0.0),
                mat_idx=5,
            )
        # Exposed under-eave timber rafter tails + iron eaves gutters
        for rf_i in range(7):
            rf_x = -wx * 0.5 + 0.20 + rf_i * ((wx - 0.40) / 6.0)
            add_box(
                bm,
                (rf_x, side * (dy * 0.5 + 0.18), wall_h - 0.03),
                (0.055, 0.42, 0.07),
                rot_deg=(-side * 19.0, 0.0, 0.0),
                mat_idx=4,
            )
        add_box_bottom(
            bm,
            0.0,
            side * (dy * 0.5 + 0.34),
            wall_h - 0.10,
            wx + 0.54,
            0.09,
            0.08,
            bevel=0.004,
            mat_idx=6,
        )
    # Sloped concrete gable verge copings on -X and +X roof ends
    for sx_g in (-1.0, 1.0):
        for side in (-1.0, 1.0):
            add_box(
                bm,
                (sx_g * (wx * 0.5 + 0.24), side * 0.85, 2.66),
                (0.14, 1.88, 0.13),
                rot_deg=(-side * 19.0, 0.0, 0.0),
                bevel=0.006,
                mat_idx=1,
            )
    # Front-left galvanized iron corner downspout
    add_cylinder(
        bm,
        (-wx * 0.5 - 0.05, -dy * 0.5 + 0.10, wall_h * 0.5),
        0.036,
        0.036,
        wall_h,
        segments=8,
        mat_idx=6,
    )
    add_box_bottom(bm, 0.0, 0.0, 2.86, wx + 0.62, 0.20, 0.12, bevel=0.015, mat_idx=5)

    return build_mesh_object(
        ASSET_ID,
        bm,
        [
            "SLOT_BRICK_RED",
            "SLOT_CONCRETE_AGED",
            "SLOT_DADO_GREEN",
            "SLOT_GLASS_CLEAR",
            "SLOT_WOOD_DESK",
            "SLOT_ROOF_TILE",
            "SLOT_METAL_IRON",
            "SLOT_WALL_PLASTER",
            "SLOT_CURTAIN_FABRIC",
            "SLOT_WALL_PLASTER",
        ],
        uv_scale=0.6,
    )


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
