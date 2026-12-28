"""Tiled entrance porch (`portico.roof: "tile"`): stout stone columns on block plinths, corbelled
stone lintels and a lean-to barrel-tile roof hipped at both ends (町屋门廊).

Frame: the wall face is at y = -T/2 where ``T = depth + overhang``, the street side is +Y and
z = 0 is the landing top, so the asset stays centred on its bbox like every other kit piece.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from typing import Any

from blender_lib.craft_kit import (
    add_lathe_axis,
    add_loft,
    add_rounded_box,
    add_sweep,
    ease_polygon_corners,
    rounded_rect_profile,
)
from blender_lib.kits.pieces import AXES_XYZ, UP, _idx

Pt3 = tuple[float, float, float]

COLUMN_D = 0.46
COLUMN_RANGE = (0.24, 0.80)
OVERHANG = 0.45  # eaves beyond the column line, front and sides
PITCH_DEG = 24.0
PITCH_RANGE = (12.0, 40.0)
PLINTH_K = 1.42  # plinth block width / column width
BEAM_H, BEAM_W = 0.34, 0.36
TILE_PITCH, TILE_R = 0.24, 0.062  # cover-tile spacing and height
TILE_HALF = 0.092  # half width of a cover tile
TILE_BED = 0.05  # sheathing under the tiles
CAP_LIFT = 0.03


def porch_size(p: Mapping[str, Any]) -> tuple[float, float, float]:
    """(x, y, z) bbox of the porch for the planner."""
    oh = float(p.get("overhang", OVERHANG))
    t = float(p["depth"]) + oh
    rise = t * math.tan(math.radians(float(p.get("pitch_deg", PITCH_DEG))))
    top = float(p["height"]) + BEAM_H + TILE_BED + rise + 0.13
    return (round(float(p["width"]) + 2 * oh, 4), round(t, 4), round(top, 4))


def _column(bm, cx: float, cy: float, h: float, d: float, stone: int) -> None:
    """Block plinth, moulded base, tapering soft-cornered shaft, stepped capital: one loft."""
    b = d * PLINTH_K

    def ring(z: float, s: float, r: float) -> list[Pt3]:
        return [(cx + x, cy + y, z) for x, y in rounded_rect_profile(s, s, r * s, segments=5)]

    base = 0.46
    rings = [
        ring(0.0, b, 0.05),
        ring(base - 0.03, b, 0.05),
        ring(base, b - 0.05, 0.06),
        ring(base + 0.02, d * 1.22, 0.16),
        ring(base + 0.08, d * 1.24, 0.18),
        ring(base + 0.13, d * 1.14, 0.22),
        ring(base + 0.16, d * 1.02, 0.26),
    ]
    z0, z1 = base + 0.20, h - 0.42
    for k in range(9):  # shaft: slight entasis, 12 % taper
        u = k / 8
        s = d * (1.0 - 0.12 * u * u) + 0.010 * math.sin(math.pi * u)
        rings.append(ring(z0 + (z1 - z0) * u, s, 0.26))
    top = d * 0.88
    for dz, s, r in (
        (0.02, top + 0.05, 0.24),
        (0.06, top + 0.05, 0.24),
        (0.08, top + 0.01, 0.24),
        (0.15, top + 0.02, 0.20),
        (0.21, top + 0.10, 0.12),
        (0.24, top + 0.13, 0.08),
        (0.29, top + 0.13, 0.06),
        (0.31, top + 0.20, 0.05),
        (0.40, top + 0.24, 0.05),
        (0.42, top + 0.22, 0.05),
    ):
        rings.append(ring(z1 + dz, s, r))
    add_loft(bm, rings, mat_idx=stone)


def _corbel_beam(bm, a: Pt3, b: Pt3, tails: tuple[float, float], stone: int) -> None:
    """Stone lintel from `a` to `b` (axis points at its underside); each end runs `tail` metres
    past the point as a stepped corbel."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    length = math.hypot(dx, dy)
    ux, uy = dx / length, dy / length
    z = a[2]
    ta, tb = tails

    def end(s: float, tail: float, sign: float) -> list[tuple[float, float]]:
        if tail < 0.05:
            return [(s, 0.0), (s, BEAM_H)]
        steps = [(s, 0.0)]
        for k, (f, zz) in enumerate(((0.36, 0.09), (0.70, 0.18), (1.0, 0.27))):
            prev = steps[-1][1]
            steps += [(s + sign * tail * f, prev + (0.02 if k else 0.0)), (s + sign * tail * f, zz)]
        return [*steps, (s + sign * tail, BEAM_H)]

    outline = end(length, tb, 1.0) + list(reversed(end(0.0, ta, -1.0)))
    outline = ease_polygon_corners(outline, 0.008)
    half = BEAM_W / 2
    rings = []
    for off, inset in ((-half, 0.012), (-half + 0.012, 0.0), (half - 0.012, 0.0), (half, 0.012)):
        ring = []
        for s, t in outline:
            tt = min(max(t, inset), BEAM_H - inset)
            ring.append((a[0] + ux * s - uy * off, a[1] + uy * s + ux * off, z + tt))
        rings.append(ring)
    add_loft(bm, rings, mat_idx=stone)


