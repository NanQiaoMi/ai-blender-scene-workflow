"""Standalone asset builder: arch_corridor_exit_double_door (1.60 x 0.24 x 2.35 m), craft_kit.

Corridor-end double exit door in the XZ plane: full-depth timber jambs and head with a
moulded architrave on both faces and a hardwood threshold, two leaves with eased stiles and
rails, a fielded lower panel with a bead frame, four glazed panes per leaf behind muntins and
glazing beads, three barrel hinges per leaf, a meeting-stile astragal and vertical pull bars on
stand-offs. Origin bottom-centre. Slots: 0 = desk wood, 1 = clear glass.
Keeps ``PIVOT_DOOR_HINGE`` at the left jamb.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scenes.vintage_old_school.assets._craft_prop import (  # noqa: E402
    Part,
    Pivot,
    box,
    cbox,
    lathe,
    rod,
    run,
    sweep,
)

ASSET_ID = "arch_corridor_exit_double_door"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"
SLOTS = ["SLOT_WOOD_DESK", "SLOT_GLASS_CLEAR"]
WX, DY, HZ = 1.60, 0.24, 2.35
JAMB = 0.075
LEAF_T = 0.055
LEAF_W = (WX - 2 * JAMB - 0.012) * 0.5
LEAF_H = HZ - JAMB - 0.012
PANEL_TOP = 0.92
WOOD, GLASS = 0, 1
PIVOTS = (Pivot("PIVOT_DOOR_HINGE", (-0.78, 0.0, 1.15)),)


def _frame(bm) -> None:
    for sx in (-1.0, 1.0):
        box(bm, sx * (WX * 0.5 - JAMB * 0.5 - 0.02), 0.0, 0.0, JAMB, DY - 0.05, HZ - 0.02, r=0.006)
    box(bm, 0.0, 0.0, HZ - JAMB - 0.02, WX - 0.04, DY - 0.05, JAMB, r=0.006)
    box(bm, 0.0, 0.0, 0.0, WX - 0.2, DY - 0.03, 0.018, r=0.005)  # threshold
    # architrave on both faces: open mitred sweep up-across-down
    for fy in (-1.0, 1.0):
        y = fy * (DY * 0.5 - 0.012)
        x = WX * 0.5 - 0.035
        path = [(-x, y, 0.0), (-x, y, HZ - 0.035), (x, y, HZ - 0.035), (x, y, 0.0)]
        sweep(bm, 0.07, 0.024, path, r=0.008, up=(0.0, fy, 0.0), seg=3)
        for sx in (-1.0, 1.0):  # plinth blocks
            box(bm, sx * x, y, 0.0, 0.082, 0.03, 0.16, r=0.005)


def _leaf_x(side: float) -> float:
    return side * (LEAF_W * 0.5 + 0.006)


def _leaves(bm) -> None:
    for side in (-1.0, 1.0):
        lx = _leaf_x(side)
        z0 = 0.02
        for s in (-1.0, 1.0):  # stiles
            box(bm, lx + s * (LEAF_W * 0.5 - 0.05), 0.0, z0, 0.1, LEAF_T, LEAF_H - z0, r=0.005)
        rails = ((z0, 0.2), (PANEL_TOP - 0.1, 0.1), (LEAF_H - 0.12, 0.12))
        for rz, rh in rails:
            box(bm, lx, 0.0, rz, LEAF_W - 0.19, LEAF_T, rh, r=0.005)
        # fielded lower panel with a bead frame on both faces
        pz0, pz1 = z0 + 0.2, PANEL_TOP - 0.1
        box(bm, lx, 0.0, pz0, LEAF_W - 0.2, 0.026, pz1 - pz0, r=0.003)
        for fy in (-1.0, 1.0):
            box(bm, lx, fy * 0.016, pz0 + 0.05, LEAF_W - 0.3, 0.012, pz1 - pz0 - 0.1, r=0.006)
            bw, bh = LEAF_W - 0.2, pz1 - pz0
            x0, x1 = lx - bw * 0.5 + 0.008, lx + bw * 0.5 - 0.008
            bead = [
                (x0, fy * 0.02, pz0 + 0.008),
                (x0, fy * 0.02, pz0 + bh - 0.008),
                (x1, fy * 0.02, pz0 + bh - 0.008),
                (x1, fy * 0.02, pz0 + 0.008),
            ]
            sweep(bm, 0.014, 0.012, bead, r=0.005, up=(0.0, fy, 0.0), closed=True)


def _glazing(bm) -> None:
    gz0, gz1 = PANEL_TOP, LEAF_H - 0.12
    gw = LEAF_W - 0.19
    for side in (-1.0, 1.0):
        lx = _leaf_x(side)
        box(bm, lx, 0.0, gz0, gw - 0.01, 0.008, gz1 - gz0, r=0.001, mat=GLASS)
        box(bm, lx, 0.0, gz0, 0.028, 0.04, gz1 - gz0, r=0.004)  # muntins
        box(bm, lx, 0.0, (gz0 + gz1) * 0.5 - 0.014, gw, 0.04, 0.028, r=0.004)
        for fy in (-1.0, 1.0):  # glazing beads
            x0, x1 = lx - gw * 0.5 + 0.006, lx + gw * 0.5 - 0.006
            path = [
                (x0, fy * 0.022, gz0 + 0.006),
                (x0, fy * 0.022, gz1 - 0.006),
                (x1, fy * 0.022, gz1 - 0.006),
                (x1, fy * 0.022, gz0 + 0.006),
            ]
            sweep(bm, 0.012, 0.01, path, r=0.004, up=(0.0, fy, 0.0), closed=True)


def _hardware(bm) -> None:
    for side in (-1.0, 1.0):
        lx = _leaf_x(side)
        hx = side * (WX * 0.5 - JAMB - 0.024)
        for hz in (0.32, 1.18, 2.0):  # barrel hinges on the jamb side
            lathe(
                bm,
                [(0.008, 0.0), (0.009, 0.006), (0.009, 0.104), (0.006, 0.11)],
                (hx, -LEAF_T * 0.5 - 0.006, hz),
                seg=10,
            )
        # pull bar on stand-offs, room side
        px = lx - side * (LEAF_W * 0.32)
        for pz in (0.94, 1.2):
            rod(bm, (px, -LEAF_T * 0.5, pz), (px, -LEAF_T * 0.5 - 0.05, pz), 0.008, seg=10)
        rod(
            bm,
            (px, -LEAF_T * 0.5 - 0.05, 0.9),
            (px, -LEAF_T * 0.5 - 0.05, 1.24),
            0.012,
            seg=12,
            ease=0.006,
        )
    # meeting-stile astragal
    cbox(
        bm,
        (0.0, -LEAF_T * 0.5 - 0.006, LEAF_H * 0.5 + 0.01),
        (0.036, 0.012, LEAF_H - 0.03),
        r=0.005,
    )


PARTS = [Part("", SLOTS, (_frame, _leaves, _glazing, _hardware), uv_scale=1.0)]


def build():
    from scenes.vintage_old_school.assets._craft_prop import build_parts

    return build_parts(ASSET_ID, PARTS, PIVOTS)


if __name__ == "__main__":
    run(ASSET_ID, PARTS, OUT_BLEND, PIVOTS)
