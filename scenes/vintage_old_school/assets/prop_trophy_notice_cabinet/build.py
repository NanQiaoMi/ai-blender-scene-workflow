"""Standalone asset builder: prop_trophy_notice_cabinet (0.28 x 1.60 x 1.35 m), craft_kit.

Wall-hung corridor honour cabinet (back on the -X wall, glazed doors facing +X): a framed
carcass with a moulded crown cornice and a plinth bead, two thumbnail-edged shelves, three
turned brass trophy cups with loop handles on stepped wooden bases, a medal on a ribbon, two
crimson pennants on brass hanging rods with tassels, three framed merit certificates, and two
glazed doors with mitred frames, beads, butt hinges and turned brass knobs.
Origin bottom-centre. Slots: 0 wood, 1 glass, 2 brass (iron), 3 red cloth, 4 paper (plaster).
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
    ring,
    rod,
    run,
    screw,
    sweep,
)

ASSET_ID = "prop_trophy_notice_cabinet"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"
SLOTS = [
    "SLOT_WOOD_DESK",
    "SLOT_GLASS_CLEAR",
    "SLOT_METAL_IRON",
    "SLOT_FABRIC_CURTAIN",
    "SLOT_WALL_PLASTER",
]
WOOD, GLASS, BRASS, CLOTH, PAPER = range(5)
WX, DY, HZ = 0.28, 1.60, 1.35
SHELVES = (0.46, 0.88)
FRONT_X = WX * 0.5 - 0.02


def _carcass(bm) -> None:
    box(bm, -WX * 0.42, 0.0, 0.04, 0.03, DY - 0.06, HZ - 0.09, r=0.004)  # back board
    box(bm, 0.0, 0.0, 0.0, WX - 0.02, DY - 0.02, 0.055, r=0.006)  # bottom
    box(bm, 0.0, 0.0, HZ - 0.1, WX - 0.02, DY - 0.02, 0.04, r=0.006)  # top
    for sy in (-1.0, 1.0):
        box(bm, 0.0, sy * (DY * 0.5 - 0.035), 0.05, WX - 0.02, 0.04, HZ - 0.14, r=0.006)
    # crown cornice: stepped mouldings round three sides
    for k, (w, h, z) in enumerate(((0.03, 0.03, HZ - 0.06), (0.022, 0.03, HZ - 0.03))):
        x0 = -WX * 0.5 + 0.01
        xo = WX * 0.5 + 0.012 + 0.008 * k
        yo = DY * 0.5 + 0.012 + 0.008 * k
        sweep(
            bm,
            w,
            h,
            [(x0, -yo, z), (xo, -yo, z), (xo, yo, z), (x0, yo, z)],
            r=0.01,
            up=(0, 0, 1),
            seg=3,
        )
    sweep(
        bm,
        0.02,
        0.026,
        [
            (-WX * 0.5 + 0.01, -DY * 0.5 - 0.005, 0.014),
            (WX * 0.5 + 0.005, -DY * 0.5 - 0.005, 0.014),
            (WX * 0.5 + 0.005, DY * 0.5 + 0.005, 0.014),
            (-WX * 0.5 + 0.01, DY * 0.5 + 0.005, 0.014),
        ],
        r=0.009,
        seg=3,
    )
    for sz in SHELVES:
        plank_top(bm, -0.01, 0.0, sz, WX - 0.07, DY - 0.1, 0.022, corner=0.008)
        for sy in (-0.6, 0.6):
            screw(bm, (-0.01, sy, sz), (0.0, 0.0, -1.0), 0.004, mat=BRASS)


def _trophies(bm) -> None:
    z0 = SHELVES[0] + 0.022
    for ty, k in ((-0.42, 0.92), (0.0, 1.15), (0.44, 0.92)):
        box(bm, -0.01, ty, z0, 0.1 * k, 0.1 * k, 0.03 * k, r=0.004)
        box(bm, -0.01, ty, z0 + 0.03 * k, 0.076 * k, 0.076 * k, 0.026 * k, r=0.004)
        zb = z0 + 0.056 * k
        lathe(
            bm,
            [
                (0.034 * k, 0.0),
                (0.034 * k, 0.006 * k),
                (0.012 * k, 0.03 * k),
                (0.009 * k, 0.06 * k),
                (0.016 * k, 0.07 * k),
                (0.01 * k, 0.085 * k),
                (0.046 * k, 0.13 * k),
                (0.064 * k, 0.2 * k),
                (0.068 * k, 0.212 * k),
                (0.004, 0.2 * k),
            ],
            (-0.01, ty, zb),
            seg=24,
            mat=BRASS,
        )
        for s in (-1.0, 1.0):  # loop handles
            sweep(
                bm,
                0.008 * k,
                0.008 * k,
                [
                    (-0.01, ty + s * 0.05 * k, zb + 0.18 * k),
                    (-0.01, ty + s * 0.085 * k, zb + 0.17 * k),
                    (-0.01, ty + s * 0.086 * k, zb + 0.13 * k),
                    (-0.01, ty + s * 0.045 * k, zb + 0.12 * k),
                ],
                r=0.0035 * k,
                up=(1, 0, 0),
                mat=BRASS,
                ease=0.002,
            )
    # medal on a ribbon, top shelf
    zt = SHELVES[1] + 0.022
    sweep(
        bm,
        0.022,
        0.003,
        [(-WX * 0.42 + 0.02, -0.18, zt + 0.32), (-WX * 0.42 + 0.02, -0.2, zt + 0.2)],
        r=0.001,
        up=(1, 0, 0),
        mat=CLOTH,
    )
    lathe(
        bm,
        [(0.002, 0.0), (0.03, 0.0), (0.032, 0.003), (0.03, 0.006), (0.002, 0.006)],
        (-WX * 0.42 + 0.017, -0.2, zt + 0.18),
        axis=(1, 0, 0),
        seg=20,
        mat=BRASS,
    )


def _pennants(bm) -> None:
    x = -WX * 0.22
    for py in (-0.45, 0.45):
        rod(bm, (x, py - 0.19, 1.21), (x, py + 0.19, 1.21), 0.006, seg=10, ease=0.003, mat=BRASS)
        for s in (-1.0, 1.0):
            lathe(
                bm,
                [(0.004, 0.0), (0.009, 0.006), (0.004, 0.014)],
                (x, py + s * 0.19, 1.21),
                axis=(0, s, 0),
                seg=8,
                mat=BRASS,
            )
        # pennant: banner with a swallow-tail bottom, slightly bellied
        cbox(bm, (x, py, 1.06), (0.01, 0.28, 0.26), r=0.004, mat=CLOTH)
        for s in (-1.0, 1.0):
            cbox(
                bm,
                (x, py + s * 0.07, 0.905),
                (0.01, 0.14, 0.06),
                r=0.004,
                mat=CLOTH,
                axes=((1, 0, 0), (0, 0.97, s * 0.24), (0, -s * 0.24, 0.97)),
            )
        sweep(
            bm,
            0.012,
            0.012,
            [(x + 0.004, py - 0.15, 1.19), (x + 0.004, py + 0.15, 1.19)],
            r=0.005,
            up=(1, 0, 0),
            mat=BRASS,
            ease=0.003,
        )  # gold fringe roll
        for s in (-1.0, 1.0):  # tassels
            rod(bm, (x, py + s * 0.19, 1.2), (x, py + s * 0.19, 1.1), 0.002, seg=6, mat=BRASS)
            lathe(
                bm,
                [(0.003, 0.0), (0.01, 0.02), (0.006, 0.04)],
                (x, py + s * 0.19, 1.06),
                seg=8,
                mat=CLOTH,
            )


def _certificates(bm) -> None:
    x = -WX * 0.28
    for cy, cz, cw, ch in (
        (0.0, 0.94, 0.36, 0.26),
        (-0.24, 0.14, 0.3, 0.24),
        (0.28, 0.14, 0.32, 0.24),
    ):
        y0, y1 = cy - cw * 0.5 - 0.02, cy + cw * 0.5 + 0.02
        z0, z1 = cz, cz + ch + 0.04
        sweep(
            bm,
            0.022,
            0.014,
            [(x, y0, z0), (x, y0, z1), (x, y1, z1), (x, y1, z0)],
            r=0.005,
            up=(1, 0, 0),
            closed=True,
        )
        box(bm, x - 0.002, cy, cz + 0.02, 0.006, cw, ch, r=0.001, mat=PAPER)
        cbox(
            bm,
            (x - 0.012, cy, cz + ch * 0.5 + 0.02),
            (0.012, 0.03, ch * 0.7),
            r=0.004,
            axes=((1, 0, 0), (0, 1, 0), (0, 0, 1)),
        )  # easel strut


def _doors(bm) -> None:
    dh = HZ - 0.16
    for s in (-1.0, 1.0):
        y0, y1 = (s * 0.006, s * (DY * 0.5 - 0.06))
        ya, yb = min(y0, y1), max(y0, y1)
        z0, z1 = 0.065, 0.065 + dh
        sweep(
            bm,
            0.05,
            0.03,
            [(FRONT_X, ya, z0), (FRONT_X, ya, z1), (FRONT_X, yb, z1), (FRONT_X, yb, z0)],
            r=0.008,
            up=(1, 0, 0),
            closed=True,
            seg=3,
        )
        cbox(
            bm,
            (FRONT_X - 0.004, (ya + yb) * 0.5, (z0 + z1) * 0.5),
            (0.006, yb - ya - 0.08, dh - 0.08),
            r=0.0015,
            mat=GLASS,
        )
        sweep(
            bm,
            0.01,
            0.01,
            [
                (FRONT_X + 0.01, ya + 0.05, z0 + 0.05),
                (FRONT_X + 0.01, ya + 0.05, z1 - 0.05),
                (FRONT_X + 0.01, yb - 0.05, z1 - 0.05),
                (FRONT_X + 0.01, yb - 0.05, z0 + 0.05),
            ],
            r=0.004,
            up=(1, 0, 0),
            closed=True,
        )
        hy = s * (DY * 0.5 - 0.06)
        for hz in (0.2, dh - 0.1):
            lathe(
                bm,
                [(0.006, 0.0), (0.007, 0.004), (0.007, 0.056), (0.005, 0.06)],
                (FRONT_X + 0.018, hy, hz),
                seg=8,
                mat=BRASS,
            )
        lathe(
            bm,
            [(0.008, 0.0), (0.006, 0.012), (0.016, 0.022), (0.014, 0.034), (0.004, 0.038)],
            (FRONT_X + 0.015, s * 0.06, 0.66),
            axis=(1, 0, 0),
            seg=14,
            mat=BRASS,
        )
    ring(bm, 0.012, 0.004, (FRONT_X + 0.016, 0.0, 0.7), axis=(1, 0, 0), seg=12, mat=BRASS)


PARTS = [
    Part(
        "",
        SLOTS,
        (_carcass, _trophies, _pennants, _certificates, _doors),
        uv_scale=1.2,
        sharp_deg=45.0,
    )
]


def build():
    from scenes.vintage_old_school.assets._craft_prop import build_parts

    return build_parts(ASSET_ID, PARTS)


if __name__ == "__main__":
    run(ASSET_ID, PARTS, OUT_BLEND)
