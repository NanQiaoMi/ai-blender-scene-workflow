"""Standalone asset builder: prop_street_bulletin_signpost, craft_kit (P6c-4).

1980s county-town street civic fixtures, facing -Y:
1) a red-brick neighbourhood propaganda bulletin board (街道宣传栏): a concrete plinth, two
   coursed brick piers with concrete caps, a brick apron wall under a concrete sill, a moulded
   timber frame with a notice ledge, and a double-pitched clay-tile rain cap with rafter tails,
   barrel tiles and a ridge (child ``_Board`` -> ``street_bulletin_decal.png``);
2) a tall steel street-nameplate pole on a cast concrete footing, with collars, a finial and a
   sign backing bracket (child ``_Sign`` -> ``street_sign_decal.png``);
3) a ribbed cast-iron manhole cover sitting flush on the pavement in front of the pole.

Slots (lookdev assigns by index): 0 brick, 1 concrete, 2 timber, 3 roof tile, 4 iron.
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
)

ASSET_ID = "prop_street_bulletin_signpost"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"
SLOTS = [
    "SLOT_BRICK_RED",
    "SLOT_CONCRETE_AGED",
    "SLOT_WOOD_DESK",
    "SLOT_ROOF_TILE",
    "SLOT_METAL_IRON",
]
BRICK, CONC, WOOD, TILE, IRON = range(5)

BX = -0.45  # bulletin board centre (x)
PX = 1.25  # nameplate pole (x)
PITCH = 22.0


def _board(bm) -> None:
    box(bm, BX, 0.0, 0.0, 2.28, 0.42, 0.14, r=0.01, seg=2, mat=CONC)
    for sx in (-0.98, 0.98):
        for k in range(17):  # coursed brick piers, alternating stretchers
            z = 0.14 + k * 0.12
            box(
                bm,
                BX + sx,
                0.0,
                z,
                0.28 - (k % 2) * 0.01,
                0.27 + (k % 2) * 0.01,
                0.112,
                r=0.006,
                mat=BRICK,
            )
        box(bm, BX + sx, 0.0, 2.18, 0.34, 0.34, 0.06, r=0.008, seg=2, mat=CONC)
        lathe(
            bm,
            [(0.004, 0.0), (0.05, 0.0), (0.04, 0.03), (0.004, 0.04)],
            (BX + sx, 0.0, 2.24),
            seg=8,
            mat=CONC,
        )
    for k in range(6):  # apron wall courses
        box(bm, BX, 0.0, 0.14 + k * 0.113, 1.7 - (k % 2) * 0.02, 0.22, 0.105, r=0.005, mat=BRICK)
    box(bm, BX, 0.0, 0.82, 1.84, 0.3, 0.07, r=0.01, seg=2, mat=CONC)
    box(bm, BX, -0.13, 0.89, 1.74, 0.06, 0.035, r=0.006, mat=WOOD)  # notice ledge
    # moulded timber frame around the board (z 0.90 .. 2.08)
    box(bm, BX, 0.0, 0.9, 1.64, 0.08, 1.18, r=0.004, mat=WOOD)
    for z in (0.9, 2.02):
        box(bm, BX, -0.03, z, 1.72, 0.06, 0.06, r=0.01, seg=2, mat=WOOD)
    for s in (-1.0, 1.0):
        box(bm, BX + s * 0.83, -0.03, 0.9, 0.06, 0.06, 1.18, r=0.01, seg=2, mat=WOOD)
    for k in range(4):  # board hanging screws
        x = BX - 0.6 + k * 0.4
        rod(bm, (x, -0.06, 2.05), (x, -0.075, 2.05), 0.008, seg=6, mat=IRON)


def _roof(bm) -> None:
    rp = math.radians(PITCH)
    for side in (-1.0, 1.0):
        ax = rot_axes(-side * PITCH, 0.0, 0.0)
        cbox(bm, (BX, side * 0.26, 2.42), (2.58, 0.56, 0.035), r=0.004, mat=WOOD, axes=ax)
        for ti in range(17):  # barrel tiles running down the slope
            tx = BX - 1.22 + ti * 0.1525
            a = (tx, side * 0.02, 2.55)
            b = (tx, side * 0.56, 2.55 - 0.54 * math.tan(rp))
            rod(bm, a, b, 0.032, seg=8, mat=TILE)
            lathe(
                bm,
                [(0.004, 0.0), (0.036, 0.0), (0.036, 0.012), (0.004, 0.014)],
                b,
                axis=(0.0, side * math.cos(rp), -math.sin(rp)),
                seg=8,
                mat=TILE,
            )
        for ri in range(6):  # rafter tails
            rx = BX - 1.2 + ri * 0.48
            cbox(bm, (rx, side * 0.5, 2.31), (0.05, 0.2, 0.045), r=0.006, mat=WOOD, axes=ax)
    rod(bm, (BX - 1.3, 0.0, 2.57), (BX + 1.3, 0.0, 2.57), 0.05, seg=10, mat=TILE)
    for s in (-1.0, 1.0):
        lathe(
            bm,
            [(0.004, 0.0), (0.06, 0.0), (0.07, 0.06), (0.03, 0.12), (0.004, 0.14)],
            (BX + s * 1.3, 0.0, 2.55),
            seg=10,
            mat=TILE,
        )


def _pole(bm) -> None:
    lathe(
        bm,
        [(0.004, 0.0), (0.16, 0.0), (0.15, 0.03), (0.12, 0.22), (0.1, 0.25), (0.004, 0.25)],
        (PX, 0.0, 0.0),
        seg=16,
        mat=CONC,
    )
    lathe(
        bm,
        [(0.004, 0.24), (0.034, 0.24), (0.03, 2.82), (0.004, 2.82)],
        (PX, 0.0, 0.0),
        seg=12,
        mat=IRON,
    )
    lathe(
        bm,
        [(0.004, 0.0), (0.024, 0.0), (0.03, 0.02), (0.048, 0.06), (0.03, 0.1), (0.004, 0.13)],
        (PX, 0.0, 2.82),
        seg=12,
        mat=IRON,
    )
    for cz in (2.33, 2.72):
        ring(bm, 0.036, 0.012, (PX, 0.0, cz), seg=12, tseg=1, mat=IRON)
        rod(bm, (PX, 0.0, cz), (PX, -0.03, cz), 0.008, seg=6, mat=IRON)
    box(bm, PX, -0.004, 2.34, 0.88, 0.04, 0.4, r=0.006, seg=2, mat=IRON)


def _manhole(bm) -> None:
    mx, my = 0.97, -0.42
    lathe(
        bm,
        [(0.004, 0.0), (0.34, 0.0), (0.34, 0.014), (0.3, 0.016), (0.004, 0.016)],
        (mx, my, 0.0),
        seg=28,
        mat=CONC,
    )
    lathe(
        bm,
        [(0.004, 0.0), (0.29, 0.0), (0.29, 0.016), (0.004, 0.02)],
        (mx, my, 0.0),
        seg=28,
        mat=IRON,
    )
    for r in (0.12, 0.22):
        ring(bm, r, 0.006, (mx, my, 0.02), seg=24, tseg=1, mat=IRON)
    for k in range(8):
        a = math.pi * k / 4.0
        rod(
            bm,
            (mx, my, 0.02),
            (mx + 0.27 * math.cos(a), my + 0.27 * math.sin(a), 0.02),
            0.006,
            seg=4,
            mat=IRON,
        )
    for s in (-1.0, 1.0):  # lifting keyholes
        box(bm, mx + s * 0.18, my, 0.02, 0.04, 0.014, 0.004, r=0.002, mat=CONC)


def _board_panel(bm) -> None:
    box(bm, BX, -0.056, 0.96, 1.58, 0.02, 1.04)


def _sign(bm) -> None:
    box(bm, PX, -0.032, 2.37, 0.82, 0.016, 0.34)


PARTS = [
    Part("", SLOTS, (_board, _roof, _pole, _manhole), uv_scale=0.8, sharp_deg=40.0),
    Part("Board", ["SLOT_CHALKBOARD"], (_board_panel,), uv_scale=1.0, smooth=False),
    Part("Sign", ["SLOT_WALL_PLASTER"], (_sign,), uv_scale=1.0, smooth=False),
]


def build():
    from scenes.vintage_old_school.assets._craft_prop import build_parts

    return build_parts(ASSET_ID, PARTS)


if __name__ == "__main__":
    run(ASSET_ID, PARTS, OUT_BLEND)
