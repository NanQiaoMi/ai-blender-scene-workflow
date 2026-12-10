"""Facade part kit: the units D3 split out of the box buildings (D4/D7 rebuild).

Every wall-mounted unit (window, door, shopfront, awning, balcony, sign) is modelled in a
**wall frame**: the wall's exterior face is the plane ``y = 0``, the street is ``+Y``, the wall
body is ``-t <= y <= 0``, and the raw origin is the opening's bottom centre on that face (for
awnings / balconies / signs: the mounting line). :func:`emit` then turns the piece 180 deg about
Z and moves it so the asset is bottom-centred and faces ``-Y`` (the project convention), and
:func:`raw_origin` tells the building spec where that raw origin ended up, so the sub-asset can
be placed exactly in the parent's opening (``tools/asset_split``).

Real joinery instead of slabs stuck on a wall: sashes reuse the interior kit's glazed leaves
(``pieces.build_sash``) set back in the reveal, sills drip, lintels sit proud, plank doors are
individual planks with iron straps and ring pulls, awnings sag between their iron ribs, balcony
railings are posts, rails and balusters (one missing), signs are framed boards on standoffs with
a separate ``_Face`` child for the painted decal. Behind every glazed unit a small open room box
gives the window depth instead of showing the hollow shell.

Roof and gutter wrap the facade kit's ``exterior`` pieces (barrel tiles, half-round gutter) and
add what a town house has: a brick chimney, a downpipe. :func:`build_town_shell` is the wall
shell the parent keeps: walls with real through-openings, a proud plinth, belt and cornice.

Pure Python on top of ``craft_kit``: the RecordingBMesh measures every piece offline.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Mapping, Sequence
from typing import Any

from blender_lib.craft_kit import (
    add_lathe_axis,
    add_loft,
    add_mesh,
    add_planks,
    add_profiled_frame,
    add_ring,
    add_rod,
    add_rounded_box,
    add_screw_head,
    add_sweep,
    ease_polygon_corners,
    rounded_rect_profile,
)
from blender_lib.kits.pieces import AXES_XYZ, FRAME_D, UP, X_AXIS, _drip_sill, _idx, build_sash

Pt2 = tuple[float, float]
Pt3 = tuple[float, float, float]
RawBuilder = Callable[[Any, Mapping[str, Any], Mapping[str, int]], None]

POS_Y: Pt3 = (0.0, 1.0, 0.0)

# --------------------------------------------------------------------------- placement


class _XVerts:
    def __init__(self, verts: Any, rz_deg: float, off: Sequence[float]) -> None:
        self._verts = verts
        a = math.radians(rz_deg)
        self._c, self._s = math.cos(a), math.sin(a)
        self._off = tuple(float(v) for v in off)

    def new(self, co: Sequence[float]) -> Any:
        x, y, z = (float(c) for c in co)
        ox, oy, oz = self._off
        return self._verts.new(
            (self._c * x - self._s * y + ox, self._s * x + self._c * y + oy, z + oz)
        )


class _Xform:
    """``bm`` stand-in: every new vertex is turned ``rz_deg`` about Z, then moved by ``off``."""

    def __init__(self, bm: Any, rz_deg: float = 0.0, off: Sequence[float] = (0, 0, 0)) -> None:
        self.verts = _XVerts(bm.verts, rz_deg, off)
        self.faces = bm.faces


#: Pieces built facing +Y in their raw frame are turned to face -Y; these are already centred.
_NO_TURN = {"town_roof"}


def _raw_bounds(
    raw: RawBuilder, p: Mapping[str, Any], mi: Mapping[str, int], children: Sequence[Any]
) -> tuple[Pt3, Pt3]:
    from blender_lib.kits.measure import RecordingBMesh

    rec = RecordingBMesh()
    raw(rec, p, mi)
    for step in children:
        step(rec)
    lo, hi = rec.bounds()
    return lo, hi  # type: ignore[return-value]


def placement(
    piece: str, raw: RawBuilder, p: Mapping[str, Any], mi: Mapping[str, int], children=()
) -> tuple[float, Pt3]:
    """``(rz, off)``: final vertex = Rz(rz) * raw vertex + off (bottom-centred, facing -Y)."""
    lo, hi = _raw_bounds(raw, p, mi, children)
    if piece in _NO_TURN:
        return 0.0, (-(lo[0] + hi[0]) / 2, -(lo[1] + hi[1]) / 2, -lo[2])
    return 180.0, ((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, -lo[2])


def emit(bm: Any, piece: str, raw: RawBuilder, p: Mapping[str, Any], mi: Mapping[str, int]) -> None:
    rz, off = placement(piece, raw, p, mi, _child_steps(piece, p, mi))
    raw(_Xform(bm, rz, off), p, mi)


# --------------------------------------------------------------------------- shared bits


def _room_box(
    bm: Any,
    x0: float,
    x1: float,
    z0: float,
    z1: float,
    y_in: float,
    depth: float,
    mat: int,
    *,
    furnish: bool = True,
) -> None:
    """Open box behind an opening (back, sides, floor, ceiling): a dim room seen through glass."""
    t = 0.02
    yb = y_in - depth
    w, h = x1 - x0, z1 - z0
    xc, zc, yc = (x0 + x1) / 2, (z0 + z1) / 2, y_in - depth / 2
    for center, size in (
        ((xc, yb - t / 2, zc), (w + 2 * t, t, h + 2 * t)),  # back wall
        ((x0 - t / 2, yc, zc), (t, depth, h)),  # left
        ((x1 + t / 2, yc, zc), (t, depth, h)),  # right
        ((xc, yc, z0 - t / 2), (w + 2 * t, depth, t)),  # floor
        ((xc, yc, z1 + t / 2), (w + 2 * t, depth, t)),  # ceiling
    ):
        add_rounded_box(bm, center, AXES_XYZ, size, radius=0.004, segments=1, mat_idx=mat)
    if not furnish:
        return
    # A dark cupboard against the back wall: parallax that reads as furniture, not a void.
    cw = min(0.9, w * 0.45)
    ch = min(1.7, h * 0.8)
    add_rounded_box(
        bm,
        (xc - w * 0.18, yb + 0.20, z0 + ch / 2),
        AXES_XYZ,
        (cw, 0.38, ch),
        radius=0.012,
        segments=2,
        mat_idx=mat,
    )


def _v_sub(a: Sequence[float], b: Sequence[float]) -> Pt3:
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _v_unit(v: Sequence[float]) -> Pt3:
    n = math.sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2]) or 1.0
    return (v[0] / n, v[1] / n, v[2] / n)


def _v_cross(a: Sequence[float], b: Sequence[float]) -> Pt3:
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _v_mad(p: Sequence[float], d: Sequence[float], s: float) -> Pt3:
    return (p[0] + d[0] * s, p[1] + d[1] * s, p[2] + d[2] * s)


def cloth_sheet(
    bm: Any, rows: Sequence[Sequence[Pt3]], th: float, mat: int, *, squash: float = 0.8
) -> None:
    """Cloth of thickness `th` behind the surface `rows` (polylines of equal length).

    Real fabric has no knife edges: the two side edges get a rolled hem (half round in three
    60 deg steps) and the first / last row end in a squashed ring half a thickness further on,
    so every feature edge of the sheet is a soft 40-60 deg fold instead of a raw 90 deg corner.
    The back face sits ``th`` behind the front along ``row tangent x travel``.
    """
    R, K = len(rows), len(rows[0])
    rings: list[list[Pt3]] = []
    mids: list[list[Pt3]] = []
    for r in range(R):
        front = [tuple(map(float, q)) for q in rows[r]]
        normals = []
        for k in range(K):
            tu = _v_sub(front[min(k + 1, K - 1)], front[max(k - 1, 0)])
            tv = _v_sub(rows[min(r + 1, R - 1)][k], rows[max(r - 1, 0)][k])
            normals.append(_v_unit(_v_cross(tu, tv)))
        back = [_v_mad(q, n, -th) for q, n in zip(front, normals, strict=True)]
        mid = [_v_mad(q, n, -th / 2) for q, n in zip(front, normals, strict=True)]

        def hem(e: Pt3, n: Pt3, t: Pt3, angles: Sequence[float]) -> list[Pt3]:
            return [
                _v_mad(_v_mad(e, n, -th / 2 * (1 - math.cos(a))), t, th / 2 * math.sin(a))
                for a in angles
            ]

        t_end = _v_unit(_v_sub(front[-1], front[-2]))
        t_beg = _v_unit(_v_sub(front[0], front[1]))
        end = hem(front[-1], normals[-1], t_end, (math.pi / 3, 2 * math.pi / 3))
        beg = hem(front[0], normals[0], t_beg, (2 * math.pi / 3, math.pi / 3))
        rings.append(front + end + back[::-1] + beg)
        mids.append(mid + [mid[-1]] * 2 + mid[::-1] + [mid[0]] * 2)

    def squashed(i: int, j: int) -> list[Pt3]:
        out = []
        for q, m, qn in zip(rings[i], mids[i], rings[j], strict=True):
            d = _v_unit(_v_sub(q, qn))
            out.append(_v_mad(_v_mad(m, _v_sub(q, m), 1 - squash), d, th * 0.5))
        return out

    add_loft(bm, [squashed(0, 1), *rings, squashed(R - 1, R - 2)], mat_idx=mat)


def _curtain(
    bm: Any,
    x0: float,
    x1: float,
    z_top: float,
    z_bot: float,
    y: float,
    mat: int,
    seed: float,
    *,
    rail_mat: int = 0,
) -> None:
    """Pleated cloth hanging from a rail, gathered toward the bottom (tie-back on the outside)."""
    width = x1 - x0
    n_pleat = max(3, round(width / 0.12))
    samples = n_pleat * 10
    rows = []
    n_rows = 8
    for r in range(n_rows + 1):
        f = r / n_rows  # 0 top .. 1 bottom
        z = z_top - (z_top - z_bot) * f
        gather = 1.0 - 0.22 * math.sin(math.pi * 0.5 * f)  # pulled in toward the tie-back
        amp = 0.012 + 0.008 * f
        row: list[Pt3] = []
        for k in range(samples + 1):
            u = k / samples
            x = x0 + width * u * gather
            wob = 0.004 * math.sin(seed + 7.1 * u + 3.3 * f)
            row.append((x, y + amp * math.sin(2 * math.pi * n_pleat * u) + wob, z))
        rows.append(row)
    cloth_sheet(bm, rows, 0.005, mat)
    add_rod(
        bm,
        (x0 - 0.06, y + 0.03, z_top + 0.04),
        (x1 + 0.06, y + 0.03, z_top + 0.04),
        0.008,
        mat_idx=rail_mat,
    )


def _lintel(bm: Any, w: float, head: float, mat: int, *, proud: float = 0.022) -> None:
    add_rounded_box(
        bm,
        (0.0, proud / 2, head + 0.075),
        AXES_XYZ,
        (w + 0.30, proud, 0.15),
        radius=0.006,
        segments=2,
        mat_idx=mat,
    )


# --------------------------------------------------------------------------- window


def _raw_window(bm: Any, p: Mapping[str, Any], mi: Mapping[str, int]) -> None:
    w, h = float(p["width"]), float(p["height"])
    t = float(p.get("wall_t", 0.24))
    sb = float(p.get("set_back", 0.06))
    stone = _idx(mi, "sill", "trim")
    interior = _idx(mi, "interior", "trim")
    sash_mi = {k: v for k, v in mi.items() if k in ("trim", "glass", "metal")}
    build_sash(_Xform(bm, 0.0, (0.0, -sb - FRAME_D / 2, 0.0)), {"width": w, "height": h}, sash_mi)
    if p.get("sill", True):
        _drip_sill(bm, -w / 2, w / 2, 0.0, 0.0, stone)
    if p.get("lintel", True):
        _lintel(bm, w, h, stone)
    if p.get("curtain"):
        side = str(p["curtain"])
        cy = -sb - FRAME_D - 0.05
        cw = w * 0.34
        spans = {"left": [(-w / 2, -w / 2 + cw)], "right": [(w / 2 - cw, w / 2)]}
        for a, b in spans.get(side, [(-w / 2, -w / 2 + cw), (w / 2 - cw, w / 2)]):
            _curtain(
                bm,
                a,
                b,
                h - 0.08,
                0.12,
                cy,
                _idx(mi, "curtain", "interior"),
                a * 3.1,
                rail_mat=_idx(mi, "metal", "trim"),
            )
    if p.get("bars"):
        _burglar_bars(bm, w, h, _idx(mi, "metal", "trim"))
    rd = float(p.get("room_depth", 1.0))
    if rd > 0:
        _room_box(bm, -w / 2 - 0.25, w / 2 + 0.25, -0.85, h + 0.35, -t, rd, interior)


def _burglar_bars(bm: Any, w: float, h: float, mat: int) -> None:
    """Welded 'flower rack' cage proud of the wall: frame, uprights and a scroll band."""
    y = 0.11
    r = 0.008
    x0, x1, z0, z1 = -w / 2 - 0.05, w / 2 + 0.05, -0.02, h + 0.05
    for a, b in (((x0, y, z0), (x1, y, z0)), ((x0, y, z1), (x1, y, z1))):
        add_rod(bm, a, b, r * 1.4, segments=8, mat_idx=mat)
    for x in (x0, x1):
        add_rod(bm, (x, y, z0), (x, y, z1), r * 1.4, segments=8, mat_idx=mat)
        for z in (z0 + 0.1, z1 - 0.1):  # wall ties
            add_rod(bm, (x, 0.0, z), (x, y, z), r, segments=6, mat_idx=mat)
    n = max(3, round(w / 0.12))
    for k in range(1, n):
        x = x0 + (x1 - x0) * k / n
        add_rod(bm, (x, y, z0), (x, y, z1), r, segments=6, mat_idx=mat)
    zb = z0 + (z1 - z0) * 0.62
    add_rod(bm, (x0, y, zb), (x1, y, zb), r, segments=6, mat_idx=mat)
    for k in range(n):
        xc = x0 + (x1 - x0) * (k + 0.5) / n
        add_ring(
            bm,
            rounded_rect_profile(0.008, 0.008, 0.003, segments=1, center=(0.035, 0.0)),
            origin=(xc, y, zb + 0.04),
            axis=POS_Y,
            segments=10,
            mat_idx=mat,
        )


# --------------------------------------------------------------------------- door


def _raw_door(bm: Any, p: Mapping[str, Any], mi: Mapping[str, int]) -> None:
    w, h = float(p["width"]), float(p["height"])
    t = float(p.get("wall_t", 0.24))
    sb = float(p.get("set_back", 0.07))
    wood = _idx(mi, "trim")
    metal = _idx(mi, "metal", "trim")
    stone = _idx(mi, "sill", "trim")
    fw, fd = 0.085, 0.10
    yf = -sb
    # Frame: jambs + head, eased square section, set back in the reveal.
    sec = rounded_rect_profile(fw, fd, 0.008, segments=2, center=(fw / 2, fd / 2))
    add_sweep(
        bm,
        sec,
        [(-w / 2, yf, 0.0), (-w / 2, yf, h), (w / 2, yf, h), (w / 2, yf, 0.0)],
        up=(0.0, -1.0, 0.0),
        mat_idx=wood,
    )
    # Two plank leaves, each its own boards; a hairline gap where they meet.
    lx0, lx1 = -w / 2 + fw + 0.004, w / 2 - fw - 0.004
    lh = h - fw - 0.012
    gap = 0.008
    half = (lx1 - lx0 - gap) / 2
    face = yf - 0.012
    for k, (a, b) in enumerate(((lx0, lx0 + half), (lx1 - half, lx1))):
        add_planks(
            bm,
            origin=(b, face, 0.006),
            along=(-1.0, 0.0, 0.0),
            length_dir=UP,
            width=b - a,
            length=lh,
            thickness=0.034,
            radius=0.004,
            seed=11.0 + 5 * k + float(p.get("seed", 0)),
            plank_w=(0.11, 0.17),
            mat_idx=wood,
        )
        for zs in (0.22 * lh, 0.78 * lh):  # iron straps nailed across the boards
            add_rounded_box(
                bm,
                ((a + b) / 2, face + 0.004, zs),
                AXES_XYZ,
                (b - a - 0.05, 0.006, 0.045),
                radius=0.002,
                segments=1,
                mat_idx=metal,
            )
            for xn in (a + 0.06, (a + b) / 2, b - 0.06):
                add_screw_head(
                    bm,
                    (xn, face + 0.007, zs),
                    POS_Y,
                    0.007,
                    height=0.004,
                    segments=6,
                    mat_idx=metal,
                )
        xr = b - 0.07 if k == 0 else a + 0.07  # ring pull on the meeting stiles
        add_lathe_axis(
            bm,
            [(0.0, 0.0), (0.038, 0.0), (0.036, 0.006), (0.016, 0.012), (0.0, 0.014)],
            origin=(xr, face, 0.52 * lh),
            axis=POS_Y,
            segments=12,
            mat_idx=metal,
        )
        add_ring(
            bm,
            rounded_rect_profile(0.009, 0.009, 0.004, segments=1, center=(0.045, 0.0)),
            origin=(xr, face + 0.012, 0.52 * lh - 0.045),
            axis=POS_Y,
            segments=14,
            mat_idx=metal,
        )
    # Stone threshold through the reveal and a worn step down to the street.
    drop = float(p.get("step_drop", 0.0))
    add_rounded_box(
        bm,
        (0.0, -t / 2 + 0.03, -0.03),
        AXES_XYZ,
        (w + 0.12, t + 0.06, 0.06),
        radius=0.008,
        mat_idx=stone,
    )
    if drop > 0.02:  # treads below the threshold, each a block down to the street
        steps = max(1, round(drop / 0.17))
        rise = drop / steps
        for k in range(1, steps):
            top, depth = -rise * k, 0.06 + 0.30 * k
            add_rounded_box(
                bm,
                (0.0, depth / 2, (top - drop) / 2),
                AXES_XYZ,
                (w + 0.30 + 0.10 * k, depth, drop + top),
                radius=0.012,
                segments=2,
                mat_idx=stone,
            )
    if p.get("couplets"):
        _couplets(bm, w, h, _idx(mi, "couplet", "trim"), float(p.get("seed", 0)))
    if p.get("lintel", True):
        _lintel(bm, w, h, stone)


def _paper(bm: Any, xc: float, z0: float, w: float, h: float, mat: int, seed: float) -> None:
    """Thin paper strip pasted on the wall, corners lifting a little."""
    cols, rows = 4, 6
    rings = []
    for r in range(rows + 1):
        z = z0 + h * r / rows
        lift = 0.006 * (abs(2 * r / rows - 1) ** 3)
        row = []
        for c in range(cols + 1):
            u = c / cols
            curl = lift * (abs(2 * u - 1) ** 2) + 0.0015 * math.sin(seed + 9 * u + 5 * r)
            row.append((xc - w / 2 + w * u, 0.002 + curl, z))
        back = [(x, 0.0005, z) for x, _y, z in reversed(row)]
        rings.append(row + back)
    add_loft(bm, rings, mat_idx=mat)


def _couplets(bm: Any, w: float, h: float, mat: int, seed: float) -> None:
    for side in (-1, 1):
        _paper(bm, side * (w / 2 + 0.17), h * 0.18, 0.24, h * 0.74, mat, seed + side)
    _paper(bm, 0.0, h + 0.17, min(1.2, w * 0.8), 0.24, mat, seed + 3.0)


# --------------------------------------------------------------------------- shopfront


def _raw_shopfront(bm: Any, p: Mapping[str, Any], mi: Mapping[str, int]) -> None:
    w, h = float(p["width"]), float(p["height"])
    t = float(p.get("wall_t", 0.24))
    sb = float(p.get("set_back", 0.05))
    cols = int(p.get("cols", 4))
    wood = _idx(mi, "trim")
    glass = _idx(mi, "glass", "trim")
    interior = _idx(mi, "interior", "trim")
    post, depth = 0.075, 0.09
    yf = -sb
    # Head rail, sill rail and posts / mullions of the glazed screen.
    for zc, hh in ((h - 0.05, 0.10), (0.04, 0.08)):
        add_rounded_box(
            bm, (0.0, yf - depth / 2, zc), AXES_XYZ, (w, depth, hh), radius=0.008, mat_idx=wood
        )
    bay = (w - post) / cols
    for k in range(cols + 1):
        x = -w / 2 + post / 2 + bay * k
        add_rounded_box(
            bm,
            (x, yf - depth / 2, h / 2),
            AXES_XYZ,
            (post, depth, h - 0.02),
            radius=0.008,
            mat_idx=wood,
        )
    # Sliding sashes: two leaves per bay overlapping, each a frame + a real pane.
    for k in range(cols):
        xa = -w / 2 + post + bay * k
        xb = xa + bay - post
        for j, (a, b) in enumerate(((xa, (xa + xb) / 2 + 0.02), ((xa + xb) / 2 - 0.02, xb))):
            ys = yf - 0.022 - 0.03 * j
            lw, lh = b - a, h - 0.20
            add_profiled_frame(
                bm,
                (a, ys + 0.014, 0.09),
                X_AXIS,
                UP,
                lw,
                lh,
                ease_polygon_corners(
                    [(0.0, 0.0), (0.045, 0.0), (0.045, 0.028), (0.0, 0.028)], 0.003
                ),
                mat_idx=wood,
            )
            add_rounded_box(
                bm,
                ((a + b) / 2, ys, 0.09 + lh / 2),
                AXES_XYZ,
                (lw - 0.07, 0.006, lh - 0.07),
                radius=0.0015,
                segments=1,
                mat_idx=glass,
            )
    # Serving counter board proud of the wall on two knee brackets.
    cd = float(p.get("counter", 0.30))
    if cd > 0:
        add_planks(
            bm,
            origin=(-w / 2 - 0.08, cd, 0.0),
            along=(0.0, -1.0, 0.0),
            length_dir=(1.0, 0.0, 0.0),
            width=cd + 0.04,
            length=w + 0.16,
            thickness=0.035,
            radius=0.004,
            seed=3.0,
            plank_w=(0.10, 0.14),
            mat_idx=wood,
        )
        for x in (-w / 2 + 0.25, w / 2 - 0.25):
            add_rounded_box(
                bm,
                (x, cd * 0.40, -0.17),
                ((1.0, 0.0, 0.0), (0.0, 0.8, -0.6), (0.0, 0.6, 0.8)),
                (0.05, 0.05, 0.42),
                radius=0.008,
                mat_idx=wood,
            )
            add_rounded_box(
                bm, (x, 0.02, -0.18), AXES_XYZ, (0.06, 0.04, 0.36), radius=0.006, mat_idx=wood
            )
    rd = float(p.get("room_depth", 1.4))
    if rd > 0:
        _room_box(bm, -w / 2 - 0.2, w / 2 + 0.2, -0.80, h + 0.30, -t, rd, interior, furnish=False)
        yb = -t - rd
        add_rounded_box(  # back counter with the stock pots on it
            bm,
            (0.0, yb + 0.25, -0.35),
            AXES_XYZ,
            (w * 0.8, 0.45, 0.9),
            radius=0.012,
            mat_idx=interior,
        )
        for k in range(3):
            add_lathe_axis(
                bm,
                [(0.0, 0.0), (0.13, 0.0), (0.15, 0.03), (0.15, 0.22), (0.13, 0.25), (0.0, 0.25)],
                origin=(-w * 0.3 + w * 0.3 * k, yb + 0.25, 0.10),
                segments=14,
                mat_idx=_idx(mi, "metal", "interior"),
            )


# --------------------------------------------------------------------------- awning


def _raw_awning(bm: Any, p: Mapping[str, Any], mi: Mapping[str, int]) -> None:
    """Striped canvas awning on an iron frame; raw origin = wall mounting line centre."""
    W, P = float(p["width"]), float(p["projection"])
    pitch = math.radians(float(p.get("pitch_deg", 16.0)))
    ribs = int(p.get("ribs", max(2, round(W / 1.4))))
    stripe = float(p.get("stripe_w", 0.32))
    vh = float(p.get("valance", 0.16))
    sag = float(p.get("sag", 0.035))
    can_a, can_b = _idx(mi, "canvas"), _idx(mi, "canvas_alt", "canvas")
    metal = _idx(mi, "metal", "canvas")
    zf = -P * math.tan(pitch)
    r = 0.012
    xs = [-W / 2 + W * k / ribs for k in range(ribs + 1)]
    add_rod(bm, (-W / 2 - 0.05, 0.03, 0.0), (W / 2 + 0.05, 0.03, 0.0), 0.018, mat_idx=metal)
    add_rod(bm, (-W / 2, P, zf), (W / 2, P, zf), 0.016, mat_idx=metal)
    for k, x in enumerate(xs):
        add_rod(bm, (x, 0.03, 0.0), (x, P, zf), r, segments=8, mat_idx=metal)
        add_rounded_box(  # wall plate
            bm, (x, 0.006, -0.05), AXES_XYZ, (0.08, 0.012, 0.16), radius=0.003, mat_idx=metal
        )
        if k % 2 == 0:
            add_rod(
                bm, (x, 0.02, -0.55), (x, P * 0.62, zf * 0.62), 0.009, segments=6, mat_idx=metal
            )

    def bay_sag(x: float) -> float:
        for a, b in zip(xs, xs[1:], strict=False):
            if a <= x <= b:
                u = (x - a) / (b - a)
                return sag * 4 * u * (1 - u)
        return 0.0

    n_str = max(2, round(W / stripe))
    sw = W / n_str
    rows = 7
    for s in range(n_str):
        xa, xb = -W / 2 + sw * s, -W / 2 + sw * (s + 1)
        q = 8
        sheet = []
        for rr in range(rows + 1):
            u = rr / rows
            y = 0.03 + (P - 0.03) * u
            zc = u * zf + 0.018  # canvas lies on the rafters, sagging only between them
            xq = [xa + (xb - xa) * j / q for j in range(q + 1)]
            sheet.append([(x, y, zc - bay_sag(x) * math.sin(math.pi * u)) for x in xq])
        mat = can_a if s % 2 == 0 else can_b
        cloth_sheet(bm, sheet, 0.004, mat)
        # Scalloped valance hanging from the front bar.
        vrows = []
        for f in (0.0, 0.5, 1.0):
            row = []
            for j in range(q + 1):
                x = xa + (xb - xa) * j / q
                scal = vh * (0.55 + 0.45 * math.sin(math.pi * j / q))
                row.append((x, P + 0.012 + 0.004 * f, zf + 0.01 - scal * f))
            vrows.append(row)
        cloth_sheet(bm, vrows, 0.004, mat)
    if p.get("bulb"):
        bulb = _idx(mi, "bulb", "metal")
        xb, yb = 0.0, P * 0.55
        zb = zf * 0.55 - 0.03
        add_rod(bm, (xb, yb, zb), (xb, yb, zb - 0.22), 0.004, segments=6, mat_idx=metal)
        add_lathe_axis(
            bm,
            [(0.0, 0.0), (0.03, 0.0), (0.12, -0.07), (0.125, -0.085), (0.0, -0.06)],
            origin=(xb, yb, zb - 0.22),
            segments=16,
            mat_idx=metal,
        )
        add_lathe_axis(
            bm,
            [(0.0, 0.0), (0.02, 0.0), (0.035, -0.04), (0.03, -0.08), (0.0, -0.095)],
            origin=(xb, yb, zb - 0.26),
            segments=12,
            mat_idx=bulb,
        )


# --------------------------------------------------------------------------- balcony


def _raw_balcony(bm: Any, p: Mapping[str, Any], mi: Mapping[str, int]) -> None:
    """Cantilevered slab on concrete consoles with a timber railing; origin = slab underside at
    the wall face."""
    L, P = float(p["length"]), float(p["projection"])
    st = float(p.get("slab_t", 0.12))
    rh = float(p.get("rail_h", 0.85))
    slab = _idx(mi, "slab")
    wood = _idx(mi, "trim", "slab")
    add_rounded_box(bm, (0.0, P / 2, st / 2), AXES_XYZ, (L, P, st), radius=0.012, mat_idx=slab)
    # Drip nose along the front edge and the sides.
    nose = ease_polygon_corners([(0.0, 0.0), (0.025, 0.0), (0.025, 0.05), (0.0, 0.05)], 0.004)
    add_sweep(
        bm,
        nose,
        [
            (-L / 2, 0.0, st - 0.05),
            (-L / 2, P, st - 0.05),
            (L / 2, P, st - 0.05),
            (L / 2, 0.0, st - 0.05),
        ],
        up=UP,
        mat_idx=slab,
    )
    n_cons = max(2, round(L / 1.9))
    for k in range(n_cons + 1):
        x = -L / 2 + 0.25 + (L - 0.5) * k / n_cons
        rings = []
        for f in (0.0, 0.5, 0.85):
            hh = 0.32 * (1 - f) + 0.06 * f
            y = P * f
            rings.append(
                [(x - 0.07, y, -hh), (x + 0.07, y, -hh), (x + 0.07, y, 0.0), (x - 0.07, y, 0.0)]
            )
        add_loft(bm, rings, mat_idx=slab)
    # Railing: posts, handrail and bottom rail along the three open sides, balusters between.
    z0 = st
    inset = 0.045
    path = [
        (-L / 2 + inset, 0.02, 0.0),
        (-L / 2 + inset, P - inset, 0.0),
        (L / 2 - inset, P - inset, 0.0),
        (L / 2 - inset, 0.02, 0.0),
    ]
    hand = ease_polygon_corners([(-0.04, 0.0), (0.04, 0.0), (0.035, 0.05), (-0.035, 0.05)], 0.006)
    add_sweep(
        bm, hand, [(x, y, z0 + rh - 0.05) for x, y, _ in path], up=UP, end_ease=0.006, mat_idx=wood
    )
    base = rounded_rect_profile(0.05, 0.04, 0.006, segments=2, center=(0.0, 0.02))
    add_sweep(
        bm, base, [(x, y, z0 + 0.06) for x, y, _ in path], up=UP, end_ease=0.006, mat_idx=wood
    )
    seg_pts = list(zip(path, path[1:], strict=False))
    for a, b in seg_pts:
        dx, dy = b[0] - a[0], b[1] - a[1]
        length = math.hypot(dx, dy)
        n_post = max(1, round(length / 1.25))
        for k in range(n_post + 1):
            f = k / n_post
            add_rounded_box(
                bm,
                (a[0] + dx * f, a[1] + dy * f, z0 + rh / 2),
                AXES_XYZ,
                (0.07, 0.07, rh),
                radius=0.008,
                mat_idx=wood,
            )
        n_bal = max(2, round(length / 0.115))
        missing = int(p.get("missing_baluster", 7)) if length > 2.0 else -1
        for k in range(1, n_bal):
            if k == missing:
                continue
            f = k / n_bal
            lean = 0.004 * math.sin(k * 2.3)
            add_rounded_box(
                bm,
                (a[0] + dx * f + lean, a[1] + dy * f, z0 + 0.06 + (rh - 0.11) / 2 + 0.02),
                AXES_XYZ,
                (0.028, 0.028, rh - 0.15),
                radius=0.005,
                mat_idx=wood,
            )


# --------------------------------------------------------------------------- sign


def _sign_dims(p: Mapping[str, Any]) -> tuple[float, float, float]:
    return float(p["width"]), float(p["height"]), float(p.get("standoff", 0.05))


#: Sign build-up from the mounting plane: standoffs, two back battens, then the plank face.
_SIGN_BATTEN = 0.022
_SIGN_PLANK = 0.028


def _raw_sign(bm: Any, p: Mapping[str, Any], mi: Mapping[str, int]) -> None:
    """Framed plank signboard on iron standoffs; raw origin = mounting plane, bottom centre.

    The planks themselves are the ``_Face`` child (the painted decal projects across them);
    this mesh is the back battens, the moulded frame and the iron standoffs."""
    W, H, so = _sign_dims(p)
    wood = _idx(mi, "board")
    metal = _idx(mi, "metal", "board")
    face_y = so + _SIGN_BATTEN + _SIGN_PLANK
    for x in (-W * 0.36, W * 0.36):
        add_rounded_box(
            bm,
            (x, so + _SIGN_BATTEN / 2, H / 2),
            AXES_XYZ,
            (0.07, _SIGN_BATTEN, H - 0.06),
            radius=0.005,
            mat_idx=wood,
        )
    sec = ease_polygon_corners([(0.0, 0.0), (0.06, 0.0), (0.05, 0.024), (0.0, 0.03)], 0.004)
    add_profiled_frame(bm, (-W / 2, face_y + 0.028, 0.0), X_AXIS, UP, W, H, sec, mat_idx=wood)
    for x in (-W * 0.36, W * 0.36):
        for z in (H * 0.25, H * 0.75):
            add_rod(bm, (x, 0.0, z), (x, so + 0.004, z), 0.011, segments=8, mat_idx=metal)
            add_rounded_box(
                bm, (x, 0.004, z), AXES_XYZ, (0.07, 0.008, 0.07), radius=0.002, mat_idx=metal
            )


def _sign_face(p: Mapping[str, Any]) -> RawBuilder:
    W, H, so = _sign_dims(p)
    face_y = so + _SIGN_BATTEN + _SIGN_PLANK

    def raw(bm: Any, _p: Mapping[str, Any], _mi: Mapping[str, int]) -> None:
        add_planks(
            bm,
            origin=(-W / 2 + 0.03, face_y, 0.03),
            along=UP,
            length_dir=X_AXIS,
            width=H - 0.06,
            length=W - 0.06,
            thickness=_SIGN_PLANK,
            radius=0.004,
            seed=W * 7.3,
            plank_w=(0.16, 0.22),
            gap=(0.004, 0.007),
            mat_idx=0,
        )

    return raw


# --------------------------------------------------------------------------- roof / gutter


def _raw_town_roof(bm: Any, p: Mapping[str, Any], mi: Mapping[str, int]) -> None:
    """Facade-kit gable roof without classical modillions, plus a corbelled brick chimney."""
    from blender_lib.kits.exterior import build_roof

    build_roof(bm, {**p, "modillions": False}, mi)
    ch = p.get("chimney")
    if ch:
        brick = _idx(mi, "brick", "render")
        x, y, w, d, top = (float(ch[k]) for k in ("x", "y", "w", "d", "top"))
        add_rounded_box(
            bm, (x, y, top / 2 - 0.15), AXES_XYZ, (w, d, top + 0.3), radius=0.01, mat_idx=brick
        )
        for k, grow in enumerate((0.05, 0.09)):
            add_rounded_box(
                bm,
                (x, y, top - 0.22 + 0.07 * k),
                AXES_XYZ,
                (w + grow, d + grow, 0.07),
                radius=0.008,
                mat_idx=brick,
            )
        add_lathe_axis(
            bm,
            [(0.0, 0.0), (0.09, 0.0), (0.075, 0.18), (0.085, 0.22), (0.06, 0.24), (0.0, 0.24)],
            origin=(x, y, top - 0.08),
            segments=12,
            mat_idx=_idx(mi, "roof_tile"),
        )


def _raw_gutter(bm: Any, p: Mapping[str, Any], mi: Mapping[str, int]) -> None:
    """Facade-kit half-round gutter (bead toward +Y) with one downpipe to the ground."""
    from blender_lib.kits.exterior import build_downspout, build_gutter

    dp = p.get("downpipe")
    build_gutter(bm, {"length": p["length"], "outlets": [dp["x"]] if dp else []}, mi)
    if dp:
        off, drop = float(dp["offset"]), float(dp["drop"])
        build_downspout(
            _Xform(bm, 0.0, (float(dp["x"]), -off / 2, -drop)),
            {"height": drop + 0.03, "offset": off},
            mi,
        )


# --------------------------------------------------------------------------- shell


def _wall_noise(u: float, z: float, seed: float) -> float:
    """-1..1 field: the long waves of an old rendered brick wall plus the hand-laid unevenness
    of each patch (a per-point jitter, so neighbouring grid faces really change direction)."""
    wave = 0.5 * math.sin(1.9 * u + 0.7 * z + seed) + 0.5 * math.sin(4.1 * u - 3.7 * z + 1.7 * seed)
    h = math.sin(u * 127.1 + z * 311.7 + seed * 74.7) * 43758.5453
    jitter = 2.0 * (h - math.floor(h)) - 1.0
    return 0.45 * wave + 0.55 * jitter


def relief_wall_mesh(
    length: float,
    height: float,
    t: float,
    holes: Sequence[tuple[float, float, float, float]],
    *,
    chamfer: float = 0.015,
    relief: float = 0.0,
    step: float | None = None,
    seed: float = 0.0,
) -> tuple[list[Pt3], list[list[int]]]:
    """Closed wall slab with through-holes, eased arrises and an uneven face (``slab_with_holes``
    frame: u = 0..`length` along +X, z = 0..`height`, front y = 0 facing -Y, back y = `t`).

    One grid runs through every hole edge, the wall's outline and a line `chamfer` outside
    each of them: every vertex on the solid's 2D outline is pulled `chamfer` into the wall on
    both faces, so reveals and wall ends meet the faces in two 45 deg arrises instead of a raw
    90 deg corner. With `relief`, both faces undulate by up to that many metres on a `step`
    grid (fading out toward the arrises), so a 6 m wall is not one dead flat panel.
    """
    c = float(chamfer)
    key_u = {0.0, length, c, length - c}
    key_z = {0.0, height, c, height - c}
    for a0, a1, z0, z1 in holes:
        key_u |= {a0, a1, a0 - c, a1 + c}
        key_z |= {z0, z1, z0 - c, z1 + c}

    def axis(keys: set[float], top: float) -> list[float]:
        ks = sorted(k for k in keys if -1e-9 <= k <= top + 1e-9)
        if step:
            n = max(1, round(top / step))
            for i in range(1, n):
                v = top * i / n
                if all(abs(v - k) > 2.5 * c for k in ks):
                    ks.append(v)
        out: list[float] = []
        for v in sorted(ks):
            if not out or v - out[-1] > 1e-6:
                out.append(min(max(v, 0.0), top))
        return out

    us, zs = axis(key_u, length), axis(key_z, height)
    nu, nz = len(us), len(zs)

    def solid(i: int, j: int) -> bool:
        if not (0 <= i < nu - 1 and 0 <= j < nz - 1):
            return False
        uc, zc = (us[i] + us[i + 1]) / 2, (zs[j] + zs[j + 1]) / 2
        return not any(a0 < uc < a1 and z0 < zc < z1 for a0, a1, z0, z1 in holes)

    def fade(u: float, z: float) -> float:
        d = min(u, length - u, z, height - z)
        for a0, a1, z0, z1 in holes:
            du = max(a0 - u, 0.0, u - a1)
            dz = max(z0 - z, 0.0, z - z1)
            d = min(d, math.hypot(du, dz))
        return min(1.0, max(0.0, (d - c) / 0.15))

    verts: list[Pt3] = []
    front: dict[tuple[int, int], int] = {}
    back: dict[tuple[int, int], int] = {}
    for i in range(nu):
        for j in range(nz):
            cells = [solid(i - di, j - dj) for di in (0, 1) for dj in (0, 1)]
            if not any(cells):
                continue
            u, z = us[i], zs[j]
            edge = not all(cells)
            w = 0.0 if edge or not relief else relief * fade(u, z)
            yf = c if edge else w * _wall_noise(u, z, seed)
            yb = t - c if edge else t - w * _wall_noise(u, z, seed + 5.3)
            front[(i, j)] = len(verts)
            verts.append((u, yf, z))
            back[(i, j)] = len(verts)
            verts.append((u, yb, z))
    F, B = front, back
    faces: list[list[int]] = []
    for i in range(nu - 1):
        for j in range(nz - 1):
            if not solid(i, j):
                continue
            faces.append([F[i, j], F[i + 1, j], F[i + 1, j + 1], F[i, j + 1]])
            faces.append([B[i, j + 1], B[i + 1, j + 1], B[i + 1, j], B[i, j]])
            if not solid(i - 1, j):
                faces.append([F[i, j], F[i, j + 1], B[i, j + 1], B[i, j]])
            if not solid(i + 1, j):
                faces.append([F[i + 1, j + 1], F[i + 1, j], B[i + 1, j], B[i + 1, j + 1]])
            if not solid(i, j - 1):
                faces.append([F[i + 1, j], F[i, j], B[i, j], B[i + 1, j]])
            if not solid(i, j + 1):
                faces.append([F[i, j + 1], F[i + 1, j + 1], B[i + 1, j + 1], B[i, j + 1]])
    return verts, faces


def _wall_slab(
    bm: Any,
    length: float,
    height: float,
    t: float,
    holes: Sequence[tuple[float, float, float, float]],
    rz: float,
    off: Sequence[float],
    mat: int,
    **relief: Any,
) -> None:
    mesh = relief_wall_mesh(length, height, t, holes, **relief)
    add_mesh(_Xform(bm, rz, off), mesh, mat_idx=mat)


#: side -> (rotation, along-axis mapping from a world coordinate to the slab's u).
_SIDES = ("front", "right", "back", "left")


def _side_frame(side: str, X: float, Y: float, t: float) -> tuple[float, float, Pt3]:
    """(length, rz, offset) for the wall slab of one side (front/back full width)."""
    if side == "front":
        return X, 0.0, (-X / 2, -Y / 2, 0.0)
    if side == "back":
        return X, 180.0, (X / 2, Y / 2, 0.0)
    L = Y - 2 * t
    if side == "right":
        return L, 90.0, (X / 2, -L / 2, 0.0)
    return L, -90.0, (-X / 2, L / 2, 0.0)


def _u_of(side: str, at: float, X: float, Y: float, t: float) -> float:
    L = Y - 2 * t
    return {
        "front": at + X / 2,
        "back": X / 2 - at,
        "right": at + L / 2,
        "left": L / 2 - at,
    }[side]


def shell_openings(p: Mapping[str, Any], side: str) -> list[tuple[float, float, float, float]]:
    """Opening rectangles (u0, u1, z0, z1) of one wall in its slab frame."""
    X, Y, t = float(p["x"]), float(p["y"]), float(p.get("wall_t", 0.24))
    out = []
    for o in p.get("openings") or []:
        if o["side"] != side:
            continue
        u = _u_of(side, float(o["at"]), X, Y, t)
        w = float(o["width"])
        out.append((u - w / 2, u + w / 2, float(o["sill"]), float(o["head"])))
    return out


def _band(bm: Any, side: str, X: float, Y: float, z: float, sec, cuts, mat: int) -> None:
    """Horizontal band on one face, interrupted by `cuts` (along-wall world intervals)."""
    hx, hy = X / 2, Y / 2
    if side == "front":
        a, b, fixed, axis, direction = -hx, hx, -hy, 0, 1
    elif side == "back":
        a, b, fixed, axis, direction = -hx, hx, hy, 0, -1
    elif side == "right":
        a, b, fixed, axis, direction = -hy, hy, hx, 1, 1
    else:
        a, b, fixed, axis, direction = -hy, hy, -hx, 1, -1
    ext = 0.05  # run past the corner so the bands of two faces meet
    spans, x = [], a - ext
    for c0, c1 in sorted(cuts):
        if c1 <= x or c0 >= b + ext:
            continue
        if c0 - x > 0.05:
            spans.append((x, c0))
        x = max(x, c1)
    if b + ext - x > 0.05:
        spans.append((x, b + ext))
    for s0, s1 in spans:
        pts = [s0, s1] if direction > 0 else [s1, s0]
        path = []
        for s in pts:
            path.append((s, fixed, z) if axis == 0 else (fixed, s, z))
        add_sweep(bm, sec, path, up=UP, end_ease=0.004, mat_idx=mat)


def _raw_town_shell(bm: Any, p: Mapping[str, Any], mi: Mapping[str, int]) -> None:
    """Brick wall shell with real through-openings, proud concrete plinth, belt and cornice."""
    X, Y, H = float(p["x"]), float(p["y"]), float(p["wall_h"])
    t = float(p.get("wall_t", 0.24))
    brick = _idx(mi, "wall")
    plinth = _idx(mi, "plinth", "wall")
    trim = _idx(mi, "trim", "plinth")
    for side in _SIDES:
        length, rz, off = _side_frame(side, X, Y, t)
        _wall_slab(
            bm,
            length,
            H,
            t,
            shell_openings(p, side),
            rz,
            off,
            brick,
            chamfer=0.015,
            relief=float(p.get("relief", 0.012)),
            step=0.25,
            seed=_SIDES.index(side) * 2.3,
        )
    ph = float(p.get("plinth_h", 0.35))
    pp = 0.035
    if ph > 0:
        for side in _SIDES:
            holes = [(a, b, z0, min(z1, ph)) for a, b, z0, z1 in shell_openings(p, side) if z0 < ph]
            if side in ("front", "back"):
                length, rz, off = _side_frame(side, X + 2 * pp, Y + 2 * pp, 0.0)
                holes = [(a + pp, b + pp, z0, z1) for a, b, z0, z1 in holes]
            else:
                length = Y
                rz = 90.0 if side == "right" else -90.0
                off = (X / 2 + pp, -Y / 2, 0.0) if side == "right" else (-X / 2 - pp, Y / 2, 0.0)
                holes = [(a + t, b + t, z0, z1) for a, b, z0, z1 in holes]
            _wall_slab(bm, length, ph, pp, holes, rz, off, plinth, chamfer=0.008)
    band = ease_polygon_corners(
        [(0.0, 0.0), (0.04, 0.012), (0.045, 0.05), (0.03, 0.06), (0.045, 0.10), (0.0, 0.12)],
        0.003,
    )
    cornice = ease_polygon_corners(
        [
            (0.0, 0.0),
            (0.03, 0.0),
            (0.03, 0.04),
            (0.07, 0.07),
            (0.10, 0.13),
            (0.10, 0.16),
            (0.0, 0.16),
        ],
        0.003,
    )
    skip = {str(s) for s in p.get("belt_skip", [])}
    for side in _SIDES:
        along = {}
        for o in p.get("openings") or []:
            if o["side"] == side:
                along.setdefault("ops", []).append(o)
        for z in p.get("belts") or []:
            if side in skip:
                continue
            cuts = [
                (
                    float(o["at"]) - float(o["width"]) / 2 - 0.06,
                    float(o["at"]) + float(o["width"]) / 2 + 0.06,
                )
                for o in along.get("ops", [])
                if float(o["sill"]) - 0.02 < z + 0.12 and float(o["head"]) + 0.2 > z
            ]
            _band(bm, side, X, Y, float(z), band, cuts, trim)
        if p.get("cornice", True):
            _band(bm, side, X, Y, H - 0.20, cornice, [], trim)


# --------------------------------------------------------------------------- registry


_RAW: dict[str, RawBuilder] = {
    "window_unit": _raw_window,
    "door_unit": _raw_door,
    "shopfront_unit": _raw_shopfront,
    "awning_unit": _raw_awning,
    "balcony_unit": _raw_balcony,
    "sign_unit": _raw_sign,
    "town_roof": _raw_town_roof,
    "eaves_gutter": _raw_gutter,
    "town_shell": _raw_town_shell,
}

#: Pieces built straight in the asset frame (no turn, no recentring).
_ASSET_FRAME = {"town_shell"}


def _child_steps(piece: str, p: Mapping[str, Any], mi: Mapping[str, int]) -> list[Any]:
    if piece == "sign_unit":
        face = _sign_face(p)
        return [lambda bm: face(bm, p, mi)]
    return []


def _make(piece: str) -> Callable[..., None]:
    raw = _RAW[piece]

    def build(bm: Any, p: Mapping[str, Any], mi: Mapping[str, int]) -> None:
        if piece in _ASSET_FRAME:
            raw(bm, p, mi)
        else:
            emit(bm, piece, raw, p, mi)

    build.__name__ = f"build_{piece}"
    build.__doc__ = raw.__doc__
    return build


PIECES: dict[str, Callable[..., None]] = {name: _make(name) for name in _RAW}
UV_SCALE = {name: 1.0 for name in _RAW}


def _sign_children(params: Mapping[str, Any]) -> list[tuple[str, Any]]:
    """The painted face of a sign as its own mesh ``<asset>_Face`` (decal target)."""
    p = dict(params)
    mi: dict[str, int] = {}
    rz, off = placement("sign_unit", _raw_sign, p, mi, _child_steps("sign_unit", p, mi))
    face = _sign_face(p)
    return [("Face", lambda bm: face(_Xform(bm, rz, off), p, mi))]


CHILDREN = {"sign_unit": _sign_children}


def raw_origin(piece: str, params: Mapping[str, Any], roles: Sequence[str]) -> Pt3:
    """Where the raw-frame origin (opening bottom centre / mounting line) lands in the asset frame,
    and the turn applied: ``(x, y, z)`` with the rotation from :func:`turn_of`."""
    if piece in _ASSET_FRAME:
        return (0.0, 0.0, 0.0)
    mi = {r: i for i, r in enumerate(roles)}
    _rz, off = placement(piece, _RAW[piece], params, mi, _child_steps(piece, params, mi))
    return off


def turn_of(piece: str) -> float:
    if piece in _ASSET_FRAME or piece in _NO_TURN:
        return 0.0
    return 180.0
