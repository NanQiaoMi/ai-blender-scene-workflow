"""Standalone asset builder: yard_wooden_bench (1.65 x 0.58 x 0.84 m), craft_kit.

Park bench for the yard (front toward -Y): two cast-iron end frames with a swept front leg, a
raked back leg rising into the back support, a dipped seat bearer and a scrolled armrest, a
centre bearer with tie rods, four thumbnail-edged seat slats and three raked back slats on
brass carriage bolts. Origin bottom-centre.
Slots: 0 = desk wood, 1 = iron, 2 = brass (``SLOT_CONCRETE_AGED`` remapped).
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
    cbox,
    lathe,
    plank_top,
    rod,
    rot_axes,
    run,
    screw,
    sweep,
)

ASSET_ID = "yard_wooden_bench"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"
SLOTS = ["SLOT_WOOD_DESK", "SLOT_METAL_IRON", "SLOT_CONCRETE_AGED"]
WOOD, IRON, BRASS = range(3)
WX = 1.65
FRAMES = (-0.68, 0.68)
SEAT_Z = 0.434
SEAT_Y = (-0.195, -0.100, -0.005, 0.090)
BACK = ((0.54, 0.195), (0.645, 0.212), (0.75, 0.230))
X_AX = (1.0, 0.0, 0.0)


def _end_frame(bm, sx: float) -> None:
    sweep(
        bm,
        0.05,
        0.042,
        [(sx, -0.24, 0.008), (sx, -0.225, 0.2), (sx, -0.22, 0.575)],
        r=0.012,
        up=X_AX,
        mat=IRON,
        ease=0.004,
        seg=3,
    )  # front leg
    sweep(
        bm,
        0.055,
        0.042,
        [(sx, 0.25, 0.008), (sx, 0.2, 0.25), (sx, 0.19, 0.42), (sx, 0.215, 0.6), (sx, 0.245, 0.8)],
        r=0.012,
        up=X_AX,
        mat=IRON,
        ease=0.004,
        seg=3,
    )  # back leg + back support
    sweep(
        bm,
        0.044,
        0.042,
        [(sx, -0.255, 0.41), (sx, -0.1, 0.395), (sx, 0.1, 0.4), (sx, 0.2, 0.41)],
        r=0.012,
        up=X_AX,
        mat=IRON,
        ease=0.004,
        seg=3,
    )  # dipped seat bearer
    arm = [(sx, 0.21, 0.6), (sx, 0.0, 0.6), (sx, -0.2, 0.595)]
    for k in range(1, 8):  # front C-scroll volute
        a = math.radians(90.0 - k * 40.0)
        arm.append((sx, -0.2 - 0.035 * math.cos(a), 0.56 + 0.035 * math.sin(a)))
    sweep(bm, 0.034, 0.046, arm, r=0.011, up=X_AX, mat=IRON, ease=0.004, seg=3)
    for fy in (-0.24, 0.25):
        lathe(
            bm,
            [(0.004, 0.0), (0.04, 0.0), (0.042, 0.006), (0.03, 0.016), (0.02, 0.02)],
            (sx, fy, 0.0),
            seg=14,
            mat=IRON,
        )  # cast feet


def _frames(bm) -> None:
    for sx in FRAMES:
        _end_frame(bm, sx)
    sweep(
        bm,
        0.036,
        0.024,
        [(0.0, -0.23, 0.405), (0.0, 0.0, 0.395), (0.0, 0.19, 0.405)],
        r=0.008,
        up=X_AX,
        mat=IRON,
        ease=0.004,
    )  # centre bearer
    for sx in FRAMES:
        rod(bm, (sx, -0.02, 0.18), (0.0, -0.02, 0.39), 0.009, seg=8, mat=IRON, ease=0.003)
    rod(bm, (FRAMES[0], 0.0, 0.18), (FRAMES[1], 0.0, 0.18), 0.009, seg=8, mat=IRON)


def _slats(bm) -> None:
    for sy in SEAT_Y:
        plank_top(bm, 0.0, sy, SEAT_Z, WX, 0.076, 0.026, corner=0.012)
        for bx in (*FRAMES, 0.0):
            screw(bm, (bx, sy, SEAT_Z + 0.026), (0.0, 0.0, 1.0), 0.0065, mat=BRASS)
    axes = rot_axes(rx=-9.0)
    n = axes[1]
    for bz, by in BACK:
        c = (0.0, by, bz + 0.041)
        cbox(bm, c, (WX, 0.024, 0.082), r=0.008, seg=2, axes=axes)
        for bx in FRAMES:
            screw(
                bm,
                (bx, by - 0.012 * n[1], bz + 0.041 - 0.012 * n[2]),
                tuple(-v for v in n),
                0.0065,
                mat=BRASS,
            )


PARTS = [Part("", SLOTS, (_frames, _slats), uv_scale=1.2, sharp_deg=35.0)]


def build():
    from scenes.vintage_old_school.assets._craft_prop import build_parts

    return build_parts(ASSET_ID, PARTS)


if __name__ == "__main__":
    run(ASSET_ID, PARTS, OUT_BLEND)
