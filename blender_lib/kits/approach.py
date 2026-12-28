"""Geometry for the outdoor ``hillside`` kit: a stone stair flight with cheek walls, a battered
retaining wall, a three-bay stone paifang with tiled roofs, and a stone lantern.

Same contract as :mod:`blender_lib.kits.pieces`: ``build_<piece>(bm, params, mi)``, loft / sweep /
lathe helpers only (no ``bmesh.ops``), origin bottom-centre, centred on the bbox in X and Y, so
every piece is measurable offline by :class:`blender_lib.kits.measure.RecordingBMesh`.

Frames (asset frame):

* stair_flight — climbs toward **+Y**; first riser at ``y = -length/2``, last tread ends at
  ``+length/2``; cheek walls on both sides (``x = +-(width/2 + cheek/2)``);
* retaining_wall — runs along X, **front (exposed, battered) face toward -Y**, earth behind at
  +Y; :func:`retaining_extent` gives the front-face base offset from the bbox centre;
* paifang — posts along X, faces toward +-Y, symmetric;
* stone_lantern — turned / hexagonal, symmetric.
"""

from __future__ import annotations

import itertools
import math
from collections.abc import Mapping, Sequence
from typing import Any

from blender_lib.craft_kit import (
    add_blade,
    add_lathe_axis,
    add_loft,
    add_rod,
    add_rounded_box,
    add_sweep,
    ease_polygon_corners,
    rounded_rect_profile,
)
from blender_lib.kits.grounds import PATH_KERB_H, PATH_KERB_W, _hash
from blender_lib.kits.pieces import AXES_XYZ, UP, X_AXIS, _idx, cut_interval

Pt2 = tuple[float, float]
Y_AXIS = (0.0, 1.0, 0.0)

# stair_flight
NOSING = 0.025  # step stones overhang the riser below
STEP_SINK = 0.03  # each step stone beds this far into the one below
COURSE_H = 0.32  # ashlar course height of cheek / retaining walls
CHEEK_COPING_H = 0.10
FORECOURT_T = 0.12  # flags at a stair foot (``forecourt``)
CHEEK_POST_D = 0.50  # square posts interrupting a cheek (``cheek_posts``), length along the stair
RUSTIC_NEWEL_UP = 0.12  # rustic cheeks: end posts rise this far above the coping
DRUM_PLINTH_D = 0.60  # front-facing drum: plinth depth, the cheek starts behind it
DRUM_R = 0.30  # bottom-end drum stone radius
# retaining_wall
WALL_COPING_H = 0.14
WALL_COPING_OVER = 0.06  # coping overhang past the battered face
FOOTING_H, FOOTING_PROUD = 0.26, 0.07
PIER_W, PIER_PROUD = 0.62, 0.28
FACE_DEPTH = 0.24  # ashlar blocks reach this far back from the face
# paifang
PLINTH_H = 0.32
ROOF_REACH = 1.05  # eaves reach in front of / behind the post axis
TILE_PITCH = 0.21  # barrel-tile row spacing


def rustic(p: Mapping[str, Any]) -> bool:
    """Opt-in rock-faced masonry (:mod:`blender_lib.kits.stonework`)."""
    return p.get("stonework") == "rustic"


def _ri(seed: float, *k: float) -> float:
    return _hash(seed, *k)


# ---------------------------------------------------------------------------
# Shared stone block (eased, top may slope along the run)
# ---------------------------------------------------------------------------


def _block(
    bm,
    a0: float,
    a1: float,
    b0: float,
    b1: float,
    zb: float,
    zt0: float,
    zt1: float,
    mat: int,
    *,
    axis: str = "x",
    r: float = 0.018,
    seg: int = 2,
    front_b: Sequence[float] | None = None,
    sag: float = 0.0,
) -> None:
    """Eased stone: runs ``a0..a1`` along ``axis`` ("x" / "y"), ``b0..b1`` across it, bottom
    ``zb``, top ``zt0`` at ``a0`` sloping linearly to ``zt1`` at ``a1``. ``front_b`` =
    ``(b_at_bottom, b_at_top)`` leans the low-b face (battered wall faces)."""
    length = a1 - a0
    if length <= 0.01 or b1 - b0 <= 0.01:
        return
    e = min(r, 0.3 * length)
    stations = [(a0, e), (a0 + e, 0.0)]
    if sag:
        stations += [(a0 + e + (length - 2 * e) * k / 7, 0.0) for k in range(1, 7)]
    stations += [(a1 - e, 0.0), (a1, e)]
    rings = []
    for a, inset in stations:
        zt = zt0 + (zt1 - zt0) * (a - a0) / length
        zt -= sag * math.sin(math.pi * min(1.0, max(0.0, (a - a0) / length)))
        h = zt - zb
        if h <= 0.01:
            h = 0.01
        bw = b1 - b0
        rr = max(1e-5, min(r, 0.3 * h, 0.3 * bw) - inset)
        loop = rounded_rect_profile(
            max(0.004, bw - 2 * inset), max(0.004, h - 2 * inset), rr, segments=seg
        )
        bc, zc = (b0 + b1) / 2, zb + h / 2
        ring = []
        for u, v in loop:
            bu = bc + u
            if front_b is not None and u < 0:  # lean the low-b face with height
                t = (v + h / 2) / h
                bu += (front_b[0] + (front_b[1] - front_b[0]) * t) - b0
            ring.append((a, bu, zc + v) if axis == "x" else (bu, a, zc + v))
        rings.append(ring)
    add_loft(bm, rings, mat_idx=mat)


def _courses(height: float, seed: float, base: float = 0.0) -> list[tuple[float, float]]:
    """Ashlar courses (z0, z1) from ``base`` to ``height``, 0.26..0.40 m tall."""
    out, z, k = [], base, 0
    while z < height - 0.02:
        h = 0.26 + 0.14 * _ri(seed, k, 3.1)
        if height - (z + h) < 0.16:
            h = height - z
        out.append((z, z + h))
        z += h
        k += 1
    return out


def _joints(a0: float, a1: float, seed: float, row: int, lo: float, hi: float) -> list[float]:
    """Block joint positions along a course, block lengths in ``lo..hi`` (staggered by row)."""
    xs = [a0]
    x = a0 + (lo + (hi - lo) * _ri(seed, row, 9.7)) * (0.5 if row % 2 else 1.0)
    k = 0
    while x < a1 - lo * 0.6:
        xs.append(x)
        k += 1
        x += lo + (hi - lo) * _ri(seed, row, k, 5.3)
    xs.append(a1)
    return xs


def _min_line(line: Sequence[Pt2], a0: float, a1: float, cap: float) -> list[tuple[float, float]]:
    """Breakpoints (a, z) of ``min(cap, line(a))`` on ``[a0, a1]`` (``line`` piecewise linear)."""

    def at(a: float) -> float:
        if a <= line[0][0]:
            return line[0][1]
        for (p0, z0), (p1, z1) in zip(line, line[1:], strict=False):
            if p0 <= a <= p1:
                return z0 + (z1 - z0) * (a - p0) / max(1e-9, p1 - p0)
        return line[-1][1]

    cuts = {a0, a1}
    cuts |= {p for p, _ in line if a0 < p < a1}
    for (p0, z0), (p1, z1) in zip(line, line[1:], strict=False):
        if (z0 - cap) * (z1 - cap) < 0:
            p = p0 + (cap - z0) / (z1 - z0) * (p1 - p0)
            if a0 < p < a1:
                cuts.add(p)
    return [(a, min(cap, at(a))) for a in sorted(cuts)]


def _ashlar_run(
    bm,
    a0: float,
    a1: float,
    b0: float,
    b1: float,
    top: Sequence[Pt2],
    seed: float,
    mat: int,
    *,
    axis: str,
    lo: float = 0.45,
    hi: float = 0.95,
    base: float = 0.0,
    joint: float = 0.008,
    batter: float = 0.0,
) -> None:
    """Coursed ashlar between ``a0..a1`` whose top follows the polyline ``top`` [(a, z)].
    ``batter`` leans the low-b face back by that many metres per metre of height."""
    zmax = max(z for _, z in top)
    for row, (z0, z1) in enumerate(_courses(zmax, seed, base)):
        xs = _joints(a0, a1, seed, row, lo, hi)
        for k, (u0, u1) in enumerate(zip(xs, xs[1:], strict=False)):
            proud = 0.006 * (_ri(seed, row, k, 1.7) - 0.5)
            pts = _min_line(top, u0 + joint / 2, u1 - joint / 2, z1 - joint / 2)
            for (p0, t0), (p1, t1) in zip(pts, pts[1:], strict=False):
                if min(t0, t1) - z0 < 0.05 or p1 - p0 < 0.06:
                    continue
                fb = None
                if batter:
                    fb = (b0 + batter * z0 - proud, b0 + batter * min(t0, t1) - proud)
                _block(
                    bm,
                    p0,
                    p1,
                    b0 - proud,
                    b1,
                    z0 + (joint / 2 if row else 0.0),  # bottom course sits flush on its bed
                    t0,
                    t1,
                    mat,
                    axis=axis,
                    r=0.022,
                    front_b=fb,
                )


