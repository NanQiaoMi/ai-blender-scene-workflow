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
    tr = float(p.get("transom", 0.0))
    if tr > 0:  # fixed glazed light over the leaves, on its own transom bar
        glass = _idx(mi, "glass", "trim")
        zt = h - tr
        add_rounded_box(
            bm, (0.0, yf + fd / 2, zt), AXES_XYZ, (w - 2 * fw, fd, fw), radius=0.008, mat_idx=wood
        )
        add_rounded_box(
            bm,
            (0.0, yf + fd / 2, zt + (tr - fw / 2) / 2 + fw / 4),
            AXES_XYZ,
            (w - 2 * fw, 0.006, tr - fw / 2),
            radius=0.002,
            segments=1,
            mat_idx=glass,
        )
        for k in (1, 2):
            add_rounded_box(
                bm,
                (-w / 2 + fw + (w - 2 * fw) * k / 3, yf + fd / 2, zt + tr / 2),
                AXES_XYZ,
                (0.035, 0.05, tr - fw / 2),
                radius=0.006,
                mat_idx=wood,
            )
        top = zt - fw / 2
    else:
        top = h - fw
    lx0, lx1 = -w / 2 + fw + 0.004, w / 2 - fw - 0.004
    lh = top - 0.012
    n_leaves = int(p.get("leaves", 2))
    gap = 0.008
    lw = (lx1 - lx0 - gap * (n_leaves - 1)) / n_leaves
    spans = [(lx0 + k * (lw + gap), lx0 + k * (lw + gap) + lw) for k in range(n_leaves)]
    face = yf - 0.012
    seed = float(p.get("seed", 0))
    leaf = p.get("leaf", "plank")
    if leaf == "iron" and p.get("track"):
        _sliding_iron_leaf(bm, w, h, float(p.get("slide", 0.0)), metal, seed)
    elif leaf == "iron":
        _iron_leaves(bm, spans, lh, face, metal)
    elif leaf == "glazed":
        _glazed_leaves(bm, spans, lh, face, mi, seed)
    else:
        _plank_leaves(bm, spans, lh, face, wood, metal, seed)
    if p.get("hasp"):
        _bolt_and_hasp(bm, spans[0], lh, face + 0.012, lx1, metal)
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


def _bolt_and_hasp(bm, span, lh, y, x_jamb, metal) -> None:
    """Surface barrel bolt near the top of the leaf and a padlocked hasp at lock height."""
    x0, x1 = span
    for zb in (lh - 0.25, 0.30):  # barrel bolts: back plate, barrel, shot bolt and knob
        xc = x1 - 0.16
        add_rounded_box(
            bm,
            (xc, y + 0.003, zb),
            AXES_XYZ,
            (0.18, 0.006, 0.05),
            radius=0.002,
            segments=1,
            mat_idx=metal,
        )
        add_rod(
            bm,
            (xc - 0.08, y + 0.016, zb),
            (x_jamb + 0.03, y + 0.016, zb),
            0.011,
            segments=10,
            end_ease=0.003,
            mat_idx=metal,
        )
        add_rod(
            bm,
            (xc - 0.02, y + 0.016, zb),
            (xc - 0.02, y + 0.05, zb + 0.01),
            0.006,
            segments=8,
            mat_idx=metal,
        )
        add_lathe_axis(
            bm,
            ease_polygon_corners([(0.0, 0.0), (0.012, 0.0), (0.012, 0.016), (0.0, 0.018)], 0.003),
            origin=(xc - 0.02, y + 0.05, zb + 0.01),
            axis=POS_Y,
            segments=10,
            mat_idx=metal,
        )
        for dx in (-0.07, 0.07):
            add_screw_head(
                bm, (xc + dx, y + 0.006, zb), POS_Y, 0.006, height=0.003, segments=6, mat_idx=metal
            )
    zh = 1.05
    add_rounded_box(  # hinged hasp strap over the staple
        bm,
        (x1 - 0.06, y + 0.008, zh),
        AXES_XYZ,
        (0.16, 0.008, 0.045),
        radius=0.003,
        mat_idx=metal,
    )
    add_ring(  # staple on the frame
        bm,
        ease_polygon_corners(
            [(0.016, -0.004), (0.024, -0.004), (0.024, 0.004), (0.016, 0.004)], 0.002
        ),
        origin=(x1 + 0.03, y + 0.02, zh),
        axis=(0.0, 0.0, 1.0),
        segments=14,
        mat_idx=metal,
    )
    add_rounded_box(  # padlock body and shackle
        bm,
        (x1 + 0.03, y + 0.035, zh - 0.06),
        AXES_XYZ,
        (0.05, 0.022, 0.055),
        radius=0.008,
        mat_idx=metal,
    )
    add_ring(
        bm,
        ease_polygon_corners(
            [(0.016, -0.004), (0.022, -0.004), (0.022, 0.004), (0.016, 0.004)], 0.002
        ),
        origin=(x1 + 0.03, y + 0.035, zh - 0.025),
        axis=(0.0, 1.0, 0.0),
        segments=14,
        mat_idx=metal,
    )


def _iron_leaves(bm, spans, lh, face, metal) -> None:
    """Riveted steel-plate leaves: plate, an angle frame round the edge on the street face,
    horizontal stiffeners with rivet rows, and a drop handle."""
    for k, (x0, x1) in enumerate(spans):
        lw, xc = x1 - x0, (x0 + x1) / 2
        n = max(2, round(lh / 0.7))
        for j in range(n):  # one plate per stiffener bay, butted under the stiffeners
            add_rounded_box(
                bm,
                (xc, face - 0.003, lh * (j + 0.5) / n + 0.006),
                AXES_XYZ,
                (lw, 0.006, lh / n - 0.004),
                radius=0.002,
                segments=1,
                mat_idx=metal,
            )
        for cx, cz, sx, sz in (
            (xc, 0.036, lw, 0.06),
            (xc, lh - 0.024, lw, 0.06),
            (x0 + 0.03, lh / 2 + 0.006, 0.06, lh - 0.12),
            (x1 - 0.03, lh / 2 + 0.006, 0.06, lh - 0.12),
        ):
            add_rounded_box(
                bm, (cx, face + 0.012, cz), AXES_XYZ, (sx, 0.024, sz), radius=0.004, mat_idx=metal
            )
        nr = max(2, round((lw - 0.12) / 0.15))
        for j in range(1, n):
            z = lh * j / n
            add_rounded_box(
                bm,
                (xc, face + 0.012, z),
                AXES_XYZ,
                (lw - 0.12, 0.024, 0.05),
                radius=0.004,
                mat_idx=metal,
            )
            for i in range(nr + 1):
                x = x0 + 0.06 + (lw - 0.12) * i / nr
                add_screw_head(
                    bm, (x, face + 0.024, z), POS_Y, 0.008, height=0.005, segments=6, mat_idx=metal
                )
        hx = x1 - 0.12 if k % 2 == 0 else x0 + 0.12
        zh = min(1.05, lh * 0.5)
        add_rod(bm, (hx, face + 0.024, zh), (hx, face + 0.07, zh), 0.01, segments=8, mat_idx=metal)
        add_rod(
            bm,
            (hx, face + 0.07, zh - 0.08),
            (hx, face + 0.07, zh + 0.10),
            0.012,
            segments=8,
            mat_idx=metal,
        )


