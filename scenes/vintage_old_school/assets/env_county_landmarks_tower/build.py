"""Standalone asset builder: env_county_landmarks_tower, craft_kit (P6c-5).

The county water tower (县自来水塔), one of the three skyline landmarks that used to share a
single 48 m mesh (the smokestack + boiler hall is now ``env_county_smokestack_boiler``, the TV
relay tower ``env_county_tv_relay_tower``). Built around its own axis: a stepped concrete
plinth, a tapering octagonal red-brick shaft with concrete string courses and recessed slit
windows on sills, an arched iron entry door under a concrete lintel, a corbelled cantilever
walkway with a tubular guardrail, a ribbed concrete tank drum with a red brick accent band, a
domed lid with a vent lantern and a lightning rod, a caged steel ladder and two riser pipes
held by wall brackets.

Slots (lookdev assigns by index): 0 brick, 1 concrete, 2 white paint, 3 iron, 4 dark glass.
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
    rot_axes,
    run,
    sweep,
)

ASSET_ID = "env_county_landmarks_tower"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"
SLOTS = [
    "SLOT_BRICK_RED",
    "SLOT_CONCRETE_AGED",
    "SLOT_WALL_PLASTER",
    "SLOT_METAL_IRON",
    "SLOT_CHALKBOARD",
]
BRICK, CONC, PAINT, IRON, GLASS = range(5)

SHAFT_Z0, SHAFT_Z1 = 0.9, 14.1
SHAFT_R0, SHAFT_R1 = 2.55, 2.05
OCT = math.cos(math.pi / 8.0)  # octagon apothem / circumradius
DECK_R = 3.58
LADDER_X = -2.75


def shaft_r(z: float) -> float:
    t = (z - SHAFT_Z0) / (SHAFT_Z1 - SHAFT_Z0)
    return SHAFT_R0 + (SHAFT_R1 - SHAFT_R0) * t


def _coursed() -> list[tuple[float, float]]:
    """Shaft profile with a recessed mortar joint every brick course band (0.15 m)."""
    out = []
    n = round((SHAFT_Z1 - SHAFT_Z0) / 0.15)
    for k in range(n):
        z0 = SHAFT_Z0 + k * (SHAFT_Z1 - SHAFT_Z0) / n
        z1 = SHAFT_Z0 + (k + 1) * (SHAFT_Z1 - SHAFT_Z0) / n
        out += [(shaft_r(z0) - 0.012, z0), (shaft_r(z0 + 0.03), z0 + 0.03)]
        out += [(shaft_r(z1 - 0.03), z1 - 0.03)]
    out.append((SHAFT_R1, SHAFT_Z1))
    return out


def _shaft(bm) -> None:
    lathe(
        bm,
        [
            (0.004, 0.0),
            (3.1, 0.0),
            (3.1, 0.45),
            (2.95, 0.5),
            (2.95, 0.82),
            (2.7, 0.9),
            (0.004, 0.9),
        ],
        (0.0, 0.0, 0.0),
        seg=8,
        mat=CONC,
    )
    lathe(
        bm,
        [(0.004, SHAFT_Z0), *_coursed(), (0.004, SHAFT_Z1)],
        (0.0, 0.0, 0.0),
        seg=8,
        mat=BRICK,
    )
    for z in (4.0, 8.2, 12.4):  # concrete string courses
        r = shaft_r(z)
        lathe(
            bm,
            [
                (r - 0.05, z),
                (r + 0.14, z),
                (r + 0.16, z + 0.08),
                (r + 0.14, z + 0.3),
                (r - 0.05, z + 0.3),
            ],
            (0.0, 0.0, 0.0),
            seg=8,
            mat=CONC,
        )
    for z in (2.6, 5.6, 9.2, 12.6):  # slit windows on the faces away from the door
        for k in range(8):
            if k == 2:
                continue
            a = 2.0 * math.pi * (k + 0.5) / 8.0
            r = shaft_r(z + 0.6) * OCT
            ax = rot_axes(0.0, 0.0, math.degrees(a))
            c, s = math.cos(a), math.sin(a)
            cbox(bm, (r * c, r * s, z + 0.6), (0.1, 0.5, 1.15), r=0.01, mat=GLASS, axes=ax)
            cbox(
                bm,
                ((r + 0.06) * c, (r + 0.06) * s, z - 0.02),
                (0.16, 0.7, 0.08),
                r=0.01,
                mat=CONC,
                axes=ax,
            )
            cbox(
                bm,
                ((r + 0.03) * c, (r + 0.03) * s, z + 1.23),
                (0.1, 0.66, 0.12),
                r=0.01,
                mat=CONC,
                axes=ax,
            )
    # entry door on +Y: iron leaf, brick reveal, concrete lintel and an arched head
    dy = shaft_r(1.9) * OCT
    box(bm, 0.0, dy - 0.02, 0.9, 1.0, 0.12, 2.0, r=0.01, mat=IRON)
    for sx in (-0.58, 0.58):
        box(bm, sx, dy + 0.05, 0.9, 0.16, 0.16, 2.1, r=0.01, mat=BRICK)
    box(bm, 0.0, dy + 0.06, 2.95, 1.36, 0.22, 0.2, r=0.012, mat=CONC)
    lathe(
        bm,
        [(0.004, 0.0), (0.5, 0.0), (0.5, 0.05), (0.004, 0.05)],
        (0.0, dy + 0.08, 2.9),
        axis=(0.0, 1.0, 0.0),
        seg=12,
        mat=CONC,
    )
    for k in range(4):  # door battens
        box(bm, -0.3 + k * 0.2, dy + 0.04, 0.95, 0.03, 0.03, 1.9, r=0.004, mat=IRON)
    rod(bm, (0.3, dy + 0.1, 1.85), (0.3, dy + 0.18, 1.85), 0.02, seg=6, mat=IRON)  # handle
    box(bm, 0.0, dy + 0.4, 0.45, 1.6, 0.8, 0.45, r=0.02, mat=CONC)  # step


def _tank(bm) -> None:
    lathe(
        bm,
        [
            (0.004, 13.8),
            (2.05, 13.8),
            (3.45, 14.7),
            (3.66, 14.75),
            (3.66, 14.9),
            (3.5, 14.95),
            (3.5, 19.2),
            (3.68, 19.45),
            (0.004, 19.45),
        ],
        (0.0, 0.0, 0.0),
        seg=24,
        mat=CONC,
    )
    lathe(
        bm,
        [(3.52, 16.92), (3.6, 16.92), (3.6, 17.48), (3.52, 17.48)],
        (0.0, 0.0, 0.0),
        seg=24,
        mat=BRICK,
    )
    for k in range(16):  # pilaster ribs
        a = 2.0 * math.pi * (k + 0.5) / 16.0
        cbox(
            bm,
            (3.56 * math.cos(a), 3.56 * math.sin(a), 17.05),
            (0.18, 0.22, 4.1),
            r=0.015,
            mat=CONC,
            axes=rot_axes(0.0, 0.0, math.degrees(a)),
        )
    for k in range(10):  # corbel brackets under the walkway
        a = 2.0 * math.pi * k / 10.0
        c, s = math.cos(a), math.sin(a)
        sweep(
            bm,
            0.22,
            0.22,
            [(2.2 * c, 2.2 * s, 13.6), (2.9 * c, 2.9 * s, 14.2), (3.4 * c, 3.4 * s, 14.62)],
            mat=CONC,
        )
    for k in range(24):  # walkway guardrail
        c, s = (
            DECK_R * math.cos(2.0 * math.pi * k / 24.0),
            DECK_R * math.sin(2.0 * math.pi * k / 24.0),
        )
        rod(bm, (c, s, 14.9), (c, s, 15.98), 0.03, seg=6, mat=IRON)
    for z in (15.45, 15.96):
        ring(bm, DECK_R, 0.03, (0.0, 0.0, z), seg=32, tseg=6, mat=IRON)
    ring(bm, DECK_R, 0.015, (0.0, 0.0, 15.05), seg=32, tseg=4, mat=IRON)
    # domed lid, vent lantern and lightning rod
    lathe(
        bm,
        [
            (0.004, 19.4),
            (3.72, 19.4),
            (3.72, 19.55),
            (2.9, 20.05),
            (1.8, 20.6),
            (0.7, 21.1),
            (0.004, 21.15),
        ],
        (0.0, 0.0, 0.0),
        seg=24,
        mat=CONC,
    )
    lathe(
        bm,
        [(0.004, 21.1), (0.62, 21.1), (0.62, 21.6), (0.004, 21.6)],
        (0.0, 0.0, 0.0),
        seg=12,
        mat=PAINT,
    )
    for k in range(6):  # louvre fins
        a = 2.0 * math.pi * k / 6.0
        cbox(
            bm,
            (0.63 * math.cos(a), 0.63 * math.sin(a), 21.35),
            (0.04, 0.3, 0.38),
            r=0.006,
            mat=IRON,
            axes=rot_axes(0.0, 0.0, math.degrees(a)),
        )
    lathe(
        bm,
        [(0.004, 21.6), (0.8, 21.6), (0.6, 21.85), (0.05, 22.15), (0.004, 22.18)],
        (0.0, 0.0, 0.0),
        seg=12,
        mat=IRON,
    )
    rod(bm, (0.0, 0.0, 22.1), (0.0, 0.0, 23.6), 0.035, r1=0.012, seg=8, mat=IRON)
    ring(bm, 0.14, 0.012, (0.0, 0.0, 22.6), seg=12, tseg=4, mat=IRON)


def _ladder_pipes(bm) -> None:
    def lx(z: float) -> float:
        return LADDER_X + 0.5 * (z - 0.9) / 13.85

    for sy in (-0.24, 0.24):
        rod(bm, (lx(0.9), sy, 0.9), (lx(14.75), sy, 14.75), 0.03, seg=6, mat=IRON)
    for k in range(46):
        z = 1.2 + k * 0.3
        rod(bm, (lx(z), -0.24, z), (lx(z), 0.24, z), 0.016, seg=4, mat=IRON)
    for k in range(10):  # safety cage hoops and three straps
        z = 3.2 + k * 1.2
        hoop = [
            (lx(z) - 0.36 * math.sin(math.radians(t)), 0.36 * math.cos(math.radians(t)), z)
            for t in range(0, 181, 20)
        ]
        sweep(bm, 0.03, 0.04, hoop, mat=IRON)
    for t in (50.0, 90.0, 130.0):
        y, dx = 0.36 * math.cos(math.radians(t)), 0.36 * math.sin(math.radians(t))
        rod(bm, (lx(3.2) - dx, y, 3.2), (lx(14.0) - dx, y, 14.0), 0.012, seg=4, mat=IRON)
    for py in (-0.52, 0.52):  # supply and overflow risers with wall brackets
        rod(bm, (2.62, py, 0.2), (2.17, py, 14.0), 0.11, seg=12, mat=IRON)
        for z in (2.5, 6.0, 9.5, 13.0):
            x = 2.62 - 0.45 * (z - 0.2) / 13.8
            rod(bm, (x - 0.2, py, z), (x, py, z), 0.03, seg=6, mat=IRON)
            ring(bm, 0.125, 0.02, (x, py, z), seg=12, tseg=4, mat=IRON)
        lathe(
            bm,
            [(0.004, 0.0), (0.2, 0.0), (0.2, 0.2), (0.12, 0.25), (0.004, 0.25)],
            (2.62, py, 0.0),
            seg=10,
            mat=CONC,
        )


PARTS = [Part("", SLOTS, (_shaft, _tank, _ladder_pipes), uv_scale=0.6, sharp_deg=40.0)]


def build():
    from scenes.vintage_old_school.assets._craft_prop import build_parts

    return build_parts(ASSET_ID, PARTS)


if __name__ == "__main__":
    run(ASSET_ID, PARTS, OUT_BLEND)