# ---------------------------------------------------------------------------
# Stair flight with cheek walls
# ---------------------------------------------------------------------------


def stair_layout(p: Mapping[str, Any]) -> dict[str, Any]:
    """Treads ``[(y0, y1, z_top)]`` from the first riser at y = 0 and the total length / rise
    (pure Python, shared with the planner)."""
    n = int(p.get("steps", 18))
    rise, run = float(p.get("rise", 0.16)), float(p.get("run", 0.36))
    every = int(p.get("landing_every", 0) or 0)
    ld = float(p.get("landing_depth", 1.5))
    treads, y = [], 0.0
    for i in range(n):
        depth = run
        if every and (i + 1) % every == 0 and i + 1 < n:
            depth = run + ld
        treads.append((round(y, 4), round(y + depth, 4), round((i + 1) * rise, 4)))
        y += depth
    return {"treads": treads, "length": round(y, 4), "height": round(n * rise, 4)}


def _cheek_top(lay: Mapping[str, Any], cheek_h: float) -> list[Pt2]:
    """Top of a cheek wall: parallel to the stair pitch, flat over landings, ``cheek_h`` above
    the nosings (rounded up onto a smooth polyline)."""
    pts: list[Pt2] = []
    treads = lay["treads"]
    run = None
    for y0, y1, _ in treads:
        d = y1 - y0
        run = d if run is None else min(run, d)
    flights: list[tuple[float, float, float, float]] = []  # y0, z0, y1, z1 of nosing runs
    start = (treads[0][0], treads[0][2])
    for i, (y0, y1, zt) in enumerate(treads):
        if y1 - y0 > (run or 0) + 1e-6 or i == len(treads) - 1:
            flights.append((start[0], start[1], y0, zt))
            if i + 1 < len(treads):
                start = (treads[i + 1][0], treads[i + 1][2])
                flights.append((y0, zt, treads[i + 1][0], zt))  # landing (flat)
    flights.append((treads[-1][0], treads[-1][2], treads[-1][1], treads[-1][2]))
    pts.append((0.0, treads[0][2] + cheek_h))
    for y0, z0, y1, z1 in flights:
        pts.append((y0, z0 + cheek_h))
        pts.append((y1, z1 + cheek_h))
    out: list[Pt2] = []
    for q in pts:
        if out and abs(q[0] - out[-1][0]) < 1e-6:
            out[-1] = (q[0], max(q[1], out[-1][1]))
        else:
            out.append(q)
    return out


def stair_body_width(p: Mapping[str, Any]) -> float:
    """Width over the cheek walls (the foot drums may stand wider, see :func:`stair_size`)."""
    return round(float(p.get("width", 3.2)) + 2 * float(p.get("cheek", 0.45)) + 0.08, 4)


def stair_size(p: Mapping[str, Any]) -> tuple[float, float, float]:
    lay = stair_layout(p)
    ch = float(p.get("cheek_h", 0.55))
    top = max(z for _, z in _cheek_top(lay, ch)) + CHEEK_COPING_H - 0.02
    w = stair_body_width(p)
    if rustic(p):
        top = max(z for _, z in _cheek_top(lay, ch)) + CHEEK_COPING_H + RUSTIC_NEWEL_UP
        w = round(w + 0.03, 4)  # end posts and coping stand a little prouder
    drum = p.get("drum")
    if drum:
        w = max(w, float(p.get("width", 3.2)) + 2 * float(drum["plinth_w"]) + 0.02)
        top = max(top, float(drum["plinth_h"]) + 2 * float(drum["radius"]))
    return (round(w, 4), round(lay["length"] + NOSING, 4), round(top, 4))


def _line_at(line: Sequence[Pt2], a: float) -> float:
    if a <= line[0][0]:
        return line[0][1]
    for (p0, z0), (p1, z1) in zip(line, line[1:], strict=False):
        if a <= p1:
            return z0 + (z1 - z0) * (a - p0) / max(1e-9, p1 - p0)
    return line[-1][1]


def _front_drum(bm, xc: float, y0: float, drum: Mapping[str, Any], seed: float, mat: int) -> None:
    """Big drum stone on a two-course ashlar plinth, its carved face turned to whoever climbs the
    stair (-Y): raised rim, inner ring, boss and a ring of petals. ``y0`` = plinth front."""
    rad, ph, pw = float(drum["radius"]), float(drum["plinth_h"]), float(drum["plinth_w"])
    dep = DRUM_PLINTH_D
    zm = ph * 0.52
    for row, (z0, z1, g) in enumerate(((0.0, zm, 0.0), (zm, ph, 0.04))):
        cut = xc + pw * (0.12 if row else -0.10) * (1 if _ri(seed, row) > 0.5 else -1)
        for a, b in ((xc - pw / 2 + g, cut), (cut, xc + pw / 2 - g)):
            z = z0 + (0.004 if row else 0.0)
            _block(bm, a + 0.003, b - 0.003, y0 + g, y0 + dep, z, z1, z1, mat, r=0.022)
    ht = 0.13  # half thickness
    yc = y0 + 0.05 + ht
    prof = [
        (0.0, -ht),
        (rad - 0.05, -ht),
        (rad, -ht + 0.05),
        (rad, ht - 0.03),
        (rad - 0.03, ht),
        (0.0, ht),
    ]
    zc = ph + rad - 0.015  # seated a little into the plinth
    front = (0.0, -1.0, 0.0)
    add_lathe_axis(bm, prof, origin=(xc, yc, zc), axis=Y_AXIS, segments=36, mat_idx=mat)
    rim = rad - 0.07
    for r0, r1, h in ((rim - 0.055, rim, 0.022), (rad * 0.36, rad * 0.44, 0.018)):
        ring = [(r0, -0.01), (r0, h * 0.7), (r0 + 0.01, h), (r1 - 0.01, h), (r1, h * 0.7)]
        ring += [(r1, -0.01)]
        add_lathe_axis(bm, ring, origin=(xc, yc - ht, zc), axis=front, segments=36, mat_idx=mat)
    boss = rad * 0.2
    prof_b = [(0.0, -0.01), (boss, -0.01), (boss * 0.85, 0.022), (0.0, 0.035)]
    add_lathe_axis(bm, prof_b, origin=(xc, yc - ht, zc), axis=front, segments=16, mat_idx=mat)
    rp, petal = rad * 0.6, rad * 0.12
    for k in range(8):
        a = 2 * math.pi * (k + 0.5) / 8
        add_lathe_axis(
            bm,
            [(0.0, -0.01), (petal, -0.01), (petal * 0.8, 0.016), (0.0, 0.026)],
            origin=(xc + rp * math.cos(a), yc - ht, zc + rp * math.sin(a)),
            axis=front,
            segments=10,
            mat_idx=mat,
        )


