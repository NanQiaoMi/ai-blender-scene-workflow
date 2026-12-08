"""Standalone asset builder: yard_notice_kiosk (2.40 x 0.55 x 2.35 m), craft_kit.

Double-sided school notice kiosk: stepped concrete footings, chamfered timber posts with knee
braces, a timber display cabinet with glazed doors on both faces (stiles, rails, glazing beads,
brass knobs, hinges and a lock plate), a little gabled roof of barrel clay tiles over a timber
underlay with bargeboards and a ridge roll. The pinned-notice boards are the child parts
``_Board`` (-Y) and ``_BoardBack`` (+Y) that carry the decals. Origin bottom-centre.
Slots: 0 = desk wood, 1 = clear glass, 2 = concrete, 3 = clay roof tile, 4 = brass.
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
    rod,
    rot_axes,
    run,
    sweep,
)

ASSET_ID = "yard_notice_kiosk"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"
SLOTS = [
    "SLOT_WOOD_DESK",
    "SLOT_GLASS_CLEAR",
    "SLOT_CONCRETE_AGED",
    "SLOT_ROOF_TILE",
    "SLOT_METAL_IRON",
]
WOOD, GLASS, CONC, TILE, BRASS = range(5)
WX = 2.40
POSTS = (-1.02, 1.02)
CAB_Z0, CAB_H, CAB_W = 0.85, 1.12, 1.96
PITCH = 24.0
ROOF_W = WX + 0.06
RIDGE_Z = 2.29


def _posts(bm) -> None:
    for sx in POSTS:
        box(bm, sx, 0.0, 0.0, 0.22, 0.22, 0.14, r=0.012, mat=CONC)
        box(bm, sx, 0.0, 0.14, 0.16, 0.16, 0.24, r=0.012, mat=CONC)
        box(bm, sx, 0.0, 0.38, 0.11, 0.11, 1.74, r=0.012, seg=2)
        for sy in (-1.0, 1.0):
            cbox(
                bm, (sx, sy * 0.15, 1.99), (0.05, 0.3, 0.05), r=0.008, axes=rot_axes(rx=-45.0 * sy)
            )
        lathe(
            bm,
            [(0.004, 0.0), (0.05, 0.0), (0.05, 0.012), (0.035, 0.02)],
            (sx, 0.0, 0.38),
            seg=12,
            mat=BRASS,
        )  # post shoe collar


def _cabinet(bm) -> None:
    box(bm, 0.0, 0.0, CAB_Z0, CAB_W, 0.11, CAB_H, r=0.01)
    box(bm, 0.0, 0.0, CAB_Z0 + CAB_H, CAB_W + 0.06, 0.15, 0.03, r=0.01)  # cap
    box(bm, 0.0, 0.0, CAB_Z0 - 0.03, CAB_W + 0.04, 0.14, 0.03, r=0.01)  # sill
    for fs in (-1.0, 1.0):
        fy = fs * 0.072
        box(bm, 0.0, fy, CAB_Z0 + 0.01, 1.88, 0.034, 0.055, r=0.008)
        box(bm, 0.0, fy, CAB_Z0 + CAB_H - 0.065, 1.88, 0.034, 0.055, r=0.008)
        for mx in (-0.915, 0.0, 0.915):
            box(bm, mx, fy, CAB_Z0 + 0.01, 0.05, 0.034, CAB_H - 0.02, r=0.008)
        # glazing beads round each door light
        for cx in (-0.4575, 0.4575):
            x0, x1 = cx - 0.43, cx + 0.43
            z0, z1 = CAB_Z0 + 0.068, CAB_Z0 + CAB_H - 0.068
            y = fs * 0.09
            sweep(
                bm,
                0.012,
                0.01,
                [(x0, y, z0), (x0, y, z1), (x1, y, z1), (x1, y, z0)],
                r=0.004,
                up=(0.0, fs, 0.0),
                closed=True,
            )
            box(bm, cx, fy, z0, 0.86, 0.006, z1 - z0, r=0.001, mat=GLASS)
            for hz in (CAB_Z0 + 0.2, CAB_Z0 + CAB_H - 0.2):  # hinges at the outer stiles
                hx = cx + (0.44 if cx > 0 else -0.44)
                lathe(
                    bm,
                    [(0.006, 0.0), (0.007, 0.004), (0.007, 0.06), (0.005, 0.064)],
                    (hx, fs * 0.092, hz - 0.03),
                    seg=8,
                    mat=BRASS,
                )
        for kx in (-0.06, 0.06):
            lathe(
                bm,
                [
                    (0.004, 0.0),
                    (0.008, 0.002),
                    (0.006, 0.012),
                    (0.016, 0.022),
                    (0.012, 0.03),
                    (0.003, 0.032),
                ],
                (kx, fs * 0.089, CAB_Z0 + 0.53),
                axis=(0.0, fs, 0.0),
                seg=12,
                mat=BRASS,
            )
        cbox(bm, (0.0, fs * 0.09, CAB_Z0 + 0.6), (0.04, 0.004, 0.07), r=0.002, mat=BRASS)


def _down(side: float):
    a = math.radians(PITCH)
    return (0.0, side * math.cos(a), -math.sin(a)), (0.0, side * math.sin(a), math.cos(a))


def _roof(bm) -> None:
    run_len = 0.56
    for side in (-1.0, 1.0):
        d, n = _down(side)
        c = (0.0, d[1] * run_len * 0.5, RIDGE_Z + d[2] * run_len * 0.5 - 0.03)
        cbox(bm, c, (ROOF_W, run_len, 0.03), r=0.008, axes=rot_axes(rx=-PITCH * side))
        cols = 15
        for k in range(cols):
            x = -ROOF_W * 0.5 + 0.06 + k * (ROOF_W - 0.12) / (cols - 1)
            for r_i in range(3):  # three overlapping courses of barrel tiles
                t0, t1 = r_i * 0.18, r_i * 0.18 + 0.21
                a = (x, d[1] * t0 + n[1] * 0.012, RIDGE_Z + d[2] * t0 - 0.015 + n[2] * 0.012)
                b = (x, d[1] * t1 + n[1] * 0.012, RIDGE_Z + d[2] * t1 - 0.015 + n[2] * 0.012)
                rod(bm, a, b, 0.024, r1=0.028, seg=10, mat=TILE, ease=0.004)
        # bargeboards on both gables
        for sx in (-1.0, 1.0):
            e = (sx * (ROOF_W * 0.5 + 0.01), d[1] * run_len, RIDGE_Z + d[2] * run_len - 0.05)
            sweep(
                bm,
                0.025,
                0.09,
                [(sx * (ROOF_W * 0.5 + 0.01), 0.0, RIDGE_Z - 0.04), e],
                r=0.008,
                up=(sx, 0.0, 0.0),
                ease=0.004,
            )
    rod(
        bm,
        (-ROOF_W * 0.5 - 0.02, 0.0, RIDGE_Z + 0.01),
        (ROOF_W * 0.5 + 0.02, 0.0, RIDGE_Z + 0.01),
        0.045,
        seg=14,
        mat=TILE,
        ease=0.012,
    )
    for sx in (-1.0, 1.0):
        lathe(
            bm,
            [(0.004, 0.0), (0.05, 0.0), (0.054, 0.012), (0.03, 0.026), (0.004, 0.032)],
            (sx * (ROOF_W * 0.5 + 0.02), 0.0, RIDGE_Z + 0.01),
            axis=(sx, 0.0, 0.0),
            seg=14,
            mat=TILE,
        )  # ridge end caps


def _board(bm, fs: float) -> None:
    box(bm, 0.0, fs * 0.056, 0.92, 1.76, 0.010, 0.98, r=0.002)


PARTS = [
    Part("", SLOTS, (_posts, _cabinet, _roof), uv_scale=1.0),
    Part("Board", ["SLOT_CHALKBOARD"], (lambda bm: _board(bm, -1.0),), smooth=False),
    Part("BoardBack", ["SLOT_CHALKBOARD"], (lambda bm: _board(bm, 1.0),), smooth=False),
]


def build():
    from scenes.vintage_old_school.assets._craft_prop import build_parts

    return build_parts(ASSET_ID, PARTS)


if __name__ == "__main__":
    run(ASSET_ID, PARTS, OUT_BLEND)
