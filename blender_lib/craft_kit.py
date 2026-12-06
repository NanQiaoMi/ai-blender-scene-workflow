"""Material-aware construction kit: the parts real furniture, joinery and masonry are made of.

Gate 3 (`docs/DETAIL_BUDGET.md`) fails assets that are "a few boxes stacked together". This kit
replaces boxes with the shapes a carpenter or bricklayer would actually produce:

* **Profiles** (`rounded_rect_profile`, `molding_profile`, `ease_polygon_corners`) — 2D sections
  with eased edges, ogee/ovolo/cove/bead mouldings, drip sills.
* **Sweeps and lofts** (`sweep_rings`, `loft_mesh`, `add_sweep`, `add_loft`) — run a profile
  along a path with true mitres (picture frames, sashes, cornices, belt courses, handrails).
* **Joinery** (`tapered_leg_rings`, `profiled_slab_rings`, `lathe_rings`, `turned_profile`) —
  tapered/canted legs with chamfered feet, tops with thumbnail edges, turned spindles, knobs,
  bolt heads.
* **Masonry** (`brick_course_layout`, `subtract_rects`, `add_brick_wall`) — individual bevelled
  bricks in stretcher / English / Flemish bond, recessed mortar bed, cut bricks at openings.

Everything above the "Blender" divider is pure Python (no `bpy`), so the geometry can be unit
tested and measured with `blender_lib.detail_metrics` offline. Blender-side helpers defer their
`bmesh`/`mathutils` imports.

Conventions match `geo_primitives`: metres, bottom-centre origin, front faces `-Y`, `mat_idx`
indexes the slots passed to `build_mesh_object`.
"""

from __future__ import annotations

import math
import random
from collections.abc import Iterable, Sequence
from typing import Any

Pt2 = tuple[float, float]
Pt3 = tuple[float, float, float]
Rect = tuple[float, float, float, float]  # (u0, u1, z0, z1)

# ---------------------------------------------------------------------------
# Small vector helpers
# ---------------------------------------------------------------------------


def _add(a: Sequence[float], b: Sequence[float]) -> Pt3:
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def _sub(a: Sequence[float], b: Sequence[float]) -> Pt3:
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _scale(a: Sequence[float], k: float) -> Pt3:
    return (a[0] * k, a[1] * k, a[2] * k)


def _dot(a: Sequence[float], b: Sequence[float]) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _cross(a: Sequence[float], b: Sequence[float]) -> Pt3:
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _norm(a: Sequence[float]) -> Pt3:
    n = math.sqrt(_dot(a, a))
    if n < 1e-12:
        return (0.0, 0.0, 0.0)
    return (a[0] / n, a[1] / n, a[2] / n)


def signed_area(loop: Sequence[Pt2]) -> float:
    """Shoelace area; positive for counter-clockwise loops."""
    n = len(loop)
    return 0.5 * sum(
        loop[i][0] * loop[(i + 1) % n][1] - loop[(i + 1) % n][0] * loop[i][1] for i in range(n)
    )


def ensure_ccw(loop: Sequence[Pt2]) -> list[Pt2]:
    pts = [(float(x), float(y)) for x, y in loop]
    return pts if signed_area(pts) >= 0 else pts[::-1]


# ---------------------------------------------------------------------------
# 2D profiles (closed, counter-clockwise; s = across, t = up)
# ---------------------------------------------------------------------------


def rounded_rect_profile(
    width: float,
    height: float,
    radius: float,
    *,
    segments: int = 3,
    center: Pt2 = (0.0, 0.0),
) -> list[Pt2]:
    """Rectangle with every corner rounded (`segments=1` gives a 45 deg chamfer).

    Always returns ``4 * (segments + 1)`` points so sections of different size loft cleanly.
    """
    cx, cy = center
    hw, hh = width * 0.5, height * 0.5
    r = max(1e-5, min(float(radius), hw - 1e-6, hh - 1e-6))
    seg = max(1, int(segments))
    corners = (
        (hw - r, -hh + r, -90.0),
        (hw - r, hh - r, 0.0),
        (-hw + r, hh - r, 90.0),
        (-hw + r, -hh + r, 180.0),
    )
    pts: list[Pt2] = []
    for ox, oy, a0 in corners:
        for k in range(seg + 1):
            a = math.radians(a0 + 90.0 * k / seg)
            pts.append((cx + ox + r * math.cos(a), cy + oy + r * math.sin(a)))
    return pts


def ease_polygon_corners(
    loop: Sequence[Pt2], size: float, *, min_turn_deg: float = 60.0
) -> list[Pt2]:
    """Chamfer every corner that turns more than `min_turn_deg` (real edges are never razor-sharp).

    A 90 deg corner becomes two 45 deg edges, which catch a highlight instead of reading as CG.
    """
    n = len(loop)
    out: list[Pt2] = []
    for i in range(n):
        p0, p1, p2 = loop[i - 1], loop[i], loop[(i + 1) % n]
        d1 = (p1[0] - p0[0], p1[1] - p0[1])
        d2 = (p2[0] - p1[0], p2[1] - p1[1])
        l1, l2 = math.hypot(*d1), math.hypot(*d2)
        if l1 < 1e-9 or l2 < 1e-9:
            continue
        cos_t = (d1[0] * d2[0] + d1[1] * d2[1]) / (l1 * l2)
        turn = math.degrees(math.acos(max(-1.0, min(1.0, cos_t))))
        if turn <= min_turn_deg:
            out.append((float(p1[0]), float(p1[1])))
            continue
        c = min(size, 0.45 * l1, 0.45 * l2)
        out.append((p1[0] - d1[0] / l1 * c, p1[1] - d1[1] / l1 * c))
        out.append((p1[0] + d2[0] / l2 * c, p1[1] + d2[1] / l2 * c))
    return out


