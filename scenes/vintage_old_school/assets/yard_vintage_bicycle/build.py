"""Standalone asset builder: yard_vintage_bicycle (0.58 x 1.78 x 1.05 m).

Detailed 1980s Flying Pigeon / Forever (飞鸽/永久) 28-inch bicycle:
- 28-segment rubber tires, bright chrome wheel rims, 16 chrome wire spokes per wheel,
  hubs, twin front fork blades, and curved steel mudguard fenders with brace stays;
- Sculpted teardrop dark-leather sprung saddle supported by twin chrome coil springs;
- Swept-back chrome cruiser handlebars with rubber grips, brake levers, dome bell & headlamp;
- Bottom-bracket chainring, crank arms, pedals, rear kickstand, front chrome wire basket,
  and rear rack carrying a softly beveled strapped olive-canvas schoolbag.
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
    add_lathe,
    add_pivot_empty,
    build_mesh_object,
    run_build_and_save,
)

ASSET_ID = "yard_vintage_bicycle"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def _add_spoked_wheel(bm: bmesh.types.BMesh, cy: float, cz: float, radius: float = 0.34) -> None:
    """Build a 28-inch rubber tire (0), inner chrome rim (2), 16 spokes (2), hub & fender."""
    segs = 28
    rim_r = radius - 0.022
    for i in range(segs):
        a0 = (2.0 * math.pi * i) / segs
        a1 = (2.0 * math.pi * (i + 1)) / segs
        am = 0.5 * (a0 + a1)
        ca, sa = math.cos(am), math.sin(am)
        seg_len = radius * abs(a1 - a0) * 1.08
        add_box(
            bm,
            (0.0, cy + radius * ca, cz + radius * sa),
            (0.034, seg_len, 0.032),
            rot_deg=(math.degrees(am) + 90.0, 0.0, 0.0),
            mat_idx=0,
        )
        # Inner bright chrome rim strip
        rim_len = rim_r * abs(a1 - a0) * 1.08
        add_box(
            bm,
            (0.0, cy + rim_r * ca, cz + rim_r * sa),
            (0.026, rim_len, 0.015),
            rot_deg=(math.degrees(am) + 90.0, 0.0, 0.0),
            mat_idx=2,
        )

    # Upper curved black steel mudguard fender + twin chrome fender brace stays
    fender_r = radius + 0.030
    for fi in range(12):
        a0 = math.radians(18.0 + fi * 12.2)
        a1 = math.radians(18.0 + (fi + 1) * 12.2)
        am = 0.5 * (a0 + a1)
        add_box(
            bm,
            (0.0, cy + fender_r * math.cos(am), cz + fender_r * math.sin(am)),
            (0.056, fender_r * abs(a1 - a0) * 1.08, 0.011),
            rot_deg=(math.degrees(am) + 90.0, 0.0, 0.0),
            mat_idx=0,
        )
    for stay_deg in (42.0, 128.0):
        ar = math.radians(stay_deg)
        mx = fender_r * 0.52 * math.cos(ar)
        mz = fender_r * 0.52 * math.sin(ar)
        for side_x in (-0.032, 0.032):
            add_cylinder(
                bm,
                (side_x, cy + mx, cz + mz),
                0.0028,
                0.0028,
                fender_r,
                segments=6,
                rot_deg=(90.0 - stay_deg, 0.0, 0.0),
                mat_idx=2,
            )

    # Chrome hub barrel + 16 thin interlaced chrome wire spokes
    add_cylinder(
        bm, (0.0, cy, cz), 0.020, 0.020, 0.095, segments=12, rot_deg=(0.0, 90.0, 0.0), mat_idx=2
    )
    for i in range(8):
        ang = i * 22.5
        offset_x = 0.012 if i % 2 == 0 else -0.012
        add_cylinder(
            bm,
            (offset_x, cy, cz),
            0.0022,
            0.0022,
            rim_r * 1.98,
            segments=6,
            rot_deg=(ang, 0.0, 0.0),
            mat_idx=2,
        )


def _add_sculpted_saddle(bm: bmesh.types.BMesh) -> None:
    """Build a sculpted teardrop dark-leather sprung saddle (1) + chrome coil springs (2)."""
    # Chrome seatpost + underside rail bracket
    add_cylinder(bm, (0.0, -0.23, 0.84), 0.012, 0.012, 0.11, segments=10, mat_idx=2)
    add_box_bottom(bm, 0.0, -0.24, 0.87, 0.14, 0.19, 0.012, mat_idx=0)
    # Twin rear chrome coil springs
    for sx in (-0.052, 0.052):
        add_cylinder(bm, (sx, -0.31, 0.895), 0.015, 0.017, 0.050, segments=10, mat_idx=2)

    # Sculpted nose-to-cantle teardrop leather profile along Y = -0.09 .. -0.36
    slices = (
        (-0.105, 0.916, 0.026, 0.024),
        (-0.140, 0.915, 0.038, 0.028),
        (-0.190, 0.914, 0.064, 0.032),
        (-0.245, 0.918, 0.094, 0.034),
        (-0.305, 0.922, 0.102, 0.034),
        (-0.350, 0.926, 0.076, 0.028),
    )
    for sy, sz, sw, sh in slices:
        add_box(bm, (0.0, sy, sz), (sw * 2.0, 0.064, sh), bevel=0.010, mat_idx=1)


def build() -> bpy.types.Object:
    # Slots:
    # 0 = SLOT_METAL_IRON (black frame/tires/mudguards)
    # 1 = SLOT_WOOD_DESK (-> Accent_DarkLeather in lookdev)
    # 2 = SLOT_CHALKBOARD (-> Accent_ChromeBright in lookdev)
    # 3 = SLOT_DADO_GREEN (-> Accent_OliveCanvas satchel in lookdev)
    bm = bmesh.new()
    wheel_r = 0.34

    # 1. Front (+Y = +0.54) & Rear (-Y = -0.54) wheels with tires, chrome rims, 16 spokes & fenders
    _add_spoked_wheel(bm, 0.54, wheel_r, wheel_r)
    _add_spoked_wheel(bm, -0.54, wheel_r, wheel_r)

    # 2. Classic 28-inch Flying Pigeon double-bar black steel diamond frame + twin front fork
    add_cylinder(
        bm, (0.0, 0.05, 0.78), 0.015, 0.015, 0.62, segments=10, rot_deg=(90.0, 0.0, 0.0), mat_idx=0
    )
    add_cylinder(
        bm, (0.0, 0.05, 0.71), 0.013, 0.013, 0.62, segments=10, rot_deg=(90.0, 0.0, 0.0), mat_idx=0
    )
    add_cylinder(
        bm, (0.0, -0.18, 0.58), 0.015, 0.015, 0.56, segments=10, rot_deg=(16.0, 0.0, 0.0), mat_idx=0
    )
    add_cylinder(
        bm, (0.0, 0.14, 0.56), 0.015, 0.015, 0.62, segments=10, rot_deg=(-48.0, 0.0, 0.0), mat_idx=0
    )
    # Head tube & twin curved fork blades to front axle
    add_cylinder(
        bm, (0.0, 0.39, 0.75), 0.018, 0.018, 0.24, segments=10, rot_deg=(-18.0, 0.0, 0.0), mat_idx=0
    )
    for fx in (-0.044, 0.044):
        add_cylinder(
            bm,
            (fx, 0.49, 0.50),
            0.011,
            0.008,
            0.36,
            segments=8,
            rot_deg=(-18.0, 0.0, 0.0),
            mat_idx=0,
        )

    # Chainstay, seatstay, stamped sheet-metal chain guard & chrome chainring crankset + pedals
    add_cylinder(
        bm, (0.0, -0.34, 0.36), 0.011, 0.011, 0.44, segments=8, rot_deg=(88.0, 0.0, 0.0), mat_idx=0
    )
    add_cylinder(
        bm, (0.0, -0.38, 0.56), 0.011, 0.011, 0.52, segments=8, rot_deg=(-42.0, 0.0, 0.0), mat_idx=0
    )
    add_box_bottom(bm, 0.032, -0.31, 0.28, 0.024, 0.48, 0.11, bevel=0.006, mat_idx=0)
    # Chainring disc, crank arms, pedals & rear kickstand
    add_cylinder(
        bm,
        (0.045, -0.10, 0.34),
        0.085,
        0.085,
        0.012,
        segments=16,
        rot_deg=(0.0, 90.0, 0.0),
        mat_idx=2,
    )
    for px_s, py_d, pz_d in ((0.085, -0.02, 0.22), (-0.085, -0.18, 0.46)):
        add_cylinder(
            bm,
            (px_s * 0.8, 0.5 * (-0.10 + py_d), 0.5 * (0.34 + pz_d)),
            0.008,
            0.008,
            0.16,
            segments=8,
            rot_deg=(-35.0, 0.0, 0.0),
            mat_idx=2,
        )
        add_box(bm, (px_s, py_d, pz_d), (0.075, 0.065, 0.022), bevel=0.004, mat_idx=0)
    add_cylinder(
        bm,
        (0.055, -0.58, 0.17),
        0.009,
        0.008,
        0.36,
        segments=8,
        rot_deg=(0.0, 14.0, 0.0),
        mat_idx=0,
    )

    # 3. Chrome rear luggage rack + softly beveled olive-canvas student satchel with leather straps
    add_box_bottom(bm, 0.0, -0.54, 0.72, 0.16, 0.44, 0.016, bevel=0.003, mat_idx=2)
    add_cylinder(
        bm, (0.06, -0.56, 0.53), 0.006, 0.006, 0.40, segments=8, rot_deg=(12.0, 0.0, 0.0), mat_idx=2
    )
    add_cylinder(
        bm,
        (-0.06, -0.56, 0.53),
        0.006,
        0.006,
        0.40,
        segments=8,
        rot_deg=(12.0, 0.0, 0.0),
        mat_idx=2,
    )
    add_box_bottom(bm, 0.0, -0.54, 0.736, 0.19, 0.29, 0.11, bevel=0.024, mat_idx=3)
    for strap_y in (-0.61, -0.47):
        add_box_bottom(bm, 0.0, strap_y, 0.734, 0.20, 0.024, 0.116, bevel=0.004, mat_idx=1)

    # 4. Sculpted teardrop leather saddle + swept-back chrome cruiser handlebars + grips & brakes
    _add_sculpted_saddle(bm)
    add_cylinder(bm, (0.0, 0.37, 0.92), 0.012, 0.012, 0.15, segments=10, mat_idx=2)
    # Center crossbar + swept-back angled grips
    add_cylinder(
        bm, (0.0, 0.38, 0.985), 0.011, 0.011, 0.30, segments=10, rot_deg=(0.0, 90.0, 0.0), mat_idx=2
    )
    for hx in (-1.0, 1.0):
        add_cylinder(
            bm,
            (hx * 0.21, 0.33, 0.982),
            0.011,
            0.011,
            0.16,
            segments=10,
            rot_deg=(90.0, 0.0, hx * -34.0),
            mat_idx=2,
        )
        add_cylinder(
            bm,
            (hx * 0.27, 0.25, 0.978),
            0.015,
            0.015,
            0.11,
            segments=10,
            rot_deg=(90.0, 0.0, hx * -28.0),
            mat_idx=0,
        )
        # Handbrake lever under grip
        add_cylinder(
            bm,
            (hx * 0.25, 0.28, 0.955),
            0.004,
            0.004,
            0.09,
            segments=6,
            rot_deg=(90.0, 0.0, hx * -22.0),
            mat_idx=2,
        )
    # Chrome handlebar bell & dynamo headlamp
    add_lathe(
        bm,
        [(0.022, 0.992), (0.022, 1.004), (0.014, 1.014), (0.0, 1.018)],
        segments=14,
        center=(0.11, 0.38, 0.0),
        close_bottom=True,
        close_top=True,
        mat_idx=2,
    )
    add_cylinder(
        bm, (0.0, 0.48, 0.83), 0.032, 0.024, 0.068, segments=12, rot_deg=(90.0, 0.0, 0.0), mat_idx=2
    )

    # 5. Denser front chrome wire handlebar basket (0.28 x 0.22 x 0.18 m at y = +0.58)
    bx, by, bz, bw, bd, bh = 0.0, 0.58, 0.76, 0.28, 0.22, 0.18
    add_box_bottom(bm, bx, by, bz, bw, bd, 0.010, mat_idx=2)
    for rx_m in (-bw * 0.5, bw * 0.5):
        add_box_bottom(bm, rx_m, by, bz + bh - 0.010, 0.010, bd, 0.012, mat_idx=2)
        for ry_p in (-bd * 0.45, -bd * 0.15, bd * 0.15, bd * 0.45):
            add_box_bottom(bm, rx_m, by + ry_p, bz, 0.007, 0.007, bh, mat_idx=2)
    for ry_m in (by - bd * 0.5, by + bd * 0.5):
        add_box_bottom(bm, bx, ry_m, bz + bh - 0.010, bw, 0.010, 0.012, mat_idx=2)
        for rx_p in (-bw * 0.40, -bw * 0.14, bw * 0.14, bw * 0.40):
            add_box_bottom(bm, rx_p, ry_m, bz, 0.007, 0.007, bh, mat_idx=2)
    add_box_bottom(bm, bx, by, bz + bh * 0.5, bw, bd, 0.006, mat_idx=2)

    obj = build_mesh_object(
        ASSET_ID,
        bm,
        ["SLOT_METAL_IRON", "SLOT_WOOD_DESK", "SLOT_CHALKBOARD", "SLOT_DADO_GREEN"],
        uv_scale=2.0,
        smooth_angle_deg=35.0,
    )
    add_pivot_empty("PIVOT_BIKE_HANDLE", (0.0, 0.45, 0.92), parent=obj, axis_display_size=0.08)
    return obj


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
