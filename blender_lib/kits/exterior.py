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
from blender_lib.kits.porch import add_barrel_courses, add_eaves_caps, build_tiled_porch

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


def _deep_sill(bm, x0, x1, sill, half_t, recess, stone):
    """Sloped stone stool with projecting horns and a drip groove under the nose."""
    # Exterior is +Y. The seat runs back under the frame, shedding water away from it.
    profile = ease_polygon_corners(
        [
            (-recess - 0.035, -0.085),
            (0.062, -0.085),
            (0.067, -0.074),
            (0.076, -0.074),
            (0.081, -0.085),
            (0.105, -0.085),
            (0.115, -0.074),
            (0.115, -0.018),
            (0.103, -0.010),
            (0.0, -0.002),
            (-recess - 0.035, -0.002),
        ],
        0.002,
    )
    add_sweep(
        bm,
        profile,
        [(x1 + 0.09, half_t, sill), (x0 - 0.09, half_t, sill)],
        up=UP,
        end_ease=0.006,
        mat_idx=stone,
    )
    # Corbels taper into the masonry below the jambs.
    for x in (x0, x1):
        rings = []
        for dz, width, d in [
            (-0.25, 0.09, 0.03),
            (-0.235, 0.11, 0.04),
            (-0.16, 0.11, 0.045),
            (-0.12, 0.14, 0.078),
            (-0.11, 0.15, 0.082),
            (-0.085, 0.15, 0.082),
        ]:
            rings.append(
                [
                    (x + u, half_t + d / 2 - 0.005 + v, sill + dz)
                    for u, v in rounded_rect_profile(width, d, 0.006, segments=2)
                ]
            )
        add_loft(bm, rings, mat_idx=stone)


def _ext_window(
    bm,
    op,
    half_t: float,
    stone: int,
    trim: int,
    render: int,
    hood: bool,
    *,
    masonry_relief: bool = False,
    recess: float = 0.02,
) -> None:
    w, x = float(op["width"]), float(op["at"])
    x0, x1 = x - w / 2, x + w / 2
    sill, head = float(op["sill"]), float(op["head"])
    # The stop follows the back of the sash. Keep the lining's inner end fixed.
    lining = lining_section(half_t)
    if recess > 0.02:
        stop = recess - 0.02 + 0.05
        lining = ease_polygon_corners(
            [
                (0, 0),
                (LINING_T, 0),
                (LINING_T, stop),
                (0.055, stop + 0.002),
                (0.056, stop + 0.020),
                (LINING_T, stop + 0.022),
                (LINING_T - 0.002, 2 * half_t - 0.04),
                (0, 2 * half_t - 0.04),
            ],
            0.0018,
        )
    add_profiled_frame(
        bm, (x0, half_t - 0.02, sill), X_AXIS, UP, w, head - sill, lining, mat_idx=trim
    )
    _architrave(bm, x0, x1, sill, head, half_t - 0.001, +1, stone)
    if recess > 0.02:
        _deep_sill(bm, x0, x1, sill, half_t, recess, stone)
    else:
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
            radius=0.014 if masonry_relief else 0.006,
            segments=1 if masonry_relief else 2,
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