def _barrel(lat: float) -> float:
    """Cover-tile height above the bed at lateral position `lat`: a round back that runs out into
    the flat pan without a crease."""
    q = lat / TILE_PITCH
    x = (q - math.floor(q) - 0.5) * TILE_PITCH
    if abs(x) >= TILE_HALF:
        return 0.0
    return TILE_R * math.cos(math.pi * x / (2.0 * TILE_HALF)) ** 1.5


#: Lateral samples inside one tile pitch, dense on the round cover.
_SAMPLES = (0.0, 0.12, 0.19, 0.26, 0.34, 0.42, 0.5, 0.58, 0.66, 0.74, 0.81, 0.88)


_COARSE = (0.0, 0.14, 0.24, 0.37, 0.5, 0.63, 0.76, 0.86)  # large roofs seen from further off


def tile_samples(fine: bool, error_m: float | None) -> Sequence[float]:
    """Split a cover where its actual curve departs from the straight mesh chord."""
    samples = _SAMPLES if fine else _COARSE
    if not error_m:
        return samples
    values = [*samples, 1.0]
    for _ in range(3):
        result = []
        for a, b in zip(values, values[1:], strict=False):
            result.append(a)
            mid = (a + b) / 2
            chord = (_barrel(a * TILE_PITCH) + _barrel(b * TILE_PITCH)) / 2
            if abs(_barrel(mid * TILE_PITCH) - chord) > error_m and (b - a) * TILE_PITCH >= 0.008:
                result.append(mid)
        if len(result) == len(values) - 1:
            break
        values = [*result, 1.0]
    return tuple(values[:-1])


def _laterals(lo: float, hi: float, samples: Sequence[float] = _SAMPLES) -> list[float]:
    out = [lo]
    k0, k1 = math.floor(lo / TILE_PITCH), math.ceil(hi / TILE_PITCH)
    for k in range(k0, k1):
        out += [x for x in ((k + s) * TILE_PITCH for s in samples) if lo + 0.004 < x < hi - 0.004]
    return [*out, hi]


def _ridge(bm, a: Pt3, b: Pt3, r: float, mat: int) -> None:
    pts = [(r * math.cos(math.pi * k / 8), r * math.sin(math.pi * k / 8)) for k in range(9)]
    sec = ease_polygon_corners([*pts, (-r, -0.03), (r, -0.03)], 0.004)
    d = [b[i] - a[i] for i in range(3)]
    n = max(1, round(math.sqrt(sum(c * c for c in d)) / 0.34))
    for k in range(n):  # capping tiles, each lapping the next
        t0, t1 = k / n, min(1.0, (k + 1) / n + 0.03)
        ends = [tuple(a[i] + d[i] * t for i in range(3)) for t in (t0, (t0 + t1) / 2, t1)]
        add_sweep(bm, sec, ends, up=UP, end_ease=0.012, mat_idx=mat)


