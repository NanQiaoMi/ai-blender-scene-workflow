"""Standalone asset builder: yard_bicycle_shed (2.60 x 6.40 x 2.45 m), craft_kit.

Mono-pitch bicycle shelter: a concrete pad, a rear half-wall of coursed red brick (stretcher
bond, both faces, over a recessed mortar core) with brick piers, concrete copings and caps,
tubular steel posts on base plates with knee braces, sloped rafters carrying a real corrugated
sheet roof, a C-channel fascia, a half-round gutter with brackets and a downspout, six green
wheel-slot racks on a ground rail, the red-and-white enamel header sign, and two green enamel
work lamps. Origin bottom-centre.
Slots: 0 = iron, 1 = red brick, 2 = concrete, 3 = green enamel, 4 = sign plaster,
5 = lamp bulb.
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
    run,
    sweep,
)

ASSET_ID = "yard_bicycle_shed"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"
SLOTS = [
    "SLOT_METAL_IRON",
    "SLOT_BRICK_RED",
    "SLOT_CONCRETE_AGED",
    "SLOT_DADO_GREEN",
    "SLOT_WALL_PLASTER",
    "SLOT_WALL_PLASTER",
]
IRON, BRICK, CONC, GREEN, SIGN, BULB = range(6)
WX, DY = 2.60, 6.40
PAD_H = 0.08
WALL_X, WALL_T, WALL_H = -WX * 0.5 + 0.12, 0.24, 1.35
PIERS = (-3.04, 0.0, 3.04)
POSTS = (-2.95, -0.98, 0.98, 2.95)
PITCH = math.tan(math.radians(7.5))
ROOF_Z = 2.12  # rafter top at x = 0


def _roof_z(x: float) -> float:
    return ROOF_Z + x * PITCH


def _pad_and_wall(bm) -> None:
    from blender_lib.craft_kit import brick_course_layout

    box(bm, 0.0, 0.0, 0.0, WX, DY, PAD_H, r=0.015, seg=2, mat=CONC)
    box(bm, WALL_X, 0.0, PAD_H, WALL_T - 0.03, DY - 0.02, WALL_H, r=0.004, seg=1, mat=CONC)
    for face in (-1.0, 1.0):
        x = WALL_X + face * (WALL_T * 0.5 - 0.025)
        for u0, u1, z0, z1, _kind in brick_course_layout(DY, WALL_H, bond="stretcher"):
            cbox(
                bm,
                (x, -DY * 0.5 + (u0 + u1) * 0.5, PAD_H + (z0 + z1) * 0.5),
                (0.05, u1 - u0, z1 - z0),
                r=0.004,
                seg=1,
                mat=BRICK,
            )
    box(bm, WALL_X, 0.0, PAD_H + WALL_H, 0.32, DY + 0.08, 0.06, r=0.012, mat=CONC)
    for sx in (-1.0, 1.0):  # coping drips
        sweep(
            bm,
            0.02,
            0.02,
            [
                (WALL_X + sx * 0.15, -DY * 0.5 - 0.03, PAD_H + WALL_H + 0.004),
                (WALL_X + sx * 0.15, DY * 0.5 + 0.03, PAD_H + WALL_H + 0.004),
            ],
            r=0.008,
            mat=CONC,
            ease=0.004,
        )
    for py in PIERS:
        box(bm, WALL_X, py, PAD_H, 0.34, 0.34, 1.40, r=0.01, seg=2, mat=BRICK)
        for k in range(1, 7):  # banded courses on the piers
            box(bm, WALL_X, py, PAD_H + k * 0.2 - 0.01, 0.352, 0.352, 0.02, r=0.006, mat=BRICK)
        box(bm, WALL_X, py, PAD_H + 1.40, 0.40, 0.40, 0.06, r=0.014, seg=2, mat=CONC)


def _frame(bm) -> None:
    xr, xf = WALL_X, WX * 0.5 - 0.14
    for py in POSTS:
        on_pier = any(abs(py - p) < 0.2 for p in PIERS)
        zr = PAD_H + (1.46 if on_pier else WALL_H + 0.06)  # pier cap or wall coping
        for x, z0 in ((xr, zr), (xf, PAD_H)):
            ztop = _roof_z(x) - 0.06
            box(bm, x, py, z0, 0.14, 0.14, 0.012, r=0.003, mat=IRON)
            rod(bm, (x, py, z0 + 0.012), (x, py, ztop), 0.036, seg=12)
            lathe(
                bm,
                [(0.036, 0.0), (0.044, 0.008), (0.044, 0.03), (0.036, 0.036)],
                (x, py, z0 + 0.05),
                seg=12,
            )
        # rafter, knee braces
        x0, x1 = -WX * 0.5 - 0.09, WX * 0.5 + 0.09
        sweep(
            bm,
            0.045,
            0.06,
            [(x0, py, _roof_z(x0) - 0.03), (x1, py, _roof_z(x1) - 0.03)],
            r=0.008,
            ease=0.004,
        )
        for x, dx in ((xf, -0.3), (xr, 0.3)):
            rod(
                bm,
                (x, py, _roof_z(x) - 0.38),
                (x + dx, py, _roof_z(x + dx) - 0.06),
                0.016,
                seg=8,
                ease=0.004,
            )
    # purlins along Y under the sheet
    for x in (-0.85, 0.0, 0.85):
        sweep(
            bm,
            0.05,
            0.04,
            [(x, -DY * 0.5 - 0.1, _roof_z(x) + 0.02), (x, DY * 0.5 + 0.1, _roof_z(x) + 0.02)],
            r=0.006,
            ease=0.004,
        )


def _roof(bm) -> None:
    from blender_lib.craft_kit import add_sweep

    half, pitch_w, amp, th = (DY + 0.25) * 0.5, 0.076, 0.009, 0.004
    n = int(2 * half / pitch_w * 4)
    top = []
    for i in range(n + 1):
        s = -half + 2 * half * i / n
        top.append((s, amp * math.cos(2 * math.pi * s / pitch_w)))
    prof = top + [(s, t - th) for s, t in reversed(top)]
    x0, x1 = -WX * 0.5 - 0.15, WX * 0.5 + 0.15
    add_sweep(
        bm, prof, [(x0, 0.0, _roof_z(x0) + 0.05), (x1, 0.0, _roof_z(x1) + 0.05)], mat_idx=IRON
    )


def _eaves(bm) -> None:
    xf, xr = WX * 0.5 + 0.15, -WX * 0.5 - 0.15
    yy = DY * 0.5 + 0.13
    sweep(
        bm,
        0.05,
        0.12,
        [(xf, -yy, _roof_z(xf) + 0.02), (xf, yy, _roof_z(xf) + 0.02)],
        r=0.008,
        ease=0.004,
    )  # C-channel fascia
    zg = _roof_z(xr) - 0.02
    sweep(
        bm, 0.11, 0.08, [(xr - 0.05, -yy, zg), (xr - 0.05, yy, zg)], r=0.035, ease=0.004, seg=3
    )  # half-round gutter
    for y in (-2.4, -0.8, 0.8, 2.4):
        cbox(bm, (xr - 0.03, y, zg + 0.035), (0.13, 0.012, 0.012), r=0.003)
    ys = -3.06
    rod(bm, (xr - 0.05, ys, zg - 0.03), (xr - 0.05, ys, PAD_H + 0.12), 0.035, seg=12)
    rod(bm, (xr - 0.05, ys, PAD_H + 0.12), (xr - 0.2, ys, PAD_H + 0.03), 0.035, seg=12, ease=0.008)
    for z in (0.6, 1.3):
        cbox(bm, (xr - 0.05, ys, z), (0.09, 0.09, 0.018), r=0.004)


def _racks(bm) -> None:
    rod(
        bm,
        (-0.62, -2.5, PAD_H + 0.02),
        (-0.62, 2.5, PAD_H + 0.02),
        0.018,
        seg=8,
        mat=GREEN,
        ease=0.006,
    )
    for bi in range(6):
        by = -2.20 + bi * 0.88
        for sy in (-0.06, 0.06):
            path = [
                (-0.92, by + sy, PAD_H + 0.02),
                (-0.92, by + sy, PAD_H + 0.12),
                (-0.86, by + sy, PAD_H + 0.2),
                (-0.52, by + sy, PAD_H + 0.42),
                (-0.46, by + sy, PAD_H + 0.42),
                (-0.42, by + sy, PAD_H + 0.36),
                (-0.42, by + sy, PAD_H + 0.02),
            ]
            sweep(bm, 0.022, 0.022, path, r=0.01, up=(0.0, 1.0, 0.0), mat=GREEN, ease=0.004)
        rod(
            bm,
            (-0.44, by - 0.07, PAD_H + 0.4),
            (-0.44, by + 0.07, PAD_H + 0.4),
            0.011,
            seg=8,
            mat=GREEN,
        )


def _sign_and_lamps(bm) -> None:
    xs = WX * 0.5 + 0.2
    zs = _roof_z(WX * 0.5) - 0.13  # hung on the fascia face
    box(bm, xs, 0.0, zs, 0.03, 2.26, 0.26, r=0.008, mat=BRICK)
    box(bm, xs + 0.008, 0.0, zs + 0.025, 0.022, 2.12, 0.21, r=0.006, mat=SIGN)
    for y in (-0.9, 0.9):
        cbox(bm, (xs - 0.03, y, zs + 0.13), (0.06, 0.02, 0.06), r=0.004)
    for ly in (-1.50, 1.50):
        zt = _roof_z(-0.05) - 0.04
        rod(bm, (-0.05, ly, zt), (-0.05, ly, zt - 0.22), 0.009, seg=8)
        lathe(
            bm,
            [
                (0.015, 0.0),
                (0.03, -0.01),
                (0.1, -0.06),
                (0.16, -0.09),
                (0.165, -0.098),
                (0.155, -0.098),
                (0.095, -0.07),
                (0.025, -0.022),
                (0.012, -0.02),
            ],
            (-0.05, ly, zt - 0.22),
            seg=24,
            mat=GREEN,
        )
        lathe(
            bm,
            [(0.004, -0.1), (0.03, -0.09), (0.042, -0.06), (0.03, -0.03), (0.014, -0.022)],
            (-0.05, ly, zt - 0.22),
            seg=16,
            mat=BULB,
        )


PARTS = [
    Part("", SLOTS, (_pad_and_wall, _frame, _roof, _eaves, _racks, _sign_and_lamps), uv_scale=0.6),
]


def build():
    from scenes.vintage_old_school.assets._craft_prop import build_parts

    return build_parts(ASSET_ID, PARTS)


if __name__ == "__main__":
    run(ASSET_ID, PARTS, OUT_BLEND)
