"""Geometry for the outdoor ``facade`` kit: facade wall, pilaster / corner pier, roof, gutter,
downspout, portico and entrance steps.

Same contract as :mod:`blender_lib.kits.pieces`: ``build_<piece>(bm, params, mi)`` with ``mi``
mapping a material role to its slot index, loft / sweep helpers only (so the offline metric
harness measures exactly what Blender builds), origin bottom-centre.

Frames (asset frame):

* facade wall — runs along X, centre line at y = 0, **exterior face at +Y** (the planner rotates
  it like an enclosure wall, whose local +Y is outward); the interior face is left plain;
* pilaster / pier / portico / steps / gutter / downspout — centred on their bbox in X and Y,
  the side facing away from the building is +Y;
* roof — centred on the building, z = 0 is the underside of the eaves (fascia / modillions).
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from typing import Any

from blender_lib.craft_kit import (
    add_lathe_axis,
    add_loft,
    add_profiled_frame,
    add_rounded_box,
    add_screw_head,
    add_sweep,
    ease_polygon_corners,
    molding_profile,
    rect_path,
    rounded_rect_profile,
    stone_joints,
    subtract_rects,
    worn_tread_rings,
)
from blender_lib.kits.pieces import (
    ARCH_W,
    AXES_XYZ,
    LINING_T,
    NEG_Y,
    UP,
    X_AXIS,
    _architrave,
    _drip_sill,
    _idx,
    cut_interval,
    lining_section,
)
from blender_lib.kits.plaster import add_trim, add_wall_body

Pt2 = tuple[float, float]
OUT = +1  # facade walls build with the exterior toward +Y (plaster `room` argument)

#: Corner pier: square, projects PIER_PROUD beyond both wall faces, centred PIER_IN inward of
#: the exterior corner, so it covers PIER_IN + PIER_W / 2 of each wall end (>= the wall thickness).
PIER_W, PIER_PROUD = 0.50, 0.06
PIER_IN = PIER_W / 2 - PIER_PROUD  # 0.19
PIER_COVER = PIER_IN + PIER_W / 2  # 0.44 of wall end hidden behind the pier
PILASTER_W, PILASTER_PROUD, PILASTER_BACK = 0.40, 0.10, 0.02
EAVES_DROP = 0.10  # roof z = 0 sits this far below the wall top (modillions + soffit)
FASCIA_H = 0.24
GUTTER_R = 0.075
PIPE_R = 0.045


# ---------------------------------------------------------------------------
# Sections
# ---------------------------------------------------------------------------


def band_section(d: float = 0.045, h: float = 0.16) -> list[Pt2]:
    """Stone string course: s = projection, t = height; weathered top, throated soffit."""
    pts = [
        (0.0, 0.0),
        (d - 0.012, 0.0),
        (d - 0.012, 0.010),  # throat (drip groove) under the nose
        (d - 0.006, 0.012),
        (d, 0.020),
        (d, h - 0.040),
        (d - 0.010, h - 0.012),
        (d - 0.030, h),  # weathered (sloped) top sheds water
        (0.0, h),
    ]
    return ease_polygon_corners(pts, 0.002)


def fascia_section(h: float = FASCIA_H, t: float = 0.032) -> list[Pt2]:
    """Fascia board: s inward from the outer face, t = height; beaded bottom, rounded top."""
    pts = [(0.0, 0.012)]
    for k in range(1, 7):  # bead on the bottom outer arris
        a = math.pi / 2 + (math.pi / 2) * k / 6
        pts.append((0.008 + 0.008 * math.cos(a), 0.012 + 0.012 * math.sin(a)))
    pts += [(t, 0.0), (t, h), (0.010, h), (0.0, h - 0.010)]
    return ease_polygon_corners(pts, 0.0015)


def entablature_section(depth: float = 0.30, h: float = 0.50, proj: float = 0.08) -> list[Pt2]:
    """Portico beam: s inward from the outer face (cornice projects to -proj), t = height."""
    pts = [
        (0.0, 0.0),
        (depth, 0.0),
        (depth, 0.18),  # architrave
        (depth - 0.02, 0.18),
        (depth - 0.02, 0.36),  # frieze
        (depth, 0.36),
        (depth, h),
        (-proj + 0.012, h),
    ]
    for k in range(1, 7):  # cyma recta crowning the cornice
        u = k / 6
        pts.append((-proj + 0.012 * (1 - u), h - 0.06 * u + 0.012 * math.sin(math.pi * u)))
    pts += [(-proj, h - 0.075), (-proj + 0.02, h - 0.095), (0.0, 0.36), (0.02, 0.34), (0.02, 0.18)]
    pts += [(0.0, 0.16)]
    return ease_polygon_corners(pts, 0.003)


def _ridge_section(r: float) -> list[Pt2]:
    pts = [(r * math.cos(math.pi * k / 10), r * math.sin(math.pi * k / 10)) for k in range(11)]
    return ease_polygon_corners(pts + [(-r, -0.02), (r, -0.02)], 0.004)


# ---------------------------------------------------------------------------
# Facade wall
# ---------------------------------------------------------------------------


def _stone_courses(bm, x0, x1, z0, z1, courses, y_back, depth, mat, seed, *, length=0.62):
    """Rusticated ashlar between z0..z1: staggered blocks with 12 mm joints, varying face."""
    ch = (z1 - z0) / courses
    for c in range(courses):
        off = 0.0 if c % 2 == 0 else length / 2
        edges = [x0]
        x = x0 + off + length * (0.85 + 0.15 * math.sin(seed + c))
        while x < x1 - 0.20:
            edges.append(x)
            x += length * (0.9 + 0.2 * abs(math.sin(seed * 1.3 + x * 2.7)))
        edges.append(x1)
        zb = z0 + c * ch
        for k in range(len(edges) - 1):
            a, b = (
                edges[k] + (0.006 if k else 0.0),
                edges[k + 1] - (0.006 if k < len(edges) - 2 else 0.0),
            )
            if b - a < 0.08:
                continue
            face = depth + 0.006 * math.sin(seed * 3.1 + k * 1.7 + c)
            add_rounded_box(
                bm,
                (
                    (a + b) / 2,
                    y_back + face / 2,
                    zb + (0.006 if c else 0.0) + (ch - (0.012 if c else 0.006)) / 2,
                ),
                AXES_XYZ,
                (b - a, face, ch - (0.012 if c else 0.006)),
                radius=0.010,
                segments=2,
                mat_idx=mat,
            )


def _ext_window(bm, op, half_t: float, stone: int, trim: int, render: int, hood: bool) -> None:
    w, x = float(op["width"]), float(op["at"])
    x0, x1 = x - w / 2, x + w / 2
    sill, head = float(op["sill"]), float(op["head"])
    add_profiled_frame(
        bm,
        (x0, half_t - 0.02, sill),
        X_AXIS,
        UP,
        w,
        head - sill,
        lining_section(half_t),
        mat_idx=trim,
    )
    yf = half_t - 0.001
    _architrave(bm, x0, x1, sill, head, yf, +1, stone)
    _drip_sill(bm, x0, x1, sill, half_t, stone)
    if hood:
        hw = w / 2 + ARCH_W + 0.05
        add_trim(
            bm,
            molding_profile("ogee", 0.050, 0.085, samples=6),
            x - hw,
            x + hw,
            half_t,
            head + ARCH_W,
            OUT,
            mat_idx=stone,
        )
        add_rounded_box(  # keystone
            bm,
            (x, half_t + 0.018, head + 0.035),
            AXES_XYZ,
            (0.15, 0.036, 0.17),
            radius=0.006,
            segments=2,
            mat_idx=stone,
        )
    # Interior: a plain reveal is enough (the facade is seen from outside); the lining covers it.
    del render


def _ext_door(bm, op, half_t: float, stone: int, trim: int, hood: bool) -> None:
    w, x = float(op["width"]), float(op["at"])
    x0, x1 = x - w / 2, x + w / 2
    sill, head = float(op["sill"]), float(op["head"])
    y = half_t - 0.02
    add_sweep(
        bm,
        lining_section(half_t),
        [(x0, y, sill), (x0, y, head), (x1, y, head), (x1, y, sill)],
        up=NEG_Y,
        mat_idx=trim,
    )
    _architrave(bm, x0, x1, sill, head, half_t - 0.001, +1, stone)
    _architrave(bm, x0, x1, sill, head, -half_t + 0.001, -1, trim)
    add_rounded_box(  # stone threshold, nosed past the face
        bm,
        (x, 0.02, sill - 0.015),
        AXES_XYZ,
        (w + 0.10, 2 * half_t + 0.04, 0.05),
        radius=0.008,
        segments=2,
        mat_idx=stone,
    )
    if hood:
        hw = w / 2 + ARCH_W + 0.08
        add_trim(
            bm,
            molding_profile("ogee", 0.07, 0.12, samples=8),
            x - hw,
            x + hw,
            half_t,
            head + ARCH_W,
            OUT,
            mat_idx=stone,
        )


def build_facade_wall(bm, p: Mapping[str, Any], mi: Mapping[str, int]) -> None:
    length, height, t = float(p["length"]), float(p["height"]), float(p["thickness"])
    half_t = t / 2
    floor_z = float(p.get("floor_z", 0.45))
    ops: list[Mapping[str, Any]] = list(p.get("openings") or [])
    phase = 0.41 * float(p.get("seed", 1))
    render = _idx(mi, "render", "plaster")
    stone = _idx(mi, "stone", "render")
    trim = _idx(mi, "trim", "render")
    hood = bool(p.get("hoods", True))

    holes = [
        (
            float(o["at"]) - float(o["width"]) / 2,
            float(o["at"]) + float(o["width"]) / 2,
            float(o["sill"]),
            float(o["head"]),
        )
        for o in ops
    ]
    for u0, u1, z0, z1 in subtract_rects((-length / 2, length / 2, 0.0, height), holes):
        add_wall_body(
            bm,
            u0,
            u1,
            half_t,
            z1,
            OUT,
            plaster_idx=render,
            dado_idx=render,
            dado_h=0.0,
            phase=phase,
            z_bottom=max(0.0, z0 - 0.004) if z0 > 0 else 0.0,
            step=float(p.get("relief_step", 0.25)),
            dz=0.15,
        )
    for op in ops:
        if op["kind"] == "window":
            _ext_window(bm, op, half_t, stone, trim, render, hood)
        else:
            _ext_door(bm, op, half_t, stone, trim, hood and not op.get("portico"))

    # Ashlar plinth up to the ground-floor level, capped by a weathered stone band.
    if floor_z > 0.15 and p.get("plinth", True):
        cap_h = 0.06
        _stone_courses(
            bm,
            -length / 2,
            length / 2,
            0.0,
            floor_z - cap_h,
            2,
            half_t - 0.02,
            0.062,
            stone,
            1.0 + phase,
        )
        n = max(2, round(length / 0.6))
        add_sweep(
            bm,
            molding_profile("drip_sill", 0.066, cap_h, samples=6),
            [(length / 2 - length * k / n, half_t - 0.001, floor_z - cap_h) for k in range(n + 1)],
            up=UP,
            mat_idx=stone,
        )

    margin = ARCH_W + 0.07
    for zs in p.get("string_courses") or []:  # band whose top is at the floor level
        zs = float(zs)
        sec = band_section()
        cuts = [
            (h[0] - margin, h[1] + margin)
            for h in holes
            if h[2] < zs + 0.01 and h[3] + 0.17 > zs - 0.16
        ]
        for s0, s1 in cut_interval(-length / 2, length / 2, cuts):
            add_trim(bm, sec, s0, s1, half_t, zs - 0.16, OUT, mat_idx=stone, phase=phase)
    fz = p.get("frieze_z")
    if fz:  # cove band under the eaves
        add_trim(
            bm,
            molding_profile("cove", 0.050, 0.120, samples=6),
            -length / 2,
            length / 2,
            half_t,
            float(fz),
            OUT,
            mat_idx=stone,
            phase=phase,
        )


# ---------------------------------------------------------------------------
# Pilaster / corner pier
# ---------------------------------------------------------------------------


def _rr_ring(
    w: float, d: float, z: float, r: float, seg: int = 4, yc: float = 0.0
) -> list[tuple[float, float, float]]:
    return [(x, y + yc, z) for x, y in rounded_rect_profile(w, d, r, segments=seg)]


def _ashlar_block(bm, w: float, d: float, z0: float, z1: float, seg: int, mat: int) -> None:
    """Rusticated block: chamfered bed joints, faces pillowed ~6 mm (tooled stone)."""
    c, pil = 0.015, 0.006
    hh = z1 - z0
    rings = []
    for zz, g in (
        (z0, -c),
        (z0 + c, 0.0),
        (z0 + 0.3 * hh, pil),
        (z0 + 0.5 * hh, 1.25 * pil),
        (z1 - 0.3 * hh, pil),
        (z1 - c, 0.0),
        (z1, -c),
    ):
        rings.append(_rr_ring(w + 2 * g, d + 2 * g, zz, 0.014 + max(g, 0.0), seg))
    add_loft(bm, rings, mat_idx=mat)


def build_pilaster(bm, p: Mapping[str, Any], mi: Mapping[str, int]) -> None:
    """Rusticated pilaster (``corner`` = square corner pier): base, banded shaft, moulded cap."""
    w, d, h = float(p["width"]), float(p["depth"]), float(p["height"])
    base_h = float(p.get("base_h", 0.45))
    course = float(p.get("course_h", 0.45 if h > 6.0 else 0.32))
    corner = bool(p.get("corner", False))
    stone = _idx(mi, "stone")
    # ring resolution adapts to the course count so short and tall shafts keep a hero budget
    n_courses = max(1, round((h - base_h - 0.30) / course))
    seg = max(4, min(16, math.ceil(4600 / (n_courses * 6 * 4)) - 1))
    grow = 0.08 if corner else 0.04  # the base / cap stand out on the outward side(s)
    # a flat pilaster's back sits in the wall: its base / cap only grow outward (+Y)
    yo = 0.0 if corner else grow / 2
    bw, bd = w + 2 * grow, d + (2 * grow if corner else grow)
    add_loft(  # base: plinth block with a weathered top
        bm,
        [
            _rr_ring(bw, bd, 0.0, 0.012, yc=yo),
            _rr_ring(bw, bd, base_h - 0.07, 0.012, yc=yo),
            _rr_ring(bw - 0.02, bd - 0.02, base_h - 0.035, 0.012, yc=yo),
            _rr_ring(w + 0.02, d + 0.02, base_h - 0.01, 0.010),
            _rr_ring(w + 0.02, d + 0.02, base_h, 0.010),
        ],
        mat_idx=stone,
    )
    cap_h = 0.30
    z, k = base_h, 0
    top = h - cap_h
    while z < top - 0.05:
        zt = min(top, z + course)
        alt = (0.0 if k % 2 == 0 else -0.04) if corner else (0.0 if k % 2 == 0 else -0.03)
        bw_k, bd_k = w + alt, d + (alt if corner else 0.0)
        _ashlar_block(bm, bw_k, bd_k, z + 0.003, zt - 0.009, seg, stone)
        z, k = zt, k + 1
    rings = []
    for zz, gw in (
        (top, 0.0),
        (top + 0.04, 0.0),
        (top + 0.06, 0.02),  # astragal
        (top + 0.08, 0.0),
        (top + 0.16, 0.0),  # neck
        (top + 0.19, 0.03),
        (top + 0.22, 0.06),  # echinus
        (top + 0.24, 0.08),
        (h - 0.05, 0.08),  # abacus
        (h - 0.02, 0.07),
        (h, 0.06),
    ):
        rings.append(
            _rr_ring(
                w + 2 * gw,
                d + 2 * gw if corner else d + gw,
                zz,
                0.012,
                yc=0.0 if corner else gw / 2,
            )
        )
    add_loft(bm, rings, mat_idx=stone)


# ---------------------------------------------------------------------------
# Roof
# ---------------------------------------------------------------------------


def _tile_wave(x: float, pitch: float, a: float) -> float:
    return a * abs(math.sin(math.pi * x / pitch))


def build_roof(bm, p: Mapping[str, Any], mi: Mapping[str, int]) -> None:
    """Hip / gable roof: barrel-tile courses lofted row by row, ridge + hip caps, fascia,
    soffit and modillions. z = 0 is the eaves underside; the planner places it at the wall top
    minus EAVES_DROP."""
    ex, ey = float(p["eaves_x"]), float(p["eaves_y"])
    wx, wy = float(p["wall_x"]), float(p["wall_y"])
    kind = str(p.get("kind", "hip"))
    theta = math.radians(float(p.get("pitch_deg", 28.0)))
    tile = _idx(mi, "roof_tile", "stone")
    wood = _idx(mi, "trim", "render")
    render = _idx(mi, "render", "trim")
    pitch, amp, thick = 0.33, 0.032, 0.022
    expose, course_len = 0.30, 0.36
    xh, yh = ex / 2, ey / 2
    cos_t, sin_t, tan_t = math.cos(theta), math.sin(theta), math.tan(theta)
    z0 = FASCIA_H - 0.02  # tile bed starts on top of the fascia
    run_max = yh
    hip = kind == "hip"
    verge = 0.08

    # --- fascia, soffit, modillions ------------------------------------------------------
    fsec = fascia_section()
    add_sweep(
        bm,
        fsec,
        rect_path((-xh, -yh, -min(t for _, t in fsec)), X_AXIS, (0.0, 1.0, 0.0), ex, ey),
        up=UP,
        closed_path=True,
        mat_idx=wood,
    )
    sof_in = 0.032
    sof_w = (ex - wx) / 2 - sof_in + 0.02
    add_sweep(
        bm,
        ease_polygon_corners([(0.0, 0.0), (sof_w, 0.0), (sof_w, 0.022), (0.0, 0.022)], 0.004),
        rect_path(
            (-xh + sof_in, -yh + sof_in, EAVES_DROP - 0.03),
            X_AXIS,
            (0.0, 1.0, 0.0),
            ex - 2 * sof_in,
            ey - 2 * sof_in,
        ),
        up=UP,
        closed_path=True,
        mat_idx=render,
    )
    mod_d = sof_w - 0.03
    mh = EAVES_DROP - 0.03
    modillions = bool(p.get("modillions", True))
    for side in (-1, 1) if modillions else ():  # modillions under the long eaves
        n = max(2, int((wx - 0.4) / 0.62))
        for k in range(n + 1):
            x = -wx / 2 + 0.2 + (wx - 0.4) * k / n
            y = side * (wy / 2 + mod_d / 2 - 0.01)
            add_rounded_box(
                bm,
                (x, y, mh / 2 + 0.006),
                AXES_XYZ,
                (0.09, mod_d, mh - 0.012),
                radius=0.008,
                segments=2,
                mat_idx=wood,
            )
    if hip and modillions:
        for side in (-1, 1):
            n = max(1, int((wy - 0.4) / 0.62))
            for k in range(n + 1):
                y = -wy / 2 + 0.2 + (wy - 0.4) * k / n
                x = side * (wx / 2 + mod_d / 2 - 0.01)
                add_rounded_box(
                    bm,
                    (x, y, mh / 2 + 0.006),
                    AXES_XYZ,
                    (mod_d, 0.09, mh - 0.012),
                    radius=0.008,
                    segments=2,
                    mat_idx=wood,
                )

    # --- tile courses ------------------------------------------------------------------
    sec = rounded_rect_profile(
        course_len, thick, thick * 0.45, segments=1, center=(course_len / 2, thick / 2)
    )
    step = pitch / 4

    def plane(face: str, u: float, lat: float, w: float) -> tuple[float, float, float]:
        z = z0 + u * tan_t + w * cos_t
        if face == "n":
            return (lat, yh - u + w * sin_t, z)
        if face == "s":
            return (-lat, -(yh - u) - w * sin_t, z)
        if face == "e":
            return (xh - u + w * sin_t, -lat, z)
        return (-(xh - u) - w * sin_t, lat, z)

    def half_extent(face: str, u: float) -> float:
        if face in ("n", "s"):
            return (xh - u) if hip else xh + verge
        return yh - u

    faces = ("n", "s", "e", "w") if hip else ("n", "s")
    slope_len = run_max / cos_t
    for face in faces:
        v = -0.06 / cos_t
        while v < slope_len - 0.02:
            c_len = min(course_len, slope_len + 0.02 - v)
            u_mid = (v + c_len / 2) * cos_t
            hm = half_extent(face, max(0.0, u_mid))
            if hm < 0.12:
                break
            n = max(3, math.ceil(2 * hm / step))
            local = [(a * c_len / course_len, b) for a, b in sec]
            rings = []
            for i in range(n + 1):
                f = i / n
                ring = []
                for a, b in local:
                    u = (v + a) * cos_t
                    he = max(0.02, half_extent(face, max(0.0, u)))
                    lat = -he + 2 * he * f
                    lift = thick * 1.1 * (1.0 - a / course_len)
                    ring.append(plane(face, u, lat, b + lift + _tile_wave(lat, pitch, amp)))
                rings.append(ring)
            add_loft(bm, rings, mat_idx=tile)
            v += expose

    # --- ridge, hips, finials ------------------------------------------------------------
    rr = 0.115
    ridge_lift = thick * 2.2 + amp
    z_ridge = z0 + run_max * tan_t + ridge_lift / cos_t
    if hip:
        rx = xh - yh
        segs = [((-rx, 0.0, z_ridge), (rx, 0.0, z_ridge))]
        for sx in (-1, 1):
            for sy in (-1, 1):
                start = (sx * (xh + 0.02), sy * (yh + 0.02), z0 + ridge_lift * 0.7)
                segs.append((start, (sx * rx, 0.0, z_ridge)))
    else:
        rx = xh + verge
        segs = [((-rx, 0.0, z_ridge), (rx, 0.0, z_ridge))]
    ridge_sec = _ridge_section(rr)
    for a, b in segs:
        d = [b[i] - a[i] for i in range(3)]
        seg_len = math.sqrt(sum(c * c for c in d))
        n = max(1, round(seg_len / 0.42))
        for k in range(n):  # one capping tile each, slight overlap
            t0, t1 = k / n, min(1.0, (k + 1) / n + 0.03)
            p0 = tuple(a[i] + d[i] * t0 for i in range(3))
            p1 = tuple(a[i] + d[i] * t1 for i in range(3))
            pm = tuple((p0[i] + p1[i]) / 2 for i in range(3))
            add_sweep(bm, ridge_sec, [p0, pm, p1], up=UP, end_ease=0.01, mat_idx=tile)
    for sx in (-1, 1):  # ridge-end finials
        add_lathe_axis(
            bm,
            [
                (0.0, 0.0),
                (0.09, 0.0),
                (0.07, 0.06),
                (0.10, 0.14),
                (0.06, 0.22),
                (0.03, 0.26),
                (0.0, 0.28),
            ],
            origin=(sx * rx, 0.0, z_ridge + rr * 0.6),
            axis=UP,
            segments=16,
            mat_idx=tile,
        )

    # --- gable infill + verges ----------------------------------------------------------
    if not hip:
        for sx in (-1, 1):
            xw = sx * (wx / 2)
            zt = z0 + run_max * tan_t
            tri = [(-yh + 0.02, z0 - 0.02), (yh - 0.02, z0 - 0.02), (0.0, zt - 0.02)]
            add_loft(
                bm,
                [[(xw - sx * 0.30 * k, y, z) for y, z in tri] for k in (0, 1)],
                mat_idx=render,
            )
            for sy in (-1, 1):
                add_sweep(
                    bm,
                    ease_polygon_corners(
                        [(0.0, 0.0), (0.03, 0.0), (0.03, 0.20), (0.0, 0.20)], 0.005
                    ),
                    [
                        (sx * (xh + verge), sy * (yh + 0.02), z0 - 0.06),
                        (sx * (xh + verge), 0.0, zt - 0.06),
                    ],
                    up=UP,
                    mat_idx=wood,
                )


# ---------------------------------------------------------------------------
# Gutter / downspout
# ---------------------------------------------------------------------------


OUTLET_DROP = 0.08  # outlet nozzle below the trough
STRAP_OUT = 0.0065  # hanger strap outside the trough


def gutter_rim(outlets: bool) -> float:
    """Height of the trough rim (centre of the half-round) in the gutter's asset frame."""
    return GUTTER_R + STRAP_OUT + (OUTLET_DROP if outlets else 0.0)