MOLDING_KINDS = ("ogee", "ovolo", "cove", "bead", "drip_sill", "astragal")


def molding_profile(
    kind: str,
    depth: float,
    height: float,
    *,
    samples: int = 8,
    ease: float = 0.0015,
) -> list[Pt2]:
    """Closed moulding section: back face on ``s = 0`` (against the wall), projecting to ``+s``.

    ``t`` runs bottom (0) to top (`height`). Kinds: ``ogee`` (cyma recta cornice/cap),
    ``ovolo`` (quarter round over a fillet), ``cove`` (concave), ``bead`` (half round),
    ``drip_sill`` (weathered top, drip groove underneath), ``astragal`` (bead between fillets).
    """
    d, h, n = float(depth), float(height), max(3, int(samples))
    front: list[Pt2]  # bottom -> top along the visible face
    if kind == "ogee":
        base = 0.18 * h
        front = [(0.30 * d, 0.0), (0.30 * d, base)]
        for k in range(1, n + 1):
            u = k / n
            # S-curve: concave at the bottom, convex at the top.
            s = 0.30 * d + 0.70 * d * (0.5 - 0.5 * math.cos(math.pi * u))
            front.append((s, base + (0.86 * h - base) * u))
        front += [(d, h)]
    elif kind == "ovolo":
        r = min(d * 0.85, h * 0.75)
        front = [(d - r, 0.0)]
        for k in range(1, n + 1):
            a = -math.pi / 2 + (math.pi / 2) * k / n
            front.append((d - r + r * math.cos(a), r + r * math.sin(a)))
        front += [(d, h)]
    elif kind == "cove":
        r = min(d, h) * 0.9
        front = [(d - r, 0.0)]
        for k in range(1, n + 1):
            a = math.pi + (math.pi / 2) * k / n
            front.append((d + r * math.cos(a), r + r * math.sin(a)))
        front += [(d, h)]
    elif kind == "bead":
        r = min(d * 0.6, h * 0.5)
        front = [(d - r, 0.0)]
        for k in range(n + 1):
            a = -math.pi / 2 + math.pi * k / n
            front.append((d - r + r * math.cos(a), h * 0.5 + r * math.sin(a)))
        front.append((d - r, h))
    elif kind == "astragal":
        f = 0.15 * h
        r = min(d * 0.8, (h - 2 * f) * 0.5)
        front = [(d - r, 0.0), (d - r, f)]
        for k in range(1, n):
            a = -math.pi / 2 + math.pi * k / n
            front.append((d - r + r * math.cos(a), h * 0.5 + r * math.sin(a)))
        front += [(d - r, h - f), (d - r, h)]
    elif kind == "drip_sill":
        g = min(0.012, 0.25 * h)  # drip groove width/height
        front = [
            (0.55 * d, 0.0),
            (0.55 * d, g),
            (0.55 * d + g, g),
            (0.55 * d + g, 0.0),
            (d, 0.0),
            (d, 0.45 * h),
            (0.10 * d, h),  # weathered (sloped) top sheds water outward
        ]
    else:
        raise ValueError(f"unknown moulding kind {kind!r}; choose from {MOLDING_KINDS}")
    loop = [(0.0, 0.0)] + [p for p in front if p != (0.0, 0.0)] + [(0.0, h)]
    if loop[-1] == loop[-2]:
        loop.pop()
    loop = _clean_loop(ensure_ccw(loop))
    return _clean_loop(ease_polygon_corners(loop, ease)) if ease > 0 else loop


def _clean_loop(loop: Sequence[Pt2], tol: float = 1e-6) -> list[Pt2]:
    """Drop duplicate and collinear points (they make zero-area / sliver faces)."""
    pts = [(0.0 if abs(x) < 1e-12 else x, 0.0 if abs(y) < 1e-12 else y) for x, y in loop]
    changed = True
    while changed and len(pts) > 3:
        changed = False
        for i in range(len(pts)):
            p0, p1, p2 = pts[i - 1], pts[i], pts[(i + 1) % len(pts)]
            cross = (p1[0] - p0[0]) * (p2[1] - p1[1]) - (p1[1] - p0[1]) * (p2[0] - p1[0])
            if math.hypot(p1[0] - p0[0], p1[1] - p0[1]) <= tol or abs(cross) <= tol * tol:
                pts.pop(i)
                changed = True
                break
    return pts


# ---------------------------------------------------------------------------
# Sweeps & lofts (pure)
# ---------------------------------------------------------------------------