def _sliding_iron_leaf(bm, w: float, h: float, slide: float, metal: int, seed: float) -> None:
    """A works door: one riveted steel leaf hung on the wall face from an overhead track by
    two wheeled hangers, pushed `slide` metres along it, with a floor guide."""
    lw = w + 0.16
    x0 = -lw / 2 + slide
    yl = 0.045
    _iron_leaves(bm, [(x0, x0 + lw)], h + 0.04, yl, metal)
    zt = h + 0.20
    xa, xb = min(-w / 2, x0) - 0.25, max(w / 2, x0 + lw) + 0.25
    add_rounded_box(
        bm,
        (0.5 * (xa + xb), 0.10, zt),
        AXES_XYZ,
        (xb - xa, 0.06, 0.08),
        radius=0.008,
        mat_idx=metal,
    )
    n = max(2, round((xb - xa) / 1.2))
    for i in range(n + 1):
        x = xa + 0.05 + (xb - xa - 0.1) * i / n
        add_rounded_box(
            bm, (x, 0.05, zt), AXES_XYZ, (0.06, 0.10, 0.14), radius=0.006, mat_idx=metal
        )
        add_screw_head(bm, (x, 0.002, zt + 0.04), POS_Y, 0.012, height=0.008, mat_idx=metal)
    for x in (x0 + 0.25, x0 + lw - 0.25):
        add_rounded_box(
            bm,
            (x, yl + 0.03, h + 0.12),
            AXES_XYZ,
            (0.05, 0.012, 0.22),
            radius=0.004,
            mat_idx=metal,
        )
        add_lathe_axis(
            bm,
            ease_polygon_corners([(0.0, 0.0), (0.06, 0.0), (0.06, 0.03), (0.0, 0.03)], 0.006),
            origin=(x, 0.085, zt + 0.07),
            axis=POS_Y,
            segments=14,
            mat_idx=metal,
        )
    add_rounded_box(
        bm,
        (w / 2 + 0.12, yl + 0.05, 0.05),
        AXES_XYZ,
        (0.10, 0.05, 0.10),
        radius=0.008,
        mat_idx=metal,
    )


