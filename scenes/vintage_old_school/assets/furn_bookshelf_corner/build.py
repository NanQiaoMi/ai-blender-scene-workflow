"""Standalone asset builder: furn_bookshelf_corner (0.96 x 0.38 x 1.78 m).

Gate 3 rebuild (docs/DETAIL_BUDGET.md): a joiner-built classroom bookcase full of real
books instead of slabs and box "books" —

* eased side panels, tongue-and-groove boarded back, top board with an ogee cornice
  returned round three sides, coved plinth moulding;
* five shelves with a rounded nosing;
* books swept from a bookbinder's section: rounded spine, swelled shoulders, cover boards
  overhanging a recessed fore-edge; a few lean, one shelf has a lying stack.

Single SLOT_WOOD_DESK slot as before. Origin bottom-centre, open front toward -Y.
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
    add_rounded_box,
    add_sweep,
    ease_polygon_corners,
    molding_profile,
)
from blender_lib.geo_primitives import build_mesh_object  # noqa: E402
from scenes.vintage_old_school.assets._geo_utils import run_build_and_save  # noqa: E402

ASSET_ID = "furn_bookshelf_corner"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"
SLOTS = ["SLOT_WOOD_DESK"]

WX, DY, HZ = 0.96, 0.38, 1.78
SIDE_T = 0.026
TOP_T = 0.026
CORNICE = 0.016  # cornice projection beyond the carcass
HX, HY = WX / 2 - CORNICE, DY / 2 - CORNICE  # carcass half size
X_AXIS, Y_AXIS, Z_AXIS = (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)
FRONT = (0.0, -1.0, 0.0)
SHELF_ZS = (0.080, 0.420, 0.760, 1.100, 1.440)
SHELF_T = 0.022
INNER = HX - SIDE_T  # inner half width


def _carcass(bm) -> None:
    for sx in (-1.0, 1.0):
        add_rounded_box(
            bm,
            (sx * (HX - SIDE_T / 2), 0.0, (HZ - TOP_T) / 2),
            (X_AXIS, Y_AXIS, Z_AXIS),
            (SIDE_T, 2 * HY, HZ - TOP_T),
            radius=0.004,
            segments=2,
        )
    # Tongue-and-groove boarded back: six boards with eased (V-jointed) edges.
    n = 6
    bw = 2 * INNER / n
    for i in range(n):
        x = -INNER + bw * (i + 0.5)
        add_rounded_box(
            bm,
            (x, HY - 0.007, (HZ - TOP_T) / 2 + 0.03),
            (X_AXIS, Y_AXIS, Z_AXIS),
            (bw - 0.001, 0.012, HZ - TOP_T - 0.06),
            radius=0.0025,
            segments=2,
        )
    # Top board and an ogee cornice returned round the front and both ends.
    add_rounded_box(
        bm,
        (0.0, 0.0, HZ - TOP_T / 2),
        (X_AXIS, Y_AXIS, Z_AXIS),
        (2 * HX + 0.004, 2 * HY + 0.004, TOP_T),
        radius=0.004,
        segments=2,
    )
    path = [
        (-HX, HY, HZ - TOP_T - 0.050),
        (-HX, -HY, HZ - TOP_T - 0.050),
        (HX, -HY, HZ - TOP_T - 0.050),
        (HX, HY, HZ - TOP_T - 0.050),
    ]
    add_sweep(
        bm,
        molding_profile("ogee", CORNICE, 0.050 + TOP_T, samples=10),
        path,
        up=Z_AXIS,
        end_ease=0.0,
    )
    # Coved plinth moulding at the foot (front and ends).
    path = [(-HX, HY, 0.0), (-HX, -HY, 0.0), (HX, -HY, 0.0), (HX, HY, 0.0)]
    add_sweep(bm, molding_profile("cove", 0.012, 0.075, samples=8), path, up=Z_AXIS)


def shelf_section() -> list[tuple[float, float]]:
    """s toward the front (-Y) from the back panel, t = height; rounded nosing at the front."""
    d = 2 * HY - 0.014
    pts = [(0.0, 0.0), (d - 0.006, 0.0)]
    for k in range(1, 8):
        a = -math.pi / 2 + math.pi * k / 8
        pts.append((d - 0.011 + 0.011 * math.cos(a), SHELF_T / 2 + SHELF_T / 2 * math.sin(a)))
    pts += [(d - 0.006, SHELF_T), (0.0, SHELF_T)]
    return ease_polygon_corners(pts, 0.0015)


def _shelves(bm) -> None:
    for z in SHELF_ZS:
        path = [(-INNER, HY - 0.014, z), (INNER, HY - 0.014, z)]
        add_sweep(bm, shelf_section(), path, up=Z_AXIS, end_ease=0.0)


def book_section(w: float, d: float) -> list[tuple[float, float]]:
    """(s = across the book, t = toward the spine/front): bookbinder's cross-section."""
    hw = w / 2
    sq = 0.0022  # cover board / square
    pts = []
    for k in range(9):  # rounded spine, bulging past the boards
        a = math.pi * k / 8
        pts.append((hw * math.cos(a), d / 2 + 0.0035 * math.sin(a)))
    # Left board: swelled shoulder near the spine, then flat back to the fore-edge overhang.
    pts += [
        (-hw - 0.0006, d / 2 - 0.010),
        (-hw + 0.0005, d / 2 - 0.016),
        (-hw + 0.0025, d / 2 - 0.040),
        (-hw + 0.0025, -d / 2),
        (-hw + sq + 0.0012, -d / 2),
        (-hw + sq + 0.0012, -d / 2 + 0.003),
        (hw - sq - 0.0012, -d / 2 + 0.003),
        (hw - sq - 0.0012, -d / 2),
        (hw - 0.0025, -d / 2),
        (hw - 0.0025, d / 2 - 0.040),
        (hw - 0.0005, d / 2 - 0.016),
        (hw + 0.0006, d / 2 - 0.010),
    ]
    return ease_polygon_corners(pts, 0.0007)