def sweep_rings(
    profile: Sequence[Pt2],
    path: Sequence[Sequence[float]],
    *,
    up: Sequence[float] = (0.0, 0.0, 1.0),
    closed_path: bool = False,
    end_ease: float = 0.0,
) -> list[list[Pt3]]:
    """Place `profile` at every path point with mitred joints.

    `end_ease` (open paths) adds a 45 deg chamfer ring at both ends, so a rail end reads as a
    finished, eased end instead of a razor 90 deg saw cut.

    Profile ``s`` maps to ``cross(tangent, up)`` (the right-hand side of travel, seen from
    `up`); ``t`` maps to `up`. For planar paths whose plane is normal to `up` the mitre keeps the
    section width constant across corners, so picture frames close perfectly.
    """
    pts = [tuple(float(c) for c in p) for p in path]
    n = len(pts)
    if n < 2:
        raise ValueError("sweep path needs at least 2 points")
    up_v = _norm(up)
    rings: list[list[Pt3]] = []
    for i in range(n):
        if closed_path or 0 < i < n - 1:
            d_in = _norm(_sub(pts[i], pts[i - 1]))
            d_out = _norm(_sub(pts[(i + 1) % n], pts[i]))
        elif i == 0:
            d_in = d_out = _norm(_sub(pts[1], pts[0]))
        else:
            d_in = d_out = _norm(_sub(pts[-1], pts[-2]))
        tan = _norm(_add(d_in, d_out))
        if tan == (0.0, 0.0, 0.0):
            tan = d_out
        side = _norm(_cross(tan, up_v))
        up2 = _cross(side, tan)
        k = 1.0 / max(_dot(d_in, tan), 0.25)
        rings.append([_add(_add(pts[i], _scale(side, s * k)), _scale(up2, t)) for s, t in profile])
    if end_ease > 0 and not closed_path:
        rings = _ease_ends(rings, profile, pts, up_v, end_ease)
    return rings


def _shrink_profile(profile: Sequence[Pt2], dist: float) -> list[Pt2]:
    cs = sum(p[0] for p in profile) / len(profile)
    ct = sum(p[1] for p in profile) / len(profile)
    out = []
    for s, t in profile:
        ds, dt = cs - s, ct - t
        n = math.hypot(ds, dt)
        k = min(dist, 0.45 * n) / n if n > 1e-12 else 0.0
        out.append((s + ds * k, t + dt * k))
    return out


def _ease_ends(
    rings: list[list[Pt3]],
    profile: Sequence[Pt2],
    pts: Sequence[Sequence[float]],
    up_v: Pt3,
    e: float,
) -> list[list[Pt3]]:
    inner = _shrink_profile(profile, e)
    out = [list(r) for r in rings]
    for end in (0, -1):
        d = _norm(_sub(pts[1], pts[0])) if end == 0 else _norm(_sub(pts[-1], pts[-2]))
        sign = 1.0 if end == 0 else -1.0  # move the full-size ring inward along the path
        p_end = pts[0] if end == 0 else pts[-1]
        side = _norm(_cross(d, up_v))
        up2 = _cross(side, d)
        moved = [_add(p, _scale(d, sign * e)) for p in out[end]]
        cap = [_add(_add(p_end, _scale(side, s)), _scale(up2, t)) for s, t in inner]
        out = [cap, moved, *out[1:]] if end == 0 else [*out[:-1], moved, cap]
    return out


def _newell(ring: Sequence[Pt3]) -> Pt3:
    nx = ny = nz = 0.0
    m = len(ring)
    for j in range(m):
        x0, y0, z0 = ring[j]
        x1, y1, z1 = ring[(j + 1) % m]
        nx += (y0 - y1) * (z0 + z1)
        ny += (z0 - z1) * (x0 + x1)
        nz += (x0 - x1) * (y0 + y1)
    return (nx, ny, nz)


def _centroid(ring: Sequence[Pt3]) -> Pt3:
    m = float(len(ring))
    return (
        sum(p[0] for p in ring) / m,
        sum(p[1] for p in ring) / m,
        sum(p[2] for p in ring) / m,
    )


def loft_mesh(
    rings: Sequence[Sequence[Sequence[float]]],
    *,
    closed_path: bool = False,
    cap: bool = True,
) -> tuple[list[Pt3], list[list[int]]]:
    """Skin equal-length rings into quads (+ n-gon caps) with consistent outward winding."""
    n = len(rings)
    if n < 2:
        raise ValueError("loft needs at least 2 rings")
    m = len(rings[0])
    if any(len(r) != m for r in rings) or m < 3:
        raise ValueError("all loft rings need the same vertex count (>= 3)")
    rr = [[tuple(float(c) for c in p) for p in r] for r in rings]
    travel = _sub(_centroid(rr[1]), _centroid(rr[0]))
    if _dot(_newell(rr[0]), travel) > 0:  # convention: ring normal points against travel
        rr = [r[::-1] for r in rr]
    verts: list[Pt3] = [p for r in rr for p in r]  # type: ignore[misc]
    faces: list[list[int]] = []
    last = n if closed_path else n - 1
    for i in range(last):
        a, b = i * m, ((i + 1) % n) * m
        for j in range(m):
            j1 = (j + 1) % m
            faces.append([a + j, b + j, b + j1, a + j1])
    if cap and not closed_path:
        faces.append(list(range(m)))
        faces.append(list(range((n - 1) * m, n * m))[::-1])
    return verts, faces


def lathe_rings(
    profile_rz: Sequence[Pt2],
    *,
    origin: Sequence[float] = (0.0, 0.0, 0.0),
    axis: Sequence[float] = (0.0, 0.0, 1.0),
    segments: int = 16,
) -> list[list[Pt3]]:
    """Revolve ``(radius, along-axis)`` samples around any axis (knobs, bolts, spindles)."""
    ax = _norm(axis)
    ref = (1.0, 0.0, 0.0) if abs(ax[0]) < 0.9 else (0.0, 1.0, 0.0)
    e1 = _norm(_cross(ax, ref))
    e2 = _cross(ax, e1)
    rings = []
    for r, z in profile_rz:
        c = _add(origin, _scale(ax, z))
        ring = []
        for k in range(segments):
            a = 2.0 * math.pi * k / segments
            off = _add(_scale(e1, r * math.cos(a)), _scale(e2, r * math.sin(a)))
            ring.append(_add(c, off))
        rings.append(ring)
    return rings


