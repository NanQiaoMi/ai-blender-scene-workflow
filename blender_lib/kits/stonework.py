"""Rustic hillside stonework (F3b), opt-in through ``hillside.params.stonework = "rustic"`` and
``paifang.style = "carved"``: rock-faced rubble walls, long step stones between block cheeks with
stepped posts, carved drum faces, and a paifang with hipped upturned roofs, corbelled bracket
sets and relief panels.

Same contract as :mod:`blender_lib.kits.approach` (loft / sweep / lathe helpers only, asset frame
centred in X/Y with the bottom at z = 0). Nothing here runs unless a manifest asks for it.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Mapping, Sequence
from typing import Any

from blender_lib.craft_kit import (
    add_lathe_axis,
    add_loft,
    add_rod,
    add_rounded_box,
    add_sweep,
    ease_polygon_corners,
    rounded_rect_profile,
)
from blender_lib.kits.grounds import _hash
from blender_lib.kits.pieces import AXES_XYZ, UP, _idx

Pt2 = tuple[float, float]
Pt3 = tuple[float, float, float]
Frame = Callable[[float, float, float], Pt3]  # (along, up, outward) -> asset frame

JOINT = 0.016  # open joint between rock-faced stones
NEWEL_D = 0.56  # end post of a rustic cheek, length along the stair
CARVED_POST_W = 0.56
CARVED_REACH = 1.05  # eaves reach of the carved gate roofs
CARVED_TIP = 0.10  # the corner horn runs this far past the eaves


# ---------------------------------------------------------------------------
# Rock-faced masonry
# ---------------------------------------------------------------------------


def _outward(rings: list[list[Pt3]]) -> list[list[Pt3]]:
    """Reverse the rings when needed so the loft's faces point outward."""
    a, b = rings[0], rings[-1]
    n = len(a)
    ca = [sum(p[i] for p in a) / n for i in range(3)]
    cb = [sum(p[i] for p in b) / n for i in range(3)]
    mid = rings[len(rings) // 2]
    nrm = [0.0, 0.0, 0.0]
    for p, q in zip(mid, mid[1:] + mid[:1], strict=True):
        nrm[0] += (p[1] - q[1]) * (p[2] + q[2])
        nrm[1] += (p[2] - q[2]) * (p[0] + q[0])
        nrm[2] += (p[0] - q[0]) * (p[1] + q[1])
    along = sum(nrm[i] * (cb[i] - ca[i]) for i in range(3))
    return rings if along >= 0 else [r[::-1] for r in rings]


def rock_block(
    bm,
    frame: Frame,
    a0: float,
    a1: float,
    z0: float,
    zt0: float,
    zt1: float,
    depth: float,
    seed: float,
    mat: int,
    *,
    bulge: float = 0.042,
) -> None:
    """One rock-faced stone: arrises pitched back from a pillowed, slightly skewed face. The top
    may slope from ``zt0`` to ``zt1``; ``depth`` runs back into the wall."""
    w, h = a1 - a0, min(zt0, zt1) - z0
    if w < 0.03 or h < 0.03:
        return
    c = 0.16 * min(w, h)
    jit = [0.10 * min(w, h) * (_hash(seed, k, 4.1) - 0.5) for k in range(8)]

    def top(a: float) -> float:
        return zt0 + (zt1 - zt0) * (a - a0) / w

    base = [
        (a0 + c, z0),
        ((a0 + a1) / 2 + jit[0], z0),
        (a1 - c, z0),
        (a1, z0 + c),
        (a1, top(a1) - c),
        (a1 - c, top(a1 - c)),
        ((a0 + a1) / 2 + jit[1], top((a0 + a1) / 2 + jit[1])),
        (a0 + c, top(a0 + c)),
        (a0, top(a0) - c),
        (a0, z0 + c),
    ]
    ca, cz = (a0 + a1) / 2 + jit[2], z0 + h / 2 + jit[3]
    b = bulge * (0.55 + 0.9 * _hash(seed, 7.7))
    tilt_a, tilt_z = 0.35 * (_hash(seed, 1.3) - 0.5), 0.35 * (_hash(seed, 2.9) - 0.5)
    rings = []
    back = ((0.12, -depth), (0.0, 0.015 - depth))  # the bed arris is knocked off too
    front = ((0.0, -0.012), (0.10, 0.45 * b), (0.30, 0.9 * b), (0.66, b))
    for shrink, out in (*back, *front):
        ring = []
        for k, (a, z) in enumerate(base):
            pa, pz = a + (ca - a) * shrink, z + (cz - z) * shrink
            n = out
            if out > 0:
                n += b * (tilt_a * (pa - ca) / w + tilt_z * (pz - cz) / h) * 2
                n += 0.22 * b * (_hash(seed, k, shrink) - 0.5)
            ring.append(frame(pa, pz, n))
        rings.append(ring)
    add_loft(bm, _outward(rings), mat_idx=mat)


def _rows(z0: float, z1: float, seed: float, lo: float, hi: float) -> list[Pt2]:
    out, z, k = [], z0, 0
    while z < z1 - 0.02:
        h = lo + (hi - lo) * _hash(seed, k, 3.1)
        if z1 - (z + h) < 0.75 * lo:
            h = z1 - z
        out.append((z, z + h))
        z += h
        k += 1
    return out


def rubble_face(
    bm,
    frame: Frame,
    span: Callable[[float, float], Sequence[Pt2]],
    z0: float,
    z1: float,
    seed: float,
    mat: int,
    *,
    lo: float = 0.24,
    hi: float = 0.52,
    row: Pt2 = (0.20, 0.33),
    depth: float = 0.12,
    bulge: float = 0.042,
    top: Sequence[Pt2] | None = None,
) -> None:
    """Broken-coursed rock-faced masonry. ``span(z0, z1)`` lists the runs of a course, ``top``
    is an optional [(a, z)] line the stones are cut to (raking cheeks)."""
    from blender_lib.kits.approach import _min_line

    for r, (za, zb) in enumerate(_rows(z0, z1, seed, *row)):
        for s, (x0, x1) in enumerate(span(za, zb)):
            n = max(1, round((x1 - x0) / ((lo + hi) / 2)))
            w = [lo + (hi - lo) * _hash(seed, r, s, k, 5.3) for k in range(n)]
            scale = (x1 - x0) / sum(w)
            x = x0
            for k in range(n):
                u0, u1 = x + JOINT / 2, x + w[k] * scale - JOINT / 2
                x += w[k] * scale
                key = seed + 13.7 * r + 3.1 * k + 0.7 * s
                g0, g1 = za + JOINT / 2, zb - JOINT / 2
                if top is not None:
                    pts = _min_line(top, u0, u1, g1)
                    for (p0, t0), (p1, t1) in zip(pts, pts[1:], strict=False):
                        if min(t0, t1) - g0 > 0.05 and p1 - p0 > 0.05:
                            rock_block(bm, frame, p0, p1, g0, t0, t1, depth, key, mat, bulge=bulge)
                    continue
                if g1 - g0 > 0.24 and _hash(seed, r, k, 8.8) < 0.16:  # two thin stones
                    gm = g0 + (g1 - g0) * (0.40 + 0.2 * _hash(seed, r, k, 2.2))
                    lower = gm - JOINT / 2
                    rock_block(bm, frame, u0, u1, g0, lower, lower, depth, key, mat, bulge=bulge)
                    g0 = gm + JOINT / 2
                rock_block(bm, frame, u0, u1, g0, g1, g1, depth, key + 0.5, mat, bulge=bulge)


def rubble_planter_ring(bm, w: float, d: float, h: float, seed: float, mat: int) -> None:
    """Planter wall in the same masonry: rock-faced outside, a solid ring behind, no coping."""
    t, inset = 0.32, 0.04
    faces: list[tuple[Frame, float]] = [
        (lambda a, z, n: (a, -d / 2 + inset - n, z), w / 2),
        (lambda a, z, n: (a, d / 2 - inset + n, z), w / 2),
        (lambda a, z, n: (-w / 2 + inset - n, a, z), d / 2),
        (lambda a, z, n: (w / 2 - inset + n, a, z), d / 2),
    ]
    for k, (frame, half) in enumerate(faces):
        run = [(-half + inset, half - inset)]
        rubble_face(
            bm,
            frame,
            lambda _a, _b, run=run: run,
            0.0,
            h,
            seed + 3 * k,
            mat,
            lo=0.26,
            hi=0.48,
            row=(0.20, 0.30),
            bulge=0.026,
        )
    o, i = inset + 0.07, t
    x, y = w / 2, d / 2
    path = [(-x + o, -y + o, 0.0), (-x + o, y - o, 0.0), (x - o, y - o, 0.0), (x - o, -y + o, 0.0)]
    sec = ease_polygon_corners(
        [(0.0, 0.0), (i - o, 0.0), (i - o, h - 0.02), (0.0, h - 0.02)], 0.015
    )
    add_sweep(bm, sec, path, up=UP, closed_path=True, mat_idx=mat)


# ---------------------------------------------------------------------------
# Retaining wall
# ---------------------------------------------------------------------------


# Stones of the retaining wall and its buttresses: long, flat-faced blocks in even courses.
WALL_STONE: dict[str, Any] = {"lo": 0.34, "hi": 0.68, "row": (0.25, 0.34), "bulge": 0.024}

# Facing stones of a stair cheek: a little smaller than the wall's, as the cheek is lower.
CHEEK_STONE: dict[str, Any] = {"lo": 0.31, "hi": 0.60, "row": (0.21, 0.30), "bulge": 0.022}

WALL_INSET = 0.04  # bedding plane behind the face line: about the proudest bulge


def build_rustic_wall(bm, p: Mapping[str, Any], mi: Mapping[str, int]) -> None:
    """Battered retaining wall of small rock-faced stones, the raking buttresses in the same
    masonry, a thin rough coping broken at the stair, and threshold slabs."""
    from blender_lib.kits import approach as ap

    length, h = float(p["length"]), float(p["height"])
    t, batter = float(p.get("thickness", 0.6)), float(p.get("batter", 0.08))
    seed = float(p.get("seed", 7))
    stone, coping = _idx(mi, "stone"), _idx(mi, "coping", "stone")
    core = _idx(mi, "core", "stone")
    sy = ap.retaining_extent(p)["shift"]
    x0, x1 = -length / 2, length / 2
    op = p.get("opening")
    gap = None
    if op:
        half = float(op["width"]) / 2
        gap = (float(op["at"]) - half, float(op["at"]) + half)
    big = ap.buttress_spans(p)
    inset = WALL_INSET  # the pillowed faces stand out to the old face line

    def face(a: float, z: float, n: float) -> Pt3:
        return (a, sy + inset + batter * z - n, z)

    hidden = [(a + 0.55, c - 0.12) if s < 0 else (a + 0.12, c - 0.55) for a, c, s in big]
    if gap:
        hidden.append((gap[0] + 0.12, gap[1] - 0.12))  # the stair stands in front
    runs = ap.cut_interval(x0, x1, sorted(hidden))
    rubble_face(bm, face, lambda _a, _b: runs, 0.0, h - 0.01, seed, stone, **WALL_STONE)
    # solid core with a grooved back (no big flat back panels)
    yb, front = sy + t, sy + 0.10
    sec: list[Pt2] = [(front, 0.0), (yb, 0.0)]
    nb = max(1, round(h / 0.38))
    for k in range(1, nb):
        z = h * k / nb
        sec += [(yb, z - 0.02), (yb - 0.018, z), (yb, z + 0.02)]
    sec += [(yb, h - 0.02), (front + batter * h, h - 0.02)]
    path = [(x1 - 0.02, 0.0, 0.0), (x0 + 0.02, 0.0, 0.0)]
    add_sweep(bm, ease_polygon_corners(sec, 0.014), path, up=UP, mat_idx=core)
    # coping: rough stones of uneven length, height and overhang
    fy, cop = sy + batter * h, ap.WALL_COPING_H
    for s, (a, b) in enumerate(ap.cut_interval(x0, x1, [gap] if gap else [])):
        xs = ap._joints(a, b, seed + 31 * s, 0, 0.45, 0.85)
        for k, (u0, u1) in enumerate(zip(xs, xs[1:], strict=False)):
            over = ap.WALL_COPING_OVER - 0.03 * _hash(seed, s, k)
            drop = 0.03 * _hash(seed, k, s, 6.0) if k else 0.0
            zt = h + cop - drop
            ap._block(
                bm, u0 + 0.008, u1 - 0.008, fy - over, sy + t, h, zt, zt, coping, r=0.03, seg=2
            )
    if gap:
        g0, g1 = max(x0, gap[0]), min(x1, gap[1])
        n = max(1, round((g1 - g0) / 1.1))
        for k in range(n):
            u0 = g0 + (g1 - g0) * k / n + 0.005
            u1 = g0 + (g1 - g0) * (k + 1) / n - 0.005
            ap._block(bm, u0, u1, fy - 0.03, sy + t, h - 0.14, h, h, coping, r=0.02)
    if p.get("parapet_m") and gap:
        # A second line of coursed masonry on the terrace behind the planted coping.
        # Leave the two lantern plinths and the gate approach completely clear.
        rise = float(p["parapet_m"])
        rear = sy + t + 3.25
        for side, (lo, hi) in enumerate(((x0 + 2.0, gap[0] - 1.25), (gap[1] + 1.25, x1 - 2.0))):
            courses = max(2, round((rise - 0.13) / 0.27))
            for j in range(courses + 1):
                cap = j == courses
                z = h + (rise - 0.13) * j / courses
                top = h + rise if cap else z + (rise - 0.13) / courses - 0.009
                joints = ap._joints(lo, hi, seed + side * 97, j, 0.44, 0.78)
                for a, b in zip(joints, joints[1:], strict=False):
                    front = rear - (0.53 if cap else 0.46 + 0.018 * _hash(a, j, seed))
                    ap._block(
                        bm,
                        a + 0.006,
                        b - 0.006,
                        front,
                        rear - (0 if cap else 0.035),
                        z if j else h - 0.065,
                        top,
                        top,
                        coping if cap else stone,
                        r=0.018,
                    )
    for k, span in enumerate(big):
        _rustic_buttress(bm, span, p["buttress"], sy, h, batter, seed + 101 * (k + 1), stone)


def _rustic_buttress(bm, span, b, sy: float, h: float, batter: float, seed: float, mat: int):
    """Raking buttress in the wall's own masonry, up to the coping, with quoined flanks."""
    x0, x1, sgn = span
    flare, proud = float(b["flare"]), float(b["proud"])
    y_top = sy + batter * h - 0.16

    def fy(z: float) -> float:
        return sy - proud + WALL_INSET + (y_top - (sy - proud)) * z / h

    def run(za: float, zb: float) -> list[Pt2]:
        cut = flare * (za + zb) / 2 / h
        return [(x0 + cut, x1)] if sgn < 0 else [(x0, x1 - cut)]

    rubble_face(
        bm,
        lambda a, z, n: (a, fy(z) - n, z),
        run,
        0.0,
        h,
        seed,
        mat,
        **WALL_STONE,
    )
    for side in (-1, 1):  # flanks, from the front stones back into the wall
        for r, (za, zb) in enumerate(_rows(0.0, h, seed + 5 * side, 0.22, 0.32)):
            x_lo, x_hi = run(za, zb)[0]
            xf = x_lo if side < 0 else x_hi
            y0, y1 = fy(zb) + 0.23, sy + batter * za + 0.10
            if y1 - y0 < 0.12:
                continue
            n = max(1, round((y1 - y0) / 0.42))
            for k in range(n):
                a = y0 + (y1 - y0) * k / n + JOINT / 2
                c = y0 + (y1 - y0) * (k + 1) / n - JOINT / 2
                zt = zb - JOINT / 2
                rock_block(
                    bm,
                    lambda u, z, o, xf=xf, side=side: (xf + side * (o - 0.03), u, z),
                    a,
                    c,
                    za + JOINT / 2,
                    zt,
                    zt,
                    0.24,
                    seed + 7 * r + k + side,
                    mat,
                )
    # solid heart behind the stones
    rings = []
    for z in (0.0, h * 0.5, h - 0.03):
        lo, hi = run(z, z)[0]
        y = fy(z) + 0.14
        ring = [(lo + 0.14, y), (hi - 0.14, y), (hi - 0.14, sy + 0.3), (lo + 0.14, sy + 0.3)]
        rings.append([(a, min(c, sy + 0.3 + batter * z), z) for a, c in ring])
    add_loft(bm, _outward(rings), mat_idx=mat)


# ---------------------------------------------------------------------------
# Stair flight
# ---------------------------------------------------------------------------


def rustic_stair_top(p: Mapping[str, Any], line_top: float) -> float:
    """Top of the end posts above a cheek whose line ends at ``line_top``."""
    from blender_lib.kits.approach import CHEEK_COPING_H, RUSTIC_NEWEL_UP

    return line_top + CHEEK_COPING_H + RUSTIC_NEWEL_UP


def _drained_cheek(bm, xc, ct, start, end, line, drains, seed, mat):
    """Through-openings in both leaves, lined returns and full-width bearing stones."""
    from blender_lib.kits import approach as ap

    joints = [start, *[v for a, b, _ in drains for v in (a, b)], end]
    for i, (a, b) in enumerate(zip(joints, joints[1:], strict=False)):
        base = next((z for u, v, z in drains if u <= (a + b) / 2 < v), 0.0)
        if base:
            ap._block(
                bm,
                a - 0.13,
                b + 0.13,
                xc - ct / 2,
                xc + ct / 2,
                base,
                base + 0.19,
                base + 0.19,
                mat,
                axis="y",
            )
            base += 0.19
        # Hold the sloped coping on a continuous core. Cut each return at the drain.
        points = [
            (a, ap._line_at(line, a)),
            *[(y, z) for y, z in line if a < y < b],
            (b, ap._line_at(line, b)),
        ]
        hw = ct / 2 - 0.082
        profile = [(a, base), (b, base)] + [(y, z - 0.012) for y, z in reversed(points)]
        rings = [[(xc + dx, y, z) for y, z in profile] for dx in (-hw, hw)]
        add_loft(bm, _outward(rings), mat_idx=mat)
        for side in (-1, 1):
            xf = xc + side * (ct / 2 - 0.019)
            rubble_face(
                bm,
                lambda u, z, n, xf=xf, side=side: (xf + side * n, u, z),
                lambda _z, _t, a=a, b=b: [(a, b)],
                base,
                max(z for y, z in points),
                seed + i * 97 + side,
                mat,
                lo=0.12,
                hi=0.205,
                row=(0.085, 0.12),
                depth=0.075,
                bulge=0.014,
                top=points,
            )


def build_rustic_stair(bm, p: Mapping[str, Any], mi: Mapping[str, int]) -> None:
    """One flight of long dressed step stones; block cheeks with separate coping stones, a pair
    of stepped posts mid-way, end posts at the terrace, and carved drum stones at the foot."""
    from blender_lib.kits import approach as ap

    lay = ap.stair_layout(p)
    w, ct = float(p.get("width", 3.2)), float(p.get("cheek", 0.45))
    seed, rise = float(p.get("seed", 5)), float(p.get("rise", 0.16))
    step, stone = _idx(mi, "step", "stone"), _idx(mi, "stone")
    L, half = lay["length"], w / 2
    oy = (ap.NOSING - L) / 2
    tread = min(0.085, 0.45 * rise)
    n_steps = len(lay["treads"])
    drains = []
    if p.get("cross_drains"):
        # Two transverse culverts. Locate each lintel below the lowest step it carries.
        for pos in (0.45, 0.73):
            a, b = (pos - 0.072) * L, (pos + 0.072) * L
            clear = a * lay["height"] / L - 0.58
            drains.append((a + oy, b + oy, clear))
        # The continuous stair bed spans the tunnels. End caps stop at their jambs.
        boundaries = [oy + lay["treads"][1][0], *[y for a, b, _ in drains for y in (a, b)], oy + L]
        for a, b in zip(boundaries, boundaries[1:], strict=False):
            base = next((z for u, v, z in drains if u <= (a + b) / 2 < v), 0)
            profile = [(a, base), (b, base)]
            for y0, y1, zt in reversed(lay["treads"]):
                u, v = max(y0 + oy, a), min(y1 + oy, b)
                if v - u > 1e-5:
                    profile.extend(((v, zt - rise), (u, zt - rise)))
            rings = [[(x, y, z) for y, z in profile] for x in (-half, half)]
            add_loft(bm, _outward(rings), mat_idx=stone)
    for i, (y0, y1, zt) in enumerate(lay["treads"]):
        back = y1 + (0.0 if i == n_steps - 1 else 0.05)
        lo, hi = (1.55, 2.20) if drains else (1.05, 1.85)
        cuts = ap._joints(-half, half, seed + 2.2 * i, i, lo, hi)
        for k, (a, b) in enumerate(zip(cuts, cuts[1:], strict=False)):
            sink = 0.006 * _hash(seed, i, k)
            slip = 0.005 * _hash(seed, k, i, 3.0)  # stones have moved a little
            wear = 0.006 + 0.010 * _hash(seed, i, k, 4.4)
            top = zt - sink
            ap._block(
                bm,
                a + 0.003,
                b - 0.003,
                y0 - ap.NOSING + slip + oy,
                back + oy,
                zt - tread,
                top,
                top,
                step,
                r=0.014,
                sag=wear,
            )
            z_lo = max(0.0, zt - rise - 0.02)
            ap._block(  # riser stone, set back under the nosing
                bm,
                a + 0.004,
                b - 0.004,
                y0 + 0.055 + oy,
                y0 + 0.20 + oy,
                z_lo,
                zt - tread + 0.004,
                zt - tread + 0.004,
                stone,
                r=0.006,
                seg=1,
            )
    drum = p.get("drum")
    top = ap._cheek_top(lay, float(p.get("cheek_h", 0.55)))
    c0 = ap.DRUM_PLINTH_D - ap.NOSING - 0.01 if drum else 0.0
    top = [(c0, ap._line_at(top, c0)), *[q for q in top if q[0] > c0 + 0.02]]
    c1 = L - NEWEL_D + 0.04
    line = [(a + oy, z) for a, z in top]
    posts = int(p.get("cheek_posts", 0) or 0)
    for sx in (-1, 1):
        xc = sx * (half + ct / 2)
        if drains:
            _drained_cheek(bm, xc, ct, c0 + oy, L + oy, line, drains, seed + sx * 11, stone)
        else:
            for side in (-1, 1):  # both faces of the cheek
                xf = xc + side * (ct / 2 - 0.03)
                rubble_face(
                    bm,
                    lambda a, z, n, xf=xf, side=side: (xf + side * n, a, z),
                    lambda _a, _b: [(c0 + oy, L + oy)],
                    0.0,
                    max(z for _, z in line),
                    seed + 11 * sx + side,
                    stone,
                    depth=0.12,
                    top=line,
                    **CHEEK_STONE,
                )
            # heart of the cheek
            hw = ct / 2 - 0.09
            prof = [(line[0][0] + 0.02, 0.0), (L + oy - 0.02, 0.0)]
            prof += [(a, z - 0.02) for a, z in reversed(line)]
            prof[2] = (L + oy - 0.02, prof[2][1])
            prof[-1] = (line[0][0] + 0.02, prof[-1][1])
            rings = [[(xc + o, a, z) for a, z in prof] for o in (-hw, hw)]
            add_loft(bm, _outward(rings), mat_idx=stone)
        for (a0, z0), (a1, z1) in zip(top, top[1:], strict=False):
            a1c = min(a1, c1)
            if a1c - a0 < 0.05:
                continue
            slope = (z1 - z0) / (a1 - a0)
            xs = ap._joints(a0, a1c, seed + 5 * sx, 0, 0.42, 0.66)
            for k, (u0, u1) in enumerate(zip(xs, xs[1:], strict=False)):
                up = ap.CHEEK_COPING_H + 0.085 * (_hash(seed, sx, k) - 0.7)
                za = z0 + slope * (u0 - a0) + up
                zb = z0 + slope * (u1 - a0) + up
                g = 0.026 + 0.030 * _hash(seed, k, sx, 2.0)
                _raking_stone(
                    bm, xc, ct / 2 + g, u0 + 0.026 + oy, u1 - 0.026 + oy, za, zb, 0.17, stone
                )
        for k in range(posts):
            ym = c0 + (L - c0) * (k + 1) / (posts + 1)
            for q, (d, up, g) in enumerate(((-0.30, 0.34, 0.05), (0.22, 0.28, 0.075))):
                ya, yb = ym + d - 0.02, ym + d + 0.46
                zt = ap._line_at(top, yb) + ap.CHEEK_COPING_H + up - 0.10
                za = ap._line_at(top, ya) - 0.35
                _post(bm, xc, ct, g, ya + oy, yb + oy, za, zt, seed + q + 9 * k + sx, stone)
        zt = rustic_stair_top(p, top[-1][1])
        za = ap._line_at(top, L - NEWEL_D) - 0.35
        _post(bm, xc, ct - 0.03, 0.05, L - NEWEL_D + oy, L - 0.035 + oy, za, zt, seed + sx, stone)
        if drum:
            xd = sx * (half + float(drum["plinth_w"]) / 2)
            _carved_drum(bm, xd, oy - ap.NOSING, drum, seed + 41 * sx, stone)


def _raking_stone(bm, xc, hw, a0, a1, z0, z1, thick, mat) -> None:
    """Coping stone laid on the rake: weathered top, eased all round."""
    prof = ease_polygon_corners(
        [(-hw, 0.0), (hw, 0.0), (hw, thick - 0.03), (hw * 0.45, thick), (-hw * 0.45, thick)]
        + [(-hw, thick - 0.03)],
        0.024,
    )
    m = thick / 2
    rings = []
    for t, s in ((0.0, 0.90), (0.05, 1.0), (0.95, 1.0), (1.0, 0.90)):
        a, z = a0 + (a1 - a0) * t, z0 + (z1 - z0) * t - thick
        rings.append([(xc + u * (0.5 + 0.5 * s), a, z + m + (v - m) * s) for u, v in prof])
    add_loft(bm, _outward(rings), mat_idx=mat)


def _post(bm, xc, ct, g, y0, y1, z0, zt, seed, mat) -> None:
    """Square cheek post: two shaft stones and a capstone with a weathered top."""
    cap = 0.12
    zm = zt - cap
    zc = z0 + (zm - z0) * (0.5 + 0.1 * _hash(seed, 1.0))
    hw, yc, hd = ct / 2 + g, (y0 + y1) / 2, (y1 - y0) / 2
    for a, b in ((z0, zc - 0.006), (zc + 0.006, zm)):
        size = (2 * hw, 2 * hd, b - a)
        add_rounded_box(
            bm, (xc, yc, (a + b) / 2), AXES_XYZ, size, radius=0.022, segments=2, mat_idx=mat
        )
    rings = []
    for z, s in ((zm, 0.0), (zm + 0.012, 0.045), (zm + 0.075, 0.045), (zt - 0.012, 0.0)):
        rings.append([(xc + u, yc + v, z) for u, v in _rr(hw + s, hd + min(s, 0.03))])
    rings.append([(xc + u, yc + v, zt) for u, v in _rr(hw * 0.7, hd * 0.7)])
    add_loft(bm, _outward(rings), mat_idx=mat)


def _rr(hx: float, hy: float, r: float = 0.022) -> list[Pt2]:
    return list(rounded_rect_profile(2 * hx, 2 * hy, r, segments=2))


def _rod(bm, path: Sequence[Pt3], r: float, mat: int, up: Pt3 = (0.0, 1.0, 0.0)) -> None:
    prof = [(r * math.cos(math.pi * k / 3), r * math.sin(math.pi * k / 3)) for k in range(6)]
    add_sweep(bm, prof, path, up=up, mat_idx=mat)


def _scroll(
    bm, cx, cz, y, r, turn, mat, *, rod: float = 0.021, phase: float = 0.0, loops: float = 1.35
) -> None:
    """Spiral relief on a plane facing -Y / +Y at ``y``."""
    n = 15
    path = []
    for k in range(n + 1):
        t = k / n
        a = phase + turn * 2 * math.pi * loops * t
        q = r * (1.0 - 0.80 * t)
        path.append((cx + q * math.cos(a), y, cz + q * math.sin(a)))
    _rod(bm, path, rod, mat)


def _carved_drum(bm, xc: float, y0: float, drum: Mapping[str, Any], seed: float, mat: int):
    """Drum stone on a stepped plinth, its street face carved: roll rim, beaded ring, a ring of
    scrolls round a seated lotus."""
    from blender_lib.kits.approach import DRUM_PLINTH_D, Y_AXIS

    rad, ph, pw = float(drum["radius"]), float(drum["plinth_h"]), float(drum["plinth_w"])
    dep = DRUM_PLINTH_D

    def fr(a: float, z: float, n: float) -> Pt3:
        return (a, y0 + 0.035 - n, z)

    zm = ph * 0.70
    for a, b, k in ((-0.5, 0.06, 0), (0.06, 0.5, 1)):
        rock_block(
            bm,
            fr,
            xc + pw * a + 0.004,
            xc + pw * b - 0.004,
            0.0,
            zm,
            zm,
            dep - 0.04,
            seed + k,
            mat,
            bulge=0.02,
        )
    size = (pw * 0.80, dep - 0.08, ph - zm)
    center = (xc, y0 + dep / 2 + 0.02, (zm + ph) / 2)
    add_rounded_box(bm, center, AXES_XYZ, size, radius=0.03, segments=2, mat_idx=mat)
    ht, yc, zc = 0.15, y0 + 0.07 + 0.15, ph + rad - 0.015
    prof = [(0.0, -ht), (rad - 0.05, -ht), (rad - 0.012, -ht + 0.03), (rad, -ht + 0.07)]
    prof += [(rad, ht - 0.07), (rad - 0.012, ht - 0.03), (rad - 0.05, ht), (0.0, ht)]
    add_lathe_axis(bm, prof, origin=(xc, yc, zc), axis=Y_AXIS, segments=40, mat_idx=mat)
    front, yf = (0.0, -1.0, 0.0), yc - ht
    rim = rad - 0.045
    for r0, r1, h in ((rim - 0.06, rim, 0.030), (rad * 0.30, rad * 0.36, 0.022)):
        ring = [(r0, -0.01), (r0 + 0.006, h * 0.7), ((r0 + r1) / 2, h), (r1 - 0.006, h * 0.7)]
        ring += [(r1, -0.01)]
        add_lathe_axis(bm, ring, origin=(xc, yf, zc), axis=front, segments=40, mat_idx=mat)
    for k in range(7):  # scroll-work, big and small alternating
        a = 2 * math.pi * k / 7 + 0.3
        q = rad * 0.60
        cx, cz = xc + q * math.cos(a), zc + q * math.sin(a)
        _scroll(bm, cx, cz, yf - 0.006, rad * 0.155, 1 if k % 2 else -1, mat, rod=0.022, phase=a)
    for k in range(8):  # lotus
        a = 2 * math.pi * k / 8
        cx, cz = xc + rad * 0.16 * math.cos(a), zc + rad * 0.16 * math.sin(a)
        pr = [(0.0, -0.01), (rad * 0.085, -0.01), (rad * 0.06, 0.02), (0.0, 0.028)]
        add_lathe_axis(bm, pr, origin=(cx, yf, cz), axis=front, segments=8, mat_idx=mat)
    pr = [(0.0, -0.01), (rad * 0.11, -0.01), (rad * 0.08, 0.035), (0.0, 0.045)]
    add_lathe_axis(bm, pr, origin=(xc, yf, zc), axis=front, segments=12, mat_idx=mat)


# ---------------------------------------------------------------------------
# Carved paifang
# ---------------------------------------------------------------------------


def _frame_moulding(bm, x0, x1, z0, z1, y, s, mat, *, r: float = 0.03, round_ends=False) -> None:
    """Raised roll moulding round a panel on the face at ``y`` (``s`` = -1 / +1 facing)."""
    w, h = x1 - x0, z1 - z0
    rad = h * 0.48 if round_ends else min(r, 0.3 * h)
    loop = rounded_rect_profile(w, h, rad, segments=4 if round_ends else 2)
    path = [((x0 + x1) / 2 + u, y, (z0 + z1) / 2 + v) for u, v in loop]
    prof = [(-0.024, -0.012), (0.024, -0.012), (0.015, 0.030), (-0.015, 0.030)]
    add_sweep(bm, prof, path, up=(0.0, float(s), 0.0), closed_path=True, mat_idx=mat)


def _carved_beam(bm, x0, x1, z0, z1, hy, mat, *, centre: bool) -> None:
    """Architrave with carved faces: scroll panels at the ends, a long cartouche between."""
    size = (x1 - x0, 2 * hy, z1 - z0)
    c = ((x0 + x1) / 2, 0.0, (z0 + z1) / 2)
    add_rounded_box(bm, c, AXES_XYZ, size, radius=0.025, segments=2, mat_idx=mat)
    m, h = 0.05, z1 - z0
    pe = min(0.62, 0.24 * (x1 - x0))
    for s in (-1, 1):
        y = s * (hy + 0.002)
        for a, b in ((x0 + m, x0 + pe), (x1 - pe, x1 - m)):
            _frame_moulding(bm, a, b, z0 + m, z1 - m, y, s, mat)
            n = max(1, round((b - a) / (0.9 * h)))
            for k in range(n):
                cx = a + (b - a) * (k + 0.5) / n
                _scroll(bm, cx, c[2], y, 0.30 * h, 1 if k % 2 else -1, mat, phase=0.8 * k)
        a, b = x0 + pe + m, x1 - pe - m
        _frame_moulding(bm, a, b, z0 + m, z1 - m, y, s, mat, round_ends=centre)
        n = max(2, round((b - a) / (1.0 * h)))
        for k in range(n):
            cx = a + 0.4 * h + (b - a - 0.8 * h) * k / (n - 1)
            _scroll(bm, cx, c[2], y, 0.24 * h, -1 if k % 2 else 1, mat, phase=1.3 * k)


def _arm(bm, c: Pt3, half: float, h: float, w: float, axis: str, mat: int) -> None:
    """Bracket arm (栱): level top, underside swept up at both ends. ``c`` = centre of the top."""
    rings = []
    for t, k in ((-1.0, 0.42), (-0.86, 0.68), (-0.6, 1.0), (0.6, 1.0), (0.86, 0.68), (1.0, 0.42)):
        hh = h * k
        loop = rounded_rect_profile(w, hh, min(0.014, 0.3 * hh), segments=1)
        a = half * t
        ring = []
        for u, v in loop:
            z = c[2] - hh / 2 + v
            ring.append((c[0] + a, c[1] + u, z) if axis == "x" else (c[0] + u, c[1] + a, z))
        rings.append(ring)
    add_loft(bm, _outward(rings), mat_idx=mat)


def _corbel_set(bm, x: float, z: float, h: float, wide: float, mat: int) -> None:
    """Bracket set (斗栱) of three tiers, each reaching further sideways and outward."""
    base = 0.24 * h
    pts = [(z, 0.10), (z + 0.35 * base, 0.10), (z + base, 0.15), (z + base + 0.02, 0.15)]
    rings = [[(x + u, v, zz) for u, v in _rr(q, q, 0.015)] for zz, q in pts]
    add_loft(bm, _outward(rings), mat_idx=mat)
    tier = (h - base) / 3
    for k in range(3):
        top = z + base + tier * (k + 1)
        hx, hy = wide * (0.50 + 0.25 * k), 0.30 + 0.17 * k
        _arm(bm, (x, 0.0, top - 0.06), hx, tier * 0.85, 0.10, "x", mat)
        _arm(bm, (x, 0.0, top - 0.055), hy, tier * 0.85, 0.09, "y", mat)
        for s in (-1, 1):  # bearing blocks at the arm ends
            for cx, cy in ((x + s * (hx - 0.06), 0.0), (x, s * (hy - 0.06))):
                size = (0.13, 0.13, 0.075)
                at = (cx, cy, top - 0.03)
                add_rounded_box(bm, at, AXES_XYZ, size, radius=0.012, segments=1, mat_idx=mat)
            if k:  # outrigger arms on the outer bearing blocks
                at = (x, s * (hy - 0.08), top - 0.005)
                _arm(bm, at, hx * 0.72, tier * 0.7, 0.08, "x", mat)


def _spine(bm, pts: Sequence[Pt2], widths: Sequence[float], y: float, ty: float, mat: int):
    """Flat carved ornament in the XZ plane: a ribbon of varying width along ``pts``."""
    rings = []
    for k, ((x, z), w) in enumerate(zip(pts, widths, strict=True)):
        a, b = pts[max(0, k - 1)], pts[min(len(pts) - 1, k + 1)]
        d = math.hypot(b[0] - a[0], b[1] - a[1])
        nx, nz = -(b[1] - a[1]) / d, (b[0] - a[0]) / d
        loop = rounded_rect_profile(w, ty, 0.25 * min(w, ty), segments=1)
        rings.append([(x + nx * u, y + v, z + nz * u) for u, v in loop])
    add_loft(bm, _outward(rings), mat_idx=mat)


def _ridge_beast(bm, x: float, z: float, s: float, k: float, mat: int) -> None:
    """Ridge-end ornament (吻兽): a curled fish-tail, ``s`` = outward side, ``k`` = height."""
    body = [(-0.10, 0.0), (0.16, 0.12), (0.24, 0.38), (0.12, 0.62), (0.16, 0.84), (0.34, 1.0)]
    pts = [(x + s * k * u, z + k * v) for u, v in body]
    _spine(bm, pts, [k * q for q in (0.40, 0.44, 0.34, 0.26, 0.20, 0.09)], 0.0, 0.15, mat)
    tail = [(0.10, 0.60), (-0.06, 0.76), (-0.22, 0.84), (-0.30, 0.74)]
    pts = [(x + s * k * u, z + k * v) for u, v in tail]
    _spine(bm, pts, [k * q for q in (0.22, 0.20, 0.13, 0.07)], 0.0, 0.12, mat)
    for sy in (-1, 1):
        _scroll(bm, x + s * k * 0.14, z + k * 0.30, sy * 0.08, 0.13 * k, s * sy, mat, rod=0.014)


def _hip_roof(
    bm, x0: float, x1: float, ends: tuple[bool, bool], ze: float, rise: float, beast: float, mat
) -> None:
    """Small hipped roof with swept-up corners over ``x0..x1`` (eaves line). ``ends`` says which
    ends are hipped; a plain end dies against a post."""
    ry = CARVED_REACH
    hip = 0.86
    r0 = x0 + (hip if ends[0] else 0.0)
    r1 = x1 - (hip if ends[1] else 0.0)

    def surf(x: float, y: float) -> float:
        tx = 0.0
        if x < r0:
            tx = (r0 - x) / hip
        elif x > r1:
            tx = (x - r1) / hip
        ty = min(1.0, abs(y) / ry)
        t = min(1.0, max(tx, ty))
        z = ze + rise * (0.35 * (1 - t) + 0.65 * (1 - t) ** 2.0)
        near = 0.0
        if ends[0]:
            near = max(near, 1 - (x - x0) / 1.25)
        if ends[1]:
            near = max(near, 1 - (x1 - x) / 1.25)
        return z + 0.30 * max(0.0, near) ** 2.2 * ty**2.5

    xs = sorted(
        {x0, x1, r0, r1} | {x0 + (x1 - x0) * k / 24 for k in range(25)} | {x0 + 0.06, x1 - 0.06}
    )
    xs = [a for k, a in enumerate(xs) if k == 0 or a - xs[k - 1] > 1e-4]
    ys = [ry * k / 8 for k in range(-8, 9)]
    rings = []
    for x in xs:
        up = [(x, y, surf(x, y)) for y in ys]
        down = [(x, y, surf(x, y) - (0.10 if abs(y) < ry else 0.07)) for y in reversed(ys)]
        rings.append(up + down)
    add_loft(bm, _outward(rings), mat_idx=mat)
    r = 0.045

    def course(path: list[Pt3], axis: Pt3, up: Pt3) -> None:
        _rod(bm, path, r, mat, up=up)
        end = path[-1]
        pr = [(0.0, -0.01), (0.058, -0.01), (0.058, 0.022), (0.035, 0.03), (0.0, 0.03)]
        add_lathe_axis(bm, pr, origin=end, axis=axis, segments=10, mat_idx=mat)

    n = max(4, round((x1 - x0 - 0.16) / 0.185))
    for k in range(n + 1):  # barrel rows down the front and back
        x = x0 + 0.08 + (x1 - x0 - 0.16) * k / n
        start = 0.10
        if x < r0:
            start = max(start, ry * (r0 - x) / hip + 0.03)
        if x > r1:
            start = max(start, ry * (x - r1) / hip + 0.03)
        if ry - start < 0.10:
            continue
        for s in (-1, 1):
            q = [start + (ry - start) * j / 6 for j in range(7)]
            path = [(x, s * y, surf(x, y) + 0.018) for y in q]
            course(path, (0.0, float(s), 0.0), (1.0, 0.0, 0.0))
    for flag, xe, s, xr in ((ends[0], x0, -1, r0), (ends[1], x1, 1, r1)):
        if not flag:
            continue
        m = 9
        for k in range(m):  # rows down the hipped end
            y = (ry - 0.12) * (2 * k / (m - 1) - 1)
            xa = xr + s * (hip * abs(y) / ry + 0.05)
            if abs(xe - xa) < 0.10:
                continue
            path = [(xa + (xe - xa) * j / 5, y, 0.0) for j in range(6)]
            path = [(a, b, surf(a, b) + 0.018) for a, b, _ in path]
            course(path, (float(s), 0.0, 0.0), (0.0, 1.0, 0.0))
        for sy in (-1, 1):  # hip ridges ending in upturned horns
            path = []
            for j in range(9):
                t = j / 8
                x, y = xr + s * hip * t, sy * ry * t
                path.append((x, y, surf(x, y) + 0.05))
            ln = math.hypot(hip, ry)
            for d, up in ((0.5, 0.10), (1.0, 0.24)):
                e = CARVED_TIP * d
                path.append((xe + s * e * hip / ln, sy * (ry + e * ry / ln), path[8][2] + up))
            _rod(bm, path, 0.062, mat, up=(-float(sy) * s * ry, hip, 0.0))
    # rafters under the eaves
    nr = max(4, round((x1 - x0 - 0.3) / 0.17))
    for k in range(nr + 1):
        x = x0 + 0.15 + (x1 - x0 - 0.3) * k / nr
        for s in (-1, 1):
            a = (x, s * 0.45, surf(x, 0.45) - 0.14)
            b = (x, s * (ry - 0.05), surf(x, ry - 0.05) - 0.10)
            add_rod(bm, a, b, 0.034, segments=6, end_ease=0.005, mat_idx=mat)
    # main ridge, sagging a little, and its beasts
    zr = ze + rise
    sec = ease_polygon_corners(
        [(-0.10, 0.0), (0.10, 0.0), (0.075, 0.05), (0.075, 0.15), (0.10, 0.20), (-0.10, 0.20)]
        + [(-0.075, 0.15), (-0.075, 0.05)],
        0.008,
    )
    path = []
    for j in range(9):
        u = 2 * j / 8 - 1
        path.append((r1 + (r0 - r1) * j / 8, 0.0, zr - 0.05 + 0.07 * u * u))
    add_sweep(bm, sec, path, up=UP, mat_idx=mat)
    for xr, s in ((r0, -1), (r1, 1)):
        _ridge_beast(bm, xr - s * 0.06, zr + 0.02, s, beast, mat)


def carved_paifang_size(p: Mapping[str, Any]) -> tuple[float, float, float]:
    from blender_lib.kits.measure import RecordingBMesh

    rec = RecordingBMesh()
    build_carved_paifang(rec, p, {"stone": 0, "roof_tile": 0, "plaque": 0})
    lo, hi = rec.bounds()
    return tuple(round(hi[i] - lo[i], 3) for i in range(3))  # type: ignore[return-value]


def build_carved_paifang(bm, p: Mapping[str, Any], mi: Mapping[str, int]) -> None:
    """Three-bay granite gate: stout square posts with clasping stones on stepped plinths,
    carved architraves whose ends run past the outer posts, stepped cloud brackets, a plaque
    between relief panels, open corbelled bracket sets and hipped roofs with swept corners."""
    from blender_lib.kits.approach import paifang_layout

    lay = paifang_layout({**p, "post_w": CARVED_POST_W})
    stone = _idx(mi, "stone")
    tile = _idx(mi, "roof_tile", "stone")
    plaque = _idx(mi, "plaque", "stone")
    pw, posts = CARVED_POST_W, lay["posts"]
    inner = {posts[1], posts[2]} if len(posts) == 4 else set(posts)
    for x in posts:
        top = lay["centre_post_h"] if x in inner else lay["side_post_h"]
        for z0, z1, hx, hy in ((0.0, 0.24, 0.47, 0.90), (0.24, 0.42, 0.40, 0.80)):
            size = (2 * hx, 2 * hy, z1 - z0)
            c = (x, 0.0, (z0 + z1) / 2)
            add_rounded_box(bm, c, AXES_XYZ, size, radius=0.035, segments=2, mat_idx=stone)
        rings = [
            [(x + u, v, z) for u, v in rounded_rect_profile(pw + g, pw + g, 0.045, segments=1)]
            for z, g in ((0.40, 0.0), (1.4, 0.0), (top - 0.25, -0.02), (top, -0.02))
        ]
        add_loft(bm, rings, mat_idx=stone)
        for s in (-1, 1):  # clasping stones, stepped like the reference
            y0 = s * (pw / 2 - 0.02)
            prof = [(0.0, 0.42), (0.50, 0.42), (0.50, 0.60), (0.40, 0.66), (0.40, 0.80)]
            prof += [(0.27, 0.92), (0.20, 1.52), (0.14, 1.60), (0.0, 1.60)]
            prof = ease_polygon_corners(prof if s > 0 else prof[::-1], 0.02)
            hw = 0.20
            rings = []
            for o, q in ((-hw, 0.95), (-hw + 0.02, 1.0), (hw - 0.02, 1.0), (hw, 0.95)):
                rings.append([(x + o, y0 + s * v * q, 1.0 + (z - 1.0) * q) for v, z in prof])
            add_loft(bm, _outward(rings), mat_idx=stone)
            _frame_moulding(bm, x - 0.17, x + 0.17, 1.72, top - 0.75, s * (pw / 2), s, stone)
    for k, (xa, xb, bt) in enumerate(lay["roofs"]):
        a, b = xa + pw / 2, xb - pw / 2
        centre = k == 0
        side = 0 if centre else (-1 if xa < -1 else 1)
        h_up, h_mid, h_lo = (0.36, 0.72, 0.42) if centre else (0.32, 0.40, 0.36)
        z3 = bt
        z2 = z3 - h_up
        z1 = z2 - h_mid
        z0 = z1 - h_lo
        hy = 0.21 if centre else 0.19
        for lo, hi in ((z0, z1), (z2, z3)):
            _carved_beam(bm, a - 0.03, b + 0.03, lo, hi, hy, stone, centre=centre)
        if side:  # beam ends run past the outer post
            xo = xa - pw / 2 if side < 0 else xb + pw / 2
            for lo, hi, run in ((z2, z3, 0.34), (z0 + 0.05, z1 - 0.05, 0.22)):
                c = (xo + side * (run / 2 - 0.02), 0.0, (lo + hi) / 2)
                size = (run + 0.04, 2 * hy - 0.04, hi - lo)
                add_rounded_box(bm, c, AXES_XYZ, size, radius=0.025, segments=2, mat_idx=stone)
        # recessed middle register: plaque / panel between two relief panels
        c = ((a + b) / 2, 0.0, (z1 + z2) / 2)
        size = (b - a + 0.06, 0.22, h_mid + 0.04)
        add_rounded_box(bm, c, AXES_XYZ, size, radius=0.012, segments=1, mat_idx=stone)
        pe = 0.18 * (b - a)
        for s in (-1, 1):
            y = s * 0.112
            for u0, u1 in ((a + 0.06, a + pe), (b - pe, b - 0.06)):
                _frame_moulding(bm, u0, u1, z1 + 0.06, z2 - 0.06, y, s, stone)
                rr = 0.30 * min(u1 - u0, h_mid)
                for q, dz in ((1, 0.17), (-1, -0.17)) if centre else ((1, 0.0),):
                    cx, cz = (u0 + u1) / 2, c[2] + dz * h_mid / 0.72
                    _scroll(bm, cx, cz, y, rr * (0.8 if centre else 1.0), q * s, stone)
            for xs in (a + pe + 0.06, b - pe - 0.06):  # dividing stiles
                at = (xs, s * 0.13, c[2])
                size = (0.09, 0.09, h_mid)
                add_rounded_box(bm, at, AXES_XYZ, size, radius=0.012, segments=1, mat_idx=stone)
            u0, u1 = a + pe + 0.15, b - pe - 0.15
            _frame_moulding(bm, u0, u1, z1 + 0.07, z2 - 0.07, y, s, stone)
        size = (b - a - 2 * pe - 0.40, 0.25, h_mid - 0.24)
        add_rounded_box(bm, c, AXES_XYZ, size, radius=0.02, segments=2, mat_idx=plaque)
        for s, xp in ((1, a), (-1, b)):  # stepped cloud brackets under the lower beam
            full = 0.72 if centre else 0.52
            for q, (f, dz) in enumerate(((1.0, 0.0), (0.68, 0.12), (0.36, 0.23))):
                ln = full * f
                at = (xp + s * (ln / 2 - 0.02), 0.0, z0 - dz - 0.06)
                size = (ln + 0.04, 0.24, 0.125)
                add_rounded_box(bm, at, AXES_XYZ, size, radius=0.03, segments=2, mat_idx=stone)
                pr = [(0.0, -0.12), (0.062, -0.12), (0.075, -0.10), (0.075, 0.10)]
                pr += [(0.062, 0.12), (0.0, 0.12)]
                at = (xp + s * ln, 0.0, z0 - dz - 0.05)
                add_lathe_axis(bm, pr, origin=at, axis=(0.0, 1.0, 0.0), segments=12, mat_idx=stone)
                for sy in (-1, 1):
                    cx = xp + s * (ln - 0.10 - 0.02 * q)
                    _scroll(bm, cx, z0 - dz - 0.06, sy * 0.122, 0.042, s, stone, rod=0.012)
        # bracket sets and the roof
        hd = 0.62 if centre else 0.54
        over = 0.40 if centre else 0.60
        if centre:
            x0, x1, ends = xa - over, xb + over, (True, True)
            s0, s1, count = xa + 0.30, xb - 0.30, 5
        elif side < 0:
            x0, x1, ends = xa - over, xb - pw / 2 + 0.02, (True, False)
            s0, s1, count = xa + 0.28, xb - pw / 2 - 0.42, 3
        else:
            x0, x1, ends = xa + pw / 2 - 0.02, xb + over, (False, True)
            s0, s1, count = xa + pw / 2 + 0.42, xb - 0.28, 3
        add_rounded_box(  # cap board the brackets stand on
            bm,
            ((s0 + s1) / 2, 0.0, bt + 0.025),
            AXES_XYZ,
            (s1 - s0 + 0.5, 0.40, 0.07),
            radius=0.015,
            segments=1,
            mat_idx=stone,
        )
        for j in range(count):
            _corbel_set(bm, s0 + (s1 - s0) * j / (count - 1), bt + 0.05, hd, 0.42, stone)
        rise = 0.52 if centre else 0.46
        _hip_roof(bm, x0, x1, ends, bt + hd + 0.05, rise, 0.55 if centre else 0.48, tile)


__all__ = [
    "build_carved_paifang",
    "build_rustic_stair",
    "build_rustic_wall",
    "carved_paifang_size",
    "rock_block",
    "rubble_face",
    "rubble_planter_ring",
    "rustic_stair_top",
]
