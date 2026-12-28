"""Geometry for the outdoor ``street`` kit: street bay (crowned carriageway, sett gutters, granite
kerbs, flag footways, dropped kerbs with tactile ramps, centre dashes, zebra stripes), twin
gooseneck lamp, cast-iron tree grate with guard, cast-iron bollard. Gullies reuse the yard
``drain`` piece; street trees reuse the forest ``tree_broadleaf`` piece.

Same contract as :mod:`blender_lib.kits.pieces`: ``build_<piece>(bm, params, mi)``, loft / sweep
/ lathe helpers only, origin bottom-centre, centred on the bbox in X and Y.

Frames (asset frame):

* street bay — runs along X, carriageway centred on y = 0, ``z = 0`` is the bottom of the kerbs;
  the footway top is at ``FOOTWAY_Z`` (the planner sinks the bay by that much, so the footway is
  ground level and the gutters lie ``KERB_UP`` below it);
* lamp / tree grate / bollard — stand on z = 0 (footway top); the lamp's twin arms reach along
  +-Y, so its bbox stays centred on the post.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Mapping, Sequence
from typing import Any

from blender_lib.craft_kit import (
    add_lathe_axis,
    add_loft,
    add_ring,
    add_rod,
    add_rounded_box,
    add_sweep,
    dome_profile,
    ease_polygon_corners,
    rect_path,
)
from blender_lib.kits.grounds import _hash
from blender_lib.kits.pieces import AXES_XYZ, UP, X_AXIS, _idx
from blender_lib.kits.profile_resolution import round_segments

Pt2 = tuple[float, float]

KERB_W = 0.15  # granite kerb width
KERB_UP = 0.15  # kerb face above the gutter
GUTTER_W = 0.30  # two rows of setts
SLAB = 0.20  # gutter top above the kerb bottom
FOOTWAY_Z = SLAB + KERB_UP  # footway top in the bay frame (= ground level once placed)
DROP_UP = 0.025  # dropped kerb upstand at crossings
RAMP_ROWS = 2  # footway rows replaced by the tactile ramp behind a dropped kerb
CROSS_FALL = 0.025  # crown rise per metre of half-width
ROAD_LIP = 0.01  # asphalt edge above the gutter setts
TRANSITION = 0.9  # length of the sloped transition kerb either side of a drop
GRATE_S, GRATE_UP = 1.20, 0.03  # tree grate: square size, height above the footway
LAMP_REACH = 0.85  # gooseneck arm reach from the post axis


def asphalt_half(cw: float) -> float:
    """Half-width of the asphalt between the sett gutters."""
    return cw / 2 - GUTTER_W


def road_top(y: float, cw: float) -> float:
    """Crowned asphalt surface height (bay frame) at ``y`` across the carriageway."""
    a = asphalt_half(cw)
    t = min(1.0, abs(y) / a)
    return SLAB + ROAD_LIP + CROSS_FALL * a * (1.0 - t * t)


def _x_loft(bm, xs: Sequence[float], section: Callable[[float], list[Pt2]], mat: int) -> None:
    """Loft along X; ``section(x)`` gives the closed ``(y, z)`` outline at ``x``."""
    add_loft(bm, [[(x, y, z) for y, z in section(x)] for x in xs], mat_idx=mat)


def _steps(a: float, b: float, step: float) -> list[float]:
    n = max(1, math.ceil((b - a) / step - 1e-9))
    return [a + (b - a) * k / n for k in range(n + 1)]


def _inside(x: float, spans: Sequence[Pt2], pad: float = 0.0) -> bool:
    return any(s0 - pad <= x <= s1 + pad for s0, s1 in spans)


def bay_offset(cw: float, north: float, south: float) -> float:
    """Y of the bbox centre of a bay with these footways (the bay is built shifted by -this)."""
    yn = cw / 2 + KERB_W + max(0.0, north)
    ys = cw / 2 + KERB_W + max(0.0, south)
    return (yn - ys) / 2


class _ShiftedVerts:
    def __init__(self, verts, dy: float) -> None:
        self._verts, self._dy = verts, dy

    def new(self, co):
        return self._verts.new((co[0], co[1] - self._dy, co[2]))


class _Shifted:
    """``bm`` stand-in that moves every new vertex by ``-dy`` in Y (centres one-sided bays)."""

    def __init__(self, bm, dy: float) -> None:
        self.verts = _ShiftedVerts(bm.verts, dy)
        self.faces = bm.faces


# ---------------------------------------------------------------------------
# Street bay
# ---------------------------------------------------------------------------


def _kerb_top(x: float, drops: Sequence[Pt2]) -> float:
    """Kerb top height: full upstand, dropped over crossings, sloped transitions in between."""
    full, low = FOOTWAY_Z, SLAB + DROP_UP
    best = full
    for d0, d1 in drops:
        if d0 <= x <= d1:
            return low
        dist = (d0 - x) if x < d0 else (x - d1)
        if dist < TRANSITION:
            best = min(best, low + (full - low) * dist / TRANSITION)
    return best


def _kerb_section(h: float, sign: int, y_face: float) -> list[Pt2]:
    """Kerb outline in (y, z): road face at ``y_face``, back face ``KERB_W`` further out."""
    poly = ease_polygon_corners(
        [(0.0, 0.0), (KERB_W, 0.0), (KERB_W, h), (0.025, h), (0.0, h - 0.025)], 0.006
    )
    return [(y_face + sign * u, z) for u, z in poly]


def build_street_bay(bm, p: Mapping[str, Any], mi: Mapping[str, int]) -> None:
    """One bay of street: crowned asphalt with patches, sett gutters, granite kerbs (dropped and
    ramped at ``crossings``), running-bond flag footways, centre dashes and zebra stripes.

    ``crossings`` are ``[x0, x1]`` intervals in the bay frame (already clipped to the bay)."""
    L, cw = float(p["length"]), float(p["carriageway"])
    seed = float(p.get("seed", 4))
    sides = {"north": float(p.get("north") or 0.0), "south": float(p.get("south") or 0.0)}
    drops = [(float(a), float(b)) for a, b in p.get("crossings") or []]
    asphalt = _idx(mi, "asphalt")
    kerb = _idx(mi, "kerb", "stone")
    paving = _idx(mi, "paving", "kerb")
    paint = _idx(mi, "paint", "asphalt")
    a = asphalt_half(cw)
    x0, x1 = -L / 2, L / 2
    dy = bay_offset(cw, sides["north"], sides["south"])
    if abs(dy) > 1e-9:
        bm = _Shifted(bm, dy)

    # Carriageway: crowned, with a faint undulation that fades out at the bay seams.
    ys = _steps(-a, a, 0.25)

    def surface(x: float) -> list[Pt2]:
        env = math.sin(math.pi * (x - x0) / L)
        top = [
            (y, road_top(y, cw) + 0.003 * env * (_hash(round(x, 3), round(y, 3), seed) - 0.5))
            for y in ys
        ]
        return [(-a, 0.0), (a, 0.0), *top[::-1]]

    _x_loft(bm, _steps(x0, x1, 0.5), surface, asphalt)

    # Patches: thin re-laid squares following the crown, kept off the markings.
    for k in range(2):
        pw = 1.2 + 1.4 * _hash(k, seed, 1)
        pd = 0.9 + 0.8 * _hash(k, seed, 2)
        cx = x0 + pw / 2 + 0.3 + (L - pw - 0.6) * _hash(k, seed, 3)
        side = 1 if k % 2 == 0 else -1
        cy = side * (0.35 + (a - 0.35 - pd) * _hash(k, seed, 4) + pd / 2)
        if _inside(cx, drops, pw / 2 + 1.0) or abs(cy) + pd / 2 > a - 0.05:
            continue
        pys = _steps(cy - pd / 2, cy + pd / 2, 0.15)

        def patch(x: float, pys=pys) -> list[Pt2]:
            bot = [(y, road_top(y, cw) - 0.008) for y in pys]
            top = [(y, road_top(y, cw) + 0.004) for y in pys]
            return [*bot, *top[::-1]]

        _x_loft(bm, _steps(cx - pw / 2, cx + pw / 2, 0.2), patch, asphalt)

    # Sett gutters: two rows of granite setts each side, running bond.
    sl, sw, joint = 0.22, GUTTER_W / 2, 0.008
    n_s = max(1, round(L / sl))
    sl = L / n_s
    for sg in (1, -1):
        for row in range(2):
            yc = sg * (a + sw * (row + 0.5))
            off = sl / 2 if row else 0.0
            xs = sorted(
                {x0, x1} | {x for k in range(n_s + 1) if x0 < (x := x0 + k * sl + off) < x1}
            )
            for xa, xb in zip(xs, xs[1:], strict=False):
                if xb - xa < 0.06:
                    continue
                j = _hash(xa, yc, seed)
                add_rounded_box(
                    bm,
                    ((xa + xb) / 2, yc, SLAB - 0.05 - 0.003 * j),
                    AXES_XYZ,
                    (xb - xa - joint, sw - joint, 0.10),
                    radius=0.012,
                    segments=2,
                    mat_idx=kerb,
                )

    # Granite kerbs (sloped transition stones next to every drop).
    n_k = max(1, round(L / 0.9))
    kl = L / n_k
    for name, sg in (("north", 1), ("south", -1)):
        for k in range(n_k):
            ka, kb = x0 + k * kl + 0.003, x0 + (k + 1) * kl - 0.003
            xs = _steps(ka, kb, 0.3)

            def kerb_sec(x: float, sg=sg) -> list[Pt2]:
                return _kerb_section(_kerb_top(x, drops), sg, sg * cw / 2)

            _x_loft(bm, xs, kerb_sec, kerb)
        _footway(bm, sides[name], sg, cw, L, drops, seed, paving, worn=p.get("worn_flags", False))

    # Centre dashes (3 m on / 3 m off), interrupted at crossings.
    if p.get("centre_line", True):
        zc = road_top(0.0, cw)
        k = 0
        while (xa := x0 + 0.75 + 6.0 * k) < x1 - 0.5:
            xb = min(xa + 3.0, x1 - 0.25)
            k += 1
            if any(xa - 1.0 < d1 and d0 < xb + 1.0 for d0, d1 in drops):
                continue
            add_rounded_box(
                bm,
                ((xa + xb) / 2, 0.0, zc + 0.001),
                AXES_XYZ,
                (xb - xa, 0.12, 0.004),
                radius=0.0015,
                segments=1,
                mat_idx=paint,
            )

    # Zebra stripes: 0.5 m on / 0.5 m off across the asphalt, following the crown.
    sy = _steps(-a + 0.15, a - 0.15, 0.2)
    for d0, d1 in drops:
        k = 0
        while (xa := d0 + 0.25 + 1.0 * k) < d1 - 0.25:
            xb = min(xa + 0.5, d1 - 0.25)
            k += 1
            if xb - xa < 0.2:
                continue

            def stripe(x: float) -> list[Pt2]:
                bot = [(y, road_top(y, cw) - 0.001) for y in sy]
                top = [(y, road_top(y, cw) + 0.004) for y in sy]
                return [*bot, *top[::-1]]

            _x_loft(bm, _steps(xa, xb, 0.25), stripe, paint)


def _worn_flag(bm, xa, xb, yc, depth, seed, mat):
    """Individually pitched corners, settled edges and a worn top, all below grade."""
    w, d = (xb - xa) / 2, depth / 2
    cx = (xa + xb) / 2
    contour = []
    for i, (sx, sy) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))):
        cut = min(w, d) * (0.06 + 0.24 * _hash(seed, i, 3) ** 3)
        a, b = (sx * w, sy * (d - cut)), (sx * (w - cut), sy * d)
        contour.extend((a, b) if sx * sy > 0 else (b, a))
    # Even the deepest chip stays well above the bedding face.
    settlement = 0.005 * _hash(seed, 8)
    tilt = 0.004 * (_hash(seed, 9) - 0.5)
    rings = []
    for inset, drop in ((0.011, 0.065), (0.0, 0.053), (0.0, 0.019), (0.009, 0.006), (0.022, 0.003)):
        ring = []
        for i, (x, y) in enumerate(contour):
            wear = 0.006 * _hash(seed, i, 2) ** 2
            dz = drop + settlement + tilt * x / w + (wear if inset < 0.02 else 0.0)
            ring.append((cx + x * (1 - inset / w), yc + y * (1 - inset / d), FOOTWAY_Z - dz))
        rings.append(ring)
    add_loft(bm, rings, mat_idx=mat)


def _footway(
    bm, width: float, sg: int, cw: float, L: float, drops, seed: float, paving: int, *, worn=False
):
    """Running-bond flags behind a kerb; behind a drop, a tactile ramp replaces two rows."""
    if width <= 0:
        return
    x0, x1 = -L / 2, L / 2
    yk = cw / 2 + KERB_W
    n_r = max(RAMP_ROWS + 1, round(width / 0.40))
    rd = width / n_r
    flag, joint, ft = 0.60, 0.006, 0.06
    ramp_d = rd * RAMP_ROWS
    for r in range(n_r):
        u0 = r * rd
        yc = sg * (yk + u0 + rd / 2)
        off = flag / 2 if r % 2 else 0.0
        cuts = {x0, x1} | {
            x for k in range(-1, int(L / flag) + 2) if x0 < (x := x0 + k * flag + off) < x1
        }
        if worn:
            # Jitter shared joints, never the bay edges or crossing limits.
            cuts = {
                x + 0.15 * (_hash(x, r, sg, seed) - 0.5) if x0 + 0.17 < x < x1 - 0.17 else x
                for x in cuts
            }
        if r < RAMP_ROWS:
            cuts |= {c for d in drops for c in d if x0 < c < x1}
        xs = sorted(cuts)
        for xa, xb in zip(xs, xs[1:], strict=False):
            if xb - xa < 0.08:
                continue
            if r < RAMP_ROWS and _inside((xa + xb) / 2, drops):
                continue
            j = _hash(r, xa, seed)
            if worn:
                _worn_flag(bm, xa + 0.005, xb - 0.005, yc, rd - 0.01, j + sg, paving)
                continue
            add_rounded_box(
                bm,
                ((xa + xb) / 2, yc, FOOTWAY_Z - ft / 2 - 0.002 * j),
                AXES_XYZ,
                (xb - xa - joint, rd - joint, ft),
                radius=0.008,
                segments=2,
                mat_idx=paving,
            )
    low = SLAB + DROP_UP
    for d0, d1 in drops:
        d0, d1 = max(d0, x0), min(d1, x1)
        if d1 - d0 < 0.1:
            continue

        def ramp(x: float) -> list[Pt2]:
            return [
                (sg * yk, SLAB - 0.05),
                (sg * (yk + ramp_d), SLAB - 0.05),
                (sg * (yk + ramp_d), FOOTWAY_Z),
                (sg * yk, low),
            ]

        _x_loft(bm, _steps(d0 + 0.003, d1 - 0.003, 0.4), ramp, paving)
        # Tactile blisters on the slope.
        nb_x = max(1, int((d1 - d0 - 0.1) / 0.12))
        nb_y = max(1, int((ramp_d - 0.1) / 0.12))
        for i in range(nb_x):
            for jj in range(nb_y):
                bx = d0 + 0.05 + (d1 - d0 - 0.1) * (i + 0.5) / nb_x
                u = 0.05 + (ramp_d - 0.1) * (jj + 0.5) / nb_y
                bz = low + (FOOTWAY_Z - low) * u / ramp_d
                add_lathe_axis(
                    bm,
                    dome_profile(0.0125, 0.005, samples=3),
                    origin=(bx, sg * (yk + u), bz - 0.0005),
                    axis=UP,
                    segments=8,
                    mat_idx=paving,
                )


# ---------------------------------------------------------------------------
# Twin gooseneck lamp
# ---------------------------------------------------------------------------


def _eased_poly_rings(prof_rz: Sequence[Pt2], sides: int = 8, ease: float = 0.18) -> list:
    """Rings of an eased regular polygon (octagonal posts with softened arrises) at each (r, z)."""
    base = []
    for k in range(sides):
        a = 2 * math.pi * (k + 0.5) / sides
        base.append((math.cos(a), math.sin(a)))
    unit = ease_polygon_corners(base, ease * 2 * math.sin(math.pi / sides), min_turn_deg=30.0)
    return [[(r * x, r * y, z) for x, y in unit] for r, z in prof_rz]


def _bezier(p0, p1, p2, p3, n: int) -> list[tuple[float, float, float]]:
    out = []
    for k in range(n + 1):
        t = k / n
        a, b, c, d = (1 - t) ** 3, 3 * t * (1 - t) ** 2, 3 * t * t * (1 - t), t**3
        out.append(tuple(a * p0[i] + b * p1[i] + c * p2[i] + d * p3[i] for i in range(3)))
    return out


def _circle(r: float, n: int = 10) -> list[Pt2]:
    return [
        (r * math.cos(2 * math.pi * k / n), r * math.sin(2 * math.pi * k / n)) for k in range(n)
    ]


def build_street_lamp(bm, p: Mapping[str, Any], mi: Mapping[str, int]) -> None:
    """Cast-iron lamp: moulded octagonal base, tapered octagonal post with collars and finial,
    twin gooseneck arms with scroll brackets, octagonal lanterns (glass, ribs, hanger).
    ``arms: 1`` builds a single gooseneck reaching toward local +Y."""
    H = float(p.get("height", 4.6))
    error = p.get("curve_error_m")
    reach = float(p.get("reach", LAMP_REACH))
    sides = (1,) if int(p.get("arms", 2)) == 1 else (1, -1)
    iron = _idx(mi, "iron", "metal")
    glass = _idx(mi, "glass", "iron")

    base = [
        (0.0, 0.0),
        (0.19, 0.0),
        (0.19, 0.05),
        (0.175, 0.07),
        (0.15, 0.10),
        (0.145, 0.16),
        (0.135, 0.40),
        (0.128, 0.50),
        (0.140, 0.53),
        (0.140, 0.56),
        (0.115, 0.59),
        (0.095, 0.62),
        (0.0, 0.62),
    ]
    add_loft(bm, _eased_poly_rings(base), mat_idx=iron)
    top = H - 0.30
    post = [(0.0, 0.60)] + [
        (0.078 - 0.026 * (z - 0.62) / (top - 0.62), z) for z in _steps(0.62, top, 0.35)
    ]
    post += [(0.0, top)]
    add_loft(bm, _eased_poly_rings(post), mat_idx=iron)
    for zc in (1.55, H - 1.4):
        r = 0.078 - 0.026 * (zc - 0.62) / (top - 0.62)
        add_ring(
            bm,
            ease_polygon_corners(
                [(r - 0.004, -0.025), (r + 0.022, -0.025), (r + 0.022, 0.025), (r - 0.004, 0.025)],
                0.006,
            ),
            origin=(0.0, 0.0, zc),
            axis=UP,
            segments=round_segments(r + 0.022, error, 16),
            mat_idx=iron,
        )
    finial = [
        (0.0, 0.0),
        (0.075, 0.0),
        (0.075, 0.03),
        (0.05, 0.06),
        (0.03, 0.08),
        (0.045, 0.12),
        (0.045, 0.15),
        (0.025, 0.19),
        (0.008, 0.28),
        (0.0, 0.30),
    ]
    add_lathe_axis(
        bm,
        finial,
        origin=(0.0, 0.0, top),
        axis=UP,
        segments=round_segments(0.075, error, 12),
        mat_idx=iron,
    )

    hang_z = H - 0.42
    for s in sides:
        arm = _bezier(
            (0.0, s * 0.045, H - 0.95),
            (0.0, s * 0.06, H - 0.10),
            (0.0, s * reach, H + 0.02),
            (0.0, s * reach, hang_z + 0.02),
            28,
        )
        add_sweep(
            bm,
            _circle(0.024, round_segments(0.024, error, 10)),
            arm,
            up=X_AXIS,
            end_ease=0.006,
            mat_idx=iron,
        )
        spiral = []
        for k in range(33):
            t = k / 32
            ang = 2.4 * math.pi * t
            rr = 0.17 * (1 - 0.75 * t)
            spiral.append((0.0, s * (0.24 + rr * math.cos(ang)), H - 0.80 + rr * math.sin(ang)))
        add_sweep(
            bm,
            _circle(0.010, round_segments(0.010, error, 8)),
            spiral,
            up=X_AXIS,
            end_ease=0.003,
            mat_idx=iron,
        )
        cx, cy = 0.0, s * reach
        add_lathe_axis(
            bm,
            [(0.0, 0.0), (0.03, 0.0), (0.03, 0.03), (0.018, 0.05), (0.0, 0.05)],
            origin=(cx, cy, hang_z - 0.03),
            axis=UP,
            segments=round_segments(0.03, error, 12),
            mat_idx=iron,
        )
        z0 = hang_z - 0.58
        body = [
            (0.0, 0.0),
            (0.02, 0.0),
            (0.03, 0.03),
            (0.07, 0.07),
            (0.13, 0.11),
            (0.155, 0.13),
            (0.155, 0.15),
            (0.0, 0.15),
        ]
        add_loft(
            bm,
            [[(x + cx, y + cy, z + z0) for x, y, z in r] for r in _eased_poly_rings(body)],
            mat_idx=iron,
        )
        roof = [
            (0.0, 0.40),
            (0.205, 0.40),
            (0.205, 0.42),
            (0.17, 0.45),
            (0.09, 0.51),
            (0.04, 0.54),
            (0.035, 0.55),
            (0.0, 0.55),
        ]
        add_loft(
            bm,
            [[(x + cx, y + cy, z + z0) for x, y, z in r] for r in _eased_poly_rings(roof)],
            mat_idx=iron,
        )
        pane = [(0.0, 0.15), (0.145, 0.15), (0.17, 0.40), (0.0, 0.40)]
        add_loft(
            bm,
            [
                [(x + cx, y + cy, z + z0) for x, y, z in r]
                for r in _eased_poly_rings(pane, ease=0.05)
            ],
            mat_idx=glass,
        )
        for k in range(8):
            ang = 2 * math.pi * k / 8
            ca, sa = math.cos(ang), math.sin(ang)
            add_rod(
                bm,
                (cx + 0.152 * ca, cy + 0.152 * sa, z0 + 0.15),
                (cx + 0.178 * ca, cy + 0.178 * sa, z0 + 0.40),
                0.007,
                segments=round_segments(0.007, error, 6),
                end_ease=0.001,
                mat_idx=iron,
            )


# ---------------------------------------------------------------------------
# Tree grate + guard
# ---------------------------------------------------------------------------


def build_tree_grate(bm, p: Mapping[str, Any], mi: Mapping[str, int]) -> None:
    """Square cast-iron tree grate (frame, concentric rings, radial ribs, trunk ring) with a
    four-post guard and two hoops."""
    s = float(p.get("size", GRATE_S))
    gh = float(p.get("guard_height", 1.40))
    iron = _idx(mi, "iron", "metal")
    frame = ease_polygon_corners(
        [(0.0, 0.0), (0.06, 0.0), (0.06, GRATE_UP), (0.0, GRATE_UP)], 0.004
    )
    add_sweep(
        bm,
        frame,
        rect_path((-s / 2, -s / 2, 0.0), X_AXIS, (0.0, 1.0, 0.0), s, s),
        up=UP,
        closed_path=True,
        mat_idx=iron,
    )
    bar = ease_polygon_corners(
        [(-0.011, 0.0), (0.011, 0.0), (0.011, 0.024), (-0.011, 0.024)], 0.004
    )
    for r in (0.26, 0.36, 0.46):
        add_ring(
            bm,
            [(r + u, z) for u, z in bar],
            origin=(0.0, 0.0, 0.002),
            axis=UP,
            segments=48,
            mat_idx=iron,
        )
    n_rib = 16
    for k in range(n_rib):
        ang = 2 * math.pi * (k + 0.5) / n_rib
        ca, sa = math.cos(ang), math.sin(ang)
        r_out = (s / 2 - 0.05) / max(abs(ca), abs(sa))
        r_in = 0.27
        mid = (r_in + r_out) / 2
        add_rounded_box(
            bm,
            (mid * ca, mid * sa, 0.002 + 0.011),
            ((ca, sa, 0.0), (-sa, ca, 0.0), UP),
            (r_out - r_in, 0.018, 0.022),
            radius=0.004,
            segments=1,
            mat_idx=iron,
        )
    # Guard: four posts on the diagonals, two hoops, ball finials.
    rg = 0.40
    for k in range(4):
        ang = math.pi / 4 + k * math.pi / 2
        x, y = rg * math.cos(ang), rg * math.sin(ang)
        add_rod(
            bm, (x, y, 0.0), (x, y, gh - 0.04), 0.014, segments=12, end_ease=0.002, mat_idx=iron
        )
        add_lathe_axis(
            bm,
            [(0.0, 0.0), (0.04, 0.0), (0.04, 0.006), (0.034, 0.01), (0.0, 0.01)],
            origin=(x, y, GRATE_UP),
            axis=UP,
            segments=12,
            mat_idx=iron,
        )
        add_lathe_axis(
            bm,
            [(0.0, 0.0), (0.022, 0.0), (0.024, 0.012), (0.018, 0.03), (0.022, 0.045), (0.0, 0.06)],
            origin=(x, y, gh - 0.05),
            axis=UP,
            segments=10,
            mat_idx=iron,
        )
    for zh in (0.70, gh - 0.10):
        add_ring(
            bm,
            [(rg + x, z) for x, z in _circle(0.011, 8)],
            origin=(0.0, 0.0, zh),
            axis=UP,
            segments=48,
            mat_idx=iron,
        )


# ---------------------------------------------------------------------------
# Bollard
# ---------------------------------------------------------------------------


def build_bollard(bm, p: Mapping[str, Any], mi: Mapping[str, int]) -> None:
    """Cast-iron cannon bollard: flared base plate with bolt heads, tapered body, collar, crown."""
    h = float(p.get("height", 0.90))
    iron = _idx(mi, "iron", "metal")
    add_lathe_axis(
        bm,
        [
            (0.0, 0.0),
            (0.146, 0.0),
            (0.15, 0.004),
            (0.15, 0.012),
            (0.142, 0.02),
            (0.13, 0.025),
            (0.0, 0.025),
        ],
        origin=(0.0, 0.0, 0.0),
        axis=UP,
        segments=32,
        mat_idx=iron,
    )
    body = [(0.0, 0.025), (0.115, 0.025), (0.10, 0.06), (0.094, 0.12)]
    body += [(0.094 - 0.014 * (z - 0.12) / (h - 0.30), z) for z in _steps(0.16, h - 0.18, 0.1)]
    body += [(0.084, h - 0.14), (0.0, h - 0.14)]
    add_lathe_axis(bm, body, origin=(0.0, 0.0, 0.0), axis=UP, segments=32, mat_idx=iron)
    add_ring(
        bm,
        ease_polygon_corners([(0.078, -0.02), (0.105, -0.02), (0.105, 0.02), (0.078, 0.02)], 0.006),
        origin=(0.0, 0.0, h - 0.24),
        axis=UP,
        segments=32,
        mat_idx=iron,
    )
    crown = [
        (0.0, 0.0),
        (0.094, 0.0),
        (0.098, 0.004),
        (0.098, 0.017),
        (0.092, 0.028),
        (0.088, 0.035),
    ]
    crown += [(0.088 * math.cos(a), 0.035 + 0.105 * math.sin(a)) for a in _steps(0.3, 1.45, 0.2)]
    crown += [(0.0, 0.14)]
    add_lathe_axis(bm, crown, origin=(0.0, 0.0, h - 0.14), axis=UP, segments=32, mat_idx=iron)
    for k in range(8):
        ang = 2 * math.pi * k / 8
        add_lathe_axis(
            bm,
            dome_profile(0.012, 0.008),
            origin=(0.128 * math.cos(ang), 0.128 * math.sin(ang), 0.025),
            axis=UP,
            segments=8,
            mat_idx=iron,
        )


PIECES = {
    "street_bay": build_street_bay,
    "street_lamp": build_street_lamp,
    "tree_grate": build_tree_grate,
    "bollard": build_bollard,
}
UV_SCALE = {"street_bay": 1.0, "street_lamp": 1.0, "tree_grate": 1.0, "bollard": 1.0}
