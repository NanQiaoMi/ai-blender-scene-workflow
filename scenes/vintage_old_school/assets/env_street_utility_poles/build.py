"""Standalone asset builder: env_street_utility_poles, craft_kit (P6c-4).

One 1980s spun-concrete street utility pole (the street repeats it through manifest
``instances``, 11 m apart; the sagging conductors between two poles are the separate
``env_street_power_lines_span`` asset): a turned, tapered trunk with a ground collar and a
domed cap, galvanised clamp bands, a pole-number placard toward the road (-Y), a sheet-metal
junction box with a hinged door and a feeder conduit, alternating steel climbing rungs, two
channel-section crossarms on diagonal braces carrying four skirted porcelain pin insulators
each, a coiled spare service drop, and a cantilevered streetlamp with an enamel hood and a warm
bulb out over the road.

Origin bottom-centre of the trunk. Slots (lookdev assigns by index): 0 concrete, 1 iron,
2 porcelain / placard (plaster), 3 warm bulb (plaster again).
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

ASSET_ID = "env_street_utility_poles"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"
SLOTS = ["SLOT_CONCRETE_AGED", "SLOT_METAL_IRON", "SLOT_WALL_PLASTER", "SLOT_WALL_PLASTER"]
CONC, IRON, PORC, BULB = range(4)

TOP = 8.20
R0, R1 = 0.16, 0.10
ARMS = (7.15, 7.75)
INSULATOR_Y = (-0.56, -0.22, 0.22, 0.56)


def radius_at(z: float) -> float:
    return R0 + (R1 - R0) * min(max(z / TOP, 0.0), 1.0)


def _trunk(bm) -> None:
    prof = [(0.004, 0.0), (0.2, 0.0), (0.2, 0.12), (0.17, 0.16), (R0 + 0.002, 0.2)]
    for z in (1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0):  # faint spun-mould casting seams
        r = radius_at(z)
        prof += [(r, z - 0.012), (r + 0.004, z), (r, z + 0.012)]
    prof += [(R1, TOP - 0.02), (R1 + 0.01, TOP), (0.07, TOP + 0.07), (0.004, TOP + 0.1)]
    lathe(bm, prof, (0.0, 0.0, 0.0), seg=16, mat=CONC)
    for bz in (2.15, 2.35, 6.2, 7.18, 7.78):  # clamp bands with bolt lugs
        r = radius_at(bz) + 0.006
        ring(bm, r, 0.03, (0.0, 0.0, bz), seg=16, tseg=1, mat=IRON)
        cbox(bm, (r + 0.025, 0.0, bz), (0.05, 0.03, 0.035), r=0.006, mat=IRON)
        screw(bm, (r + 0.05, 0.0, bz), (1.0, 0.0, 0.0), 0.009, mat=IRON)
    # pole-number placard (white with a red band) toward the road
    y = -radius_at(1.85) - 0.006
    box(bm, 0.0, y, 1.72, 0.13, 0.012, 0.24, r=0.004, mat=PORC)
    box(bm, 0.0, y - 0.003, 1.91, 0.13, 0.012, 0.055, r=0.004, mat=IRON)
    for sz in (1.75, 1.93):
        screw(bm, (0.0, y - 0.008, sz), (0.0, -1.0, 0.0), 0.006, mat=IRON)


def _junction(bm) -> None:
    yb = radius_at(2.2) + 0.08
    box(bm, 0.0, yb, 2.05, 0.24, 0.16, 0.34, r=0.012, seg=2, mat=IRON)
    cbox(bm, (0.0, yb, 2.405), (0.28, 0.2, 0.025), r=0.008, mat=IRON)  # drip hood
    box(bm, 0.0, yb + 0.083, 2.08, 0.2, 0.01, 0.28, r=0.004, mat=IRON)  # door
    for hz in (2.12, 2.3):
        rod(bm, (-0.105, yb + 0.09, hz), (-0.105, yb + 0.09, hz + 0.05), 0.008, seg=6, mat=IRON)
    lathe(
        bm,
        [(0.004, 0.0), (0.012, 0.0), (0.012, 0.02), (0.004, 0.024)],
        (0.08, yb + 0.088, 2.22),
        axis=(0.0, 1.0, 0.0),
        seg=8,
        mat=IRON,
    )
    rod(bm, (0.0, 0.13, 2.43), (0.0, 0.13, 6.9), 0.015, seg=8, mat=IRON)  # feeder conduit
    for z in (3.2, 4.6, 6.0):
        ring(bm, 0.022, 0.008, (0.0, 0.13, z), seg=10, tseg=1, mat=IRON)
    rod(bm, (0.0, 0.13, 6.9), (0.0, 0.18, 7.02), 0.015, seg=8, mat=IRON, ease=0.004)


def _rungs(bm) -> None:
    for ri in range(11):  # alternating step bolts with turned-up tips
        rz = 2.6 + ri * 0.4
        sx = -1.0 if ri % 2 == 0 else 1.0
        r = radius_at(rz)
        tip = sx * (r + 0.16)
        rod(bm, (sx * r, 0.0, rz), (tip, 0.0, rz), 0.012, seg=8, mat=IRON)
        rod(bm, (tip, 0.0, rz), (tip, 0.0, rz + 0.04), 0.012, seg=8, mat=IRON)
        ring(
            bm,
            0.02,
            0.008,
            (sx * (r + 0.005), 0.0, rz),
            axis=(1.0, 0.0, 0.0),
            seg=10,
            tseg=1,
            mat=IRON,
        )


def _crossarms(bm) -> None:
    for cz in ARMS:
        x = radius_at(cz) + 0.045
        # channel-section arm: web plus two flanges
        cbox(bm, (x, 0.0, cz + 0.04), (0.012, 1.35, 0.08), r=0.004, mat=IRON)
        for dz in (0.006, 0.074):
            cbox(bm, (x - 0.025, 0.0, cz + dz), (0.05, 1.35, 0.012), r=0.004, mat=IRON)
        for s in (-1.0, 1.0):  # diagonal braces from the trunk to the arm
            foot = (radius_at(cz - 0.5), 0.0, cz - 0.5)
            rod(bm, foot, (x - 0.02, s * 0.45, cz + 0.006), 0.012, seg=6, mat=IRON)
            screw(bm, (x + 0.008, s * 0.45, cz + 0.04), (1.0, 0.0, 0.0), 0.009, mat=IRON)
        for iy in INSULATOR_Y:  # pin insulators: steel pin, skirted porcelain, wire groove
            rod(bm, (x - 0.025, iy, cz + 0.08), (x - 0.025, iy, cz + 0.13), 0.01, seg=6, mat=IRON)
            lathe(
                bm,
                [
                    (0.012, 0.0),
                    (0.034, 0.0),
                    (0.045, 0.012),
                    (0.03, 0.025),
                    (0.04, 0.04),
                    (0.028, 0.052),
                    (0.025, 0.062),
                    (0.03, 0.07),
                    (0.018, 0.085),
                    (0.004, 0.088),
                ],
                (x - 0.025, iy, cz + 0.12),
                seg=14,
                mat=PORC,
            )


def _service_coil(bm) -> None:
    for k in range(3):
        ring(
            bm,
            0.11 - 0.01 * k,
            0.012,
            (0.28, -0.36, 6.95 - 0.02 * k),
            axis=(0.0, 1.0, 0.25 * (k - 1)),
            seg=18,
            tseg=1,
            mat=IRON,
        )
    rod(bm, (0.17, -0.36, 7.06), (radius_at(7.1) + 0.04, 0.0, 7.12), 0.008, seg=6, mat=IRON)


def _lamp(bm) -> None:
    z0 = 6.2
    r = radius_at(z0)
    # gooseneck cantilever out over the road (-Y) with a scroll brace
    path = [(0.0, -r, z0)]
    for i in range(1, 9):
        t = i / 8.0
        path.append((0.0, -r - 0.95 * t, z0 + 0.22 * math.sin(t * math.pi * 0.5) + 0.04 * t))
    sweep(bm, 0.04, 0.04, path, mat=IRON, ease=0.006)
    hx, hy, hz = 0.0, -r - 0.95, z0 + 0.26
    rod(bm, (0.0, -r, z0 - 0.35), (0.0, -r - 0.5, z0 + 0.12), 0.01, seg=6, mat=IRON)
    ring(
        bm, 0.07, 0.01, (0.0, -r - 0.24, z0 - 0.05), axis=(1.0, 0.0, 0.0), seg=14, tseg=1, mat=IRON
    )
    rod(bm, (hx, hy, hz), (hx, hy - 0.06, hz - 0.04), 0.012, seg=8, mat=IRON)
    hood = [
        (0.004, 0.0),
        (0.05, 0.0),
        (0.06, -0.03),
        (0.18, -0.11),
        (0.2, -0.13),
        (0.19, -0.14),
        (0.05, -0.05),
        (0.004, -0.05),
    ]
    lathe(bm, hood, (hx, hy - 0.08, hz - 0.03), seg=20, mat=IRON)
    lathe(
        bm,
        [(0.004, 0.0), (0.02, 0.0), (0.045, -0.04), (0.05, -0.07), (0.03, -0.1), (0.004, -0.11)],
        (hx, hy - 0.08, hz - 0.06),
        seg=14,
        mat=BULB,
    )


PARTS = [
    Part(
        "",
        SLOTS,
        (_trunk, _junction, _rungs, _crossarms, _service_coil, _lamp),
        uv_scale=0.8,
        sharp_deg=40.0,
    ),
]


def build():
    from scenes.vintage_old_school.assets._craft_prop import build_parts

    return build_parts(ASSET_ID, PARTS)


if __name__ == "__main__":
    run(ASSET_ID, PARTS, OUT_BLEND)