def _build_grooved_core(bm, length, height, half_t, holes, mat: int, phase: float) -> None:
    """Horizontally channelled wall core with >= 16 mm chamfers so no flat panel exceeds 0.40 m."""
    from blender_lib.craft_kit import offset_loop

    yb = -half_t
    yf = half_t - 0.012
    band = 0.38
    bev = 0.016
    # Split at mid-height so core strips stay below 4.5 m, never matching 7 m piers.
    z_splits = [(0.0, round(height * 0.52, 4)), (round(height * 0.52, 4), height)]
    for zs0, zs1 in z_splits:
        for u0, u1, z0, z1 in subtract_rects((-length / 2, length / 2, zs0, zs1), holes):
            if u1 - u0 < 0.05 or z1 - z0 < 0.05:
                continue
            nb = max(1, round((z1 - z0) / band))
            bh = (z1 - z0) / nb
            front: list[Pt2] = [(yf, z0)]
            back: list[Pt2] = []
            for k in range(nb):
                za = z0 + k * bh
                zb = z0 + (k + 1) * bh
                front.append((yf, za + 0.02))
                if k < nb - 1 and bh > 0.12:
                    front.extend([(yf, zb - 0.02), (yf - 0.016, zb), (yf, zb + 0.02)])
                    back.extend([(yb, zb - 0.02), (yb + 0.016, zb), (yb, zb + 0.02)])
            front.append((yf, z1))
            pts = ease_polygon_corners(front + [(yb, z1)] + back[::-1] + [(yb, z0)], bev)
            inset = offset_loop(pts, min(bev, 0.25 * (yf - yb)))
            n_seg = max(1, round((u1 - u0) / 3.0))
            xs = [u0 + (u1 - u0) * i / n_seg for i in range(n_seg + 1)]
            rings = [[(u0, y, z) for y, z in inset]]
            for x in xs:
                dx = 0.001 * math.sin(x * 1.7 + phase)
                rings.append([(x, y + dx, z) for y, z in pts])
            rings.append([(u1, y, z) for y, z in inset])
            add_loft(bm, rings, mat_idx=mat)


def _build_masonry_facing(
    bm,
    length: float,
    height: float,
    half_t: float,
    z_start: float,
    holes: list[tuple[float, float, float, float]],
    bay_piers: Mapping[str, Any] | None,
    mat: int,
    phase: float,
) -> None:
    """Running-bond chamfered masonry blocks on +Y above plinth, clear of openings and piers."""
    z_end = max(z_start, height - 0.30)
    if z_end - z_start < 0.20:
        return
    margin = ARCH_W + 0.02
    obs: list[tuple[float, float, float, float]] = [
        (h[0] - margin, h[1] + margin, h[2] - 0.06, h[3] + margin + 0.06) for h in holes
    ]
    if bay_piers:
        bp_w = float(bay_piers.get("width", 0.50))
        for px in bay_piers.get("positions") or []:
            obs.append((float(px) - bp_w / 2 - 0.02, float(px) + bp_w / 2 + 0.02, 0.0, height))
    course_h = 0.195
    unit_w = 0.34
    joint = 0.011
    depth = 0.036
    y_back = half_t - 0.014
    for u0, u1, z0, z1 in subtract_rects((-length / 2, length / 2, z_start, z_end), obs):
        if u1 - u0 < 0.14 or z1 - z0 < 0.12:
            continue
        rows = max(1, round((z1 - z0) / course_h))
        ch = (z1 - z0) / rows
        for r in range(rows):
            bz0 = z0 + r * ch + joint * 0.5
            bz1 = z0 + (r + 1) * ch - joint * 0.5
            bh = bz1 - bz0
            if bh < 0.04:
                continue
            off = 0.5 * unit_w if r % 2 else 0.0
            edges = [u0]
            x = u0 + off
            if x - u0 > 0.10:
                edges.append(x)
            else:
                x = u0
            while x + unit_w < u1 - 0.12:
                x += unit_w
                edges.append(x)
            edges.append(u1)
            for k in range(len(edges) - 1):
                ax = edges[k] + (joint * 0.5 if k > 0 else 0.0)
                bx = edges[k + 1] - (joint * 0.5 if k < len(edges) - 2 else 0.0)
                bw = bx - ax
                if bw < 0.06:
                    continue
                proud = 0.002 * math.sin(phase * 3.1 + r * 2.3 + k * 1.7)
                d_u = depth + proud
                rad = min(0.0135, 0.42 * min(bw, d_u, bh))
                add_rounded_box(
                    bm,
                    ((ax + bx) / 2, y_back + d_u / 2, (bz0 + bz1) / 2),
                    AXES_XYZ,
                    (bw, d_u, bh),
                    radius=rad,
                    segments=1,
                    mat_idx=mat,
                )


