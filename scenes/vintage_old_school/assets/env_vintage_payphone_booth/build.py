"""Standalone asset builder: env_vintage_payphone_booth, craft_kit (P6c-4).

1980s-90s sidewalk public payphone booth (老式公用电话亭), open toward -Y: a steel anchor pad,
four green corner posts with turned feet and caps, riveted lower kick panels on the sides and
back, red mid rails, glazed upper panels set in glazing beads, a writing shelf on brackets with
a phone directory, a wall-mounted payphone (slanted dial plate, rotary dial, coin slot, coin
return) with a handset on its cradle and a coiled cord, and an overhanging canopy with a red
fascia band and a ceiling light diffuser.

Child ``_Sign`` (header board over the opening, decal ``payphone_sign_decal.png``) faces -Y.
Slots (lookdev assigns by index): 0 green, 1 glass, 2 iron, 3 red, 4 cream.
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
    screw,
    sweep,
)

ASSET_ID = "env_vintage_payphone_booth"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"
SLOTS = [
    "SLOT_DADO_GREEN",
    "SLOT_GLASS_CLEAR",
    "SLOT_METAL_IRON",
    "SLOT_BRICK_RED",
    "SLOT_WALL_PLASTER",
]
GREEN, GLASS, IRON, RED, CREAM = range(5)

WX, DY = 1.02, 0.96
PY = DY * 0.5 - 0.1  # phone body centre (y)


def _walls(face, along, at, length, bm, z0, h, mat, thick, r=0.006) -> None:
    if face == "y":
        box(bm, along, at, z0, length, thick, h, r=r, mat=mat)
    else:
        box(bm, at, along, z0, thick, length, h, r=r, mat=mat)


def _shell(bm) -> None:
    box(bm, 0.0, 0.0, 0.0, WX + 0.12, DY + 0.12, 0.07, r=0.015, seg=2, mat=IRON)
    for sx in (-WX * 0.5, WX * 0.5):
        for sy in (-DY * 0.5, DY * 0.5):
            lathe(
                bm,
                [
                    (0.004, 0.07),
                    (0.05, 0.07),
                    (0.05, 0.1),
                    (0.036, 0.13),
                    (0.034, 2.15),
                    (0.044, 2.17),
                    (0.004, 2.18),
                ],
                (sx, sy, 0.0),
                seg=12,
                mat=GREEN,
            )
    sides = [("y", 0.0, DY * 0.5, WX - 0.04)] + [
        ("x", 0.0, s * WX * 0.5, DY - 0.04) for s in (-1.0, 1.0)
    ]
    for face, along, at, length in sides:
        _walls(face, along, at, length, bm, 0.14, 0.68, GREEN, 0.03)
        _walls(
            face, along, at * 1.025, length - 0.12, bm, 0.2, 0.56, GREEN, 0.012, r=0.01
        )  # raised panel
        _walls(face, along, at, length + 0.02, bm, 0.82, 0.07, RED, 0.05)  # mid rail
        _walls(face, along, at, length + 0.02, bm, 1.48, 0.05, GREEN, 0.045)  # transom
        _walls(face, along, at, length - 0.04, bm, 0.89, 1.18, GLASS, 0.01, r=0.002)
        for z in (0.89, 2.05):  # glazing beads
            _walls(face, along, at * 0.985, length - 0.04, bm, z, 0.025, GREEN, 0.018)
        for k in range(5):  # rivets along the kick-panel edge
            u = along - length * 0.4 + k * length * 0.2
            p = (u, at * 1.04, 0.76) if face == "y" else (at * 1.04, u, 0.76)
            n = (
                (0.0, math.copysign(1.0, at), 0.0)
                if face == "y"
                else (math.copysign(1.0, at), 0.0, 0.0)
            )
            screw(bm, p, n, 0.007, mat=GREEN)


def _phone(bm) -> None:
    sy = DY * 0.5 - 0.18
    box(bm, 0.0, sy, 1.02, WX - 0.1, 0.3, 0.04, r=0.01, seg=2, mat=GREEN)
    for bx in (-0.38, 0.38):  # shelf brackets
        rod(bm, (bx, DY * 0.5 - 0.02, 0.88), (bx, sy - 0.1, 1.015), 0.01, seg=6, mat=IRON)
    cbox(
        bm,
        (0.24, sy, 1.078),
        (0.2, 0.24, 0.036),
        r=0.006,
        mat=CREAM,
        axes=rot_axes(0.0, 0.0, -12.0),
    )
    cbox(
        bm,
        (0.24, sy, 1.098),
        (0.205, 0.245, 0.006),
        r=0.002,
        mat=RED,
        axes=rot_axes(0.0, 0.0, -12.0),
    )
    # payphone body, slanted dial plate, rotary dial, coin slot and return cup
    box(bm, -0.06, PY, 1.24, 0.24, 0.14, 0.34, r=0.02, seg=3, mat=IRON)
    cbox(
        bm,
        (-0.06, PY - 0.075, 1.45),
        (0.17, 0.02, 0.15),
        r=0.006,
        mat=CREAM,
        axes=rot_axes(12.0, 0.0, 0.0),
    )
    ring(
        bm, 0.045, 0.012, (-0.06, PY - 0.09, 1.45), axis=(0.0, -1.0, 0.2), seg=20, tseg=1, mat=IRON
    )
    lathe(
        bm,
        [(0.004, 0.0), (0.018, 0.0), (0.018, 0.006), (0.004, 0.008)],
        (-0.06, PY - 0.09, 1.45),
        axis=(0.0, -1.0, 0.2),
        seg=12,
        mat=RED,
    )
    box(bm, 0.02, PY - 0.072, 1.535, 0.05, 0.01, 0.012, r=0.003, mat=GREEN)  # coin slot
    box(bm, -0.06, PY - 0.07, 1.27, 0.1, 0.025, 0.065, r=0.008, mat=GREEN)
    # handset on the cradle: grip plus turned ear and mouth cups
    cradle = (-0.19, PY - 0.03)
    cbox(bm, (cradle[0] + 0.02, cradle[1], 1.42), (0.03, 0.05, 0.2), r=0.01, mat=IRON)
    rod(
        bm,
        (cradle[0], cradle[1] - 0.03, 1.35),
        (cradle[0], cradle[1] - 0.03, 1.5),
        0.018,
        seg=10,
        mat=RED,
    )
    for z in (1.35, 1.5):
        lathe(
            bm,
            [(0.004, 0.0), (0.024, 0.0), (0.03, 0.02), (0.03, 0.04), (0.004, 0.045)],
            (cradle[0], cradle[1] - 0.025, z),
            axis=(0.0, -1.0, 0.0),
            seg=12,
            mat=RED,
        )
    coil = []
    for k in range(29):  # coiled cord sagging from the handset to the phone body
        t = k / 28.0
        a = t * 14.0 * math.pi
        cx = -0.18 + t * 0.1
        cz = 1.32 - 0.22 * math.sin(t * math.pi)
        coil.append((cx + 0.012 * math.cos(a), PY - 0.05 + 0.012 * math.sin(a), cz))
    sweep(bm, 0.006, 0.006, coil, mat=IRON)


def _canopy(bm) -> None:
    cbox(
        bm,
        (0.0, 0.0, 2.29),
        (WX + 0.22, DY + 0.26, 0.08),
        r=0.02,
        seg=2,
        mat=GREEN,
        axes=rot_axes(-5.0, 0.0, 0.0),
    )
    box(bm, 0.0, 0.0, 2.17, WX + 0.14, DY + 0.16, 0.05, r=0.012, seg=2, mat=RED)
    box(bm, 0.0, 0.0, 2.13, 0.42, 0.42, 0.04, r=0.015, seg=2, mat=CREAM)
    for s in (-1.0, 1.0):  # drip edge rolls
        rod(
            bm,
            (-WX * 0.5 - 0.11, s * (DY * 0.5 + 0.13), 2.25 - s * 0.011),
            (WX * 0.5 + 0.11, s * (DY * 0.5 + 0.13), 2.25 - s * 0.011),
            0.015,
            seg=8,
            mat=GREEN,
        )


def _sign(bm) -> None:
    box(bm, 0.0, -DY * 0.5 - 0.04, 1.98, WX + 0.04, 0.05, 0.26, r=0.004)


PARTS = [
    Part("", SLOTS, (_shell, _phone, _canopy), uv_scale=1.0, sharp_deg=40.0),
    Part("Sign", ["SLOT_DADO_GREEN"], (_sign,), uv_scale=1.0, smooth=False),
]


def build():
    from scenes.vintage_old_school.assets._craft_prop import build_parts

    return build_parts(ASSET_ID, PARTS)


if __name__ == "__main__":
    run(ASSET_ID, PARTS, OUT_BLEND)
