"""Geometry for the outdoor ``yard`` kit: lawn, paved path with kerbs, raised flowerbed,
boundary wall with piers, wrought-iron double gate, drain grate.

Same contract as :mod:`blender_lib.kits.pieces`: ``build_<piece>(bm, params, mi)``, loft / sweep
helpers only, origin bottom-centre, centred on the bbox in X and Y.

Frames (asset frame):

* lawn / flowerbed / drain — centred, z = 0 is the lowest point (the planner sinks them so the
  finished surface sits at ground level);
* path — runs along Y, kerbs on both sides (x = +-width/2), z = 0 is the kerb bottom;
* boundary wall — runs along X, centred on y = 0, **outside at +Y**, piers proud of both faces;
* gate — two leaves closed in the plane y = 0, hung on x = +-width/2, z = 0 is the bottom rail.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from typing import Any

from blender_lib.craft_kit import (
    add_lathe_axis,
    add_loft,
    add_rod,
    add_rounded_box,
    add_sweep,
    ease_polygon_corners,
    rect_path,
    rounded_rect_profile,
)
from blender_lib.kits.pieces import AXES_XYZ, UP, X_AXIS, _idx, cut_interval

Pt2 = tuple[float, float]
Y_AXIS = (0.0, 1.0, 0.0)

LAWN_T = 0.10  # lawn slab; its top is ground level
PATH_KERB_H, PATH_KERB_W = 0.15, 0.10
PATH_SINK = 0.12  # kerb bottom below ground: kerb top +0.03, flags top +0.02
BED_KERB_H, BED_KERB_W = 0.25, 0.12
BED_SINK = 0.10  # kerb top +0.15 above ground
DRAIN_H = 0.06
DRAIN_SINK = 0.05
WALL_PIER_PROUD = 0.07  # piers are square: thickness + 2 * proud
GATE_PIER_W, GATE_PIER_EXTRA = 0.56, 0.45  # gate piers: wider, taller, ball finial
GATE_GAP = 0.02  # hinge / meeting clearances
GATE_LIFT = 0.05  # gate bottom rail above the ground


def _hash(*v: float) -> float:
    """Deterministic pseudo-random in [0, 1)."""
    x = math.sin(sum(c * k for c, k in zip(v, (12.9898, 78.233, 37.719, 4.581), strict=False)))
    return (x * 43758.5453) % 1.0


# ---------------------------------------------------------------------------
# Lawn
# ---------------------------------------------------------------------------


def build_lawn(bm, p: Mapping[str, Any], mi: Mapping[str, int]) -> None:
    """Lawn slab: gently undulating top (+-12 mm), edges rolled down 15 mm into the soil."""
    w, d = float(p["width"]), float(p["depth"])
    seed = float(p.get("seed", 1))
    step = float(p.get("step", 0.20))
    grass = _idx(mi, "grass")
    nx, ny = max(2, round(w / step)), max(2, round(d / step))

    def top(x: float, y: float) -> float:
        wave = 0.006 * math.sin(1.7 * x + seed) * math.cos(1.3 * y - seed)
        wave += 0.004 * math.sin(4.1 * x + 2.3 * y + 3 * seed)
        wave += 0.002 * (_hash(round(x, 3), round(y, 3), seed) - 0.5)
        edge = min(w / 2 - abs(x), d / 2 - abs(y))
        roll = 0.015 * max(0.0, 1.0 - edge / 0.25)
        return LAWN_T + wave - roll

    rings = []
    for i in range(nx + 1):
        x = -w / 2 + w * i / nx
        ring = [(x, -d / 2 + d * j / ny, top(x, -d / 2 + d * j / ny)) for j in range(ny + 1)]
        ring += [(x, d / 2, 0.0), (x, -d / 2, 0.0)]
        rings.append(ring[::-1])
    add_loft(bm, rings, mat_idx=grass)


# ---------------------------------------------------------------------------
# Paved path with kerbs
# ---------------------------------------------------------------------------


def build_path(bm, p: Mapping[str, Any], mi: Mapping[str, int]) -> None:
    """Stone-flag walkway along Y: running-bond flags with 8 mm joints between kerb stones."""
    length, width = float(p["length"]), float(p["width"])
    seed = float(p.get("seed", 2))
    paving = _idx(mi, "paving")
    kerb = _idx(mi, "kerb", "paving")
    row, flag, joint, ft = 0.45, 0.60, 0.008, 0.05
    top = PATH_KERB_H - 0.01
    nrow = max(1, round(length / row))
    rl = length / nrow
    for r in range(nrow):
        y0 = -length / 2 + r * rl
        off = (flag / 2) if r % 2 else 0.0
        xs = sorted(
            {-width / 2, width / 2}
            | {x for k in range(-20, 21) if -width / 2 < (x := k * flag + off) < width / 2}
        )
        for a, b in zip(xs, xs[1:], strict=False):
            if b - a < 0.12:
                continue
            j = _hash(r, a, seed)
            add_rounded_box(
                bm,
                ((a + b) / 2, y0 + rl / 2, top - ft / 2 - 0.002 * j),
                AXES_XYZ,
                (b - a - joint, rl - joint, ft),
                radius=0.008,
                segments=3,
                mat_idx=paving,
            )
    nk = max(1, round(length / 0.90))
    kl = length / nk
    for sx in (-1, 1):
        x = sx * (width / 2 + PATH_KERB_W / 2)
        for k in range(nk):
            add_rounded_box(
                bm,
                (x, -length / 2 + kl * (k + 0.5), PATH_KERB_H / 2),
                AXES_XYZ,
                (PATH_KERB_W, kl - 0.005, PATH_KERB_H),
                radius=0.014,
                segments=3,
                mat_idx=kerb,
            )


# ---------------------------------------------------------------------------
# Raised flowerbed
# ---------------------------------------------------------------------------


def _kerb_section(w: float = BED_KERB_W, h: float = BED_KERB_H) -> list[Pt2]:
    """Kerb: s inward from the outer face, rounded top arris."""
    return ease_polygon_corners(
        [(0.0, 0.0), (w, 0.0), (w, h - 0.02), (w - 0.02, h), (0.0, h)], 0.01
    )


def _planter_wall_section(w: float, h: float) -> list[Pt2]:
    """Multi-course rusticated raised planter wall with overhanging weathered coping cap."""
    pts: list[Pt2] = [(0.0, 0.0), (w, 0.0), (w, h - 0.09), (w - 0.02, h - 0.06)]
    # Overhanging chamfered stone coping (projects 28 mm past outer face)
    pts += [
        (0.02, h - 0.06),
        (0.0, h - 0.08),
        (-0.028, h - 0.08),
        (-0.028, h - 0.01),
        (w - 0.01, h + 0.04),
        (0.0, h + 0.04),
    ]
    # Stepped courses on outer face (s = 0 is nominal outer face)
    pts += [(-0.01, h - 0.09)]
    z = h - 0.12
    step = 0.22
    k = 0
    while z > 0.18:
        out = 0.012 if k % 2 == 0 else -0.008
        pts.extend([(out, z), (out, max(0.08, z - step + 0.03))])
        z -= step
        k += 1
    pts.append((0.0, 0.04))
    return ease_polygon_corners(pts, 0.014)


PLANTER_ASHLAR_T = 0.32  # ashlar planter wall thickness
PLANTER_COPING_H = 0.10  # coping slab on top of an ashlar planter wall
PLANTER_COPING_OVER = 0.035  # coping overhang past the wall faces


def _ashlar_planter_ring(bm, w: float, d: float, h: float, seed: float, mat: int) -> None:
    """Planter wall of big coursed granite blocks (staggered joints, the stair cheeks' ashlar)
    under an overhanging coping slab: front / back runs along x, the ends along y between them."""
    from blender_lib.kits.approach import _ashlar_run, _block  # approach imports this module

    t, core = PLANTER_ASHLAR_T, h - PLANTER_COPING_H
    runs = [  # (a0, a1, b0, b1, axis, seed offset)
        (-w / 2, w / 2, -d / 2, -d / 2 + t, "x", 0.0),
        (-w / 2, w / 2, d / 2 - t, d / 2, "x", 3.0),
        (-d / 2 + t, d / 2 - t, -w / 2, -w / 2 + t, "y", 5.0),
        (-d / 2 + t, d / 2 - t, w / 2 - t, w / 2, "y", 7.0),
    ]
    for a0, a1, b0, b1, axis, so in runs:
        _ashlar_run(
            bm,
            a0,
            a1,
            b0,
            b1,
            [(a0, core), (a1, core)],
            seed + so,
            mat,
            axis=axis,
            lo=0.55,
            hi=1.10,
        )
    o = PLANTER_COPING_OVER
    caps = [  # coping slabs, mitred by letting the long runs cover the corners
        (-w / 2 - o, w / 2 + o, -d / 2 - o, -d / 2 + t + 0.01, "x"),
        (-w / 2 - o, w / 2 + o, d / 2 - t - 0.01, d / 2 + o, "x"),
        (-d / 2 + t, d / 2 - t, -w / 2 - o, -w / 2 + t + 0.01, "y"),
        (-d / 2 + t, d / 2 - t, w / 2 - t - 0.01, w / 2 + o, "y"),
    ]
    for a0, a1, b0, b1, axis in caps:
        n = max(1, round((a1 - a0) / 0.9))
        for k in range(n):
            u0 = a0 + (a1 - a0) * k / n + (0.004 if k else 0.0)
            u1 = a0 + (a1 - a0) * (k + 1) / n - (0.004 if k < n - 1 else 0.0)
            _block(bm, u0, u1, b0, b1, core, h, h, mat, axis=axis, r=0.02)


def build_flowerbed(bm, p: Mapping[str, Any], mi: Mapping[str, int]) -> None:
    """Raised bed: stone kerb / tall masonry planter ring with corner piers, soil, plants."""
    w, d = float(p["width"]), float(p["depth"])
    has_height = p.get("height") is not None
    bed_h = float(p["height"]) if has_height else BED_KERB_H
    wall_w = 0.18 if has_height else BED_KERB_W
    seed = float(p.get("seed", 3))
    kerb = _idx(mi, "kerb", "stone")
    soil = _idx(mi, "soil")
    plant = _idx(mi, "plant", "soil")
    # subdivided closed path so the kerb carries joints / UV seams along its runs
    path = []
    for (x0, y0), (x1, y1) in (
        ((-w / 2, -d / 2), (-w / 2, d / 2)),
        ((-w / 2, d / 2), (w / 2, d / 2)),
        ((w / 2, d / 2), (w / 2, -d / 2)),
        ((w / 2, -d / 2), (-w / 2, -d / 2)),
    ):
        n = max(1, round(math.hypot(x1 - x0, y1 - y0) / 0.30))
        path += [(x0 + (x1 - x0) * k / n, y0 + (y1 - y0) * k / n, 0.0) for k in range(n)]
    if has_height and p.get("ashlar"):
        wall_w = PLANTER_ASHLAR_T
        if p.get("stonework") == "rustic":
            from blender_lib.kits.stonework import rubble_planter_ring

            rubble_planter_ring(bm, w, d, bed_h, seed, kerb)
        else:
            _ashlar_planter_ring(bm, w, d, bed_h, seed, kerb)
    else:
        sec = _planter_wall_section(wall_w, bed_h) if has_height else _kerb_section()
        add_sweep(bm, sec, path, up=UP, closed_path=True, mat_idx=kerb)
        pier_sz = 0.26 if has_height else 0.18
        pier_h = bed_h + (0.06 if has_height else 0.03)
        for sx in (-1, 1):  # corner blocks
            for sy in (-1, 1):
                add_rounded_box(
                    bm,
                    (sx * (w / 2 - pier_sz / 2), sy * (d / 2 - pier_sz / 2), pier_h / 2),
                    AXES_XYZ,
                    (pier_sz, pier_sz, pier_h),
                    radius=0.016,
                    segments=3,
                    mat_idx=kerb,
                )
    iw, idp = w - 2 * wall_w + 0.01, d - 2 * wall_w + 0.01
    nx, ny = max(2, round(iw / 0.08)), max(2, round(idp / 0.08))
    soil_bot = max(0.05, bed_h - 0.18) if has_height else 0.05
    rings = []
    for i in range(nx + 1):
        x = -iw / 2 + iw * i / nx
        u = 2 * x / iw
        ring = []
        for j in range(ny + 1):
            y = -idp / 2 + idp * j / ny
            v = 2 * y / idp
            mound = 0.05 * max(0.0, 1 - u**8) * max(0.0, 1 - v**2)
            ring.append((x, y, bed_h - 0.06 + mound + 0.004 * _hash(i, j, seed)))
        ring += [(x, idp / 2, soil_bot), (x, -idp / 2, soil_bot)]
        rings.append(ring[::-1])
    add_loft(bm, rings, mat_idx=soil)
    gap = float(p.get("plant_spacing", 0.45))
    nxp = max(1, round((iw - 0.2) / gap))
    nyp = max(1, round((idp - 0.2) / gap))
    for i in range(nxp):
        for j in range(nyp):
            x = -iw / 2 + 0.1 + (iw - 0.2) * (i + 0.5) / nxp + 0.06 * (_hash(i, j, seed) - 0.5)
            y = -idp / 2 + 0.1 + (idp - 0.2) * (j + 0.5) / nyp + 0.06 * (_hash(j, i, seed) - 0.5)
            r = 0.13 + 0.05 * _hash(i + 7, j, seed)
            zr = bed_h - 0.02
            prof = [(0.0, 0.0), (r * 0.8, 0.0)]
            prof += [
                (r * math.cos(a), r * 0.9 * math.sin(a))
                for a in (math.pi * k / 12 for k in range(1, 6))
            ]
            prof += [(0.0, r * 0.95)]
            add_lathe_axis(bm, prof, origin=(x, y, zr), axis=UP, segments=10, mat_idx=plant)


# ---------------------------------------------------------------------------
# Boundary wall
# ---------------------------------------------------------------------------


def _sym_section(half: float, h: float, z0: float = 0.0) -> list[Pt2]:
    return ease_polygon_corners([(-half, z0), (half, z0), (half, z0 + h), (-half, z0 + h)], 0.008)


def _coping_section(half: float) -> list[Pt2]:
    """Saddleback coping with throated drips, s across the wall, t up from its bed."""
    pts = [
        (-half - 0.05, 0.0),
        (-half - 0.03, 0.0),
        (-half - 0.03, 0.012),
        (-half - 0.02, 0.012),
        (-half - 0.02, 0.0),
        (half + 0.02, 0.0),
        (half + 0.02, 0.012),
        (half + 0.03, 0.012),
        (half + 0.03, 0.0),
        (half + 0.05, 0.0),
        (half + 0.05, 0.05),
        (0.0, 0.12),
        (-half - 0.05, 0.05),
    ]
    return ease_polygon_corners(pts, 0.004, min_turn_deg=30.0)


def _run(bm, x0: float, x1: float, sec: list[Pt2], z: float, mat: int) -> None:
    n = max(1, round((x1 - x0) / 0.15))  # dense: carries render undulation / UV seams
    add_sweep(bm, sec, [(x1 - (x1 - x0) * k / n, 0.0, z) for k in range(n + 1)], up=UP, mat_idx=mat)


def _pier(bm, x: float, w: float, depth: float, h: float, stone: int, finial: bool) -> None:
    add_rounded_box(
        bm,
        (x, 0.0, (h - 0.02) / 2),
        AXES_XYZ,
        (w, depth, h - 0.02),
        radius=0.015,
        segments=3,
        mat_idx=stone,
    )
    rings = []
    for zz, g in (
        (h - 0.04, -0.01),
        (h, 0.03),
        (h + 0.06, 0.03),
        (h + 0.08, 0.0),
        (h + 0.16, -0.10),
    ):
        gw, gd = w + 2 * g, depth + 2 * g
        rings.append([(x + a, b, zz) for a, b in rounded_rect_profile(gw, gd, 0.012, segments=3)])
    add_loft(bm, rings, mat_idx=stone)
    if finial:  # ball on a necked base
        rb = 0.13
        prof = [(0.0, 0.0), (0.09, 0.0), (0.09, 0.025), (0.05, 0.05), (0.045, 0.07)]
        prof += [
            (rb * math.sin(a), 0.07 + rb - rb * math.cos(a))
            for a in (math.pi * k / 12 for k in range(1, 12))
        ]
        prof += [(0.0, 0.07 + 2 * rb)]
        add_lathe_axis(bm, prof, origin=(x, 0.0, h + 0.155), axis=UP, segments=20, mat_idx=stone)


def build_yard_wall(bm, p: Mapping[str, Any], mi: Mapping[str, int]) -> None:
    """Rendered boundary wall on a stone plinth, saddleback coping, piers every ~3 m, optional
    gate opening (``opening: {at, width}``) framed by taller gate piers with ball finials.
    ``end_piers``: true (both), or a subset of ``["lo", "hi"]`` (local -X / +X end)."""
    length, h, t = float(p["length"]), float(p.get("height", 1.6)), float(p.get("thickness", 0.30))
    bay = float(p.get("bay", 3.0))
    ends = p.get("end_piers", True)
    ends = {"lo", "hi"} if ends is True else set(ends or ())
    render = _idx(mi, "render")
    stone = _idx(mi, "stone", "render")
    half = t / 2
    pd = t + 2 * WALL_PIER_PROUD
    op = p.get("opening")
    gate = None
    if op:
        ow = float(op["width"])
        gate = (float(op["at"]) - ow / 2, float(op["at"]) + ow / 2)
    # piers: ends + regular bays (skipping the gate span)
    piers: list[tuple[float, float, float, bool]] = []  # (x, width, height, finial)
    x_lo, x_hi = -length / 2, length / 2
    if "lo" in ends:  # square piers: pd x pd
        piers.append((x_lo + pd / 2, pd, h, False))
    if "hi" in ends:
        piers.append((x_hi - pd / 2, pd, h, False))
    cuts = []
    if gate:
        for gx in (gate[0] - GATE_PIER_W / 2, gate[1] + GATE_PIER_W / 2):
            piers.append((gx, GATE_PIER_W, h + GATE_PIER_EXTRA, True))
        cuts.append((gate[0] - GATE_PIER_W, gate[1] + GATE_PIER_W))
    nb = max(1, round(length / bay))
    for k in range(1, nb):
        x = x_lo + length * k / nb
        if any(a - pd < x < b + pd for a, b in cuts):
            continue
        piers.append((x, pd, h, False))
    gaps = [gate] if gate else []
    for a, b in cut_interval(x_lo, x_hi, gaps):
        _run(bm, a, b, _sym_section(half, h - 0.08), 0.0, render)  # rendered body
        _run(  # stone plinth, weathered top
            bm,
            a,
            b,
            ease_polygon_corners(
                [
                    (-half - 0.035, 0.0),
                    (half + 0.035, 0.0),
                    (half + 0.035, 0.26),
                    (half, 0.30),
                    (-half, 0.30),
                    (-half - 0.035, 0.26),
                ],
                0.006,
            ),
            0.0,
            stone,
        )
        _run(bm, a, b, _coping_section(half), h - 0.08, stone)
        _run(  # stone band course under the coping, throated on both faces
            bm,
            a,
            b,
            ease_polygon_corners(
                [
                    (-half - 0.02, 0.0),
                    (-half - 0.005, -0.012),
                    (half + 0.005, -0.012),
                    (half + 0.02, 0.0),
                    (half + 0.02, 0.07),
                    (-half - 0.02, 0.07),
                ],
                0.005,
                min_turn_deg=30.0,
            ),
            h - 0.20,
            stone,
        )
    for x, w, ph, fin in piers:
        _pier(bm, x, w, pd, ph, stone, fin)


# ---------------------------------------------------------------------------
# Wrought-iron double gate
# ---------------------------------------------------------------------------


def _scroll(bm, cx: float, z: float, r: float, turns: float, sx: int, mat: int) -> None:
    pts = []
    n = int(28 * turns)
    for k in range(n + 1):
        a = 2 * math.pi * turns * k / n
        rr = r * (1 - 0.75 * k / n)
        pts.append((cx + sx * rr * math.cos(a), 0.0, z + rr * math.sin(a)))
    sec = [
        (0.006 * math.cos(2 * math.pi * k / 6), 0.006 * math.sin(2 * math.pi * k / 6))
        for k in range(6)
    ]
    add_sweep(bm, sec, pts, up=Y_AXIS, end_ease=0.002, mat_idx=mat)


def build_gate(bm, p: Mapping[str, Any], mi: Mapping[str, int]) -> None:
    """Two leaves: square-bar frame, round pickets with spear finials, scroll band, dog bars,
    hinge collars on the outer stiles, drop bolt and latch on the meeting stiles."""
    w, h = float(p["width"]), float(p["height"])
    iron = _idx(mi, "iron", "metal")
    lw = (w - 3 * GATE_GAP) / 2
    bar = 0.04
    for sx in (-1, 1):  # sx = -1: left leaf
        xo = sx * (w / 2 - GATE_GAP)  # hinge side
        xi = sx * GATE_GAP / 2  # meeting side
        xa, xb = min(xo, xi), max(xo, xi)
        cx = (xa + xb) / 2
        top_rail = h - 0.22
        for x in (xa + bar / 2, xb - bar / 2):  # stiles
            add_rounded_box(
                bm,
                (x, 0.0, top_rail / 2 + 0.02),
                AXES_XYZ,
                (bar, bar, top_rail + 0.04),
                radius=0.005,
                segments=2,
                mat_idx=iron,
            )
        for z in (0.02, 0.36, 0.62, top_rail):  # rails
            add_rounded_box(
                bm,
                (cx, 0.0, z),
                AXES_XYZ,
                (lw - 2 * bar + 0.004, 0.032, 0.032),
                radius=0.004,
                segments=2,
                mat_idx=iron,
            )
        npk = max(3, round((lw - 2 * bar) / 0.12))
        for k in range(npk):  # pickets through the rails, spear tops
            x = xa + bar + (lw - 2 * bar) * (k + 0.5) / npk
            add_rod(
                bm,
                (x, 0.0, 0.02),
                (x, 0.0, h - 0.10),
                0.009,
                segments=8,
                end_ease=0.0,
                mat_idx=iron,
            )
            add_lathe_axis(
                bm,
                [
                    (0.0, 0.0),
                    (0.013, 0.0),
                    (0.013, 0.012),
                    (0.006, 0.02),
                    (0.022, 0.035),
                    (0.003, 0.09),
                    (0.0, 0.095),
                ],
                origin=(x, 0.0, h - 0.105),
                axis=UP,
                segments=8,
                mat_idx=iron,
            )
            if k < npk - 1:  # dog bars between the pickets at the bottom
                xd = x + (lw - 2 * bar) / npk / 2
                add_rod(
                    bm,
                    (xd, 0.0, 0.02),
                    (xd, 0.0, 0.34),
                    0.006,
                    segments=6,
                    end_ease=0.001,
                    mat_idx=iron,
                )
        nsc = max(1, round((lw - 2 * bar) / 0.26))
        for k in range(nsc):  # C-scrolls in the band between the 0.36 and 0.62 rails
            x = xa + bar + (lw - 2 * bar) * (k + 0.5) / nsc
            _scroll(bm, x, 0.49, 0.10, 1.25, 1 if k % 2 else -1, iron)
        for z in (0.18, top_rail - 0.12):  # hinge collars on the hinge stile
            add_lathe_axis(
                bm,
                [
                    (0.0, 0.0),
                    (0.024, 0.0),
                    (0.026, 0.01),
                    (0.026, 0.07),
                    (0.024, 0.08),
                    (0.0, 0.08),
                ],
                origin=(xo - sx * 0.002, 0.0, z),
                axis=UP,
                segments=12,
                mat_idx=iron,
            )
        if sx < 0:  # drop bolt on the left meeting stile (guides on both faces), latch ring right
            for fy in (-1, 1):
                add_rod(
                    bm,
                    (xi - 0.03, fy * 0.028, 0.0),
                    (xi - 0.03, fy * 0.028, 0.45),
                    0.008,
                    segments=8,
                    mat_idx=iron,
                )
        else:
            add_lathe_axis(
                bm,
                [(0.0, 0.0), (0.03, 0.0), (0.03, 0.01), (0.012, 0.02), (0.0, 0.02)],
                origin=(xi + 0.04, -0.01, top_rail - 0.25),
                axis=(0.0, 1.0, 0.0),
                segments=12,
                mat_idx=iron,
            )
    if p.get("sign"):
        _sign_arch(bm, w, h, p["sign"], iron)


SIGN_BASE_UP = 0.07  # sign arch bottom chord above the gate top (clears the spear finials)


def _sign_geom(w: float, h: float, sg: Mapping[str, Any]) -> dict[str, float]:
    """Where the overhead sign arch and its plaque sit (gate frame)."""
    sw, sh = float(sg.get("width", 0.62 * w)), float(sg.get("height", 0.62))
    rise = float(sg.get("rise", 0.45))
    half = w / 2 + GATE_GAP + 0.04  # chord ends bite 4 cm into the gate piers
    zb = h + SIGN_BASE_UP
    return {
        "sw": sw,
        "sh": sh,
        "rise": rise,
        "half": half,
        "zb": zb,
        "z0": zb + 0.05,
        "post": sh + 0.12,
    }


def _arch_z(g: Mapping[str, float], x: float) -> float:
    t = (x + g["half"]) / (2 * g["half"])
    return g["zb"] + g["post"] + g["rise"] * math.sin(math.pi * max(0.0, min(1.0, t)))


def _sign_arch(bm, w: float, h: float, sg: Mapping[str, Any], iron: int) -> None:
    """Wrought-iron arched truss over the gate, spanning pier to pier: a straight bottom chord,
    an arched top chord on two end posts, verticals and S-scrolls, a frame around the school
    plaque (the plaque boards themselves are child objects, see :func:`gate_children`) and a
    spear finial at the apex."""
    g = _sign_geom(w, h, sg)
    half, zb = g["half"], g["zb"]
    chord = rounded_rect_profile(0.05, 0.05, 0.012, segments=2)
    bar = rounded_rect_profile(0.022, 0.022, 0.006, segments=2)
    add_sweep(
        bm,
        chord,
        [(-half, 0.0, zb), (half, 0.0, zb)],
        up=(0.0, 1.0, 0.0),
        end_ease=0.004,
        mat_idx=iron,
    )
    n = 24
    arc = [
        (-half + 2 * half * k / n, 0.0, _arch_z(g, -half + 2 * half * k / n)) for k in range(n + 1)
    ]
    for sx in (-1, 1):  # end posts carry the arch
        add_sweep(
            bm,
            chord,
            [(sx * half, 0.0, zb), (sx * half, 0.0, arc[0][2])],
            up=(0.0, 1.0, 0.0),
            end_ease=0.004,
            mat_idx=iron,
        )
    add_sweep(bm, chord, arc, up=(0.0, 1.0, 0.0), end_ease=0.004, mat_idx=iron)
    # plaque frame: closed bar sweep just outside the boards
    fx, fz0, fz1 = g["sw"] / 2 + 0.03, g["z0"] - 0.015, g["z0"] + g["sh"] + 0.015
    add_sweep(
        bm,
        chord,
        [(-fx, 0.0, fz0), (-fx, 0.0, fz1), (fx, 0.0, fz1), (fx, 0.0, fz0)],
        up=(0.0, 1.0, 0.0),
        closed_path=True,
        mat_idx=iron,
    )
    nv = 14
    for k in range(1, nv):  # verticals: full height beside the plaque, short ones above it
        x = -half + 2 * half * k / nv
        top = _arch_z(g, x) - 0.02
        bot = fz1 + 0.02 if abs(x) < fx + 0.02 else zb + 0.02
        if top - bot > 0.05:
            add_sweep(
                bm,
                bar,
                [(x, 0.0, bot), (x, 0.0, top)],
                up=(0.0, 1.0, 0.0),
                end_ease=0.002,
                mat_idx=iron,
            )
    room = half - fx - 0.04
    if room > 0.2:  # C-scroll pairs in the side panels
        for sx in (-1, 1):
            cx = sx * (fx + 0.04 + room / 2)
            for k, zz in enumerate((zb + 0.18, zb + 0.18 + min(0.3, g["post"] * 0.45))):
                _scroll(bm, cx, zz, min(0.09, room * 0.22), 1.25, sx * (1 if k else -1), iron)
    for sx in (-1, 1):  # pier brackets (bolted plates) under the chord ends
        add_rounded_box(
            bm,
            (sx * (half - 0.03), 0.0, zb - 0.06),
            AXES_XYZ,
            (0.06, 0.09, 0.09),
            radius=0.01,
            segments=2,
            mat_idx=iron,
        )
    apex = _arch_z(g, 0.0)
    add_lathe_axis(  # spear finial
        bm,
        [
            (0.0, 0.0),
            (0.03, 0.0),
            (0.03, 0.02),
            (0.014, 0.04),
            (0.014, 0.08),
            (0.03, 0.1),
            (0.004, 0.22),
            (0.0, 0.225),
        ],
        origin=(0.0, 0.0, apex + 0.02),
        axis=UP,
        segments=12,
        mat_idx=iron,
    )


def gate_children(p: Mapping[str, Any]) -> list[tuple[str, Any]]:
    """Child objects of a gate with a ``sign``: the two back-to-back plaque boards that carry
    the decals. ``Sign`` faces local +Y (outward, the street: yard gates are rotated like their
    wall), ``SignBack`` faces the yard."""
    sg = p.get("sign")
    if not sg:
        return []
    g = _sign_geom(float(p["width"]), float(p["height"]), sg)

    def board(fy: float):
        def step(bm, mi=None) -> None:
            add_rounded_box(
                bm,
                (0.0, fy * 0.022, g["z0"] + g["sh"] / 2),
                AXES_XYZ,
                (g["sw"], 0.034, g["sh"]),
                radius=0.004,
                segments=2,
                mat_idx=0,
            )

        return step

    return [("Sign", board(1.0)), ("SignBack", board(-1.0))]


# ---------------------------------------------------------------------------
# Drain grate
# ---------------------------------------------------------------------------


def build_drain(bm, p: Mapping[str, Any], mi: Mapping[str, int]) -> None:
    """Cast-iron gully grate in an angle frame, set in a stone surround."""
    s = float(p.get("size", 0.40))
    iron = _idx(mi, "metal", "iron")
    stone = _idx(mi, "stone", "metal")
    add_sweep(  # stone surround (s inward), path subdivided for joints / weathering
        bm,
        ease_polygon_corners(
            [(0.0, 0.0), (0.08, 0.0), (0.08, DRAIN_H - 0.012), (0.0, DRAIN_H)], 0.006
        ),
        _subdivide(
            rect_path((-s / 2 - 0.08, -s / 2 - 0.08, 0.0), X_AXIS, Y_AXIS, s + 0.16, s + 0.16), 0.06
        ),
        up=UP,
        closed_path=True,
        mat_idx=stone,
    )
    add_sweep(  # angle frame
        bm,
        [
            (0.0, DRAIN_H - 0.03),
            (0.012, DRAIN_H - 0.03),
            (0.012, DRAIN_H - 0.008),
            (0.02, DRAIN_H - 0.008),
            (0.02, DRAIN_H - 0.002),
            (0.0, DRAIN_H - 0.002),
        ],
        _subdivide(rect_path((-s / 2, -s / 2, 0.0), X_AXIS, Y_AXIS, s, s), 0.06),
        up=UP,
        closed_path=True,
        mat_idx=iron,
    )
    nb = 11
    for k in range(nb):  # slotted bars, crowned tops
        x = -s / 2 + 0.03 + (s - 0.06) * k / (nb - 1)
        add_rounded_box(
            bm,
            (x, 0.0, DRAIN_H - 0.017),
            AXES_XYZ,
            (0.016, s - 0.05, 0.026),
            radius=0.005,
            segments=3,
            mat_idx=iron,
        )
    for y in (-s / 4, 0.0, s / 4):  # cross ribs
        add_rounded_box(
            bm,
            (0.0, y, DRAIN_H - 0.022),
            AXES_XYZ,
            (s - 0.05, 0.014, 0.02),
            radius=0.004,
            segments=3,
            mat_idx=iron,
        )
    for sx in (-1, 1):  # lifting keyholes: raised bosses at two corners
        add_lathe_axis(
            bm,
            [(0.0, 0.0), (0.016, 0.0), (0.016, 0.004), (0.012, 0.007), (0.0, 0.007)],
            origin=(sx * (s / 2 - 0.035), sx * (s / 2 - 0.035), DRAIN_H - 0.006),
            axis=UP,
            segments=12,
            mat_idx=iron,
        )


def _subdivide(path: list, step: float) -> list:
    """Closed polyline with extra points every ``step`` metres along each edge."""
    out = []
    for i, a in enumerate(path):
        b = path[(i + 1) % len(path)]
        n = max(1, round(math.dist(a, b) / step))
        out += [tuple(a[j] + (b[j] - a[j]) * k / n for j in range(3)) for k in range(n)]
    return out


PIECES = {
    "lawn": build_lawn,
    "path": build_path,
    "flowerbed": build_flowerbed,
    "yard_wall": build_yard_wall,
    "gate": build_gate,
    "drain": build_drain,
}
CHILDREN = {"gate": gate_children}
UV_SCALE = {"lawn": 1.0, "path": 0.6, "flowerbed": 0.6, "yard_wall": 0.6, "gate": 1.0, "drain": 1.0}

__all__ = [
    "BED_KERB_H",
    "BED_SINK",
    "DRAIN_SINK",
    "GATE_GAP",
    "GATE_LIFT",
    "GATE_PIER_W",
    "LAWN_T",
    "PATH_KERB_W",
    "PATH_SINK",
    "PIECES",
    "UV_SCALE",
    "WALL_PIER_PROUD",
]
