"""Geometry for kit pieces: wall, floor, ceiling, sash, door leaf, radiator.

Every builder has the signature ``build_<piece>(bm, params, mi)`` where ``mi`` maps a material
role (see ``model.DEFAULT_SLOTS``) to its slot index. Builders only call ``craft_kit`` loft /
sweep helpers, which touch nothing but ``bm.verts.new`` / ``bm.faces.new`` — so the same code
runs in Blender and in the offline metric harness used by the tests.

Frames (asset frame, origin bottom-centre):

* wall — runs along X, centre line at y = 0, room face at -Y;
* floor — top face at z = thickness;
* ceiling — z = 0 is the lowest point (beam soffit / cornice foot), ceiling plane at ``drop``;
* sash / door leaf — opening plane at y = 0, room side -Y.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Mapping, Sequence
from typing import Any

from blender_lib.craft_kit import (
    add_lathe_axis,
    add_loft,
    add_profiled_frame,
    add_ring,
    add_rod,
    add_rounded_box,
    add_screw_head,
    add_sweep,
    ease_polygon_corners,
    molding_profile,
    rect_path,
    rounded_rect_profile,
    subtract_rects,
)
from blender_lib.kits.plaster import (
    DADO_SKIN,
    add_trim,
    add_wall_body,
    chair_rail_section,
    plaster_wave,
    skirting_section,
)

UP = (0.0, 0.0, 1.0)
X_AXIS = (1.0, 0.0, 0.0)
NEG_Y = (0.0, -1.0, 0.0)
POS_Y = (0.0, 1.0, 0.0)
AXES_XYZ = (X_AXIS, POS_Y, UP)
AXES_PANEL = (X_AXIS, UP, POS_Y)  # rounded box in the XZ plane, thickness along Y

ROOM = -1  # walls build with the room toward -Y
LINING_T = 0.030
ARCH_W = 0.070
STEP, DZ = 0.10, 0.05

Pt2 = tuple[float, float]


def _idx(mi: Mapping[str, int], role: str, *fallbacks: str) -> int:
    for r in (role, *fallbacks):
        if r in mi:
            return mi[r]
    return 0


def cut_interval(a: float, b: float, holes: Sequence[tuple[float, float]]) -> list[Pt2]:
    """Pieces of [a, b] left after removing every hole (sorted, >= 5 cm)."""
    out, x = [], a
    for h0, h1 in sorted(holes):
        if h1 <= x or h0 >= b:
            continue
        if h0 - x >= 0.05:
            out.append((x, h0))
        x = max(x, h1)
    if b - x >= 0.05:
        out.append((x, b))
    return out


def _swap(profile: Sequence[Pt2]) -> list[Pt2]:
    return [(t, s) for s, t in profile]


# ---------------------------------------------------------------------------
# Wall
# ---------------------------------------------------------------------------


def lining_section(half_t: float) -> list[Pt2]:
    """Reveal lining: s inward from the reveal, t through the wall toward the room (-Y)."""
    d = 2 * half_t - 0.04
    pts = [
        (0.0, 0.0),
        (LINING_T, 0.0),
        (LINING_T, 0.050),
        (0.055, 0.052),  # rebate / stop the sash closes against
        (0.056, 0.070),
        (LINING_T, 0.072),
        (LINING_T - 0.002, d),
        (0.0, d),
    ]
    return ease_polygon_corners(pts, 0.0018)


def architrave_section() -> list[Pt2]:
    """s = 0 outer edge -> ARCH_W (reveal side); t = projection from the wall face."""
    pts = [(0.0, 0.0), (ARCH_W, 0.0), (ARCH_W, 0.012)]
    for k in range(1, 8):  # bead on the reveal edge
        a = (math.pi / 2) * k / 8
        pts.append((ARCH_W - 0.008 + 0.008 * math.cos(a), 0.012 + 0.008 * math.sin(a)))
    pts += [(ARCH_W - 0.014, 0.020), (0.026, 0.024)]
    for k in range(1, 8):  # ogee rising to the back band
        u = k / 8
        pts.append((0.026 - 0.012 * u, 0.024 + 0.006 * (0.5 - 0.5 * math.cos(math.pi * u))))
    for k in range(0, 6):  # rounded back band
        a = (math.pi / 2) * k / 5
        pts.append((0.006 - 0.006 * math.sin(a), 0.024 + 0.006 * math.cos(a)))
    return ease_polygon_corners(pts, 0.0008)


def window_board_section(half_t: float) -> list[Pt2]:
    """Path +X, up Z: s -> -Y (into the room), t = height. Rounded nosing."""
    back, front, t = -0.08, half_t + 0.055, 0.035
    pts = [(back, 0.0), (front - 0.018, 0.0)]
    for k in range(9):
        a = -math.pi / 2 + math.pi * k / 8
        pts.append((front - 0.018 + 0.018 * math.cos(a), t / 2 + t / 2 * math.sin(a)))
    pts.append((back, t))
    return ease_polygon_corners(pts, 0.0015)


def _architrave(
    bm, x0: float, x1: float, z_foot: float, head: float, y: float, side: int, mat: int
):
    """Three-sided architrave on the face at ``y``; ``side`` -1 = room (-Y) face, +1 = back."""
    xo0, xo1, zo = x0 - ARCH_W, x1 + ARCH_W, head + ARCH_W
    if side < 0:
        path = [(xo0, y, z_foot), (xo0, y, zo), (xo1, y, zo), (xo1, y, z_foot)]
    else:
        path = [(xo1, y, z_foot), (xo1, y, zo), (xo0, y, zo), (xo0, y, z_foot)]
    add_sweep(bm, architrave_section(), path, up=(0.0, float(side), 0.0), mat_idx=mat)
    if z_foot <= 1e-6:  # plinth blocks the architrave dies onto
        for xc in (xo0 + ARCH_W / 2, xo1 - ARCH_W / 2):
            add_rounded_box(
                bm,
                (xc, y + side * 0.016, 0.10),
                AXES_XYZ,
                (ARCH_W + 0.014, 0.032, 0.20),
                radius=0.004,
                mat_idx=mat,
            )


def _drip_sill(bm, x0: float, x1: float, z: float, half_t: float, mat: int) -> None:
    """Weathered sill on the outside face (+Y): path runs -X so the projection s points +Y."""
    prof = molding_profile("drip_sill", 0.060, 0.050, samples=6)
    n = max(2, round((x1 - x0) / 0.3))
    path = [(x1 + 0.06 - (x1 - x0 + 0.12) * k / n, half_t - 0.001, z - 0.050) for k in range(n + 1)]
    add_sweep(bm, prof, path, up=UP, end_ease=0.004, mat_idx=mat)


def _opening_joinery(bm, op: Mapping[str, Any], half_t: float, back: str, mi) -> None:
    trim = _idx(mi, "trim", "plaster")
    plaster = _idx(mi, "plaster")
    w, x = float(op["width"]), float(op["at"])
    x0, x1 = x - w / 2, x + w / 2
    sill, head = float(op["sill"]), float(op["head"])
    yf_room = -half_t - DADO_SKIN + 0.001
    yf_back = half_t + (DADO_SKIN if back == "interior" else 0.0) - 0.001
    if op["kind"] == "window":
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
        _architrave(bm, x0, x1, sill + 0.035, head, yf_room, -1, trim)
        hw = w / 2 + ARCH_W + 0.030
        xs = [x - hw + 2 * hw * k / 12 for k in range(13)]
        add_sweep(
            bm,
            window_board_section(half_t),
            [(px, 0.0, sill) for px in xs],
            up=UP,
            end_ease=0.004,
            mat_idx=trim,
        )
        add_trim(
            bm,
            molding_profile("cove", 0.020, 0.040, samples=6),
            x - hw + 0.030,
            x + hw - 0.030,
            -half_t - DADO_SKIN,
            sill - 0.040,
            ROOM,
            mat_idx=trim,
        )
        if back == "interior":
            _architrave(bm, x0, x1, sill, head, yf_back, +1, trim)
        else:
            _drip_sill(bm, x0, x1, sill, half_t, plaster)
    else:  # door / plain opening: three-sided lining, architraves on both faces
        o, h = (x0, half_t - 0.02, 0.0), head
        add_sweep(
            bm,
            lining_section(half_t),
            [o, (x0, o[1], h), (x1, o[1], h), (x1, o[1], 0.0)],
            up=NEG_Y,
            mat_idx=trim,
        )
        _architrave(bm, x0, x1, 0.0, head, yf_room, -1, trim)
        _architrave(bm, x0, x1, 0.0, head, yf_back, +1, trim)
        add_rounded_box(  # hardwood threshold
            bm,
            (x, 0.0, 0.006),
            AXES_XYZ,
            (w - 2 * LINING_T, 2 * half_t - 0.03, 0.012),
            radius=0.003,
            mat_idx=trim,
        )


def _dado_skin(bm, spans: Sequence[Pt2], half_t: float, dado_h: float, mat: int) -> None:
    """Paint coat on the back face (+Y): path runs -X so s points +Y."""
    sec = [(0.0, 0.0), (DADO_SKIN + 0.001, 0.0), (DADO_SKIN + 0.001, dado_h), (0.0, dado_h)]
    for a, b in spans:
        n = max(2, round((b - a) / 0.3))
        path = [(b - (b - a) * k / n, half_t - 0.001 + plaster_wave(b), 0.0) for k in range(n + 1)]
        add_sweep(bm, sec, path, up=UP, mat_idx=mat)


# Wall fixtures: positions come from the planner (enclosure._plan_fixtures); all metal role.
VENT_W, VENT_H = 0.230, 0.150  # 9 x 6 in cast-iron air brick
CONDUIT_R = 0.0095


def _vent(bm, x: float, z: float, yr: float, mat: int) -> None:
    """Cast-iron ventilator grille: moulded frame, six louvres, two fixing screws."""
    sec = ease_polygon_corners(
        [(0.0, 0.0), (0.020, 0.0), (0.020, 0.005), (0.013, 0.010), (0.0, 0.011)], 0.0008
    )
    add_profiled_frame(
        bm, (x - VENT_W / 2, yr, z - VENT_H / 2), X_AXIS, UP, VENT_W, VENT_H, sec, mat_idx=mat
    )
    inner_w, inner_h = VENT_W - 0.034, VENT_H - 0.034
    for k in range(6):
        zc = z - inner_h / 2 + inner_h * (k + 0.5) / 6
        add_rounded_box(
            bm, (x, yr - 0.005, zc), AXES_XYZ, (inner_w, 0.008, 0.009), radius=0.0015, mat_idx=mat
        )
    for sx in (-1, 1):
        add_screw_head(
            bm,
            (x + sx * (VENT_W / 2 - 0.010), yr - 0.011, z),
            NEG_Y,
            0.0035,
            segments=8,
            mat_idx=mat,
        )


def _round_box(
    bm, x: float, z: float, yr: float, mat: int, *, r: float = 0.034, d: float = 0.030
) -> None:
    """Round conduit box (end / tee) with a screwed lid."""
    prof = [
        (0.0, 0.0),
        (r, 0.0),
        (r + 0.001, 0.004),
        (r + 0.001, d - 0.006),
        (r - 0.003, d),
        (0.0, d + 0.002),
    ]
    add_lathe_axis(bm, prof, origin=(x, yr, z), axis=NEG_Y, segments=20, mat_idx=mat)
    add_screw_head(bm, (x, yr - d - 0.002, z), NEG_Y, 0.004, segments=8, mat_idx=mat)


def _switch(bm, x: float, z: float, yr: float, mat: int) -> None:
    """Surface tumbler switch: back box, cover plate, dolly, two screws."""
    add_rounded_box(
        bm,
        (x, yr - 0.0175, z),
        AXES_XYZ,
        (0.080, 0.035, 0.120),
        radius=0.006,
        segments=3,
        mat_idx=mat,
    )
    yp = yr - 0.037
    add_rounded_box(bm, (x, yp, z), AXES_XYZ, (0.088, 0.004, 0.128), radius=0.0015, mat_idx=mat)
    add_lathe_axis(
        bm,
        [(0.0, 0.0), (0.014, 0.0), (0.012, 0.006), (0.0, 0.008)],
        origin=(x, yp - 0.002, z),
        axis=NEG_Y,
        segments=16,
        mat_idx=mat,
    )
    add_rod(
        bm, (x, yp - 0.008, z), (x, yp - 0.022, z + 0.010), 0.0042, 0.0032, segments=10, mat_idx=mat
    )
    for dz in (-0.045, 0.045):
        add_screw_head(bm, (x, yp - 0.002, z + dz), NEG_Y, 0.0035, segments=8, mat_idx=mat)


def _socket(bm, x: float, z: float, yr: float, mat: int) -> None:
    """Round-pin surface socket: turned body, three pin bushes, fixing screw."""
    prof = [(0.0, 0.0), (0.042, 0.0), (0.043, 0.005), (0.040, 0.024), (0.031, 0.033), (0.0, 0.035)]
    add_lathe_axis(bm, prof, origin=(x, yr, z), axis=NEG_Y, segments=24, mat_idx=mat)
    yf = yr - 0.035
    for px, pz in ((-0.011, -0.006), (0.011, -0.006), (0.0, 0.013)):
        add_screw_head(
            bm, (x + px, yf, z + pz), NEG_Y, 0.0045, height=0.0015, segments=10, mat_idx=mat
        )
    add_screw_head(bm, (x, yf, z - 0.022), NEG_Y, 0.003, segments=8, mat_idx=mat)


def _wall_fixtures(bm, fx: Mapping[str, Any], half_t: float, dado_h: float, mi) -> None:
    mat = _idx(mi, "metal", "trim", "plaster")

    def face(z: float) -> float:
        return -half_t - (DADO_SKIN if dado_h and z < dado_h else 0.0) - 0.0015

    for v in fx.get("vents") or []:
        _vent(bm, float(v["at"]), float(v["z"]), face(float(v["z"])), mat)
    conduit = fx.get("conduit") or {}
    zc = float(conduit.get("z", 0.0))
    yr = face(zc)
    yc = yr - CONDUIT_R - 0.001
    for a, b in conduit.get("runs") or []:
        a, b = float(a), float(b)
        add_rod(bm, (a, yc, zc), (b, yc, zc), CONDUIT_R, segments=12, end_ease=0.001, mat_idx=mat)
        for xe in (a, b):
            _round_box(bm, xe, zc, yr, mat)
        n = max(1, round((b - a) / 0.75))
        for k in range(1, n):  # spacer-bar saddles
            xs = a + (b - a) * k / n
            add_rounded_box(
                bm,
                (xs, yc - CONDUIT_R + 0.001, zc),
                AXES_XYZ,
                (0.016, 0.003, 0.040),
                radius=0.001,
                mat_idx=mat,
            )
            for dz in (-0.024, 0.024):
                add_screw_head(bm, (xs, yr, zc + dz), NEG_Y, 0.003, segments=8, mat_idx=mat)
    for sw in fx.get("switches") or []:
        x, z = float(sw["at"]), float(sw["z"])
        ys = face(z)
        _switch(bm, x, z, ys, mat)
        if sw.get("drop") and zc > z + 0.10:
            _round_box(bm, x, zc, yr, mat)
            add_rod(
                bm,
                (x, ys - CONDUIT_R - 0.001, zc - 0.034),
                (x, ys - CONDUIT_R - 0.001, z + 0.060),
                CONDUIT_R,
                segments=12,
                mat_idx=mat,
            )
    for so in fx.get("sockets") or []:
        z = float(so["z"])
        _socket(bm, float(so["at"]), z, face(z), mat)


def build_wall(bm, p: Mapping[str, Any], mi: Mapping[str, int]) -> None:
    length, height, t = float(p["length"]), float(p["height"]), float(p["thickness"])
    half_t = t / 2
    ops: list[Mapping[str, Any]] = list(p.get("openings") or [])
    dado_h = p.get("dado_h") or 0.0
    trims = list(p.get("trims") or [])
    back = str(p.get("back_finish", "plain"))
    phase = 0.37 * float(p.get("seed", 1))
    plaster = _idx(mi, "plaster")
    dado = _idx(mi, "dado", "plaster")
    trim = _idx(mi, "trim", "plaster")
    paint = dado if dado_h else trim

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
            ROOM,
            plaster_idx=plaster,
            dado_idx=dado,
            dado_h=dado_h,
            phase=phase,
            z_bottom=max(0.0, z0 - 0.004) if z0 > 0 else 0.0,
            step=STEP,
            dz=DZ,
        )
    for op in ops:
        _opening_joinery(bm, op, half_t, back, mi)
    _wall_fixtures(bm, p.get("fixtures") or {}, half_t, float(dado_h or 0.0), mi)

    a, b = (float(v) for v in p.get("inner", (-length / 2, length / 2)))
    margin = ARCH_W + 0.012
    floor_holes = [(h[0] - margin, h[1] + margin) for h in holes if h[2] < 0.12]
    yf = ROOM * (half_t + (DADO_SKIN if dado_h else 0.0))
    if "skirting" in trims:
        for s0, s1 in cut_interval(a, b, floor_holes):
            add_trim(bm, skirting_section(), s0, s1, yf, 0.0, ROOM, mat_idx=paint, phase=phase)
    if "chair_rail" in trims and dado_h:
        rail_holes = [
            (h[0] - margin - 0.03, h[1] + margin + 0.03) for h in holes if h[2] < dado_h + 0.06
        ]
        for s0, s1 in cut_interval(a, b, rail_holes):
            add_trim(
                bm,
                chair_rail_section(),
                s0,
                s1,
                yf,
                dado_h - 0.030,
                ROOM,
                mat_idx=paint,
                phase=phase,
            )
    pr_z = p.get("picture_rail_z")
    if "picture_rail" in trims and pr_z:
        pr_holes = [(h[0] - margin, h[1] + margin) for h in holes if h[3] + ARCH_W > pr_z - 0.03]
        for s0, s1 in cut_interval(a, b, pr_holes):
            add_trim(
                bm,
                molding_profile("ovolo", 0.016, 0.030, samples=6),
                s0,
                s1,
                ROOM * half_t,
                float(pr_z),
                ROOM,
                mat_idx=plaster,
                phase=phase,
            )
    if back == "interior":
        spans = cut_interval(a, b, floor_holes)
        if dado_h:
            _dado_skin(bm, spans, half_t, dado_h, dado)
        yb = half_t + (DADO_SKIN if dado_h else 0.0)
        for s0, s1 in spans:
            if "skirting" in trims:
                add_trim(bm, skirting_section(), s0, s1, yb, 0.0, +1, mat_idx=paint, phase=phase)
        if "chair_rail" in trims and dado_h:
            rail_holes = [
                (h[0] - margin - 0.03, h[1] + margin + 0.03) for h in holes if h[2] < dado_h + 0.06
            ]
            for s0, s1 in cut_interval(a, b, rail_holes):
                add_trim(
                    bm,
                    chair_rail_section(),
                    s0,
                    s1,
                    yb,
                    dado_h - 0.030,
                    +1,
                    mat_idx=paint,
                    phase=phase,
                )


# ---------------------------------------------------------------------------
# Floor
# ---------------------------------------------------------------------------


def _board_section(w: float, t: float, cup: float) -> list[Pt2]:
    """Path +Y with up Z: s across the board, t = height. Cupped face, eased arrises."""
    hw = w / 2
    pts = [
        (-hw + 0.004, 0.0),
        (hw - 0.004, 0.0),
        (hw, 0.004),
        (hw, t - 0.004),
        (hw - 0.0012, t - 0.0010),
    ]
    for k in range(1, 8):  # cupped face: edges a fraction higher than the middle
        u = k / 8
        s = hw - 0.0025 - (w - 0.005) * u
        pts.append((s, t - cup * (1.0 - (2 * u - 1) ** 2)))
    pts += [(-hw + 0.0012, t - 0.0010), (-hw, t - 0.004), (-hw, 0.004)]
    return ease_polygon_corners(pts, 0.0009)


def _floor_plank(bm, p, mi) -> None:
    wx, dy, ft = float(p["width"]), float(p["depth"]), float(p["thickness"])
    board_w = float(p.get("board_w", 0.12))
    board_t, seam = 0.022, 0.003
    sub_t = ft - board_t
    mat = _idx(mi, "floor_plank")
    add_rounded_box(bm, (0.0, 0.0, sub_t / 2), AXES_XYZ, (wx, dy, sub_t), radius=0.004, mat_idx=mat)
    n = max(1, round(wx / board_w))
    bw = wx / n
    prof_cache: dict[int, list[Pt2]] = {}

    def board(x: float, y0: float, y1: float, seed: int) -> None:
        k = max(3, round((y1 - y0) / 0.9))
        lift = 0.0003 * math.sin(seed * 1.7)
        path = [
            (
                x,
                y0 + (y1 - y0) * i / k,
                sub_t
                + lift
                + 0.0004 * math.sin((y0 + (y1 - y0) * i / k) * 2.3 + seed * 0.9)
                + 0.0006,
            )
            for i in range(k + 1)
        ]
        ck = seed % 3
        if ck not in prof_cache:
            prof_cache[ck] = _board_section(bw - seam, board_t, 0.0005 + 0.0003 * ck)
        add_sweep(bm, prof_cache[ck], path, up=UP, end_ease=0.0018, mat_idx=mat)
        for y in (y0 + 0.035, y1 - 0.035):  # cut-nail heads at each board end
            z = path[0][2] + board_t - 0.0008
            for sx in (-1.0, 1.0):
                add_screw_head(
                    bm,
                    (x + sx * bw * 0.45, y, z),
                    UP,
                    0.0026,
                    height=0.0008,
                    segments=6,
                    mat_idx=mat,
                )

    for ix in range(n):
        x = -wx / 2 + (ix + 0.5) * bw
        y = -dy / 2
        seed = 3 * ix
        # Random-length boards (2.4–4.2 m) with staggered butt joints.
        while y < dy / 2 - 1e-6:
            run = 2.4 + 1.8 * ((ix * 7 + seed * 3) % 11) / 10
            if y == -dy / 2:
                run *= 0.35 + 0.6 * ((ix * 5) % 7) / 6
            y1 = min(dy / 2, y + run)
            if dy / 2 - y1 < 0.6:
                y1 = dy / 2
            board(x, y + seam / 2, y1 - seam / 2, seed)
            y, seed = y1, seed + 1


def _slab_panel(
    bm,
    cx: float,
    cy: float,
    sx: float,
    sy: float,
    z0: float,
    t: float,
    mat: int,
    *,
    lift: float = 0.0,
    ease: float = 0.003,
    segments: int = 2,
) -> None:
    edge = [(ease, 0.0), (0.0, ease), (0.0, t - ease)]
    for k in range(1, 5):  # ground arris: a quarter round on the top edge
        a = (math.pi / 2) * k / 4
        edge.append((ease * 1.2 * (1 - math.cos(a)), t - ease + ease * math.sin(a)))
    rings = []
    for inset, z in edge:
        loop = rounded_rect_profile(
            sx - 2 * inset, sy - 2 * inset, max(1e-3, 0.004 - inset), segments=segments
        )
        rings.append([(cx + x, cy + y, z0 + z + lift) for x, y in loop])
    add_loft(bm, rings, mat_idx=mat)


def _grid_cells(wx: float, dy: float, cell: float) -> tuple[list[float], list[float]]:
    nx, ny = max(1, round(wx / cell)), max(1, round(dy / cell))
    xs = [-wx / 2 + wx * i / nx for i in range(nx + 1)]
    ys = [-dy / 2 + dy * j / ny for j in range(ny + 1)]
    return xs, ys


def _floor_terrazzo(bm, p, mi) -> None:
    """Cast-in-place terrazzo: a border band round the room, the field cut into ground panels
    by brass divider strips set flush in the joints."""
    wx, dy, ft = float(p["width"]), float(p["depth"]), float(p["thickness"])
    cell = float(p.get("grid", 1.2))
    border = float(p.get("border", 0.18))
    top_t, gap = 0.020, 0.004
    mat, strip = _idx(mi, "floor_terrazzo"), _idx(mi, "strip", "floor_terrazzo")
    base_t = ft - top_t
    add_rounded_box(
        bm, (0.0, 0.0, base_t / 2), AXES_XYZ, (wx, dy, base_t), radius=0.004, mat_idx=mat
    )
    sec = ease_polygon_corners(
        [(-0.0012, 0.0), (0.0012, 0.0), (0.0012, top_t), (-0.0012, top_t)], 0.0004
    )
    fx, fy = wx, dy
    if border > 0 and wx > 4 * border and dy > 4 * border:
        fx, fy = wx - 2 * border, dy - 2 * border
        for cx, cy, sx, sy in (
            (0.0, (dy - border) / 2, wx, border),
            (0.0, -(dy - border) / 2, wx, border),
            ((wx - border) / 2, 0.0, border, fy),
            (-(wx - border) / 2, 0.0, border, fy),
        ):
            _slab_panel(
                bm, cx, cy, sx - gap, sy - gap, base_t, top_t - 0.0004, mat, ease=0.0015, segments=4
            )
        add_sweep(  # brass ring between border and field
            bm,
            sec,
            rect_path((-fx / 2, -fy / 2, base_t), X_AXIS, POS_Y, fx, fy),
            up=UP,
            closed_path=True,
            mat_idx=strip,
        )
    xs, ys = _grid_cells(fx, fy, cell)
    for i in range(len(xs) - 1):
        for j in range(len(ys) - 1):
            lift = 0.0004 * math.sin(i * 1.3 + j * 2.1)  # hand-ground: panels not quite flush
            _slab_panel(
                bm,
                (xs[i] + xs[i + 1]) / 2,
                (ys[j] + ys[j + 1]) / 2,
                xs[i + 1] - xs[i] - gap,
                ys[j + 1] - ys[j] - gap,
                base_t,
                top_t - 0.0004,
                mat,
                lift=lift,
                ease=0.0015,
                segments=6,
            )
    for x in xs[1:-1]:
        add_sweep(bm, sec, [(x, ys[0], base_t), (x, ys[-1], base_t)], up=UP, mat_idx=strip)
    for y in ys[1:-1]:
        add_sweep(bm, sec, [(xs[-1], y, base_t), (xs[0], y, base_t)], up=UP, mat_idx=strip)


def _floor_concrete(bm, p, mi) -> None:
    wx, dy, ft = float(p["width"]), float(p["depth"]), float(p["thickness"])
    cell = float(p.get("grid", 2.4))
    mat = _idx(mi, "floor_concrete")
    top_t = 0.04
    add_rounded_box(
        bm, (0.0, 0.0, (ft - top_t) / 2), AXES_XYZ, (wx, dy, ft - top_t), radius=0.004, mat_idx=mat
    )
    xs, ys = _grid_cells(wx, dy, cell)
    for i in range(len(xs) - 1):
        for j in range(len(ys) - 1):
            lift = 0.0012 * math.sin(i * 2.7 + j * 1.1)  # slab curl at the saw cuts
            _slab_panel(
                bm,
                (xs[i] + xs[i + 1]) / 2,
                (ys[j] + ys[j + 1]) / 2,
                xs[i + 1] - xs[i] - 0.006,
                ys[j + 1] - ys[j] - 0.006,
                ft - top_t,
                top_t - 0.0015,
                mat,
                lift=lift,
                ease=0.004,
            )


def _floor_tile(bm, p, mi) -> None:
    wx, dy, ft = float(p["width"]), float(p["depth"]), float(p["thickness"])
    tile = float(p.get("tile", 0.30))
    joint = 0.004
    mat, grout = _idx(mi, "floor_tile"), _idx(mi, "grout", "floor_tile")
    bed_t = ft - 0.010
    add_rounded_box(
        bm, (0.0, 0.0, bed_t / 2), AXES_XYZ, (wx, dy, bed_t), radius=0.003, mat_idx=grout
    )
    xs, ys = _grid_cells(wx, dy, tile)
    for i in range(len(xs) - 1):
        for j in range(len(ys) - 1):
            lift = 0.0005 * math.sin(i * 12.9898 + j * 78.233)
            add_rounded_box(
                bm,
                ((xs[i] + xs[i + 1]) / 2, (ys[j] + ys[j + 1]) / 2, bed_t - 0.002 + 0.006 + lift),
                AXES_XYZ,
                (xs[i + 1] - xs[i] - joint, ys[j + 1] - ys[j] - joint, 0.012),
                radius=0.002,
                mat_idx=mat,
            )


FLOOR_BUILDERS: dict[str, Callable[..., None]] = {
    "plank": _floor_plank,
    "terrazzo": _floor_terrazzo,
    "concrete": _floor_concrete,
    "tile": _floor_tile,
}


def build_floor(bm, p: Mapping[str, Any], mi: Mapping[str, int]) -> None:
    FLOOR_BUILDERS[str(p.get("kind", "plank"))](bm, p, mi)


# ---------------------------------------------------------------------------
# Ceiling
# ---------------------------------------------------------------------------


def _cornice_section() -> list[Pt2]:
    """s = projection from the wall, t = height: cove under an ogee top member."""
    cove = molding_profile("cove", 0.070, 0.060, samples=12)
    top = [(s, t + 0.058) for s, t in molding_profile("ogee", 0.090, 0.032, samples=10)]
    pts = [p for p in cove if p[1] < 0.058] + [p for p in top if p[1] > 0.058]
    pts = [(0.0, 0.0)] + [p for p in pts if p[0] > 1e-6] + [(0.0, 0.090)]
    return ease_polygon_corners(pts, 0.0008)


def _beam_section(bw: float, depth: float) -> list[Pt2]:
    """s across the beam, t up from the soffit; eased arrises, coved bed mould into the slab."""
    hw = bw / 2
    pts = [(-hw + 0.012, 0.0), (hw - 0.012, 0.0), (hw, 0.012), (hw, depth - 0.035)]
    for k in range(1, 7):
        a = (math.pi / 2) * k / 6
        pts.append((hw + 0.030 * (1 - math.cos(a)), depth - 0.035 + 0.035 * math.sin(a)))
    pts += [(hw + 0.030, depth + 0.004), (-hw - 0.030, depth + 0.004)]
    for k in range(5, -1, -1):
        a = (math.pi / 2) * k / 6
        pts.append((-hw - 0.030 * (1 - math.cos(a)), depth - 0.035 + 0.035 * math.sin(a)))
    pts += [(-hw, 0.012)]
    return ease_polygon_corners(pts, 0.0015)


def build_ceiling(bm, p: Mapping[str, Any], mi: Mapping[str, int]) -> None:
    wx, dy = float(p["width"]), float(p["depth"])
    slab_t, drop = float(p.get("slab_t", 0.12)), float(p.get("drop", 0.09))
    ceil = _idx(mi, "ceiling")
    beam = _idx(mi, "beam", "ceiling")
    add_rounded_box(
        bm, (0.0, 0.0, drop + slab_t / 2), AXES_XYZ, (wx, dy, slab_t), radius=0.004, mat_idx=ceil
    )
    sides = list(p.get("cornice_sides") or [])
    cz = drop - 0.090
    if len(sides) == 4:
        add_sweep(
            bm,
            _cornice_section(),
            rect_path((-wx / 2, -dy / 2, cz), X_AXIS, POS_Y, wx, dy),
            up=UP,
            closed_path=True,
            mat_idx=ceil,
        )
    else:  # open runs: the path direction keeps the projection pointing into the room
        runs = {
            "north": [(-wx / 2, dy / 2, cz), (wx / 2, dy / 2, cz)],
            "south": [(wx / 2, -dy / 2, cz), (-wx / 2, -dy / 2, cz)],
            "east": [(wx / 2, dy / 2, cz), (wx / 2, -dy / 2, cz)],
            "west": [(-wx / 2, -dy / 2, cz), (-wx / 2, dy / 2, cz)],
        }
        for side in sides:
            a, b = runs[side]
            add_sweep(bm, _cornice_section(), [a, b], up=UP, end_ease=0.004, mat_idx=ceil)
    bays: list[tuple[float, float, float, float]] = []  # (x0, x1, y0, y1) plaster fields
    edge = 0.10 if sides else 0.0
    if p.get("kind") == "beamed":
        depth = float(p.get("beam_depth", 0.30))
        bw = float(p.get("beam_w", 0.24))
        spacing = float(p.get("spacing", 2.4))
        along_x = wx <= dy  # beams span the short way
        span, run = (wx, dy) if along_x else (dy, wx)
        n = max(1, round(run / spacing) - 1)
        sec = _beam_section(bw, depth)
        z0 = drop - depth  # beam soffit; corbels hang CORBEL_H below it, down to z = 0
        cuts = [-run / 2 + edge]
        for k in range(n):
            c = -run / 2 + run * (k + 1) / (n + 1)
            cuts += [c - bw / 2 - 0.03, c + bw / 2 + 0.03]
            if along_x:
                path = [(-span / 2 + span * i / 8, c, z0) for i in range(9)]
            else:
                path = [(c, span / 2 - span * i / 8, z0) for i in range(9)]
            add_sweep(bm, sec, path, up=UP, mat_idx=beam)
            for end in (-1.0, 1.0):  # moulded corbels under the beam ends
                e = end * (span / 2 - 0.09)
                ctr = (e, c, z0 - 0.06) if along_x else (c, e, z0 - 0.06)
                size = (0.18, bw - 0.03, 0.12) if along_x else (bw - 0.03, 0.18, 0.12)
                add_rounded_box(bm, ctr, AXES_XYZ, size, radius=0.012, segments=3, mat_idx=beam)
        cuts.append(run / 2 - edge)
        for i in range(0, len(cuts), 2):
            a, b = cuts[i], cuts[i + 1]
            bays.append(
                (-span / 2 + edge, span / 2 - edge, a, b)
                if along_x
                else (a, b, -span / 2 + edge, span / 2 - edge)
            )
    else:
        bays.append((-wx / 2 + edge, wx / 2 - edge, -dy / 2 + edge, dy / 2 - edge))
    # Plaster fields: an ogee panel mould inset from the edges, and a rose (with a pendant
    # hook) where each light hangs.
    mould = _swap(molding_profile("ogee", 0.020, 0.045, samples=8))
    inset = 0.22
    for x0, x1, y0, y1 in bays:
        fw, fd = x1 - x0 - 2 * inset, y1 - y0 - 2 * inset
        if fw > 0.4 and fd > 0.4:
            add_profiled_frame(
                bm, (x0 + inset, y1 - inset, drop), X_AXIS, NEG_Y, fw, fd, mould, mat_idx=ceil
            )
    roses = p.get("roses")
    if roses is None:
        roses = []
        for x0, x1, y0, y1 in bays:
            bw_, bd_ = x1 - x0, y1 - y0
            n = max(1, round(max(bw_, bd_) / 3.2))
            for i in range(n):
                if bw_ > bd_:
                    roses.append((x0 + bw_ * (i + 0.5) / n, (y0 + y1) / 2))
                else:
                    roses.append(((x0 + x1) / 2, y0 + bd_ * (i + 0.5) / n))
    prof = [(0.0, 0.0), (0.012, 0.0)]
    prof += [
        (0.012 + 0.018 * k / 4, 0.002 + 0.004 * math.sin(math.pi / 2 * k / 4)) for k in range(1, 5)
    ]
    prof += [
        (0.03 + 0.06 * k / 4, 0.006 + 0.004 * k / 4 + 0.002 * math.sin(math.pi * k / 4))
        for k in range(1, 5)
    ]
    prof += [
        (0.09 + 0.07 * k / 4, 0.010 + 0.006 * k / 4 - 0.0015 * math.sin(math.pi * k / 2))
        for k in range(1, 5)
    ]
    prof += [(0.175, 0.018), (0.19, 0.020), (0.198, 0.025), (0.20, 0.028), (0.0, 0.030)]
    for rx, ry in roses:
        add_lathe_axis(
            bm,
            [(r, drop - t) for r, t in prof],
            origin=(rx, ry, 0.0),
            axis=UP,
            segments=40,
            mat_idx=ceil,
        )
        # Pendant hook: turned boss, eye.
        add_lathe_axis(
            bm,
            [
                (0.0, 0.0),
                (0.016, 0.0),
                (0.016, 0.010),
                (0.010, 0.020),
                (0.006, 0.026),
                (0.0, 0.028),
            ],
            origin=(rx, ry, drop - 0.030),
            axis=(0.0, 0.0, -1.0),
            segments=16,
            mat_idx=ceil,
        )
        add_rod(
            bm, (rx, ry, drop - 0.056), (rx, ry, drop - 0.085), 0.0035, segments=10, mat_idx=ceil
        )


# ---------------------------------------------------------------------------
# Sash window
# ---------------------------------------------------------------------------

FRAME_W, FRAME_D = 0.050, 0.050
LEAF_W, LEAF_D = 0.045, 0.040


def _frame_section() -> list[Pt2]:
    pts = [
        (0.0, 0.0),
        (FRAME_W, 0.0),
        (FRAME_W, 0.018),
        (FRAME_W - 0.014, 0.020),
        (FRAME_W - 0.014, FRAME_D),
        (0.0, FRAME_D),
    ]
    return ease_polygon_corners(pts, 0.0015)


def _leaf_section() -> list[Pt2]:
    """s inward from the leaf edge, t toward the room: glass rebate out, ovolo sticking in."""
    pts = [
        (0.0, 0.0),
        (LEAF_W - 0.012, 0.0),
        (LEAF_W - 0.012, 0.012),
        (LEAF_W, 0.014),
        (LEAF_W, 0.026),
    ]
    for k in range(1, 7):
        a = (math.pi / 2) * k / 6
        pts.append((LEAF_W - 0.012 * (1 - math.cos(a)), 0.026 + 0.012 * math.sin(a)))
    pts += [(LEAF_W - 0.012, LEAF_D), (0.0, LEAF_D)]
    return ease_polygon_corners(pts, 0.0010)


def _bar_section() -> list[Pt2]:
    """Glazing bar (symmetric about s = 0): fillets either side of a moulded nose, room side."""
    pts = [(-0.006, 0.0), (0.006, 0.0), (0.006, 0.018)]
    for k in range(1, 7):
        a = (math.pi / 2) * k / 6
        pts.append((0.006 + 0.004 * math.sin(a), 0.018 + 0.004 * (1 - math.cos(a))))
    pts += [(0.010, 0.026)]
    for k in range(1, 8):
        a = math.pi * k / 8
        pts.append((0.010 * math.cos(a), 0.026 + 0.006 * math.sin(a)))
    pts += [(-0.010, 0.026)]
    for k in range(5, -1, -1):
        a = (math.pi / 2) * k / 6
        pts.append((-0.006 - 0.004 * math.sin(a), 0.018 + 0.004 * (1 - math.cos(a))))
    return ease_polygon_corners(pts, 0.0006)


def _putty_section() -> list[Pt2]:
    """Bevelled glazing putty: s along the glass from the rebate, t out from the glass."""
    pts = [(0.0, 0.0), (0.011, 0.0)]
    for k in range(1, 5):  # struck slightly hollow
        a = (math.pi / 2) * k / 5
        pts.append(
            (
                0.011 - 0.011 * math.sin(a) * 0.96,
                0.009 * (1 - math.cos(a)) + 0.0012 * math.sin(2 * a),
            )
        )
    pts.append((0.0, 0.009))
    return ease_polygon_corners(pts, 0.0005)


def _putty(bm, x0: float, x1: float, z0: float, z1: float, y: float, mat: int) -> None:
    """Putty fillet round one pane on the outside face (+Y), corners slightly rounded."""
    loop = rounded_rect_profile(x1 - x0, z1 - z0, 0.004, segments=3)
    cx, cz = (x0 + x1) / 2, (z0 + z1) / 2
    path = [(cx + px, y, cz + pz) for px, pz in reversed(loop)]
    add_sweep(bm, _putty_section(), path, up=POS_Y, closed_path=True, mat_idx=mat)


def _glazed_leaf(
    bm, x0: float, x1: float, z0: float, z1: float, mi, *, hinge: int, pane: float = 0.42
) -> None:
    """One sash leaf filling [x0, x1] x [z0, z1]; ``hinge`` -1 / +1 = hinge side, 0 = hopper."""
    wood, glass, metal = _idx(mi, "trim"), _idx(mi, "glass", "trim"), _idx(mi, "metal", "trim")
    g = 0.003
    lw, lh = x1 - x0 - 2 * g, z1 - z0 - 2 * g
    y_out = LEAF_D / 2
    add_profiled_frame(
        bm, (x0 + g, y_out, z0 + g), X_AXIS, UP, lw, lh, _leaf_section(), mat_idx=wood
    )
    ix0, ix1 = x0 + g + LEAF_W - 0.012, x1 - g - LEAF_W + 0.012
    iz0, iz1 = z0 + g + LEAF_W - 0.012, z1 - g - LEAF_W + 0.012
    add_rounded_box(
        bm,
        ((ix0 + ix1) / 2, y_out - 0.010, (iz0 + iz1) / 2),
        AXES_PANEL,
        (ix1 - ix0, iz1 - iz0, 0.004),
        radius=0.0012,
        mat_idx=glass,
    )
    nv = max(1, round((ix1 - ix0) / pane))
    nh = max(1, round((iz1 - iz0) / pane))
    yb = y_out - 0.004
    xs = [ix0 + (ix1 - ix0) * i / nv for i in range(nv + 1)]
    zs = [iz0 + (iz1 - iz0) * j / nh for j in range(nh + 1)]
    for i in range(nv):
        for j in range(nh):
            _putty(
                bm,
                xs[i] + (0.0 if i == 0 else 0.006),
                xs[i + 1] - (0.0 if i == nv - 1 else 0.006),
                zs[j] + (0.0 if j == 0 else 0.006),
                zs[j + 1] - (0.0 if j == nh - 1 else 0.006),
                y_out - 0.008,
                wood,
            )
    for i in range(1, nv):
        x = ix0 + (ix1 - ix0) * i / nv
        add_sweep(bm, _bar_section(), [(x, yb, iz0), (x, yb, iz1)], up=NEG_Y, mat_idx=wood)
    for j in range(1, nh):
        z = iz0 + (iz1 - iz0) * j / nh
        add_sweep(bm, _bar_section(), [(ix0, yb, z), (ix1, yb, z)], up=NEG_Y, mat_idx=wood)
    y_room = y_out - LEAF_D
    if hinge:
        xe = x0 + g if hinge < 0 else x1 - g
        for zc in (z0 + 0.12, z1 - 0.12):  # butt hinge knuckles
            add_rod(
                bm,
                (xe, y_room, zc - 0.035),
                (xe, y_room, zc + 0.035),
                0.005,
                segments=10,
                mat_idx=metal,
            )
            add_screw_head(
                bm, (xe, y_room, zc + 0.038), UP, 0.005, height=0.003, segments=10, mat_idx=metal
            )
        xh = x1 - g - 0.022 if hinge < 0 else x0 + g + 0.022
        zh = (z0 + z1) / 2
        add_screw_head(bm, (xh, y_room, zh), NEG_Y, 0.012, height=0.006, segments=12, mat_idx=metal)
        add_rod(
            bm,
            (xh, y_room - 0.012, zh),
            (xh, y_room - 0.012, zh - 0.10),
            0.0045,
            0.0038,
            segments=10,
            mat_idx=metal,
        )
        xs = x0 + g + 0.06 if hinge < 0 else x1 - g - 0.06  # casement stay on the bottom rail
        xs2 = xs + (0.24 if hinge < 0 else -0.24)
        add_rod(
            bm,
            (xs, y_room - 0.008, z0 + 0.03),
            (xs2, y_room - 0.008, z0 + 0.03),
            0.0035,
            segments=8,
            mat_idx=metal,
        )
        for px in (xs, xs2):
            add_screw_head(
                bm, (px, y_room, z0 + 0.03), NEG_Y, 0.006, height=0.004, segments=8, mat_idx=metal
            )
    else:  # hopper: friction stays folded flat against both stiles
        for xe in (x0 + g + 0.03, x1 - g - 0.03):
            add_rod(
                bm,
                (xe, y_room - 0.006, z1 - 0.05),
                (xe, y_room - 0.006, z1 - 0.22),
                0.003,
                segments=8,
                mat_idx=metal,
            )
            for zz in (z1 - 0.05, z1 - 0.22):
                add_screw_head(
                    bm, (xe, y_room, zz), NEG_Y, 0.005, height=0.003, segments=8, mat_idx=metal
                )
        add_screw_head(
            bm,
            ((x0 + x1) / 2, y_room, z1 - g - 0.022),
            NEG_Y,
            0.010,
            height=0.006,
            segments=12,
            mat_idx=metal,
        )


def build_sash(bm, p: Mapping[str, Any], mi: Mapping[str, int]) -> None:
    w, h = float(p["width"]), float(p["height"])
    wood = _idx(mi, "trim")
    add_profiled_frame(
        bm, (-w / 2, FRAME_D / 2, 0.0), X_AXIS, UP, w, h, _frame_section(), mat_idx=wood
    )
    ix0, ix1 = -w / 2 + FRAME_W - 0.014, w / 2 - FRAME_W + 0.014
    z0, z1 = FRAME_W - 0.014, h - FRAME_W + 0.014
    leaves: list[tuple[float, float, float, float, int]] = []
    if h > 1.45:
        zt = z0 + (z1 - z0) * 0.72
        add_rounded_box(  # transom bar between the fanlight and the casements
            bm,
            (0.0, 0.0, zt),
            AXES_XYZ,
            (ix1 - ix0, FRAME_D, 0.060),
            radius=0.006,
            segments=3,
            mat_idx=wood,
        )
        leaves.append((ix0, ix1, zt + 0.030, z1, 0))
        z1 = zt - 0.030
    if ix1 - ix0 > 0.9:
        xm = (ix0 + ix1) / 2
        leaves += [(ix0, xm, z0, z1, -1), (xm, ix1, z0, z1, 1)]
    else:
        leaves.append((ix0, ix1, z0, z1, -1))
    open_deg = float(p.get("open_deg") or 0.0)
    inward = str(p.get("swing", "out")) == "in"
    for x0, x1, a, b, hinge in leaves:
        target = bm
        if open_deg and hinge:
            # Casements swing about the hinge stile's edge on the side they open to: out (+Y,
            # the default) or into the room (-Y). The fanlight stays shut either way.
            hx = x0 if hinge < 0 else x1
            if inward:
                target = _Swung(bm, (hx, -LEAF_D / 2), hinge * open_deg)
            else:
                target = _Swung(bm, (hx, LEAF_D / 2), -hinge * open_deg)
        _glazed_leaf(target, x0, x1, a, b, mi, hinge=hinge)


class _SwungVerts:
    def __init__(self, verts, pivot: Pt2, deg: float, dx: float) -> None:
        self._verts, self._pivot, self._dx = verts, pivot, dx
        self._c, self._s = math.cos(math.radians(deg)), math.sin(math.radians(deg))

    def new(self, co):
        px, py = self._pivot
        dx, dy = co[0] - px, co[1] - py
        return self._verts.new(
            (
                px + dx * self._c - dy * self._s + self._dx,
                py + dx * self._s + dy * self._c,
                co[2],
            )
        )


class _Swung:
    """``bm`` stand-in that turns every new vertex ``deg`` about a vertical axis at ``pivot``
    (then moves it ``dx`` along X)."""

    def __init__(self, bm, pivot: Pt2, deg: float, *, dx: float = 0.0) -> None:
        self.verts = _SwungVerts(bm.verts, pivot, deg, dx)
        self.faces = bm.faces


# ---------------------------------------------------------------------------
# Cast-iron column radiator
# ---------------------------------------------------------------------------

RAD_PITCH = 0.060  # one cast section per 6 cm
RAD_DEPTH = 0.16
RAD_FOOT = 0.12  # sections stand on cast feet this high
RAD_VALVE, RAD_PLUG = 0.132, 0.031  # how far the valve / bleed plug reach past the sections
RAD_SHIFT = (RAD_VALVE - RAD_PLUG) / 2


def radiator_span(length: float) -> float:
    """Length of the section block for a nominal radiator ``length``."""
    return max(4, round((length - 0.12) / RAD_PITCH)) * RAD_PITCH


def radiator_size(length: float, height: float) -> tuple[float, float, float]:
    """Bounding box of :func:`build_radiator` (wall stays included)."""
    return (
        round(radiator_span(length) + RAD_VALVE + RAD_PLUG, 4),
        round(RAD_DEPTH + 0.069, 4),
        round(height, 4),
    )


def build_radiator(bm, p: Mapping[str, Any], mi: Mapping[str, int]) -> None:
    """Four-column cast-iron radiator on feet, wall stays, angle valve + feed pipe, bleed key.

    Asset frame: runs along X, room face at -Y, back toward the wall (+Y), floor at z = 0.
    """
    length, height = float(p["length"]), float(p["height"])
    iron = _idx(mi, "metal")
    span = radiator_span(length)
    n = round(span / RAD_PITCH)
    # The valve sticks out further than the bleed plug: shift so the whole thing is centred.
    bm = _Swung(bm, (0.0, 0.0), 0.0, dx=RAD_SHIFT)
    z0, z1 = RAD_FOOT, height
    hub_h = 0.075
    for i in range(n):
        x = -span / 2 + RAD_PITCH * (i + 0.5)
        for zc in (z0 + hub_h / 2, z1 - hub_h / 2):  # top and bottom hubs (waterways)
            add_rounded_box(
                bm,
                (x, 0.0, zc),
                AXES_XYZ,
                (RAD_PITCH - 0.006, RAD_DEPTH, hub_h),
                radius=0.022,
                segments=3,
                mat_idx=iron,
            )
        for y in (-0.055, -0.019, 0.019, 0.055):  # the four columns of the section
            add_rod(
                bm,
                (x, y, z0 + hub_h - 0.01),
                (x, y, z1 - hub_h + 0.01),
                0.0135,
                segments=8,
                end_ease=0.004,
                mat_idx=iron,
            )
        add_rounded_box(  # cast rib between the inner columns
            bm,
            (x, 0.0, (z0 + z1) / 2),
            AXES_XYZ,
            (0.010, 0.030, (z1 - z0) - 2 * hub_h - 0.04),
            radius=0.003,
            mat_idx=iron,
        )
    for x in (-span / 2 + 0.09, span / 2 - 0.09):  # cast feet with splayed pads
        add_rod(bm, (x, 0.0, 0.012), (x, 0.0, z0 + 0.01), 0.018, 0.014, segments=12, mat_idx=iron)
        add_rounded_box(
            bm, (x, 0.0, 0.006), AXES_XYZ, (0.07, 0.15, 0.012), radius=0.004, mat_idx=iron
        )
    for x in (-span / 4, span / 4):  # wall stays hooked over the top hub
        add_rod(
            bm,
            (x, RAD_DEPTH / 2 - 0.01, z1 - 0.03),
            (x, RAD_DEPTH / 2 + 0.06, z1 - 0.03),
            0.006,
            segments=8,
            mat_idx=iron,
        )
        add_rounded_box(
            bm,
            (x, RAD_DEPTH / 2 + 0.065, z1 - 0.03),
            AXES_XYZ,
            (0.04, 0.008, 0.06),
            radius=0.002,
            mat_idx=iron,
        )
    # Feed: nipple out of the bottom hub, angle valve with a handwheel, pipe down to the floor.
    xe = -span / 2
    zb = z0 + hub_h / 2
    add_rod(bm, (xe, 0.0, zb), (xe - 0.07, 0.0, zb), 0.016, segments=12, mat_idx=iron)
    add_lathe_axis(
        bm,
        [(0.0, 0.0), (0.022, 0.0), (0.026, 0.012), (0.026, 0.040), (0.020, 0.052), (0.0, 0.052)],
        origin=(xe - 0.10, 0.0, zb - 0.026),
        segments=14,
        mat_idx=iron,
    )
    add_rod(bm, (xe - 0.10, 0.0, zb + 0.026), (xe - 0.10, 0.0, zb + 0.07), 0.005, mat_idx=iron)
    add_ring(
        bm,
        [(0.026, -0.004), (0.032, -0.004), (0.032, 0.004), (0.026, 0.004)],
        origin=(xe - 0.10, 0.0, zb + 0.074),
        segments=16,
        mat_idx=iron,
    )
    add_rod(
        bm, (xe - 0.10, 0.0, zb - 0.026), (xe - 0.10, 0.0, 0.0), 0.014, segments=12, mat_idx=iron
    )
    add_rounded_box(  # floor escutcheon
        bm, (xe - 0.10, 0.0, 0.003), AXES_XYZ, (0.06, 0.06, 0.006), radius=0.003, mat_idx=iron
    )
    # Bleed valve and plug on the far top hub.
    xb = span / 2
    add_rod(bm, (xb, 0.0, z1 - hub_h / 2), (xb + 0.025, 0.0, z1 - hub_h / 2), 0.012, mat_idx=iron)
    add_screw_head(bm, (xb + 0.025, 0.0, z1 - hub_h / 2), X_AXIS, 0.008, height=0.006, mat_idx=iron)


# ---------------------------------------------------------------------------
# Door leaf
# ---------------------------------------------------------------------------


def _panel_rings(
    cx: float, cz: float, pw: float, ph: float
) -> list[list[tuple[float, float, float]]]:
    """Raised-and-fielded panel in the XZ plane, both faces (inset from the edge, y)."""
    # Fielded panel: flat field, a hollow-ground bevel down to a thin tongue in the groove.
    half = [
        (0.030, 0.010),
        (0.024, 0.0095),
        (0.018, 0.0088),
        (0.012, 0.0075),
        (0.006, 0.0060),
        (0.0, 0.005),
    ]
    prof = [(i, -y) for i, y in half] + [(i, y) for i, y in reversed(half)]
    rings = []
    for inset, y in prof:
        loop = rounded_rect_profile(
            pw - 2 * inset, ph - 2 * inset, max(1e-3, 0.006 - inset * 0.1), segments=3
        )
        rings.append([(cx + x, y, cz + z) for x, z in loop])
    return rings


def build_door_leaf(bm, p: Mapping[str, Any], mi: Mapping[str, int]) -> None:
    w, h, t = float(p["width"]), float(p["height"]), float(p.get("thickness", 0.045))
    hinge = -1 if str(p.get("hinge", "left")) == "left" else 1
    glazed = bool(p.get("glazed", True))
    wood, glass, metal = (
        _idx(mi, "door", "trim"),
        _idx(mi, "glass", "door"),
        _idx(mi, "metal", "door"),
    )
    stile, top, lock, bottom = 0.11, 0.11, 0.18, 0.22
    lock_z = min(1.05, 0.48 * h)
    for xc in (-w / 2 + stile / 2, w / 2 - stile / 2):
        add_rounded_box(
            bm, (xc, 0.0, h / 2), AXES_XYZ, (stile, t, h), radius=0.003, segments=3, mat_idx=wood
        )
    rails = [(bottom / 2, bottom), (lock_z, lock), (h - top / 2, top)]
    if not glazed:
        rails.append((0.74 * h, 0.11))
    rails.sort()
    for zc, rh in rails:
        add_rounded_box(
            bm,
            (0.0, 0.0, zc),
            AXES_XYZ,
            (w - 2 * stile + 0.004, t - 0.004, rh),
            radius=0.003,
            segments=2,
            mat_idx=wood,
        )
    ix0, ix1 = -w / 2 + stile, w / 2 - stile
    bounds = [
        (rails[i][0] + rails[i][1] / 2, rails[i + 1][0] - rails[i + 1][1] / 2)
        for i in range(len(rails) - 1)
    ]
    mould = _swap(molding_profile("ovolo", 0.010, 0.018, samples=9))
    for k, (pz0, pz1) in enumerate(bounds):
        is_glass = glazed and k == len(bounds) - 1
        pw, ph = ix1 - ix0, pz1 - pz0
        if is_glass:
            add_rounded_box(
                bm,
                (0.0, 0.0, (pz0 + pz1) / 2),
                AXES_PANEL,
                (pw, ph, 0.005),
                radius=0.0015,
                mat_idx=glass,
            )
            sec = _bar_section()
            for i in (1, 2):
                x = ix0 + pw * i / 3
                add_sweep(
                    bm,
                    sec,
                    [(x, t / 2 - 0.016, pz0), (x, t / 2 - 0.016, pz1)],
                    up=NEG_Y,
                    mat_idx=wood,
                )
            zmid = (pz0 + pz1) / 2
            add_sweep(
                bm,
                sec,
                [(ix0, t / 2 - 0.016, zmid), (ix1, t / 2 - 0.016, zmid)],
                up=NEG_Y,
                mat_idx=wood,
            )
            for i in range(3):  # glazing beads round each of the six lights
                for z_a, z_b in ((pz0, zmid), (zmid, pz1)):
                    _putty(
                        bm,
                        ix0 + pw * i / 3 + (0.0 if i == 0 else 0.010),
                        ix0 + pw * (i + 1) / 3 - (0.0 if i == 2 else 0.010),
                        z_a + (0.0 if z_a == pz0 else 0.010),
                        z_b - (0.0 if z_b == pz1 else 0.010),
                        0.0025,
                        wood,
                    )
        else:
            add_loft(bm, _panel_rings(0.0, (pz0 + pz1) / 2, pw + 0.012, ph + 0.012), mat_idx=wood)
        # Sticking mould round the opening on both faces.
        add_profiled_frame(bm, (ix0, -t / 2 + 0.002, pz0), X_AXIS, UP, pw, ph, mould, mat_idx=wood)
        add_profiled_frame(
            bm, (ix1, t / 2 - 0.002, pz0), (-1.0, 0.0, 0.0), UP, pw, ph, mould, mat_idx=wood
        )
    # Ironmongery: three butt hinges, lever handles both faces, kick plate on the room face.
    xe = hinge * w / 2
    for zc in (0.22, h / 2 + 0.1, h - 0.22):
        add_rod(
            bm, (xe, -t / 2, zc - 0.05), (xe, -t / 2, zc + 0.05), 0.0065, segments=16, mat_idx=metal
        )
        add_screw_head(
            bm, (xe, -t / 2, zc + 0.053), UP, 0.0065, height=0.004, segments=16, mat_idx=metal
        )
    xh = -hinge * (w / 2 - 0.065)
    for face in (-1, 1):
        y = face * t / 2
        n = (0.0, float(face), 0.0)
        add_screw_head(bm, (xh, y, lock_z), n, 0.026, height=0.008, segments=24, mat_idx=metal)
        add_rod(
            bm,
            (xh, y + face * 0.008, lock_z),
            (xh, y + face * 0.055, lock_z),
            0.007,
            segments=16,
            mat_idx=metal,
        )
        add_rod(
            bm,
            (xh, y + face * 0.055, lock_z),
            (xh + hinge * 0.12, y + face * 0.060, lock_z),
            0.0075,
            0.0065,
            segments=16,
            mat_idx=metal,
        )
        add_screw_head(
            bm, (xh, y, lock_z - 0.07), n, 0.010, height=0.004, segments=10, mat_idx=metal
        )
    # Mortice lock: forend on the leaf edge, keyhole escutcheons below the levers, finger plate.
    xl = -hinge * w / 2
    add_rounded_box(
        bm,
        (xl - hinge * 0.001, 0.0, lock_z - 0.03),
        AXES_XYZ,
        (0.002, 0.024, 0.24),
        radius=0.0008,
        mat_idx=metal,
    )
    for zs in (lock_z + 0.08, lock_z - 0.14):
        add_screw_head(
            bm,
            (xl - hinge * 0.002, 0.0, zs),
            (-float(hinge), 0.0, 0.0),
            0.0035,
            segments=8,
            mat_idx=metal,
        )
    for face in (-1, 1):
        y = face * t / 2
        n = (0.0, float(face), 0.0)
        add_lathe_axis(
            bm,
            [(0.0, 0.0), (0.016, 0.0), (0.016, 0.002), (0.013, 0.004), (0.0, 0.0045)],
            origin=(xh, y, lock_z - 0.13),
            axis=n,
            segments=20,
            mat_idx=metal,
        )
    add_rounded_box(
        bm,
        (xh, t / 2 + 0.001, lock_z + 0.30),
        AXES_XYZ,
        (0.075, 0.002, 0.30),
        radius=0.0008,
        mat_idx=metal,
    )
    add_rounded_box(
        bm,
        (0.0, -t / 2 - 0.001, 0.13),
        AXES_XYZ,
        (w - 0.06, 0.002, 0.20),
        radius=0.0008,
        mat_idx=metal,
    )
    for xs in (-w / 2 + 0.05, w / 2 - 0.05):
        for zs in (0.05, 0.21):
            add_screw_head(
                bm, (xs, -t / 2 - 0.002, zs), NEG_Y, 0.003, height=0.0015, segments=6, mat_idx=metal
            )


PIECES: dict[str, Callable[..., None]] = {
    "wall": build_wall,
    "floor": build_floor,
    "ceiling": build_ceiling,
    "sash": build_sash,
    "door_leaf": build_door_leaf,
    "radiator": build_radiator,
}

#: UV texel scale per piece (build_mesh_object box UV, metres per tile).
UV_SCALE = {
    "wall": 0.6,
    "floor": 0.65,
    "ceiling": 0.6,
    "sash": 1.0,
    "door_leaf": 1.0,
    "radiator": 1.0,
}


#: Optional child objects per piece: ``fn(params) -> [(suffix, step(bm))]``. Each becomes a
#: separate mesh ``<asset_id>_<suffix>`` parented to the piece (decal faces such as ``_Sign``).
CHILDREN: dict[str, Callable[..., list]] = {}

_OUTDOOR_REGISTERED = False


def _register_outdoor() -> None:
    """Outdoor kits import helpers from this module, so they register lazily on first use."""
    global _OUTDOOR_REGISTERED
    if _OUTDOOR_REGISTERED:
        return
    _OUTDOOR_REGISTERED = True
    from blender_lib.kits import approach, building_parts, exterior, grounds, nature, streetscape

    for mod in (exterior, grounds, streetscape, nature, approach, building_parts):
        PIECES.update(mod.PIECES)
        UV_SCALE.update(mod.UV_SCALE)
        CHILDREN.update(getattr(mod, "CHILDREN", {}))


def build_piece(bm: Any, piece: str, params: Mapping[str, Any], roles: Sequence[str]) -> None:
    _register_outdoor()
    if piece not in PIECES:
        raise KeyError(f"unknown kit piece {piece!r} (known: {sorted(PIECES)})")
    PIECES[piece](bm, params, {r: i for i, r in enumerate(roles)})


def piece_children(piece: str, params: Mapping[str, Any]) -> list[tuple[str, Any]]:
    """``[(suffix, step)]`` child meshes of a piece (empty for most pieces)."""
    _register_outdoor()
    fn = CHILDREN.get(piece)
    return list(fn(params)) if fn else []