def _arc(r: float, zc: float, n: int = 12) -> list[Pt2]:
    return [
        (r * math.cos(a), zc + r * math.sin(a))
        for a in (math.pi * (1 + k / n) for k in range(n + 1))
    ]


def _gutter_section(zc: float, r: float = GUTTER_R, wall: float = 0.0035) -> list[Pt2]:
    """Half-round trough (open top) with a rolled front bead; s outward (+Y), t up, rim at zc."""
    bead = [
        (r + 0.008 * math.cos(a), zc + 0.008 + 0.008 * math.sin(a))
        for a in (-math.pi / 2 + 2 * math.pi * k / 8 for k in range(1, 8))
    ]
    inner = _arc(r - wall, zc)[::-1][:-1]
    return _arc(r, zc) + bead + inner + [(-r + wall, zc + 0.012), (-r, zc + 0.012)]


def build_gutter(bm, p: Mapping[str, Any], mi: Mapping[str, int]) -> None:
    """Half-round eaves gutter along X (front bead at +Y), stop ends, hangers every 0.9 m,
    optional outlet nozzles at ``outlets`` (x positions). z = 0 is the lowest point."""
    length = float(p["length"])
    outlets = [float(x) for x in p.get("outlets") or []]
    r = GUTTER_R
    zc = gutter_rim(bool(outlets))
    metal = _idx(mi, "metal")
    n = max(2, round(length / 0.12))  # dense rings: the trough sags / catches light per bay
    path = [(length / 2 - length * k / n, 0.0, 0.0) for k in range(n + 1)]  # -X: s -> +Y
    add_sweep(bm, _gutter_section(zc), path, up=UP, mat_idx=metal)
    for sx in (-1, 1):  # stop ends: half discs closing the trough
        add_sweep(
            bm,
            _arc(r - 0.001, zc),
            [(sx * (length / 2 - 0.001), 0.0, 0.0), (sx * (length / 2 - 0.006), 0.0, 0.0)],
            up=UP,
            end_ease=0.0012,
            mat_idx=metal,
        )
    nb = max(2, round(length / 0.9))
    rs = r + STRAP_OUT - 0.0015
    for k in range(nb + 1):  # hangers: strap round the trough, screwed to the fascia
        x = -length / 2 + 0.12 + (length - 0.24) * k / nb
        arc = [(x, s, t) for s, t in _arc(rs, zc, 10)]
        arc = [(x, -rs, zc + 0.035)] + arc + [(x, rs, zc + 0.004)]
        add_sweep(
            bm,
            rounded_rect_profile(0.003, 0.024, 0.0012, segments=2),
            arc,
            up=X_AXIS,
            mat_idx=metal,
        )
        add_screw_head(
            bm, (x, -rs - 0.0015, zc + 0.025), (0.0, -1.0, 0.0), 0.004, segments=6, mat_idx=metal
        )
    for xo in outlets:  # outlet nozzle under the trough
        add_lathe_axis(
            bm,
            [
                (0.0, 0.0),
                (0.040, 0.0),
                (0.042, 0.004),
                (0.042, OUTLET_DROP - 0.012),
                (0.052, OUTLET_DROP - 0.004),
                (0.050, OUTLET_DROP + STRAP_OUT + 0.004),
                (0.0, OUTLET_DROP + STRAP_OUT + 0.004),
            ],
            origin=(xo, 0.0, 0.0),
            axis=UP,
            segments=16,
            mat_idx=metal,
        )


