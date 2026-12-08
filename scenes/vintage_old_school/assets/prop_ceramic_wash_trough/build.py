"""Standalone asset builder: prop_ceramic_wash_trough (0.52 x 1.85 x 0.88 m), craft_kit.

Corridor glazed-porcelain wash trough on two terrazzo pedestals: stepped plinths and capped
pedestals, a trough with sloped floor, rolled rim and a taller splash-back on the -X wall,
a drain strainer over a swept P-trap, a wall supply pipe on clips feeding three bib taps
(escutcheon, body, swan spout, cross handle), a green enamel basin, a red soap dish with a
cream soap bar and a galvanised bucket with a wire bail under the trough. Origin bottom-centre.
Slots: 0 porcelain (plaster), 1 concrete, 2 iron, 3 enamel (dado green), 4 red (brick).
"""

from __future__ import annotations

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
    rod,
    run,
    screw,
    sweep,
)

ASSET_ID = "prop_ceramic_wash_trough"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"
SLOTS = [
    "SLOT_WALL_PLASTER",
    "SLOT_CONCRETE_AGED",
    "SLOT_METAL_IRON",
    "SLOT_DADO_GREEN",
    "SLOT_BRICK_RED",
]
PORC, CONC, IRON, ENAMEL, RED = range(5)
WX, DY = 0.52, 1.85
WALL_T = 0.06
TROUGH_Z = 0.56
TAP_Y = (-0.55, 0.0, 0.55)


def _pedestals(bm) -> None:
    for sy in (-0.64, 0.64):
        box(bm, 0.0, sy, 0.0, 0.38, 0.17, 0.06, r=0.012, mat=CONC)
        box(bm, 0.0, sy, 0.06, 0.34, 0.14, 0.03, r=0.01, mat=CONC)
        box(bm, 0.0, sy, 0.09, 0.3, 0.12, TROUGH_Z - 0.13, r=0.012, mat=CONC)
        box(bm, 0.0, sy, TROUGH_Z - 0.04, 0.36, 0.16, 0.04, r=0.01, mat=CONC)


def _trough(bm) -> None:
    plank_top(bm, 0.0, 0.0, TROUGH_Z, WX, DY, 0.06, mat=PORC, corner=0.03)
    # sloped inner floor toward the drain
    for sy in (-1.0, 1.0):
        cbox(
            bm,
            (0.0, sy * DY * 0.25, TROUGH_Z + 0.068),
            (WX - 2 * WALL_T, DY * 0.5 - 0.06, 0.016),
            r=0.006,
            mat=PORC,
            axes=((1, 0, 0), (0, 0.9993, sy * 0.036), (0, -sy * 0.036, 0.9993)),
        )
    box(bm, WX * 0.5 - WALL_T * 0.5, 0.0, TROUGH_Z + 0.05, WALL_T, DY, 0.17, r=0.02, mat=PORC)
    box(bm, -WX * 0.5 + WALL_T * 0.5, 0.0, TROUGH_Z + 0.05, WALL_T, DY, 0.27, r=0.02, mat=PORC)
    for sy in (-1.0, 1.0):
        box(
            bm,
            0.0,
            sy * (DY * 0.5 - WALL_T * 0.5),
            TROUGH_Z + 0.05,
            WX - 0.02,
            WALL_T,
            0.17,
            r=0.02,
            mat=PORC,
        )
    # rolled rim over the three low walls
    z = TROUGH_Z + 0.22
    x0, x1, y1 = -WX * 0.5 + WALL_T, WX * 0.5 - WALL_T * 0.5, DY * 0.5 - WALL_T * 0.5
    sweep(
        bm,
        0.07,
        0.022,
        [(x0, -y1, z), (x1, -y1, z), (x1, y1, z), (x0, y1, z)],
        r=0.01,
        mat=PORC,
        ease=0.008,
        seg=3,
    )
    sweep(
        bm,
        0.07,
        0.024,
        [
            (-WX * 0.5 + WALL_T * 0.5, -DY * 0.5 + 0.01, TROUGH_Z + 0.32),
            (-WX * 0.5 + WALL_T * 0.5, DY * 0.5 - 0.01, TROUGH_Z + 0.32),
        ],
        r=0.011,
        mat=PORC,
        ease=0.01,
        seg=3,
    )


def _waste(bm) -> None:
    lathe(
        bm,
        [(0.004, 0.0), (0.04, 0.0), (0.042, 0.004), (0.036, 0.008), (0.004, 0.008)],
        (0.0, 0.0, TROUGH_Z + 0.07),
        seg=16,
        mat=IRON,
    )
    sweep(
        bm,
        0.05,
        0.05,
        [
            (0.0, 0.0, TROUGH_Z),
            (0.0, 0.0, 0.34),
            (0.0, 0.0, 0.27),
            (-0.06, 0.0, 0.25),
            (-0.12, 0.0, 0.3),
            (-0.17, 0.0, 0.3),
            (-0.17, 0.0, 0.0),
        ],
        r=0.024,
        up=(0.0, 1.0, 0.0),
        mat=IRON,
        seg=3,
    )
    lathe(
        bm,
        [(0.034, 0.0), (0.036, 0.004), (0.036, 0.03), (0.03, 0.034)],
        (-0.17, 0.0, 0.0),
        seg=14,
        mat=IRON,
    )