def build_stair_flight(bm, p: Mapping[str, Any], mi: Mapping[str, int]) -> None:
    """Granite stair: one long step stone (split in 1..3 lengths) per riser, bedded into the step
    below with a nosing; flag-paved landings; ashlar cheek walls whose top follows the pitch,
    saddleback coping, drum stones on plinths at the bottom ends; a rubble core under it all."""
    if rustic(p):
        from blender_lib.kits.stonework import build_rustic_stair

        build_rustic_stair(bm, p, mi)
        return
    lay = stair_layout(p)
    w, ct = float(p.get("width", 3.2)), float(p.get("cheek", 0.45))
    ch = float(p.get("cheek_h", 0.55))
    seed = float(p.get("seed", 5))
    rise, run = float(p.get("rise", 0.16)), float(p.get("run", 0.36))
    v2 = bool(p.get("masonry_v2", False))
    step = _idx(mi, "step", "stone")
    stone = _idx(mi, "stone")
    L = lay["length"]
    oy = (NOSING - L) / 2  # centre the bbox: first nosing at -(L + NOSING) / 2
    half = w / 2
    if v2:
        posts, drum = int(p.get("cheek_posts", 0) or 0), p.get("drum")
        _build_stair_flight_v2(
            bm, lay, w, ct, ch, seed, rise, run, oy, L, step, stone, posts=posts, drum=drum
        )
        return
    for i, (y0, y1, zt) in enumerate(lay["treads"]):
        landing = y1 - y0 > run + 1e-6
        front_end = y0 + run if landing else y1
        nseg = 1 + int(_ri(seed, i, 2.2) * 3) if w > 2.0 else 1
        cuts = sorted(
            {-half, half} | {-half + w * (k + 0.5 * _ri(seed, i, k)) / nseg for k in range(1, nseg)}
        )
        last = i == len(lay["treads"]) - 1
        back = front_end if last else front_end + 0.05
        for k, (a, b) in enumerate(zip(cuts, cuts[1:], strict=False)):
            wear = (0.010 + 0.008 * _ri(seed, i, k, 4.4)) * min(1.0, (b - a) / 1.2)
            _block(  # lofted along the stone's length: the top is foot-worn toward the middle
                bm,
                a + 0.004,
                b - 0.004,
                y0 - NOSING + oy,
                back + oy,
                max(0.0, zt - rise - STEP_SINK),
                zt,
                zt - 0.003,
                step,
                axis="x",
                r=0.025,
                sag=wear,
            )
        if landing:  # flag paving behind the step stone
            fy0, fy1 = front_end + 0.05, y1
            nr = max(1, round((fy1 - fy0) / 0.55))
            for r in range(nr):
                a0 = fy0 + (fy1 - fy0) * r / nr
                a1 = fy0 + (fy1 - fy0) * (r + 1) / nr
                xs = _joints(-half, half, seed + 11, r + 10 * i, 0.5, 0.8)
                for k, (u0, u1) in enumerate(zip(xs, xs[1:], strict=False)):
                    j = 0.003 * (_ri(seed, r, k, 6.6) - 0.5)
                    _block(
                        bm,
                        a0 + 0.005 + oy,
                        a1 - 0.005 + oy,
                        u0 + 0.005,
                        u1 - 0.005,
                        zt - 0.10,
                        zt - 0.002 + j,
                        zt - 0.002 - j,
                        step,
                        axis="y",
                        r=0.012,
                        sag=0.006,
                    )
    # rubble core under the steps
    sec: list[Pt2] = [(oy, 0.0), (L + oy, 0.0)]
    for y0, y1, zt in reversed(lay["treads"]):
        sec.append((y1 + oy, max(0.0, zt - rise - STEP_SINK - 0.01)))
        sec.append((y0 + oy, max(0.0, zt - rise - STEP_SINK - 0.01)))
    clean: list[Pt2] = []
    for q in sec:
        if not clean or math.dist(q, clean[-1]) > 1e-4:
            clean.append(q)
    if math.dist(clean[0], clean[-1]) < 1e-4:
        clean.pop()
    add_sweep(
        bm,
        clean,
        [(half - 0.01, 0.0, 0.0), (-half + 0.01, 0.0, 0.0)],
        up=UP,
        cap=True,
        mat_idx=stone,
    )
    # cheek walls
    top = _cheek_top(lay, ch)
    for sx in (-1, 1):
        xc = sx * (half + ct / 2)
        b0, b1 = xc - ct / 2, xc + ct / 2
        _ashlar_run(
            bm,
            oy,
            L + oy,
            b0,
            b1,
            [(a + oy, z) for a, z in top],
            seed + 3 * sx,
            stone,
            axis="y",
            lo=0.5,
            hi=1.0,
        )
        path = [(xc, a + oy, z - 0.02) for a, z in top]
        add_sweep(bm, _saddle(ct / 2, CHEEK_COPING_H), path, up=UP, mat_idx=stone)
        # bottom-end drum stone on a plinth (抱鼓石)
        pz = top[0][1] - 0.02
        add_rounded_box(
            bm,
            (xc, oy + 0.32, pz + 0.10),
            AXES_XYZ,
            (ct + 0.04, 0.62, 0.20),
            radius=0.02,
            segments=2,
            mat_idx=stone,
        )
        prof = [(0.0, -0.09), (DRUM_R - 0.03, -0.09), (DRUM_R, -0.06), (DRUM_R, 0.06)]
        prof += [(DRUM_R - 0.03, 0.09), (0.0, 0.09)]
        add_lathe_axis(
            bm,
            [(r, z) for r, z in prof],
            origin=(xc, oy + 0.34, pz + 0.20 + DRUM_R),
            axis=X_AXIS,
            segments=20,
            mat_idx=stone,
        )
        for bz in (-1, 1):  # drum bosses
            add_lathe_axis(
                bm,
                [(0.0, 0.0), (0.07, 0.0), (0.06, 0.025), (0.0, 0.03)],
                origin=(xc + bz * 0.09, oy + 0.34, pz + 0.20 + DRUM_R),
                axis=(bz, 0.0, 0.0),
                segments=12,
                mat_idx=stone,
            )