def _book(bm, x: float, z: float, w: float, d: float, h: float, lean_deg: float = 0.0) -> None:
    a = math.radians(lean_deg)
    y = -HY + 0.012 + d / 2 + 0.004  # spines just behind the shelf nosing line
    top = (x + h * math.sin(a), y, z + h * math.cos(a))
    path = [(x, y, z), ((x + top[0]) / 2, y, (z + top[2]) / 2), top]
    # Path +Z with up = -Y: s -> +X (across), t -> -Y (spine at the front).
    add_sweep(bm, book_section(w, d), path, up=FRONT, end_ease=0.0012)


def _lying_stack(bm, x0: float, z: float) -> None:
    zc = z
    for w, d, ln, dx in (
        (0.032, 0.19, 0.25, 0.0),
        (0.024, 0.17, 0.23, 0.012),
        (0.028, 0.18, 0.21, -0.006),
    ):
        zc += w / 2
        y = -HY + 0.012 + d / 2 + 0.004
        p0, p1 = (x0 + dx - ln / 2, y, zc), (x0 + dx + ln / 2, y, zc)
        # Path +X with up = -Z maps s -> +Y, t -> -Z, so (s, t) = (-spine, -across) puts
        # the spine toward the room (-Y) and the book's thickness vertical.
        sec = [(-t, -s) for s, t in book_section(w, d)]
        add_sweep(
            bm, sec, [p0, ((p0[0] + p1[0]) / 2, y, zc), p1], up=(0.0, 0.0, -1.0), end_ease=0.0012
        )
        zc += w / 2


def _books(bm) -> None:
    rows = SHELF_ZS
    for idx, z0 in enumerate(rows):
        z = z0 + SHELF_T
        cap = (rows[idx + 1] if idx + 1 < len(rows) else HZ - TOP_T - 0.050) - z - 0.012
        x = -INNER + 0.012
        b = 0
        while True:
            w = 0.022 + ((b * 7 + idx * 3) % 4) * 0.0065
            h = min(cap, 0.20 + ((b * 5 + idx * 2) % 5) * 0.021)
            d = 0.17 + ((b + idx) % 3) * 0.022
            if x + w > INNER - 0.020:
                break
            if idx == 2 and b == 6:  # lying stack in a gap
                _lying_stack(bm, x + 0.13, z)
                x += 0.27
                b += 1
                continue
            if (b + idx) % 7 == 6:
                x += 0.040  # natural gap
                b += 1
                continue
            lean = 0.0
            if (b + 2 * idx) % 11 == 10:
                lean = -9.0
                x += h * math.sin(math.radians(9.0)) * 0.6
            _book(bm, x + w / 2, z, w, d, h, lean)
            x += w + 0.0025
            b += 1


def build() -> bpy.types.Object:
    bm = bmesh.new()
    _carcass(bm)
    _shelves(bm)
    _books(bm)
    return build_mesh_object(
        ASSET_ID,
        bm,
        SLOTS,
        uv_scale=1.1,
        smooth_shading=True,
        add_weighted_normals=True,
        auto_sharp_angle_deg=50.0,
    )


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