def build_downspout(bm, p: Mapping[str, Any], mi: Mapping[str, int]) -> None:
    """Rainwater pipe: splash stone, shoe, sockets every 1.8 m, wall clips, swan neck.

    The pipe runs up at y = -offset/2 (wall side) and swans out to the gutter outlet at
    y = +offset/2 (so the bbox stays centred)."""
    h = float(p["height"])  # top of the outlet stub
    off = float(p["offset"])
    metal = _idx(mi, "metal")
    stone = _idx(mi, "stone", "metal")
    r = PIPE_R
    nseg = 32
    step = max(0.03, h / 110.0)  # ring spacing: dense enough to hold its hero budget up close
    yw, yg = -off / 2, off / 2
    add_rounded_box(
        bm,
        (0.0, yw + 0.12, 0.025),
        AXES_XYZ,
        (0.30, 0.42, 0.05),
        radius=0.01,
        segments=2,
        mat_idx=stone,
    )
    z_neck = h - 0.42
    path = [
        (0.0, yw + 0.13, 0.11),
        (0.0, yw + 0.06, 0.16),
        (0.0, yw + 0.01, 0.24),
        (0.0, yw, 0.32),
    ]
    zz = 0.32
    while zz < z_neck - 0.15 - step:
        zz += step
        path.append((0.0, yw, zz))
    dy = yg - yw
    path += [
        (0.0, yw, z_neck),
        (0.0, yw + 0.15 * dy, z_neck + 0.06),
        (0.0, yw + 0.85 * dy, z_neck + 0.18),
        (0.0, yg, z_neck + 0.26),
        (0.0, yg, h),
    ]
    sec = [
        (r * math.cos(2 * math.pi * k / nseg), r * math.sin(2 * math.pi * k / nseg))
        for k in range(nseg)
    ]
    add_sweep(bm, sec, path, up=(1.0, 0.0, 0.0), end_ease=0.002, mat_idx=metal)
    z, k = 0.6, 0
    while z < z_neck - 0.3:  # sockets + clips
        add_lathe_axis(
            bm,
            [
                (0.0, 0.0),
                (r + 0.006, 0.0),
                (r + 0.008, 0.01),
                (r + 0.008, 0.07),
                (r + 0.004, 0.08),
                (0.0, 0.08),
            ],
            origin=(0.0, yw, z),
            axis=UP,
            segments=nseg,
            mat_idx=metal,
        )
        add_rounded_box(  # clip ear + spacer to the wall
            bm,
            (0.0, yw - r - 0.03, z + 0.04),
            AXES_XYZ,
            (0.10, 0.06, 0.04),
            radius=0.006,
            segments=2,
            mat_idx=metal,
        )
        for sx in (-1, 1):
            add_screw_head(
                bm,
                (sx * 0.035, yw - r - 0.004, z + 0.04),
                (0.0, 1.0, 0.0),
                0.005,
                segments=6,
                mat_idx=metal,
            )
        z, k = z + (1.8 if h > 6.0 else 1.1), k + 1
    add_lathe_axis(  # hopper-style collar where the swan neck meets the outlet
        bm,
        [(0.0, 0.0), (r + 0.004, 0.0), (r + 0.014, 0.03), (r + 0.014, 0.08), (0.0, 0.08)],
        origin=(0.0, yg, h - 0.16),
        axis=UP,
        segments=nseg,
        mat_idx=metal,
    )


