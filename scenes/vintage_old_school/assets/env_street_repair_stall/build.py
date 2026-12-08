"""Standalone asset builder: env_street_repair_stall, craft_kit (P6c-4).

1980s county-town roadside bicycle repair stall (街边修车补胎摊), open toward -Y: four turned
timber posts on stacked brick weights, eave and back purlins with rafters under a sloped
blue-and-cream striped canvas awning with a scalloped front valance and tie cords, a plank
workbench on braced legs with a lower shelf, a red steel toolbox, a bench vise, laid-out
wrenches and an oil can, an upright cast-iron hand air pump (老式打气筒) with its hose, a white
enamel leak-test basin, two low stools, spare tyres hung on the right post, a spare spoked
wheel leaning on the bench, a green parts crate and a hanging enamel work lamp.

Child ``_Sign`` (signboard, decal ``repair_stall_sign_decal.png``) faces -Y.
Slots (lookdev assigns by index): 0 timber, 1 iron, 2 rubber, 3 blue canvas, 4 cream canvas /
enamel, 5 red brick / toolbox, 6 bulb.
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
    ring,
    rod,
    rot_axes,
    run,
    spoked_wheel,
    sweep,
)

ASSET_ID = "env_street_repair_stall"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"
SLOTS = [
    "SLOT_WOOD_DESK",
    "SLOT_METAL_IRON",
    "SLOT_CHALKBOARD",
    "SLOT_DADO_GREEN",
    "SLOT_WALL_PLASTER",
    "SLOT_BRICK_RED",
    "SLOT_WALL_PLASTER",
]
WOOD, IRON, RUBBER, BLUE, CREAM, RED, BULB = range(7)

PX, FY, BY = 1.15, -0.78, 0.78
FRONT_H, BACK_H = 2.28, 1.98
SLOPE = math.degrees(math.atan2(FRONT_H - BACK_H, BY - FY))
BENCH_Z = 0.68


def _roof_z(y: float) -> float:
    return FRONT_H + (y - FY) * (BACK_H - FRONT_H) / (BY - FY)


def _frame(bm) -> None:
    for sy, h in ((FY, FRONT_H), (BY, BACK_H)):
        for sx in (-PX, PX):
            # stacked brick weights, the top course laid crosswise
            box(bm, sx, sy, 0.0, 0.24, 0.115, 0.06, r=0.006, mat=RED)
            box(bm, sx, sy, 0.065, 0.115, 0.21, 0.055, r=0.006, mat=RED)
            lathe(
                bm,
                [
                    (0.004, 0.12),
                    (0.04, 0.12),
                    (0.036, 0.16),
                    (0.032, h - 0.04),
                    (0.036, h),
                    (0.004, h),
                ],
                (sx, sy, 0.0),
                seg=10,
                mat=WOOD,
            )
        rod(bm, (-PX - 0.12, sy, h - 0.02), (PX + 0.12, sy, h - 0.02), 0.028, seg=10, mat=WOOD)
    for k in range(5):  # rafters under the canvas
        x = -PX + k * PX * 0.5
        rod(
            bm,
            (x, FY - 0.08, _roof_z(FY - 0.08) + 0.005),
            (x, BY + 0.08, _roof_z(BY + 0.08) + 0.005),
            0.016,
            seg=6,
            mat=WOOD,
        )
    for sx in (-PX, PX):  # knee braces
        rod(bm, (sx, FY, FRONT_H - 0.38), (sx, FY + 0.3, FRONT_H - 0.07), 0.014, seg=6, mat=WOOD)


def _awning(bm) -> None:
    n = 10
    w = 2.56 / n
    for si in range(n):
        sx = -1.28 + (si + 0.5) * w
        mat = BLUE if si % 2 == 0 else CREAM
        cbox(
            bm,
            (sx, 0.0, (FRONT_H + BACK_H) * 0.5 + 0.045),
            (w * 0.995, 1.9, 0.012),
            r=0.003,
            mat=mat,
            axes=rot_axes(-SLOPE, 0.0, 0.0),
        )
        # scalloped front valance: a sweep sagging between tabs
        y = -0.95
        z = FRONT_H + 0.06
        flap = [(sx - w * 0.49, y, z), (sx, y, z - 0.02), (sx + w * 0.49, y, z)]
        sweep(bm, 0.012, 0.12, flap, mat=mat)
        lathe(
            bm,
            [(0.004, 0.0), (0.03, 0.0), (0.004, 0.06)],
            (sx, y, z - 0.19),
            axis=(0.0, 0.0, 1.0),
            seg=8,
            mat=mat,
        )
    for sx in (-1.28, 1.28):  # tie cords to the front posts
        rod(
            bm, (sx, -0.95, FRONT_H + 0.02), (sx * 0.9, FY, FRONT_H - 0.25), 0.005, seg=4, mat=CREAM
        )


def _bench(bm) -> None:
    bx, by = -0.32, 0.16
    for k in range(4):
        plank_top(bm, bx, by - 0.24 + k * 0.16, BENCH_Z, 1.24, 0.15, 0.045, mat=WOOD)
    for lx in (-0.88, 0.24):
        for ly in (-0.1, 0.42):
            box(bm, lx, ly, 0.0, 0.055, 0.055, BENCH_Z, r=0.006, mat=WOOD)
        rod(bm, (lx, -0.1, 0.12), (lx, 0.42, 0.58), 0.012, seg=6, mat=WOOD)
    for k in range(3):
        plank_top(bm, bx, by - 0.16 + k * 0.16, 0.22, 1.12, 0.15, 0.025, mat=WOOD)
    top = BENCH_Z + 0.045
    # red toolbox with lid seam, handle and latches
    box(bm, -0.68, 0.18, top, 0.38, 0.22, 0.12, r=0.008, seg=2, mat=RED)
    box(bm, -0.68, 0.18, top + 0.12, 0.39, 0.225, 0.05, r=0.01, seg=2, mat=RED)
    sweep(
        bm,
        0.012,
        0.012,
        [
            (-0.75, 0.18, top + 0.17),
            (-0.74, 0.18, top + 0.22),
            (-0.62, 0.18, top + 0.22),
            (-0.61, 0.18, top + 0.17),
        ],
        mat=IRON,
    )
    for lx in (-0.8, -0.56):
        box(bm, lx, 0.068, top + 0.1, 0.03, 0.01, 0.05, r=0.003, mat=IRON)
    # bench vise: body, jaws, screw and tommy bar
    box(bm, 0.16, -0.06, top, 0.14, 0.16, 0.09, r=0.01, seg=2, mat=IRON)
    for jy in (-0.15, -0.11):
        box(bm, 0.16, jy, top + 0.07, 0.16, 0.025, 0.06, r=0.004, mat=IRON)
    rod(bm, (0.16, -0.16, top + 0.06), (0.16, -0.26, top + 0.06), 0.009, seg=8, mat=IRON)
    rod(bm, (0.08, -0.26, top + 0.06), (0.24, -0.26, top + 0.06), 0.006, seg=6, mat=IRON)
    for wi, wx in enumerate((-0.3, -0.18, -0.06)):  # open-end wrenches
        rz = wi * 16.0 - 12.0
        a = math.radians(rz)
        cbox(
            bm,
            (wx, 0.1, top + 0.006),
            (0.024, 0.2, 0.01),
            r=0.004,
            mat=IRON,
            axes=rot_axes(0.0, 0.0, rz),
        )
        for e in (-1.0, 1.0):
            ring(
                bm,
                0.022,
                0.006,
                (wx - e * 0.11 * math.sin(a), 0.1 + e * 0.11 * math.cos(a), top + 0.006),
                seg=12,
                tseg=1,
                mat=IRON,
            )
    lathe(  # oil can with spout
        bm,
        [(0.004, 0.0), (0.045, 0.0), (0.046, 0.06), (0.04, 0.08), (0.012, 0.1), (0.004, 0.1)],
        (-0.36, 0.34, top),
        seg=14,
        mat=IRON,
    )
    rod(bm, (-0.36, 0.34, top + 0.1), (-0.36, 0.2, top + 0.2), 0.004, seg=6, mat=IRON)
    # green parts crate under the bench
    cx, cy, cz = -0.45, 0.16, 0.248
    box(bm, cx, cy, cz, 0.44, 0.32, 0.015, r=0.003, mat=BLUE)
    for z in (0.015, 0.1):
        for s in (-1.0, 1.0):
            box(bm, cx, cy + s * 0.15, cz + z, 0.44, 0.018, 0.07, r=0.004, mat=BLUE)
            box(bm, cx + s * 0.21, cy, cz + z, 0.018, 0.3, 0.07, r=0.004, mat=BLUE)


def _pump_basin_stools(bm) -> None:
    px, py = 0.55, -0.22
    box(bm, px, py, 0.0, 0.22, 0.08, 0.02, r=0.004, mat=IRON)
    for s in (-1.0, 1.0):
        box(bm, px + s * 0.08, py, 0.0, 0.06, 0.09, 0.03, r=0.006, mat=IRON)
    lathe(
        bm,
        [
            (0.004, 0.02),
            (0.032, 0.02),
            (0.026, 0.05),
            (0.024, 0.56),
            (0.028, 0.58),
            (0.012, 0.6),
            (0.004, 0.6),
        ],
        (px, py, 0.0),
        seg=14,
        mat=IRON,
    )
    rod(bm, (px, py, 0.6), (px, py, 0.72), 0.008, seg=8, mat=IRON)
    rod(bm, (px - 0.12, py, 0.73), (px + 0.12, py, 0.73), 0.016, seg=10, mat=WOOD, ease=0.006)
    hose = [
        (px, py - 0.03, 0.06),
        (px + 0.1, py - 0.14, 0.03),
        (px + 0.24, py - 0.1, 0.02),
        (px + 0.28, py + 0.04, 0.03),
        (px + 0.2, py + 0.12, 0.04),
    ]
    sweep(bm, 0.014, 0.014, hose, mat=RUBBER)
    # enamel basin with rolled rim, water surface reads through the cream glaze
    lathe(
        bm,
        [
            (0.004, 0.0),
            (0.13, 0.0),
            (0.2, 0.15),
            (0.22, 0.17),
            (0.214, 0.18),
            (0.19, 0.16),
            (0.12, 0.02),
            (0.004, 0.02),
        ],
        (0.78, 0.28, 0.0),
        seg=24,
        mat=CREAM,
    )
    ring(bm, 0.218, 0.008, (0.78, 0.28, 0.175), seg=24, tseg=1, mat=BLUE)
    for sx, sy, rz in ((-0.82, -0.45, 14.0), (0.34, 0.44, -18.0)):
        cbox(
            bm,
            (sx, sy, 0.314),
            (0.28, 0.22, 0.028),
            r=0.006,
            seg=2,
            mat=WOOD,
            axes=rot_axes(0.0, 0.0, rz),
        )
        a = math.radians(rz)
        for lx in (-0.1, 0.1):
            for ly in (-0.075, 0.075):
                x = sx + lx * math.cos(a) - ly * math.sin(a)
                y = sy + lx * math.sin(a) + ly * math.cos(a)
                rod(bm, (x * 1.0, y, 0.0), (x, y, 0.3), 0.014, seg=6, mat=WOOD)
        rod(
            bm,
            (sx - 0.1 * math.cos(a), sy - 0.1 * math.sin(a), 0.12),
            (sx + 0.1 * math.cos(a), sy + 0.1 * math.sin(a), 0.12),
            0.01,
            seg=6,
            mat=WOOD,
        )


def _tyres_lamp(bm) -> None:
    x_ax = (1.0, 0.0, 0.0)
    rod(bm, (PX, -0.05, 1.8), (PX + 0.24, -0.05, 1.8), 0.012, seg=6, mat=IRON)  # hanging peg
    for ti, dx in enumerate((0.06, 0.12, 0.18)):
        ring(
            bm,
            0.31,
            0.026,
            (PX + dx, -0.05 + ti * 0.012, 1.8 - 0.31),
            axis=x_ax,
            seg=28,
            tseg=6,
            mat=RUBBER,
        )
    spoked_wheel(bm, (0.42, 0.52, 0.33), 0.3, spokes=16, tire=0.03, tire_mat=RUBBER, rim_mat=IRON)
    # hanging enamel work lamp
    rod(bm, (0.0, -0.1, _roof_z(-0.1) + 0.02), (0.0, -0.1, 1.96), 0.004, seg=4, mat=RUBBER)
    lathe(
        bm,
        [(0.004, 0.0), (0.14, 0.0), (0.135, 0.01), (0.05, 0.06), (0.03, 0.08), (0.004, 0.085)],
        (0.0, -0.1, 1.88),
        seg=20,
        mat=BLUE,
    )
    lathe(
        bm,
        [(0.004, 0.0), (0.03, 0.01), (0.04, 0.04), (0.02, 0.07), (0.004, 0.075)],
        (0.0, -0.1, 1.84),
        seg=12,
        mat=BULB,
    )


def _sign(bm) -> None:
    box(bm, 0.0, -0.82, 1.8, 1.45, 0.04, 0.42, r=0.004)


PARTS = [
    Part(
        "",
        SLOTS,
        (_frame, _awning, _bench, _pump_basin_stools, _tyres_lamp),
        uv_scale=1.0,
        sharp_deg=40.0,
    ),
    Part("Sign", ["SLOT_WALL_PLASTER"], (_sign,), uv_scale=1.0, smooth=False),
]


def build():
    from scenes.vintage_old_school.assets._craft_prop import build_parts

    return build_parts(ASSET_ID, PARTS)


if __name__ == "__main__":
    run(ASSET_ID, PARTS, OUT_BLEND)
