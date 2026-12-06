"""Standalone asset builder: prop_open_textbook (0.38 x 0.27 x 0.045 m vignette).

Open school textbook lying across a closed exercise notebook (作业本), Gate 3 rebuild
(docs/DETAIL_BUDGET.md):

* open case-bound cover that dips into a rounded spine, with squares proud of the pages;
* two arched page blocks lofted along the spine, thin at the gutter, rippled fore-edge,
  outer corners curling up; one leaf caught mid-turn;
* red-and-white headbands and a red silk ribbon draped over the bottom edge;
* stapled notebook underneath with eased cover and page block.

Slot order unchanged: 0 paper, 1 cover board, 2 notebook cover, 3 ribbon / headband.
"""

from __future__ import annotations

import math
import sys
from collections.abc import Callable, Sequence
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import bmesh  # noqa: E402
import bpy  # noqa: E402

from blender_lib.craft_kit import (  # noqa: E402
    add_loft,
    add_rod,
    add_rounded_box,
    add_sweep,
    ease_polygon_corners,
    ensure_ccw,
    rounded_rect_profile,
)
from blender_lib.geo_primitives import build_mesh_object  # noqa: E402
from scenes.vintage_old_school.assets._geo_utils import run_build_and_save  # noqa: E402

ASSET_ID = "prop_open_textbook"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"

PAPER, COVER, NOTEBOOK, RIBBON = range(4)
SLOTS = ["SLOT_WALL_PLASTER", "SLOT_WOOD_DESK", "SLOT_DADO_GREEN", "SLOT_FABRIC_CURTAIN"]

HALF_W, DY = 0.18, 0.25
Z0 = 0.0085  # underside of the open book (resting on the notebook)
NB_ROT = math.radians(-11.0)


def _extrude_y(
    bm,
    section_xz: Sequence[tuple[float, float]],
    y0: float,
    y1: float,
    *,
    stations: int = 8,
    warp: Callable[[float, float], float] | None = None,
    end_section: Sequence[tuple[float, float]] | None = None,
    end_inset: float = 0.0,
    mat_idx: int = 0,
) -> None:
    """Loft a closed (x, z) section along Y; `warp(x, y)` lifts points (curling corners).

    `end_section` (same point count, thinner) is placed `end_inset` beyond each end so thin
    boards and leaves finish with an eased edge rather than a 90 deg saw cut.
    """
    sec = ensure_ccw(section_xz)
    ys = [y0 + (y1 - y0) * k / stations for k in range(stations + 1)]
    secs = [sec] * len(ys)
    if end_section is not None:
        end = ensure_ccw(end_section)
        sgn = 1.0 if y1 > y0 else -1.0
        ys = [y0 - sgn * end_inset, *ys, y1 + sgn * end_inset]
        secs = [end, *secs, end]
    rings = [
        [(x, y, z + (warp(x, y) if warp else 0.0)) for x, z in sc]
        for y, sc in zip(ys, secs, strict=True)
    ]
    add_loft(bm, rings, mat_idx=mat_idx)


def _curl(x: float, y: float) -> float:
    """Outer page corners lift a little, most at the fore-edge corners."""
    u = min(1.0, abs(x) / HALF_W)
    v = abs(y) / (DY / 2)
    return 0.0035 * u**3 * (0.4 + 0.6 * v**4)


def cover_section(t: float = 0.0022) -> list[tuple[float, float]]:
    pts_top = []
    for k in range(13):  # board -> rounded spine -> board
        x = -HALF_W + 2 * HALF_W * k / 12
        dip = 0.0035 * math.exp(-((x / 0.018) ** 2))
        pts_top.append((x, Z0 + 0.0011 + 0.5 * t + 0.0015 * abs(x) / HALF_W - dip))
    bottom = [(x, z - t) for x, z in reversed(pts_top)]
    return ease_polygon_corners(pts_top + bottom, min(0.0006, 0.3 * t))


def page_section(side: float) -> list[tuple[float, float]]:
    base = Z0 + 0.0026
    x_in, x_out = 0.004, HALF_W - 0.006
    top = []
    for k in range(21):
        u = k / 20
        x = x_in + (x_out - x_in) * u
        h = 0.004 + 0.018 * math.sin(min(1.0, u * 1.15) * math.pi / 2) ** 0.7
        h -= 0.006 * max(0.0, (u - 0.86) / 0.14) ** 2  # fore-edge rolls down
        top.append((x, base + h))
    edge = [
        (x_out + 0.0006 * (1 if j % 2 else -1), base + top[-1][1] - base - 0.002 * (j + 1))
        for j in range(0, 8)
    ]  # rippled page edges down the fore-edge
    pts = top + [p for p in edge if p[1] > base + 0.001] + [(x_out, base), (x_in, base)]
    pts = ease_polygon_corners(pts, 0.0008)
    return [(side * x, z) for x, z in pts]


