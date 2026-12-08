"""Standalone asset builder: yard_flagpole_and_flag (2.80 x 2.80 x 9.20 m), craft_kit.

Flag-raising platform in the main yard: a three-tier concrete plinth with nosed copings, four
corner bollards with caps and brass ball finials linked by sagging iron chains, a turned
concrete mast collar, a tapered steel mast on a gusseted base flange with a ferrule joint, a
halyard on a cleat with a coiled rope, the brass truck, sheave and ball finial at the top,
and the flag (child ``_Flag``) rippling off a hoist sleeve with two brass grommet clips.
Origin bottom-centre. Slots: 0 = concrete, 1 = iron, 2 = brass (``SLOT_METAL_IRON``
remapped), 3 = rope (plaster white); flag = curtain fabric.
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

ASSET_ID = "yard_flagpole_and_flag"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"
SLOTS = ["SLOT_CONCRETE_AGED", "SLOT_METAL_IRON", "SLOT_METAL_IRON", "SLOT_WALL_PLASTER"]
CONC, IRON, BRASS, ROPE = range(4)
TIERS = ((2.80, 0.0, 0.18), (2.25, 0.18, 0.18), (1.70, 0.36, 0.22))
BOL = 1.24
MAST_Z0, MAST_Z1 = 0.86, 9.05
FLAG_TOP, FLAG_H, FLAG_L, HOIST_X = 8.85, 1.10, 1.65, 0.062


def _plinth(bm) -> None:
    for w, z0, h in TIERS:
        box(bm, 0.0, 0.0, z0, w - 0.04, w - 0.04, h - 0.03, r=0.02, seg=3, mat=CONC)
        e = w * 0.5 - 0.01
        path = [
            (-e, -e, z0 + h - 0.02),
            (-e, e, z0 + h - 0.02),
            (e, e, z0 + h - 0.02),
            (e, -e, z0 + h - 0.02),
        ]
        sweep(bm, 0.05, 0.04, path, r=0.014, closed=True, mat=CONC, seg=3)  # nosed coping
    lathe(
        bm,
        [
            (0.27, 0.0),
            (0.27, 0.03),
            (0.24, 0.05),
            (0.22, 0.2),
            (0.2, 0.22),
            (0.13, 0.24),
            (0.13, 0.25),
        ],
        (0.0, 0.0, 0.58),
        seg=28,
        mat=CONC,
    )


def _bollards(bm) -> None:
    corners = ((-BOL, -BOL), (BOL, -BOL), (BOL, BOL), (-BOL, BOL))
    for bx, by in corners:
        box(bm, bx, by, 0.18, 0.18, 0.18, 0.65, r=0.02, seg=3, mat=CONC)
        box(bm, bx, by, 0.83, 0.22, 0.22, 0.05, r=0.014, seg=3, mat=CONC)
        lathe(
            bm,
            [
                (0.02, 0.0),
                (0.03, 0.008),
                (0.022, 0.018),
                (0.04, 0.04),
                (0.042, 0.062),
                (0.032, 0.09),
                (0.004, 0.1),
            ],
            (bx, by, 0.88),
            seg=16,
            mat=BRASS,
        )
        for k in range(2):  # chain eyes
            a = k * math.pi * 0.5
            ring(
                bm,
                0.022,
                0.008,
                (bx, by, 0.76),
                axis=(math.cos(a), math.sin(a), 0.0),
                seg=10,
                mat=IRON,
            )
    for i in range(4):
        (x0, y0), (x1, y1) = corners[i], corners[(i + 1) % 4]
        n = 16
        for s in range(n):
            t = (s + 0.5) / n
            px, py = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t
            pz = 0.76 - 0.14 * math.sin(t * math.pi)
            dx, dy = x1 - x0, y1 - y0
            ln = math.hypot(dx, dy)
            ax = (0.0, 0.0, 1.0) if s % 2 == 0 else (-dy / ln, dx / ln, 0.0)
            ring(bm, 0.04, 0.009, (px, py, pz), axis=ax, seg=10, mat=IRON)


def _mast(bm) -> None:
    lathe(
        bm,
        [(0.004, 0.0), (0.125, 0.0), (0.125, 0.03), (0.09, 0.045), (0.08, 0.07), (0.004, 0.072)],
        (0.0, 0.0, 0.82),
        seg=24,
        mat=IRON,
    )  # base flange
    for k in range(4):
        a = 45.0 + 90.0 * k
        ar = math.radians(a)
        cbox(
            bm,
            (0.085 * math.cos(ar), 0.085 * math.sin(ar), 0.93),
            (0.07, 0.01, 0.16),
            r=0.003,
            mat=IRON,
            axes=rot_axes(rz=a),
        )
    zj = MAST_Z0 + (MAST_Z1 - MAST_Z0) * 0.5
    prof = [
        (0.068, 0.0),
        (0.06, zj - MAST_Z0 - 0.06),
        (0.066, zj - MAST_Z0 - 0.05),
        (0.066, zj - MAST_Z0 + 0.05),
        (0.056, zj - MAST_Z0 + 0.06),
        (0.036, MAST_Z1 - MAST_Z0),
    ]
    lathe(bm, prof, (0.0, 0.0, MAST_Z0), seg=20, mat=IRON)


def _rigging(bm) -> None:
    rod(bm, (0.055, 0.0, 1.38), (0.045, 0.0, MAST_Z1 - 0.06), 0.006, seg=6, mat=ROPE)
    # cleat: base plate + two horns, rope coil hung below
    cbox(bm, (0.07, 0.0, 1.35), (0.014, 0.03, 0.12), r=0.004, mat=IRON)
    rod(bm, (0.08, 0.0, 1.3), (0.095, 0.0, 1.26), 0.007, seg=8, mat=IRON, ease=0.003)
    rod(bm, (0.08, 0.0, 1.4), (0.095, 0.0, 1.44), 0.007, seg=8, mat=IRON, ease=0.003)
    for k in range(5):
        ring(
            bm,
            0.045 - k * 0.002,
            0.009,
            (0.11, 0.0, 1.17 + k * 0.012),
            axis=(1.0, 0.0, 0.25),
            seg=16,
            mat=ROPE,
        )
    # truck, sheave and finial
    lathe(
        bm,
        [(0.044, 0.0), (0.054, 0.012), (0.054, 0.05), (0.044, 0.062), (0.02, 0.07)],
        (0.0, 0.0, MAST_Z1 - 0.06),
        seg=20,
        mat=BRASS,
    )
    ring(bm, 0.022, 0.012, (0.05, 0.0, MAST_Z1 - 0.03), axis=(0.0, 1.0, 0.0), seg=14, mat=BRASS)
    lathe(
        bm,
        [
            (0.012, 0.0),
            (0.02, 0.008),
            (0.05, 0.03),
            (0.075, 0.06),
            (0.08, 0.085),
            (0.07, 0.12),
            (0.04, 0.142),
            (0.004, 0.152),
        ],
        (0.0, 0.0, MAST_Z1 + 0.01),
        seg=24,
        mat=BRASS,
    )


def _hoist(bm) -> None:
    rod(
        bm,
        (HOIST_X - 0.004, 0.0, FLAG_TOP + 0.02),
        (HOIST_X - 0.004, 0.0, FLAG_TOP - FLAG_H),
        0.015,
        seg=10,
        mat=ROPE,
        ease=0.006,
    )
    for gz in (FLAG_TOP - 0.05, FLAG_TOP - FLAG_H + 0.05):
        ring(bm, 0.022, 0.008, (HOIST_X - 0.004, 0.0, gz), seg=12, mat=BRASS)


def _flag_y(u: float, v: float) -> float:
    return 0.14 * u**1.15 * math.sin(u * math.pi * 2.5 + v * 0.85) + 0.03 * u * math.cos(
        u * math.pi * 4.5 - v * 1.4
    )


def _flag(bm) -> None:
    from blender_lib.craft_kit import add_loft

    cols, rows, e = 28, 18, 0.0025
    rings = []
    for c in range(cols + 1):
        u = c / cols
        x = HOIST_X + 0.012 + u * FLAG_L
        front, back = [], []
        for r in range(rows + 1):
            v = r / rows
            z = FLAG_TOP - v * FLAG_H - 0.1 * u**1.4 - 0.02 * u * math.sin(v * math.pi)
            y = _flag_y(u, v)
            front.append((x, y + e, z))
            back.append((x, y - e, z))
        # rolled hems: the cloth turns over in 45 deg steps at the top and bottom edges
        zb, yb = front[-1][2], _flag_y(u, 1.0)
        zt, yt = front[0][2], _flag_y(u, 0.0)
        hem_b = [
            (x, yb + e * math.cos(a), zb - e * math.sin(a))
            for a in (math.pi * 0.25, math.pi * 0.5, math.pi * 0.75)
        ]
        hem_t = [
            (x, yt - e * math.cos(a), zt + e * math.sin(a))
            for a in (math.pi * 0.25, math.pi * 0.5, math.pi * 0.75)
        ]
        rings.append(front + hem_b + back[::-1] + hem_t)
    add_loft(bm, rings, cap=False)  # open ends: no raw 90 deg cap rims


PARTS = [
    Part("", SLOTS, (_plinth, _bollards, _mast, _rigging, _hoist), uv_scale=0.8, sharp_deg=45.0),
    Part("Flag", ["SLOT_FABRIC_CURTAIN"], (_flag,), uv_scale=1.0, sharp_deg=70.0),
]


def build():
    from scenes.vintage_old_school.assets._craft_prop import build_parts

    return build_parts(ASSET_ID, PARTS)


if __name__ == "__main__":
    run(ASSET_ID, PARTS, OUT_BLEND)