def build_tiled_porch(bm, p: Mapping[str, Any], mi: Mapping[str, int]) -> None:
    w, dp, ch = float(p["width"]), float(p["depth"]), float(p["height"])
    d = float(p.get("column_d", COLUMN_D))
    oh = float(p.get("overhang", OVERHANG))
    tan_t = math.tan(math.radians(float(p.get("pitch_deg", PITCH_DEG))))
    cos_t = 1.0 / math.sqrt(1.0 + tan_t * tan_t)
    sin_t = tan_t * cos_t
    stone = _idx(mi, "stone")
    tile = _idx(mi, "roof_tile", "stone")
    wood = _idx(mi, "trim", "stone")
    run = dp + oh
    y0 = -run / 2  # wall face
    hw = w / 2
    b = d * PLINTH_K
    cx, cy = hw - b / 2, y0 + dp - b / 2

    for sx in (-1, 1):
        _column(bm, sx * cx, cy, ch, d, stone)
        add_rounded_box(  # respond pilaster against the wall
            bm,
            (sx * cx, y0 + 0.05, ch / 2),
            AXES_XYZ,
            (d * 0.9, 0.10, ch),
            radius=0.012,
            segments=3,
            mat_idx=stone,
        )
        _corbel_beam(bm, (sx * cx, y0, ch), (sx * cx, cy, ch), (0.0, b / 2 + 0.24), stone)
    _corbel_beam(bm, (-cx, cy, ch + 0.004), (cx, cy, ch + 0.004), (b / 2 + 0.24,) * 2, stone)

    # Roof planes. `u` runs up the slope in plan from the eaves, `lat` along the eaves.
    xe, ze = hw + oh, ch + BEAM_H
    zb = ze + TILE_BED

    def plane(face: str, u: float, lat: float, n: float) -> Pt3:
        z = zb + u * tan_t + n * cos_t
        if face == "n":
            return (lat, y0 + run - u + n * sin_t, z)
        sx = 1.0 if face == "e" else -1.0
        return (sx * (xe - u + n * sin_t), y0 + lat, z)

    def extent(face: str, u: float) -> tuple[float, float]:
        return (-(xe - u), xe - u) if face == "n" else (0.0, run - u)

    faces = ("n", "e", "w")
    for face in faces:
        lo0, hi0 = extent(face, 0.0)
        lo1, hi1 = extent(face, run - 0.02)
        e = 0.012
        rings = []
        for n, i in ((-TILE_BED, e), (-TILE_BED + e, 0.0), (-e, 0.0), (0.0, e)):  # eased boarding
            u0, u1 = 0.03 + i, run - 0.02 - i
            corners = [
                (u0, lo0 + (0.03 if face == "n" else 0.0) + i),
                (u0, hi0 - 0.03 - i),
                (u1, hi1),
                (u1, lo1),
            ]
            if face != "n":  # the end planes are triangles
                corners.pop(2)
            rings.append([plane(face, u, lat, n) for u, lat in corners])
        add_loft(bm, rings, mat_idx=wood)
        # rafters under the boarding
        n_raf = max(3, round((hi0 - lo0) / 0.42))
        for k in range(n_raf):
            lat = lo0 + (hi0 - lo0) * (k + 0.5) / n_raf
            reach = min(run, hi0 - lat, lat - lo0 if face == "n" else run) - 0.06
            if reach < 0.25:
                continue
            _rafter(bm, plane(face, 0.05, lat, -TILE_BED), plane(face, reach, lat, -TILE_BED), wood)
        add_barrel_courses(
            bm, face, plane, extent, run, cos_t, tile, error_m=p.get("curve_error_m")
        )
        add_eaves_caps(bm, face, plane, extent, tile)

    lift = CAP_LIFT + TILE_R
    ridge_x = xe - run
    for sx in (-1, 1):
        a = (sx * (xe - 0.10), y0 + run - 0.10, zb + 0.10 * tan_t + lift * 0.8)
        _ridge(bm, a, (sx * ridge_x, y0 + 0.06, zb + (run - 0.06) * tan_t + lift), 0.085, tile)
    _ridge(  # flashing course against the wall
        bm,
        (-ridge_x - 0.05, y0 + 0.075, zb + (run - 0.075) * tan_t + lift * 0.7),
        (ridge_x + 0.05, y0 + 0.075, zb + (run - 0.075) * tan_t + lift * 0.7),
        0.075,
        tile,
    )


