"""Standalone asset builder: ext_window_green_casement (0.14 x 1.80 x 1.80 m).

The green-painted timber window that fills every 1.80 x 1.80 m opening of the long-block facade
in refs/04 (Cam_04 element ``windows``):

* a moulded casing (bead on the inner arris, rebate for the sashes) swept round the opening;
* a transom and a centre mullion; two side-hung casements below, each glazed 2 x 3 with slim
  glazing bars, hung on iron knuckle hinges; a fixed three-light transom sash above;
* glass in every light, then sheer curtains (gathered, wavy cross-section, flared hems) on an
  iron rod, then a dark room backing, so the window reads as a room, not a painted slab.

Frame: exterior face -X like the wall bays; origin at the bottom of the opening. The casing front
is at local x = -0.07, so placing the origin 0.19 m inside the wall face gives a 0.12 m reveal.
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import bmesh  # noqa: E402
import bpy  # noqa: E402

from blender_lib.craft_kit import (  # noqa: E402
    add_loft,
    add_profiled_frame,
    add_rod,
    add_rounded_box,
    ease_polygon_corners,
)
from blender_lib.geo_primitives import build_mesh_object  # noqa: E402
from scenes.vintage_old_school.assets._geo_utils import run_build_and_save  # noqa: E402

ASSET_ID = "ext_window_green_casement"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"

FRAME, GLASS, CURTAIN, ROOM, IRON = 0, 1, 2, 3, 4
W = H = 1.80
X_FRONT = -0.07
CASING = 0.06  # visible casing width
IN_W = W - 2 * CASING  # clear width inside the casing
Z_IN0, Z_IN1 = CASING, H - CASING
TRANSOM_Z, TRANSOM_H = 1.28, 0.06
MULLION_W = 0.06
X_SASH = -0.05  # sash front, 2 cm behind the casing front
AXES = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))
FRAME_AXES = ((0.0, 1.0, 0.0), (0.0, 0.0, 1.0))  # a = +Y, b = +Z -> depth runs +X (inward)


def _casing_profile() -> list[tuple[float, float]]:
    # (s inward from the outer edge, t depth into the wall): flat face, bead on the inner arris,
    # sash rebate behind.
    loop = [
        (0.0, 0.0),
        (0.050, 0.0),
        (0.060, 0.008),
        (0.060, 0.050),
        (0.075, 0.050),
        (0.075, 0.100),
        (0.0, 0.100),
    ]
    return ease_polygon_corners(loop, 0.002)


def _sash_profile() -> list[tuple[float, float]]:
    # Ovolo-ish sticking on the outer inner arris, putty bevel at the glass line.
    loop = [(0.0, 0.0), (0.040, 0.0), (0.050, 0.010), (0.050, 0.045), (0.0, 0.045)]
    return ease_polygon_corners(loop, 0.0018)


def _box(bm, cx, cy, cz, sx, sy, sz, mat, r=0.004):
    add_rounded_box(bm, (cx, cy, cz), AXES, (sx, sy, sz), radius=r, segments=2, mat_idx=mat)


def _sash(bm, y0: float, z0: float, w: float, h: float, cols: int, rows: int) -> None:
    """Glazed sash: profiled frame, glazing bars, one glass pane behind them."""
    stile = 0.05
    add_profiled_frame(bm, (X_SASH, y0, z0), *FRAME_AXES, w, h, _sash_profile(), mat_idx=FRAME)
    gy0, gz0, gw, gh = y0 + stile, z0 + stile, w - 2 * stile, h - 2 * stile
    bar_x = X_SASH + 0.018
    for i in range(1, cols):
        _box(bm, bar_x, gy0 + gw * i / cols, gz0 + gh * 0.5, 0.030, 0.022, gh, FRAME, r=0.003)
    for j in range(1, rows):
        _box(bm, bar_x, gy0 + gw * 0.5, gz0 + gh * j / rows, 0.030, gw, 0.022, FRAME, r=0.003)
    _box(
        bm,
        X_SASH + 0.034,
        gy0 + gw * 0.5,
        gz0 + gh * 0.5,
        0.005,
        gw + 0.01,
        gh + 0.01,
        GLASS,
        0.001,
    )


def _hinges(bm, y: float, z0: float, h: float) -> None:
    for z in (z0 + 0.14, z0 + h - 0.14):
        add_rod(
            bm, (X_SASH - 0.004, y, z - 0.045), (X_SASH - 0.004, y, z + 0.045), 0.007, mat_idx=IRON
        )


def _curtain(bm, y0: float, y1: float, gather_to: float) -> None:
    """Sheer panel: wavy closed strip lofted down the drop; folds tighten toward `gather_to`."""
    x_c, thick, z_top, z_bot = 0.030, 0.0025, Z_IN1 - 0.03, Z_IN0 + 0.04
    nu = 40
    rings = []
    for k, v in enumerate((0.0, 0.25, 0.55, 0.85, 1.0)):
        z = z_top + (z_bot - z_top) * v
        amp = 0.007 + 0.006 * v  # the hem flares
        front, back = [], []
        for i in range(nu + 1):
            u = i / nu
            y = y0 + (y1 - y0) * u
            pull = abs(y - gather_to) / abs(y1 - y0)  # folds bunch near the parting side
            phase = 2 * math.pi * (u * 7.0 + 0.15 * k)
            x = x_c + amp * (1.2 - 0.6 * pull) * math.sin(phase)
            front.append((x, y, z))
            back.append((x + thick, y, z))
        rings.append(front + back[::-1])
    add_loft(bm, rings, cap=True, mat_idx=CURTAIN)


def build() -> bpy.types.Object:
    bm = bmesh.new()
    y_l, y_r = -IN_W * 0.5, IN_W * 0.5

    # Casing round the whole opening.
    add_profiled_frame(
        bm, (X_FRONT, -W * 0.5, 0.0), *FRAME_AXES, W, H, _casing_profile(), mat_idx=FRAME
    )
    # Transom with a weather nosing, centre mullion below it.
    _box(bm, -0.018, 0.0, TRANSOM_Z, 0.095, IN_W + 0.01, TRANSOM_H, FRAME)
    _box(bm, X_FRONT + 0.006, 0.0, TRANSOM_Z + 0.022, 0.022, IN_W, 0.022, FRAME, r=0.006)
    m_z0, m_z1 = Z_IN0, TRANSOM_Z - TRANSOM_H * 0.5
    _box(bm, -0.018, 0.0, 0.5 * (m_z0 + m_z1), 0.095, MULLION_W, m_z1 - m_z0, FRAME)

    # Two casements (2 x 3 lights) on hinges at the outer stiles.
    gap = 0.004
    cw = (IN_W - MULLION_W) * 0.5 - 2 * gap
    ch = m_z1 - m_z0 - 2 * gap
    _sash(bm, y_l + gap, m_z0 + gap, cw, ch, 2, 3)
    _sash(bm, MULLION_W * 0.5 + gap, m_z0 + gap, cw, ch, 2, 3)
    _hinges(bm, y_l + 0.012, m_z0, ch)
    _hinges(bm, y_r - 0.012, m_z0, ch)
    # Fixed three-light transom sash.
    t_z0 = TRANSOM_Z + TRANSOM_H * 0.5
    _sash(bm, y_l + gap, t_z0 + gap, IN_W - 2 * gap, Z_IN1 - t_z0 - 2 * gap, 3, 1)

    # Sheer curtains parted at the middle, on an iron rod; dark room behind.
    _curtain(bm, y_l + 0.01, -0.22, gather_to=-0.22)
    _curtain(bm, 0.22, y_r - 0.01, gather_to=0.22)
    add_rod(bm, (0.045, y_l, Z_IN1 - 0.015), (0.045, y_r, Z_IN1 - 0.015), 0.008, mat_idx=IRON)
    _box(bm, 0.062, 0.0, H * 0.5, 0.006, IN_W, Z_IN1 - Z_IN0, ROOM, r=0.001)

    return build_mesh_object(
        ASSET_ID,
        bm,
        [
            "SLOT_DADO_GREEN",
            "SLOT_GLASS_CLEAR",
            "SLOT_FABRIC_CURTAIN",
            "SLOT_WALL_PLASTER",
            "SLOT_METAL_IRON",
        ],
        uv_scale=1.0,
        smooth_shading=True,
        add_weighted_normals=True,
        auto_sharp_angle_deg=50.0,
    )


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