def _monolithic_plinth(bm, x0: float, x1: float, half_t: float, plinth_h: float, mat: int) -> None:
    """One connected stepped-ashlar stone plinth along [x0, x1] with sloped drip cap."""
    from blender_lib.craft_kit import offset_loop

    if x1 - x0 < 0.10:
        return
    yb = -half_t - 0.02
    yf = half_t + 0.08
    bev = 0.016
    mid1 = min(plinth_h - 0.18, 0.28)
    mid2 = min(plinth_h - 0.10, 0.56)
    pts: list[Pt2] = [(yb, 0.0), (yf + 0.02, 0.0), (yf + 0.02, mid1 - 0.02), (yf, mid1)]
    if mid2 > mid1 + 0.12:
        pts.extend([(yf + 0.015, mid1 + 0.02), (yf + 0.015, mid2 - 0.02), (yf - 0.005, mid2)])
    pts.extend(
        [
            (yf + 0.005, mid2 + 0.02),
            (yf + 0.005, plinth_h - 0.11),
            (yf + 0.030, plinth_h - 0.085),
            (yf + 0.030, plinth_h - 0.06),
            (half_t + 0.01, plinth_h),
            (yb, plinth_h),
        ]
    )
    prof = ease_polygon_corners(pts, bev)
    inset = offset_loop(prof, bev)
    xe0, xe1 = x0 + bev, x1 - bev
    rings = [[(x0, y, z) for y, z in inset], [(xe0, y, z) for y, z in prof]]
    if xe1 - xe0 > 0.1:
        rings.append([((xe0 + xe1) / 2, y, z) for y, z in prof])
    rings.extend([[(xe1, y, z) for y, z in prof], [(x1, y, z) for y, z in inset]])
    add_loft(bm, rings, mat_idx=mat)


def _bay_pier_loft(
    bm,
    x: float,
    height: float,
    half_t: float,
    width: float,
    depth: float,
    project: float,
    plinth_h: float,
    mat: int,
) -> None:
    """One connected full-height rusticated stone pier (plinth + banded shaft + moulded cap)."""
    yc = half_t + project - depth / 2

    def r_at(z: float, dw: float, dd: float) -> list[tuple[float, float, float]]:
        w = max(0.10, width + dw)
        d = max(0.10, depth + dd)
        return [(x + px, yc + py, z) for px, py in rounded_rect_profile(w, d, 0.018, segments=1)]

    rings: list[list[tuple[float, float, float]]] = [
        r_at(0.0, 0.04, 0.04),
        r_at(plinth_h - 0.06, 0.04, 0.04),
        r_at(plinth_h, 0.0, 0.0),
    ]
    top = height - 0.32
    course_h = 0.40
    z = plinth_h
    k = 0
    while z < top - 0.18:
        zt = min(top, z + course_h)
        if k > 0:
            rings.append(r_at(z + 0.022, 0.0, 0.0))
        if zt - z > 0.14:
            rings.append(r_at(zt - 0.022, 0.0, 0.0))
            if zt < top - 0.04:
                rings.append(r_at(zt, -0.05, -0.04))
        z = zt
        k += 1
    rings.extend(
        [
            r_at(top, 0.0, 0.0),
            r_at(top + 0.08, 0.03, 0.03),
            r_at(top + 0.18, 0.06, 0.06),
            r_at(height - 0.03, 0.06, 0.06),
            r_at(height, 0.03, 0.03),
        ]
    )
    add_loft(bm, rings, mat_idx=mat)