def _build_stair_flight_v2(
    bm,
    lay: Mapping[str, Any],
    w: float,
    ct: float,
    ch: float,
    seed: float,
    rise: float,
    run: float,
    oy: float,
    L: float,
    step: int,
    stone: int,
    *,
    posts: int = 0,
    drum: Mapping[str, Any] | None = None,
) -> None:
    """Coursed small-unit granite treads, separate risers, ashlar cheek blocks, and E1 drums.
    ``posts`` square posts break each cheek; ``drum`` {radius, plinth_w, plinth_h} swaps the
    side-on drum for a large front-facing one ahead of the cheek."""
    half = w / 2
    tread_t = min(0.065, rise * 0.45)
    for i, (y0, y1, zt) in enumerate(lay["treads"]):
        landing = y1 - y0 > run + 1e-6
        front_end = y0 + run if landing else y1
        back = front_end if i == len(lay["treads"]) - 1 else front_end + 0.03
        # Dressed bullnose granite tread blocks (0.20..0.28 m wide -> >= 4.2 parts/m^2)
        cuts = _joints(-half, half, seed + 2.2 * i, i, 0.20, 0.28)
        for k, (a, b) in enumerate(zip(cuts, cuts[1:], strict=False)):
            wear = (0.008 + 0.006 * _ri(seed, i, k, 4.4)) * min(1.0, (b - a) / 0.5)
            _block(
                bm,
                a + 0.004,
                b - 0.004,
                y0 - NOSING + oy,
                back + oy,
                zt - tread_t,
                zt,
                zt - 0.002,
                step,
                axis="x",
                r=0.015,
                seg=1,
                sag=wear,
            )
        # Discrete stone riser courses supporting the overhang (>= 8 parts/m^2)
        rz0 = max(0.0, zt - rise - 0.02)
        rz1 = zt - tread_t + 0.005
        if rz1 - rz0 >= 0.04:
            rcuts = _joints(-half, half, seed + 5.7 * i, i + 1, 0.22, 0.30)
            for a, b in zip(rcuts, rcuts[1:], strict=False):
                _block(
                    bm,
                    a + 0.004,
                    b - 0.004,
                    y0 + oy,
                    y0 + 0.10 + oy,
                    rz0,
                    rz1,
                    rz1,
                    stone,
                    axis="x",
                    r=0.014,
                    seg=1,
                )
        if landing:
            fy0, fy1 = front_end + 0.03, y1
            nr = max(1, round((fy1 - fy0) / 0.28))
            for r in range(nr):
                a0 = fy0 + (fy1 - fy0) * r / nr
                a1 = fy0 + (fy1 - fy0) * (r + 1) / nr
                xs = _joints(-half, half, seed + 11, r + 10 * i, 0.22, 0.28)
                for k, (u0, u1) in enumerate(zip(xs, xs[1:], strict=False)):
                    j = 0.003 * (_ri(seed, r, k, 6.6) - 0.5)
                    _block(
                        bm,
                        a0 + 0.004 + oy,
                        a1 - 0.004 + oy,
                        u0 + 0.004,
                        u1 - 0.004,
                        zt - 0.06,
                        zt - 0.002 + j,
                        zt - 0.002 - j,
                        step,
                        axis="y",
                        r=0.012,
                        seg=1,
                        sag=0.005,
                    )

    # Cheek walls built of small facing ashlar stones (<= 0.20 m^2 each -> >= 5 parts/m^2)
    top = _cheek_top(lay, ch)
    c0 = 0.0  # the cheek's front end
    if drum:
        c0 = DRUM_PLINTH_D - NOSING - 0.01
        top = [(c0, _line_at(top, c0)), *[q for q in top if q[0] > c0 + 0.02]]
    drum_r = 0.38
    drum_half_t = 0.11
    for sx in (-1, 1):
        xc = sx * (half + ct / 2)
        b0, b1 = xc - ct / 2, xc + ct / 2
        bm_mid = xc
        halves = ((b0, bm_mid - 0.04, seed + 3 * sx), (bm_mid + 0.04, b1, seed + 19 * sx))
        slices = []  # thick cheeks: split each half across its depth (stones <= ~0.24 m deep)
        for h0, h1, hseed in halves:
            ns = max(1, math.ceil((h1 - h0) / 0.24 - 1e-6))
            for q in range(ns):
                lo = h0 + (h1 - h0) * q / ns + (0.004 if q else 0.0)
                hi = h0 + (h1 - h0) * (q + 1) / ns - (0.004 if q + 1 < ns else 0.0)
                slices.append((lo, hi, hseed + 7 * q))
        for face_b0, face_b1, fseed in slices:
            top_line = [(a + oy, z) for a, z in top]
            zmax = max(z for _, z in top_line)
            z_cur, row = 0.0, 0
            while z_cur < zmax - 0.02:
                rh = 0.16 + 0.06 * _ri(fseed, row, 3.1)
                if zmax - (z_cur + rh) < 0.10:
                    rh = zmax - z_cur
                z_next = z_cur + rh
                ys = _joints(oy + c0, L + oy, fseed, row, 0.24, 0.36)
                for k, (u0, u1) in enumerate(zip(ys, ys[1:], strict=False)):
                    proud = 0.004 * (_ri(fseed, row, k, 1.7) - 0.5)
                    pts = _min_line(top_line, u0 + 0.004, u1 - 0.004, z_next - 0.004)
                    for (p0, t0), (p1, t1) in zip(pts, pts[1:], strict=False):
                        if min(t0, t1) - z_cur < 0.04 or p1 - p0 < 0.05:
                            continue
                        _block(
                            bm,
                            p0,
                            p1,
                            face_b0 - proud,
                            face_b1 + proud,
                            z_cur + (0.004 if row else 0.0),
                            t0,
                            t1,
                            stone,
                            axis="y",
                            r=0.015,
                            seg=1,
                        )
                z_cur = z_next
                row += 1
        # Segmented coping stones along the cheek top (not one continuous 12 m monolithic bar)
        for (a0, z0), (a1, z1) in zip(top, top[1:], strict=False):
            if a1 - a0 < 0.04:
                continue
            nk = max(1, round((a1 - a0) / 0.34))
            for k in range(nk):
                t0, t1 = k / nk, (k + 1) / nk
                qa = a0 + (a1 - a0) * t0 + 0.004
                qb = a0 + (a1 - a0) * t1 - 0.004
                za = z0 + (z1 - z0) * t0 + CHEEK_COPING_H
                zb = z0 + (z1 - z0) * t1 + CHEEK_COPING_H
                _block(
                    bm,
                    qa + oy,
                    qb + oy,
                    b0 - 0.03,
                    b1 + 0.03,
                    min(za, zb) - CHEEK_COPING_H - 0.01,
                    za,
                    zb,
                    stone,
                    axis="y",
                    r=0.016,
                    seg=1,
                )
        for k in range(posts):  # square posts: a dressed shaft and a capstone above the coping
            ym = c0 + (L - c0) * (k + 1) / (posts + 1)
            ya, yb = ym - CHEEK_POST_D / 2, ym + CHEEK_POST_D / 2
            zt = _line_at(top, yb) + CHEEK_COPING_H + 0.10
            za = _line_at(top, ya) - 0.25
            g = 0.05
            _block(bm, ya + oy, yb + oy, b0 - g, b1 + g, za, zt, zt, stone, axis="y", r=0.02)
            ya, yb, g = ya - 0.04, yb + 0.04, g + 0.04
            zc = zt + 0.12
            _block(bm, ya + oy, yb + oy, b0 - g, b1 + g, zt, zc, zc, stone, axis="y", r=0.025)
        if drum:
            xd = sx * (half + float(drum["plinth_w"]) / 2)
            _front_drum(bm, xd, oy - NOSING, drum, seed + 41 * sx, stone)
            continue
        # Bottom-end drum stone on a plinth (抱鼓石) matching E1 drum_stones
        pz = top[0][1] - 0.02
        add_rounded_box(
            bm,
            (xc, oy + drum_r + 0.04, pz + 0.10),
            AXES_XYZ,
            (ct + 0.04, 2 * drum_r + 0.02, 0.20),
            radius=0.02,
            segments=2,
            mat_idx=stone,
        )
        prof = [
            (0.0, -drum_half_t),
            (drum_r - 0.03, -drum_half_t),
            (drum_r, -drum_half_t + 0.03),
            (drum_r, drum_half_t - 0.03),
            (drum_r - 0.03, drum_half_t),
            (0.0, drum_half_t),
        ]
        add_lathe_axis(
            bm,
            [(r, z) for r, z in prof],
            origin=(xc, oy + drum_r + 0.04, pz + 0.20 + drum_r),
            axis=X_AXIS,
            segments=20,
            mat_idx=stone,
        )
        for bz in (-1, 1):  # drum bosses
            add_lathe_axis(
                bm,
                [(0.0, 0.0), (0.07, 0.0), (0.06, 0.025), (0.0, 0.03)],
                origin=(xc + bz * drum_half_t, oy + drum_r + 0.04, pz + 0.20 + drum_r),
                axis=(bz, 0.0, 0.0),
                segments=12,
                mat_idx=stone,
            )


def _saddle(half: float, h: float) -> list[Pt2]:
    """Saddleback coping section, s across, t up; drips both sides."""
    return ease_polygon_corners(
        [
            (-half - 0.04, 0.0),
            (half + 0.04, 0.0),
            (half + 0.04, h * 0.45),
            (0.0, h),
            (-half - 0.04, h * 0.45),
        ],
        0.008,
        min_turn_deg=20.0,
    )


# ---------------------------------------------------------------------------
# Battered retaining wall
# ---------------------------------------------------------------------------


def retaining_extent(p: Mapping[str, Any]) -> dict[str, float]:
    """Y extents relative to the front-face base (y = 0, front toward -Y): ``front`` (most -Y
    point: piers / footing), ``back`` (+Y), and ``shift`` = the asset-frame y of the front-face
    base, so a planner puts the asset centre at ``wall_line - shift`` (front toward -Y)."""
    t = float(p.get("thickness", 0.6))
    piers = bool(p.get("pier_spacing", 4.0))
    front = -max(FOOTING_PROUD + 0.003, PIER_PROUD + 0.003 if piers else 0.0, WALL_COPING_OVER)
    if p.get("buttress"):
        front = min(front, -float(p["buttress"]["proud"]) - 0.01)
    back = t + (3.25 if p.get("parapet_m") else 0)
    return {"front": front, "back": back, "shift": -(front + back) / 2}


def retaining_size(p: Mapping[str, Any]) -> tuple[float, float, float]:
    ext = retaining_extent(p)
    h = float(p["height"])
    return (
        round(float(p["length"]), 4),
        round(ext["back"] - ext["front"], 4),
        round(h + float(p.get("parapet_m", WALL_COPING_H)), 4),
    )


def buttress_spans(p: Mapping[str, Any]) -> list[tuple[float, float, int]]:
    """Plan extents ``(x0, x1, outward sign)`` at the foot of the two big buttresses."""
    b, op = p.get("buttress"), p.get("opening")
    if not b or not op:
        return []
    off = float(op["width"]) / 2 + float(b["inset"])
    wide = float(b["width"]) + float(b["flare"])
    at = float(op["at"])
    return [(at - off - wide, at - off, -1), (at + off, at + off + wide, 1)]


def _buttress(
    bm,
    span: tuple[float, float, int],
    b: Mapping[str, Any],
    sy: float,
    h: float,
    batter: float,
    seed: float,
    stone: int,
    coping: int,
) -> None:
    """Broad raking buttress: plumb inner edge, outer edge flaring to the foot, coursed front
    leaning back from ``proud`` metres out at the ground to just proud of the wall top."""
    x0, x1, sgn = span
    flare, proud = float(b["flare"]), float(b["proud"])
    top = h - 0.16
    y_top = sy + batter * top - 0.22

    def face(z: float) -> float:
        return sy - proud + (y_top - (sy - proud)) * z / top

    back = sy + batter * h + 0.04
    for row, (z0, z1) in enumerate(_courses(top, seed)):
        shrink = flare * (z0 + z1) / 2 / top
        a, c = (x0 + shrink, x1) if sgn < 0 else (x0, x1 - shrink)
        xs = _joints(a, c, seed, row, 0.36, 0.62)
        for k, (u0, u1) in enumerate(zip(xs, xs[1:], strict=False)):
            j = 0.012 * (_ri(seed, row, k, 1.7) - 0.5)
            lean = (face(z0) - j, face(z1) - j)
            zb = z0 + (0.004 if row else 0.0)
            _block(
                bm,
                u0 + 0.004,
                u1 - 0.004,
                face(z0) - j,
                back,
                zb,
                z1 - 0.004,
                z1 - 0.004,
                stone,
                r=0.022,
                front_b=lean,
            )
    a, c = (x0 + flare, x1) if sgn < 0 else (x0, x1 - flare)
    _block(bm, a - 0.03, c + 0.03, y_top - 0.04, back, top, h, h, coping, r=0.02)


