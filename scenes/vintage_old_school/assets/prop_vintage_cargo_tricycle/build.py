"""Standalone asset builder: prop_vintage_cargo_tricycle, craft_kit (P6c-4).

1980s human-powered flatbed cargo tricycle (老式人力三轮板车), riding toward -Y: a spoked front
wheel in a raked fork under a mudguard, swept handlebars with rubber grips, a bell and brake
rods, a steel tube frame, a sprung leather saddle, a chainring with cranks and pedals and a
chain run to the rear axle, twin spoked rear wheels under a slatted wooden tray on chassis
rails, loaded with burlap rice sacks, a slatted produce crate and stacked honeycomb briquettes
(蜂窝煤) held by a rope.

Origin on the ground under the frame. Slots (lookdev assigns by index): 0 iron, 1 wood,
2 rubber/coal, 3 burlap (plaster), 4 green.
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scenes.vintage_old_school.assets._craft_prop import (  # noqa: E402
    Part,
    box,
    cbox,
    lathe,
    plank_top,
    ring,
    rod,
    rot_axes,
    run,
    spoked_wheel,
    sweep,
)

ASSET_ID = "prop_vintage_cargo_tricycle"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"
SLOTS = [
    "SLOT_METAL_IRON",
    "SLOT_WOOD_DESK",
    "SLOT_CHALKBOARD",
    "SLOT_WALL_PLASTER",
    "SLOT_DADO_GREEN",
]
IRON, WOOD, RUBBER, BURLAP, GREEN = range(5)

WR = 0.34
FRONT_Y, REAR_Y = -0.82, 0.52
BED_Z = 0.43
CARGO_Z = BED_Z + 0.03
CRANK = (0.0, -0.25, 0.35)


def _wheels(bm) -> None:
    spoked_wheel(bm, (0.0, FRONT_Y, WR), WR, tire_mat=RUBBER, rim_mat=IRON)
    for sx in (-0.52, 0.52):
        spoked_wheel(bm, (sx, REAR_Y, WR), WR, tire_mat=RUBBER, rim_mat=IRON)
    rod(bm, (-0.58, REAR_Y, WR), (0.58, REAR_Y, WR), 0.018, seg=10, mat=IRON)
    # front mudguard arc
    arc = []
    for k in range(9):
        a = math.radians(-30.0 + k * 20.0)
        arc.append((0.0, FRONT_Y - (WR + 0.04) * math.cos(a), WR + (WR + 0.04) * math.sin(a)))
    sweep(bm, 0.07, 0.012, arc, r=0.005, up=(1.0, 0.0, 0.0), mat=GREEN)


def _frame(bm) -> None:
    head_top, head_bot = (0.0, -0.6, 1.0), (0.0, -0.69, 0.7)
    for fx in (-0.048, 0.048):  # fork legs
        rod(bm, (fx, head_bot[1], head_bot[2]), (fx, FRONT_Y, WR), 0.012, seg=8, mat=IRON)
    rod(bm, head_bot, head_top, 0.02, seg=12, mat=IRON)
    sweep(
        bm,
        0.024,
        0.024,
        [
            (-0.27, -0.5, 1.0),
            (-0.2, -0.58, 1.0),
            (0.0, -0.61, 1.0),
            (0.2, -0.58, 1.0),
            (0.27, -0.5, 1.0),
        ],
        mat=IRON,
    )
    for hx in (-0.27, 0.27):
        rod(bm, (hx, -0.5, 1.0), (hx, -0.4, 1.0), 0.016, seg=10, mat=RUBBER, ease=0.005)
        rod(
            bm, (hx * 0.8, -0.55, 0.99), (hx * 0.2, FRONT_Y + 0.1, 0.72), 0.004, seg=4, mat=IRON
        )  # brake rod
    lathe(
        bm,
        [(0.004, 0.0), (0.03, 0.0), (0.034, 0.012), (0.024, 0.03), (0.004, 0.034)],
        (0.12, -0.6, 1.01),
        seg=12,
        mat=IRON,
    )  # bell
    seat_post = (0.0, -0.17, 0.86)
    rod(bm, (0.0, -0.66, 0.78), (0.0, -0.2, 0.8), 0.015, seg=10, mat=IRON)  # top tube
    rod(bm, (0.0, -0.68, 0.74), CRANK, 0.018, seg=10, mat=IRON)  # down tube
    rod(bm, CRANK, seat_post, 0.016, seg=10, mat=IRON)  # seat tube
    for rx in (-0.28, 0.28):  # chassis rails
        rod(bm, (rx, -0.08, 0.39), (rx, 1.12, 0.39), 0.02, seg=8, mat=IRON)
    rod(bm, (-0.29, -0.16, 0.42), (0.29, -0.16, 0.42), 0.02, seg=8, mat=IRON)
    rod(bm, CRANK, (0.0, -0.16, 0.42), 0.016, seg=8, mat=IRON)
    # sprung saddle
    for sx in (-0.05, 0.05):
        for k in range(4):
            ring(bm, 0.012, 0.004, (sx, -0.12, 0.86 + 0.01 * k), seg=8, tseg=1, mat=IRON)
    cbox(bm, (0.0, -0.17, 0.92), (0.19, 0.26, 0.05), r=0.022, seg=3, mat=RUBBER)
    lathe(
        bm,
        [(0.004, 0.0), (0.06, 0.0), (0.09, 0.02), (0.095, 0.04), (0.08, 0.055), (0.004, 0.06)],
        (0.0, -0.25, 0.955),
        axis=(0.0, -1.0, 0.0),
        seg=12,
        mat=RUBBER,
    )


def _drive(bm) -> None:
    cx, cy, cz = CRANK
    ring(bm, 0.09, 0.012, (cx + 0.05, cy, cz), axis=(1.0, 0.0, 0.0), seg=28, tseg=1, mat=IRON)
    for k in range(5):  # chainring spider
        a = 2 * math.pi * k / 5
        rod(
            bm,
            (cx + 0.05, cy, cz),
            (cx + 0.05, cy + 0.08 * math.cos(a), cz + 0.08 * math.sin(a)),
            0.008,
            seg=6,
            mat=IRON,
        )
    for s, a in ((-1.0, 0.6), (1.0, 0.6 + math.pi)):
        end = (cx + s * 0.08, cy + 0.16 * math.cos(a), cz + 0.16 * math.sin(a))
        rod(bm, (cx + s * 0.06, cy, cz), end, 0.012, seg=8, mat=IRON)
        cbox(bm, (end[0] + s * 0.05, end[1], end[2]), (0.09, 0.05, 0.022), r=0.008, mat=RUBBER)
    for dz in (0.09, -0.09):  # chain runs to the rear axle sprocket
        rod(bm, (cx + 0.05, cy, cz + dz), (0.3, REAR_Y, WR + dz * 0.5), 0.006, seg=6, mat=IRON)
    ring(bm, 0.045, 0.01, (0.3, REAR_Y, WR), axis=(1.0, 0.0, 0.0), seg=16, tseg=1, mat=IRON)


def _tray(bm) -> None:
    for pi in range(6):
        plank_top(bm, -0.375 + pi * 0.15, 0.52, BED_Z, 0.136, 1.16, 0.028, mat=WOOD)
    for sx in (-0.45, 0.45):
        for rz in (0.06, 0.18, 0.3):
            box(bm, sx, 0.52, BED_Z + rz, 0.026, 1.16, 0.085, r=0.006, mat=WOOD)
        for py in (-0.02, 0.52, 1.06):
            lathe(
                bm,
                [(0.004, 0.0), (0.02, 0.0), (0.019, 0.38), (0.024, 0.39), (0.004, 0.4)],
                (sx, py, BED_Z),
                seg=8,
                mat=IRON,
            )
    box(bm, 0.0, -0.04, BED_Z + 0.028, 0.9, 0.03, 0.36, r=0.008, mat=WOOD)


def _cargo(bm) -> None:
    for si, (sz, rz) in enumerate(((0.0, 4.0), (0.17, -6.0), (0.33, 3.0))):
        c = (-0.19, 0.34 + si * 0.02, CARGO_Z + sz + 0.083)
        cbox(bm, c, (0.4, 0.66, 0.165), r=0.06, seg=3, mat=BURLAP, axes=rot_axes(0.0, 0.0, rz))
        for e in (-1.0, 1.0):  # tied ears at the sack ends
            a = math.radians(rz)
            ex, ey = c[0] - e * 0.34 * math.sin(a), c[1] + e * 0.34 * math.cos(a)
            lathe(
                bm,
                [(0.004, 0.0), (0.04, 0.0), (0.025, 0.04), (0.004, 0.05)],
                (ex, ey, c[2]),
                axis=(-math.sin(a) * e, math.cos(a) * e, 0.0),
                seg=8,
                mat=BURLAP,
            )
    # slatted produce crate
    cx, cy = 0.22, 0.24
    for z in (0.02, 0.13, 0.24):
        for s in (-1.0, 1.0):
            box(bm, cx, cy + s * 0.21, CARGO_Z + z, 0.38, 0.018, 0.075, r=0.005, mat=GREEN)
            box(bm, cx + s * 0.18, cy, CARGO_Z + z, 0.018, 0.4, 0.075, r=0.005, mat=GREEN)
    for s1 in (-1.0, 1.0):
        for s2 in (-1.0, 1.0):
            box(bm, cx + s1 * 0.18, cy + s2 * 0.21, CARGO_Z, 0.03, 0.03, 0.32, r=0.006, mat=GREEN)
    box(bm, cx, cy, CARGO_Z, 0.36, 0.4, 0.015, r=0.004, mat=GREEN)
    # honeycomb briquettes: a ring of holes reads as a pierced top
    for ix in range(3):
        for iy in range(3):
            for iz in range(2):
                o = (0.08 + ix * 0.135, 0.62 + iy * 0.135, CARGO_Z + iz * 0.098)
                lathe(
                    bm,
                    [
                        (0.004, 0.0),
                        (0.06, 0.0),
                        (0.062, 0.006),
                        (0.062, 0.088),
                        (0.058, 0.094),
                        (0.004, 0.094),
                    ],
                    o,
                    seg=14,
                    mat=RUBBER,
                )
                if iz == 1:
                    for h in range(6):
                        a = 2 * math.pi * h / 6
                        lathe(
                            bm,
                            [(0.004, 0.0), (0.01, 0.0), (0.008, 0.004), (0.004, 0.004)],
                            (o[0] + 0.032 * math.cos(a), o[1] + 0.032 * math.sin(a), o[2] + 0.094),
                            seg=6,
                            mat=BURLAP,
                        )
    rope = [(0.02, 0.56, CARGO_Z + 0.2), (0.25, 0.53, CARGO_Z + 0.205), (0.44, 0.56, CARGO_Z + 0.2)]
    sweep(bm, 0.012, 0.012, rope, mat=BURLAP)


PARTS = [Part("", SLOTS, (_wheels, _frame, _drive, _tray, _cargo), uv_scale=1.2, sharp_deg=40.0)]


def build():
    from scenes.vintage_old_school.assets._craft_prop import build_parts

    return build_parts(ASSET_ID, PARTS)


if __name__ == "__main__":
    run(ASSET_ID, PARTS, OUT_BLEND)
