"""Far-distance town buildings: cheap but not box-world (D4/D7 PR4).

Background clusters (``context_distant_town_roofs_3d``, 100 m+ from every camera) cannot afford
the facade-parts kit (a 14k-poly window unit per opening), but plain boxes read as a toy town
even there. This kit keeps every form the old box cluster had and builds it the way a distant
building actually reads:

* long facades are **piers and spandrels around real window holes** over a dark interior
  core, so the windows are shadowed recesses, not stickers; each opening gets a set-back frame
  with a mullion, a dark or warmly lit pane, a projecting sill and a lintel band;
* the roof is a **swept gable section** with an eaves lip, tile-course ribs on both slopes, a
  ridge roll, concrete verges and eaves gutters, closed by triangular gable infills;
* chimneys, legged water tanks, Yagi aerials, dormers, solar heaters, shop awnings and
  balconies (slab, balusters, rail, laundry) are modelled forms;
* every edge is a single chamfer (``segments=1``) so a 24-building cluster stays ~200k polys.

Pure ``craft_kit`` calls (recordable offline). Building frame: centre of the footprint at
``(x, y)``, ground at z = 0, long facades on +-Y, gables on +-X. ``mi`` maps roles to slot
indices: brick, render, roof_tile, dark, lit, trim (concrete), metal, cloth_a, cloth_b.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from typing import Any

from blender_lib.craft_kit import (
    add_lathe_axis,
    add_rounded_box,
    add_sweep,
    ease_polygon_corners,
)

FLOOR_H = 2.95
PLINTH_H = 0.35
WALL_T = 0.24
WIN_W, WIN_H, WIN_SILL = 1.15, 1.25, 0.95
AXES = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))
R, SEG = 0.02, 1  # chamfer of every block


def _tilt_x(deg: float) -> tuple[tuple[float, float, float], ...]:
    a = math.radians(deg)
    return ((1.0, 0.0, 0.0), (0.0, math.cos(a), math.sin(a)), (0.0, -math.sin(a), math.cos(a)))


def _blk(bm, c, size, mat, axes=AXES, r=R) -> None:
    add_rounded_box(bm, c, axes, size, radius=min(r, min(size) * 0.3), segments=SEG, mat_idx=mat)


def _bar(bm, a, b, r: float, *, segments: int = 6, mat_idx: int = 0, **_: Any) -> None:
    """Straight round bar as one swept prism (``add_rod`` samples its profile along the length,
    ~480 polys for a 13 m rod; this stays ~30 whatever the length)."""
    d = [b[i] - a[i] for i in range(3)]
    n = math.sqrt(sum(c * c for c in d)) or 1.0
    up = (1.0, 0.0, 0.0) if abs(d[2] / n) > 0.9 else (0.0, 0.0, 1.0)
    ring = [
        (r * math.cos(2 * math.pi * k / segments), r * math.sin(2 * math.pi * k / segments))
        for k in range(segments)
    ]
    add_sweep(bm, ring, [tuple(a), tuple(b)], up=up, mat_idx=mat_idx)


def building_height(b: Mapping[str, Any]) -> float:
    return int(b["floors"]) * FLOOR_H + PLINTH_H


def roof_rise(b: Mapping[str, Any]) -> float:
    return float(b["d"]) * 0.25


def window_xs(b: Mapping[str, Any]) -> list[float]:
    """Window centres along a long facade (relative to the building centre)."""
    w = float(b["w"])
    n = max(3, int(w / 2.6))
    return [-w * 0.38 + (k / max(1, n - 1)) * (w * 0.76) for k in range(n)]


def far_building(bm: Any, b: Mapping[str, Any], mi: Mapping[str, int]) -> None:
    """One distant county-town block (see module docstring for the parts)."""
    x, y, w, d = float(b["x"]), float(b["y"]), float(b["w"]), float(b["d"])
    floors, seed = int(b["floors"]), int(b.get("seed", 0))
    wall = mi[str(b.get("wall", "brick"))]
    trim, dark, lit = mi["trim"], mi["dark"], mi["lit"]
    bh = building_height(b)
    _blk(bm, (x, y, PLINTH_H / 2), (w + 0.2, d + 0.2, PLINTH_H), trim, r=0.03)
    _blk(  # dark interior core seen through the openings
        bm,
        (x, y, (PLINTH_H + bh) / 2),
        (w - 2 * WALL_T - 0.04, d - 2 * WALL_T - 0.04, bh - PLINTH_H - 0.02),
        dark,
        r=0.0,
    )
    xs = window_xs(b)
    for sy in (-1.0, 1.0):
        yw = y + sy * (d / 2 - WALL_T / 2)
        yf = y + sy * d / 2  # outer face
        for f in range(floors):
            z0 = PLINTH_H + f * FLOOR_H
            za, zb = z0 + WIN_SILL, z0 + WIN_SILL + WIN_H
            z1 = bh if f == floors - 1 else z0 + FLOOR_H
            _blk(bm, (x, yw, (z0 + za) / 2), (w, WALL_T, za - z0), wall)  # spandrel below
            _blk(bm, (x, yw, (zb + z1) / 2), (w, WALL_T, z1 - zb), wall)  # spandrel above
            edges = [x - w / 2] + [e for c in xs for e in (x + c - WIN_W / 2, x + c + WIN_W / 2)]
            edges.append(x + w / 2)
            for k in range(0, len(edges), 2):  # piers between the holes
                xa, xb = edges[k], edges[k + 1]
                _blk(bm, ((xa + xb) / 2, yw, (za + zb) / 2), (xb - xa, WALL_T, WIN_H), wall)
            for k, c in enumerate(xs):
                is_lit = (seed + f * 3 + k + (sy > 0)) % 5 == 0
                _window(bm, x + c, yf, sy, za, trim, lit if is_lit else dark)
        for f in range(1, floors):  # floor belt course
            _blk(bm, (x, yf + sy * 0.03, PLINTH_H + f * FLOOR_H), (w + 0.12, 0.08, 0.14), trim)
    for sx in (-1.0, 1.0):  # solid gable walls with set-back end windows
        xw = x + sx * (w / 2 - WALL_T / 2)
        _blk(bm, (xw, y, (PLINTH_H + bh) / 2), (WALL_T, d - 2 * WALL_T, bh - PLINTH_H), wall)
        for f in range(1, floors):
            z = PLINTH_H + f * FLOOR_H + WIN_SILL
            _blk(bm, (x + sx * (w / 2 + 0.01), y, z + 0.575), (0.03, 1.1, 1.15), dark, r=0.008)
            _blk(bm, (x + sx * (w / 2 + 0.03), y, z - 0.03), (0.08, 1.24, 0.06), trim)
    _roof(bm, b, wall, mi)
    if b.get("awning"):
        _awning(bm, x - w * 0.22, y - d / 2, w * 0.42, mi)
    if b.get("balconies") and floors >= 3:
        for f in range(1, floors):
            bx = x + (w * 0.24 if (f + seed) % 2 == 0 else -w * 0.24)
            for sy in (-1.0, 1.0):
                _balcony(bm, bx, y + sy * d / 2, sy, PLINTH_H + f * FLOOR_H, seed + f, wall, mi)
    zr = bh + roof_rise(b)
    if b.get("chimney"):
        _chimney(bm, x + w * 0.26, y + d * 0.18, bh, zr, b, mi)
    if b.get("tank"):
        _tank(bm, x - w * 0.22, y, zr - 0.1, mi)
    if b.get("aerial"):
        _aerial(bm, x - w * 0.18, y + 0.15, zr, seed, mi)
    if b.get("dormer"):
        _dormer(bm, x + w * 0.14, y - d * 0.24, b, wall, mi)
    if b.get("solar"):
        _solar(bm, x + w * 0.18, y - 0.75, zr, mi)


def _window(bm, cx: float, yf: float, sy: float, za: float, trim: int, pane: int) -> None:
    yb = yf - sy * 0.09  # frame plane, set back in the reveal
    hw, hh = WIN_W / 2 - 0.03, WIN_H / 2 - 0.03
    zc = za + WIN_H / 2
    loop = [
        (cx - hw, yb, zc - hh),
        (cx + hw, yb, zc - hh),
        (cx + hw, yb, zc + hh),
        (cx - hw, yb, zc + hh),
    ]
    add_sweep(  # moulded frame round the opening, one closed loop
        bm,
        [(-0.03, -0.025), (0.03, -0.025), (0.03, 0.025), (-0.03, 0.025)],
        loop,
        up=(0.0, sy, 0.0),
        closed_path=True,
        cap=False,
        mat_idx=trim,
    )
    _blk(bm, (cx, yb, zc), (0.045, 0.05, WIN_H - 0.12), trim, r=0.008)  # mullion
    _blk(bm, (cx, yb - sy * 0.03, zc), (WIN_W - 0.1, 0.01, WIN_H - 0.1), pane, r=0.0)
    _blk(bm, (cx, yf + sy * 0.04, za - 0.035), (WIN_W + 0.13, 0.12, 0.07), trim)  # sill
    _blk(bm, (cx, yf + sy * 0.015, za + WIN_H + 0.04), (WIN_W + 0.15, 0.05, 0.08), trim)


def _roof(bm, b: Mapping[str, Any], wall: int, mi: Mapping[str, int]) -> None:
    x, y, w, d = float(b["x"]), float(b["y"]), float(b["w"]), float(b["d"])
    tile, trim, metal = mi["roof_tile"], mi["trim"], mi["metal"]
    bh, rh = building_height(b), roof_rise(b)
    hy = (d + 0.85) / 2
    sec = ease_polygon_corners(
        [
            (-hy, bh - 0.04),
            (0.0, bh + rh + 0.08),
            (hy, bh - 0.04),
            (hy, bh - 0.16),
            (0.0, bh + rh - 0.08),
            (-hy, bh - 0.16),
        ],
        0.02,
    )
    L = w + 0.7
    path = [(x + L / 2, y, 0.0), (x - L / 2, y, 0.0)]
    add_sweep(bm, [(s, t) for s, t in sec], path, end_ease=0.02, mat_idx=tile)
    n = max(4, round(math.hypot(hy, rh) / 0.55))
    for sy in (-1.0, 1.0):  # tile-course ribs down each slope
        for k in range(1, n):
            f = k / n
            yy, zz = y + sy * hy * f, bh + rh + 0.08 - (rh + 0.12) * f + 0.03
            _bar(bm, (x - L / 2, yy, zz), (x + L / 2, yy, zz), 0.03, segments=4, mat_idx=tile)
        _bar(  # eaves gutter
            bm,
            (x - L / 2, y + sy * (hy + 0.05), bh - 0.12),
            (x + L / 2, y + sy * (hy + 0.05), bh - 0.12),
            0.05,
            segments=6,
            mat_idx=metal,
        )
        for sx in (-1.0, 1.0):  # concrete verges
            _bar(
                bm,
                (x + sx * (L / 2 - 0.08), y, bh + rh + 0.1),
                (x + sx * (L / 2 - 0.08), y + sy * hy, bh - 0.02),
                0.07,
                segments=4,
                mat_idx=trim,
            )
    _bar(
        bm,
        (x - L / 2, y, bh + rh + 0.1),
        (x + L / 2, y, bh + rh + 0.1),
        0.1,
        segments=8,
        end_ease=0.02,
        mat_idx=tile,
    )  # ridge roll
    gable = [(-d / 2, bh), (d / 2, bh), (0.0, bh + rh)]
    for sx in (-1.0, 1.0):  # triangular gable infill
        xg = x + sx * (w / 2 - WALL_T / 2)
        add_sweep(
            bm,
            gable,
            [(xg + WALL_T / 2, y, 0.0), (xg - WALL_T / 2, y, 0.0)],
            mat_idx=wall,
        )


def _awning(bm, cx: float, yf: float, width: float, mi: Mapping[str, int]) -> None:
    metal = mi["metal"]
    _blk(bm, (cx, yf - 0.42, 2.55), (width, 0.88, 0.04), metal, axes=_tilt_x(16.0), r=0.01)
    for sx in (-1.0, 1.0):
        x = cx + sx * (width / 2 - 0.15)
        _bar(bm, (x, yf, 2.2), (x, yf - 0.8, 2.45), 0.02, segments=5, mat_idx=metal)
    _blk(bm, (cx, yf - 0.85, 2.38), (width, 0.02, 0.12), metal, r=0.004)  # valance


def _balcony(bm, cx, yf, sy, zf, seed: int, wall: int, mi: Mapping[str, int]) -> None:
    trim, metal = mi["trim"], mi["metal"]
    yo = yf + sy * 0.88
    _blk(bm, (cx, yf + sy * 0.44, zf + 0.06), (2.25, 0.88, 0.12), trim)
    _blk(bm, (cx, yo - sy * 0.05, zf + 0.35), (2.25, 0.1, 0.46), wall)  # solid lower parapet
    _bar(
        bm,
        (cx - 1.12, yo - sy * 0.05, zf + 0.9),
        (cx + 1.12, yo - sy * 0.05, zf + 0.9),
        0.025,
        segments=5,
        mat_idx=metal,
    )
    for k in range(-3, 4):
        bx = cx + k * 0.32
        _bar(
            bm,
            (bx, yo - sy * 0.05, zf + 0.58),
            (bx, yo - sy * 0.05, zf + 0.88),
            0.012,
            segments=4,
            mat_idx=metal,
        )
    cloth = (mi["cloth_a"], mi["cloth_b"], mi["render"])[seed % 3]
    _blk(bm, (cx - 0.35, yo + sy * 0.02, zf + 0.58), (0.76, 0.04, 0.66), cloth, r=0.01)
    if seed % 2:
        alt = mi["cloth_b"] if cloth == mi["cloth_a"] else mi["cloth_a"]
        _blk(bm, (cx + 0.42, yo + sy * 0.02, zf + 0.68), (0.44, 0.04, 0.54), alt, r=0.01)


def _chimney(bm, cx, cy, bh, zr, b, mi: Mapping[str, int]) -> None:
    brick, trim = mi["brick"], mi["trim"]
    top = zr + 0.9
    _blk(bm, (cx, cy, (bh + top) / 2), (0.52, 0.52, top - bh), brick, r=0.015)
    _blk(bm, (cx, cy, top + 0.05), (0.64, 0.64, 0.1), trim)
    add_lathe_axis(
        bm,
        [(0.004, 0.0), (0.11, 0.0), (0.09, 0.12), (0.1, 0.2), (0.004, 0.2)],
        origin=(cx, cy, top + 0.1),
        segments=8,
        mat_idx=brick,
    )


def _tank(bm, cx, cy, z0, mi: Mapping[str, int]) -> None:
    trim, metal = mi["trim"], mi["metal"]
    for dx in (-0.5, 0.5):
        for dy in (-0.5, 0.5):
            _bar(
                bm,
                (cx + dx, cy + dy, z0 - 0.6),
                (cx + dx * 0.9, cy + dy * 0.9, z0 + 0.25),
                0.04,
                segments=4,
                mat_idx=metal,
            )
    add_lathe_axis(
        bm,
        [(0.004, 0.0), (0.75, 0.0), (0.77, 0.06), (0.77, 1.1), (0.6, 1.25), (0.004, 1.3)],
        origin=(cx, cy, z0 + 0.25),
        segments=14,
        mat_idx=trim,
    )


def _aerial(bm, cx, cy, zr, seed: int, mi: Mapping[str, int]) -> None:
    metal = mi["metal"]
    top = zr + 1.9
    _bar(bm, (cx, cy, zr - 0.3), (cx, cy, top), 0.025, segments=5, mat_idx=metal)
    t = math.radians(20.0 * ((seed % 3) - 1))
    ux, uy = math.cos(t), math.sin(t)
    _bar(
        bm,
        (cx - ux * 0.5, cy - uy * 0.5, top - 0.1),
        (cx + ux * 0.6, cy + uy * 0.6, top - 0.1),
        0.012,
        segments=4,
        mat_idx=metal,
    )
    for k in range(5):
        px, py = cx - ux * 0.45 + ux * 0.25 * k, cy - uy * 0.45 + uy * 0.25 * k
        h = 0.45 - 0.05 * k
        _bar(
            bm,
            (px - uy * h, py + ux * h, top - 0.1),
            (px + uy * h, py - ux * h, top - 0.1),
            0.008,
            segments=4,
            mat_idx=metal,
        )


def _dormer(bm, cx, cy, b, wall: int, mi: Mapping[str, int]) -> None:
    bh = building_height(b)
    _blk(bm, (cx, cy, bh + 0.72), (1.35, 1.15, 0.95), wall)
    _blk(bm, (cx, cy - 0.585, bh + 0.71), (0.85, 0.02, 0.58), mi["dark"], r=0.004)
    for sx in (-1.0, 1.0):
        _blk(bm, (cx + sx * 0.45, cy - 0.6, bh + 0.71), (0.06, 0.05, 0.66), mi["trim"], r=0.006)
    add_sweep(
        bm,
        ease_polygon_corners([(-0.8, bh + 1.18), (0.8, bh + 1.18), (0.0, bh + 1.62)], 0.02),
        [(cx, cy - 0.75, 0.0), (cx, cy + 0.75, 0.0)],
        up=(0.0, 0.0, 1.0),
        mat_idx=mi["roof_tile"],
    )


def _solar(bm, cx, cy, zr, mi: Mapping[str, int]) -> None:
    metal = mi["metal"]
    add_lathe_axis(
        bm,
        [(0.004, -0.72), (0.2, -0.72), (0.2, 0.72), (0.004, 0.72)],
        origin=(cx, cy + 0.35, zr + 0.35),
        axis=(1.0, 0.0, 0.0),
        segments=10,
        mat_idx=mi["render"],
    )
    _blk(bm, (cx, cy - 0.2, zr + 0.05), (1.35, 1.0, 0.05), mi["dark"], axes=_tilt_x(28.0), r=0.01)
    for sx in (-0.6, 0.6):
        _bar(
            bm,
            (cx + sx, cy - 0.6, zr - 0.15),
            (cx + sx, cy + 0.35, zr + 0.2),
            0.02,
            segments=4,
            mat_idx=metal,
        )
