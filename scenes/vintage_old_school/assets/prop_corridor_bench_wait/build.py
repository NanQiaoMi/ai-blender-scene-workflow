"""Standalone asset builder: prop_corridor_bench_wait (0.40 x 1.50 x 0.46 m), craft_kit.

Corridor waiting bench: three thumbnail-edged seat slats on two mortised A-frame trestles
(splayed legs, through-tenon apron with pegs), a long centre stretcher wedged through both
trestles, eased edges everywhere, and the odd steel washer under the stretcher wedges.
Long axis along Y, origin bottom-centre. Slot 0 = desk wood.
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
    plank_top,
    rot_axes,
    run,
    screw,
)

ASSET_ID = "prop_corridor_bench_wait"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"
SLOTS = ["SLOT_WOOD_DESK"]
WX, DY, HZ = 0.40, 1.50, 0.46
SEAT_T = 0.032
TRESTLE_Y = (-0.56, 0.56)
SPLAY = 6.0


def _seat(bm) -> None:
    for sx in (-0.126, 0.0, 0.126):
        plank_top(bm, sx, 0.0, HZ - SEAT_T, 0.116, DY, SEAT_T, corner=0.012)
    # battens screwed under the slats at each trestle
    for sy in TRESTLE_Y:
        box(bm, 0.0, sy, HZ - SEAT_T - 0.022, WX - 0.03, 0.05, 0.022, r=0.004)
        for sx in (-0.126, 0.0, 0.126):
            for dy in (-0.012, 0.012):
                screw(bm, (sx, sy + dy, HZ), (0.0, 0.0, 1.0), 0.0035)


def _trestles(bm) -> None:
    leg_h = HZ - SEAT_T - 0.022
    for sy in TRESTLE_Y:
        for side in (-1.0, 1.0):
            axes = rot_axes(ry=-side * SPLAY)
            cx = side * (0.14 + 0.5 * leg_h * 0.105)
            cbox(
                bm, (cx, sy, 0.012 + leg_h / 2.0), (0.046, 0.046, leg_h - 0.02), r=0.006, axes=axes
            )
            # foot pad
            box(bm, side * (0.14 + leg_h * 0.105), sy, 0.0, 0.07, 0.056, 0.014, r=0.004)
        # top apron and low rail, tenons proud of the legs with pegs
        box(bm, 0.0, sy, HZ - 0.105, WX - 0.02, 0.036, 0.06, r=0.005)
        box(bm, 0.0, sy, 0.13, WX + 0.02, 0.032, 0.044, r=0.005)
        for side in (-1.0, 1.0):
            screw(bm, (side * 0.16, sy - 0.017, HZ - 0.075), (0.0, -1.0, 0.0), 0.005)
            screw(bm, (side * 0.17, sy - 0.017, 0.152), (0.0, -1.0, 0.0), 0.005)


def _stretcher(bm) -> None:
    box(bm, 0.0, 0.0, 0.132, 0.036, 1.26, 0.046, r=0.006)
    for sy in TRESTLE_Y:
        for d in (-1.0, 1.0):
            # wedges driven through the stretcher tenon either side of the trestle
            cbox(
                bm,
                (0.0, sy + d * 0.034, 0.155),
                (0.012, 0.014, 0.07),
                r=0.002,
                axes=rot_axes(ry=8.0 * d),
            )


PARTS = [Part("", SLOTS, (_seat, _trestles, _stretcher), uv_scale=1.2)]


def build():
    from scenes.vintage_old_school.assets._craft_prop import build_parts

    return build_parts(ASSET_ID, PARTS)


if __name__ == "__main__":
    run(ASSET_ID, PARTS, OUT_BLEND)