def _open_book(bm) -> None:
    y0, y1 = -DY / 2, DY / 2
    _extrude_y(
        bm,
        cover_section(),
        y0 + 0.0012,
        y1 - 0.0012,
        stations=6,
        warp=_curl,
        end_section=cover_section(0.0008),
        end_inset=0.0012,
        mat_idx=COVER,
    )
    for side in (-1.0, 1.0):
        _extrude_y(
            bm, page_section(side), y0 + 0.004, y1 - 0.004, stations=12, warp=_curl, mat_idx=PAPER
        )
    # A leaf caught mid-turn on the right-hand page, lifting off the page block.
    top = [p for p in page_section(1.0) if p[1] > Z0 + 0.008 and p[0] < HALF_W - 0.05]
    top.sort()
    leaf = []
    for k, (x, z) in enumerate(top):
        u = k / max(1, len(top) - 1)
        leaf.append((x, z + 0.0008 + 0.010 * math.sin(u * math.pi / 2) ** 1.5))
    thick = [(x, z + 0.0006) for x, z in reversed(leaf)]
    _extrude_y(
        bm,
        leaf + thick,
        y0 + 0.008,
        y1 - 0.008,
        stations=8,
        end_section=[(x, z + 0.0002) for x, z in leaf]
        + [(x, z + 0.0004) for x, z in reversed(leaf)],
        end_inset=0.0006,
        mat_idx=PAPER,
    )
    for y in (y0 + 0.0035, y1 - 0.0035):  # headbands at the spine
        add_rod(
            bm,
            (0.0, y - 0.0015, Z0 + 0.0045),
            (0.0, y + 0.0015, Z0 + 0.0045),
            0.0032,
            segments=10,
            end_ease=0.001,
            mat_idx=RIBBON,
        )
    # Ribbon from the head of the gutter over the bottom edge.
    path = [(0.002, y1 - 0.01, Z0 + 0.0055)]
    for k in range(1, 9):
        u = k / 8
        path.append((0.002 + 0.012 * u, y1 - 0.01 - (DY - 0.01) * u, Z0 + 0.0060 + 0.002 * u))
    path += [
        (0.016, y0 - 0.006, Z0 + 0.004),
        (0.018, y0 - 0.010, Z0 - 0.003),
        (0.020, y0 - 0.011, Z0 - 0.0075),
    ]
    add_sweep(
        bm,
        rounded_rect_profile(0.0095, 0.0008, 0.0003, segments=1),
        path,
        up=(0.0, 0.0, 1.0),
        end_ease=0.0004,
        mat_idx=RIBBON,
    )


def _notebook(bm) -> None:
    c, s = math.cos(NB_ROT), math.sin(NB_ROT)
    ax, ay, az = (c, s, 0.0), (-s, c, 0.0), (0.0, 0.0, 1.0)
    cx, cy = -0.06, -0.02

    def at(lx: float, ly: float, z: float) -> tuple[float, float, float]:
        return (cx + lx * c - ly * s, cy + lx * s + ly * c, z)

    add_rounded_box(
        bm,
        at(0.0, 0.0, 0.0012),
        (ax, ay, az),
        (0.190, 0.250, 0.0024),
        radius=0.0008,
        segments=2,
        mat_idx=NOTEBOOK,
    )
    add_rounded_box(
        bm,
        at(0.001, 0.0, 0.0044),
        (ax, ay, az),
        (0.184, 0.244, 0.0042),
        radius=0.0012,
        segments=2,
        mat_idx=PAPER,
    )
    add_rounded_box(
        bm,
        at(0.0, 0.0, 0.0075),
        (ax, ay, az),
        (0.190, 0.250, 0.0016),
        radius=0.0006,
        segments=2,
        mat_idx=NOTEBOOK,
    )
    for ly in (-0.07, 0.07):  # saddle staples on the spine edge
        add_rod(
            bm,
            at(-0.0935, ly - 0.006, 0.0085),
            at(-0.0935, ly + 0.006, 0.0085),
            0.0006,
            segments=6,
            mat_idx=COVER,
        )


def build() -> bpy.types.Object:
    bm = bmesh.new()
    _notebook(bm)
    _open_book(bm)
    return build_mesh_object(
        ASSET_ID,
        bm,
        SLOTS,
        uv_scale=3.0,
        smooth_shading=True,
        add_weighted_normals=True,
        auto_sharp_angle_deg=50.0,
    )


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
