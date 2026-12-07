"""Standalone asset builder: yard_guard_booth_small (3.20 x 2.80 x 2.95 m), craft_kit.

Gate-keeper's booth: a concrete plinth, red-brick walls laid in stretcher bond with cut
reveals, a moulded concrete cornice, a check-in window facing -Y and a pass-through window
with a timber shelf and an open logbook facing -X (green frames, glazing bars, glass, warm lit
interior and gathered linen curtains), a panelled timber entry door on +Y, caged porch lamps,
a gabled roof of barrel clay tiles on timber boarding with boarded gables, rafter tails, a
ridge roll, iron gutters and a downspout. Origin bottom-centre.
Slots: 0 brick, 1 concrete, 2 green paint, 3 glass, 4 desk wood, 5 roof tile, 6 iron,
7 lit room, 8 curtain linen, 9 porch bulb.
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

ASSET_ID = "yard_guard_booth_small"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"
SLOTS = [
    "SLOT_BRICK_RED",
    "SLOT_CONCRETE_AGED",
    "SLOT_DADO_GREEN",
    "SLOT_GLASS_CLEAR",
    "SLOT_WOOD_DESK",
    "SLOT_ROOF_TILE",
    "SLOT_METAL_IRON",
    "SLOT_WALL_PLASTER",
    "SLOT_CURTAIN_FABRIC",
    "SLOT_WALL_PLASTER",
]
BRICK, CONC, GREEN, GLASS, WOOD, TILE, IRON, ROOM, LINEN, BULB = range(10)
WX, DY = 3.20, 2.80
PLINTH = 0.20
WALL_TOP = 2.28
CORNICE_TOP = 2.36
PITCH = 19.0
TAN = math.tan(math.radians(PITCH))
RZ = 2.87  # roof underside at the ridge line (y = 0)
EAVE_Y = 1.78
ROOF_HX = WX * 0.5 + 0.29
WIN_Z0, WIN_Z1 = 1.05, 2.02
WIN_HALF = 0.66  # -Y window half width (x)
PASS_HALF = 0.57  # -X window half width (y)
DOOR_X0, DOOR_X1 = -0.01, 0.91


def _roof_z(y: float) -> float:
    return RZ - abs(y) * TAN


def _walls(bm) -> None:
    from blender_lib.craft_kit import brick_course_layout

    box(bm, 0.0, 0.0, 0.0, WX + 0.16, DY + 0.16, PLINTH, r=0.015, seg=2, mat=CONC)
    box(bm, 0.0, 0.0, PLINTH, WX - 0.04, DY - 0.04, WALL_TOP - PLINTH, r=0.004, seg=1, mat=BRICK)
    h = WALL_TOP - PLINTH
    win = (WIN_Z0 - PLINTH - 0.09, WIN_Z1 - PLINTH + 0.11)
    faces = (
        # (axis, sign, wall length, openings in u)
        ("y", -1.0, WX, [(WX * 0.5 - WIN_HALF, WX * 0.5 + WIN_HALF, *win)]),
        ("y", 1.0, WX, [(WX * 0.5 + DOOR_X0 - 0.03, WX * 0.5 + DOOR_X1 + 0.03, 0.0, 2.06)]),
        ("x", -1.0, DY - 0.1, [((DY - 0.1) * 0.5 - PASS_HALF, (DY - 0.1) * 0.5 + PASS_HALF, *win)]),
        ("x", 1.0, DY - 0.1, []),
    )
    for axis, sgn, length, ops in faces:
        for u0, u1, z0, z1, _k in brick_course_layout(length, h, bond="stretcher", openings=ops):
            u = -length * 0.5 + (u0 + u1) * 0.5
            zc = PLINTH + (z0 + z1) * 0.5
            if axis == "y":
                cbox(
                    bm,
                    (u, sgn * (DY * 0.5 - 0.025), zc),
                    (u1 - u0, 0.05, z1 - z0),
                    r=0.004,
                    seg=1,
                    mat=BRICK,
                )
            else:
                cbox(
                    bm,
                    (sgn * (WX * 0.5 - 0.025), u, zc),
                    (0.05, u1 - u0, z1 - z0),
                    r=0.004,
                    seg=1,
                    mat=BRICK,
                )
    # moulded cornice: a stepped concrete band round the top
    for dz, grow, hh in ((0.0, 0.04, 0.03), (0.03, 0.08, 0.03), (0.06, 0.12, 0.02)):
        box(bm, 0.0, 0.0, WALL_TOP + dz, WX + grow, DY + grow, hh, r=0.01, seg=2, mat=CONC)
    box(bm, 0.0, 0.0, PLINTH, WX + 0.02, DY + 0.02, 0.03, r=0.008, mat=CONC)  # damp course


def _pleat(k: int) -> float:
    """Soft curtain pleat offset for path point ``k`` (8 points per 0.1 m fold)."""
    return 0.009 * math.sin(2.0 * math.pi * k / 8.0)


def _curtain(bm, line, off, z0: float = 1.08, z1: float = 1.98, t: float = 0.005) -> None:
    """Gathered curtain: an open loft of a pleated outline with rounded ends (soft cloth)."""
    from blender_lib.craft_kit import add_loft

    ox, oy = off
    front = [(px + ox * t, py + oy * t) for px, py in line]
    back = [(px - ox * t, py - oy * t) for px, py in line][::-1]

    def cap(p, q):  # half-round from the front to the back around end point p (run p - q)
        rx, ry = p[0] - q[0], p[1] - q[1]
        n = math.hypot(rx, ry) or 1.0
        rx, ry = rx / n, ry / n
        out = []
        for k in (1, 2, 3):
            a = math.pi * k / 4.0
            out.append(
                (
                    p[0] + t * (ox * math.cos(a) + rx * math.sin(a)),
                    p[1] + t * (oy * math.cos(a) + ry * math.sin(a)),
                )
            )
        return out

    loop = front + cap(line[-1], line[-2]) + back + cap(line[0], line[1])[::-1]
    rings = [[(px, py, z) for px, py in loop] for z in (z0, (z0 + z1) * 0.5, z1)]
    add_loft(bm, rings, cap=False, mat_idx=LINEN)


def _window_frame(bm, pts, up, depth_axis) -> None:
    sweep(bm, 0.05, 0.05, pts, r=0.008, up=up, closed=True, mat=GREEN, seg=2)
    del depth_axis


def _south_window(bm) -> None:
    y = -DY * 0.5
    box(bm, 0.0, y - 0.05, WIN_Z0 - 0.09, 2 * WIN_HALF + 0.16, 0.14, 0.09, r=0.012, mat=CONC)
    box(bm, 0.0, y - 0.03, WIN_Z1, 2 * WIN_HALF + 0.2, 0.1, 0.11, r=0.01, mat=CONC)
    box(bm, 0.0, y + 0.06, WIN_Z0, 2 * WIN_HALF, 0.008, WIN_Z1 - WIN_Z0, r=0.002, mat=ROOM)
    for sx in (-1.0, 1.0):  # gathered curtains
        _curtain(
            bm, [(sx * (0.62 - 0.0125 * k), y + 0.04 + _pleat(k)) for k in range(23)], (0.0, 1.0)
        )
    box(bm, 0.0, y - 0.005, WIN_Z0, 2 * WIN_HALF, 0.008, WIN_Z1 - WIN_Z0, r=0.002, mat=GLASS)
    x = WIN_HALF - 0.02
    _window_frame(
        bm,
        [
            (-x, y - 0.02, WIN_Z0 + 0.02),
            (-x, y - 0.02, WIN_Z1 - 0.02),
            (x, y - 0.02, WIN_Z1 - 0.02),
            (x, y - 0.02, WIN_Z0 + 0.02),
        ],
        (0.0, -1.0, 0.0),
        "y",
    )
    for mx in (-0.22, 0.22):
        box(bm, mx, y - 0.02, WIN_Z0, 0.035, 0.04, WIN_Z1 - WIN_Z0, r=0.006, mat=GREEN)
    box(bm, 0.0, y - 0.02, 1.52, 2 * WIN_HALF, 0.04, 0.035, r=0.006, mat=GREEN)


def _west_window(bm) -> None:
    x = -WX * 0.5
    box(bm, x - 0.05, 0.0, WIN_Z0 - 0.09, 0.14, 2 * PASS_HALF + 0.16, 0.09, r=0.012, mat=CONC)
    box(bm, x - 0.03, 0.0, WIN_Z1, 0.1, 2 * PASS_HALF + 0.2, 0.11, r=0.01, mat=CONC)
    box(bm, x + 0.06, 0.0, WIN_Z0, 0.008, 2 * PASS_HALF, WIN_Z1 - WIN_Z0, r=0.002, mat=ROOM)
    for sy in (-1.0, 1.0):
        _curtain(
            bm, [(x + 0.04 + _pleat(k), sy * (0.53 - 0.0125 * k)) for k in range(21)], (1.0, 0.0)
        )
    box(bm, x - 0.005, 0.0, WIN_Z0, 0.008, 2 * PASS_HALF, WIN_Z1 - WIN_Z0, r=0.002, mat=GLASS)
    yy = PASS_HALF - 0.02
    _window_frame(
        bm,
        [
            (x - 0.02, -yy, WIN_Z0 + 0.02),
            (x - 0.02, -yy, WIN_Z1 - 0.02),
            (x - 0.02, yy, WIN_Z1 - 0.02),
            (x - 0.02, yy, WIN_Z0 + 0.02),
        ],
        (-1.0, 0.0, 0.0),
        "x",
    )
    box(bm, x - 0.02, 0.0, WIN_Z0, 0.04, 0.035, WIN_Z1 - WIN_Z0, r=0.006, mat=GREEN)
    for mz in (1.52,):
        box(bm, x - 0.02, 0.0, mz, 0.04, 2 * PASS_HALF, 0.035, r=0.006, mat=GREEN)
    # check-in shelf on brackets and an open logbook
    box(bm, x - 0.14, 0.0, 0.96, 0.24, 1.18, 0.04, r=0.01, mat=WOOD)
    for sy in (-0.45, 0.45):
        sweep(
            bm,
            0.02,
            0.03,
            [(x - 0.005, sy, 0.78), (x - 0.005, sy, 0.95), (x - 0.22, sy, 0.95)],
            r=0.006,
            up=(0.0, 1.0, 0.0),
            mat=IRON,
        )
    for sy in (-1.0, 1.0):  # two page fans of the logbook
        cbox(
            bm,
            (x - 0.15, -0.12 + sy * 0.065, 1.006),
            (0.16, 0.12, 0.012),
            r=0.005,
            seg=2,
            axes=rot_axes(rx=sy * 4.0, rz=8.0),
            mat=LINEN,
        )
    rod(bm, (x - 0.2, -0.13, 1.03), (x - 0.13, -0.05, 1.03), 0.004, seg=6, mat=IRON)  # pen


def _door(bm) -> None:
    y = DY * 0.5
    xc = (DOOR_X0 + DOOR_X1) * 0.5
    w = DOOR_X1 - DOOR_X0
    x0, x1, z1 = DOOR_X0 + 0.03, DOOR_X1 - 0.03, PLINTH + 2.0
    sweep(
        bm,
        0.06,
        0.07,
        [(x0, y + 0.02, PLINTH), (x0, y + 0.02, z1), (x1, y + 0.02, z1), (x1, y + 0.02, PLINTH)],
        r=0.01,
        up=(0.0, 1.0, 0.0),
        mat=GREEN,
    )
    box(bm, xc, y + 0.0, PLINTH + 0.02, w - 0.14, 0.04, 1.94, r=0.006, mat=WOOD)
    for z0, z1p in ((PLINTH + 0.14, PLINTH + 0.94), (PLINTH + 1.06, PLINTH + 1.86)):
        for sx in (-1.0, 1.0):
            px = xc + sx * 0.18
            box(bm, px, y + 0.022, z0, 0.28, 0.012, z1p - z0, r=0.005, mat=WOOD)
            sweep(
                bm,
                0.012,
                0.01,
                [
                    (px - 0.14, y + 0.03, z0),
                    (px - 0.14, y + 0.03, z1p),
                    (px + 0.14, y + 0.03, z1p),
                    (px + 0.14, y + 0.03, z0),
                ],
                r=0.004,
                up=(0.0, 1.0, 0.0),
                closed=True,
                mat=WOOD,
            )
    lathe(
        bm,
        [(0.004, 0.0), (0.024, 0.0), (0.016, 0.02), (0.022, 0.05), (0.004, 0.058)],
        (DOOR_X0 + 0.12, y + 0.02, PLINTH + 1.0),
        axis=(0.0, 1.0, 0.0),
        seg=12,
        mat=IRON,
    )
    box(bm, xc, y + 0.07, 0.0, w + 0.1, 0.14, PLINTH + 0.01, r=0.01, mat=CONC)  # step


def _lamp(bm, base, axis) -> None:
    ax, ay, _ = axis
    lathe(
        bm,
        [(0.004, 0.0), (0.05, 0.0), (0.05, 0.012), (0.03, 0.02), (0.02, 0.04)],
        base,
        axis=axis,
        seg=16,
        mat=IRON,
    )
    c = (base[0] + ax * 0.09, base[1] + ay * 0.09, base[2] - 0.02)
    lathe(
        bm,
        [
            (0.004, 0.11),
            (0.06, 0.1),
            (0.11, 0.07),
            (0.112, 0.06),
            (0.1, 0.062),
            (0.05, 0.09),
            (0.004, 0.096),
        ],
        (c[0], c[1], c[2] - 0.08),
        seg=24,
        mat=IRON,
    )
    rod(
        bm,
        (base[0] + ax * 0.04, base[1] + ay * 0.04, base[2]),
        (c[0], c[1], c[2] + 0.02),
        0.01,
        seg=8,
        mat=IRON,
    )
    prof = (
        [(0.004, -0.06)]
        + [
            (0.042 * math.sin(math.pi * k / 8.0), -0.018 - 0.042 * math.cos(math.pi * k / 8.0))
            for k in range(1, 8)
        ]
        + [(0.004, 0.024)]
    )
    lathe(bm, prof, c, seg=14, mat=BULB)
    for k in range(4):
        a = math.pi * 0.5 * k
        rod(
            bm,
            (c[0] + 0.05 * math.cos(a), c[1] + 0.05 * math.sin(a), c[2] - 0.0),
            (c[0] + 0.012 * math.cos(a), c[1] + 0.012 * math.sin(a), c[2] - 0.075),
            0.003,
            seg=6,
            mat=IRON,
        )
    ring(bm, 0.048, 0.005, (c[0], c[1], c[2] - 0.03), seg=16, tseg=1, mat=IRON)


def _lamps(bm) -> None:
    _lamp(bm, (-WX * 0.5, 0.0, 2.2), (-1.0, 0.0, 0.0))
    _lamp(bm, ((DOOR_X0 + DOOR_X1) * 0.5, DY * 0.5, 2.27), (0.0, 1.0, 0.0))


def _roof(bm) -> None:
    run_len = EAVE_Y / math.cos(math.radians(PITCH))
    for side in (-1.0, 1.0):
        a = math.radians(PITCH)
        d = (0.0, side * math.cos(a), -math.sin(a))
        n = (0.0, side * math.sin(a), math.cos(a))
        mid = run_len * 0.5
        c = (0.0, d[1] * mid + n[1] * 0.015, RZ + d[2] * mid + n[2] * 0.015)
        cbox(
            bm, c, (2 * ROOF_HX, run_len, 0.03), r=0.008, axes=rot_axes(rx=-PITCH * side), mat=WOOD
        )
        cols = 27
        courses = 8
        step = (run_len - 0.06) / courses
        for k in range(cols):
            x = -ROOF_HX + 0.07 + k * (2 * ROOF_HX - 0.14) / (cols - 1)
            for r_i in range(courses):
                t0, t1 = 0.04 + r_i * step, 0.04 + r_i * step + step + 0.04
                off = 0.03 + 0.034
                p0 = (x, d[1] * t0 + n[1] * off, RZ + d[2] * t0 + n[2] * off)
                p1 = (x, d[1] * t1 + n[1] * off, RZ + d[2] * t1 + n[2] * off)
                rod(bm, p0, p1, 0.04, r1=0.046, seg=8, mat=TILE, ease=0.006)
        # rafter tails under the eave
        for i in range(9):
            x = -WX * 0.5 + 0.15 + i * (WX - 0.3) / 8.0
            t0, t1 = (DY * 0.5 - 0.06) / math.cos(a), run_len - 0.02
            p0 = (x, d[1] * t0 - n[1] * 0.04, RZ + d[2] * t0 - n[2] * 0.04)
            p1 = (x, d[1] * t1 - n[1] * 0.04, RZ + d[2] * t1 - n[2] * 0.04)
            sweep(bm, 0.05, 0.07, [p0, p1], r=0.01, up=n, mat=WOOD, ease=0.006)
        # fascia, gutter and hangers
        ey, ez = d[1] * run_len, RZ + d[2] * run_len
        sweep(
            bm,
            0.03,
            0.12,
            [(-ROOF_HX, ey, ez - 0.02), (ROOF_HX, ey, ez - 0.02)],
            r=0.008,
            up=(0.0, 0.0, 1.0),
            mat=WOOD,
            ease=0.004,
        )
        g = (ey + side * 0.07, ez - 0.07)
        sweep(
            bm,
            0.1,
            0.08,
            [(-ROOF_HX + 0.02, g[0], g[1]), (ROOF_HX - 0.02, g[0], g[1])],
            r=0.035,
            up=(0.0, 0.0, 1.0),
            mat=IRON,
            seg=3,
            ease=0.006,
        )
        for i in range(5):
            x = -ROOF_HX + 0.3 + i * (2 * ROOF_HX - 0.6) / 4.0
            ring(bm, 0.05, 0.006, (x, g[0], g[1]), axis=(1.0, 0.0, 0.0), seg=14, tseg=1, mat=IRON)
    # boarded gables and bargeboards
    for sx in (-1.0, 1.0):
        gx = sx * (WX * 0.5 - 0.03)
        for i in range(23):
            y = -DY * 0.5 + 0.06 + i * 0.12
            top = _roof_z(y) - 0.01
            if top - CORNICE_TOP > 0.02:
                box(bm, gx, y, CORNICE_TOP, 0.03, 0.115, top - CORNICE_TOP, r=0.004, mat=WOOD)
        for side in (-1.0, 1.0):
            bx = sx * (ROOF_HX + 0.015)
            sweep(
                bm,
                0.03,
                0.16,
                [(bx, 0.0, RZ + 0.03), (bx, side * EAVE_Y, _roof_z(EAVE_Y) + 0.03)],
                r=0.008,
                up=(sx, 0.0, 0.0),
                mat=WOOD,
                ease=0.004,
            )
    # ridge roll with end caps
    rz = RZ + 0.1
    rod(
        bm,
        (-ROOF_HX - 0.02, 0.0, rz),
        (ROOF_HX + 0.02, 0.0, rz),
        0.06,
        seg=16,
        mat=TILE,
        ease=0.015,
    )
    for sx in (-1.0, 1.0):
        lathe(
            bm,
            [(0.004, 0.0), (0.066, 0.0), (0.07, 0.014), (0.04, 0.03), (0.004, 0.036)],
            (sx * (ROOF_HX + 0.02), 0.0, rz),
            axis=(sx, 0.0, 0.0),
            seg=16,
            mat=TILE,
        )


def _downspout(bm) -> None:
    run_len = EAVE_Y / math.cos(math.radians(PITCH))
    ez = RZ - math.sin(math.radians(PITCH)) * run_len - 0.07
    x, y = -WX * 0.5 - 0.06, -(EAVE_Y + 0.07)
    pts = [
        (x, y, ez),
        (x, y, ez - 0.12),
        (x, -DY * 0.5 - 0.06, ez - 0.3),
        (x, -DY * 0.5 - 0.06, PLINTH + 0.1),
        (x, -DY * 0.5 - 0.2, PLINTH - 0.03),
    ]
    sweep(bm, 0.07, 0.07, pts, r=0.032, up=(1.0, 0.0, 0.0), mat=IRON, seg=3, ease=0.006)
    for z in (0.7, 1.5):
        ring(bm, 0.04, 0.008, (x, -DY * 0.5 - 0.06, z), seg=12, tseg=1, mat=IRON)
        screw(bm, (x + 0.04, -DY * 0.5 - 0.02, z), (0.0, -1.0, 0.0), 0.005, mat=IRON)


PARTS = [
    Part(
        "",
        SLOTS,
        (_walls, _south_window, _west_window, _door, _lamps, _roof, _downspout),
        uv_scale=0.6,
        sharp_deg=40.0,
    )
]


def build():
    from scenes.vintage_old_school.assets._craft_prop import build_parts

    return build_parts(ASSET_ID, PARTS)


if __name__ == "__main__":
    run(ASSET_ID, PARTS, OUT_BLEND)