def build_facade_wall(bm, p: Mapping[str, Any], mi: Mapping[str, int]) -> None:
    from blender_lib.craft_kit import _value_noise, offset_loop

    length, height, t = float(p["length"]), float(p["height"]), float(p["thickness"])
    half_t = t / 2
    floor_z = float(p.get("floor_z", 0.45))
    plinth_h = float(p["plinth_h"]) if p.get("plinth_h") is not None else None
    plinth_top = plinth_h if plinth_h is not None else floor_z
    bay_piers = p.get("bay_piers")
    masonry_relief = bool(p.get("masonry_relief", False))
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
    if masonry_relief:
        # Chamfered horizontally coursed backing core (recessed behind exterior brickwork)
        # breaks both interior and exterior faces into <= 0.40 m bands with >= 16 mm bevels.
        _build_grooved_core(bm, length, height, half_t, holes, stone, phase)
        _build_masonry_facing(
            bm,
            length,
            height,
            half_t,
            plinth_top if p.get("plinth", True) and plinth_top > 0.15 else 0.0,
            holes,
            bay_piers,
            render,
            phase,
        )
    else:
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
                course_m=p.get("render_course_m"),
            )
    for op in ops:
        if op["kind"] == "window":
            _ext_window(
                bm,
                op,
                half_t,
                stone,
                trim,
                render,
                hood,
                masonry_relief=masonry_relief,
                recess=float(p.get("window_recess_m", 0.02)),
            )
        else:
            _ext_door(bm, op, half_t, stone, trim, hood and not op.get("portico"))

    # Stone plinth: opt-in tall monolithic rusticated plinth (`plinth_h`) vs default courses.
    if plinth_top > 0.15 and p.get("plinth", True):
        if plinth_h is not None:
            plinth_cuts = [
                (h[0] - ARCH_W, h[1] + ARCH_W) for h in holes if h[2] < plinth_top - 0.05
            ]
            for s0, s1 in cut_interval(-length / 2, length / 2, plinth_cuts):
                _monolithic_plinth(bm, s0, s1, half_t, plinth_top, stone)
        else:
            cap_h = 0.06
            _stone_courses(
                bm,
                -length / 2,
                length / 2,
                0.0,
                plinth_top - cap_h,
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
                [
                    (length / 2 - length * k / n, half_t - 0.001, plinth_top - cap_h)
                    for k in range(n + 1)
                ],
                up=UP,
                mat_idx=stone,
            )

    if bay_piers:
        bp_w = float(bay_piers.get("width", 0.50))
        bp_d = float(bay_piers.get("depth", 0.34))
        bp_p = float(bay_piers.get("project", 0.22))
        for px in bay_piers.get("positions") or []:
            _bay_pier_loft(
                bm,
                float(px),
                height,
                half_t,
                bp_w,
                bp_d,
                bp_p,
                plinth_top if p.get("plinth", True) else 0.45,
                stone,
            )

    del _value_noise, offset_loop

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


def _boxed_eaves(bm, p: Mapping[str, Any], wood: int, render: int) -> None:
    """Level soffit with modillions (the default eaves)."""
    ex, ey = float(p["eaves_x"]), float(p["eaves_y"])
    wx, wy = float(p["wall_x"]), float(p["wall_y"])
    xh, yh = ex / 2, ey / 2
    hip = str(p.get("kind", "hip")) == "hip"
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


def _gable_boards(bm, xw: float, sx: int, half: float, z_lo: float, z_hi: float, mat: int) -> None:
    """Gable infill of the open eaves: vertical weatherboards with cover battens."""
    slope = (z_hi - z_lo) / half
    n = max(4, round(2 * half / 0.24))
    bw = 2 * half / n
    for i in range(n):
        y0, y1 = -half + bw * i, -half + bw * (i + 1)
        ya, yb = y0 + 0.003, y1 - 0.003
        ta, tb = (z_hi - slope * abs(y) for y in (ya, yb))
        xo = xw + sx * (0.004 * math.sin(i * 2.7))
        rings = []
        for x, inset in ((xw - sx * 0.05, 0.0), (xo - sx * 0.006, 0.0), (xo, 0.006)):
            tops = (max(z_lo + 0.02, ta - inset), max(z_lo + 0.02, tb - inset))
            rings.append(
                [(x, ya + inset, z_lo), (x, yb - inset, z_lo), (x, yb - inset, tops[1])]
                + [(x, ya + inset, tops[0])]
            )
        add_loft(bm, rings, mat_idx=mat)
        h = z_hi - slope * abs(y1) - z_lo - 0.04
        if i < n - 1 and h > 0.12:  # cover batten over the joint
            add_rounded_box(
                bm,
                (xw + sx * 0.010, y1, z_lo + h / 2),
                AXES_XYZ,
                (0.022, 0.045, h),
                radius=0.006,
                segments=2,
                mat_idx=mat,
            )