def build_retaining_wall(bm, p: Mapping[str, Any], mi: Mapping[str, int]) -> None:
    """Coursed granite retaining wall: projecting footing, battered ashlar face (blocks leaned
    with the batter), rubble core to the vertical back, coping with a front drip, buttress piers
    with weathered caps, clay weep pipes; an ``opening`` {at, width} keeps the body to full
    height but swaps the coping for flush threshold slabs (a stair arrives there)."""
    if rustic(p):
        from blender_lib.kits.stonework import build_rustic_wall

        build_rustic_wall(bm, p, mi)
        return
    length, h = float(p["length"]), float(p["height"])
    t, batter = float(p.get("thickness", 0.6)), float(p.get("batter", 0.08))
    spacing = float(p.get("pier_spacing", 4.0) or 0.0)
    seed = float(p.get("seed", 7))
    stone = _idx(mi, "stone")
    coping = _idx(mi, "coping", "stone")
    core = _idx(mi, "core", "stone")
    ext = retaining_extent(p)
    sy = ext["shift"]  # asset y of the front-face base
    x0, x1 = -length / 2, length / 2
    op = p.get("opening")
    gap = None
    if op:
        gap = (float(op["at"]) - float(op["width"]) / 2, float(op["at"]) + float(op["width"]) / 2)
    body_top = h - (0.0 if not gap else 0.0)
    # footing course (projecting)
    _ashlar_run(
        bm,
        x0,
        x1,
        sy - FOOTING_PROUD,
        sy + FACE_DEPTH + FOOTING_PROUD,
        [(x0, FOOTING_H), (x1, FOOTING_H)],
        seed + 1,
        stone,
        axis="x",
        lo=0.7,
        hi=1.2,
        base=0.0,
    )
    # battered ashlar face: blocks lean back with the batter
    face_top = body_top - 0.01
    _ashlar_run(
        bm,
        x0,
        x1,
        sy,
        sy + FACE_DEPTH,
        [(x0, face_top), (x1, face_top)],
        seed,
        stone,
        axis="x",
        lo=0.55,
        hi=1.15,
        base=FOOTING_H,
        batter=batter,
    )
    # rubble core: from behind the face blocks to the vertical back
    cy0 = sy + 0.18
    v2 = bool(p.get("masonry_v2", False))
    if v2:
        # Grooved back face every ~0.38 m eliminates > 0.6 m flat panels (`DETAIL_PLAIN_PANELS`).
        yb = sy + t
        sec: list[Pt2] = [(cy0, FOOTING_H), (yb, FOOTING_H)]
        z0_c, z1_c = FOOTING_H, h - 0.02
        nb_c = max(1, round((z1_c - z0_c) / 0.38))
        bh_c = (z1_c - z0_c) / nb_c
        for k in range(nb_c):
            zb = z0_c + (k + 1) * bh_c
            if k < nb_c - 1 and bh_c > 0.12:
                sec.extend([(yb, zb - 0.02), (yb - 0.018, zb), (yb, zb + 0.02)])
        sec.extend([(yb, z1_c), (cy0 + batter * h, z1_c)])
        sec = ease_polygon_corners(sec, 0.014)
    else:
        sec = [
            (cy0, FOOTING_H),
            (sy + t, FOOTING_H),
            (sy + t, h - 0.02),
            (cy0 + batter * h, h - 0.02),
        ]
    for a, b in cut_interval(x0 + 0.02, x1 - 0.02, []):
        add_sweep(bm, sec, [(b, 0.0, 0.0), (a, 0.0, 0.0)], up=UP, mat_idx=core)
    # coping (front drip) on the solid runs; threshold slabs over the opening
    fy = sy + batter * h  # face line at the top
    cop = ease_polygon_corners(
        [
            (fy - WALL_COPING_OVER, 0.0),
            (fy - WALL_COPING_OVER + 0.025, 0.0),
            (fy - WALL_COPING_OVER + 0.025, 0.015),
            (fy - WALL_COPING_OVER + 0.04, 0.015),
            (fy - WALL_COPING_OVER + 0.04, 0.0),
            (sy + t, 0.0),
            (sy + t, WALL_COPING_H * 0.8),
            (fy - WALL_COPING_OVER, WALL_COPING_H),
        ],
        0.006,
        min_turn_deg=25.0,
    )
    holes = [gap] if gap else []
    for a, b in cut_interval(x0, x1, holes):
        n = max(1, round((b - a) / 0.9))
        for k in range(n):  # one coping stone per ~0.9 m
            u0 = a + (b - a) * k / n + 0.004
            u1 = a + (b - a) * (k + 1) / n - 0.004
            add_sweep(bm, cop, [(u1, 0.0, h), (u0, 0.0, h)], up=UP, mat_idx=coping)
    if gap:
        g0, g1 = max(x0, gap[0]), min(x1, gap[1])
        n = max(1, round((g1 - g0) / 1.1))
        for k in range(n):
            u0 = g0 + (g1 - g0) * k / n + 0.004
            u1 = g0 + (g1 - g0) * (k + 1) / n - 0.004
            _block(bm, u0, u1, fy - 0.03, sy + t, h - 0.14, h, h, coping, axis="x", r=0.02)
    # buttress piers
    big = buttress_spans(p)
    for k, span in enumerate(big):
        _buttress(bm, span, p["buttress"], sy, h, batter, seed + 101 * (k + 1), stone, coping)
    if spacing > 0:
        nb = max(1, round(length / spacing))
        for k in range(nb + 1):
            x = x0 + length * k / nb
            if any(a - 1.2 < x < c + 1.2 for a, c, _ in big):
                continue  # the big buttress takes this pier's place
            x = min(max(x, x0 + PIER_W / 2 + 0.03), x1 - PIER_W / 2 - 0.03)
            if gap and gap[0] - PIER_W < x < gap[1] + PIER_W:
                continue
            ph = h - 0.30
            pb = batter + 0.06  # piers lean a little more than the wall
            fb0 = sy - PIER_PROUD - pb * FOOTING_H  # face at the footing top = sy - PIER_PROUD
            fb1 = fb0 + pb * ph
            _ashlar_run(
                bm,
                x - PIER_W / 2,
                x + PIER_W / 2,
                fb0,
                sy + 0.05,
                [(x - PIER_W / 2, ph), (x + PIER_W / 2, ph)],
                seed + 17 * k,
                stone,
                axis="x",
                lo=0.6,
                hi=0.7,
                base=FOOTING_H,
                batter=pb,
            )
            rings = []  # weathered pier cap sloping back into the wall
            for yy, dz, g in (
                (fb1 - 0.04, 0.0, 0.03),
                (fb1 - 0.04, 0.05, 0.03),
                (sy + 0.12, 0.20, 0.0),
            ):
                rings.append(
                    [
                        (x + u, yy, ph + dz + v)
                        for u, v in rounded_rect_profile(PIER_W + 2 * g, 0.10, 0.02, segments=2)
                    ]
                )
            add_loft(bm, rings, mat_idx=coping)
    # weep pipes every ~2.4 m, 0.45 m up
    nw = max(1, round(length / 2.4))
    for k in range(nw):
        x = x0 + length * (k + 0.5) / nw
        if gap and gap[0] - 0.2 < x < gap[1] + 0.2:
            continue
        if spacing > 0 and any(
            abs(x - (x0 + length * j / max(1, round(length / spacing)))) < PIER_W
            for j in range(round(length / spacing) + 1)
        ):
            x += 0.6
        if any(a - 0.1 < x < c + 0.1 for a, c, _ in big):
            continue
        z = FOOTING_H + 0.22
        add_rod(
            bm,
            (x, sy + batter * z - 0.04, z),
            (x, sy + 0.20, z),
            0.045,
            segments=12,
            end_ease=0.006,
            mat_idx=stone,
        )