# ---------------------------------------------------------------------------
# Portico / steps
# ---------------------------------------------------------------------------


def _column_profile(h: float, r: float) -> list[Pt2]:
    """Tuscan column (r, z) from the plinth top to the abacus foot: torus base, entasis, astragal,
    echinus."""
    pts = [(0.0, 0.0), (r + 0.05, 0.0)]
    for k in range(1, 7):  # torus
        a = -math.pi / 2 + math.pi * k / 6
        pts.append((r + 0.02 + 0.03 * math.cos(a), 0.04 + 0.04 * math.sin(a)))
    pts.append((r + 0.01, 0.10))
    shaft0, shaft1 = 0.12, h - 0.26
    for k in range(9):  # shaft with entasis, tapering to 0.85 r
        u = k / 8
        rr = r * (1.0 - 0.15 * u * u) + 0.004 * math.sin(math.pi * u)
        pts.append((rr, shaft0 + (shaft1 - shaft0) * u))
    rt = r * 0.85
    pts += [
        (rt + 0.02, shaft1 + 0.02),
        (rt + 0.02, shaft1 + 0.04),
        (rt, shaft1 + 0.06),
        (rt, h - 0.12),
    ]
    for k in range(1, 6):  # echinus
        u = k / 5
        pts.append((rt + 0.07 * math.sin(math.pi / 2 * u), h - 0.12 + 0.12 * u))
    pts.append((0.0, h))
    return pts


