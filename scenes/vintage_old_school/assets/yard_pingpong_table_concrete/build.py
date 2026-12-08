"""Standalone asset builder: yard_pingpong_table_concrete (1.52 x 2.74 x 0.76 m), craft_kit.

School-yard concrete ping-pong table: two brick pedestal walls laid in stretcher bond on a
concrete footing with a mortar coping, a precast top slab with a thumbnail edge and painted
court lines, a concrete net wall with a white top tape, iron end clamps, two wooden paddles
and a ball resting on the top. Origin bottom-centre.
Slots: 0 = concrete, 1 = red brick, 2 = white paint, 3 = iron, 4 = desk wood.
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
    plank_top,
    rod,
    rot_axes,
    run,
    screw,
)

ASSET_ID = "yard_pingpong_table_concrete"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"
SLOTS = [
    "SLOT_CONCRETE_AGED",
    "SLOT_BRICK_RED",
    "SLOT_WALL_PLASTER",
    "SLOT_METAL_IRON",
    "SLOT_WOOD_DESK",
]
CONC, BRICK, PAINT, IRON, WOOD = range(5)
WX, DY, HZ = 1.52, 2.74, 0.76
TOP_T = 0.075
PIER_W, PIER_T = 1.05, 0.24
FOOT_H = 0.05
PIER_H = HZ - TOP_T - FOOT_H - 0.02


def _piers(bm) -> None:
    from blender_lib.craft_kit import brick_course_layout

    for sy in (-0.82, 0.82):
        box(bm, 0.0, sy, 0.0, PIER_W + 0.08, PIER_T + 0.08, FOOT_H, r=0.012, seg=2, mat=CONC)
        box(bm, 0.0, sy, FOOT_H, PIER_W - 0.02, PIER_T - 0.02, PIER_H, r=0.004, seg=1, mat=CONC)
        for face in (-1.0, 1.0):
            y = sy + face * (PIER_T * 0.5 - 0.025)
            for u0, u1, z0, z1, _k in brick_course_layout(PIER_W, PIER_H, bond="stretcher"):
                cbox(
                    bm,
                    (-PIER_W * 0.5 + (u0 + u1) * 0.5, y, FOOT_H + (z0 + z1) * 0.5),
                    (u1 - u0, 0.05, z1 - z0),
                    r=0.004,
                    seg=1,
                    mat=BRICK,
                )
        for fx in (-1.0, 1.0):
            x = fx * (PIER_W * 0.5 - 0.025)
            for u0, u1, z0, z1, _k in brick_course_layout(
                PIER_T - 0.1, PIER_H, bond="stretcher", brick_len=0.1025
            ):
                cbox(
                    bm,
                    (x, sy - (PIER_T - 0.1) * 0.5 + (u0 + u1) * 0.5, FOOT_H + (z0 + z1) * 0.5),
                    (0.05, u1 - u0, z1 - z0),
                    r=0.004,
                    seg=1,
                    mat=BRICK,
                )
        box(bm, 0.0, sy, FOOT_H + PIER_H, PIER_W + 0.02, PIER_T + 0.02, 0.02, r=0.006, mat=CONC)


def _top(bm) -> None:
    plank_top(bm, 0.0, 0.0, HZ - TOP_T, WX, DY, TOP_T, mat=CONC, corner=0.03)
    z = HZ
    for sx in (-1.0, 1.0):
        box(
            bm,
            sx * (WX * 0.5 - 0.03),
            0.0,
            z - 0.001,
            0.025,
            DY - 0.06,
            0.004,
            r=0.0015,
            seg=1,
            mat=PAINT,
        )
    for sy in (-1.0, 1.0):
        box(
            bm,
            0.0,
            sy * (DY * 0.5 - 0.03),
            z - 0.001,
            WX - 0.06,
            0.025,
            0.004,
            r=0.0015,
            seg=1,
            mat=PAINT,
        )
    box(bm, 0.0, 0.0, z - 0.001, 0.015, DY - 0.08, 0.004, r=0.0015, seg=1, mat=PAINT)


def _net(bm) -> None:
    box(bm, 0.0, 0.0, HZ, WX + 0.04, 0.03, 0.135, r=0.008, seg=2, mat=CONC)
    box(bm, 0.0, 0.0, HZ + 0.135, WX + 0.06, 0.036, 0.022, r=0.008, seg=2, mat=PAINT)
    for sx in (-1.0, 1.0):
        x = sx * (WX * 0.5 + 0.045)
        box(bm, x, 0.0, HZ - 0.06, 0.03, 0.05, 0.23, r=0.006)
        for z in (HZ - 0.03, HZ + 0.08):
            rod(bm, (x - 0.02, 0.0, z), (x + 0.02, 0.0, z), 0.007, seg=8)
            screw(bm, (x + sx * 0.02, 0.0, z), (sx, 0.0, 0.0), 0.007)


def _paddle(bm, px: float, py: float, yaw: float) -> None:
    c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    lathe(
        bm,
        [
            (0.004, 0.0),
            (0.074, 0.0),
            (0.078, 0.004),
            (0.078, 0.008),
            (0.074, 0.012),
            (0.004, 0.012),
        ],
        (px, py, HZ),
        seg=24,
        mat=WOOD,
    )
    hx, hy = px + c * 0.13, py + s * 0.13
    cbox(bm, (hx, hy, HZ + 0.01), (0.1, 0.028, 0.02), r=0.009, axes=rot_axes(rz=yaw), mat=WOOD)


def _extras(bm) -> None:
    _paddle(bm, -0.26, -0.78, 28.0)
    _paddle(bm, 0.32, 0.85, -140.0)
    prof = [(0.003, 0.0)] + [
        (0.02 * math.sin(math.pi * k / 8.0), 0.02 - 0.02 * math.cos(math.pi * k / 8.0))
        for k in range(1, 8)
    ]
    prof.append((0.003, 0.04))
    lathe(bm, prof, (0.14, -0.45, HZ), seg=12, mat=PAINT)


PARTS = [Part("", SLOTS, (_piers, _top, _net, _extras), uv_scale=0.8, sharp_deg=40.0)]


def build():
    from scenes.vintage_old_school.assets._craft_prop import build_parts

    return build_parts(ASSET_ID, PARTS)


if __name__ == "__main__":
    run(ASSET_ID, PARTS, OUT_BLEND)