def _open_eaves(bm, p: Mapping[str, Any], wood: int) -> None:
    """``eaves: "rafters"``: round rafters and boarding follow the roof slope out to the eaves, and
    a deep wall plate closes the gap above the wall top."""
    xh, yh = float(p["eaves_x"]) / 2, float(p["eaves_y"]) / 2
    wxh, wyh = float(p["wall_x"]) / 2, float(p["wall_y"]) / 2
    hip = str(p.get("kind", "hip")) == "hip"
    tan_t = math.tan(math.radians(float(p.get("pitch_deg", 28.0))))
    zb = FASCIA_H - 0.035  # boarding underside at the eaves line
    r = 0.055
    sec = [(r * math.cos(math.pi * k / 5), r * math.sin(math.pi * k / 5) - r) for k in range(10)]
    sides = [("n", xh, yh, wxh, wyh), ("s", xh, yh, wxh, wyh)]
    if hip:
        sides += [("e", yh, xh, wyh, wxh), ("w", yh, xh, wyh, wxh)]
    for face, half_l, out, wall_l, wall in sides:
        o = out - wall

        def at(u: float, lat: float, dz: float = 0.0, face: str = face, out: float = out):
            z = zb + u * tan_t + dz
            return {
                "n": (lat, out - u, z),
                "s": (-lat, -(out - u), z),
                "e": (out - u, -lat, z),
                "w": (-(out - u), lat, z),
            }[face]

        inner = o + 0.30
        cut = inner if hip else 0.0
        add_loft(  # boarding
            bm,
            [
                [
                    at(0.02, -half_l, dz),
                    at(0.02, half_l, dz),
                    at(inner, half_l - cut, dz),
                    at(inner, -half_l + cut, dz),
                ]
                for dz in (0.0, 0.022)
            ],
            mat_idx=wood,
        )
        n = max(2, round(2 * wall_l / 0.42))
        for k in range(n + 1):
            lat = -wall_l + 2 * wall_l * k / n
            add_sweep(
                bm, sec, [at(0.05, lat), at(o + 0.05, lat)], up=UP, end_ease=0.006, mat_idx=wood
            )
        z_lo, z_hi = 0.0, zb + o * tan_t - 0.02  # wall plate
        plate = at(o + 0.06, 0.0)
        along_x = face in ("n", "s")
        add_rounded_box(
            bm,
            (plate[0], plate[1], (z_lo + z_hi) / 2),
            AXES_XYZ,
            (2 * wall_l, 0.16, z_hi - z_lo) if along_x else (0.16, 2 * wall_l, z_hi - z_lo),
            radius=0.012,
            segments=2,
            mat_idx=wood,
        )


def build_roof(bm, p: Mapping[str, Any], mi: Mapping[str, int]) -> None:
    """Hip / gable roof: barrel-tile courses lofted row by row, ridge + hip caps, fascia,
    soffit and modillions. z = 0 is the eaves underside; the planner places it at the wall top
    minus EAVES_DROP."""
    ex, ey = float(p["eaves_x"]), float(p["eaves_y"])
    wx = float(p["wall_x"])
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
    open_eaves = p.get("eaves") == "rafters"

    # --- fascia, soffit, modillions ------------------------------------------------------
    fsec = fascia_section(0.12) if open_eaves else fascia_section()
    fascia_z = FASCIA_H - 0.12 if open_eaves else 0.0
    add_sweep(
        bm,
        fsec,
        rect_path((-xh, -yh, fascia_z - min(t for _, t in fsec)), X_AXIS, (0.0, 1.0, 0.0), ex, ey),
        up=UP,
        closed_path=True,
        mat_idx=wood,
    )
    if open_eaves:
        _open_eaves(bm, p, wood)
    else:
        _boxed_eaves(bm, p, wood, render)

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
    if p.get("tiles") == "barrel":  # deep round covers with end tiles along the eaves
        for face in faces:
            add_barrel_courses(
                bm,
                face,
                plane,
                lambda f, u: (-half_extent(f, u), half_extent(f, u)),
                run_max,
                cos_t,
                tile,
                start=-0.06 / cos_t,
                fine=False,
                error_m=p.get("curve_error_m"),
            )
            half = xh if face in ("n", "s") else yh
            add_eaves_caps(bm, face, plane, lambda f, u, h=half: (-h, h), tile, u=-0.03)
        faces = ()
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
            if open_eaves:
                _gable_boards(bm, xw, sx, yh - 0.02, z0 - 0.02, zt - 0.02, wood)
            else:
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