def build_portico(bm, p: Mapping[str, Any], mi: Mapping[str, int]) -> None:
    """Entrance porch: two Tuscan columns on plinths, wall responds, entablature on three sides,
    dentils, flat slab with coping. z = 0 is the landing top; the wall face is at y = -depth/2."""
    w, dp, ch = float(p["width"]), float(p["depth"]), float(p["height"])
    stone = _idx(mi, "stone")
    render = _idx(mi, "render", "stone")
    ceiling = stone if p.get("ceiling") == "stone" else render
    hw, hd = w / 2, dp / 2
    beam_d, beam_h, proj = 0.30, 0.50, 0.08
    col_r = 0.13
    for sx in (-1, 1):
        cx, cy = sx * (hw - beam_d / 2), hd - beam_d / 2
        add_rounded_box(
            bm, (cx, cy, 0.06), AXES_XYZ, (0.40, 0.40, 0.12), radius=0.01, segments=3, mat_idx=stone
        )
        add_lathe_axis(
            bm,
            _column_profile(ch - 0.20, col_r),
            origin=(cx, cy, 0.12),
            axis=UP,
            segments=40,
            mat_idx=stone,
        )
        add_rounded_box(
            bm,
            (cx, cy, ch - 0.04),
            AXES_XYZ,
            (0.40, 0.40, 0.08),
            radius=0.008,
            segments=3,
            mat_idx=stone,
        )
        add_rounded_box(  # respond pilaster against the wall
            bm,
            (cx, -hd + 0.04, ch / 2),
            AXES_XYZ,
            (0.30, 0.08, ch),
            radius=0.01,
            segments=3,
            mat_idx=stone,
        )
    path = [(-hw, -hd + 0.005, ch), (-hw, hd, ch), (hw, hd, ch), (hw, -hd + 0.005, ch)]
    add_sweep(bm, entablature_section(beam_d, beam_h, proj), path, up=UP, mat_idx=stone)
    nd = max(4, int((w - 0.2) / 0.13))
    for k in range(nd + 1):  # dentils under the cornice, front run
        x = -hw + 0.10 + (w - 0.2) * k / nd
        add_rounded_box(
            bm,
            (x, hd + proj / 2 - 0.035, ch + beam_h - 0.115),
            AXES_XYZ,
            (0.06, 0.05, 0.07),
            radius=0.006,
            segments=2,
            mat_idx=stone,
        )
    ns = max(3, int((dp - 0.3) / 0.13))
    for sx in (-1, 1):  # dentils on the two side runs
        for k in range(ns + 1):
            y = -hd + 0.15 + (dp - 0.3) * k / ns
            add_rounded_box(
                bm,
                (sx * (hw + proj / 2 - 0.035), y, ch + beam_h - 0.115),
                AXES_XYZ,
                (0.05, 0.06, 0.07),
                radius=0.006,
                segments=2,
                mat_idx=stone,
            )
    add_rounded_box(  # ceiling panel of the porch (rendered, or stone with ceiling="stone")
        bm,
        (0.0, 0.0, ch + 0.30),
        AXES_XYZ,
        (w - 2 * beam_d + 0.02, dp - beam_d + 0.02, 0.04),
        radius=0.006,
        mat_idx=ceiling,
    )
    add_rounded_box(  # roof slab
        bm,
        (0.0, proj / 2 - 0.02, ch + beam_h + 0.04),
        AXES_XYZ,
        (w + 2 * proj - 0.02, dp + proj - 0.02, 0.08),
        radius=0.012,
        segments=3,
        mat_idx=stone,
    )
    add_sweep(  # blocking-course coping on the slab
        bm,
        molding_profile("ovolo", 0.03, 0.06, samples=6),
        [
            (hw - 0.05, -hd + 0.01, ch + beam_h + 0.08),
            (hw - 0.05, hd - 0.05, ch + beam_h + 0.08),
            (-hw + 0.05, hd - 0.05, ch + beam_h + 0.08),
            (-hw + 0.05, -hd + 0.01, ch + beam_h + 0.08),
        ],
        up=UP,
        mat_idx=stone,
    )


