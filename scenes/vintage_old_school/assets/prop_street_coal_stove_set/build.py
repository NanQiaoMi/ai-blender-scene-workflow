"""Standalone asset builder: prop_street_coal_stove_set, craft_kit (P6c-4).

1980s doorstep coal-stove corner (门口蜂窝煤炉一角): a galvanised honeycomb-briquette stove
(蜂窝煤炉) on brick pads, with a rolled top rim, a hinged ash-draft door, glowing embers, a
riveted seam and side handles, an aluminium kettle with a spout and a wire bail, a stovepipe
elbow rising to a rain cap, leaning fire tongs; a 4 x 2 stack of pierced honeycomb briquettes;
a glazed terracotta pickle jar (咸菜坛子) with a water-seal lip and lid; a timber washstand with
a white enamel basin and a towel rail; and a bamboo broom leaning on the wall.

Slots (lookdev assigns by index): 0 iron, 1 coal, 2 timber, 3 enamel, 4 terracotta / brick,
5 ember glow.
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

ASSET_ID = "prop_street_coal_stove_set"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"
SLOTS = [
    "SLOT_METAL_IRON",
    "SLOT_CHALKBOARD",
    "SLOT_WOOD_DESK",
    "SLOT_WALL_PLASTER",
    "SLOT_BRICK_RED",
    "SLOT_FABRIC_CURTAIN",
]
IRON, COAL, WOOD, ENAMEL, CLAY, EMBER = range(6)

SX, SY = -0.52, -0.05  # stove centre
# glowing coal bed: a soft dome, no hard rim (the ember slot is checked as cloth)
EMBER_BED = (
    [(0.004, 0.0)]
    + [
        (0.092 + 0.008 * math.cos(math.radians(a)), 0.008 + 0.008 * math.sin(math.radians(a)))
        for a in range(-90, 91, 15)
    ]
    + [(0.004, 0.016)]
)
BRIQ = [(0.004, 0.0), (0.062, 0.0), (0.064, 0.006), (0.064, 0.088), (0.06, 0.094), (0.004, 0.094)]


def _stove(bm) -> None:
    for dx in (-0.09, 0.09):  # brick pads
        box(bm, SX + dx, SY, 0.0, 0.17, 0.36, 0.055, r=0.005, mat=CLAY)
    lathe(
        bm,
        [
            (0.004, 0.055),
            (0.165, 0.055),
            (0.168, 0.07),
            (0.168, 0.6),
            (0.18, 0.61),
            (0.18, 0.635),
            (0.11, 0.64),
            (0.004, 0.64),
        ],
        (SX, SY, 0.0),
        seg=24,
        mat=IRON,
    )
    lathe(bm, EMBER_BED, (SX, SY, 0.628), seg=16, mat=EMBER)
    for z in (0.2, 0.45):  # rolled hoops
        ring(bm, 0.17, 0.007, (SX, SY, z), seg=24, tseg=1, mat=IRON)
    rod(bm, (SX + 0.168, SY, 0.08), (SX + 0.168, SY, 0.58), 0.006, seg=4, mat=IRON)  # seam
    # ash-draft door with hinge pins and the ember mouth
    box(bm, SX, SY - 0.172, 0.1, 0.13, 0.018, 0.12, r=0.004, mat=COAL)
    for dz in (0.11, 0.21):
        rod(
            bm,
            (SX - 0.07, SY - 0.18, dz),
            (SX - 0.07, SY - 0.18, dz + 0.01),
            0.006,
            seg=6,
            mat=IRON,
        )
    lathe(
        bm,
        [(x * 0.4, z) for x, z in EMBER_BED],
        (SX, SY - 0.17, 0.16),
        axis=(0.0, -1.0, 0.0),
        seg=12,
        mat=EMBER,
    )
    for s in (-1.0, 1.0):  # side carry handles
        sweep(
            bm,
            0.008,
            0.008,
            [
                (SX + s * 0.17, SY - 0.05, 0.5),
                (SX + s * 0.22, SY - 0.04, 0.5),
                (SX + s * 0.22, SY + 0.04, 0.5),
                (SX + s * 0.17, SY + 0.05, 0.5),
            ],
            mat=IRON,
        )


def _kettle_pipe(bm) -> None:
    lathe(
        bm,
        [
            (0.004, 0.645),
            (0.095, 0.645),
            (0.115, 0.7),
            (0.105, 0.78),
            (0.068, 0.81),
            (0.02, 0.84),
            (0.004, 0.845),
        ],
        (SX, SY, 0.0),
        seg=20,
        mat=IRON,
    )
    lathe(
        bm,
        [(0.004, 0.0), (0.016, 0.0), (0.012, 0.02), (0.014, 0.028), (0.004, 0.032)],
        (SX, SY, 0.84),
        seg=10,
        mat=COAL,
    )
    sweep(
        bm,
        0.018,
        0.018,
        [(SX + 0.1, SY, 0.7), (SX + 0.16, SY, 0.74), (SX + 0.2, SY, 0.8)],
        mat=IRON,
    )
    bail = []
    for i in range(13):
        a = math.radians(15.0 + i * 12.5)
        bail.append((SX + 0.118 * math.cos(a), SY, 0.78 + 0.118 * math.sin(a)))
    sweep(bm, 0.006, 0.006, bail, mat=IRON)
    rod(bm, (SX - 0.024, SY, 0.888), (SX + 0.024, SY, 0.888), 0.012, seg=8, mat=WOOD)
    # stovepipe: side spigot, elbow, riser, cap
    pipe = [
        (SX, SY + 0.16, 0.48),
        (SX, SY + 0.2, 0.5),
        (SX, SY + 0.21, 0.56),
        (SX, SY + 0.21, 1.42),
    ]
    sweep(bm, 0.096, 0.096, pipe, r=0.044, mat=IRON)
    for z in (0.8, 1.15):
        ring(bm, 0.05, 0.006, (SX, SY + 0.21, z), seg=16, tseg=1, mat=IRON)
    lathe(
        bm,
        [(0.004, 0.0), (0.05, 0.0), (0.05, 0.03), (0.095, 0.06), (0.02, 0.1), (0.004, 0.1)],
        (SX, SY + 0.21, 1.42),
        seg=16,
        mat=IRON,
    )
    for k in range(3):
        a = 2 * math.pi * k / 3
        rod(
            bm,
            (SX + 0.05 * math.cos(a), SY + 0.21 + 0.05 * math.sin(a), 1.43),
            (SX + 0.07 * math.cos(a), SY + 0.21 + 0.07 * math.sin(a), 1.47),
            0.004,
            seg=4,
            mat=IRON,
        )
    for off in (-0.015, 0.015):  # leaning fire tongs
        rod(
            bm,
            (SX + 0.2 + off, SY - 0.11, 0.006),
            (SX + 0.17 + off * 2.0, SY - 0.06, 0.58),
            0.005,
            seg=6,
            mat=IRON,
        )
    ring(
        bm, 0.02, 0.004, (SX + 0.17, SY - 0.06, 0.6), axis=(0.0, 1.0, 0.0), seg=10, tseg=1, mat=IRON
    )


def _briquettes(bm) -> None:
    for ix in range(4):
        for iy in range(2):
            top = 3 if ix < 3 else 2
            for iz in range(top):
                o = (-0.02 + ix * 0.138, 0.12 + iy * 0.138, iz * 0.098)
                lathe(bm, BRIQ, o, seg=14, mat=COAL)
                if iz == top - 1:
                    for h in range(7):
                        if h == 6:
                            p = (o[0], o[1], o[2] + 0.094)
                        else:
                            a = 2 * math.pi * h / 6
                            p = (
                                o[0] + 0.034 * math.cos(a),
                                o[1] + 0.034 * math.sin(a),
                                o[2] + 0.094,
                            )
                        lathe(
                            bm,
                            [(0.004, 0.0), (0.011, 0.0), (0.008, 0.003), (0.004, 0.003)],
                            p,
                            seg=6,
                            mat=IRON,
                        )


def _jar_stand(bm) -> None:
    jx, jy = 0.68, 0.16
    lathe(
        bm,
        [
            (0.004, 0.0),
            (0.115, 0.0),
            (0.165, 0.12),
            (0.185, 0.28),
            (0.155, 0.42),
            (0.105, 0.47),
            (0.15, 0.48),
            (0.15, 0.51),
            (0.1, 0.51),
            (0.09, 0.53),
            (0.004, 0.53),
        ],
        (jx, jy, 0.0),
        seg=24,
        mat=CLAY,
    )
    lathe(
        bm,
        [(0.004, 0.0), (0.13, 0.0), (0.12, 0.03), (0.05, 0.06), (0.03, 0.08), (0.004, 0.085)],
        (jx, jy, 0.51),
        seg=20,
        mat=CLAY,
    )
    wx, wy = 0.24, -0.26
    for lx in (-0.15, 0.15):
        for ly in (-0.15, 0.15):
            lathe(
                bm,
                [(0.004, 0.0), (0.02, 0.0), (0.016, 0.03), (0.017, 0.58), (0.004, 0.58)],
                (wx + lx, wy + ly, 0.0),
                seg=8,
                mat=WOOD,
            )
    box(bm, wx, wy, 0.55, 0.36, 0.36, 0.03, r=0.006, seg=2, mat=WOOD)
    box(bm, wx, wy, 0.2, 0.31, 0.31, 0.024, r=0.004, mat=WOOD)
    rod(
        bm, (wx - 0.15, wy - 0.2, 0.42), (wx + 0.15, wy - 0.2, 0.42), 0.01, seg=8, mat=WOOD
    )  # towel rail
    for lx in (-0.15, 0.15):
        rod(bm, (wx + lx, wy - 0.15, 0.42), (wx + lx, wy - 0.2, 0.42), 0.008, seg=6, mat=WOOD)
    cbox(bm, (wx, wy - 0.2, 0.36), (0.22, 0.012, 0.12), r=0.004, mat=ENAMEL)  # towel
    lathe(
        bm,
        [
            (0.004, 0.58),
            (0.12, 0.58),
            (0.17, 0.65),
            (0.2, 0.68),
            (0.205, 0.69),
            (0.19, 0.685),
            (0.155, 0.65),
            (0.11, 0.595),
            (0.004, 0.595),
        ],
        (wx, wy, 0.0),
        seg=24,
        mat=ENAMEL,
    )
    ring(bm, 0.203, 0.006, (wx, wy, 0.688), seg=24, tseg=1, mat=IRON)


def _broom(bm) -> None:
    axes = rot_axes(0.0, -14.0, 12.0)
    top = (0.86 + 0.6 * math.sin(math.radians(14.0)), 0.24, 1.22)
    rod(bm, (0.8, 0.21, 0.3), top, 0.013, seg=8, mat=WOOD)
    ring(bm, 0.016, 0.004, (0.81, 0.212, 0.34), seg=8, tseg=1, mat=IRON)
    cbox(bm, (0.76, 0.2, 0.19), (0.26, 0.07, 0.3), r=0.025, seg=2, mat=WOOD, axes=axes)
    for k in range(3):  # binding twine bands
        cbox(
            bm,
            (0.775 + 0.006 * k, 0.203, 0.27 + 0.04 * k),
            (0.2 - 0.03 * k, 0.08, 0.012),
            r=0.004,
            mat=CLAY,
            axes=axes,
        )


PARTS = [
    Part(
        "",
        SLOTS,
        (_stove, _kettle_pipe, _briquettes, _jar_stand, _broom),
        uv_scale=1.4,
        sharp_deg=40.0,
    )
]


def build():
    from scenes.vintage_old_school.assets._craft_prop import build_parts

    return build_parts(ASSET_ID, PARTS)


if __name__ == "__main__":
    run(ASSET_ID, PARTS, OUT_BLEND)