def _plank_leaves(bm, spans, lh, face, wood, metal, seed) -> None:
    """Plank leaves, each its own boards with iron straps and a ring pull on the meeting stile."""
    for k, (a, b) in enumerate(spans):
        add_planks(
            bm,
            origin=(b, face, 0.006),
            along=(-1.0, 0.0, 0.0),
            length_dir=UP,
            width=b - a,
            length=lh,
            thickness=0.034,
            radius=0.004,
            seed=11.0 + 5 * k + seed,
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
        xr = b - 0.07 if k % 2 == 0 else a + 0.07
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


def _glazed_leaves(bm, spans, lh, face, mi, seed) -> None:
    """Stile-and-rail leaves: a big glazed light over a fielded bottom panel, push bar, kick
    plate; each leaf is one slab with a real hole for its glass (eased arrises all round)."""
    wood = _idx(mi, "trim")
    metal = _idx(mi, "metal", "trim")
    glass = _idx(mi, "glass", "trim")
    t = 0.045
    for k, (a, b) in enumerate(spans):
        lw = b - a
        st = min(0.11, lw * 0.14)
        g0 = lh * 0.40
        holes = [(st, lw - st, g0, lh - st)]
        add_mesh(
            _Xform(bm, 180.0, (b, face, 0.006)),
            relief_wall_mesh(lw, lh, t, holes, chamfer=0.006),
            mat_idx=wood,
        )
        add_rounded_box(
            bm,
            ((a + b) / 2, face - t / 2, 0.006 + (g0 + lh - st) / 2),
            AXES_XYZ,
            (lw - 2 * st + 0.02, 0.006, lh - st - g0 + 0.02),
            radius=0.002,
            segments=1,
            mat_idx=glass,
        )
        for zb in (g0, lh - st):  # glazing beads
            add_rounded_box(
                bm,
                ((a + b) / 2, face - 0.006, 0.006 + zb),
                AXES_XYZ,
                (lw - 2 * st, 0.014, 0.022),
                radius=0.005,
                mat_idx=wood,
            )
        add_rounded_box(  # fielded bottom panel
            bm,
            ((a + b) / 2, face + 0.006, 0.006 + (st + g0 - 0.05) / 2 + 0.02),
            AXES_XYZ,
            (lw - 2 * st - 0.04, 0.016, g0 - st - 0.09),
            radius=0.008,
            segments=2,
            mat_idx=wood,
        )
        add_rounded_box(  # kick plate
            bm,
            ((a + b) / 2, face + 0.003, 0.006 + 0.09),
            AXES_XYZ,
            (lw - 0.04, 0.004, 0.16),
            radius=0.002,
            segments=1,
            mat_idx=metal,
        )
        xr = b - 0.07 if k % 2 == 0 else a + 0.07
        z0, z1 = 0.006 + 0.30 * lh, 0.006 + 0.62 * lh
        add_rod(bm, (xr, face + 0.05, z0), (xr, face + 0.05, z1), 0.012, segments=10, mat_idx=metal)
        for zz in (z0 + 0.03, z1 - 0.03):
            add_rod(bm, (xr, face, zz), (xr, face + 0.05, zz), 0.008, segments=8, mat_idx=metal)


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

    metal_cover = p.get("cover") == "metal"
    if metal_cover:  # corrugated sheet instead of striped canvas
        _corrugated(bm, W, P, zf, can_a)
    n_str = 0 if metal_cover else max(2, round(W / stripe))
    sw = W / max(n_str, 1)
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


def _corrugated(bm: Any, W: float, P: float, zf: float, mat: int) -> None:
    """Corrugated sheet on the awning rafters: 76 mm waves, rolled edges, a turned-down drip."""
    wave, amp = 0.076, 0.009
    n = max(8, round(W / wave)) * 8
    rows = []
    for rr in range(6):
        u = rr / 5
        y = 0.03 + (P + 0.04 - 0.03) * u
        z = u * (zf - 0.02) + 0.03
        rows.append(
            [
                (-W / 2 + W * k / n, y, z + amp * math.sin(2 * math.pi * (W * k / n) / wave))
                for k in range(n + 1)
            ]
        )
    cloth_sheet(bm, rows, 0.003, mat)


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
    if p.get("rail") == "iron":
        _iron_railing(bm, L, P, st, rh, _idx(mi, "trim", "slab"), int(p.get("missing_baluster", 9)))
        return
    # Timber railing: posts, handrail and bottom rail along the three open sides, balusters between.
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


def _iron_railing(
    bm: Any, L: float, P: float, z0: float, rh: float, metal: int, missing: int
) -> None:
    """Gallery railing of round iron balusters between a tube handrail and a flat bottom bar,
    square newels at the corners and every ~2 m."""
    inset = 0.04
    path = [
        (-L / 2 + inset, 0.02),
        (-L / 2 + inset, P - inset),
        (L / 2 - inset, P - inset),
        (L / 2 - inset, 0.02),
    ]
    tube = [
        (0.022 * math.cos(a), 0.022 * math.sin(a))
        for a in (2 * math.pi * k / 10 for k in range(10))
    ]
    add_sweep(
        bm, tube, [(x, y, z0 + rh - 0.022) for x, y in path], up=UP, end_ease=0.004, mat_idx=metal
    )
    bar = rounded_rect_profile(0.04, 0.014, 0.005, segments=1, center=(0.0, 0.0))
    add_sweep(bm, bar, [(x, y, z0 + 0.09) for x, y in path], up=UP, end_ease=0.004, mat_idx=metal)
    for (xa, ya), (xb, yb) in zip(path, path[1:], strict=False):
        dx, dy = xb - xa, yb - ya
        length = math.hypot(dx, dy)
        n_post = max(1, round(length / 2.0))
        for k in range(n_post + 1):
            f = k / n_post
            add_rounded_box(
                bm,
                (xa + dx * f, ya + dy * f, z0 + rh / 2),
                AXES_XYZ,
                (0.045, 0.045, rh),
                radius=0.008,
                mat_idx=metal,
            )
        n_bal = max(2, round(length / 0.12))
        for k in range(1, n_bal):
            if length > 2.0 and k == missing:
                continue
            f = k / n_bal
            x, y = xa + dx * f, ya + dy * f
            add_rod(bm, (x, y, z0 + 0.09), (x, y, z0 + rh - 0.03), 0.009, segments=8, mat_idx=metal)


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
    lift = float(p.get("legs", 0.0))
    if lift > 0:  # free-standing on a canopy: iron posts and back braces instead of standoffs
        for x in (-W * 0.36, W * 0.36):
            add_rounded_box(
                bm,
                (x, so / 2, (lift + H * 0.7) / 2),
                AXES_XYZ,
                (0.05, 0.05, lift + H * 0.7),
                radius=0.006,
                mat_idx=metal,
            )
            add_rod(
                bm,
                (x, so / 2 - 0.02, lift + 0.25),
                (x, -0.42, 0.02),
                0.012,
                segments=8,
                mat_idx=metal,
            )
            for y in (so / 2, -0.42):
                add_rounded_box(
                    bm,
                    (x, y, 0.006),
                    AXES_XYZ,
                    (0.12, 0.12, 0.012),
                    radius=0.003,
                    segments=1,
                    mat_idx=metal,
                )
        bm = _Xform(bm, 0.0, (0.0, 0.0, lift))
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
    if p.get("brackets"):  # cast-iron scroll brackets holding the board ends off the wall
        for sx in (-1.0, 1.0):
            x = sx * (W / 2 + 0.05)
            add_rod(bm, (x, 0.0, H * 0.85), (x, face_y + 0.03, H * 0.85), 0.012, mat_idx=metal)
            add_rod(bm, (x, 0.0, H * 0.15), (x, face_y + 0.03, H * 0.15), 0.012, mat_idx=metal)
            add_rod(
                bm,
                (x, face_y + 0.03, H * 0.15),
                (x, face_y + 0.03, H * 0.85),
                0.012,
                mat_idx=metal,
            )
            for zc, rr in ((H * 0.62, 0.075), (H * 0.36, 0.06)):
                add_ring(
                    bm,
                    ease_polygon_corners(
                        [
                            (rr - 0.009, -0.009),
                            (rr + 0.009, -0.009),
                            (rr + 0.009, 0.009),
                            (rr - 0.009, 0.009),
                        ],
                        0.003,
                    ),
                    origin=(x, (face_y + 0.03) / 2, zc),
                    axis=(1.0, 0.0, 0.0),
                    segments=20,
                    mat_idx=metal,
                )
            for y in (0.0,):
                add_rounded_box(
                    bm,
                    (x, y + 0.004, H / 2),
                    AXES_XYZ,
                    (0.05, 0.008, H * 0.9),
                    radius=0.002,
                    mat_idx=metal,
                )
    n_lamps = int(p.get("lamps", 0))
    for k in range(n_lamps):  # gooseneck flood lamps over the board, shades aimed at the face
        x = -W / 2 + W * (k + 0.5) / n_lamps
        reach = face_y + 0.34
        pts = [
            (x, so + _SIGN_BATTEN / 2, H - 0.10),
            (x, so + _SIGN_BATTEN / 2, H + 0.12),
            (x, face_y + 0.10, H + 0.26),
            (x, reach - 0.08, H + 0.30),
            (x, reach, H + 0.24),
        ]
        for a, b in zip(pts, pts[1:], strict=False):
            add_rod(bm, a, b, 0.011, segments=8, mat_idx=metal)
        add_lathe_axis(
            bm,
            ease_polygon_corners([(0.0, 0.0), (0.03, 0.0), (0.085, -0.10), (0.0, -0.10)], 0.004),
            origin=(x, reach, H + 0.25),
            segments=12,
            mat_idx=metal,
        )
        add_rounded_box(
            bm,
            (x, so + 0.004, H - 0.10),
            AXES_XYZ,
            (0.06, 0.008, 0.08),
            radius=0.002,
            mat_idx=metal,
        )
    for x in (-W * 0.36, W * 0.36) if lift <= 0 else ():
        for z in (H * 0.25, H * 0.75):
            add_rod(bm, (x, 0.0, z), (x, so + 0.004, z), 0.011, segments=8, mat_idx=metal)
            add_rounded_box(
                bm, (x, 0.004, z), AXES_XYZ, (0.07, 0.008, 0.07), radius=0.002, mat_idx=metal
            )


def _sign_face(p: Mapping[str, Any]) -> RawBuilder:
    W, H, so = _sign_dims(p)
    face_y = so + _SIGN_BATTEN + _SIGN_PLANK

    lift = float(p.get("legs", 0.0))

    def raw(bm: Any, _p: Mapping[str, Any], _mi: Mapping[str, int]) -> None:
        add_planks(
            _Xform(bm, 0.0, (0.0, 0.0, lift)) if lift > 0 else bm,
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


# --------------------------------------------------------------------------- canopy / showcase


def _globe_lamp(bm: Any, x: float, y: float, z: float, metal: int, bulb: int) -> None:
    """Ceiling rose, short stem and an opal globe hanging from `z`."""
    add_lathe_axis(
        bm,
        [(0.0, 0.0), (0.075, 0.0), (0.07, -0.02), (0.03, -0.035), (0.0, -0.035)],
        origin=(x, y, z),
        segments=14,
        mat_idx=metal,
    )
    add_rod(bm, (x, y, z - 0.03), (x, y, z - 0.10), 0.008, segments=8, mat_idx=metal)
    r = 0.085
    prof = [(0.0, 0.0), (0.03, 0.0)] + [
        (r * math.sin(math.pi * k / 10), -r + r * math.cos(math.pi * k / 10) - 0.005)
        for k in range(2, 11)
    ]
    add_lathe_axis(bm, prof, origin=(x, y, z - 0.10), segments=16, mat_idx=bulb)


def _raw_canopy(bm: Any, p: Mapping[str, Any], mi: Mapping[str, int]) -> None:
    """Cantilevered concrete entrance canopy; raw origin = wall line centre at the slab
    underside. Thicker at the wall, an upstand lip and drip at the front, globe lamps below."""
    W, P = float(p["width"]), float(p["projection"])
    tw, te = float(p.get("thick_wall", 0.24)), float(p.get("thick_edge", 0.14))
    slab = _idx(mi, "slab")
    metal = _idx(mi, "metal", "slab")
    bulb = _idx(mi, "bulb", "metal")
    lip = float(p.get("lip", 0.10))
    sec = ease_polygon_corners(
        [
            (0.0, 0.0),
            (P - 0.04, tw - te),
            (P, tw - te + 0.02),
            (P, tw + lip),
            (P - 0.07, tw + lip),
            (P - 0.07, tw),
            (0.0, tw),
        ],
        0.008,
    )
    add_sweep(bm, sec, [(W / 2, 0.0, 0.0), (-W / 2, 0.0, 0.0)], up=UP, end_ease=0.008, mat_idx=slab)
    # Drip groove bead under the front edge, flashing strip where the slab meets the wall.
    add_rounded_box(
        bm,
        (0.0, P - 0.09, tw - te - 0.012),
        AXES_XYZ,
        (W - 0.12, 0.02, 0.02),
        radius=0.006,
        mat_idx=slab,
    )
    add_rounded_box(
        bm, (0.0, 0.02, tw + 0.03), AXES_XYZ, (W, 0.04, 0.06), radius=0.01, mat_idx=slab
    )
    if p.get("consoles"):  # tapered, stepped concrete consoles under the slab ends
        yc = P * 0.72
        zc = (tw - te) * (yc / P)
        for sgn in (-1.0, 1.0):
            x = sgn * (W / 2 - 0.18)
            for w, drop, inset in ((0.16, 0.50, 0.0), (0.22, 0.12, 0.05)):
                prof = ease_polygon_corners(
                    [
                        (0.0, -drop),
                        (0.06, -drop),
                        (yc - inset, zc - 0.02),
                        (yc - inset, zc + 0.01),
                        (0.0, 0.01),
                    ],
                    0.012,
                )
                add_sweep(
                    bm,
                    prof,
                    [(x + w / 2, 0.0, 0.0), (x - w / 2, 0.0, 0.0)],
                    up=UP,
                    end_ease=0.01,
                    mat_idx=slab,
                )
    n = int(p.get("lamps", 2))
    for k in range(n):
        x = -W / 2 + W * (k + 0.5) / n if n > 1 else 0.0
        y = P * 0.62
        z_under = (tw - te) * (y / P)
        _globe_lamp(bm, x, y, z_under, metal, bulb)
    if p.get("ties"):
        for sgn in (-1.0, 1.0):
            x = sgn * (W / 2 - 0.25)
            add_rod(
                bm, (x, P - 0.12, tw + 0.05), (x, 0.0, tw + 1.1), 0.012, segments=8, mat_idx=metal
            )
            add_rounded_box(
                bm,
                (x, 0.006, tw + 1.1),
                AXES_XYZ,
                (0.10, 0.012, 0.14),
                radius=0.003,
                segments=1,
                mat_idx=metal,
            )


def _raw_poster_case(bm: Any, p: Mapping[str, Any], mi: Mapping[str, int]) -> None:
    """Wall-hung lit poster showcase: timber carcass, moulded glazed front frame, poster panel,
    a little hood with a strip lamp; raw origin = wall plane, bottom centre."""
    W, H = float(p["width"]), float(p["height"])
    D = float(p.get("depth", 0.14))
    wood = _idx(mi, "trim")
    glass = _idx(mi, "glass", "trim")
    poster = _idx(mi, "poster", "trim")
    metal = _idx(mi, "metal", "trim")
    t = 0.03
    add_planks(  # tongue-and-groove back boards
        bm,
        origin=(-W / 2, t, 0.0),
        along=X_AXIS,
        length_dir=UP,
        width=W,
        length=H,
        thickness=t,
        radius=0.003,
        seed=W * 3.7,
        plank_w=(0.11, 0.15),
        gap=(0.002, 0.004),
        mat_idx=wood,
    )
    for center, size in (
        ((-W / 2 + t / 2, D / 2, H / 2), (t, D, H)),
        ((W / 2 - t / 2, D / 2, H / 2), (t, D, H)),
        ((0.0, D / 2, t / 2), (W, D, t)),
        ((0.0, D / 2, H - t / 2), (W, D, t)),
    ):
        add_rounded_box(bm, center, AXES_XYZ, size, radius=0.006, segments=2, mat_idx=wood)
    pw = (W - 2 * t - 0.10) / 2  # two posters side by side, pinned
    for sgn in (-1.0, 1.0):
        xc = sgn * (pw / 2 + 0.02)
        add_rounded_box(
            bm,
            (xc, t + 0.004, H / 2),
            AXES_XYZ,
            (pw, 0.004, H - 2 * t - 0.08),
            radius=0.002,
            segments=1,
            mat_idx=poster,
        )
        for zz in (H - t - 0.07, t + 0.07):
            for xx in (xc - pw / 2 + 0.03, xc + pw / 2 - 0.03):
                add_screw_head(
                    bm, (xx, t + 0.006, zz), POS_Y, 0.006, height=0.004, segments=6, mat_idx=metal
                )
    sec = ease_polygon_corners([(0.0, 0.0), (0.07, 0.0), (0.06, 0.03), (0.0, 0.035)], 0.005)
    add_profiled_frame(bm, (-W / 2, D + 0.035, 0.0), X_AXIS, UP, W, H, sec, mat_idx=wood)
    for sgn in (-1.0, 1.0):  # two glazed lights either side of a centre mullion
        add_rounded_box(
            bm,
            (sgn * ((W - 0.12) / 4 + 0.012), D - 0.01, H / 2),
            AXES_XYZ,
            ((W - 0.12) / 2 - 0.024, 0.006, H - 0.12),
            radius=0.002,
            segments=1,
            mat_idx=glass,
        )
    add_rounded_box(
        bm,
        (0.0, D + 0.01, H / 2),
        AXES_XYZ,
        (0.05, 0.05, H - 0.06),
        radius=0.008,
        segments=2,
        mat_idx=wood,
    )
    add_rounded_box(
        bm,
        (0.0, D / 2 + 0.06, H + 0.05),
        AXES_XYZ,
        (W + 0.12, D + 0.14, 0.05),
        radius=0.01,
        segments=2,
        mat_idx=wood,
    )
    add_rod(
        bm,
        (-W / 2 + 0.1, D + 0.05, H),
        (W / 2 - 0.1, D + 0.05, H),
        0.018,
        segments=10,
        mat_idx=metal,
    )
    add_screw_head(
        bm, (W / 2 - 0.12, D + 0.035, H * 0.5), POS_Y, 0.012, height=0.01, segments=8, mat_idx=metal
    )


# --------------------------------------------------------------------------- roof / gutter


def roof_surface_z(p: Mapping[str, Any], y: float) -> float:
    """Top of the tile field at depth `y` on a gable roof (roof frame: z = 0 eaves underside)."""
    from blender_lib.kits.exterior import FASCIA_H

    theta = math.radians(float(p.get("pitch_deg", 28.0)))
    return FASCIA_H - 0.02 + (float(p["eaves_y"]) / 2 - abs(y)) * math.tan(theta) + 0.05


def _chimney(bm: Any, ch: Mapping[str, Any], brick: int, pot: int) -> None:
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
        mat_idx=pot,
    )


def _water_tank(
    bm: Any, p: Mapping[str, Any], tk: Mapping[str, Any], mi: Mapping[str, int]
) -> None:
    """Concrete rooftop water tank on four legs straddling the ridge, with lid, pipe and aerial."""
    x, y = float(tk["x"]), float(tk["y"])
    w, d, h = float(tk.get("w", 1.5)), float(tk.get("d", 1.5)), float(tk.get("h", 1.0))
    leg = float(tk.get("leg", 0.6))
    conc = _idx(mi, "render", "trim")
    metal = _idx(mi, "metal", "trim")
    zb = max(roof_surface_z(p, y - d / 2), roof_surface_z(p, y + d / 2), roof_surface_z(p, y))
    zb += leg
    for sx in (-1, 1):
        for sy in (-1, 1):
            lx, ly = x + sx * (w / 2 - 0.1), y + sy * (d / 2 - 0.1)
            z0 = roof_surface_z(p, ly) - 0.05
            add_rounded_box(
                bm,
                (lx, ly, (z0 + zb) / 2),
                AXES_XYZ,
                (0.16, 0.16, zb - z0),
                radius=0.012,
                segments=2,
                mat_idx=conc,
            )
    add_rounded_box(
        bm, (x, y, zb + h / 2), AXES_XYZ, (w, d, h), radius=0.03, segments=2, mat_idx=conc
    )
    add_rounded_box(
        bm,
        (x, y, zb + h + 0.03),
        AXES_XYZ,
        (w + 0.06, d + 0.06, 0.06),
        radius=0.015,
        segments=2,
        mat_idx=conc,
    )
    add_rounded_box(
        bm, (x + w * 0.2, y, zb + h + 0.08), AXES_XYZ, (0.5, 0.5, 0.05), radius=0.01, mat_idx=metal
    )
    add_rod(
        bm,
        (x - w / 2 - 0.03, y, zb + 0.2),
        (x - w / 2 - 0.03, y, roof_surface_z(p, y) - 0.02),
        0.025,
        segments=10,
        mat_idx=metal,
    )
    mx, my = x + w / 2 - 0.1, y - d / 2 + 0.1
    add_rod(bm, (mx, my, zb + h), (mx, my, zb + h + 1.6), 0.015, segments=8, mat_idx=metal)
    for k, half in enumerate((0.55, 0.45, 0.35, 0.25)):
        z = zb + h + 1.0 + 0.16 * k
        add_rod(bm, (mx - half, my, z), (mx + half, my, z), 0.006, segments=6, mat_idx=metal)


def _solar_heater(
    bm: Any, p: Mapping[str, Any], so: Mapping[str, Any], mi: Mapping[str, int]
) -> None:
    """Evacuated-tube solar water heater on the front slope: frame, glass tubes, header tank."""
    x, y = float(so["x"]), float(so["y"])
    n = int(so.get("tubes", 14))
    length = float(so.get("length", 1.6))
    metal = _idx(mi, "metal", "trim")
    glass = _idx(mi, "glass", "metal")
    tilt = math.radians(float(so.get("tilt", 40.0)))
    pitch = 0.075
    W = n * pitch
    yb, zb = y, roof_surface_z(p, y) + 0.12
    yt, zt = y + length * math.cos(tilt), zb + length * math.sin(tilt)
    for sx in (-1, 1):
        xx = x + sx * (W / 2 + 0.04)
        add_rod(bm, (xx, yb, zb), (xx, yt, zt), 0.018, segments=8, mat_idx=metal)
        for yy, zz in ((yt, zt), (yb, zb)):
            add_rod(
                bm,
                (xx, yy, zz),
                (xx, yy, roof_surface_z(p, yy) - 0.02),
                0.016,
                segments=8,
                mat_idx=metal,
            )
    add_rod(
        bm, (x - W / 2 - 0.05, yb, zb), (x + W / 2 + 0.05, yb, zb), 0.02, segments=8, mat_idx=metal
    )
    for k in range(n):
        xx = x - W / 2 + pitch * (k + 0.5)
        add_rod(bm, (xx, yb, zb + 0.02), (xx, yt, zt - 0.05), 0.026, segments=10, mat_idx=glass)
    add_lathe_axis(
        bm,
        ease_polygon_corners([(0.0, 0.0), (0.2, 0.0), (0.2, W + 0.2), (0.0, W + 0.2)], 0.02),
        origin=(x - W / 2 - 0.1, yt + 0.05, zt + 0.12),
        axis=X_AXIS,
        segments=16,
        mat_idx=metal,
    )


def _raw_town_roof(bm: Any, p: Mapping[str, Any], mi: Mapping[str, int]) -> None:
    """Facade-kit gable roof without classical modillions, plus brick chimneys and optional
    rooftop fixtures (legged water tank with aerial, solar water heater)."""
    from blender_lib.kits.exterior import build_roof

    build_roof(bm, {**p, "modillions": False}, mi)
    brick = _idx(mi, "brick", "render")
    pot = _idx(mi, "roof_tile")
    chimneys = list(p.get("chimneys") or []) + ([p["chimney"]] if p.get("chimney") else [])
    for ch in chimneys:
        _chimney(bm, ch, brick, pot)
    if p.get("tank"):
        _water_tank(bm, p, p["tank"], mi)
    if p.get("solar"):
        _solar_heater(bm, p, p["solar"], mi)
    if p.get("monitor"):
        _monitor(bm, p, p["monitor"], mi)
    for ae in p.get("aerials") or []:
        _yagi(bm, p, ae, _idx(mi, "metal", "trim"))


def _monitor(bm: Any, p: Mapping[str, Any], mo: Mapping[str, Any], mi: Mapping[str, int]) -> None:
    """Ridge clerestory monitor of a works hall: brick base, glazed bands between posts on
    both long sides, brick end walls, a top plate and its own small tiled gable roof."""
    from blender_lib.kits.exterior import build_roof

    L, W, hg = float(mo["length"]), float(mo["width"]), float(mo.get("glass_h", 0.6))
    x = float(mo.get("x", 0.0))
    brick = _idx(mi, "brick", "render")
    glass = _idx(mi, "glass", "metal")
    metal = _idx(mi, "metal", "trim")
    z0 = roof_surface_z(p, W / 2) - 0.08
    zs = roof_surface_z(p, 0.0) + 0.10
    add_rounded_box(
        bm, (x, 0.0, (z0 + zs) / 2), AXES_XYZ, (L, W, zs - z0), radius=0.012, mat_idx=brick
    )
    for sx in (-1.0, 1.0):
        add_rounded_box(
            bm,
            (x + sx * (L / 2 - 0.12), 0.0, zs + hg / 2),
            AXES_XYZ,
            (0.24, W, hg),
            radius=0.01,
            mat_idx=brick,
        )
    n = max(2, round((L - 0.48) / 0.9))
    for sy in (-1.0, 1.0):
        add_rounded_box(
            bm,
            (x, sy * (W / 2 - 0.07), zs + hg / 2),
            AXES_XYZ,
            (L - 0.48, 0.008, hg),
            radius=0.002,
            segments=1,
            mat_idx=glass,
        )
        for i in range(n + 1):
            xx = x - (L - 0.48) / 2 + (L - 0.48) * i / n
            add_rounded_box(
                bm,
                (xx, sy * (W / 2 - 0.05), zs + hg / 2),
                AXES_XYZ,
                (0.06, 0.07, hg),
                radius=0.006,
                mat_idx=metal,
            )
        add_rounded_box(  # glazing bar
            bm,
            (x, sy * (W / 2 - 0.05), zs + hg / 2),
            AXES_XYZ,
            (L - 0.48, 0.05, 0.04),
            radius=0.005,
            mat_idx=metal,
        )
    add_rounded_box(
        bm, (x, 0.0, zs + hg + 0.05), AXES_XYZ, (L, W, 0.10), radius=0.012, mat_idx=brick
    )
    build_roof(
        _Xform(bm, 0.0, (x, 0.0, zs + hg + 0.04)),
        {
            "eaves_x": L + 0.3,
            "eaves_y": W + 0.5,
            "wall_x": L,
            "wall_y": W,
            "kind": "gable",
            "pitch_deg": float(mo.get("pitch_deg", 20.0)),
            "modillions": False,
        },
        mi,
    )


def _yagi(bm: Any, p: Mapping[str, Any], ae: Mapping[str, Any], metal: int) -> None:
    """Fishbone Yagi TV aerial on a mast clamped to the roof: boom, reflector, director rods,
    a folded dipole and a coax drop."""
    x, y, h = float(ae["x"]), float(ae["y"]), float(ae.get("h", 1.8))
    z0 = roof_surface_z(p, y) - 0.04
    zt = z0 + h
    add_rod(bm, (x, y, z0), (x, y, zt + 0.1), 0.022, segments=8, mat_idx=metal)
    add_rounded_box(
        bm, (x, y, z0 + 0.04), AXES_XYZ, (0.16, 0.16, 0.04), radius=0.006, mat_idx=metal
    )
    boom = float(ae.get("boom", 1.4))
    turn = math.radians(float(ae.get("turn", 0.0)))
    ux, uy = math.cos(turn), math.sin(turn)
    a = (x - ux * boom * 0.3, y - uy * boom * 0.3, zt)
    b = (x + ux * boom * 0.7, y + uy * boom * 0.7, zt)
    add_rod(bm, a, b, 0.012, segments=6, mat_idx=metal)
    n = 7
    for k in range(n):
        f = k / (n - 1)
        cx, cy = a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f
        half = 0.42 - 0.18 * f if k else 0.5
        add_rod(
            bm,
            (cx - uy * half, cy + ux * half, zt),
            (cx + uy * half, cy - ux * half, zt),
            0.005,
            segments=6,
            mat_idx=metal,
        )
    add_rod(bm, (x, y, zt - 0.05), (x + 0.05, y, z0 + 0.1), 0.004, segments=6, mat_idx=metal)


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
    extra_z: Sequence[float] = (),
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
    key_z = {0.0, height, c, height - c, *(float(z) for z in extra_z if 0 < z < height)}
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
    *,
    upper: tuple[float, int] | None = None,
    **relief: Any,
) -> None:
    """One wall slab; with ``upper = (z, mat)`` the faces above `z` take the second material
    (a red-brick ground floor under a rendered upper floor)."""
    xb = _Xform(bm, rz, off)
    if upper is None:
        add_mesh(xb, relief_wall_mesh(length, height, t, holes, **relief), mat_idx=mat)
        return
    zu, mat_u = upper
    verts, faces = relief_wall_mesh(length, height, t, holes, extra_z=(zu,), **relief)
    bv = [xb.verts.new(q) for q in verts]
    for f in faces:
        face = bm.faces.new([bv[i] for i in f])
        zc = sum(verts[i][2] for i in f) / len(f)
        face.material_index = mat_u if zc > zu + 1e-6 else mat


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


