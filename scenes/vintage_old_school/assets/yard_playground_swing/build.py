"""Standalone asset builder: yard_playground_swing (2.90 x 1.80 x 2.65 m), craft_kit.

Tubular-steel A-frame swing: four splayed legs on round concrete piers with welded shoe
plates, side tie bars, apex gusset collars, a capped top crossbar with clevis hangers, and two
seats hanging on twin chains of interlocked oval links from the ``PIVOT_SWING_SEAT_L/_R``
empties (the seat objects are parented to them). Origin bottom-centre.
Slots: 0 = iron, 1 = desk wood (seats), 2 = concrete.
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
    box,
    lathe,
    plank_top,
    rod,
    run,
    screw,
    sweep,
)

ASSET_ID = "yard_playground_swing"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"
SLOTS = ["SLOT_METAL_IRON", "SLOT_WOOD_DESK", "SLOT_CONCRETE_AGED"]
SEAT_SLOTS = ["SLOT_METAL_IRON", "SLOT_WOOD_DESK"]
IRON, WOOD, CONC = range(3)
LEG_X = 1.38
FOOT_Y = 0.88
BAR_Z = 2.58
PIV_Z = 2.55
SEATS = (-0.65, 0.65)
PIVOTS = (
    Pivot("PIVOT_SWING_SEAT_L", (SEATS[0], 0.0, PIV_Z)),
    Pivot("PIVOT_SWING_SEAT_R", (SEATS[1], 0.0, PIV_Z)),
)
CHAIN_X = 0.21
LINK_PITCH = 0.055
N_LINKS = 36


def _frame(bm) -> None:
    for sx in (-LEG_X, LEG_X):
        for fy in (-FOOT_Y, FOOT_Y):
            lathe(
                bm,
                [(0.004, 0.0), (0.12, 0.0), (0.12, 0.01), (0.105, 0.11), (0.004, 0.11)],
                (sx, fy, 0.0),
                seg=16,
                mat=CONC,
            )
            box(bm, sx, fy, 0.11, 0.11, 0.11, 0.008, r=0.003)  # shoe plate
            for k in range(4):
                a = math.pi * 0.5 * k + math.pi * 0.25
                screw(
                    bm,
                    (sx + 0.04 * math.cos(a), fy + 0.04 * math.sin(a), 0.118),
                    (0.0, 0.0, 1.0),
                    0.006,
                )
            rod(bm, (sx, fy, 0.115), (sx, fy * 0.02, BAR_Z - 0.03), 0.036, seg=14, ease=0.006)
        rod(bm, (sx, -0.48, 1.4), (sx, 0.48, 1.4), 0.024, seg=10, ease=0.004)  # tie bar
        for fy in (-0.48, 0.48):
            lathe(
                bm,
                [(0.026, -0.03), (0.034, -0.02), (0.034, 0.02), (0.026, 0.03)],
                (sx, fy, 1.4),
                axis=(0.0, 1.0, 0.0),
                seg=12,
            )
        # apex gusset collar
        lathe(
            bm,
            [
                (0.004, -0.06),
                (0.058, -0.06),
                (0.062, -0.05),
                (0.062, 0.05),
                (0.058, 0.06),
                (0.004, 0.06),
            ],
            (sx, 0.0, BAR_Z),
            axis=(1.0, 0.0, 0.0),
            seg=16,
        )
        for fy in (-1.0, 1.0):
            sweep(
                bm,
                0.008,
                0.12,
                [(sx, fy * 0.05, BAR_Z - 0.05), (sx, fy * 0.16, BAR_Z - 0.34)],
                r=0.003,
                up=(1.0, 0.0, 0.0),
                ease=0.002,
            )
    rod(bm, (-LEG_X - 0.08, 0.0, BAR_Z), (LEG_X + 0.08, 0.0, BAR_Z), 0.042, seg=16, ease=0.01)
    for sx in (-1.0, 1.0):
        lathe(
            bm,
            [(0.004, 0.0), (0.05, 0.0), (0.05, 0.016), (0.03, 0.022)],
            (sx * (LEG_X + 0.08), 0.0, BAR_Z),
            axis=(sx, 0.0, 0.0),
            seg=16,
        )
    for px in SEATS:
        for dx in (-CHAIN_X, CHAIN_X):
            lathe(
                bm,
                [(0.044, -0.018), (0.052, -0.012), (0.052, 0.012), (0.044, 0.018)],
                (px + dx, 0.0, BAR_Z),
                axis=(1.0, 0.0, 0.0),
                seg=16,
            )
            sweep(
                bm,
                0.03,
                0.006,
                [(px + dx - 0.012, 0.0, BAR_Z - 0.045), (px + dx - 0.012, 0.0, BAR_Z - 0.07)],
                r=0.002,
                up=(1.0, 0.0, 0.0),
            )
            sweep(
                bm,
                0.03,
                0.006,
                [(px + dx + 0.012, 0.0, BAR_Z - 0.045), (px + dx + 0.012, 0.0, BAR_Z - 0.07)],
                r=0.002,
                up=(1.0, 0.0, 0.0),
            )
            rod(
                bm,
                (px + dx - 0.02, 0.0, BAR_Z - 0.062),
                (px + dx + 0.02, 0.0, BAR_Z - 0.062),
                0.006,
                seg=8,
            )  # clevis pin


def _link(bm, x: float, z: float, turned: bool) -> None:
    pts = []
    for k in range(10):
        a = 2.0 * math.pi * k / 10.0
        dx, dz = 0.011 * math.cos(a), 0.03 * math.sin(a)
        pts.append((x, dx, z + dz) if turned else (x + dx, 0.0, z + dz))
    up = (1.0, 0.0, 0.0) if turned else (0.0, 1.0, 0.0)
    sweep(bm, 0.0065, 0.0065, pts, r=0.0028, up=up, closed=True, seg=1)


def _seat(bm, px: float) -> None:
    top = BAR_Z - 0.07
    for dx in (-CHAIN_X, CHAIN_X):
        x = px + dx
        for li in range(N_LINKS):
            _link(bm, x, top - 0.03 - li * LINK_PITCH, bool(li % 2))
        zb = top - 0.03 - N_LINKS * LINK_PITCH
        # seat hanger: a bent strap with a shackle
        lathe(
            bm,
            [(0.004, -0.012), (0.012, -0.006), (0.012, 0.006), (0.004, 0.012)],
            (x, 0.0, zb + 0.02),
            axis=(1.0, 0.0, 0.0),
            seg=10,
        )
        sweep(
            bm,
            0.03,
            0.008,
            [
                (x, -0.08, PIV_Z - 2.06),
                (x, -0.012, zb + 0.01),
                (x, 0.012, zb + 0.01),
                (x, 0.08, PIV_Z - 2.06),
            ],
            r=0.003,
            up=(1.0, 0.0, 0.0),
            ease=0.002,
        )
    z0 = PIV_Z - 2.075
    for bx in (-0.19, 0.19):
        box(bm, px + bx, 0.0, z0, 0.03, 0.18, 0.01, r=0.003)
        for sy in (-0.05, 0.05):
            screw(bm, (px + bx, sy, z0 + 0.04), (0.0, 0.0, 1.0), 0.005)
    for sy in (-0.046, 0.046):
        plank_top(bm, px, sy, z0 + 0.01, 0.49, 0.078, 0.03, mat=WOOD, corner=0.015)


PARTS = [
    Part("", SLOTS, (_frame,), uv_scale=1.2, sharp_deg=35.0),
    Part(
        "PIVOT_SWING_SEAT_L",
        SEAT_SLOTS,
        (lambda bm: _seat(bm, SEATS[0]),),
        uv_scale=1.5,
        sharp_deg=35.0,
        pivot="PIVOT_SWING_SEAT_L",
    ),
    Part(
        "PIVOT_SWING_SEAT_R",
        SEAT_SLOTS,
        (lambda bm: _seat(bm, SEATS[1]),),
        uv_scale=1.5,
        sharp_deg=35.0,
        pivot="PIVOT_SWING_SEAT_R",
    ),
]


def build():
    from scenes.vintage_old_school.assets._craft_prop import build_parts

    return build_parts(ASSET_ID, PARTS, PIVOTS)


if __name__ == "__main__":
    run(ASSET_ID, PARTS, OUT_BLEND, PIVOTS)
