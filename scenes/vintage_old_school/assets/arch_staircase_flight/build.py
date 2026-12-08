"""Standalone asset builder: arch_staircase_flight (2.80 x 3.55 x 7.20 m stairwell), craft_kit.

Terrazzo dog-leg stair in its own stairwell: a 12-riser lower flight on -X climbing +Y to a
half landing, an 8-riser return flight on +X climbing back to L2, each step a concrete block
under a terrazzo tread with a rounded bullnose; sloped concrete strings on the open sides and
wall strings on the dado; the green-dado / plaster side and north walls with dado rails and
skirtings; the tall north landing window with its moulded frame, deep sill, mullions and
transoms; and the ceiling slab with a cove cornice. Layout matches the old build so the
handrail and the corridor still line up. Origin bottom-centre.
Slots: 0 = terrazzo, 1 = aged concrete, 2 = wall plaster, 3 = green dado, 4 = clear glass.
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
    run,
    sweep,
)

ASSET_ID = "arch_staircase_flight"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"
SLOTS = [
    "SLOT_TERRAZZO_FLOOR",
    "SLOT_CONCRETE_AGED",
    "SLOT_WALL_PLASTER",
    "SLOT_DADO_GREEN",
    "SLOT_GLASS_CLEAR",
]
TERRAZZO, CONCRETE, PLASTER, DADO, GLASS = range(5)
WX, DY = 2.40, 3.20
WALL_T = 0.20
FLIGHT_W = WX * 0.48
LOW_N, LOW_D, LOW_H = 12, 2.25 / 12, 2.04 / 12
UP_N, UP_D, UP_H = 8, 0.24, 0.19
LAND_Y0, LAND_Y1 = 0.64, 1.60
NY = DY * 0.5 + WALL_T * 0.5  # north wall centre
WIN_W, WIN_Z0, WIN_Z1 = WX - 0.68, 2.35, 4.35
CEIL_Z = 7.0


def _nosing(bm, x0, x1, y, z) -> None:
    sweep(bm, 0.036, 0.034, [(x0, y, z), (x1, y, z)], r=0.014, mat=TERRAZZO, ease=0.004, seg=3)


def _lower_flight(bm) -> None:
    cx = -WX * 0.25
    for i in range(LOW_N):
        sy = -DY * 0.5 + (i + 0.5) * LOW_D
        sz = i * LOW_H
        z0 = max(0.0, sz - 0.18)
        box(bm, cx, sy, z0, FLIGHT_W, LOW_D + 0.02, sz + LOW_H - 0.032 - z0, r=0.01, mat=CONCRETE)
        box(
            bm,
            cx,
            sy - 0.012,
            sz + LOW_H - 0.032,
            FLIGHT_W - 0.01,
            LOW_D + 0.028,
            0.032,
            r=0.006,
            mat=TERRAZZO,
        )
        yf = sy - (LOW_D + 0.028) * 0.5 - 0.012
        _nosing(
            bm,
            cx - FLIGHT_W * 0.5 + 0.01,
            cx + FLIGHT_W * 0.5 - 0.01,
            yf + 0.012,
            sz + LOW_H - 0.017,
        )


def _landing(bm) -> None:
    yc, dyl = (LAND_Y0 + LAND_Y1) * 0.5, LAND_Y1 - LAND_Y0
    box(bm, 0.0, yc, 1.88, WX, dyl, 0.17, r=0.012, mat=CONCRETE)
    box(bm, 0.0, yc, 2.05, WX - 0.01, dyl - 0.01, 0.035, r=0.006, mat=TERRAZZO)
    _nosing(bm, -WX * 0.5 + 0.02, WX * 0.5 - 0.02, LAND_Y0 + 0.006, 2.068)
    # skirting round the landing on the north wall
    sweep(
        bm,
        0.024,
        0.12,
        [(-WX * 0.5 + 0.02, LAND_Y1 - 0.012, 2.145), (WX * 0.5 - 0.02, LAND_Y1 - 0.012, 2.145)],
        r=0.008,
        mat=DADO,
        ease=0.004,
        seg=3,
    )
    # landing beam under the front edge
    box(bm, 0.0, LAND_Y0 + 0.09, 1.6, WX, 0.18, 0.28, r=0.012, mat=CONCRETE)


def _upper_flight(bm) -> None:
    cx = WX * 0.25
    for i in range(UP_N):
        sy = 0.62 - (i + 0.5) * UP_D
        sz = 2.08 + i * UP_H
        box(bm, cx, sy, sz - 0.12, FLIGHT_W, UP_D + 0.02, 0.28, r=0.01, mat=CONCRETE)
        box(bm, cx, sy, sz + 0.16, FLIGHT_W - 0.01, UP_D + 0.03, 0.03, r=0.006, mat=TERRAZZO)
        _nosing(
            bm,
            cx - FLIGHT_W * 0.5 + 0.01,
            cx + FLIGHT_W * 0.5 - 0.01,
            sy + (UP_D + 0.03) * 0.5 - 0.006,
            sz + 0.175,
        )
    # sloped waist slab (soffit) under the return flight
    ya, yb = 0.62, 0.62 - UP_N * UP_D
    sweep(
        bm,
        FLIGHT_W - 0.02,
        0.12,
        [(cx, ya, 1.98), (cx, yb + 0.12, 1.98 + UP_N * UP_H)],
        r=0.03,
        mat=CONCRETE,
        ease=0.01,
        seg=3,
    )


def _strings(bm) -> None:
    # sloped concrete strings on the open (well) side of each flight
    y0, y1 = -DY * 0.5 - 0.02, LAND_Y0 + 0.02
    x = -WX * 0.25 + FLIGHT_W * 0.5 + 0.03
    sweep(bm, 0.06, 0.34, [(x, y0, 0.2), (x, y1, 2.04 + 0.03)], r=0.012, mat=CONCRETE, ease=0.008)
    x = WX * 0.25 - FLIGHT_W * 0.5 - 0.03
    ya, yb = 0.64, 0.62 - UP_N * UP_D
    sweep(
        bm,
        0.06,
        0.34,
        [(x, ya, 2.15), (x, yb, 2.08 + UP_N * UP_H + 0.12)],
        r=0.012,
        mat=CONCRETE,
        ease=0.008,
    )
    # wall strings (skirting along the pitch) on the dado
    xw = -WX * 0.5 + 0.012
    sweep(
        bm,
        0.024,
        0.16,
        [(xw, y0 + 0.02, 0.12), (xw, y1, 2.04 + 0.1)],
        r=0.008,
        mat=DADO,
        ease=0.004,
    )
    xw = WX * 0.5 - 0.012
    sweep(
        bm,
        0.024,
        0.16,
        [(xw, ya, 2.24), (xw, yb, 2.08 + UP_N * UP_H + 0.18)],
        r=0.008,
        mat=DADO,
        ease=0.004,
    )


def _walls(bm) -> None:
    for sx in (-WX * 0.5 - WALL_T * 0.5, WX * 0.5 + WALL_T * 0.5):
        box(bm, sx, 0.0, 0.0, WALL_T, DY + 0.24, 2.25, r=0.012, mat=DADO)
        box(bm, sx, 0.0, 2.25, WALL_T, DY + 0.24, 4.95, r=0.012, mat=PLASTER)
    wide = WX + 2 * WALL_T
    box(bm, 0.0, NY, 0.0, wide, WALL_T, WIN_Z0, r=0.012, mat=DADO)
    box(bm, 0.0, NY, WIN_Z1, wide, WALL_T, 7.2 - WIN_Z1, r=0.012, mat=PLASTER)
    for sx in (-WX * 0.5 + 0.16, WX * 0.5 - 0.16):
        box(bm, sx, NY, WIN_Z0, 0.36, WALL_T, WIN_Z1 - WIN_Z0, r=0.01, mat=PLASTER)
    # dado rails and skirtings on the inner faces
    yi = DY * 0.5
    for sx in (-1.0, 1.0):
        x = sx * (WX * 0.5 - 0.014)
        sweep(
            bm,
            0.028,
            0.05,
            [(x, -DY * 0.5 - 0.1, 2.25), (x, yi - 0.03, 2.25)],
            r=0.01,
            mat=DADO,
            ease=0.004,
        )
    sweep(
        bm,
        0.028,
        0.05,
        [
            (-WX * 0.5 + 0.03, yi - 0.014, WIN_Z0 - 0.06),
            (WX * 0.5 - 0.03, yi - 0.014, WIN_Z0 - 0.06),
        ],
        r=0.01,
        mat=DADO,
        ease=0.004,
    )
    x = WX * 0.5 - 0.012
    sweep(
        bm, 0.024, 0.14, [(x, -DY * 0.5 - 0.1, 0.07), (x, 0.4, 0.07)], r=0.008, mat=DADO, ease=0.004
    )


def _window(bm) -> None:
    yi = DY * 0.5
    box(bm, 0.0, NY, WIN_Z0, WIN_W, 0.01, WIN_Z1 - WIN_Z0, r=0.002, mat=GLASS)
    for mx in (-0.42, 0.0, 0.42):
        box(bm, mx, NY, WIN_Z0, 0.04, 0.07, WIN_Z1 - WIN_Z0, r=0.008, mat=DADO)
    for mz in (2.85, 3.35, 3.85):
        cbox(bm, (0.0, NY, mz + 0.018), (WIN_W, 0.07, 0.036), r=0.008, mat=DADO)
    # moulded frame round the opening (room face) and outside casing
    x0, x1 = -WIN_W * 0.5 - 0.02, WIN_W * 0.5 + 0.02
    for y, up in ((yi - 0.016, (0.0, -1.0, 0.0)), (yi + WALL_T + 0.016, (0.0, 1.0, 0.0))):
        path = [
            (x0, y, WIN_Z0 - 0.02),
            (x0, y, WIN_Z1 + 0.02),
            (x1, y, WIN_Z1 + 0.02),
            (x1, y, WIN_Z0 - 0.02),
        ]
        sweep(bm, 0.07, 0.032, path, r=0.012, up=up, mat=DADO, closed=True, seg=3)
    # deep sill projecting into the landing, with a drip under it
    box(bm, 0.0, yi + 0.02, WIN_Z0 - 0.045, WIN_W + 0.16, 0.3, 0.045, r=0.012, mat=CONCRETE)
    cbox(bm, (0.0, yi - 0.1, WIN_Z0 - 0.07), (WIN_W + 0.08, 0.04, 0.03), r=0.008, mat=CONCRETE)


def _ceiling(bm) -> None:
    box(bm, 0.0, 0.0, CEIL_Z, WX + 2 * WALL_T, DY + 0.30, 0.20, r=0.012, mat=PLASTER)
    xi, ys, yn = WX * 0.5 - 0.04, -DY * 0.5 - 0.1, DY * 0.5 - 0.04
    path = [
        (-xi, ys, CEIL_Z - 0.05),
        (-xi, yn, CEIL_Z - 0.05),
        (xi, yn, CEIL_Z - 0.05),
        (xi, ys, CEIL_Z - 0.05),
    ]
    sweep(bm, 0.08, 0.1, path, r=0.035, mat=PLASTER, ease=0.006, seg=4)
    # pendant rose for the stairwell lamp
    cbox(bm, (0.0, 0.2, CEIL_Z - 0.015), (0.22, 0.22, 0.03), r=0.012, mat=PLASTER)


PARTS = [
    Part(
        "",
        SLOTS,
        (_lower_flight, _landing, _upper_flight, _strings, _walls, _window, _ceiling),
        uv_scale=0.55,
    ),
]


def build():
    from scenes.vintage_old_school.assets._craft_prop import build_parts

    return build_parts(ASSET_ID, PARTS)


if __name__ == "__main__":
    run(ASSET_ID, PARTS, OUT_BLEND)