# ---------------------------------------------------------------------------
# Three-bay stone paifang
# ---------------------------------------------------------------------------


def paifang_layout(p: Mapping[str, Any]) -> dict[str, Any]:
    bays = int(p.get("bays", 3))
    span = float(p.get("span", 3.6))  # centre bay, post axis to post axis
    side = float(p.get("side_span", 2.5))
    pw = float(p.get("post_w", 0.40))
    hc = float(p.get("height", 6.2))  # centre roof ridge
    posts = [-span / 2, span / 2]
    if bays == 3:
        posts = [-span / 2 - side, -span / 2, span / 2, span / 2 + side]
    centre_post_h = hc - 1.70  # beam + bracket + roof + ridge ornament stack above the posts
    side_post_h = centre_post_h - 1.05
    roofs = [(-span / 2, span / 2, centre_post_h)]  # (x0, x1, beam top) per bay
    if bays == 3:
        roofs += [
            (-span / 2 - side, -span / 2, side_post_h),
            (span / 2, span / 2 + side, side_post_h),
        ]
    return {
        "posts": posts,
        "pw": pw,
        "roofs": roofs,
        "centre_post_h": centre_post_h,
        "side_post_h": side_post_h,
        "height": hc,
        "half_w": posts[-1] + 0.64,
    }


def paifang_size(p: Mapping[str, Any]) -> tuple[float, float, float]:
    if p.get("style") == "carved":
        from blender_lib.kits.stonework import carved_paifang_size

        return carved_paifang_size(p)
    lay = paifang_layout(p)
    return (
        round(2 * lay["half_w"], 3),
        round(2 * (ROOF_REACH * 1.07 + 0.006), 3),
        round(lay["height"], 3),
    )


def _roof_section(reach: float, rise: float, z0: float, n: int = 9) -> list[Pt2]:
    """Concave roof slope: (y, z) points from the ridge (y = 0) to the eave (y = reach)."""
    return [(reach * k / n, z0 + rise * (1.0 - k / n) ** 1.7) for k in range(n + 1)]


def _bay_roof(bm, x0: float, x1: float, zb: float, seed: float, tile: int, stone: int) -> float:
    """Tiled double-pitched roof over one bay with lifted eave corners; returns ridge top z."""
    over = 0.62
    a0, a1 = x0 - over, x1 + over
    half = (a1 - a0) / 2
    xc = (a0 + a1) / 2
    rise = 0.62
    zeave = zb + 0.30
    thick = 0.09
    nx = max(8, round((a1 - a0) / 0.25))

    def lift(x: float) -> float:  # 生起: eaves rise toward the corners
        u = abs(x - xc) / half
        return 0.16 * u**3

    def reach(x: float) -> float:
        u = abs(x - xc) / half
        return ROOF_REACH * (1.0 + 0.07 * u**3)

    rings = []
    for k in range(nx + 1):
        x = a0 + (a1 - a0) * k / nx
        top = _roof_section(reach(x), rise, zeave + lift(x))
        upper = [(-y, z) for y, z in reversed(top)] + [(y, z) for y, z in top[1:]]
        lower = [(y, z - thick) for y, z in reversed(upper)]
        rings.append([(x, y, z) for y, z in upper + lower])
    add_loft(bm, rings, mat_idx=tile)
    # barrel-tile rows (筒瓦) following the slope, eave-end discs (瓦当)
    nt = max(2, round((a1 - a0 - 0.2) / TILE_PITCH))
    for k in range(nt + 1):
        x = a0 + 0.1 + (a1 - a0 - 0.2) * k / nt
        top = _roof_section(reach(x), rise, zeave + lift(x), n=8)
        for sy in (-1, 1):
            path = [(x, sy * y, z + 0.028) for y, z in top[1:]]
            add_rod_path(bm, path, 0.032, tile)
            ey, ez = top[-1]
            add_lathe_axis(
                bm,
                [(0.0, 0.0), (0.045, 0.0), (0.045, 0.018), (0.0, 0.02)],
                origin=(x, sy * (ey - 0.005), ez + 0.028),
                axis=(0.0, float(sy), 0.0),
                segments=12,
                mat_idx=tile,
            )
    # ridge with end ornaments (正吻, simplified curl)
    rz = zeave + rise
    ridge = ease_polygon_corners(
        [(-0.10, 0.0), (0.10, 0.0), (0.10, 0.16), (0.06, 0.22), (-0.06, 0.22), (-0.10, 0.16)],
        0.01,
    )
    add_sweep(
        bm, ridge, [(a1 - 0.05, 0.0, rz - 0.04), (a0 + 0.05, 0.0, rz - 0.04)], up=UP, mat_idx=tile
    )
    for sx in (-1, 1):
        ex = xc + sx * (half - 0.08)
        add_blade(
            bm,
            (ex, 0.0, rz + 0.15),
            (ex - sx * 0.10, 0.0, rz + 0.62),
            (0.20, 0.12, 0.05),
            0.07,
            (0.0, 1.0, 0.0),
            segments=2,
            camber=-sx * 0.10,
            mat_idx=tile,
        )
        add_lathe_axis(
            bm,
            [(0.0, 0.0), (0.06, 0.0), (0.075, 0.05), (0.05, 0.11), (0.0, 0.13)],
            origin=(ex - sx * 0.12, 0.0, rz + 0.58),
            axis=UP,
            segments=12,
            mat_idx=tile,
        )
    # eave board under the eaves (stone fascia)
    for sy in (-1, 1):
        add_rounded_box(
            bm,
            (xc, sy * (ROOF_REACH - 0.22), zeave - 0.08),
            AXES_XYZ,
            (a1 - a0 - 0.5, 0.10, 0.12),
            radius=0.015,
            segments=2,
            mat_idx=stone,
        )
    del seed
    return rz + 0.22


def add_rod_path(bm, path: Sequence[Sequence[float]], r: float, mat: int) -> None:
    """Round rod swept along a polyline (barrel tile course)."""
    prof = [
        (r * math.cos(2 * math.pi * k / 6), r * math.sin(2 * math.pi * k / 6)) for k in range(6)
    ]
    add_sweep(bm, prof, path, up=(1.0, 0.0, 0.0), end_ease=0.0, mat_idx=mat)


def _bracket_set(bm, x: float, z: float, stone: int) -> None:
    """Dougong set (simplified): cap block, cross arm with end blocks, projecting arms."""
    add_rounded_box(
        bm, (x, 0.0, z + 0.06), AXES_XYZ, (0.22, 0.22, 0.12), radius=0.02, mat_idx=stone
    )
    add_blade(
        bm,
        (x - 0.34, 0.0, z + 0.16),
        (x + 0.34, 0.0, z + 0.16),
        (0.08, 0.10, 0.08),
        0.10,
        (0.0, 0.0, 1.0),
        segments=2,
        camber=0.03,
        mat_idx=stone,
    )
    for sx in (-1, 0, 1):
        add_rounded_box(
            bm,
            (x + sx * 0.32, 0.0, z + 0.25),
            AXES_XYZ,
            (0.13, 0.13, 0.09),
            radius=0.015,
            mat_idx=stone,
        )
    add_blade(
        bm,
        (x, -0.46, z + 0.24),
        (x, 0.46, z + 0.24),
        (0.06, 0.09, 0.06),
        0.09,
        (0.0, 0.0, 1.0),
        segments=2,
        camber=0.02,
        mat_idx=stone,
    )