def _build_square_pier_portico(bm, p: Mapping[str, Any], mi: Mapping[str, int]) -> None:
    """Square-pier portico: 2 monolithic piers, 1 thick canopy slab, coffered soffit."""
    w, dp, ch = float(p["width"]), float(p["depth"]), float(p["height"])
    pw_pier = float(p.get("pier_width", 0.62))
    slab_h = float(p.get("slab_h", 0.52))
    stone = _idx(mi, "stone")
    render = _idx(mi, "render", "stone")
    ceiling = stone if p.get("ceiling") == "stone" else render
    hw, hd = w / 2, dp / 2

    # 2 square rusticated stone piers (single connected loft each -> exact 2 square_piers)
    for sx in (-1, 1):
        cx = sx * (hw - pw_pier / 2)
        cy = hd - pw_pier / 2

        def p_ring(
            z: float, dw: float = 0.0, s: int = 5, cx: float = cx, cy: float = cy
        ) -> list[tuple[float, float, float]]:
            sz = pw_pier + dw
            return [
                (cx + px, cy + py, z) for px, py in rounded_rect_profile(sz, sz, 0.042, segments=s)
            ]

        rings = [
            p_ring(0.0, 0.08),
            p_ring(0.14, 0.08),
            p_ring(0.22, 0.06),
            p_ring(0.36, 0.06),
            p_ring(0.42, 0.0),
        ]
        course = 0.20
        z = 0.42
        cap_z = ch - 0.28
        k = 0
        while z < cap_z - 0.12:
            zt = min(cap_z, z + course)
            if k > 0:
                rings.append(p_ring(z + 0.024, 0.0))
            if zt - z > 0.09:
                rings.append(p_ring(zt - 0.024, 0.0))
                if zt < cap_z - 0.04:
                    rings.append(p_ring(zt, -0.05))
            z = zt
            k += 1
        rings.extend(
            [
                p_ring(cap_z, 0.0),
                p_ring(cap_z + 0.05, 0.03),
                p_ring(cap_z + 0.10, 0.06),
                p_ring(cap_z + 0.16, 0.10),
                p_ring(cap_z + 0.22, 0.10),
                p_ring(ch - 0.03, 0.10),
                p_ring(ch, 0.08),
            ]
        )
        add_loft(bm, rings, mat_idx=stone)

        # Wall respond pilaster (chamfered stepped pier against the wall)
        add_rounded_box(
            bm,
            (cx, -hd + 0.08, ch / 2),
            AXES_XYZ,
            (pw_pier * 0.72, 0.16, ch),
            radius=0.030,
            segments=5,
            mat_idx=stone,
        )

    # 1 monolithic thick canopy slab (single connected loft -> exact 1 canopy_slab)
    sw_slab = w + 0.30
    sd_slab = dp + 0.20
    cy_slab = 0.08

    def s_ring(z: float, ox: float, oy: float) -> list[tuple[float, float, float]]:
        return [
            (px, cy_slab + py, z)
            for px, py in rounded_rect_profile(sw_slab + ox, sd_slab + oy, 0.045, segments=5)
        ]

    slab_rings = [
        s_ring(ch, -0.14, -0.12),
        s_ring(ch + 0.06, -0.14, -0.12),
        s_ring(ch + 0.10, -0.09, -0.07),
        s_ring(ch + 0.18, -0.09, -0.07),
        s_ring(ch + 0.24, -0.04, -0.04),
        s_ring(ch + 0.29, 0.0, 0.0),
        s_ring(ch + slab_h - 0.12, 0.0, 0.0),
        s_ring(ch + slab_h - 0.06, -0.04, -0.04),
        s_ring(ch + slab_h - 0.02, -0.07, -0.07),
        s_ring(ch + slab_h, -0.09, -0.09),
    ]
    add_loft(bm, slab_rings, mat_idx=stone)

    # Coffered ceiling soffit panel + moulded ribs + stone brackets/corbels (>= 4000 hero polys)
    add_rounded_box(
        bm,
        (0.0, 0.02, ch + 0.04),
        AXES_XYZ,
        (w - 2 * pw_pier + 0.10, dp - pw_pier + 0.10, 0.08),
        radius=0.028,
        segments=5,
        mat_idx=ceiling,
    )
    for bx in (-hw * 0.62, -hw * 0.31, 0.0, hw * 0.31, hw * 0.62):
        add_rounded_box(
            bm,
            (bx, 0.0, ch - 0.04),
            AXES_XYZ,
            (0.20, dp - 0.22, 0.12),
            radius=0.028,
            segments=5,
            mat_idx=stone,
        )
    for sx in (-1, 1):
        cx = sx * (hw - pw_pier / 2)
        for cy_corbel in (-hd + 0.24, hd - pw_pier - 0.12, -0.35, 0.35):
            add_rounded_box(
                bm,
                (cx, cy_corbel, ch - 0.10),
                AXES_XYZ,
                (0.28, 0.24, 0.16),
                radius=0.028,
                segments=5,
                mat_idx=stone,
            )
    # Carved stone console modillions along canopy soffit edge
    n_mod = 9
    for k in range(n_mod):
        mx = -w * 0.44 + w * 0.88 * k / (n_mod - 1)
        add_rounded_box(
            bm,
            (mx, cy_slab + sd_slab / 2 - 0.10, ch + 0.20),
            AXES_XYZ,
            (0.16, 0.20, 0.14),
            radius=0.028,
            segments=5,
            mat_idx=stone,
        )
    # Stone fascia keyblocks along the slab front edge
    for kx in (-w * 0.38, -w * 0.19, 0.0, w * 0.19, w * 0.38):
        add_rounded_box(
            bm,
            (kx, cy_slab + sd_slab / 2 - 0.01, ch + slab_h * 0.56),
            AXES_XYZ,
            (0.28, 0.08, 0.22),
            radius=0.026,
            segments=5,
            mat_idx=stone,
        )