def _taps(bm) -> None:
    px, pz = -WX * 0.5 + 0.022, 0.84
    rod(bm, (px, -0.66, pz), (px, 0.66, pz), 0.011, seg=12, ease=0.005, mat=IRON)
    for cy in (-0.4, 0.3):  # pipe clips
        box(bm, px - 0.008, cy, pz - 0.02, 0.012, 0.024, 0.04, r=0.004, mat=IRON)
        screw(bm, (px + 0.002, cy, pz - 0.014), (1.0, 0.0, 0.0), 0.004, mat=IRON)
    for ty in TAP_Y:
        x = -WX * 0.5 + 0.03
        lathe(
            bm,
            [(0.026, 0.0), (0.026, 0.006), (0.016, 0.012)],
            (x, ty, pz),
            axis=(1, 0, 0),
            seg=16,
            mat=IRON,
        )
        lathe(
            bm,
            [(0.013, 0.0), (0.016, 0.03), (0.016, 0.07), (0.012, 0.1)],
            (x + 0.012, ty, pz),
            axis=(1, 0, 0),
            seg=12,
            mat=IRON,
        )
        sweep(
            bm,
            0.018,
            0.018,
            [
                (x + 0.1, ty, pz),
                (x + 0.135, ty, pz - 0.005),
                (x + 0.152, ty, pz - 0.03),
                (x + 0.154, ty, pz - 0.06),
            ],
            r=0.008,
            up=(0.0, 1.0, 0.0),
            mat=IRON,
            ease=0.003,
        )
        lathe(
            bm,
            [(0.006, 0.0), (0.01, 0.01), (0.008, 0.026)],
            (x + 0.07, ty, pz + 0.014),
            seg=10,
            mat=IRON,
        )
        rod(
            bm,
            (x + 0.07 - 0.03, ty, pz + 0.04),
            (x + 0.07 + 0.03, ty, pz + 0.04),
            0.005,
            seg=8,
            ease=0.003,
            mat=IRON,
        )
        rod(
            bm,
            (x + 0.07, ty - 0.03, pz + 0.04),
            (x + 0.07, ty + 0.03, pz + 0.04),
            0.005,
            seg=8,
            ease=0.003,
            mat=IRON,
        )


def _clutter(bm) -> None:
    z = TROUGH_Z + 0.076
    lathe(
        bm,
        [
            (0.01, 0.0),
            (0.13, 0.0),
            (0.17, 0.085),
            (0.188, 0.092),
            (0.18, 0.096),
            (0.164, 0.088),
            (0.124, 0.008),
            (0.01, 0.008),
        ],
        (0.015, -0.42, z),
        seg=28,
        mat=ENAMEL,
    )
    box(bm, 0.03, 0.82, TROUGH_Z + 0.242, 0.12, 0.08, 0.016, r=0.006, mat=RED)
    box(bm, 0.03, 0.82, TROUGH_Z + 0.258, 0.078, 0.048, 0.02, r=0.009, mat=PORC)
    # galvanised bucket with a wire bail between the pedestals
    lathe(
        bm,
        [
            (0.01, 0.0),
            (0.115, 0.0),
            (0.12, 0.012),
            (0.148, 0.262),
            (0.158, 0.272),
            (0.15, 0.276),
            (0.138, 0.262),
            (0.108, 0.014),
            (0.01, 0.014),
        ],
        (0.04, -0.24, 0.0),
        seg=24,
        mat=IRON,
    )
    for z in (0.09, 0.18):
        lathe(
            bm,
            [(0.13 + z * 0.1, z - 0.006), (0.134 + z * 0.1, z), (0.13 + z * 0.1, z + 0.006)],
            (0.04, -0.24, 0.0),
            seg=24,
            mat=IRON,
        )
    sweep(
        bm,
        0.006,
        0.006,
        [
            (0.04, -0.395, 0.25),
            (0.04, -0.33, 0.3),
            (0.04, -0.24, 0.318),
            (0.04, -0.15, 0.3),
            (0.04, -0.085, 0.25),
        ],
        r=0.0028,
        up=(1.0, 0.0, 0.0),
        mat=ENAMEL,
        ease=0.002,
    )


PARTS = [Part("", SLOTS, (_pedestals, _trough, _waste, _taps, _clutter), uv_scale=1.2)]


def build():
    from scenes.vintage_old_school.assets._craft_prop import build_parts

    return build_parts(ASSET_ID, PARTS)


if __name__ == "__main__":
    run(ASSET_ID, PARTS, OUT_BLEND)