def build_paifang(bm, p: Mapping[str, Any], mi: Mapping[str, int]) -> None:
    """Three-bay (or one-bay) granite paifang: plinths, chamfered posts clasped by drum stones,
    two-tier architraves with carved frieze panels, a framed plaque in the centre bay, corner
    brackets (雀替), dougong rows, and a tiled double-pitched roof per bay with lifted eaves."""
    if p.get("style") == "carved":
        from blender_lib.kits.stonework import build_carved_paifang

        build_carved_paifang(bm, p, mi)
        return
    lay = paifang_layout(p)
    seed = float(p.get("seed", 9))
    stone = _idx(mi, "stone")
    tile = _idx(mi, "roof_tile", "stone")
    plaque = _idx(mi, "plaque", "stone")
    pw = lay["pw"]
    posts = lay["posts"]
    inner = {posts[1], posts[2]} if len(posts) == 4 else set(posts)
    for x in posts:
        top = lay["centre_post_h"] if x in inner else lay["side_post_h"]
        add_rounded_box(  # plinth
            bm,
            (x, 0.0, PLINTH_H / 2),
            AXES_XYZ,
            (pw + 0.34, pw + 0.70, PLINTH_H),
            radius=0.03,
            segments=2,
            mat_idx=stone,
        )
        rings = []  # chamfered post with a slight entasis
        for z, g in (
            (PLINTH_H - 0.02, 0.012),
            (PLINTH_H + 0.6, 0.0),
            (top - 0.3, -0.012),
            (top, -0.015),
        ):
            rings.append(
                [
                    (x + u, v, z)
                    for u, v in rounded_rect_profile(pw + 2 * g, pw + 2 * g, 0.05, segments=1)
                ]
            )
        add_loft(bm, rings, mat_idx=stone)
        for sy in (-1, 1):  # drum stones clasping the post foot
            add_rounded_box(
                bm,
                (x, sy * (pw / 2 + 0.22), PLINTH_H + 0.28),
                AXES_XYZ,
                (pw * 0.62, 0.44, 0.56),
                radius=0.03,
                segments=2,
                mat_idx=stone,
            )
            add_lathe_axis(
                bm,
                [
                    (0.0, -0.08),
                    (0.24, -0.08),
                    (0.27, -0.05),
                    (0.27, 0.05),
                    (0.24, 0.08),
                    (0.0, 0.08),
                ],
                origin=(x, sy * (pw / 2 + 0.30), PLINTH_H + 0.56 + 0.26),
                axis=X_AXIS,
                segments=20,
                mat_idx=stone,
            )
        # post cap (finial block) above the roof line on the outer posts
    beam_sec = ease_polygon_corners(
        [(-0.16, 0.0), (0.16, 0.0), (0.16, 0.30), (0.13, 0.34), (-0.13, 0.34), (-0.16, 0.30)], 0.012
    )
    for k, (x0, x1, bt) in enumerate(lay["roofs"]):
        a, b = x0 + pw / 2, x1 - pw / 2
        lo_z, hi_z = bt - 1.55, bt - 0.36
        for z in (lo_z, hi_z):  # architraves
            add_sweep(bm, beam_sec, [(b + 0.02, 0.0, z), (a - 0.02, 0.0, z)], up=UP, mat_idx=stone)
        # frieze / plaque between the beams
        fz0, fz1 = lo_z + 0.36, hi_z - 0.02
        if k == 0:
            pwid = min(b - a - 0.6, 1.9)
            add_rounded_box(  # plaque board
                bm,
                (0.0, 0.0, (fz0 + fz1) / 2),
                AXES_XYZ,
                (pwid, 0.16, fz1 - fz0 - 0.06),
                radius=0.02,
                mat_idx=plaque,
            )
            for sy in (-1, 1):  # raised frame both faces
                frame = rounded_rect_profile(pwid + 0.14, fz1 - fz0 + 0.06, 0.04, segments=2)
                path = [(u, sy * 0.10, (fz0 + fz1) / 2 + v) for u, v in frame]
                add_sweep(
                    bm,
                    [(-0.035, -0.02), (0.035, -0.02), (0.03, 0.02), (-0.03, 0.02)],
                    path,
                    up=(0.0, float(sy), 0.0),
                    closed_path=True,
                    mat_idx=stone,
                )
            panels = [(a, -pwid / 2 - 0.12), (pwid / 2 + 0.12, b)]
        else:
            panels = [(a, b)]
        for u0, u1 in panels:  # carved frieze panels: posts + lattice bars
            if u1 - u0 < 0.25:
                continue
            add_rounded_box(
                bm,
                ((u0 + u1) / 2, 0.0, (fz0 + fz1) / 2),
                AXES_XYZ,
                (u1 - u0, 0.10, fz1 - fz0),
                radius=0.015,
                mat_idx=stone,
            )
            nbar = max(2, round((u1 - u0) / 0.16))
            for j in range(1, nbar):
                xx = u0 + (u1 - u0) * j / nbar
                for sy in (-1, 1):
                    add_rounded_box(
                        bm,
                        (xx, sy * 0.06, (fz0 + fz1) / 2),
                        AXES_XYZ,
                        (0.04, 0.025, fz1 - fz0 - 0.10),
                        radius=0.008,
                        mat_idx=stone,
                    )
        for sx, xp in ((1, a), (-1, b)):  # corner brackets under the lower beam
            add_blade(
                bm,
                (xp, 0.0, lo_z - 0.02),
                (xp + sx * 0.62, 0.0, lo_z - 0.01),
                (0.42, 0.20, 0.06),
                0.12,
                (0.0, 1.0, 0.0),
                segments=2,
                camber=-0.10,
                mat_idx=stone,
            )
        # flat board + dougong row on the upper beam
        add_rounded_box(
            bm,
            ((a + b) / 2, 0.0, hi_z + 0.39),
            AXES_XYZ,
            (b - a + 0.5, 0.44, 0.08),
            radius=0.015,
            mat_idx=stone,
        )
        nset = max(2, round((b - a) / 0.85))
        for j in range(nset + 1):
            _bracket_set(bm, a - 0.1 + (b - a + 0.2) * j / nset, hi_z + 0.43, stone)
        _bay_roof(bm, x0, x1, hi_z + 0.43, seed + k, tile, stone)


# ---------------------------------------------------------------------------
# Stone lantern
# ---------------------------------------------------------------------------


def lantern_size(p: Mapping[str, Any]) -> tuple[float, float, float]:
    s = float(p.get("height", 1.9)) / 1.9
    return (round(0.96 * s, 3), round(0.86 * s, 3), round(1.91 * s, 3))


def _ease_open(prof: Sequence[Pt2], e: float) -> list[Pt2]:
    """Chamfer the interior corners of an open (r, z) lathe profile by ``e`` (end points kept)."""
    out = [prof[0]]
    for a, b, c in zip(prof, prof[1:], prof[2:], strict=False):
        d1, d2 = math.dist(a, b), math.dist(b, c)
        v1 = ((a[0] - b[0]) / d1, (a[1] - b[1]) / d1)
        v2 = ((c[0] - b[0]) / d2, (c[1] - b[1]) / d2)
        if v1[0] * v2[0] + v1[1] * v2[1] > -0.5 or b[0] <= 1e-6:  # nearly straight / on axis
            out.append(b)
            continue
        k = min(e, 0.4 * d1, 0.4 * d2)
        out += [(b[0] + v1[0] * k, b[1] + v1[1] * k), (b[0] + v2[0] * k, b[1] + v2[1] * k)]
    out.append(prof[-1])
    return out


