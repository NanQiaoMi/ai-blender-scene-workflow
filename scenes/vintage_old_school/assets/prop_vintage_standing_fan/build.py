"""Standalone asset builder: prop_vintage_standing_fan, craft_kit (P6c-4).

1980s mint-green oscillating standing fan (华生/菊花牌 老式落地摇头电风扇), blowing toward -Y:
a turned, domed cast pedestal on four rubber feet, a raised switch housing with four piano-key
speed buttons, a telescoping painted column with a lock collar and a chrome inner pole, a tilt
yoke with a thumbscrew, a turned bullet motor housing with an oscillation pull-knob and a wire
carry handle, a domed wire safety cage (concentric rings and radial spokes, rim clips), a brand
medallion and a coiled power cord.

Child ``_Rotor`` (three cambered blades on a turned hub) hangs on ``PIVOT_FAN_BLADES_STAND``.
Slots (lookdev assigns by index): 0 mint enamel, 1 chrome/iron, 2 cream keys, 3 dark rubber.
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from blender_lib.craft_kit import add_blade  # noqa: E402
from scenes.vintage_old_school.assets._craft_prop import (  # noqa: E402
    Part,
    Pivot,
    box,
    lathe,
    ring,
    rod,
    run,
    sweep,
)

ASSET_ID = "prop_vintage_standing_fan"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"
SLOTS = ["SLOT_DADO_GREEN", "SLOT_METAL_IRON", "SLOT_WALL_PLASTER", "SLOT_CHALKBOARD"]
MINT, IRON, CREAM, RUBBER = range(4)

HEAD_Z = 0.99
HUB_Y = -0.035
CAGE_R = 0.228
Y_AX = (0.0, 1.0, 0.0)
PIVOTS = (Pivot("PIVOT_FAN_BLADES_STAND", (0.0, HUB_Y, HEAD_Z), size=0.1),)


def _base(bm) -> None:
    lathe(
        bm,
        [
            (0.004, 0.01),
            (0.195, 0.01),
            (0.2, 0.028),
            (0.185, 0.055),
            (0.13, 0.08),
            (0.055, 0.095),
            (0.036, 0.115),
            (0.004, 0.115),
        ],
        (0.0, 0.0, 0.0),
        seg=32,
        mat=MINT,
    )
    for fi in range(4):
        a = math.radians(45.0 + fi * 90.0)
        lathe(
            bm,
            [(0.004, 0.0), (0.018, 0.0), (0.016, 0.012), (0.004, 0.012)],
            (0.165 * math.cos(a), 0.165 * math.sin(a), 0.0),
            seg=10,
            mat=RUBBER,
        )
    box(bm, 0.0, -0.115, 0.055, 0.135, 0.085, 0.042, r=0.012, seg=2, mat=MINT)
    for bi, bx in enumerate((-0.042, -0.014, 0.014, 0.042)):
        h = 0.014 if bi == 0 else 0.022
        box(bm, bx, -0.125, 0.095, 0.02, 0.036, h, r=0.004, mat=RUBBER if bi == 0 else CREAM)


def _column(bm) -> None:
    lathe(
        bm,
        [(0.004, 0.1), (0.024, 0.1), (0.02, 0.13), (0.019, 0.655), (0.004, 0.655)],
        (0.0, 0.0, 0.0),
        seg=16,
        mat=MINT,
    )
    lathe(
        bm,
        [(0.004, 0.0), (0.028, 0.0), (0.03, 0.01), (0.03, 0.035), (0.028, 0.045), (0.004, 0.045)],
        (0.0, 0.0, 0.64),
        seg=16,
        mat=IRON,
    )
    rod(bm, (0.032, 0.0, 0.66), (0.06, 0.0, 0.66), 0.006, seg=8, mat=IRON)  # lock screw
    lathe(
        bm,
        [(0.004, 0.0), (0.012, 0.0), (0.012, 0.012), (0.004, 0.014)],
        (0.06, 0.0, 0.66),
        axis=(1.0, 0.0, 0.0),
        seg=10,
        mat=RUBBER,
    )
    rod(bm, (0.0, 0.0, 0.68), (0.0, 0.0, 0.925), 0.013, seg=14, mat=IRON)
    # tilt yoke and thumbscrew
    box(bm, 0.0, 0.0, 0.915, 0.046, 0.052, 0.058, r=0.01, seg=2, mat=MINT)
    for s in (-1.0, 1.0):
        box(bm, s * 0.028, 0.03, 0.94, 0.008, 0.05, 0.07, r=0.003, mat=MINT)
    lathe(
        bm,
        [
            (0.004, 0.0),
            (0.015, 0.0),
            (0.016, 0.008),
            (0.016, 0.022),
            (0.012, 0.028),
            (0.004, 0.028),
        ],
        (0.034, 0.0, 0.944),
        axis=(1.0, 0.0, 0.0),
        seg=12,
        mat=RUBBER,
    )


def _motor(bm) -> None:
    lathe(
        bm,
        [
            (0.004, 0.0),
            (0.05, 0.0),
            (0.058, 0.01),
            (0.06, 0.04),
            (0.064, 0.042),
            (0.064, 0.05),
            (0.066, 0.09),
            (0.068, 0.12),
            (0.064, 0.15),
            (0.05, 0.18),
            (0.028, 0.196),
            (0.004, 0.2),
        ],
        (0.0, 0.01, HEAD_Z),
        axis=Y_AX,
        seg=24,
        mat=MINT,
    )
    for y in (0.07, 0.1, 0.13):  # cooling ribs
        ring(bm, 0.067, 0.006, (0.0, y, HEAD_Z), axis=Y_AX, seg=24, tseg=1, mat=MINT)
    rod(bm, (0.0, 0.088, HEAD_Z + 0.06), (0.0, 0.088, HEAD_Z + 0.094), 0.006, seg=8, mat=IRON)
    lathe(
        bm,
        [(0.004, 0.0), (0.012, 0.0), (0.013, 0.008), (0.01, 0.016), (0.004, 0.017)],
        (0.0, 0.088, HEAD_Z + 0.092),
        seg=12,
        mat=RUBBER,
    )
    handle = [
        (-0.036, 0.04, HEAD_Z + 0.055),
        (-0.036, 0.05, HEAD_Z + 0.1),
        (0.036, 0.05, HEAD_Z + 0.1),
        (0.036, 0.04, HEAD_Z + 0.055),
    ]
    sweep(bm, 0.008, 0.008, handle, mat=IRON)


def _cage(bm) -> None:
    ring(bm, CAGE_R, 0.011, (0.0, HUB_Y, HEAD_Z), axis=Y_AX, seg=36, tseg=1, mat=IRON)
    for r, y in (
        (0.215, -0.072),
        (0.165, -0.086),
        (0.112, -0.094),
        (0.062, -0.098),
        (0.21, 0.005),
        (0.145, 0.022),
        (0.082, 0.03),
    ):
        ring(bm, r, 0.005, (0.0, y, HEAD_Z), axis=Y_AX, seg=28, tseg=1, mat=IRON)
    for si in range(16):
        a = 2.0 * math.pi * si / 16.0
        ca, sa = math.cos(a), math.sin(a)

        def at(r, y, ca=ca, sa=sa):
            return (ca * r, y, HEAD_Z + sa * r)

        front = [at(0.044, -0.098), at(0.145, -0.088), at(0.2, -0.07), at(CAGE_R, -0.045)]
        sweep(bm, 0.004, 0.004, front, mat=IRON)
        rod(bm, at(0.07, 0.03), at(CAGE_R - 0.01, 0.0), 0.002, seg=4, mat=IRON)
        if si % 4 == 0:  # rim clips
            rod(bm, at(CAGE_R, -0.075), at(CAGE_R, 0.005), 0.006, seg=6, mat=IRON)
    lathe(
        bm,
        [(0.004, 0.0), (0.044, 0.0), (0.046, 0.006), (0.04, 0.012), (0.004, 0.014)],
        (0.0, -0.094, HEAD_Z),
        axis=(0.0, -1.0, 0.0),
        seg=20,
        mat=MINT,
    )
    lathe(
        bm,
        [(0.004, 0.0), (0.034, 0.0), (0.034, 0.004), (0.004, 0.006)],
        (0.0, -0.107, HEAD_Z),
        axis=(0.0, -1.0, 0.0),
        seg=20,
        mat=CREAM,
    )


def _cord(bm) -> None:
    path = [(0.0, 0.1, 0.06), (0.02, 0.17, 0.012)]
    for k in range(10):
        a = k * 0.9
        path.append((0.09 + 0.045 * math.cos(a) + 0.012 * k, 0.21 + 0.04 * math.sin(a), 0.006))
    sweep(bm, 0.009, 0.009, path, mat=RUBBER)


def _rotor(bm) -> None:
    lathe(
        bm,
        [
            (0.004, 0.0),
            (0.022, 0.0),
            (0.03, 0.012),
            (0.03, 0.03),
            (0.024, 0.042),
            (0.004, 0.046),
        ],
        (0.0, HUB_Y + 0.012, HEAD_Z),
        axis=(0.0, -1.0, 0.0),
        seg=16,
        mat=IRON,
    )
    for bi in range(3):
        a = math.radians(bi * 120.0 + 18.0)
        d = (math.cos(a), 0.0, math.sin(a))
        nrm = (
            -math.sin(a) * math.sin(math.radians(22.0)),
            -math.cos(math.radians(22.0)),
            math.cos(a) * math.sin(math.radians(22.0)),
        )
        add_blade(
            bm,
            (d[0] * 0.025, HUB_Y, HEAD_Z + d[2] * 0.025),
            (d[0] * 0.19, HUB_Y, HEAD_Z + d[2] * 0.19),
            (0.04, 0.09, 0.12, 0.125, 0.11, 0.06),
            0.005,
            nrm,
            segments=2,
            camber=0.008,
            mat_idx=MINT,
        )


PARTS = [
    Part("", SLOTS, (_base, _column, _motor, _cage, _cord), uv_scale=2.0, sharp_deg=40.0),
    Part(
        "Rotor",
        ["SLOT_DADO_GREEN", "SLOT_METAL_IRON"],
        (_rotor,),
        uv_scale=2.0,
        pivot="PIVOT_FAN_BLADES_STAND",
    ),
]


def build():
    from scenes.vintage_old_school.assets._craft_prop import build_parts

    return build_parts(ASSET_ID, PARTS, PIVOTS)


if __name__ == "__main__":
    run(ASSET_ID, PARTS, OUT_BLEND, PIVOTS)
