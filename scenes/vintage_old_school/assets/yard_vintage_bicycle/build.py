"""Standalone asset builder: yard_vintage_bicycle (0.58 x 1.78 x 1.05 m), craft_kit.

Classic 28-inch roadster parked along Y (front wheel +Y): tyres on chrome rims with a turned
hub and 18 spokes, arched mudguards, a double-top-tube diamond frame swept between lugs, twin
fork blades, chainstays and seatstays, a stamped chain guard over the chainring, cranks and
pedals, a kickstand, swept-back chrome bars with grips, levers and a bell, a dynamo headlamp,
a sprung leather saddle, a chrome rear rack with a strapped canvas satchel, and a wire basket.
Origin bottom-centre. Keeps ``PIVOT_BIKE_HANDLE``.
Slots: 0 = iron (frame/tyres), 1 = leather, 2 = chrome, 3 = olive canvas.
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
    Pivot,
    cbox,
    lathe,
    ring,
    rod,
    rot_axes,
    run,
    sweep,
)

ASSET_ID = "yard_vintage_bicycle"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"
SLOTS = ["SLOT_METAL_IRON", "SLOT_WOOD_DESK", "SLOT_CHALKBOARD", "SLOT_DADO_GREEN"]
IRON, LEATHER, CHROME, CANVAS = range(4)
PIVOTS = (Pivot("PIVOT_BIKE_HANDLE", (0.0, 0.45, 0.92), size=0.08),)
X_AX = (1.0, 0.0, 0.0)
WZ = 0.345  # axle height
FRONT, REAR = (0.54, WZ), (-0.54, WZ)
BB = (-0.08, 0.30)
SEAT_TOP = (-0.22, 0.80)
HEAD_TOP, HEAD_BOT = (0.37, 0.84), (0.42, 0.66)


def _p(yz, x=0.0):
    return (x, yz[0], yz[1])


def _wheel(bm, y: float) -> None:
    ring(bm, 0.33, 0.03, (0.0, y, WZ), axis=X_AX, seg=40, tseg=3)  # tyre
    ring(bm, 0.305, 0.016, (0.0, y, WZ), axis=X_AX, seg=40, mat=CHROME)  # rim
    lathe(
        bm,
        [
            (0.004, -0.05),
            (0.012, -0.05),
            (0.02, -0.035),
            (0.016, 0.0),
            (0.02, 0.035),
            (0.012, 0.05),
            (0.004, 0.05),
        ],
        (0.0, y, WZ),
        axis=X_AX,
        seg=12,
        mat=CHROME,
    )
    for k in range(18):
        a = 2.0 * math.pi * k / 18.0
        side = 0.03 if k % 2 else -0.03
        rod(
            bm,
            (side, y + 0.018 * math.cos(a + 0.5), WZ + 0.018 * math.sin(a + 0.5)),
            (0.0, y + 0.3 * math.cos(a), WZ + 0.3 * math.sin(a)),
            0.0018,
            seg=4,
            mat=CHROME,
        )
    # arched mudguard
    a0, a1 = (
        (math.radians(15), math.radians(165)) if y > 0 else (math.radians(10), math.radians(200))
    )
    pts = []
    for i in range(13):
        a = a0 + (a1 - a0) * i / 12.0
        pts.append((0.0, y + 0.37 * math.cos(a), WZ + 0.37 * math.sin(a)))
    sweep(bm, 0.07, 0.008, pts, r=0.003, up=X_AX, ease=0.002)


def _wheels(bm) -> None:
    _wheel(bm, FRONT[0])
    _wheel(bm, REAR[0])


def _frame(bm) -> None:
    def tube(a, b, r=0.015, x=0.0):
        rod(bm, _p(a, x), _p(b, x), r, seg=12)

    tube(BB, SEAT_TOP)
    tube(BB, (HEAD_BOT[0] - 0.01, HEAD_BOT[1] + 0.02))
    tube((-0.205, 0.775), (0.375, 0.815))
    tube((-0.19, 0.705), (0.395, 0.735), r=0.013)
    rod(bm, _p(HEAD_BOT), _p(HEAD_TOP), 0.019, seg=12)
    for x in (-0.042, 0.042):
        tube(BB, REAR, r=0.011, x=x)
        tube((-0.215, 0.76), REAR, r=0.011, x=x)
        # fork blades with a forward rake
        sweep(
            bm,
            0.02,
            0.02,
            [_p(HEAD_BOT, x * 0.6), _p((0.48, 0.48), x), _p((0.53, 0.38), x), _p(FRONT, x)],
            r=0.0095,
            up=X_AX,
        )
    lathe(
        bm,
        [(0.026, -0.02), (0.03, -0.012), (0.03, 0.012), (0.026, 0.02)],
        _p(BB),
        axis=X_AX,
        seg=14,
    )  # BB shell
    for yz in (HEAD_TOP, HEAD_BOT):  # head lugs
        lathe(bm, [(0.022, -0.012), (0.025, 0.0), (0.022, 0.012)], _p(yz), seg=12)


def _drive(bm) -> None:
    ring(bm, 0.09, 0.008, (0.05, BB[0], BB[1]), axis=X_AX, seg=32, mat=CHROME)
    lathe(
        bm,
        [(0.004, -0.003), (0.085, -0.003), (0.085, 0.003), (0.004, 0.003)],
        (0.05, BB[0], BB[1]),
        axis=X_AX,
        seg=24,
        mat=CHROME,
    )
    for sx, ang in ((1.0, -35.0), (-1.0, 145.0)):
        a = math.radians(ang)
        end = (sx * 0.07, BB[0] + 0.16 * math.cos(a), BB[1] + 0.16 * math.sin(a))
        rod(bm, (sx * 0.06, BB[0], BB[1]), end, 0.009, seg=8, mat=CHROME, ease=0.003)
        cbox(bm, (end[0] + sx * 0.05, end[1], end[2]), (0.08, 0.06, 0.022), r=0.006)
    # chain guard plate along the chainstay
    ang = math.degrees(math.atan2(REAR[1] - BB[1], REAR[0] - BB[0]))
    cbox(
        bm,
        (0.075, (BB[0] + REAR[0]) * 0.5, (BB[1] + REAR[1]) * 0.5 + 0.02),
        (0.012, 0.5, 0.12),
        r=0.006,
        axes=rot_axes(rx=ang - 180.0),
    )
    rod(bm, (0.04, -0.5, 0.33), (0.1, -0.62, 0.02), 0.009, seg=8, ease=0.004)  # kickstand


def _cockpit(bm) -> None:
    rod(bm, _p(HEAD_TOP), (0.0, 0.375, 0.975), 0.012, seg=10, mat=CHROME)
    bar = [
        (-0.27, 0.25, 0.975),
        (-0.21, 0.32, 0.98),
        (-0.08, 0.375, 0.985),
        (0.08, 0.375, 0.985),
        (0.21, 0.32, 0.98),
        (0.27, 0.25, 0.975),
    ]
    sweep(bm, 0.022, 0.022, bar, r=0.0105, mat=CHROME, ease=0.003)
    for sx in (-1.0, 1.0):
        rod(bm, (sx * 0.26, 0.262, 0.976), (sx * 0.295, 0.2, 0.973), 0.016, seg=12, ease=0.005)
        rod(bm, (sx * 0.2, 0.33, 0.97), (sx * 0.27, 0.27, 0.95), 0.004, seg=6, mat=CHROME)
    lathe(
        bm,
        [(0.004, 0.0), (0.022, 0.002), (0.022, 0.012), (0.014, 0.022), (0.003, 0.026)],
        (0.11, 0.375, 0.995),
        seg=16,
        mat=CHROME,
    )  # bell
    lathe(
        bm,
        [(0.004, 0.0), (0.024, 0.0), (0.032, 0.02), (0.034, 0.06), (0.028, 0.068), (0.004, 0.064)],
        (0.0, 0.44, 0.83),
        axis=(0.0, 1.0, 0.0),
        seg=16,
        mat=CHROME,
    )


def _saddle(bm) -> None:
    from blender_lib.craft_kit import add_loft, rounded_rect_loop

    rod(bm, _p(SEAT_TOP), (0.0, -0.235, 0.88), 0.012, seg=10, mat=CHROME)
    rings = []
    for i in range(9):
        t = i / 8.0
        y = -0.33 + 0.27 * t
        hw = 0.105 * (1 - t) ** 0.8 + 0.03 * t
        th = 0.035 + 0.01 * math.sin(math.pi * t)
        z = 0.925 + 0.01 * math.sin(math.pi * t)
        loop = rounded_rect_loop(hw, th * 0.5, min(hw, th * 0.5) * 0.9, corner_segments=3)
        rings.append([(px, y, z + pz) for px, pz in loop])
    add_loft(bm, rings, mat_idx=LEATHER)
    for sx in (-0.06, 0.06):  # coil springs under the cantle
        for k in range(4):
            ring(bm, 0.014, 0.004, (sx, -0.3, 0.87 + k * 0.012), seg=10, mat=CHROME)


def _rack(bm) -> None:
    y0, y1, z = -0.76, -0.3, 0.72
    path = [(-0.07, y1, z), (-0.07, y0, z), (0.07, y0, z), (0.07, y1, z)]
    sweep(bm, 0.012, 0.012, path, r=0.005, mat=CHROME, closed=True)
    for k in range(4):
        x = -0.035 + k * 0.0233
        rod(bm, (x, y0, z), (x, y1, z), 0.004, seg=6, mat=CHROME)
    for sx in (-0.07, 0.07):
        rod(bm, (sx, -0.7, z), (sx * 0.6, REAR[0], WZ), 0.006, seg=8, mat=CHROME)
    cbox(bm, (0.0, -0.54, z + 0.065), (0.19, 0.29, 0.11), r=0.03, seg=3, mat=CANVAS)
    cbox(bm, (0.0, -0.66, z + 0.1), (0.195, 0.05, 0.05), r=0.02, seg=2, mat=CANVAS)  # flap
    for sy in (-0.61, -0.47):
        sweep(
            bm,
            0.024,
            0.004,
            [
                (-0.098, sy, z + 0.01),
                (-0.098, sy, z + 0.12),
                (0.098, sy, z + 0.122),
                (0.098, sy, z + 0.01),
            ],
            r=0.0018,
            up=(0.0, 1.0, 0.0),
            mat=LEATHER,
        )
        cbox(bm, (0.0, sy, z + 0.125), (0.02, 0.03, 0.006), r=0.002, mat=CHROME)


def _basket(bm) -> None:
    by, bz, bw, bd, bh = 0.58, 0.76, 0.28, 0.22, 0.18
    for z in (bz, bz + bh * 0.5, bz + bh):
        path = [
            (-bw * 0.5, by - bd * 0.5, z),
            (-bw * 0.5, by + bd * 0.5, z),
            (bw * 0.5, by + bd * 0.5, z),
            (bw * 0.5, by - bd * 0.5, z),
        ]
        sweep(bm, 0.008, 0.008, path, r=0.0035, mat=CHROME, closed=True)
    for k in range(5):
        x = -bw * 0.5 + (k + 0.5) * bw / 5
        for yy in (by - bd * 0.5, by + bd * 0.5):
            rod(bm, (x, yy, bz), (x, yy, bz + bh), 0.0035, seg=6, mat=CHROME)
    for k in range(4):
        y = by - bd * 0.5 + (k + 0.5) * bd / 4
        for xx in (-bw * 0.5, bw * 0.5):
            rod(bm, (xx, y, bz), (xx, y, bz + bh), 0.0035, seg=6, mat=CHROME)
        rod(bm, (-bw * 0.5, y, bz), (bw * 0.5, y, bz), 0.0035, seg=6, mat=CHROME)
    rod(bm, (0.0, by - bd * 0.5, bz + 0.05), (0.0, 0.47, 0.66), 0.006, seg=8, mat=CHROME)


PARTS = [
    Part(
        "",
        SLOTS,
        (_wheels, _frame, _drive, _cockpit, _saddle, _rack, _basket),
        uv_scale=2.0,
        sharp_deg=35.0,
    ),
]


def build():
    from scenes.vintage_old_school.assets._craft_prop import build_parts

    return build_parts(ASSET_ID, PARTS, PIVOTS)


if __name__ == "__main__":
    run(ASSET_ID, PARTS, OUT_BLEND, PIVOTS)