def turned_profile(
    length: float,
    r_max: float,
    r_min: float,
    *,
    beads: Sequence[float] = (0.12, 0.88),
    bead_r: float | None = None,
    samples: int = 24,
    end_r_frac: float = 0.55,
) -> list[Pt2]:
    """Baluster/spindle silhouette: slim waist, rounded beads at `beads` fractions, eased ends."""
    bead_r = bead_r if bead_r is not None else (r_max - r_min) * 0.9
    out: list[Pt2] = []
    for k in range(samples + 1):
        u = k / samples
        r = r_min + (r_max - r_min) * (0.5 + 0.5 * math.cos(2 * math.pi * (u - 0.5))) * 0.6
        for b in beads:
            r += bead_r * math.exp(-(((u - b) / 0.035) ** 2))
        out.append((r, u * length))
    # Quarter-round shoulders at both ends instead of a flat 90 deg saw cut.
    e = min(out[0][0], out[-1][0], length * 0.08) * (1.0 - end_r_frac)
    r0, r1 = out[0][0], out[-1][0]
    body = [p for p in out if e < p[1] < length - e]
    head = [
        (r0 - e + e * math.sin(a), e - e * math.cos(a)) for a in (0.0, math.pi / 6, math.pi / 3)
    ]
    tail = [
        (r1 - e + e * math.sin(a), length - e + e * math.cos(a))
        for a in (math.pi / 3, math.pi / 6, 0.0)
    ]
    return head + body + tail


def dome_profile(radius: float, height: float, *, samples: int = 5) -> list[Pt2]:
    """Round-head bolt / rivet / knob cap, flat underside, from axis 0 up to `height`."""
    out = [(radius * 0.88, 0.0), (radius, 0.12 * height)]  # eased seat, not a razor rim
    for k in range(1, samples + 1):
        a = (math.pi / 2) * k / samples
        out.append((max(radius * math.cos(a), radius * 0.08), height * math.sin(a)))
    return out


def tapered_leg_rings(
    center_xy: Pt2,
    z0: float,
    height: float,
    top_size: Pt2,
    bottom_size: Pt2,
    *,
    corner_r: float = 0.004,
    corner_segments: int = 2,
    end_chamfer: float = 0.003,
    straight_top: float = 0.0,
    cant_deg: Pt2 = (0.0, 0.0),
) -> list[list[Pt3]]:
    """Sections of a square leg that tapers below its apron, with chamfered foot and top.

    `straight_top` keeps the top part (where the apron joins) parallel. `cant_deg` = rotation
    about (X, Y) around the top centre, e.g. splayed chair back legs.
    """
    cx, cy = center_xy
    ch = min(end_chamfer, 0.25 * min(*bottom_size, *top_size))
    levels: list[tuple[float, Pt2, float]] = [  # (z, size, inset)
        (0.0, bottom_size, ch),
        (ch, bottom_size, 0.0),
    ]
    if straight_top > 0:
        levels.append((height - straight_top, top_size, 0.0))
    levels += [(height - ch, top_size, 0.0), (height, top_size, ch)]
    rx, ry = (math.radians(a) for a in cant_deg)
    top = (cx, cy, z0 + height)
    rings = []
    for z, (w, d), inset in levels:
        r = max(1e-4, corner_r - inset)
        loop = rounded_rect_profile(w - 2 * inset, d - 2 * inset, r, segments=corner_segments)
        ring = []
        for x, y in loop:
            p = (x, y, z0 + z - top[2])  # relative to top centre
            # rotate about X then Y
            p = (
                p[0],
                p[1] * math.cos(rx) - p[2] * math.sin(rx),
                p[1] * math.sin(rx) + p[2] * math.cos(rx),
            )
            p = (
                p[0] * math.cos(ry) + p[2] * math.sin(ry),
                p[1],
                -p[0] * math.sin(ry) + p[2] * math.cos(ry),
            )
            ring.append((p[0] + cx, p[1] + cy, p[2] + top[2]))
        rings.append(ring)
    return rings


def rounded_box_rings(
    center: Sequence[float],
    axes: tuple[Sequence[float], Sequence[float], Sequence[float]],
    size: Sequence[float],
    *,
    radius: float = 0.004,
    segments: int = 2,
) -> list[list[Pt3]]:
    """Loft rings of a box with every edge eased by `radius` (no `bmesh.ops.bevel` needed).

    `axes` = local X/Y/Z unit vectors; rings run along local Z: chamfered bottom, straight
    sides, chamfered top. Pure Python, so planks, panels and slabs stay measurable offline.
    """
    ax, ay, az = (_norm(a) for a in axes)
    sx, sy, sz = (float(s) for s in size)
    r = max(1e-5, min(float(radius), 0.45 * min(sx, sy, sz)))
    rings: list[list[Pt3]] = []
    for inset, z in ((r, -sz / 2), (0.0, -sz / 2 + r), (0.0, sz / 2 - r), (r, sz / 2)):
        loop = rounded_rect_profile(
            sx - 2 * inset, sy - 2 * inset, max(1e-5, r - inset), segments=segments
        )
        rings.append(
            [
                _add(_add(_add(tuple(center), _scale(ax, x)), _scale(ay, y)), _scale(az, z))
                for x, y in loop
            ]
        )
    return rings


