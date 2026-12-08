"""Standalone asset builder: prop_corridor_coat_hooks (0.13 x 1.50 x 0.59 m), craft_kit.

Corridor coat rail on the -X wall with what hangs from it: a moulded oak rail with beaded
top/bottom trims and brass screws, eight cast-brass double-prong hooks, an olive canvas satchel
with strap, flap and buckle, a navy cotton jacket (collar, body folds, sleeve, buttons), a red
Young Pioneer scarf in two tails, and a straw sun hat with a red band hung by its brim.
The rail sits ``RAIL_Z`` above the origin so the lowest hanging hem rests on z = 0
(bottom-centre); the manifest transform carries the same offset.
Slots: 0 wood, 1 brass (iron), 2 canvas (fabric), 3 navy (dado), 4 red (brick), 5 straw (plaster).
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

ASSET_ID = "prop_corridor_coat_hooks"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"
SLOTS = [
    "SLOT_WOOD_DESK",
    "SLOT_METAL_IRON",
    "SLOT_FABRIC_CURTAIN",
    "SLOT_DADO_GREEN",
    "SLOT_BRICK_RED",
    "SLOT_WALL_PLASTER",
]
WOOD, BRASS, CANVAS, NAVY, RED, STRAW = range(6)
DY = 1.50
RAIL_Z = 0.43  # old rail bottom (z = 0) sat this far above the lowest hem
HOOK_Y = [-0.63 + i * 0.18 for i in range(8)]


def _rail(bm) -> None:
    z = RAIL_Z
    box(bm, 0.0, 0.0, z, 0.024, DY, 0.125, r=0.005)
    for zz in (z - 0.004, z + 0.113):
        sweep(
            bm,
            0.03,
            0.016,
            [(0.006, -DY * 0.5 + 0.01, zz + 0.008), (0.006, DY * 0.5 - 0.01, zz + 0.008)],
            r=0.007,
            up=(1, 0, 0),
            ease=0.006,
            seg=3,
        )
    for sy in (-0.68, -0.22, 0.22, 0.68):
        screw(bm, (0.012, sy, z + 0.062), (1, 0, 0), 0.0055, mat=BRASS)


def _hooks(bm) -> None:
    z = RAIL_Z
    for py in HOOK_Y:
        cbox(bm, (0.015, py, z + 0.062), (0.006, 0.026, 0.068), r=0.0025, mat=BRASS)
        sweep(
            bm,
            0.009,
            0.009,
            [
                (0.018, py, z + 0.07),
                (0.04, py, z + 0.086),
                (0.058, py, z + 0.104),
                (0.062, py, z + 0.118),
            ],
            r=0.0042,
            up=(0, 1, 0),
            mat=BRASS,
            ease=0.002,
        )
        lathe(
            bm,
            [(0.003, 0.0), (0.0065, 0.004), (0.006, 0.01), (0.002, 0.013)],
            (0.062, py, z + 0.118),
            seg=10,
            mat=BRASS,
        )
        sweep(
            bm,
            0.009,
            0.009,
            [
                (0.018, py, z + 0.05),
                (0.04, py, z + 0.04),
                (0.05, py, z + 0.05),
                (0.052, py, z + 0.06),
            ],
            r=0.0042,
            up=(0, 1, 0),
            mat=BRASS,
            ease=0.002,
        )


def _satchel(bm) -> None:
    y = HOOK_Y[1]
    z = RAIL_Z
    sweep(
        bm,
        0.024,
        0.005,
        [
            (0.05, y - 0.11, z - 0.13),
            (0.052, y - 0.05, z + 0.02),
            (0.054, y, z + 0.052),
            (0.052, y + 0.05, z + 0.02),
            (0.05, y + 0.11, z - 0.13),
        ],
        r=0.002,
        up=(1, 0, 0),
        mat=CANVAS,
    )
    ax = rot_axes(3.0, -5.0, 4.0)
    cbox(bm, (0.072, y, z - 0.23), (0.068, 0.25, 0.21), r=0.028, seg=3, mat=CANVAS, axes=ax)
    cbox(
        bm,
        (0.104, y, z - 0.19),
        (0.016, 0.244, 0.12),
        r=0.007,
        seg=3,
        mat=CANVAS,
        axes=rot_axes(3.0, -7.0, 4.0),
    )
    cbox(bm, (0.112, y, z - 0.25), (0.008, 0.032, 0.026), r=0.003, mat=BRASS, axes=ax)
    cbox(bm, (0.07, y - 0.13, z - 0.24), (0.05, 0.03, 0.12), r=0.012, mat=CANVAS, axes=ax)


def _jacket(bm) -> None:
    y = HOOK_Y[3]
    z = RAIL_Z
    cbox(bm, (0.054, y, z + 0.048), (0.036, 0.115, 0.06), r=0.016, seg=3, mat=NAVY)
    for dx, dyf, bw, bh, ry in (
        (0.058, -0.048, 0.054, 0.45, -3.5),
        (0.07, 0.002, 0.072, 0.48, -4.5),
        (0.058, 0.05, 0.052, 0.44, -2.5),
    ):
        cbox(
            bm,
            (dx, y + dyf, z - 0.19 - (0.48 - bh) * 0.5),
            (0.042, bw, bh),
            r=0.018,
            seg=3,
            mat=NAVY,
            axes=rot_axes(0.0, ry, 0.0),
        )
    sweep(
        bm,
        0.05,
        0.04,
        [(0.08, y + 0.074, z + 0.01), (0.088, y + 0.08, z - 0.15), (0.09, y + 0.07, z - 0.37)],
        r=0.018,
        up=(1, 0, 0),
        mat=NAVY,
        ease=0.008,
        seg=3,
    )
    for bz in (-0.06, -0.16, -0.26):
        lathe(
            bm,
            [(0.006, 0.0), (0.006, 0.002), (0.004, 0.004)],
            (0.094, y - 0.01, z + bz),
            axis=(1, 0, 0),
            seg=10,
            mat=BRASS,
        )


def _scarf(bm) -> None:
    y = HOOK_Y[5]
    z = RAIL_Z
    cbox(bm, (0.052, y, z + 0.045), (0.024, 0.055, 0.048), r=0.01, mat=RED)
    for dyf, tip_dz, w in ((-0.022, -0.27, 0.042), (0.02, -0.23, 0.036)):
        sweep(
            bm,
            w,
            0.009,
            [
                (0.054, y + dyf * 0.4, z + 0.03),
                (0.06, y + dyf, z - 0.05),
                (0.064, y + dyf * 1.1, z + tip_dz),
            ],
            r=0.004,
            up=(1, 0, 0),
            mat=RED,
            ease=0.003,
        )


def _hat(bm) -> None:
    y = HOOK_Y[6]
    z = RAIL_Z
    a = math.radians(82.0)
    axis = (math.sin(a), 0.14, math.cos(a))
    org = (0.06, y, z - 0.03)
    lathe(
        bm,
        [
            (0.004, 0.012),
            (0.165, 0.0),
            (0.16, -0.006),
            (0.112, 0.008),
            (0.096, 0.026),
            (0.092, 0.095),
            (0.064, 0.112),
            (0.004, 0.116),
        ],
        org,
        axis=axis,
        seg=28,
        mat=STRAW,
    )
    lathe(
        bm,
        [(0.093, 0.028), (0.098, 0.03), (0.098, 0.044), (0.093, 0.046)],
        org,
        axis=axis,
        seg=28,
        mat=RED,
    )


def _umbrella(bm) -> None:
    """Furled child's umbrella hanging by its crook on the first hook."""
    y = HOOK_Y[0]
    z = RAIL_Z
    hx = 0.066
    crook = []
    for k in range(9):
        a = math.pi * k / 8.0
        crook.append(
            (
                hx + 0.022 * math.sin(a) * 0.3,
                y + 0.028 * math.cos(a) - 0.028,
                z + 0.11 + 0.028 * math.sin(a),
            )
        )
    crook.append((hx, y - 0.056, z + 0.06))
    sweep(bm, 0.014, 0.014, crook, r=0.006, up=(1, 0, 0), mat=WOOD, ease=0.003, seg=3)
    top = (hx, y - 0.056, z + 0.06)
    rod(bm, top, (hx, y - 0.056, z - 0.05), 0.006, seg=10, mat=BRASS)
    prof = [
        (0.006, 0.0),
        (0.012, 0.01),
        (0.03, 0.05),
        (0.042, 0.1),
        (0.046, 0.16),
        (0.044, 0.22),
        (0.036, 0.28),
        (0.026, 0.33),
        (0.015, 0.37),
        (0.007, 0.395),
        (0.004, 0.4),
    ]
    lathe(bm, [(r, -zz * 0.85) for r, zz in prof], (hx, y - 0.056, z - 0.035), seg=40, mat=CANVAS)
    lathe(
        bm,
        [(0.004, 0.0), (0.005, -0.01), (0.003, -0.03), (0.0015, -0.04)],
        (hx, y - 0.056, z - 0.375),
        seg=10,
        mat=BRASS,
    )  # ferrule
    ring(bm, 0.044, 0.007, (hx, y - 0.056, z - 0.19), seg=32, tseg=2, mat=NAVY)  # tie strap
    lathe(
        bm,
        [(0.004, 0.0), (0.008, 0.002), (0.006, 0.006), (0.003, 0.008)],
        (hx + 0.046, y - 0.056, z - 0.19),
        axis=(1, 0, 0),
        seg=10,
        mat=BRASS,
    )  # snap


PARTS = [
    Part(
        "",
        SLOTS,
        (_rail, _hooks, _satchel, _jacket, _scarf, _hat, _umbrella),
        uv_scale=2.2,
        sharp_deg=35.0,
    )
]


def build():
    from scenes.vintage_old_school.assets._craft_prop import build_parts

    return build_parts(ASSET_ID, PARTS)


if __name__ == "__main__":
    run(ASSET_ID, PARTS, OUT_BLEND)