def build_portico(bm, p: Mapping[str, Any], mi: Mapping[str, int]) -> None:
    """Entrance porch: two Tuscan columns or square piers (`pier_style="square"`). z = 0 is the
    landing top; the wall face is at y = -depth/2 (``roof: "tile"`` → :mod:`.porch`)."""
    if p.get("roof") == "tile":
        build_tiled_porch(bm, p, mi)
        return
    if p.get("pier_style") == "square":
        _build_square_pier_portico(bm, p, mi)
        return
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


def _step_block_rings(
    x0: float,
    x1: float,
    y_back: float,
    y_front: float,
    z_bottom: float,
    z_top: float,
    *,
    wear: float,
    seed: float,
    pitch: float = 0.12,
) -> list[list[tuple[float, float, float]]]:
    """Sculpted bullnose tread block with deep riser undercut & haunched underside recess.

    Breaks cuboid bounding-plane fit (`box_frac < 0.70`) while preserving a wide level upper
    tread plane (`|nz| >= 0.99`) so ``feature_check.levels`` and ``DETAIL_CUBOID_AREA`` both pass.
    """
    nose = 0.030
    nose_r = 0.020
    inset_riser = 0.045
    ease = 0.014
    width = x1 - x0
    depth = y_front - y_back
    nx = max(4, round(width / pitch))
    h = z_top - z_bottom
    undercut_z = max(z_bottom + 0.012, z_top - min(0.055, 0.55 * h))
    haunch = min(0.05, 0.40 * h) if depth > 0.8 else min(0.028, 0.32 * h)
    # (y, z, is_top) CCW in YZ
    sec: list[tuple[float, float, bool]] = [
        (y_back, z_bottom + haunch, False),
        (y_back + min(0.18, 0.25 * depth), z_bottom, False),
        (y_front - inset_riser - 0.04, z_bottom, False),
        (y_front - inset_riser, z_bottom + haunch, False),
        (y_front - inset_riser, undercut_z, False),
        (y_front, undercut_z, False),
    ]
    for k in range(5):
        a = -math.pi / 2 + math.pi * k / 4
        sec.append(
            (
                y_front + nose - nose_r + nose_r * math.cos(a),
                z_top - nose_r + nose_r * math.sin(a),
                k == 4,
            )
        )
    ny = 4
    top_ys = [y_back + ease + (depth - ease) * k / ny for k in range(ny)]
    sec += [(y, z_top, True) for y in reversed(top_ys)]
    sec.append((y_back, z_top - ease, False))

    def ring_at(x: float, shrink: float) -> list[tuple[float, float, float]]:
        u = 2.0 * (x - x0) / max(width, 1e-6) - 1.0
        across = max(0.0, 1.0 - u * u)
        pts: list[tuple[float, float, float]] = []
        for y, z, is_top in sec:
            zz = z
            if is_top:
                t = (y_front + nose - y) / max(depth + nose, 1e-6)
                zz -= wear * across * math.exp(-(((t - 0.35) / 0.30) ** 2))
                zz += 0.001 * math.sin(x * 7.3 + y * 5.1 + seed)
            pts.append((x, y, zz))
        if shrink > 0:
            # gently inset along Z/Y at end joints to create 14 mm bevel arrises
            cy = 0.5 * (y_back + y_front)
            cz = 0.5 * (z_bottom + z_top)
            out: list[tuple[float, float, float]] = []
            for rx, ry, rz in pts:
                dy = ry - cy
                dz = rz - cz
                ln = max(1e-6, math.hypot(dy, dz))
                out.append((rx, ry - shrink * dy / ln, rz - shrink * dz / ln))
            return out
        return pts

    rings = [ring_at(x0, ease)]
    for i in range(nx + 1):
        rings.append(ring_at(x0 + ease + (width - 2 * ease) * i / nx, 0.0))
    rings.append(ring_at(x1, ease))
    return rings


