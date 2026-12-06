"""Standalone asset builder: arch_teacher_dais_steps (4.60 x 1.50 x 0.26 m).

Gate 3 rebuild (docs/DETAIL_BUDGET.md): the two-tier timber teacher's dais as carpentry
instead of four boxes and a row of planks —

* a lower step and a raised platform (recessed 0.28 m at the front and 0.25 m at each side),
  open at the back where they meet the blackboard wall;
* riser boards on the front and both ends with a shadow-gap toe recess and a cove under the
  nosing, mitred round the corners;
* bullnosed nosings, mitred round three sides of each tier;
* cupped tongue-and-groove deck boards with staggered heading joints and cut-nail heads over
  the joists; plain tread boards on the lower step.

Single SLOT_WOOD_FLOOR slot as before. Origin bottom-centre; the front faces -Y (the class),
the back (+Y) stands against the front wall.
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
    add_lathe_axis,
    add_rounded_box,
    add_sweep,
    dome_profile,
    ease_polygon_corners,
)
from blender_lib.geo_primitives import build_mesh_object  # noqa: E402
from scenes.vintage_old_school.assets._geo_utils import run_build_and_save  # noqa: E402

ASSET_ID = "arch_teacher_dais_steps"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"
SLOTS = ["SLOT_WOOD_FLOOR"]

WX, DY, HZ = 4.60, 1.50, 0.26
Y_BACK = DY / 2
NOSE = 0.015  # nosing overhang past the riser face
NOSE_IN = 0.080  # nosing depth behind the riser face
# Lower step: riser faces and tread.
L_X, L_Y = WX / 2 - NOSE, -DY / 2 + NOSE
L_TREAD, L_T = 0.110, 0.022
# Upper platform.
U_X, U_Y = WX / 2 - 0.25 - NOSE, -DY / 2 + 0.28 + NOSE
U_Z0 = L_TREAD + L_T
U_DECK, U_T = 0.235, 0.025
JOIST = 0.60
AXES = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))
UP = (0.0, 0.0, 1.0)


def riser_section(h: float) -> list[tuple[float, float]]:
    """s outward from the riser face, t = height; toe recess at the floor, cove under the nose."""
    pts = [
        (-0.020, 0.0),
        (-0.010, 0.0),
        (-0.010, 0.014),
        (-0.003, 0.016),
        (0.0, 0.020),
        (0.0, h - 0.010),
    ]
    for k in range(1, 7):  # cove: centre outside the material
        a = math.pi - (math.pi / 2) * k / 6
        pts.append((0.010 + 0.010 * math.cos(a), h - 0.010 + 0.010 * math.sin(a)))
    pts.append((-0.020, h))
    return ease_polygon_corners(pts, 0.0012)


def nosing_section(t: float) -> list[tuple[float, float]]:
    """Bullnose: s outward (NOSE past the riser face), t = thickness."""
    r = t / 2
    pts = [(-NOSE_IN, 0.0), (NOSE - r, 0.0)]
    for k in range(1, 12):
        a = -math.pi / 2 + math.pi * k / 12
        pts.append((NOSE - r + r * math.cos(a), r + r * math.sin(a)))
    pts += [(NOSE - r, t), (-NOSE_IN, t)]
    return ease_polygon_corners(pts, 0.0008)


def board_section(w: float, t: float, cup: float = 0.0008) -> list[tuple[float, float]]:
    """Deck board centred on s = 0: eased arrises, slightly cupped face."""
    hw = w / 2
    pts = [(-hw + 0.001, 0.0), (hw - 0.001, 0.0), (hw, 0.002), (hw, t - 0.003)]
    for k in range(9):
        s = (hw - 0.0025) * (1 - 2 * k / 8)
        pts.append((s, t - cup * (1 - (s / hw) ** 2)))
    pts += [(-hw, t - 0.003), (-hw, 0.002)]
    return ease_polygon_corners(pts, 0.0007)


def _u_path(x: float, y: float, z: float, step: float = 0.40) -> list[tuple[float, float, float]]:
    """Back-left -> front-left -> front-right -> back-right (s points outward everywhere)."""

    def seg(a, b):
        n = max(1, round(math.dist(a, b) / step))
        return [(a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n, z) for k in range(n)]

    corners = [(-x, Y_BACK), (-x, y), (x, y), (x, Y_BACK)]
    pts = []
    for a, b in zip(corners, corners[1:], strict=False):
        pts += seg(a, b)
    return pts + [(x, Y_BACK, z)]


def _tier(bm, x: float, y: float, z0: float, z_tread: float, t: float) -> None:
    add_rounded_box(
        bm,
        (0.0, (y + Y_BACK) / 2 + 0.010, (z0 + z_tread) / 2),
        AXES,
        (2 * x - 0.030, Y_BACK - y - 0.020, z_tread - z0 - 0.002),
        radius=0.003,
        segments=1,
    )
    add_sweep(bm, riser_section(z_tread - z0), _u_path(x, y, z0))
    add_sweep(bm, nosing_section(t), _u_path(x, y, z_tread))


def _board_run(bm, w: float, t: float, path_pts: list[tuple[float, float, float]]) -> None:
    add_sweep(bm, board_section(w, t), path_pts, up=UP, end_ease=0.003)


def _x_boards(
    bm,
    y0: float,
    y1: float,
    x0: float,
    x1: float,
    z: float,
    t: float,
    n: int,
    *,
    nails: bool,
    seed: int,
) -> None:
    """n boards along X between y0..y1, each in two lengths with a staggered heading joint."""
    w = (y1 - y0) / n
    nail = dome_profile(0.0042, 0.0012, samples=2)
    for i in range(n):
        yc = y0 + w * (i + 0.5)
        frac = 0.30 + 0.40 * ((i * 0.618 + seed * 0.37) % 1.0)
        xj = x0 + (x1 - x0) * frac
        xj = x0 + JOIST * max(1, round((xj - x0) / JOIST))  # joints land on a joist
        for a, b in ((x0, xj - 0.001), (xj + 0.001, x1)):
            if b - a < 0.05:
                continue
            m = max(1, round((b - a) / 0.5))
            _board_run(bm, w - 0.003, t, [(a + (b - a) * k / m, yc, z) for k in range(m + 1)])
        if nails:
            xs = [x0 + JOIST * k for k in range(1, int((x1 - x0) / JOIST) + 1)]
            for xn in xs:
                for dx in (-0.022, 0.022) if abs(xn - xj) < 1e-6 else (0.0,):
                    add_lathe_axis(
                        bm,
                        nail,
                        origin=(xn + dx, yc + 0.18 * w, z + t - 0.0004),
                        axis=UP,
                        segments=8,
                    )


def _treads(bm) -> None:
    # Lower step: front strip along X, end strips along Y.
    _x_boards(bm, L_Y + NOSE_IN, U_Y, -U_X, U_X, L_TREAD, L_T - 0.002, 2, nails=True, seed=1)
    w = L_X - NOSE_IN - U_X
    for sx in (-1.0, 1.0):
        xc = sx * (U_X + w / 2)
        ys = [L_Y + NOSE_IN + (Y_BACK - L_Y - NOSE_IN) * k / 3 for k in range(4)]
        _board_run(bm, w - 0.003, L_T - 0.002, [(xc, y, L_TREAD) for y in ys])
    # Platform deck.
    x0, x1 = -U_X + NOSE_IN, U_X - NOSE_IN
    _x_boards(bm, U_Y + NOSE_IN, Y_BACK, x0, x1, U_DECK, U_T - 0.0015, 9, nails=True, seed=4)


def build() -> bpy.types.Object:
    bm = bmesh.new()
    _tier(bm, L_X, L_Y, 0.0, L_TREAD, L_T)
    _tier(bm, U_X, U_Y, U_Z0, U_DECK, U_T)
    _treads(bm)
    return build_mesh_object(
        ASSET_ID,
        bm,
        SLOTS,
        uv_scale=0.8,
        smooth_shading=True,
        add_weighted_normals=True,
        auto_sharp_angle_deg=50.0,
    )


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