def rod_profile(
    length: float,
    r0: float,
    r1: float | None = None,
    *,
    end_ease: float | None = None,
    samples: int = 6,
) -> list[Pt2]:
    """Lathe profile of a (tapered) rod with quarter-round eased ends (pins, chalk, pointers).

    Starts and ends near the axis, so the flat lathe caps are tiny and no razor rim is left.
    """
    r1 = r0 if r1 is None else r1
    e = min(end_ease if end_ease is not None else 0.35 * min(r0, r1), 0.45 * length)
    e = min(e, 0.95 * min(r0, r1))
    out: list[Pt2] = []
    n = max(2, int(samples))
    for k in range(n + 1):  # start shoulder: (r0 - e, 0) -> (r0, e)
        a = (math.pi / 2) * k / n
        out.append((r0 - e + e * math.sin(a), e - e * math.cos(a)))
    mid = max(2, int(length / max(0.02, 4 * max(r0, r1))))
    for k in range(1, mid):
        u = k / mid
        out.append((r0 + (r1 - r0) * u, e + (length - 2 * e) * u))
    for k in range(n + 1):  # end shoulder: (r1, L - e) -> (r1 - e, L)
        a = (math.pi / 2) * k / n
        out.append((r1 - e + e * math.cos(a), length - e + e * math.sin(a)))
    return out


def blade_rings(
    start: Sequence[float],
    end: Sequence[float],
    widths: Sequence[float],
    thickness: float | Sequence[float],
    normal: Sequence[float],
    *,
    radius: float | None = None,
    segments: int = 2,
    camber: float = 0.0,
) -> list[list[Pt3]]:
    """Loft rings of a flat tapered blade (clock hand, fan blade, leaf, tab, strap end).

    One rounded-rect section per entry of `widths`, evenly spaced from `start` to `end`;
    `normal` is the blade's face normal (thickness direction). Keep the first / last width
    small for a pointed or rounded tip instead of a saw-cut end. `camber` (m) arches every
    section along `normal` (fan blade airfoil, curled leaf, dished strap) so it is not a plate.
    """
    d = _sub(end, start)
    length = math.sqrt(_dot(d, d))
    if length <= 1e-9 or len(widths) < 2:
        raise ValueError("blade_rings needs a non-zero span and at least two widths")
    ax = _scale(d, 1.0 / length)
    nrm = _norm(_sub(normal, _scale(ax, _dot(normal, ax))))
    side = _cross(nrm, ax)
    n = len(widths)
    th = [float(thickness)] * n if isinstance(thickness, (int, float)) else list(thickness)
    rings: list[list[Pt3]] = []
    for k, w in enumerate(widths):
        c = _add(start, _scale(d, k / (n - 1)))
        w, t = max(float(w), 1e-4), max(th[k], 1e-4)
        r = radius if radius is not None else 0.45 * min(w, t)
        loop = rounded_rect_profile(w, t, r, segments=segments)
        hw = 0.5 * w
        rings.append(
            [
                _add(_add(c, _scale(side, x)), _scale(nrm, y + camber * (1.0 - (x / hw) ** 2)))
                for x, y in loop
            ]
        )
    return rings


def rounded_rect_loop(
    half_x: float,
    half_y: float,
    radius: float,
    *,
    corner_segments: int = 4,
    center: Pt2 = (0.0, 0.0),
) -> list[Pt2]:
    """CCW plan outline of a rounded rectangle with a fixed point count for any `radius`.

    `radius` is clamped to ``[1e-4, min(half_x, half_y)]`` so a ring can morph from a sharp
    tin box corner to a fully round bottle neck while staying loftable.
    """
    r = max(1e-4, min(radius, half_x, half_y))
    cx, cy = center
    pts: list[Pt2] = []
    corners = ((1, 1, 0.0), (-1, 1, 90.0), (-1, -1, 180.0), (1, -1, 270.0))
    for sx, sy, a0 in corners:
        ox, oy = cx + sx * (half_x - r), cy + sy * (half_y - r)
        for k in range(corner_segments + 1):
            a = math.radians(a0 + 90.0 * k / corner_segments)
            pts.append((ox + r * math.cos(a), oy + r * math.sin(a)))
    return pts


def rr_lathe_rings(
    profile: Sequence[tuple[float, float]],
    half_x: float,
    half_y: float,
    radius: float,
    *,
    center: Sequence[float] = (0.0, 0.0, 0.0),
    corner_segments: int = 4,
    min_half: float = 0.0015,
) -> list[list[Pt3]]:
    """ "Turn" an ``(inset, z)`` profile round a rounded-rectangle plan (tins, boxes, bottles).

    Each profile point becomes one plan loop offset inward by `inset` (negative = proud bead)
    at height `z`; corner radii shrink with the inset like a real offset curve. This gives
    pressed-tin rims, rolled lids and square bottle shoulders without a single cuboid face.
    """
    cx, cy, cz = (float(c) for c in center)
    rings: list[list[Pt3]] = []
    for inset, z in profile:
        hx = max(min_half, half_x - inset)
        hy = max(min_half, half_y - inset)
        loop = rounded_rect_loop(
            hx, hy, radius - inset, corner_segments=corner_segments, center=(cx, cy)
        )
        rings.append([(x, y, cz + z) for x, y in loop])
    return rings


