"""Standalone asset builder: prop_street_vendor_pushcart (1.58 x 1.92 x 2.18 m).

Authentic 1980s Chinese street vendor pushcart (街头老式冰棍汽水零食推车): twin spoked
26-inch bicycle wheels with dark rubber tires, wooden plank cart frame with twin curved
push handles & rear stand legs, white insulated wooden ice-lolly chest (`老冰棍`) topped
with folded cotton thermal quilt, stacked glass soda bottles & woven bamboo snack basket,
overhead bamboo pole supporting a red-and-cream striped sunshade umbrella, & a dedicated
child signboard `prop_street_vendor_pushcart_Sign` for `pushcart_sign_decal.png`.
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
    add_sphere,
    build_mesh_object,
    run_build_and_save,
)

ASSET_ID = "prop_street_vendor_pushcart"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def _add_spoked_wheel(
    bm: bmesh.types.BMesh,
    cx: float,
    cy: float,
    cz: float,
    radius: float,
    *,
    tire_mat: int = 3,
    rim_mat: int = 1,
) -> None:
    """Build a realistic spoked cart wheel oriented along X axle."""
    segs = 24
    for i in range(segs):
        a0 = (2.0 * math.pi * i) / segs
        a1 = (2.0 * math.pi * (i + 1)) / segs
        am = 0.5 * (a0 + a1)
        seg_len = 2.0 * radius * math.sin(math.pi / segs) * 1.06
        # Dark rubber tire tread
        add_box(
            bm,
            (cx, cy + radius * math.cos(am), cz + radius * math.sin(am)),
            (0.044, seg_len, 0.036),
            rot_deg=(math.degrees(am) + 90.0, 0.0, 0.0),
            mat_idx=tire_mat,
        )
        # Inner steel rim
        rim_r = radius - 0.026
        add_box(
            bm,
            (cx, cy + rim_r * math.cos(am), cz + rim_r * math.sin(am)),
            (0.030, seg_len * 0.94, 0.018),
            rot_deg=(math.degrees(am) + 90.0, 0.0, 0.0),
            mat_idx=rim_mat,
        )
    # Hub & 12 wire spokes
    add_cylinder(
        bm,
        (cx, cy, cz),
        0.028,
        0.028,
        0.075,
        segments=12,
        rot_deg=(0.0, 90.0, 0.0),
        mat_idx=rim_mat,
    )
    for si in range(12):
        ang = (2.0 * math.pi * si) / 12.0
        sr = radius - 0.03
        add_box(
            bm,
            (cx, cy + 0.5 * sr * math.cos(ang), cz + 0.5 * sr * math.sin(ang)),
            (0.005, sr, 0.005),
            rot_deg=(math.degrees(ang), 0.0, 0.0),
            mat_idx=rim_mat,
        )


def build() -> bpy.types.Object:
    # Material indices:
    # 0 = SLOT_WOOD_DESK (weathered plank cart bed, handles, woven basket)
    # 1 = SLOT_METAL_IRON (axle, steel rims, spokes, corner iron brackets, umbrella ribs)
    # 2 = SLOT_WALL_PLASTER (white painted insulated ice-lolly chest & cream umbrella panels)
    # 3 = SLOT_CHALKBOARD (black rubber tires, iron weight)
    # 4 = SLOT_DADO_GREEN (green glass soda bottles, wooden crate)
    # 5 = SLOT_BRICK_RED (rebound in lookdev -> red striped umbrella canopy & red price tags)
    bm = bmesh.new()

    wheel_r = 0.34
    bed_z = 0.42

    # 1. Twin 26-inch spoked bicycle wheels + steel axle + rear folding stand legs
    for sx in (-0.54, 0.54):
        _add_spoked_wheel(bm, sx, -0.05, wheel_r, wheel_r, tire_mat=3, rim_mat=1)
    add_cylinder(
        bm,
        (0.0, -0.05, wheel_r),
        0.016,
        0.016,
        1.18,
        segments=10,
        rot_deg=(0.0, 90.0, 0.0),
        mat_idx=1,
    )
    # Rear steel support legs resting on ground (y = +0.52)
    for sx in (-0.40, 0.40):
        add_box_bottom(bm, sx, 0.50, 0.0, 0.036, 0.036, bed_z, mat_idx=1)
    add_box_bottom(bm, 0.0, 0.50, 0.14, 0.82, 0.026, 0.026, mat_idx=1)

    # 2. Wooden plank flatbed frame + side guard rails + twin extended rear push handles (+Y)
    add_box_bottom(bm, 0.0, 0.02, bed_z, 0.94, 1.24, 0.06, bevel=0.005, mat_idx=0)
    # Individual top deck planks
    for pi in range(6):
        px = -0.38 + pi * 0.152
        add_box_bottom(bm, px, 0.02, bed_z + 0.06, 0.136, 1.22, 0.022, bevel=0.002, mat_idx=0)
    # Side wooden railing frames + iron corner braces
    for sx in (-0.45, 0.45):
        add_box_bottom(bm, sx, 0.02, bed_z + 0.08, 0.036, 1.22, 0.24, bevel=0.003, mat_idx=0)
        # Extended push handles toward +Y (rear)
        add_box(
            bm,
            (sx, 0.82, bed_z + 0.22),
            (0.042, 0.62, 0.042),
            rot_deg=(24.0, 0.0, 0.0),
            bevel=0.004,
            mat_idx=0,
        )
        add_cylinder(
            bm,
            (sx, 1.09, bed_z + 0.34),
            0.024,
            0.024,
            0.14,
            segments=10,
            rot_deg=(66.0, 0.0, 0.0),
            mat_idx=3,
        )
    # Front rail (-Y) & handle crossbar
    add_box_bottom(bm, 0.0, -0.58, bed_z + 0.08, 0.92, 0.036, 0.24, bevel=0.003, mat_idx=0)
    add_box_bottom(bm, 0.0, 0.78, bed_z + 0.16, 0.90, 0.032, 0.032, mat_idx=1)

    # 3. Classic white insulated wooden popsicle/ice-lolly box (`老冰棍箱`) on left half
    box_z = bed_z + 0.082
    add_box_bottom(bm, -0.15, -0.05, box_z, 0.56, 0.72, 0.52, bevel=0.008, mat_idx=2)
    # Top hinged wooden rim + metal clasps
    add_box_bottom(bm, -0.15, -0.05, box_z + 0.52, 0.60, 0.76, 0.055, bevel=0.006, mat_idx=2)
    for cy_c in (-0.22, 0.12):
        add_box_bottom(bm, -0.45, cy_c, box_z + 0.50, 0.025, 0.055, 0.06, mat_idx=1)
    # Folded thick white cotton insulating quilt draped over lid corner!
    add_box_bottom(
        bm,
        -0.14,
        0.08,
        box_z + 0.575,
        0.52,
        0.44,
        0.085,
        rot_deg=(0.0, 0.0, 6.0),
        bevel=0.024,
        mat_idx=2,
    )
    add_box(
        bm,
        (-0.14, -0.16, box_z + 0.53),
        (0.50, 0.08, 0.18),
        rot_deg=(-22.0, 0.0, 4.0),
        bevel=0.02,
        mat_idx=2,
    )

    # 4. Right-side soda bottle crate (3x3 green glass soda bottles) & woven bamboo snack basket
    add_box_bottom(bm, 0.27, -0.30, box_z, 0.32, 0.34, 0.18, bevel=0.004, mat_idx=0)
    for bix in (-0.09, 0.0, 0.09):
        for biy in (-0.09, 0.0, 0.09):
            add_cylinder(
                bm,
                (0.27 + bix, -0.30 + biy, box_z + 0.16),
                0.028,
                0.015,
                0.23,
                segments=10,
                mat_idx=4,
            )
            add_cylinder(
                bm,
                (0.27 + bix, -0.30 + biy, box_z + 0.28),
                0.014,
                0.014,
                0.02,
                segments=8,
                mat_idx=5,
            )

    # Round woven bamboo basket filled with fruit/snacks on right-rear
    add_cylinder(bm, (0.25, 0.22, box_z + 0.12), 0.15, 0.20, 0.24, segments=16, mat_idx=0)
    for fx, fy, fz in (
        (0.20, 0.18, 0.23),
        (0.30, 0.24, 0.24),
        (0.24, 0.28, 0.23),
        (0.27, 0.15, 0.24),
    ):
        add_sphere(bm, (fx, fy, box_z + fz), 0.048, u_segments=10, v_segments=8, mat_idx=5)

    # Hanging vintage wooden beam scale (`杆秤`) & red coin pouch on side rail
    add_cylinder(
        bm,
        (0.47, 0.05, box_z + 0.26),
        0.008,
        0.006,
        0.48,
        segments=8,
        rot_deg=(88.0, 0.0, 0.0),
        mat_idx=0,
    )
    add_cylinder(bm, (0.48, -0.10, box_z + 0.14), 0.032, 0.032, 0.045, segments=10, mat_idx=3)

    # 5. Tall bamboo umbrella pole + 8-panel red-and-cream striped market sunshade umbrella!
    pole_x, pole_y = -0.36, 0.36
    add_cylinder(bm, (pole_x, pole_y, 1.24), 0.022, 0.018, 1.72, segments=10, mat_idx=0)
    add_sphere(bm, (pole_x, pole_y, 2.13), 0.030, u_segments=10, v_segments=8, mat_idx=0)
    umb_z = 2.06
    umb_r = 0.88
    num_panels = 12
    for pi in range(num_panels):
        a0 = (2.0 * math.pi * pi) / num_panels
        a1 = (2.0 * math.pi * (pi + 1)) / num_panels
        am = 0.5 * (a0 + a1)
        panel_w = 2.0 * umb_r * math.sin(math.pi / num_panels) * 1.04
        # Alternating red (5) and cream (2) umbrella gores
        p_mat = 5 if pi % 2 == 0 else 2
        add_box(
            bm,
            (
                pole_x + 0.48 * umb_r * math.cos(am),
                pole_y + 0.48 * umb_r * math.sin(am),
                umb_z - 0.10,
            ),
            (umb_r * 0.98, panel_w * 0.65, 0.014),
            rot_deg=(0.0, 15.0, math.degrees(am)),
            mat_idx=p_mat,
        )
        # Hanging scalloped cloth valance edge
        add_box(
            bm,
            (
                pole_x + 0.94 * umb_r * math.cos(am),
                pole_y + 0.94 * umb_r * math.sin(am),
                umb_z - 0.27,
            ),
            (0.012, panel_w * 0.96, 0.11),
            rot_deg=(0.0, 0.0, math.degrees(am)),
            mat_idx=p_mat,
        )
        # Steel underside rib
        add_box(
            bm,
            (
                pole_x + 0.46 * umb_r * math.cos(am),
                pole_y + 0.46 * umb_r * math.sin(am),
                umb_z - 0.12,
            ),
            (umb_r * 0.92, 0.008, 0.008),
            rot_deg=(0.0, 15.0, math.degrees(am)),
            mat_idx=1,
        )

    cart_obj = build_mesh_object(
        ASSET_ID,
        bm,
        [
            "SLOT_WOOD_DESK",
            "SLOT_METAL_IRON",
            "SLOT_WALL_PLASTER",
            "SLOT_CHALKBOARD",
            "SLOT_DADO_GREEN",
            "SLOT_BRICK_RED",
        ],
        uv_scale=1.2,
    )

    # Dedicated child signboard plaque on upper front face of ice-lolly chest, completely clear
    # above the z = 0.74 front wooden cart rail (`pushcart_sign_decal.png`)
    bm_sign = bmesh.new()
    add_box_bottom(bm_sign, -0.15, -0.425, box_z + 0.25, 0.56, 0.022, 0.24, bevel=0.002, mat_idx=0)
    sign_obj = build_mesh_object(f"{ASSET_ID}_Sign", bm_sign, ["SLOT_WALL_PLASTER"], uv_scale=1.0)
    sign_obj.parent = cart_obj
    return cart_obj


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