def build_stone_lantern(bm, p: Mapping[str, Any], mi: Mapping[str, int]) -> None:
    """Hexagonal stone lantern (石灯笼): footing, base ringed with lotus petals, turned shaft with
    collars, middle platform, fire box with six posts, sill / lintel and window frames, concave
    hexagonal roof with ridge ribs and upturned corner curls, jewel finial."""
    s = float(p.get("height", 1.9)) / 1.9
    stone = _idx(mi, "stone")

    def lathe(prof: Sequence[Pt2], z: float, seg: int = 6) -> None:
        add_lathe_axis(
            bm,
            [(r * s, h * s) for r, h in _ease_open(prof, 0.012)],
            origin=(0.0, 0.0, z * s),
            axis=UP,
            segments=seg,
            mat_idx=stone,
        )

    lathe([(0.0, 0.0), (0.43, 0.0), (0.43, 0.10), (0.38, 0.12), (0.0, 0.12)], 0.0)
    lathe(
        [
            (0.0, 0.0),
            (0.34, 0.0),
            (0.34, 0.08),
            (0.30, 0.12),
            (0.22, 0.18),
            (0.16, 0.20),
            (0.0, 0.20),
        ],
        0.12,
    )
    for k in range(12):  # lotus petals round the base
        a = math.radians(30 * k + 15)
        ca, sa = math.cos(a), math.sin(a)
        add_blade(
            bm,
            (0.17 * s * ca, 0.17 * s * sa, 0.31 * s),
            (0.29 * s * ca, 0.29 * s * sa, 0.215 * s),
            (0.05 * s, 0.10 * s, 0.03 * s),
            0.025 * s,
            (ca, sa, 0.6),
            segments=2,
            camber=0.015 * s,
            mat_idx=stone,
        )
    lathe(  # shaft with a mid collar
        [
            (0.0, 0.0),
            (0.12, 0.0),
            (0.11, 0.10),
            (0.10, 0.28),
            (0.125, 0.31),
            (0.135, 0.34),
            (0.125, 0.37),
            (0.10, 0.40),
            (0.10, 0.58),
            (0.12, 0.62),
            (0.0, 0.62),
        ],
        0.32,
        seg=20,
    )
    lathe([(0.0, 0.0), (0.16, 0.0), (0.30, 0.10), (0.33, 0.14), (0.33, 0.18), (0.0, 0.18)], 0.94)
    zb, zt = 1.12, 1.42
    lathe([(0.0, 0.0), (0.26, 0.0), (0.26, 0.04), (0.0, 0.04)], zb - 0.02)  # sill
    for k in range(6):  # posts on the hexagon corners
        a = math.radians(60 * k)
        ca, sa = math.cos(a), math.sin(a)
        add_rounded_box(
            bm,
            (0.215 * s * ca, 0.215 * s * sa, (zb + zt) / 2 * s),
            ((ca, sa, 0.0), (-sa, ca, 0.0), UP),
            (0.06 * s, 0.07 * s, (zt - zb) * s),
            radius=0.012 * s,
            mat_idx=stone,
        )
        m = math.radians(60 * k + 30)  # window frame on each face (open centre)
        cm, sm = math.cos(m), math.sin(m)
        r = 0.205 * s
        wz0, wz1, hw = (zb + 0.04) * s, (zt - 0.04) * s, 0.065 * s
        frame = [
            (r * cm - hw * sm, r * sm + hw * cm, wz0),
            (r * cm - hw * sm, r * sm + hw * cm, wz1),
            (r * cm + hw * sm, r * sm - hw * cm, wz1),
            (r * cm + hw * sm, r * sm - hw * cm, wz0),
        ]
        add_sweep(
            bm,
            rounded_rect_profile(0.022 * s, 0.024 * s, 0.007 * s, segments=2),
            frame,
            up=(cm, sm, 0.0),
            closed_path=True,
            mat_idx=stone,
        )
    lathe([(0.0, 0.0), (0.27, 0.0), (0.27, 0.05), (0.0, 0.05)], zt)  # lintel
    roof = [
        (0.0, 0.0),
        (0.40, 0.0),
        (0.42, 0.035),
        (0.36, 0.07),
        (0.28, 0.11),
        (0.20, 0.16),
        (0.13, 0.21),
        (0.07, 0.25),
        (0.0, 0.27),
    ]
    lathe(roof, zt + 0.05)
    for k in range(6):
        a = math.radians(60 * k)
        ca, sa = math.cos(a), math.sin(a)
        rib = [(0.07, 0.25), (0.13, 0.21), (0.20, 0.16), (0.28, 0.11), (0.36, 0.07), (0.40, 0.04)]
        add_sweep(  # ridge rib down each roof hip
            bm,
            [
                (0.014 * s * math.cos(math.pi * j / 6), 0.016 * s * math.sin(math.pi * j / 6))
                for j in range(7)
            ],
            [(r * s * ca, r * s * sa, (zt + 0.05 + z + 0.004) * s) for r, z in rib],
            up=UP,
            mat_idx=stone,
        )
        add_blade(  # upturned corner curl
            bm,
            (0.38 * s * ca, 0.38 * s * sa, (zt + 0.09) * s),
            (0.47 * s * ca, 0.47 * s * sa, (zt + 0.17) * s),
            (0.07 * s, 0.05 * s, 0.03 * s),
            0.04 * s,
            (-sa, ca, 0.0),
            segments=2,
            camber=0.02 * s,
            mat_idx=stone,
        )
    lathe(  # jewel finial
        [
            (0.0, 0.0),
            (0.06, 0.0),
            (0.06, 0.03),
            (0.045, 0.05),
            (0.07, 0.08),
            (0.075, 0.11),
            (0.05, 0.15),
            (0.0, 0.18),
        ],
        zt + 0.31,
        seg=16,
    )


# ---------------------------------------------------------------------------
# Approach walk (sando paving on the terrace)
# ---------------------------------------------------------------------------


def build_sando_walk(bm, p: Mapping[str, Any], mi: Mapping[str, int]) -> None:
    """Shrine-approach paving along Y: courses of large granite slabs (a long centre slab
    flanked by side slabs, alternating with two half-width slabs), each eased and foot-worn,
    between eased kerb stones. Same envelope as the yard ``path`` piece."""
    length, width = float(p["length"]), float(p["width"])
    seed = float(p.get("seed", 4))
    paving = _idx(mi, "paving")
    kerb = _idx(mi, "kerb", "paving")
    joint, ft = 0.01, 0.07
    top = PATH_KERB_H - 0.01
    y, r = -length / 2, 0
    while y < length / 2 - 0.05:
        depth = 0.55 + 0.35 * _ri(seed, r, 1)
        y1 = min(length / 2, y + depth)
        if length / 2 - y1 < 0.3:
            y1 = length / 2
        if r % 2:
            cuts = [-width / 2, (0.08 * _ri(seed, r, 2) - 0.04) * width, width / 2]
        else:
            c = 0.30 * width
            cuts = [-width / 2, -c, c, width / 2]
        for k, (a, b) in enumerate(zip(cuts, cuts[1:], strict=False)):
            j = _ri(seed, r, k, 3)
            zt = top - 0.004 * j
            _block(
                bm,
                a + joint / 2,
                b - joint / 2,
                y + joint / 2,
                y1 - joint / 2,
                zt - ft,
                zt,
                zt - 0.003 * (_ri(seed, r, k, 4) - 0.5),
                paving,
                axis="x",
                r=0.014,
                seg=2,
                sag=0.004 + 0.004 * j,
            )
        y, r = y1, r + 1
    nk = max(1, round(length / 1.1))
    kl = length / nk
    for sx in (-1, 1):
        x0 = sx * width / 2
        x1 = sx * (width / 2 + PATH_KERB_W)
        for k in range(nk):
            ya = -length / 2 + kl * k + (0.003 if k else 0.0)
            yb = -length / 2 + kl * (k + 1) - (0.003 if k < nk - 1 else 0.0)
            _block(
                bm,
                ya,
                yb,
                min(x0, x1),
                max(x0, x1),
                0.0,
                PATH_KERB_H,
                PATH_KERB_H,
                kerb,
                axis="y",
                r=0.02,
                seg=2,
                sag=0.003 + 0.003 * _ri(seed, sx, k, 5),
            )


def build_forecourt(bm, p: Mapping[str, Any], mi: Mapping[str, int]) -> None:
    """Worn stone flags over the ``rects`` ``[x0, y0, x1, y1]`` of a stair foot (piece frame), in
    courses of uneven depth and broken joints. All rects share one course grid."""
    w, d = float(p["width"]), float(p["depth"])
    seed, paving = float(p.get("seed", 4)), _idx(mi, "paving")
    y, r = -d / 2, 0
    while y < d / 2 - 0.02:
        y1 = min(d / 2, y + 0.32 + 0.34 * _ri(seed, r, 1))
        if d / 2 - y1 < 0.25:
            y1 = d / 2
        cuts = _joints(-w / 2, w / 2, seed, r, 0.34, 1.10)
        for x0, ya, x1, yb in p["rects"]:
            lo, hi = max(y, float(ya)), min(y1, float(yb))
            if hi - lo < 0.06:
                continue
            x0, x1 = float(x0), float(x1)
            # A joint too close to the edge would leave a sliver: drop it.
            inner = [c for c in cuts if x0 + 0.12 < c < x1 - 0.12]
            for k, (a, b) in enumerate(itertools.pairwise([x0, *inner, x1])):
                j = _ri(seed, r, k, 3)
                _block(
                    bm,
                    a + 0.006,
                    b - 0.006,
                    lo + 0.006,
                    hi - 0.006,
                    0.0,
                    FORECOURT_T - 0.008 * j,
                    FORECOURT_T - 0.008 * _ri(seed, r, k, 4),
                    paving,
                    r=0.014,
                    seg=2,
                    sag=0.004 + 0.004 * j,
                )
        y, r = y1, r + 1


PIECES = {
    "stair_flight": build_stair_flight,
    "retaining_wall": build_retaining_wall,
    "paifang": build_paifang,
    "stone_lantern": build_stone_lantern,
    "sando_walk": build_sando_walk,
    "forecourt": build_forecourt,
}
UV_SCALE = {
    "stair_flight": 0.6,
    "retaining_wall": 0.6,
    "paifang": 0.8,
    "stone_lantern": 1.0,
    "sando_walk": 0.6,
    "forecourt": 0.6,
}

__all__ = [
    "PIECES",
    "UV_SCALE",
    "lantern_size",
    "paifang_layout",
    "paifang_size",
    "retaining_extent",
    "retaining_size",
    "stair_layout",
    "stair_size",
]
