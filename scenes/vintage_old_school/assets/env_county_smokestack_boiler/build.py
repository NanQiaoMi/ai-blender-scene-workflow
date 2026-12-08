"""Standalone asset builder: env_county_smokestack_boiler, craft_kit (P6c-5).

The county factory's red-brick smokestack and boiler hall (红砖厂房大烟囱与锅炉房), split out of
the old ``env_county_landmarks_tower`` group mesh. The origin is the stack axis (smoke rises
from ``STACK_TOP``): a brick pedestal on a concrete plinth with a corbelled cornice, a tapering
round stack with white aviation bands, iron tension hoops, a climbing ladder of staples and a
lightning conductor, a hollow corbelled crown; an arched flue tunnel into a brick boiler hall
(+X) with pilasters, stepped gables, steel-framed windows on concrete sills, a clay-tile
pitched roof with tile ribs, a ridge clerestory monitor, gutters with downpipes, a sliding
iron door on its track at the east gable, and a concrete coal bunker heaped with coal.

Slots (lookdev assigns by index): 0 brick, 1 concrete, 2 white paint, 3 iron, 4 roof tile,
5 dark glass / coal.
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
    blob,
    box,
    cbox,
    lathe,
    ring,
    rod,
    rot_axes,
    run,
)

ASSET_ID = "env_county_smokestack_boiler"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"
SLOTS = [
    "SLOT_BRICK_RED",
    "SLOT_CONCRETE_AGED",
    "SLOT_WALL_PLASTER",
    "SLOT_METAL_IRON",
    "SLOT_ROOF_TILE",
    "SLOT_CHALKBOARD",
]
BRICK, CONC, PAINT, IRON, TILE, DARK = range(6)

STACK_Z0, STACK_Z1 = 4.7, 28.5
STACK_R0, STACK_R1 = 1.42, 0.65
STACK_TOP = (0.0, 0.0, 28.85)  # smoke source used by render_demo_clips.py
HX, HW, HD, HH = 8.0, 12.0, 8.2, 5.4  # boiler hall centre x, width, depth, eave height
PITCH = 24.0


def stack_r(z: float) -> float:
    t = (z - STACK_Z0) / (STACK_Z1 - STACK_Z0)
    return STACK_R0 + (STACK_R1 - STACK_R0) * t


def _stack(bm) -> None:
    box(bm, 0.0, 0.0, 0.0, 3.6, 3.6, 0.5, r=0.02, mat=CONC)
    box(bm, 0.0, 0.0, 0.5, 3.2, 3.2, 3.9, r=0.02, mat=BRICK)
    for sx in (-1.0, 1.0):  # corner piers of the pedestal
        for sy in (-1.0, 1.0):
            box(bm, sx * 1.55, sy * 1.55, 0.5, 0.36, 0.36, 3.9, r=0.015, mat=BRICK)
    box(bm, 0.0, 0.0, 4.4, 3.5, 3.5, 0.14, r=0.02, mat=CONC)
    box(bm, 0.0, 0.0, 4.54, 3.3, 3.3, 0.16, r=0.02, mat=CONC)
    box(bm, 0.0, -1.62, 0.5, 0.9, 0.08, 1.4, r=0.01, mat=IRON)  # soot clean-out door
    lathe(
        bm,
        [(0.004, STACK_Z0), (STACK_R0, STACK_Z0), (STACK_R1, STACK_Z1), (0.004, STACK_Z1)],
        (0.0, 0.0, 0.0),
        seg=20,
        mat=BRICK,
    )
    for z0, z1 in ((18.5, 21.0), (23.5, 26.0)):  # aviation warning bands
        lathe(
            bm,
            [
                (stack_r(z0) - 0.04, z0),
                (stack_r(z0) + 0.025, z0),
                (stack_r(z1) + 0.025, z1),
                (stack_r(z1) - 0.04, z1),
            ],
            (0.0, 0.0, 0.0),
            seg=20,
            mat=PAINT,
        )
    for z in (8.0, 12.0, 16.0, 22.25, 27.2):  # iron tension hoops
        ring(bm, stack_r(z) + 0.03, 0.05, (0.0, 0.0, z), seg=20, tseg=4, mat=IRON)
    lathe(  # hollow corbelled crown
        bm,
        [
            (0.5, 27.6),
            (0.5, 28.85),
            (0.82, 28.85),
            (0.86, 28.7),
            (0.78, 28.55),
            (stack_r(28.4), 28.4),
        ],
        (0.0, 0.0, 0.0),
        seg=20,
        mat=CONC,
    )
    for k in range(39):  # ladder staples on the -Y face
        z = 5.2 + k * 0.6
        y = -(stack_r(z) + 0.14)
        for sx in (-0.18, 0.18):
            rod(bm, (sx, y + 0.14, z), (sx, y, z), 0.014, seg=4, mat=IRON)
        rod(bm, (-0.18, y, z), (0.18, y, z), 0.014, seg=4, mat=IRON)
    rod(bm, (0.5, -1.62, 0.5), (0.5, -stack_r(4.7) - 0.05, 4.7), 0.012, seg=4, mat=IRON)
    rod(  # lightning conductor up the +X side
        bm,
        (stack_r(4.7) + 0.05, 0.0, 4.7),
        (stack_r(28.4) + 0.05, 0.0, 28.4),
        0.012,
        seg=4,
        mat=IRON,
    )
    rod(bm, (0.83, 0.0, 28.85), (0.83, 0.0, 29.6), 0.016, r1=0.006, seg=6, mat=IRON)


def _flue(bm) -> None:
    box(bm, 2.65, 0.0, 0.0, 2.2, 2.1, 2.55, r=0.02, mat=BRICK)
    box(bm, 2.65, 0.0, 2.55, 2.3, 2.3, 0.22, r=0.02, mat=CONC)
    for sy in (-1.0, 1.0):  # blind arch on each side
        lathe(
            bm,
            [(0.004, 0.0), (0.6, 0.0), (0.6, 0.05), (0.004, 0.05)],
            (2.65, sy * 1.05, 1.5),
            axis=(0.0, sy, 0.0),
            seg=14,
            mat=BRICK,
        )
        box(bm, 2.65, sy * 1.07, 0.3, 1.2, 0.04, 1.2, r=0.006, mat=DARK)


def _hall(bm) -> None:
    box(bm, HX, 0.0, 0.0, HW + 0.3, HD + 0.3, 0.45, r=0.02, mat=CONC)
    box(bm, HX, 0.0, 0.45, HW, HD, HH - 0.45, r=0.02, mat=BRICK)
    for k in range(5):  # pilasters on the long walls
        x = HX - HW / 2.0 + k * HW / 4.0
        for sy in (-1.0, 1.0):
            box(bm, x, sy * (HD / 2.0 + 0.08), 0.45, 0.5, 0.16, HH - 0.6, r=0.015, mat=BRICK)
    box(bm, HX, 0.0, HH - 0.3, HW + 0.2, HD + 0.2, 0.3, r=0.02, mat=CONC)  # eave band
    for sx in (-1.0, 1.0):  # stepped brick gables
        gx = HX + sx * (HW / 2.0 - 0.15)
        for gi in range(5):
            frac = (gi + 0.5) / 5.0
            box(bm, gx, 0.0, HH + gi * 0.41, 0.3, HD * (1.0 - frac * 0.92), 0.45, r=0.01, mat=BRICK)
    for k in range(4):  # steel windows on both long walls
        x = HX - 4.2 + k * 2.8
        for sy in (-1.0, 1.0):
            y = sy * (HD / 2.0 + 0.02)
            box(bm, x, y, 2.4, 1.85, 0.06, 2.1, r=0.006, mat=DARK)
            box(bm, x, y + sy * 0.06, 2.32, 2.05, 0.16, 0.1, r=0.01, mat=CONC)
            box(bm, x, y + sy * 0.03, 4.5, 2.05, 0.1, 0.2, r=0.01, mat=CONC)
            for m in (-0.62, 0.0, 0.62):
                box(bm, x + m, y + sy * 0.04, 2.42, 0.04, 0.03, 2.06, r=0.004, mat=IRON)
            for mz in (3.1, 3.8):
                box(bm, x, y + sy * 0.04, mz, 1.85, 0.03, 0.04, r=0.004, mat=IRON)
    # east gable: sliding iron door on an overhead track
    ex = HX + HW / 2.0
    box(bm, ex + 0.05, 0.6, 0.45, 0.1, 3.0, 3.4, r=0.01, mat=IRON)
    for k in range(6):
        box(bm, ex + 0.11, -0.6 + k * 0.5, 0.5, 0.04, 0.06, 3.3, r=0.006, mat=IRON)
    rod(bm, (ex + 0.18, -2.0, 3.95), (ex + 0.18, 2.6, 3.95), 0.05, seg=8, mat=IRON)
    box(bm, ex + 0.04, -0.9, 0.45, 0.06, 3.0, 3.4, r=0.01, mat=DARK)


def _roof(bm) -> None:
    rp = math.radians(PITCH)
    run_y = HD / 2.0 + 0.5
    ridge = HH + run_y * math.tan(rp) - 0.25
    for side in (-1.0, 1.0):
        ax = rot_axes(-side * PITCH, 0.0, 0.0)
        cy = side * run_y / 2.0
        cz = HH + 0.1 + (run_y / 2.0) * math.tan(rp) - 0.25
        cbox(
            bm,
            (HX, cy, cz),
            (HW + 0.6, run_y / math.cos(rp) + 0.1, 0.16),
            r=0.02,
            mat=TILE,
            axes=ax,
        )
        for k in range(30):  # tile ribs down the slope
            x = HX - HW / 2.0 - 0.15 + k * (HW + 0.3) / 29.0
            a = (x, side * 0.15, ridge + 0.02)
            b = (x, side * run_y, ridge + 0.02 - (run_y - 0.15) * math.tan(rp))
            rod(bm, a, b, 0.05, seg=6, mat=TILE)
        # gutter and two downpipes
        gy = side * (run_y + 0.05)
        gz = HH - 0.2
        rod(bm, (HX - HW / 2.0 - 0.3, gy, gz), (HX + HW / 2.0 + 0.3, gy, gz), 0.09, seg=8, mat=IRON)
        for dx in (-HW / 2.0 + 0.4, HW / 2.0 - 0.4):
            rod(
                bm,
                (HX + dx, gy, gz),
                (HX + dx, side * (HD / 2.0 + 0.12), 0.45),
                0.06,
                seg=8,
                mat=IRON,
            )
    rod(
        bm,
        (HX - HW / 2.0 - 0.3, 0.0, ridge + 0.05),
        (HX + HW / 2.0 + 0.3, 0.0, ridge + 0.05),
        0.14,
        seg=10,
        mat=TILE,
    )
    # ridge clerestory monitor
    mz = ridge - 0.05
    box(bm, HX, 0.0, mz, 7.6, 2.1, 0.9, r=0.02, mat=BRICK)
    for side in (-1.0, 1.0):
        box(bm, HX, side * 1.06, mz + 0.18, 7.2, 0.05, 0.58, r=0.006, mat=DARK)
        for k in range(9):
            box(bm, HX - 3.6 + k * 0.9, side * 1.09, mz + 0.18, 0.05, 0.03, 0.58, r=0.004, mat=IRON)
        cbox(
            bm,
            (HX, side * 0.65, mz + 1.08),
            (8.0, 1.5, 0.12),
            r=0.015,
            mat=TILE,
            axes=rot_axes(-side * 20.0, 0.0, 0.0),
        )


def _coal(bm) -> None:
    bx, by = HX - 2.4, -(HD / 2.0 + 1.0)
    box(bm, bx, by, 0.0, 4.2, 0.2, 1.05, r=0.015, mat=CONC)
    for sx in (-1.0, 1.0):
        box(bm, bx + sx * 2.0, by + 0.45, 0.0, 0.2, 1.1, 1.05, r=0.015, mat=CONC)
    for k in range(4):
        blob(
            bm,
            (bx - 1.35 + k * 0.9, by + 0.5, 0.48),
            (0.62, 0.5, 0.42),
            700 + k,
            noise=0.3,
            lon=10,
            lat=6,
            flat=0.7,
            mat=DARK,
        )
    rod(bm, (bx + 1.4, by - 0.3, 0.03), (bx + 1.7, by + 0.2, 1.3), 0.02, seg=6, mat=IRON)  # shovel
    cbox(bm, (bx + 1.38, by - 0.33, 0.14), (0.22, 0.04, 0.26), r=0.01, mat=IRON)


PARTS = [Part("", SLOTS, (_stack, _flue, _hall, _roof, _coal), uv_scale=0.6, sharp_deg=40.0)]


def build():
    from scenes.vintage_old_school.assets._craft_prop import build_parts

    return build_parts(ASSET_ID, PARTS)


if __name__ == "__main__":
    run(ASSET_ID, PARTS, OUT_BLEND)