def profiled_slab_rings(
    center_xy: Pt2,
    z0: float,
    size_xy: Pt2,
    *,
    edge: Sequence[Pt2] = ((0.006, 0.0), (0.0, 0.010), (0.0, 0.020), (0.003, 0.026)),
    corner_r: float = 0.012,
    corner_segments: int = 3,
) -> list[list[Pt3]]:
    """Table/desk top or shelf: rounded plan corners, `edge` = ``(inset, z)`` bottom -> top.

    The default is a "thumbnail" edge: under-bevel, straight band, eased top arris.
    """
    cx, cy = center_xy
    w, d = size_xy
    rings = []
    for inset, z in edge:
        loop = rounded_rect_profile(
            w - 2 * inset, d - 2 * inset, max(1e-3, corner_r - inset), segments=corner_segments
        )
        rings.append([(cx + x, cy + y, z0 + z) for x, y in loop])
    return rings


# ---------------------------------------------------------------------------
# Masonry layout (pure)
# ---------------------------------------------------------------------------

BRICK_BONDS = ("stretcher", "english", "flemish")


def subtract_rects(full: Rect, holes: Iterable[Rect], *, min_size: float = 1e-4) -> list[Rect]:
    """Split `full` (u0, u1, z0, z1) into axis-aligned rectangles that avoid every hole."""
    u0, u1, z0, z1 = full
    hs = [
        (max(u0, a), min(u1, b), max(z0, c), min(z1, d))
        for a, b, c, d in holes
        if min(u1, b) > max(u0, a) and min(z1, d) > max(z0, c)
    ]
    cuts = sorted({u0, u1, *[h[0] for h in hs], *[h[1] for h in hs]})
    out: list[Rect] = []
    for a, b in zip(cuts[:-1], cuts[1:], strict=True):
        if b - a < min_size:
            continue
        mid = 0.5 * (a + b)
        blocks = sorted((h[2], h[3]) for h in hs if h[0] <= mid <= h[1])
        z = z0
        for c, d in blocks:
            if c - z >= min_size:
                out.append((a, b, z, c))
            z = max(z, d)
        if z1 - z >= min_size:
            out.append((a, b, z, z1))
    return out


def _cut_interval(
    a: float, b: float, holes: Sequence[tuple[float, float]]
) -> list[tuple[float, float]]:
    pieces = [(a, b)]
    for h0, h1 in holes:
        nxt = []
        for p0, p1 in pieces:
            if h1 <= p0 or h0 >= p1:
                nxt.append((p0, p1))
                continue
            if h0 > p0:
                nxt.append((p0, h0))
            if h1 < p1:
                nxt.append((h1, p1))
        pieces = nxt
    return pieces