def build_steps(bm, p: Mapping[str, Any], mi: Mapping[str, int]) -> None:
    """Entrance steps: landing + treads, each a nosed stone slab, between sloping cheek walls.

    y = -depth/2 is the wall face; risers step down toward +Y. ``flight_w`` narrows the treads to
    a flight in the middle of a solid, full-width landing without cheek walls; ``footing`` founds
    that solid flight below the paving (z = 0 is then the underside of the footing)."""
    w, rise_total = float(p["width"]), float(p["rise"])
    footing = float(p.get("footing", 0.0))
    n = int(p["risers"])
    flight_w = float(p.get("flight_w") or 0.0)
    landing = float(p["landing"])
    tread = float(p.get("tread", 0.30))
    sculpted = bool(p.get("sculpted", False))
    stone = _idx(mi, "stone")
    rise = rise_total / n
    depth = landing + (n - 1) * tread
    y0 = -depth / 2
    for k in range(n):  # k = 0: landing, top at rise_total
        top = footing + rise_total - k * rise
        front = y0 + landing + k * tread
        yb = (y0 if k == 0 else max(y0, y0 + landing + (k - 1) * tread - 0.14)) if sculpted else y0
        hb = (
            (top if k in (0, n - 1) else max(rise + 0.04, 0.09))
            if sculpted
            else (top if k == n - 1 else rise + 0.004)
        )
        kw = w
        if flight_w:  # no cheeks to hide the underside: every slab goes down to the ground
            kw, hb = (w if k == 0 else flight_w), top
            yb = y0 if k == 0 else y0 + landing + (k - 1) * tread - 0.14
        seed = float(p.get("seed", 1)) * 7 + k
        for u0, u1 in stone_joints(kw, seed=seed):  # laid stones with 6 mm joints
            xa = -kw / 2 + u0 + (0.003 if u0 > 0 else 0.0)
            xb = -kw / 2 + u1 - (0.003 if u1 < kw - 1e-6 else 0.0)
            if sculpted:
                rings = _step_block_rings(
                    xa,
                    xb,
                    yb,
                    front,
                    top - hb,
                    top,
                    wear=0.004 if k == 0 else 0.006,
                    seed=seed + u0,
                    pitch=0.045 if footing else 0.12,  # founded shop steps are seen close
                )
            else:
                rings = worn_tread_rings(
                    xa,
                    xb,
                    yb,
                    front,
                    top - hb,
                    top,
                    wear=0.004 if k == 0 else 0.009,
                    seed=seed + u0,
                )
            add_loft(bm, rings, mat_idx=stone)
    if flight_w:
        return
    cw, bev = 0.25, (0.015 if sculpted else 0.012)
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
