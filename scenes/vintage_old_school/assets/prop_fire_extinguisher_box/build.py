"""Standalone asset builder: prop_fire_extinguisher_box (0.24 x 0.56 x 0.72 m), craft_kit.

Corridor red sheet-metal fire cabinet (back on +X, door facing -X): a folded shell with a
rolled front lip, an inner floor, a door with a pressed apron panel, header and stiles round
the viewing window, two barrel hinges and a recessed turn latch; inside, a red extinguisher
tank with a brass head, squeeze handles, a white-faced gauge and a coiled black discharge hose,
plus a brass hydrant angle valve with a spoked hand wheel over a coiled hose reel.
Children: ``_Sign`` (flat plaque on the apron, decal) and ``_Glass`` (flat-shaded pane).
Origin bottom-centre. Root slots: 0 red, 1 glass, 2 brass, 3 rubber, 4 cream enamel.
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
    ring,
    rod,
    run,
    screw,
    sweep,
)

ASSET_ID = "prop_fire_extinguisher_box"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"
SLOTS = [
    "SLOT_METAL_IRON",
    "SLOT_GLASS_CLEAR",
    "SLOT_WOOD_DESK",
    "SLOT_CONCRETE_AGED",
    "SLOT_WALL_PLASTER",
]
RED, GLASS, BRASS, RUBBER, CREAM = range(5)
WX, DY, HZ = 0.24, 0.56, 0.72
WALL_T = 0.018
DOOR_X = -WX * 0.5 - 0.007
WIN_Z0, WIN_Z1 = 0.26, 0.64


def _shell(bm) -> None:
    box(bm, WX * 0.5 - WALL_T * 0.5, 0.0, 0.0, WALL_T, DY, HZ, r=0.005)
    box(bm, 0.0, 0.0, 0.0, WX, DY, WALL_T, r=0.005)
    box(bm, 0.0, 0.0, HZ - WALL_T, WX, DY, WALL_T, r=0.005)
    for sy in (-1.0, 1.0):
        box(bm, 0.0, sy * (DY * 0.5 - WALL_T * 0.5), WALL_T, WX, WALL_T, HZ - 2 * WALL_T, r=0.005)
    box(bm, 0.01, 0.0, 0.02, WX - 0.05, DY - 0.04, 0.012, r=0.003)
    # rolled lip round the door opening
    x = -WX * 0.5 + 0.004
    sweep(
        bm,
        0.012,
        0.012,
        [
            (x, -DY * 0.5 + 0.006, 0.006),
            (x, -DY * 0.5 + 0.006, HZ - 0.006),
            (x, DY * 0.5 - 0.006, HZ - 0.006),
            (x, DY * 0.5 - 0.006, 0.006),
        ],
        r=0.005,
        up=(-1, 0, 0),
        closed=True,
    )
    for z in (0.1, HZ - 0.1):  # wall fixing bolts inside the back
        for y in (-0.2, 0.2):
            screw(bm, (WX * 0.5 - WALL_T, y, z), (-1, 0, 0), 0.006, mat=BRASS)


def _door(bm) -> None:
    box(bm, DOOR_X, 0.0, 0.015, 0.014, DY - 0.03, 0.245, r=0.004)
    cbox(bm, (DOOR_X - 0.006, 0.0, 0.1375), (0.006, DY - 0.11, 0.19), r=0.004)  # pressed panel
    box(bm, DOOR_X, 0.0, WIN_Z1, 0.014, DY - 0.03, 0.065, r=0.004)
    for sy in (-1.0, 1.0):
        box(bm, DOOR_X, sy * (DY * 0.5 - 0.048), WIN_Z0, 0.014, 0.066, WIN_Z1 - WIN_Z0, r=0.004)
    y0, y1 = -DY * 0.5 + 0.08, DY * 0.5 - 0.08
    sweep(
        bm,
        0.012,
        0.01,
        [
            (DOOR_X - 0.008, y0, WIN_Z0),
            (DOOR_X - 0.008, y0, WIN_Z1),
            (DOOR_X - 0.008, y1, WIN_Z1),
            (DOOR_X - 0.008, y1, WIN_Z0),
        ],
        r=0.004,
        up=(-1, 0, 0),
        closed=True,
    )
    for hz in (0.14, 0.58):  # barrel hinges
        lathe(
            bm,
            [(0.006, 0.0), (0.007, 0.004), (0.007, 0.034), (0.005, 0.038)],
            (DOOR_X - 0.006, DY * 0.5 - 0.016, hz),
            seg=10,
            mat=BRASS,
        )
    box(bm, DOOR_X - 0.009, -0.215, 0.32, 0.012, 0.036, 0.11, r=0.004, mat=BRASS)
    lathe(
        bm,
        [(0.006, 0.0), (0.01, 0.006), (0.01, 0.016), (0.004, 0.02)],
        (DOOR_X - 0.015, -0.215, 0.375),
        axis=(-1, 0, 0),
        seg=12,
        mat=BRASS,
    )
    cbox(bm, (DOOR_X - 0.035, -0.215, 0.375), (0.008, 0.012, 0.05), r=0.003, mat=BRASS)


def _extinguisher(bm) -> None:
    ex, ey = 0.01, -0.09
    lathe(
        bm,
        [
            (0.004, 0.032),
            (0.058, 0.032),
            (0.064, 0.04),
            (0.064, 0.34),
            (0.056, 0.385),
            (0.034, 0.415),
            (0.02, 0.424),
            (0.004, 0.426),
        ],
        (ex, ey, 0.0),
        seg=28,
    )
    ring(bm, 0.064, 0.006, (ex, ey, 0.06), seg=28)
    lathe(
        bm,
        [(0.018, 0.0), (0.02, 0.006), (0.02, 0.03), (0.016, 0.036)],
        (ex, ey, 0.424),
        seg=14,
        mat=BRASS,
    )
    for s, a in ((1.0, 12.0), (-1.0, 26.0)):  # squeeze handles
        c = math.cos(math.radians(a))
        sn = math.sin(math.radians(a))
        cbox(
            bm,
            (ex - 0.014, ey - 0.03, 0.47 + 0.008 * s),
            (0.016, 0.08, 0.008),
            r=0.003,
            mat=BRASS,
            axes=((1, 0, 0), (0, c, s * sn), (0, -s * sn, c)),
        )
    lathe(
        bm,
        [(0.004, 0.0), (0.018, 0.0), (0.019, 0.003), (0.019, 0.01), (0.015, 0.012)],
        (ex - 0.02, ey + 0.012, 0.462),
        axis=(-1, 0, 0),
        seg=16,
        mat=BRASS,
    )
    cbox(bm, (ex - 0.033, ey + 0.012, 0.462), (0.002, 0.022, 0.022), r=0.001, mat=CREAM)
    pts = []
    for i in range(9):
        t = i / 8.0
        a = t * math.pi * 1.2
        pts.append((ex - 0.04 + 0.012 * math.sin(a), ey + 0.06 * math.sin(a * 0.5), 0.45 - 0.3 * t))
    sweep(bm, 0.017, 0.017, pts, r=0.0075, up=(1, 0, 0), mat=RUBBER, ease=0.002, seg=3)
    lathe(
        bm,
        [(0.009, 0.0), (0.011, 0.01), (0.016, 0.05), (0.013, 0.054)],
        pts[-1],
        axis=(0, 0, -1),
        seg=12,
        mat=RUBBER,
    )
    sweep(
        bm,
        0.012,
        0.004,
        [(ex - 0.068, ey - 0.03, 0.22), (ex - 0.068, ey + 0.03, 0.22)],
        r=0.0015,
        up=(1, 0, 0),
        mat=BRASS,
    )  # hose clip


def _hydrant(bm) -> None:
    vx, vy = 0.02, 0.14
    lathe(
        bm,
        [(0.02, 0.0), (0.024, 0.01), (0.024, 0.07), (0.02, 0.08)],
        (vx + 0.07, vy, 0.41),
        axis=(-1, 0, 0),
        seg=16,
        mat=BRASS,
    )
    lathe(
        bm,
        [(0.006, 0.0), (0.01, 0.012), (0.01, 0.03), (0.004, 0.036)],
        (vx - 0.01, vy, 0.41),
        axis=(-1, 0, 0),
        seg=10,
        mat=BRASS,
    )
    ring(bm, 0.045, 0.008, (vx - 0.04, vy, 0.41), axis=(1, 0, 0), seg=24, mat=BRASS)
    for k in range(5):
        a = 2 * math.pi * k / 5
        rod(
            bm,
            (vx - 0.04, vy, 0.41),
            (vx - 0.04, vy + 0.043 * math.cos(a), 0.41 + 0.043 * math.sin(a)),
            0.004,
            seg=6,
            mat=BRASS,
        )
    # coiled canvas hose on its reel
    lathe(
        bm,
        [(0.02, 0.0), (0.07, 0.0), (0.072, 0.006), (0.07, 0.012), (0.02, 0.012)],
        (vx + 0.04, vy, 0.23),
        axis=(-1, 0, 0),
        seg=24,
        mat=BRASS,
    )
    for k in range(4):
        ring(
            bm,
            0.064 - k * 0.01,
            0.016,
            (vx + 0.02 - k * 0.002, vy, 0.23),
            axis=(1, 0, 0),
            seg=24,
            mat=RUBBER,
        )
    lathe(
        bm,
        [(0.02, 0.0), (0.07, 0.0), (0.072, 0.006), (0.07, 0.012), (0.02, 0.012)],
        (vx - 0.002, vy, 0.23),
        axis=(-1, 0, 0),
        seg=24,
        mat=BRASS,
    )
    rod(bm, (vx + 0.1, vy, 0.23), (vx - 0.02, vy, 0.23), 0.012, seg=10, mat=BRASS)


def _sign(bm) -> None:
    cbox(bm, (DOOR_X - 0.009, 0.0, 0.06 + 0.0775), (0.004, 0.39, 0.155), r=0.0008)


def _glass(bm) -> None:
    cbox(bm, (DOOR_X + 0.002, 0.0, (WIN_Z0 + WIN_Z1) * 0.5), (0.004, 0.4, 0.38), r=0.0008)


PARTS = [
    Part("", SLOTS, (_shell, _door, _extinguisher, _hydrant), uv_scale=2.0, sharp_deg=35.0),
    Part("Sign", ["SLOT_METAL_IRON"], (_sign,), uv_scale=1.0),
    Part("Glass", ["SLOT_GLASS_CLEAR"], (_glass,), uv_scale=1.0, smooth=False),
]


def build():
    from scenes.vintage_old_school.assets._craft_prop import build_parts

    return build_parts(ASSET_ID, PARTS)


if __name__ == "__main__":
    run(ASSET_ID, PARTS, OUT_BLEND)