def _rafter(bm, a: Pt3, b: Pt3, mat: int) -> None:
    sec = rounded_rect_profile(0.075, 0.085, 0.014, segments=2, center=(0.0, -0.040))
    add_sweep(bm, sec, [a, b], up=UP, end_ease=0.006, mat_idx=mat)


def add_barrel_courses(
    bm,
    face: str,
    plane,
    extent,
    run: float,
    cos_t: float,
    mat: int,
    *,
    start: float = 0.0,
    fine: bool = True,
    error_m: float | None = None,
) -> None:
    """Rows of round cover tiles over flat pans on one roof plane. ``plane(face, u, lat, n)`` maps
    plan run, eaves position and height above the bed to a point; ``extent(face, u)`` bounds lat."""
    expose, course, thick = 0.26, 0.31, 0.020
    samples = tile_samples(fine, error_m)
    slope = run / cos_t
    v = start
    while v < slope - 0.10:
        c = min(course, slope - v)
        lo, hi = extent(face, max(0.0, v * cos_t))
        lo1, hi1 = extent(face, (v + c) * cos_t)
        if hi - lo < 0.25:
            break
        rings = []
        for lat in _laterals(lo, hi, samples):
            x0, x1 = lat, min(max(lat, lo1), max(hi1, lo1))
            if hi1 - lo1 < 0.02:
                x1 = (lo1 + hi1) / 2 if face == "n" else lo1
            lift, h, e = thick * 1.2, _barrel(lat), 0.006
            u0, u1 = v * cos_t, (v + c) * cos_t
            if not fine:
                rings.append(
                    [
                        plane(face, u0 + e, x0, lift + h),
                        plane(face, u1, x1, h),
                        plane(face, u1, x1, h + thick),
                        plane(face, u0 + e * 1.4, x0, lift + h + thick),
                        plane(face, u0, x0, lift + h + thick / 2),
                    ]
                )
                continue
            rings.append(  # eased tile section: rounded nose, buried head
                [
                    plane(face, u0 + e, x0, lift + h),
                    plane(face, u1 - e, x1, h),
                    plane(face, u1, x1, h + e),
                    plane(face, u1, x1, h + thick - e),
                    plane(face, u1 - e, x1, h + thick),
                    plane(face, u0 + e * 1.6, x0, lift + h + thick),
                    plane(face, u0 + e * 0.4, x0, lift + h + thick - e),
                    plane(face, u0, x0, lift + h + e),
                ]
            )
        add_loft(bm, rings, mat_idx=mat)
        v += expose


def add_eaves_caps(bm, face: str, plane, extent, mat: int, *, u: float = 0.035) -> None:
    """Round end tiles (瓦当) closing each cover-tile row along the eaves."""
    lo, hi = extent(face, 0.0)
    out: Sequence[float] = {
        "n": (0.0, 1.0, 0.0),
        "s": (0.0, -1.0, 0.0),
        "e": (1.0, 0.0, 0.0),
        "w": (-1.0, 0.0, 0.0),
    }[face]
    r = TILE_R + 0.014
    for k in range(math.floor(lo / TILE_PITCH), math.ceil(hi / TILE_PITCH)):
        lat = (k + 0.5) * TILE_PITCH
        if not lo + r <= lat <= hi - r:
            continue
        c = plane(face, u, lat, 0.026)
        add_lathe_axis(
            bm,
            [
                (0.0, 0.0),
                (r, 0.0),
                (r, 0.030),
                (r - 0.012, 0.035),
                (r - 0.018, 0.028),
                (r * 0.35, 0.028),
                (r * 0.25, 0.034),
                (0.0, 0.035),
            ],
            origin=c,
            axis=out,
            segments=16,
            mat_idx=mat,
        )


__all__ = [
    "COLUMN_RANGE",
    "PITCH_RANGE",
    "add_barrel_courses",
    "add_eaves_caps",
    "build_tiled_porch",
    "porch_size",
]
