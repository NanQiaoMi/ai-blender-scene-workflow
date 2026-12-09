"""Standalone asset builder: prop_town_bus_stop_kiosk, craft_kit (D4/D7 PR4 rebuild).

1980s-90s Chinese town bus shelter (`红星小学站公交候车亭`), street toward -Y: a concrete pad
with a kerb nose, three green tubular steel uprights on bolted base plates with collars and
caps, tapered cantilever arms with knee braces carrying a corrugated steel roof (real ribs, a
rolled front fascia and a rear half-round gutter with a downpipe), a glazed two-pane
windscreen in a tube frame, a route-board cabinet with a glazed front and a little rain hood,
a cast-iron framed slatted bench, a lathed litter bin on a post and an enamel lamp.

Child ``_Sign`` (the route map, decal ``town_bus_stop_decal.png``) sits in the cabinet facing -Y.
Slots: 0 green paint, 1 concrete, 2 glass, 3 wood, 4 iron, 5 lamp glow.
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
    hash01,
    lathe,
    plank_top,
    ring,
    rod,
    rot_axes,
    run,
    screw,
)

ASSET_ID = "prop_town_bus_stop_kiosk"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"
SLOTS = [
    "SLOT_DADO_GREEN",
    "SLOT_CONCRETE_AGED",
    "SLOT_GLASS_CLEAR",
    "SLOT_WOOD_DESK",
    "SLOT_METAL_IRON",
    "SLOT_WALL_PLASTER",
]
GREEN, CONC, GLASS, WOOD, IRON, GLOW = range(6)

POSTS = (-2.05, 0.0, 2.05)
PY = 0.56  # upright line (rear)
ZR, ZF = 2.60, 2.78  # roof underside at the rear upright line / at the front edge
YF = -0.98  # roof front edge
ROOF_W = 4.80


def _roof_z(y: float) -> float:
    """Roof underside height at depth y (falls toward the rear gutter)."""
    return ZR + (ZF - ZR) * (PY - y) / (PY - YF)


def _pad(bm) -> None:
    box(bm, 0.0, 0.0, 0.0, 4.70, 1.60, 0.07, r=0.015, seg=2, mat=CONC)
    box(bm, 0.0, -0.74, 0.0, 4.70, 0.14, 0.10, r=0.025, seg=2, mat=CONC)  # kerb nose
    for i in range(1, 6):  # expansion joints between the cast slabs
        x = -2.35 + i * 4.70 / 6
        box(bm, x, 0.0, 0.066, 0.012, 1.5, 0.008, r=0.003, mat=CONC)


def _uprights(bm) -> None:
    for px in POSTS:
        box(bm, px, PY, 0.07, 0.24, 0.24, 0.014, r=0.004, mat=IRON)  # base plate
        for dx in (-0.09, 0.09):
            for dy in (-0.09, 0.09):
                screw(bm, (px + dx, PY + dy, 0.084), (0.0, 0.0, 1.0), 0.012, mat=IRON)
        lathe(
            bm,
            [
                (0.004, 0.084),
                (0.085, 0.084),
                (0.085, 0.12),
                (0.062, 0.16),
                (0.055, 0.20),
                (0.055, ZR - 0.12),
                (0.066, ZR - 0.10),
                (0.066, ZR - 0.05),
                (0.055, ZR - 0.04),
                (0.004, ZR - 0.04),
            ],
            (px, PY, 0.0),
            seg=16,
            mat=GREEN,
        )
        # tapered cantilever arm under the roof, knee brace and a collar on the upright
        rod(
            bm,
            (px, PY + 0.10, _roof_z(PY + 0.10) - 0.05),
            (px, YF + 0.06, _roof_z(YF + 0.06) - 0.035),
            0.045,
            r1=0.026,
            seg=10,
            mat=GREEN,
        )
        rod(
            bm,
            (px, PY - 0.03, ZR - 0.62),
            (px, PY - 0.62, _roof_z(PY - 0.62) - 0.06),
            0.026,
            seg=8,
            mat=GREEN,
        )
        ring(bm, 0.062, 0.012, (px, PY, ZR - 0.62), seg=16, tseg=1, mat=IRON)


def _roof(bm) -> None:
    slope = math.degrees(math.atan2(ZF - ZR, PY - YF))
    ax = rot_axes(-slope, 0.0, 0.0)  # front (-Y) edge high, falling to the rear gutter
    depth = math.hypot(PY + 0.18 - YF, ZF - ZR)
    yc = (PY + 0.18 + YF) / 2
    cbox(
        bm,
        (0.0, yc, _roof_z(yc) + 0.006),
        (ROOF_W, depth, 0.012),
        r=0.004,
        seg=1,
        mat=GREEN,
        axes=ax,
    )
    n = 62
    y0, y1 = PY + 0.17, YF + 0.01
    for i in range(n + 1):  # corrugation ribs over the sheet
        x = -ROOF_W / 2 + 0.02 + (ROOF_W - 0.04) * i / n
        rod(bm, (x, y0, _roof_z(y0) + 0.016), (x, y1, _roof_z(y1) + 0.016), 0.014, seg=6, mat=GREEN)
    rod(  # rolled front fascia
        bm,
        (-ROOF_W / 2, YF, _roof_z(YF) + 0.01),
        (ROOF_W / 2, YF, _roof_z(YF) + 0.01),
        0.032,
        seg=10,
        mat=GREEN,
    )
    for sx in (-1.0, 1.0):  # end caps
        cbox(
            bm,
            (sx * (ROOF_W / 2 + 0.006), yc, _roof_z(yc) - 0.01),
            (0.012, depth, 0.07),
            r=0.004,
            seg=1,
            mat=GREEN,
            axes=ax,
        )
    # rear half-round gutter on brackets, outlet and downpipe down the east upright
    yg = PY + 0.24
    zg = _roof_z(PY + 0.18) - 0.03
    rod(bm, (-ROOF_W / 2, yg, zg), (ROOF_W / 2, yg, zg), 0.05, seg=12, mat=IRON)
    for x in (-2.2, -1.1, 0.0, 1.1, 2.2):
        cbox(bm, (x, yg - 0.02, zg - 0.03), (0.03, 0.12, 0.012), r=0.003, mat=IRON)
    rod(bm, (2.25, yg, zg - 0.04), (2.12, PY + 0.07, zg - 0.30), 0.03, seg=10, mat=IRON)
    rod(bm, (2.12, PY + 0.07, zg - 0.30), (2.12, PY + 0.07, 0.25), 0.03, seg=10, mat=IRON)
    rod(bm, (2.12, PY + 0.07, 0.25), (2.12, PY - 0.08, 0.12), 0.03, seg=10, mat=IRON)  # shoe
    for z in (0.7, 1.4, 2.1):
        ring(bm, 0.034, 0.008, (2.12, PY + 0.07, z), seg=12, tseg=1, mat=IRON)
        rod(bm, (2.12, PY + 0.07, z), (2.05, PY, z), 0.008, seg=6, mat=IRON)


def _windscreen(bm) -> None:
    x0, x1, z0, z1 = 0.08, 1.98, 0.32, 2.28
    xm, zm = (x0 + x1) / 2, 1.30
    y = PY - 0.04
    for z in (z0, zm, z1):  # tube rails
        rod(bm, (x0, y, z), (x1, y, z), 0.022, seg=10, mat=GREEN)
    for x in (x0, xm, x1):
        rod(bm, (x, y, z0), (x, y, z1), 0.022, seg=10, mat=GREEN)
    for xa, xb in ((x0, xm), (xm, x1)):
        for za, zb in ((z0, zm), (zm, z1)):
            cbox(
                bm,
                ((xa + xb) / 2, y, (za + zb) / 2),
                (xb - xa - 0.03, 0.008, zb - za - 0.03),
                r=0.002,
                seg=1,
                mat=GLASS,
            )
            for cx, cz in ((xa + 0.05, za + 0.05), (xb - 0.05, zb - 0.05)):  # glazing clips
                screw(bm, (cx, y - 0.006, cz), (0.0, -1.0, 0.0), 0.007, mat=IRON)
    for x in (x0 + 0.3, x1 - 0.3):
        cbox(bm, (x, y + 0.03, z1 + 0.03), (0.06, 0.06, 0.05), r=0.008, mat=IRON)


def _route_cabinet(bm) -> None:
    cx, cy, z0, w, h, d = -1.02, PY - 0.06, 0.72, 1.96, 1.56, 0.10
    cbox(bm, (cx, cy, z0 + h / 2), (w, d, h), r=0.018, seg=2, mat=GREEN)
    yf = cy - d / 2
    for sx, sz, px, pz in (  # moulded glazed front frame
        (w, 0.06, cx, z0 + 0.03),
        (w, 0.06, cx, z0 + h - 0.03),
        (0.06, h - 0.12, cx - w / 2 + 0.03, z0 + h / 2),
        (0.06, h - 0.12, cx + w / 2 - 0.03, z0 + h / 2),
    ):
        cbox(bm, (px, yf - 0.012, pz), (sx, 0.024, sz), r=0.008, seg=2, mat=GREEN)
    cbox(bm, (cx, yf - 0.016, z0 + h / 2), (w - 0.12, 0.006, h - 0.12), r=0.002, seg=1, mat=GLASS)
    cbox(  # rain hood
        bm,
        (cx, cy - 0.06, z0 + h + 0.05),
        (w + 0.1, 0.26, 0.03),
        r=0.008,
        seg=2,
        mat=GREEN,
        axes=rot_axes(-12.0, 0.0, 0.0),
    )
    for x in (cx - 0.5, cx + 0.5):  # hasps on the frame
        cbox(bm, (x, yf - 0.03, z0 + 0.02), (0.05, 0.02, 0.07), r=0.006, mat=IRON)
    for x in (cx - w / 2 + 0.12, cx + w / 2 - 0.12):  # cabinet legs on flanged feet
        rod(bm, (x, cy, 0.07), (x, cy, z0), 0.03, seg=10, mat=GREEN)
        lathe(
            bm,
            [(0.004, 0.0), (0.06, 0.0), (0.06, 0.012), (0.03, 0.03), (0.004, 0.03)],
            (x, cy, 0.07),
            seg=12,
            mat=IRON,
        )


def _bench(bm) -> None:
    bx, by, w = 1.05, 0.12, 1.72
    ends = (bx - w / 2 + 0.12, bx + w / 2 - 0.12)
    for ex in ends:  # cast-iron end frames
        rod(bm, (ex, by - 0.2, 0.07), (ex, by - 0.16, 0.44), 0.02, seg=8, mat=IRON)
        rod(bm, (ex, by + 0.18, 0.07), (ex, by + 0.2, 0.44), 0.02, seg=8, mat=IRON)
        rod(bm, (ex, by + 0.2, 0.44), (ex, by + 0.28, 0.86), 0.018, seg=8, mat=IRON)
        rod(bm, (ex, by - 0.22, 0.44), (ex, by + 0.22, 0.44), 0.018, seg=8, mat=IRON)
        rod(bm, (ex, by - 0.2, 0.62), (ex, by + 0.06, 0.62), 0.016, seg=8, mat=IRON)  # arm
        rod(bm, (ex, by - 0.2, 0.44), (ex, by - 0.2, 0.62), 0.016, seg=8, mat=IRON)
        for fy in (by - 0.2, by + 0.18):
            lathe(
                bm,
                [(0.004, 0.0), (0.035, 0.0), (0.03, 0.02), (0.004, 0.02)],
                (ex, fy, 0.07),
                seg=10,
                mat=IRON,
            )
    for k, sy in enumerate((by - 0.15, by - 0.05, by + 0.05, by + 0.15)):  # seat slats
        plank_top(bm, bx, sy, 0.45 + 0.004 * hash01(k), w, 0.085, 0.028, mat=WOOD, corner=0.012)
    for k, sz in enumerate((0.58, 0.72)):  # back slats on the raked back irons
        cbox(
            bm,
            (bx, by + 0.245 + 0.035 * k, sz),
            (w, 0.03, 0.08),
            r=0.01,
            seg=2,
            mat=WOOD,
            axes=rot_axes(-18.0, 0.0, 0.0),
        )
        for ex in ends:
            screw(bm, (ex, by + 0.23 + 0.035 * k, sz), (0.0, -1.0, 0.0), 0.008, mat=IRON)


def _bin_and_lamp(bm) -> None:
    bx, byy = 2.26, -0.22
    lathe(
        bm,
        [
            (0.004, 0.18),
            (0.14, 0.18),
            (0.15, 0.20),
            (0.16, 0.78),
            (0.175, 0.80),
            (0.175, 0.83),
            (0.15, 0.83),
            (0.15, 0.81),
            (0.004, 0.81),
        ],
        (bx, byy, 0.0),
        seg=18,
        mat=GREEN,
    )
    for z in (0.34, 0.64):
        ring(bm, 0.158, 0.01, (bx, byy, z), seg=18, tseg=1, mat=IRON)
    rod(bm, (bx, byy, 0.07), (bx, byy, 0.18), 0.03, seg=10, mat=IRON)  # bin post
    lathe(
        bm,
        [(0.004, 0.0), (0.07, 0.0), (0.07, 0.012), (0.004, 0.02)],
        (bx, byy, 0.07),
        seg=12,
        mat=IRON,
    )
    lx, ly = 0.0, -0.20  # enamel lamp under the roof centre on a drop rod
    zt = _roof_z(ly) - 0.02
    rod(bm, (lx, ly, zt), (lx, ly, zt - 0.18), 0.01, seg=6, mat=IRON)
    lathe(
        bm,
        [(0.004, 0.0), (0.03, 0.0), (0.05, -0.03), (0.15, -0.09), (0.16, -0.1), (0.004, -0.04)],
        (lx, ly, zt - 0.18),
        seg=18,
        mat=GREEN,
    )
    lathe(
        bm,
        [(0.004, -0.04), (0.035, -0.06), (0.03, -0.11), (0.004, -0.12)],
        (lx, ly, zt - 0.18),
        seg=12,
        mat=GLOW,
    )
    # timetable plate clamped to the west upright
    cbox(bm, (-2.05, PY - 0.08, 1.75), (0.32, 0.012, 0.42), r=0.006, seg=2, mat=GREEN)
    for z in (1.6, 1.9):
        ring(bm, 0.062, 0.01, (-2.05, PY, z), seg=14, tseg=1, mat=IRON)


def _sign(bm) -> None:
    box(bm, -1.02, PY - 0.115, 0.86, 1.80, 0.006, 1.28, r=0.002)  # on the board, behind glass


PARTS = [
    Part(
        "",
        SLOTS,
        (_pad, _uprights, _roof, _windscreen, _route_cabinet, _bench, _bin_and_lamp),
        uv_scale=1.0,
        sharp_deg=40.0,
    ),
    Part("Sign", ["SLOT_WOOD_DESK"], (_sign,), uv_scale=1.0, smooth=False),
]


def build():
    from scenes.vintage_old_school.assets._craft_prop import build_parts

    return build_parts(ASSET_ID, PARTS)


if __name__ == "__main__":
    run(ASSET_ID, PARTS, OUT_BLEND)