def build_steps(bm, p: Mapping[str, Any], mi: Mapping[str, int]) -> None:
    """Entrance steps: landing + treads, each a nosed stone slab, between sloping cheek walls.

    y = -depth/2 is the wall face; risers step down toward +Y."""
    w, rise_total = float(p["width"]), float(p["rise"])
    n = int(p["risers"])
    landing = float(p["landing"])
    tread = float(p.get("tread", 0.30))
    stone = _idx(mi, "stone")
    rise = rise_total / n
    depth = landing + (n - 1) * tread
    y0 = -depth / 2
    for k in range(n):  # k = 0: landing, top at rise_total
        top = rise_total - k * rise
        front = y0 + landing + k * tread
        hb = top if k == n - 1 else rise + 0.004  # the bottom step reaches the ground
        # D2: one worn stone block per step - bullnosed, dished by foot traffic (deeper on the
        # treads people actually use than on the landing), never a crisp new box.
        seed = float(p.get("seed", 1)) * 7 + k
        for u0, u1 in stone_joints(w, seed=seed):  # laid stones with 6 mm joints
            add_loft(
                bm,
                worn_tread_rings(
                    -w / 2 + u0 + (0.003 if u0 > 0 else 0.0),
                    -w / 2 + u1 - (0.003 if u1 < w - 1e-6 else 0.0),
                    y0,
                    front,
                    top - hb,
                    top,
                    wear=0.004 if k == 0 else 0.009,
                    seed=seed + u0,
                ),
                mat_idx=stone,
            )
    cw, bev = 0.25, 0.012
    y1 = depth / 2
    prof = [
        (y0, 0.0),
        (y1, 0.0),
        (y1, 0.18),
        (y1 - 0.05, 0.22),
        (y0 + landing, rise_total + 0.16),
        (y0, rise_total + 0.16),
    ]
    yc = (y0 + y1) / 2
    inset = [(y + math.copysign(bev, yc - y), max(0.0, z - bev) if z > 0 else 0.0) for y, z in prof]
    full_e, inset_e = ease_polygon_corners(prof, bev), ease_polygon_corners(inset, bev)
    for sx in (-1, 1):  # cheek walls with a sloped weathered top, let 10 mm into the steps
        x = sx * (w / 2 + cw / 2 - 0.01)
        rings = [
            [(x + dx, y, z) for y, z in pts]
            for dx, pts in (
                (-cw / 2, inset_e),
                (-cw / 2 + bev, full_e),
                (cw / 2 - bev, full_e),
                (cw / 2, inset_e),
            )
        ]
        add_loft(bm, rings, mat_idx=stone)


PIECES = {
    "facade_wall": build_facade_wall,
    "pilaster": build_pilaster,
    "roof": build_roof,
    "gutter": build_gutter,
    "downspout": build_downspout,
    "portico": build_portico,
    "steps": build_steps,
}
UV_SCALE = {
    "facade_wall": 0.6,
    "pilaster": 0.6,
    "roof": 0.8,
    "gutter": 1.0,
    "downspout": 1.0,
    "portico": 0.6,
    "steps": 0.6,
}

__all__ = [
    "PIECES",
    "UV_SCALE",
    "EAVES_DROP",
    "FASCIA_H",
    "GUTTER_R",
    "LINING_T",
    "PIER_COVER",
    "PIER_IN",
    "PIER_PROUD",
    "PIER_W",
    "PILASTER_BACK",
    "PILASTER_PROUD",
    "PILASTER_W",
    "PIPE_R",
    "build_downspout",
    "build_facade_wall",
    "build_gutter",
    "build_pilaster",
    "build_portico",
    "build_roof",
    "build_steps",
]