def brick_course_layout(
    width: float,
    height: float,
    *,
    brick_len: float = 0.215,
    brick_h: float = 0.065,
    header_len: float = 0.1025,
    joint: float = 0.010,
    bond: str = "flemish",
    openings: Iterable[Rect] = (),
    min_piece: float = 0.035,
) -> list[tuple[float, float, float, float, str]]:
    """Brick faces ``(u0, u1, z0, z1, kind)`` for a wall `width` x `height` (metres).

    ``kind`` is ``stretcher`` / ``header`` / ``cut``. Bricks are cut at the wall ends and at
    `openings` (u0, u1, z0, z1), exactly like a real bricklayer cuts at a reveal; slivers shorter
    than `min_piece` are left to the mortar.
    """
    if bond not in BRICK_BONDS:
        raise ValueError(f"unknown bond {bond!r}; choose from {BRICK_BONDS}")
    ops = list(openings)
    pitch_z = brick_h + joint
    courses = int((height + joint) // pitch_z)
    out: list[tuple[float, float, float, float, str]] = []
    for c in range(courses):
        z0 = c * pitch_z
        z1 = z0 + brick_h
        if bond == "stretcher":
            units = [("stretcher", brick_len)]
            offset = 0.0 if c % 2 == 0 else (brick_len + joint) * 0.5
        elif bond == "english":
            units = [("stretcher", brick_len)] if c % 2 == 0 else [("header", header_len)]
            offset = 0.0 if c % 2 == 0 else (header_len + joint) * 0.5
        else:  # flemish: header + stretcher alternate within each course
            units = [("stretcher", brick_len), ("header", header_len)]
            offset = 0.0 if c % 2 == 0 else (brick_len + header_len + 2 * joint) * 0.5
        u = -offset
        k = 0
        holes = [(o[0], o[1]) for o in ops if o[3] > z0 and o[2] < z1]
        while u < width:
            kind, ln = units[k % len(units)]
            a, b = max(u, 0.0), min(u + ln, width)
            for p0, p1 in _cut_interval(a, b, holes):
                if p1 - p0 >= min_piece:
                    full = abs((p1 - p0) - ln) < 1e-6
                    out.append((p0, p1, z0, z1, kind if full else "cut"))
            u += ln + joint
            k += 1
    return out


# ---------------------------------------------------------------------------
# Blender (bmesh) helpers — imports deferred
# ---------------------------------------------------------------------------


def add_loft(
    bm: Any,
    rings: Sequence[Sequence[Sequence[float]]],
    *,
    closed_path: bool = False,
    cap: bool = True,
    mat_idx: int = 0,
) -> list[Any]:
    """Add `loft_mesh(rings)` to `bm`; returns the new verts."""
    verts, faces = loft_mesh(rings, closed_path=closed_path, cap=cap)
    bv = [bm.verts.new(p) for p in verts]
    for f in faces:
        face = bm.faces.new([bv[i] for i in f])
        face.material_index = mat_idx
    return bv


def add_sweep(
    bm: Any,
    profile: Sequence[Pt2],
    path: Sequence[Sequence[float]],
    *,
    up: Sequence[float] = (0.0, 0.0, 1.0),
    closed_path: bool = False,
    cap: bool = True,
    end_ease: float = 0.0,
    mat_idx: int = 0,
) -> list[Any]:
    """Sweep a 2D profile along `path` (mitred). See `sweep_rings`."""
    rings = sweep_rings(
        ensure_ccw(profile), path, up=up, closed_path=closed_path, end_ease=end_ease
    )
    return add_loft(bm, rings, closed_path=closed_path, cap=cap, mat_idx=mat_idx)


def rect_path(
    origin: Sequence[float], axis_a: Sequence[float], axis_b: Sequence[float], w: float, h: float
) -> list[Pt3]:
    """Closed rectangle path whose interior is on the sweep's ``+s`` side for ``up = a x b``."""
    o = tuple(float(c) for c in origin)
    a, b = _norm(axis_a), _norm(axis_b)
    return [
        o,
        _add(o, _scale(b, h)),
        _add(_add(o, _scale(b, h)), _scale(a, w)),
        _add(o, _scale(a, w)),
    ]


def add_profiled_frame(
    bm: Any,
    origin: Sequence[float],
    axis_a: Sequence[float],
    axis_b: Sequence[float],
    width: float,
    height: float,
    profile: Sequence[Pt2],
    *,
    mat_idx: int = 0,
) -> list[Any]:
    """Mitred frame (sash, picture/door frame, panel bead) around the `width` x `height` rect.

    `origin` is the outer corner; ``s`` of `profile` runs from the outer edge inward, ``t`` along
    ``up = cross(axis_a, axis_b)`` (frame depth).
    """
    up = _cross(_norm(axis_a), _norm(axis_b))
    path = rect_path(origin, axis_a, axis_b, width, height)
    return add_sweep(bm, profile, path, up=up, closed_path=True, mat_idx=mat_idx)


def add_lathe_axis(
    bm: Any,
    profile_rz: Sequence[Pt2],
    *,
    origin: Sequence[float],
    axis: Sequence[float] = (0.0, 0.0, 1.0),
    segments: int = 16,
    mat_idx: int = 0,
) -> list[Any]:
    """Turned part along any axis (knob, bolt head, spindle, finial), capped at both ends."""
    return add_loft(
        bm, lathe_rings(profile_rz, origin=origin, axis=axis, segments=segments), mat_idx=mat_idx
    )


def add_rounded_box(
    bm: Any,
    center: Sequence[float],
    axes: tuple[Sequence[float], Sequence[float], Sequence[float]],
    size: Sequence[float],
    *,
    radius: float = 0.004,
    segments: int = 2,
    mat_idx: int = 0,
) -> list[Any]:
    """Eased box (plank, panel, slab, block) built as a loft. See `rounded_box_rings`."""
    return add_loft(
        bm,
        rounded_box_rings(center, axes, size, radius=radius, segments=segments),
        mat_idx=mat_idx,
    )


def add_rod(
    bm: Any,
    start: Sequence[float],
    end: Sequence[float],
    r0: float,
    r1: float | None = None,
    *,
    segments: int = 12,
    end_ease: float | None = None,
    mat_idx: int = 0,
) -> list[Any]:
    """Round rod from `start` to `end` with eased ends (pins, chalk, spokes, pointer, wire)."""
    d = _sub(end, start)
    length = math.sqrt(_dot(d, d))
    return add_lathe_axis(
        bm,
        rod_profile(length, r0, r1, end_ease=end_ease),
        origin=start,
        axis=d,
        segments=segments,
        mat_idx=mat_idx,
    )


def add_screw_head(
    bm: Any,
    origin: Sequence[float],
    axis: Sequence[float],
    radius: float = 0.004,
    *,
    height: float | None = None,
    segments: int = 10,
    mat_idx: int = 0,
) -> list[Any]:
    """Round-head screw / rivet / nail head sitting on a surface, domed along `axis`."""
    return add_lathe_axis(
        bm,
        dome_profile(radius, height if height is not None else 0.45 * radius, samples=4),
        origin=origin,
        axis=axis,
        segments=segments,
        mat_idx=mat_idx,
    )


def add_blade(
    bm: Any,
    start: Sequence[float],
    end: Sequence[float],
    widths: Sequence[float],
    thickness: float | Sequence[float],
    normal: Sequence[float],
    *,
    radius: float | None = None,
    segments: int = 2,
    camber: float = 0.0,
    mat_idx: int = 0,
) -> list[Any]:
    """Flat tapered blade as a loft. See `blade_rings`."""
    rings = blade_rings(
        start, end, widths, thickness, normal, radius=radius, segments=segments, camber=camber
    )
    return add_loft(bm, rings, mat_idx=mat_idx)


def add_ring(
    bm: Any,
    section: Sequence[Pt2],
    *,
    origin: Sequence[float],
    axis: Sequence[float] = (0.0, 0.0, 1.0),
    segments: int = 32,
    mat_idx: int = 0,
) -> list[Any]:
    """Closed turned ring (bezel, washer, torus, hoop): revolve a closed ``(r, z)`` section."""
    rings = lathe_rings(ensure_ccw(section), origin=origin, axis=axis, segments=segments)
    return add_loft(bm, rings, closed_path=True, cap=False, mat_idx=mat_idx)


def add_rr_lathe(
    bm: Any,
    profile: Sequence[tuple[float, float]],
    half_x: float,
    half_y: float,
    radius: float,
    *,
    center: Sequence[float] = (0.0, 0.0, 0.0),
    corner_segments: int = 4,
    closed: bool = False,
    mat_idx: int = 0,
) -> list[Any]:
    """Add `rr_lathe_rings`; `closed=True` treats the profile as a closed band (bead, hoop)."""
    rings = rr_lathe_rings(
        profile, half_x, half_y, radius, center=center, corner_segments=corner_segments
    )
    return add_loft(bm, rings, closed_path=closed, cap=not closed, mat_idx=mat_idx)


def add_oriented_box(
    bm: Any,
    center: Sequence[float],
    axes: tuple[Sequence[float], Sequence[float], Sequence[float]],
    size: Sequence[float],
    *,
    bevel: float = 0.0,
    bevel_segments: int = 1,
    mat_idx: int = 0,
) -> list[Any]:
    """Box whose local X/Y/Z are `axes` (unit vectors), optionally edge-bevelled."""
    import bmesh
    from mathutils import Matrix

    (ax, ay, az), (sx, sy, sz) = axes, size
    xf = Matrix(
        (
            (ax[0] * sx, ay[0] * sy, az[0] * sz, center[0]),
            (ax[1] * sx, ay[1] * sy, az[1] * sz, center[1]),
            (ax[2] * sx, ay[2] * sy, az[2] * sz, center[2]),
            (0.0, 0.0, 0.0, 1.0),
        )
    )
    res = bmesh.ops.create_cube(bm, size=1.0, matrix=xf)
    vset = set(res["verts"])
    for f in bm.faces:
        if all(v in vset for v in f.verts):
            f.material_index = mat_idx
    if bevel > 0.0:
        edges = [e for e in bm.edges if e.verts[0] in vset and e.verts[1] in vset]
        bev = bmesh.ops.bevel(
            bm,
            geom=edges,
            offset=bevel,
            offset_type="OFFSET",
            segments=bevel_segments,
            profile=0.5,
            affect="EDGES",
            clamp_overlap=True,
        )
        for f in bev.get("faces", []):
            f.material_index = mat_idx
        return list(bev.get("verts", []))
    return list(res["verts"])


def add_brick_wall(
    bm: Any,
    *,
    origin: Sequence[float],
    along: Sequence[float],
    outward: Sequence[float],
    width: float,
    height: float,
    thickness: float,
    brick_mat: int,
    mortar_mat: int,
    openings: Iterable[Rect] = (),
    brick_depth: float = 0.10,
    mortar_recess: float = 0.008,
    bevel: float = 0.003,
    jitter_seed: int | None = 7,
    **layout_kwargs: Any,
) -> dict[str, int]:
    """Real coursed brickwork: one bevelled brick per unit over a recessed mortar bed.

    `origin` = bottom corner on the exterior face; bricks run along `along`, their faces sit on
    the exterior plane, `outward` points out of the wall. The mortar bed (with the same
    `openings` cut out) sits `mortar_recess` behind the brick faces and fills to `thickness`.
    Deterministic per-brick jitter (+-1.5 mm proud, +-0.35 deg) breaks the CG-perfect grid.
    """
    ops = list(openings)
    al, out = _norm(along), _norm(outward)
    up = (0.0, 0.0, 1.0)
    inward = _scale(out, -1.0)
    rng = random.Random(jitter_seed) if jitter_seed is not None else None
    layout = brick_course_layout(width, height, openings=ops, **layout_kwargs)
    for u0, u1, z0, z1, _kind in layout:
        proud = rng.uniform(-0.0015, 0.0015) if rng else 0.0
        yaw = math.radians(rng.uniform(-0.35, 0.35)) if rng else 0.0
        a = _norm(_add(_scale(al, math.cos(yaw)), _scale(out, math.sin(yaw))))
        n = _cross(up, a)  # local Y, perpendicular to the brick face
        c = _add(origin, _add(_scale(al, 0.5 * (u0 + u1)), _scale(up, 0.5 * (z0 + z1))))
        c = _add(c, _scale(inward, 0.5 * brick_depth - proud))
        add_oriented_box(
            bm,
            c,
            (a, n, up),
            (u1 - u0, brick_depth, z1 - z0),
            bevel=min(bevel, 0.25 * (z1 - z0)),
            mat_idx=brick_mat,
        )
    bed = thickness - mortar_recess
    for u0, u1, z0, z1 in subtract_rects((0.0, width, 0.0, height), ops):
        c = _add(origin, _add(_scale(al, 0.5 * (u0 + u1)), _scale(up, 0.5 * (z0 + z1))))
        c = _add(c, _scale(inward, mortar_recess + 0.5 * bed))
        add_oriented_box(
            bm, c, (al, _cross(up, al), up), (u1 - u0, bed, z1 - z0), mat_idx=mortar_mat
        )
    return {"bricks": len(layout)}
