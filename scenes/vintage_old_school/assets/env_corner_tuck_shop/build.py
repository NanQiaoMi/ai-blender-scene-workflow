"""Standalone asset builder: env_corner_tuck_shop, craft_kit (P6c-4).

1980s-90s school-gate corner tuck shop & stationery store ("阳光小卖部 · 文具冷饮"), shop front
toward +Y (the street): a stepped concrete plinth, a red-brick dado laid course by course on the
front and side faces under cream stucco, a recessed counter niche with a warm-lit back wall, two
shelves of turned tins and boxed stock, a mitred three-pane sliding counter window, a panelled
half-glazed entrance door with a turned knob, a ribbed sheet-iron rain awning on round posts with
a striped valance and a hanging enamel porch lamp, a double-pitch roof of barrel tiles with a
round ridge, rafter tails and half-round gutters, and the pavement clutter: a glass-lid ice-cream
chest, soda crates of turned bottles, two stools and an A-frame menu easel.

Children (decals): ``_Sign`` (fascia board above the awning) and ``_Menu`` (easel chalkboard),
both facing +Y. Origin bottom-centre of the plinth.
Slots (lookdev assigns by index): 0 brick, 1 plaster, 2 wood, 3 green, 4 concrete, 5 iron,
6 roof tile, 7 glass, 8 dark interior, 9 warm-lit room (plaster again).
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
    hash01,
    lathe,
    plank_top,
    ring,
    rod,
    rot_axes,
    run,
    screw,
    sweep,
)

ASSET_ID = "env_corner_tuck_shop"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"
SLOTS = [
    "SLOT_BRICK_RED",
    "SLOT_WALL_PLASTER",
    "SLOT_WOOD_DESK",
    "SLOT_DADO_GREEN",
    "SLOT_CONCRETE_AGED",
    "SLOT_METAL_IRON",
    "SLOT_ROOF_TILE",
    "SLOT_GLASS_CLEAR",
    "SLOT_CHALKBOARD",
    "SLOT_WALL_PLASTER",
]
BRICK, PLAS, WOOD, GREEN, CONC, IRON, TILE, GLASS, DARK, WARM = range(10)

WX, DY = 5.60, 4.20
FY = DY * 0.5  # shop front (+Y)
NICHE = 0.42
PLINTH = 0.16
DADO = 1.31
EAVE = 3.03
WIN = (-2.05, 0.55, 1.05, 2.30)  # counter opening x0, x1, z0, z1
DOOR = (1.11, 2.19, PLINTH, 2.31)
EASEL = (2.22, FY + 1.05)


def _plinth(bm) -> None:
    box(bm, 0.0, 0.0, 0.0, WX + 0.30, DY + 0.45, PLINTH, r=0.02, seg=2, mat=CONC)
    box(bm, 1.65, FY + 0.31, 0.0, 1.24, 0.40, 0.14, r=0.015, seg=2, mat=CONC)  # door step
    box(bm, 0.0, 0.0, PLINTH, WX + 0.04, DY + 0.04, 0.03, r=0.008, mat=CONC)  # damp course


def _brick_face(bm, axis: str, sgn: float, length: float, center: float, openings) -> None:
    from blender_lib.craft_kit import brick_course_layout

    h = DADO - PLINTH - 0.03
    for u0, u1, z0, z1, _k in brick_course_layout(length, h, bond="stretcher", openings=openings):
        u = center - length * 0.5 + (u0 + u1) * 0.5
        zc = PLINTH + 0.03 + (z0 + z1) * 0.5
        if axis == "y":
            pos, size = (u, sgn * (FY + 0.012), zc), (u1 - u0, 0.03, z1 - z0)
        else:
            pos, size = (sgn * (WX * 0.5 + 0.012), u, zc), (0.03, u1 - u0, z1 - z0)
        cbox(bm, pos, size, r=0.004, seg=1, mat=BRICK)


def _walls(bm) -> None:
    yc = -NICHE * 0.5
    # rear core behind the counter niche, brick dado under stucco
    box(bm, 0.0, yc, PLINTH, WX, DY - NICHE, DADO - PLINTH, r=0.006, mat=BRICK)
    box(bm, 0.0, yc, DADO, WX, DY - NICHE, EAVE - DADO, r=0.006, mat=PLAS)
    ny = FY - NICHE * 0.5
    x0, x1, z0, z1 = WIN
    box(bm, 0.0, ny, PLINTH, WX, NICHE, z0 - PLINTH, r=0.006, mat=BRICK)  # spandrel
    box(bm, 0.0, ny, z1, WX, NICHE, EAVE - z1, r=0.006, mat=PLAS)  # frieze
    for xa, xb in ((-WX * 0.5, x0), (x1, DOOR[0]), (DOOR[1], WX * 0.5)):
        box(bm, (xa + xb) * 0.5, ny, z0, xb - xa, NICHE, DADO - z0, r=0.006, mat=BRICK)
        box(bm, (xa + xb) * 0.5, ny, DADO, xb - xa, NICHE, z1 - DADO, r=0.006, mat=PLAS)
    # laid brick faces (front with the window/door cut out, both sides)
    ops = [
        (x0 + WX * 0.5 - 0.02, x1 + WX * 0.5 + 0.02, z0 - PLINTH - 0.03, 9.0),
        (DOOR[0] + WX * 0.5 - 0.03, DOOR[1] + WX * 0.5 + 0.03, 0.0, 9.0),
    ]
    _brick_face(bm, "y", 1.0, WX, 0.0, ops)
    for s in (-1.0, 1.0):
        _brick_face(bm, "x", s, DY - 0.1, 0.0, [])
    # moulded string course at the dado line and a stucco cornice under the eaves
    for dz, grow, hh in ((0.0, 0.03, 0.035), (0.035, 0.05, 0.02)):
        box(bm, 0.0, FY + grow * 0.5, DADO + dz, WX + 0.06, grow, hh, r=0.008, mat=CONC)
        for s in (-1.0, 1.0):
            box(bm, s * (WX * 0.5 + grow * 0.5), 0.0, DADO + dz, grow, DY, hh, r=0.008, mat=CONC)
    for dz, grow, hh in ((0.0, 0.05, 0.05), (0.05, 0.1, 0.04), (0.09, 0.15, 0.03)):
        box(bm, 0.0, 0.0, EAVE - 0.12 + dz, WX + grow, DY + grow, hh, r=0.012, seg=2, mat=PLAS)
    # side meter box on a conduit, and a glazed water vat by the door
    box(bm, WX * 0.5 + 0.08, 0.65, 1.55, 0.12, 0.28, 0.36, r=0.012, seg=2, mat=IRON)
    box(bm, WX * 0.5 + 0.145, 0.65, 1.66, 0.012, 0.14, 0.12, r=0.003, mat=GLASS)
    rod(bm, (WX * 0.5 + 0.06, 0.65, 1.91), (WX * 0.5 + 0.06, 0.65, 3.05), 0.014, seg=8, mat=IRON)
    for z in (2.2, 2.7):
        ring(bm, 0.016, 0.006, (WX * 0.5 + 0.06, 0.65, z), seg=10, tseg=1, mat=IRON)
    lathe(
        bm,
        [
            (0.004, PLINTH),
            (0.16, PLINTH),
            (0.24, 0.36),
            (0.26, 0.56),
            (0.235, 0.66),
            (0.245, 0.69),
            (0.22, 0.7),
            (0.2, 0.66),
            (0.004, 0.66),
        ],
        (2.48, FY + 0.42, 0.0),
        seg=20,
        mat=BRICK,
    )


def _counter(bm) -> None:
    from blender_lib.craft_kit import add_profiled_frame

    x0, x1, z0, z1 = WIN
    xc, w = (x0 + x1) * 0.5, x1 - x0
    box(bm, xc, FY - NICHE + 0.02, z0, w - 0.02, 0.03, z1 - z0, r=0.004, mat=WARM)  # lit back
    for k, sz in enumerate((1.38, 1.80)):
        plank_top(bm, xc, FY - 0.26, sz, w - 0.12, 0.22, 0.032, mat=WOOD)
        for b in (-1.0, 1.0):  # shelf brackets
            rod(
                bm,
                (xc + b * 1.1, FY - NICHE + 0.04, sz - 0.12),
                (xc + b * 1.1, FY - 0.2, sz - 0.005),
                0.01,
                seg=6,
                mat=IRON,
            )
        for ti in range(6):
            tx = x0 + 0.27 + ti * 0.41
            mat = (BRICK, PLAS, GREEN)[(ti + k) % 3]
            lathe(
                bm,
                [
                    (0.004, 0.0),
                    (0.052, 0.0),
                    (0.056, 0.008),
                    (0.054, 0.15),
                    (0.058, 0.158),
                    (0.05, 0.166),
                    (0.004, 0.166),
                ],
                (tx, FY - 0.25, sz + 0.032),
                seg=14,
                mat=mat,
            )
            box(
                bm,
                tx + 0.16,
                FY - 0.26,
                sz + 0.032,
                0.14,
                0.11,
                0.15 - 0.03 * (ti % 2),
                r=0.008,
                mat=PLAS if ti % 2 == 0 else BRICK,
            )
    # three sliding panes in mitred frames (the right one slid in front, half open)
    prof = [(0.0, 0.0), (0.045, 0.0), (0.045, 0.035), (0.02, 0.05), (0.0, 0.05)]
    for px, pw, py in ((-1.61, 0.88, 0.02), (-0.75, 0.88, 0.02), (0.09, 0.88, 0.075)):
        add_profiled_frame(
            bm,
            (px - pw * 0.5, FY + py, z0),
            (1.0, 0.0, 0.0),
            (0.0, 0.0, 1.0),
            pw,
            z1 - z0,
            prof,
            mat_idx=GREEN,
        )
        box(
            bm, px, FY + py + 0.025, z0 + 0.04, pw - 0.08, 0.008, z1 - z0 - 0.08, r=0.002, mat=GLASS
        )
        box(bm, px, FY + py + 0.025, (z0 + z1) * 0.5, pw - 0.08, 0.03, 0.035, r=0.008, mat=GREEN)
    for z in (z0 - 0.03, z1):  # bottom and top tracks
        box(bm, xc, FY + 0.05, z, w + 0.04, 0.1, 0.03, r=0.006, mat=IRON)
    # counter ledge with a profiled edge, candy jars, a stationery box and a pan scale
    plank_top(bm, xc, FY + 0.2, z0 - 0.1, w + 0.08, 0.32, 0.07, mat=WOOD, corner=0.03)
    zc = z0 - 0.03
    for i, jx in enumerate((-1.68, -1.45, -1.22, -0.98)):
        lathe(
            bm,
            [(0.004, 0.0), (0.05, 0.0), (0.062, 0.02), (0.065, 0.16), (0.05, 0.19), (0.045, 0.2)],
            (jx, FY + 0.26, zc),
            seg=16,
            mat=GLASS,
        )
        lathe(
            bm,
            [(0.004, 0.0), (0.05, 0.0), (0.054, 0.012), (0.05, 0.03), (0.02, 0.038), (0.004, 0.04)],
            (jx, FY + 0.26, zc + 0.2),
            seg=14,
            mat=(BRICK, GREEN, PLAS, BRICK)[i],
        )
        for c in range(5):  # sweets inside
            a = c * 1.26 + i
            lathe(
                bm,
                [(0.004, 0.0), (0.014, 0.006), (0.004, 0.014)],
                (jx + 0.03 * math.cos(a), FY + 0.26 + 0.03 * math.sin(a), zc + 0.012 + 0.01 * c),
                seg=6,
                mat=(BRICK, GREEN, PLAS)[c % 3],
            )
    box(bm, -0.30, FY + 0.24, zc, 0.32, 0.20, 0.12, r=0.01, seg=2, mat=BRICK)
    lathe(
        bm,
        [
            (0.004, 0.0),
            (0.05, 0.0),
            (0.04, 0.08),
            (0.02, 0.1),
            (0.11, 0.11),
            (0.12, 0.125),
            (0.004, 0.13),
        ],
        (0.15, FY + 0.24, zc),
        seg=18,
        mat=IRON,
    )  # pan scale
    # string of snack packets under the window head
    rod(
        bm,
        (x0 + 0.05, FY + 0.24, z1 - 0.08),
        (x1 - 0.05, FY + 0.24, z1 - 0.08),
        0.005,
        seg=6,
        mat=IRON,
    )
    for si in range(7):
        sx = x0 + 0.33 + si * 0.32
        sag = 0.02 * math.sin(math.pi * (si + 0.5) / 7.0)
        cbox(
            bm,
            (sx, FY + 0.24, z1 - 0.21 - sag),
            (0.13, 0.03, 0.22),
            r=0.012,
            seg=2,
            mat=(BRICK, PLAS, GREEN)[si % 3],
            axes=rot_axes(0.0, 6.0 * (hash01(si) - 0.5), 0.0),
        )


def _door(bm) -> None:
    from blender_lib.craft_kit import add_profiled_frame

    x0, x1, z0, z1 = DOOR
    xc = (x0 + x1) * 0.5
    prof = [(0.0, 0.0), (0.07, 0.0), (0.07, 0.03), (0.04, 0.06), (0.0, 0.06)]
    add_profiled_frame(
        bm,
        (x0, FY - 0.02, z0),
        (1.0, 0.0, 0.0),
        (0.0, 0.0, 1.0),
        x1 - x0,
        z1 - z0,
        prof,
        mat_idx=WOOD,
    )
    box(bm, xc, FY - 0.045, z0, x1 - x0 - 0.14, 0.04, z1 - z0 - 0.07, r=0.006, mat=GREEN)
    bead = [(0.0, 0.0), (0.03, 0.0), (0.03, 0.012), (0.012, 0.022), (0.0, 0.022)]
    for z, h in ((0.36, 0.62), (1.2, 0.92)):  # lower raised panel, glazed upper panel
        add_profiled_frame(
            bm,
            (xc - 0.36, FY - 0.025, z),
            (1.0, 0.0, 0.0),
            (0.0, 0.0, 1.0),
            0.72,
            h,
            bead,
            mat_idx=GREEN,
        )
    box(bm, xc, FY - 0.03, 1.23, 0.66, 0.01, 0.86, r=0.002, mat=DARK)
    box(bm, xc, FY - 0.015, 1.23, 0.66, 0.008, 0.86, r=0.002, mat=GLASS)
    for gx in (-0.11, 0.11):  # glazing bars
        box(bm, xc + gx, FY - 0.012, 1.23, 0.025, 0.02, 0.86, r=0.006, mat=GREEN)
    box(bm, xc, FY - 0.012, 1.64, 0.66, 0.02, 0.025, r=0.006, mat=GREEN)
    lathe(
        bm,
        [
            (0.004, 0.0),
            (0.022, 0.0),
            (0.022, 0.008),
            (0.008, 0.02),
            (0.01, 0.05),
            (0.026, 0.07),
            (0.004, 0.085),
        ],
        (x0 + 0.16, FY - 0.025, 1.12),
        axis=(0.0, 1.0, 0.0),
        seg=12,
        mat=IRON,
    )
    for z in (0.5, 1.95):  # hinge knuckles
        rod(bm, (x1 - 0.08, FY - 0.01, z), (x1 - 0.08, FY - 0.01, z + 0.12), 0.012, seg=8, mat=IRON)


def _awning(bm) -> None:
    pitch = 12.0
    ax = rot_axes(pitch, 0.0, 0.0)
    cy, cz, depth = FY + 0.62, 2.58, 1.35
    cbox(bm, (0.0, cy, cz), (WX + 0.24, depth, 0.02), r=0.008, mat=IRON, axes=ax)
    s, c = math.sin(math.radians(pitch)), math.cos(math.radians(pitch))
    for ri in range(23):  # corrugation ribs on top of the sheet
        rx = -WX * 0.5 - 0.05 + ri * (WX + 0.1) / 22.0
        a = (rx, cy - depth * 0.5 * c, cz + 0.018 - depth * 0.5 * s)
        b = (rx, cy + depth * 0.5 * c, cz + 0.018 + depth * 0.5 * s)
        rod(bm, a, b, 0.014, seg=6, ease=0.004, mat=IRON)
    yf, zf = cy + depth * 0.5 * c, cz + depth * 0.5 * s
    sweep(bm, 0.03, 0.03, [(-WX * 0.5 - 0.13, yf, zf), (WX * 0.5 + 0.13, yf, zf)], mat=IRON)
    w = (WX + 0.16) / 16.0
    for vi in range(16):  # striped scalloped valance
        vx = -WX * 0.5 - 0.08 + (vi + 0.5) * w
        mat = GREEN if vi % 2 == 0 else PLAS
        cbox(bm, (vx, yf + 0.02, zf - 0.09), (w - 0.004, 0.012, 0.16), r=0.006, seg=2, mat=mat)
        lathe(
            bm,
            [(0.004, 0.0), (w * 0.45, 0.0), (w * 0.38, -0.03), (0.004, -0.045)],
            (vx, yf + 0.02, zf - 0.17),
            axis=(0.0, 1.0, 0.0),
            seg=8,
            mat=mat,
        )
    for bx in (-2.35, 0.0, 2.35):  # round posts with cast bases and caps, plus a tie rod
        lathe(
            bm,
            [
                (0.004, PLINTH),
                (0.06, PLINTH),
                (0.06, PLINTH + 0.03),
                (0.04, PLINTH + 0.06),
                (0.03, PLINTH + 0.1),
                (0.028, zf - 0.08),
                (0.04, zf - 0.05),
                (0.004, zf - 0.03),
            ],
            (bx, FY + 1.15, 0.0),
            seg=12,
            mat=IRON,
        )
        rod(bm, (bx, FY + 1.15, zf - 0.3), (bx, FY + 0.02, cz - 0.4), 0.012, seg=6, mat=IRON)
    # enamel porch lamp on a drop rod
    lx, ly = 0.65, FY + 0.55
    rod(bm, (lx, ly, 2.62), (lx, ly, 2.4), 0.008, seg=6, mat=IRON)
    lathe(
        bm,
        [
            (0.004, 0.0),
            (0.03, 0.0),
            (0.16, -0.07),
            (0.165, -0.085),
            (0.15, -0.085),
            (0.026, -0.015),
            (0.004, -0.015),
        ],
        (lx, ly, 2.4),
        seg=20,
        mat=GREEN,
    )
    lathe(
        bm,
        [(0.004, 0.0), (0.018, 0.0), (0.035, -0.04), (0.025, -0.07), (0.004, -0.075)],
        (lx, ly, 2.385),
        seg=12,
        mat=PLAS,
    )


def _roof(bm) -> None:
    pitch, half = 16.0, 2.45
    s, c = math.sin(math.radians(pitch)), math.cos(math.radians(pitch))
    for side in (-1.0, 1.0):
        ax = rot_axes(-side * pitch, 0.0, 0.0)
        cbox(bm, (0.0, side * 1.15, 3.36), (WX + 0.55, half, 0.08), r=0.01, mat=TILE, axes=ax)
        y_lo, z_lo = side * (1.15 + half * 0.5 * c), 3.36 - half * 0.5 * s
        y_hi, z_hi = side * (1.15 - half * 0.5 * c), 3.36 + half * 0.5 * s
        for ri in range(24):  # barrel over-tiles from eave to ridge, with end discs
            rx = -WX * 0.5 - 0.2 + ri * (WX + 0.4) / 23.0
            rod(
                bm,
                (rx, y_lo, z_lo + 0.05),
                (rx, y_hi, z_hi + 0.05),
                0.045,
                seg=8,
                ease=0.01,
                mat=TILE,
            )
            lathe(
                bm,
                [(0.004, 0.0), (0.05, 0.0), (0.05, 0.02), (0.004, 0.025)],
                (rx, y_lo, z_lo + 0.05),
                axis=(0.0, side, 0.0),
                seg=8,
                mat=TILE,
            )
        for r_i in range(11):  # rafter tails
            rx = -WX * 0.5 - 0.14 + r_i * (WX + 0.28) / 10.0
            cbox(bm, (rx, side * 2.25, 2.97), (0.055, 0.34, 0.075), r=0.01, mat=WOOD, axes=ax)
        sweep(
            bm,
            0.11,
            0.09,
            [(-WX * 0.5 - 0.27, side * 2.4, 2.9), (WX * 0.5 + 0.27, side * 2.4, 2.9)],
            r=0.04,
            mat=IRON,
        )  # gutter
    rod(
        bm,
        (-WX * 0.5 - 0.3, 0.0, 3.62),
        (WX * 0.5 + 0.3, 0.0, 3.62),
        0.1,
        seg=14,
        ease=0.02,
        mat=TILE,
    )
    for sx in (-1.0, 1.0):  # ridge-end finials
        lathe(
            bm,
            [(0.004, 0.0), (0.06, 0.0), (0.05, 0.05), (0.03, 0.09), (0.004, 0.1)],
            (sx * (WX * 0.5 + 0.28), 0.0, 3.62),
            seg=10,
            mat=TILE,
        )


def _pavement(bm) -> None:
    fx, fy = -1.65, FY + 0.55
    # ice-cream chest: rounded cabinet, kick band, coloured boxes, framed glass lid, castors
    box(bm, fx, fy, PLINTH, 1.08, 0.64, 0.72, r=0.04, seg=3, mat=PLAS)
    box(bm, fx, fy, PLINTH + 0.04, 1.1, 0.66, 0.06, r=0.02, seg=2, mat=IRON)
    for i, px in enumerate((-1.94, -1.66, -1.38)):
        box(bm, px, fy, PLINTH + 0.72, 0.22, 0.34, 0.03, r=0.008, mat=(BRICK, GREEN, PLAS)[i])
    rim = [
        (fx - 0.55, fy - 0.33, 0.93),
        (fx + 0.55, fy - 0.33, 0.93),
        (fx + 0.55, fy + 0.33, 0.93),
        (fx - 0.55, fy + 0.33, 0.93),
    ]
    sweep(bm, 0.03, 0.03, rim, closed=True, mat=IRON)
    box(bm, fx, fy, 0.94, 1.04, 0.62, 0.008, r=0.002, mat=GLASS)
    rod(bm, (fx, fy - 0.31, 0.955), (fx, fy + 0.31, 0.955), 0.012, seg=6, mat=IRON)
    # soda crates of turned bottles
    for cx, cy, cz, rz in (
        (0.45, 0.52, PLINTH, 0.0),
        (0.45, 0.50, PLINTH + 0.24, 8.0),
        (0.95, 0.48, PLINTH, -6.0),
    ):
        ax = rot_axes(0.0, 0.0, rz)
        cbox(bm, (cx, FY + cy, cz + 0.12), (0.44, 0.34, 0.24), r=0.012, seg=2, mat=GREEN, axes=ax)
        r = math.radians(rz)
        for hx in (-1.0, 1.0):  # raised hand grips on the crate ends
            gx, gy = hx * 0.225 * math.cos(r), hx * 0.225 * math.sin(r)
            cbox(
                bm,
                (cx + gx, FY + cy + gy, cz + 0.19),
                (0.012, 0.14, 0.04),
                r=0.005,
                mat=GREEN,
                axes=ax,
            )
        if cz > 0.3 or cx > 0.8:
            for bi_x in (-0.13, -0.045, 0.045, 0.13):
                for bi_y in (-0.08, 0.0, 0.08):
                    bx = cx + bi_x * math.cos(r) - bi_y * math.sin(r)
                    by = FY + cy + bi_x * math.sin(r) + bi_y * math.cos(r)
                    lathe(
                        bm,
                        [
                            (0.004, 0.0),
                            (0.028, 0.0),
                            (0.029, 0.11),
                            (0.014, 0.17),
                            (0.011, 0.21),
                            (0.013, 0.22),
                            (0.004, 0.222),
                        ],
                        (bx, by, cz + 0.02),
                        seg=10,
                        mat=GREEN,
                    )
    # two stools: profiled seat, splayed round legs, stretchers
    for sx in (-0.35, -0.95):
        sy = FY + 0.78
        plank_top(bm, sx, sy, 0.54, 0.32, 0.32, 0.032, mat=WOOD, corner=0.03)
        for lx in (-0.11, 0.11):
            for ly in (-0.11, 0.11):
                rod(
                    bm,
                    (sx + lx * 0.9, sy + ly * 0.9, 0.54),
                    (sx + lx * 1.15, sy + ly * 1.15, PLINTH),
                    0.017,
                    seg=8,
                    mat=WOOD,
                )
        for z in (0.28, 0.42):
            for ly in (-0.11, 0.11):
                rod(
                    bm,
                    (sx - 0.12, sy + ly * 1.05, z),
                    (sx + 0.12, sy + ly * 1.05, z),
                    0.01,
                    seg=6,
                    mat=WOOD,
                )
    # A-frame easel (the menu board itself is the child part)
    ex, ey = EASEL
    for sgn in (1.0, -1.0):
        ax = rot_axes(-sgn * 12.0, 0.0, 0.0)
        for fx2 in (-0.27, 0.27):
            cbox(
                bm, (ex + fx2, ey + sgn * 0.11, 0.56), (0.04, 0.03, 0.8), r=0.01, mat=WOOD, axes=ax
            )
        cbox(bm, (ex, ey + sgn * 0.17, 0.24), (0.56, 0.025, 0.05), r=0.01, mat=WOOD, axes=ax)
        cbox(bm, (ex, ey + sgn * 0.05, 0.92), (0.56, 0.025, 0.05), r=0.01, mat=WOOD, axes=ax)
    for sx in (-0.25, 0.25):  # spreader chains
        rod(bm, (ex + sx, ey - 0.15, 0.4), (ex + sx, ey + 0.15, 0.4), 0.004, seg=6, mat=IRON)
    screw(bm, (ex, ey, 0.96), (0.0, 0.0, 1.0), 0.008, mat=IRON)


def _sign_frame(bm) -> None:
    from blender_lib.craft_kit import add_profiled_frame

    prof = [(0.0, 0.0), (0.06, 0.0), (0.06, 0.04), (0.03, 0.07), (0.0, 0.07)]
    add_profiled_frame(
        bm,
        (-1.86, FY + 0.2, 2.68),
        (1.0, 0.0, 0.0),
        (0.0, 0.0, 1.0),
        3.72,
        0.94,
        prof,
        mat_idx=WOOD,
    )
    box(bm, 0.0, FY + 0.235, 2.7, 3.66, 0.05, 0.9, r=0.008, mat=WOOD)  # backing board
    for sx in (-1.5, 1.5):  # iron stays back to the frieze
        rod(bm, (sx, FY + 0.21, 3.0), (sx, FY - 0.02, 2.75), 0.012, seg=6, mat=IRON)


def _sign(bm) -> None:
    box(bm, 0.0, FY + 0.266, 2.74, 3.60, 0.012, 0.82, r=0.003)


def _menu(bm) -> None:
    ex, ey = EASEL
    cbox(bm, (ex, ey + 0.13, 0.6), (0.48, 0.006, 0.6), r=0.002, axes=rot_axes(-12.0, 0.0, 0.0))


PARTS = [
    Part(
        "",
        SLOTS,
        (_plinth, _walls, _counter, _door, _awning, _roof, _pavement, _sign_frame),
        uv_scale=0.6,
        sharp_deg=40.0,
    ),
    Part("Sign", ["SLOT_WOOD_DESK"], (_sign,), uv_scale=1.0, smooth=False),
    Part("Menu", ["SLOT_CHALKBOARD"], (_menu,), uv_scale=1.0, smooth=False),
]


def build():
    from scenes.vintage_old_school.assets._craft_prop import build_parts

    return build_parts(ASSET_ID, PARTS)


if __name__ == "__main__":
    run(ASSET_ID, PARTS, OUT_BLEND)