def shell_blocks(p: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The wall boxes of a shell: ``p["blocks"]`` (each with its centre ``cx, cy``), or the shell
    itself as one block centred on the origin (the shophouse form)."""
    if "blocks" in p:
        return [dict(b) for b in p["blocks"]]
    return [{**p, "cx": 0.0, "cy": 0.0}]


def _face_point(blk: Mapping[str, Any], side: str, at: float, out: float = 0.0) -> Pt3:
    """World point on a block's exterior face (``at`` along it, ``out`` metres proud of it)."""
    cx, cy = float(blk.get("cx", 0.0)), float(blk.get("cy", 0.0))
    hx, hy = float(blk["x"]) / 2, float(blk["y"]) / 2
    if side == "front":
        return (cx + at, cy - hy - out, 0.0)
    if side == "back":
        return (cx + at, cy + hy + out, 0.0)
    if side == "right":
        return (cx + hx + out, cy + at, 0.0)
    return (cx - hx - out, cy + at, 0.0)


#: Turn that makes a +Y-facing raw unit face out of each side (front faces -Y).
SIDE_TURN = {"front": 0.0, "back": 180.0, "right": 90.0, "left": -90.0}


def _side_axes(side: str) -> tuple[Pt3, Pt3]:
    """(along, outward) unit vectors of a block face."""
    return {
        "front": ((1.0, 0.0, 0.0), (0.0, -1.0, 0.0)),
        "back": ((-1.0, 0.0, 0.0), (0.0, 1.0, 0.0)),
        "right": ((0.0, 1.0, 0.0), (1.0, 0.0, 0.0)),
        "left": ((0.0, -1.0, 0.0), (-1.0, 0.0, 0.0)),
    }[side]


def _pilasters(bm: Any, blk: Mapping[str, Any], mat: int, cap_mat: int) -> None:
    """Proud pilasters / buttresses with a base block and a moulded capital."""
    for pl in blk.get("pilasters") or []:
        side = str(pl["side"])
        w, proud = float(pl["w"]), float(pl["proud"])
        z0 = float(pl.get("z0", blk.get("plinth_h", 0.0)))
        z1 = float(pl.get("z1", blk["wall_h"]))
        x, y, _ = _face_point(blk, side, float(pl["at"]), proud / 2 - 0.01)
        along, out = _side_axes(side)
        axes = (along, out, UP)
        add_rounded_box(
            bm,
            (x, y, (z0 + z1) / 2),
            axes,
            (w, proud + 0.02, z1 - z0),
            radius=0.018,
            segments=2,
            mat_idx=mat,
        )
        for zc, grow, hh in (
            (z0 + 0.12, 0.05, 0.24),
            (z1 - 0.10, 0.07, 0.12),
            (z1 - 0.22, 0.035, 0.07),
        ):
            bx, by, _ = _face_point(blk, side, float(pl["at"]), (proud + grow) / 2 - 0.01)
            add_rounded_box(
                bm,
                (bx, by, zc),
                axes,
                (w + grow, proud + grow + 0.02, hh),
                radius=0.012,
                segments=2,
                mat_idx=cap_mat,
            )


def _star_rings(r: float, depth: float) -> list[list[Pt3]]:
    """Five-point star in the XZ plane, lofted from the wall (y = 0) toward -Y, eased face."""

    def ring(scale: float, y: float) -> list[Pt3]:
        pts = []
        for k in range(10):
            a = math.pi / 2 + k * math.pi / 5
            rr = r * (1.0 if k % 2 == 0 else 0.42) * scale
            pts.append((rr * math.cos(a), y, rr * math.sin(a)))
        return pts

    return [ring(1.0, 0.0), ring(1.0, -depth + 0.012), ring(0.9, -depth)]


def _parapet(bm: Any, blk: Mapping[str, Any], mi: Mapping[str, int]) -> None:
    """Stepped pediments / gables above the eaves line (one dict or a list of them)."""
    pps = blk.get("parapet")
    if not pps:
        return
    for pp in pps if isinstance(pps, list) else [pps]:
        _parapet_one(bm, blk, pp, mi)


def _parapet_one(
    bm: Any, blk: Mapping[str, Any], pp: Mapping[str, Any], mi: Mapping[str, int]
) -> None:
    """Stepped civic pediment above the eaves line, coped, with an optional relief star."""
    side = str(pp.get("side", "front"))
    wall = _idx(mi, "wall")
    trim = _idx(mi, "trim", "plinth")
    t = float(pp.get("t", 0.36))
    proud = float(pp.get("proud", 0.14))
    z = float(blk["wall_h"])
    at = float(pp.get("at", 0.0))
    along, out = _side_axes(side)
    rz = SIDE_TURN[side]
    for k, (w, h) in enumerate(pp["steps"]):
        w, h = float(w), float(h)
        cx, cy, _ = _face_point(blk, side, at, proud)
        # slab frame: u along +X from its left end, front (y = 0) faces -Y; turned to the side.
        ox, oy = cx - along[0] * w / 2, cy - along[1] * w / 2
        mat = _idx(mi, "render", "wall") if k % 2 == 1 and pp.get("alternate") else wall
        _wall_slab(
            bm,
            w,
            h,
            t,
            [],
            rz,
            (ox, oy, z),
            mat,
            chamfer=0.012,
            relief=0.008,
            step=0.25,
            seed=3.1 + k,
        )
        ccx, ccy, _ = _face_point(blk, side, at, proud - t / 2)
        add_rounded_box(
            bm,
            (ccx, ccy, z + h + 0.04),
            (along, out, UP),
            (w + 0.06, t + 0.08, 0.08),
            radius=0.012,
            segments=2,
            mat_idx=trim,
        )
        z += h + 0.08
    if pp.get("star"):
        r = float(pp["star"])
        zs = float(blk["wall_h"]) + sum(float(h) + 0.08 for _w, h in pp["steps"][:2]) - r - 0.14
        sx, sy, _ = _face_point(blk, side, at, proud)
        rings = [
            [
                (sx + along[0] * qx - out[0] * qy, sy + along[1] * qx - out[1] * qy, zs + qz)
                for qx, qy, qz in ring
            ]
            for ring in _star_rings(r, 0.06)
        ]
        add_loft(bm, rings, mat_idx=_idx(mi, "emblem", "trim"))


def _entrance_steps(bm: Any, blk: Mapping[str, Any], mat: int) -> None:
    for st in blk.get("steps") or []:
        side = str(st.get("side", "front"))
        n, w = int(st["n"]), float(st["width"])
        rise = float(st.get("rise", float(blk.get("plinth_h", 0.45)) / n))
        tread = float(st.get("tread", 0.32))
        along, out = _side_axes(side)
        for k in range(n):
            depth = tread * (n - k) + 0.02
            x, y, _ = _face_point(blk, side, float(st["at"]), depth / 2 - 0.02)
            add_rounded_box(
                bm,
                (x, y, rise * (k + 1) / 2),
                (along, out, UP),
                (w + 0.24 * (n - 1 - k), depth, rise * (k + 1)),
                radius=0.012,
                segments=2,
                mat_idx=mat,
            )


def _portico(bm: Any, blk: Mapping[str, Any], mi: Mapping[str, int]) -> None:
    """Entrance portico: platform, two round columns with base and capital, a roof slab with a
    fascia and an optional relief cross on its face."""
    po = blk.get("portico")
    if not po:
        return
    side = str(po.get("side", "front"))
    render = _idx(mi, "render", "trim")
    plinth = _idx(mi, "plinth", "wall")
    W, D, H = float(po["width"]), float(po["depth"]), float(po["height"])
    at = float(po["at"])
    along, out = _side_axes(side)
    axes = (along, out, UP)
    ph = float(po.get("platform_h", blk.get("plinth_h", 0.38)))
    x, y, _ = _face_point(blk, side, at, D / 2 - 0.02)
    add_rounded_box(
        bm, (x, y, ph / 2), axes, (W - 0.2, D + 0.02, ph), radius=0.014, segments=2, mat_idx=plinth
    )
    st = float(po.get("slab_t", 0.30))
    add_rounded_box(
        bm, (x, y, H + st / 2), axes, (W, D + 0.02, st), radius=0.016, segments=2, mat_idx=render
    )
    fx, fy, _ = _face_point(blk, side, at, D + 0.01)
    add_rounded_box(
        bm,
        (fx, fy, H + st + 0.05),
        axes,
        (W + 0.08, 0.10, 0.10),
        radius=0.012,
        segments=2,
        mat_idx=render,
    )
    hh = H - ph
    col = [
        (0.0, 0.0),
        (0.21, 0.0),
        (0.21, 0.08),
        (0.17, 0.12),
        (0.16, 0.2),
        (0.15, hh - 0.22),
        (0.17, hh - 0.16),
        (0.21, hh - 0.08),
        (0.21, hh),
        (0.0, hh),
    ]
    for sgn in (-1.0, 1.0):
        cx, cy, _ = _face_point(blk, side, at + sgn * (W / 2 - 0.32), D - 0.30)
        add_lathe_axis(
            bm, ease_polygon_corners(col, 0.01), origin=(cx, cy, ph), segments=16, mat_idx=render
        )
    if po.get("emblem") == "cross":
        em = _idx(mi, "emblem", "trim")
        ex, ey, _ = _face_point(blk, side, at, D + 0.02)
        zc = H + st / 2
        for size in ((0.34, 0.03, 0.10), (0.10, 0.03, 0.34)):
            add_rounded_box(bm, (ex, ey, zc), axes, size, radius=0.006, segments=1, mat_idx=em)


def _yard_wall(bm: Any, wall: Mapping[str, Any], mi: Mapping[str, int]) -> None:
    """Freestanding compound wall from ``a`` to ``b`` (front = right of the walking direction),
    with real holes, eased arrises and a pitched coping."""
    (ax, ay), (bx, by) = wall["a"], wall["b"]
    ax, ay, bx, by = float(ax), float(ay), float(bx), float(by)
    L = math.hypot(bx - ax, by - ay)
    rz = math.degrees(math.atan2(by - ay, bx - ax))
    t, h = float(wall["t"]), float(wall["h"])
    c, s_ = math.cos(math.radians(rz)), math.sin(math.radians(rz))
    off = (ax + s_ * t / 2, ay - c * t / 2, 0.0)  # centre the slab on the a-b line
    holes = [tuple(float(v) for v in hole) for hole in wall.get("holes") or []]
    _wall_slab(
        bm,
        L,
        h,
        t,
        holes,
        rz,
        off,
        _idx(mi, "wall"),
        chamfer=0.014,
        relief=float(wall.get("relief", 0.01)),
        step=0.25,
        seed=ax * 0.7 + ay,
    )
    if wall.get("coping", True):
        hw = t / 2 + 0.06
        prof = ease_polygon_corners(
            [(-hw, 0.0), (hw, 0.0), (hw, 0.045), (0.0, 0.045 + hw * 0.55), (-hw, 0.045)], 0.006
        )
        e = 0.05
        path = [(ax - c * e, ay - s_ * e, h - 0.005), (bx + c * e, by + s_ * e, h - 0.005)]
        add_sweep(bm, prof, path, up=UP, end_ease=0.006, mat_idx=_idx(mi, "coping", "trim"))


def _paving(bm: Any, pv: Mapping[str, Any], mi: Mapping[str, int]) -> None:
    """Courtyard paving: individual worn slabs (not one sheet), each its own height."""
    x0, x1, y0, y1 = (float(v) for v in pv["rect"])
    h = float(pv.get("h", 0.06))
    sz = float(pv.get("slab", 0.6))
    mat = _idx(mi, "plinth", "wall")
    nx, ny = max(1, round((x1 - x0) / sz)), max(1, round((y1 - y0) / sz))
    dx, dy = (x1 - x0) / nx, (y1 - y0) / ny
    for i in range(nx):
        for j in range(ny):
            hh = h * (0.85 + 0.15 * math.sin(i * 1.7 + j * 2.3))
            add_rounded_box(
                bm,
                (x0 + dx * (i + 0.5), y0 + dy * (j + 0.5), hh / 2),
                AXES_XYZ,
                (dx - 0.012, dy - 0.012, hh),
                radius=0.008,
                segments=1,
                mat_idx=mat,
            )


def _raw_block(bm: Any, p: Mapping[str, Any], mi: Mapping[str, int]) -> None:
    """One brick wall box (centred on the origin): walls with real through-openings, proud
    plinth, belts, cornice, then pilasters, pediment, steps and portico."""
    X, Y, H = float(p["x"]), float(p["y"]), float(p["wall_h"])
    t = float(p.get("wall_t", 0.24))
    brick = _idx(mi, "wall")
    plinth = _idx(mi, "plinth", "wall")
    trim = _idx(mi, "trim", "plinth")
    upper = (float(p["upper_z"]), _idx(mi, "render", "wall")) if p.get("upper_z") else None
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
            upper=upper,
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
        ops = [o for o in p.get("openings") or [] if o["side"] == side]
        for z in p.get("belts") or []:
            if side in skip:
                continue
            cuts = [
                (
                    float(o["at"]) - float(o["width"]) / 2 - 0.06,
                    float(o["at"]) + float(o["width"]) / 2 + 0.06,
                )
                for o in ops
                if float(o["sill"]) - 0.02 < z + 0.12 and float(o["head"]) + 0.2 > z
            ]
            _band(bm, side, X, Y, float(z), band, cuts, trim)
        if p.get("cornice", True):
            _band(bm, side, X, Y, H - 0.20, cornice, [], trim)
    if p.get("cap"):  # flat concrete cap slab over a closed box (stack pedestal, flue)
        cap = p["cap"]
        ct, ov = float(cap.get("t", 0.25)), float(cap.get("over", 0.08))
        add_rounded_box(
            bm,
            (0.0, 0.0, H + ct / 2),
            AXES_XYZ,
            (X + 2 * ov, Y + 2 * ov, ct),
            radius=0.015,
            segments=2,
            mat_idx=trim,
        )
    local = {**p, "cx": 0.0, "cy": 0.0}
    _pilasters(bm, local, _idx(mi, "pilaster", "plinth"), trim)
    _parapet(bm, local, mi)
    _entrance_steps(bm, local, plinth)
    _portico(bm, local, mi)


def _raw_town_shell_frame(bm: Any, p: Mapping[str, Any], mi: Mapping[str, int]) -> None:
    """The shell in the building frame (blocks at their centres, yard walls, paving)."""
    for blk in shell_blocks(p):
        _raw_block(_Xform(bm, 0.0, (float(blk["cx"]), float(blk["cy"]), 0.0)), blk, mi)
    for wall in p.get("walls") or []:
        _yard_wall(bm, wall, mi)
    if p.get("paving"):
        _paving(bm, p["paving"], mi)


#: Recentre a shell only when its bbox is off by more than this (keeps symmetric shells put).
RECENTRE_TOL = 0.02


def shell_offset(p: Mapping[str, Any], mi: Mapping[str, int] | None = None) -> Pt3:
    """Where the building-frame origin lands in the (bottom-centred) shell asset frame."""
    from blender_lib.kits.measure import RecordingBMesh

    rec = RecordingBMesh()
    _raw_town_shell_frame(rec, p, mi or {})
    lo, hi = rec.bounds()
    cx, cy = (lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2
    return (
        round(-cx, 3) if abs(cx) > RECENTRE_TOL else 0.0,
        round(-cy, 3) if abs(cy) > RECENTRE_TOL else 0.0,
        round(-lo[2], 3) if abs(lo[2]) > RECENTRE_TOL else 0.0,
    )


def _raw_town_shell(bm: Any, p: Mapping[str, Any], mi: Mapping[str, int]) -> None:
    """Brick wall shell(s) with real through-openings, bottom-centred (see :func:`shell_offset`)."""
    _raw_town_shell_frame(_Xform(bm, 0.0, shell_offset(p, mi)), p, mi)


# --------------------------------------------------------------------------- porch / smokestack


def _raw_porch(bm: Any, p: Mapping[str, Any], mi: Mapping[str, int]) -> None:
    """Tile-roofed timber porch against a wall (wall face y = 0, street +Y): stone post bases,
    turned posts with knee braces, a tie beam and a wall plate, raked rafters and a lean-to of
    individual barrel tiles with cover ribs, and a bulkhead lamp on the wall."""
    W, D, H = float(p["width"]), float(p["depth"]), float(p["height"])
    pitch = math.radians(float(p.get("pitch_deg", 14.0)))
    wood = _idx(mi, "trim")
    tile = _idx(mi, "roof_tile", "trim")
    stone = _idx(mi, "sill", "trim")
    metal = _idx(mi, "metal", "trim")
    bulb = _idx(mi, "bulb", "metal")
    px = W / 2 - 0.13
    hh = H - 0.18
    post = ease_polygon_corners(
        [
            (0.0, 0.0),
            (0.075, 0.0),
            (0.07, 0.06),
            (0.06, 0.12),
            (0.058, hh - 0.14),
            (0.07, hh - 0.08),
            (0.07, hh),
            (0.0, hh),
        ],
        0.006,
    )
    for sx in (-1.0, 1.0):
        add_rounded_box(
            bm, (sx * px, D, 0.09), AXES_XYZ, (0.26, 0.26, 0.18), radius=0.02, mat_idx=stone
        )
        add_lathe_axis(bm, post, origin=(sx * px, D, 0.18), segments=12, mat_idx=wood)
        add_rod(
            bm,
            (sx * px, D, H - 0.44),
            (sx * (px - 0.42), D, H - 0.06),
            0.03,
            segments=6,
            mat_idx=wood,
        )
    add_rounded_box(bm, (0.0, D, H - 0.06), AXES_XYZ, (W, 0.10, 0.12), radius=0.012, mat_idx=wood)
    zw = H + 0.16 + 0.08
    add_rounded_box(bm, (0.0, 0.06, zw), AXES_XYZ, (W, 0.10, 0.10), radius=0.012, mat_idx=wood)
    run = D + 0.30
    c, s_ = math.cos(pitch), math.sin(pitch)
    slope = ((1.0, 0.0, 0.0), (0.0, c, -s_), (0.0, s_, c))

    def at(u: float, lift: float) -> Pt3:  # u metres down the slope from the wall plate
        return (0.0, 0.03 + u * c, zw + 0.05 - u * s_ + lift)

    nr = max(3, round(W / 0.85))
    for i in range(nr + 1):  # rafters
        x = -W / 2 + 0.1 + (W - 0.2) * i / nr
        _, y, z = at(run / 2, 0.0)
        add_rounded_box(bm, (x, y, z), slope, (0.06, run + 0.06, 0.07), radius=0.01, mat_idx=wood)
    tw, tl = 0.22, 0.32
    cols, rows = max(4, round(W / tw)), max(2, math.ceil(run / (tl - 0.08)))
    for r in range(rows):  # under-tiles, each course lapping the one below
        u = run - tl / 2 - r * (tl - 0.08)
        u = max(u, tl / 2)
        for i in range(cols):
            x = -W / 2 + tw * (i + 0.5) + 0.004 * math.sin(i * 1.7 + r)
            _, y, z = at(u, 0.055 + 0.004 * r)
            add_rounded_box(
                bm, (x, y, z), slope, (tw - 0.02, tl, 0.014), radius=0.005, mat_idx=tile
            )
    for i in range(cols + 1):  # cover-tile ribs over the joints
        x = -W / 2 + tw * i
        a = at(0.0, 0.09)
        b = at(run + 0.02, 0.09)
        add_rod(bm, (x, a[1], a[2]), (x, b[1], b[2]), 0.035, segments=6, mat_idx=tile)
    a, b = at(0.0, 0.11), at(0.0, 0.11)
    add_rod(bm, (-W / 2, a[1], a[2]), (W / 2, b[1], b[2]), 0.05, segments=8, mat_idx=tile)
    lx = W * 0.28
    add_rounded_box(
        bm, (lx, 0.03, H - 0.30), AXES_XYZ, (0.12, 0.06, 0.16), radius=0.012, mat_idx=metal
    )
    add_lathe_axis(
        bm,
        ease_polygon_corners([(0.0, 0.0), (0.055, 0.0), (0.05, 0.05), (0.0, 0.07)], 0.006),
        origin=(lx, 0.06, H - 0.30),
        axis=POS_Y,
        segments=12,
        mat_idx=bulb,
    )


#: Stack course height (a recessed joint every course keeps the brick legible far away).
STACK_COURSE = 0.30


def smokestack_radius(p: Mapping[str, Any], z: float) -> float:
    h = float(p["height"])
    r0, r1 = float(p["r0"]), float(p["r1"])
    return r0 + (r1 - r0) * min(max(z / h, 0.0), 1.0)


def smokestack_top(p: Mapping[str, Any]) -> float:
    """Height of the crown rim above the stack base (smoke source)."""
    return float(p["height"]) + 0.35


def _raw_smokestack(bm: Any, p: Mapping[str, Any], mi: Mapping[str, int]) -> None:
    """Tapered round brick factory chimney from its base (on the pedestal) up: coursed shaft
    with recessed joints, white aviation bands, iron tension hoops, a ladder of staples, a
    hollow corbelled concrete crown with soot inside and a lightning conductor."""
    H = float(p["height"])
    brick = _idx(mi, "wall")
    conc = _idx(mi, "trim", "wall")
    paint = _idx(mi, "paint", "trim")
    metal = _idx(mi, "metal", "trim")
    dark = _idx(mi, "dark", "metal")

    def r(z: float) -> float:
        return smokestack_radius(p, z)

    prof: list[Pt2] = [(0.004, 0.0)]
    n = max(4, round(H / STACK_COURSE))
    for k in range(n):
        z = H * k / n
        dz = H / n
        prof += [(r(z), z), (r(z + dz * 0.8), z + dz * 0.8)]
        prof += [(r(z + dz * 0.86) - 0.006, z + dz * 0.86), (r(z + dz) - 0.006, z + dz * 0.97)]
    prof += [(r(H), H), (0.004, H)]
    add_lathe_axis(bm, prof, origin=(0.0, 0.0, 0.0), segments=24, mat_idx=brick)
    for z0, z1 in p.get("bands") or []:
        add_ring(
            bm,
            [(r(z0) - 0.02, z0), (r(z0) + 0.02, z0), (r(z1) + 0.02, z1), (r(z1) - 0.02, z1)],
            origin=(0.0, 0.0, 0.0),
            segments=24,
            mat_idx=paint,
        )
    for z in p.get("hoops") or []:
        rr = r(z) + 0.012
        add_ring(
            bm,
            ease_polygon_corners(
                [(rr, z - 0.04), (rr + 0.035, z - 0.04), (rr + 0.035, z + 0.04), (rr, z + 0.04)],
                0.008,
            ),
            origin=(0.0, 0.0, 0.0),
            segments=24,
            mat_idx=metal,
        )
        add_rounded_box(  # hoop tightener
            bm, (rr + 0.05, 0.0, z), AXES_XYZ, (0.05, 0.08, 0.10), radius=0.008, mat_idx=metal
        )
    rc = r(H)
    crown = ease_polygon_corners(
        [
            (rc - 0.15, H - 0.9),
            (rc + 0.02, H - 0.9),
            (rc + 0.02, H - 0.25),
            (rc + 0.12, H - 0.15),
            (rc + 0.21, H + 0.10),
            (rc + 0.21, H + 0.30),
            (rc - 0.15, H + 0.35),
        ],
        0.015,
    )
    add_ring(bm, crown, origin=(0.0, 0.0, 0.0), segments=24, mat_idx=conc)
    add_lathe_axis(
        bm,
        [(0.0, H - 0.2), (rc - 0.14, H - 0.2), (rc - 0.14, H + 0.02), (0.0, H + 0.02)],
        origin=(0.0, 0.0, 0.0),
        segments=24,
        mat_idx=dark,
    )
    if p.get("ladder", True):
        k = 0
        z = 0.5
        while z < H - 1.0:
            y = r(z) + 0.14
            for sx in (-0.18, 0.18):
                add_rod(bm, (sx, y - 0.15, z), (sx, y, z), 0.014, segments=6, mat_idx=metal)
            add_rod(bm, (-0.18, y, z), (0.18, y, z), 0.014, segments=6, mat_idx=metal)
            k += 1
            z = 0.5 + k * 0.6
    add_rod(
        bm,
        (r(0.0) + 0.05, 0.0, 0.0),
        (r(H - 0.3) + 0.06, 0.0, H - 0.3),
        0.012,
        segments=6,
        mat_idx=metal,
    )
    for k in range(1, int(H // 2.0)):
        z = k * 2.0
        add_rounded_box(
            bm, (r(z) + 0.035, 0.0, z), AXES_XYZ, (0.05, 0.03, 0.04), radius=0.005, mat_idx=metal
        )
    tip = rc + 0.18
    add_rod(bm, (tip, 0.0, H + 0.3), (tip, 0.0, H + 1.05), 0.016, 0.006, segments=6, mat_idx=metal)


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
    "canopy_unit": _raw_canopy,
    "poster_case_unit": _raw_poster_case,
    "porch_unit": _raw_porch,
    "smokestack_unit": _raw_smokestack,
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
    mi = {r: i for i, r in enumerate(roles)}
    if piece in _ASSET_FRAME:
        return shell_offset(params, mi)
    _rz, off = placement(piece, _RAW[piece], params, mi, _child_steps(piece, params, mi))
    return off


def turn_of(piece: str) -> float:
    if piece in _ASSET_FRAME or piece in _NO_TURN:
        return 0.0
    return 180.0
