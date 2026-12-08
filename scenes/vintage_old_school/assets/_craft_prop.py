"""Shared runner for vintage props rebuilt with ``craft_kit`` (P6c-3 onwards).

A prop's ``build.py`` declares ``PARTS``: one :class:`Part` per Blender object. The root part
has ``suffix=""`` and becomes the object named ``ASSET_ID``; the others become children named
``<ASSET_ID>_<suffix>`` (decal faces such as ``_Sign`` / ``_Board``, flat glass panes). Each
part lists *step* functions ``step(bm)`` that only call ``craft_kit`` helpers, so the very same
code runs

* inside Blender (:func:`build_parts` → real ``bmesh`` → mesh objects, :func:`run` saves the
  ``asset.blend`` and prints the ``[detail]`` verdict), and
* offline in pytest (:func:`record_parts` → :class:`~blender_lib.kits.measure.RecordingBMesh`)
  to check size, bottom-centre origin and the camera-derived detail budget without Blender.

Slot lists keep the order the old builds used, because ``lookdev.json`` assigns materials by
slot index (``assign[].index``) and hangs decals on the part names.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

Step = Callable[[Any], None]


@dataclass(frozen=True)
class Part:
    suffix: str
    slots: Sequence[str]
    steps: Sequence[Step]
    uv_scale: float = 2.0
    smooth: bool = True
    sharp_deg: float = 50.0
    extra: dict[str, Any] = field(default_factory=dict)
    pivot: str = ""  # parent to this PIVOT_* empty instead of the root (geometry stays put)


@dataclass(frozen=True)
class Pivot:
    """A named ``PIVOT_*`` empty (animation hinge) parented to the root object."""

    name: str
    location: tuple[float, float, float]
    size: float = 0.12


def _name(asset_id: str, part: Part) -> str:
    return f"{asset_id}_{part.suffix}" if part.suffix else asset_id


def record_parts(parts: Sequence[Part]) -> tuple[Any, list[str]]:
    """All parts recorded into one offline mesh; face materials remapped onto merged slots."""
    from blender_lib.kits.measure import RecordingBMesh

    merged = RecordingBMesh()
    slots: list[str] = []
    for part in parts:
        bm = RecordingBMesh()
        for step in part.steps:
            step(bm)
        base = len(merged.verts)
        for v in bm.verts:
            merged.verts.new(v.co)
        for f in bm.faces:
            nf = merged.faces.new([merged.verts[base + v.index] for v in f.verts])
            slot = part.slots[f.material_index]
            if slot not in slots:
                slots.append(slot)
            nf.material_index = slots.index(slot)
    return merged, slots


def measure_parts(parts: Sequence[Part]) -> dict[str, Any]:
    from blender_lib.kits.measure import measure

    bm, slots = record_parts(parts)
    lo, hi = bm.bounds()
    return {
        "lo": lo,
        "hi": hi,
        "size": tuple(round(hi[i] - lo[i], 3) for i in range(3)),
        "bottom_center": (
            round((hi[0] + lo[0]) / 2.0, 4),
            round((hi[1] + lo[1]) / 2.0, 4),
            round(lo[2], 4),
        ),
        "metrics": measure(bm, slots),
        "slots": slots,
    }


def build_parts(asset_id: str, parts: Sequence[Part], pivots: Sequence[Pivot] = ()) -> Any:
    """Build every part as a mesh object (root first, the rest parented to it or a pivot)."""
    import bmesh

    from blender_lib.geo_primitives import add_pivot_empty, build_mesh_object

    root = None
    piv_objs: dict[str, Any] = {}
    for part in parts:
        bm = bmesh.new()
        for step in part.steps:
            step(bm)
        obj = build_mesh_object(
            _name(asset_id, part),
            bm,
            list(part.slots),
            uv_scale=part.uv_scale,
            smooth_shading=part.smooth,
            add_weighted_normals=part.smooth,
            auto_sharp_angle_deg=part.sharp_deg if part.smooth else None,
        )
        if root is None:
            root = obj
            for pv in pivots:
                piv_objs[pv.name] = add_pivot_empty(
                    pv.name, pv.location, parent=root, axis_display_size=pv.size
                )
        elif part.pivot:
            pv = next(p for p in pivots if p.name == part.pivot)
            obj.parent = piv_objs[pv.name]
            obj.location = tuple(-c for c in pv.location)  # world geometry unchanged
        else:
            obj.parent = root
    return root


def run(asset_id: str, parts: Sequence[Part], out_blend: Path, pivots: Sequence[Pivot] = ()) -> Any:
    """Clean scene → build → save ``asset.blend`` → print the detail verdict."""
    from blender_lib.geo_primitives import begin_clean_asset_scene, save_asset_blend
    from scenes.vintage_old_school.assets._geo_utils import report_detail_budget

    begin_clean_asset_scene()
    root = build_parts(asset_id, parts, pivots)
    save_asset_blend(out_blend)
    report_detail_budget(asset_id)
    return root


def hash01(i: int, k: int = 0) -> float:
    """Deterministic 0..1 jitter (no ``random`` state, same result offline and in Blender)."""
    import math

    return (math.sin(i * 12.9898 + k * 78.233) * 43758.5453) % 1.0


# --------------------------------------------------------------------------- shorthands
# Thin wrappers over craft_kit in the prop frame (metres, Z up, front toward -Y unless the
# build says otherwise). Every edge is eased: no raw 90 deg box corners.

X_AX, Y_AX, Z_AX = (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)
AXES = (X_AX, Y_AX, Z_AX)


def box(bm, x, y, z0, sx, sy, sz, *, r=0.004, seg=2, mat=0, axes=AXES) -> None:
    """Eased box resting on ``z0`` (centre x, y)."""
    from blender_lib.craft_kit import add_rounded_box

    rr = max(0.0005, min(r, 0.45 * min(sx, sy, sz)))
    add_rounded_box(
        bm, (x, y, z0 + sz / 2.0), axes, (sx, sy, sz), radius=rr, segments=seg, mat_idx=mat
    )


def cbox(bm, center, size, *, r=0.004, seg=2, mat=0, axes=AXES) -> None:
    """Eased box around ``center`` with local axes ``axes``."""
    from blender_lib.craft_kit import add_rounded_box

    rr = max(0.0005, min(r, 0.45 * min(size)))
    add_rounded_box(bm, tuple(center), axes, tuple(size), radius=rr, segments=seg, mat_idx=mat)


def rot_axes(rx=0.0, ry=0.0, rz=0.0):
    """Local axes of a box rotated by Euler XYZ degrees (applied X, then Y, then Z)."""
    import math

    def rot(v):
        x, y, z = v
        a = math.radians(rx)
        y, z = y * math.cos(a) - z * math.sin(a), y * math.sin(a) + z * math.cos(a)
        a = math.radians(ry)
        x, z = x * math.cos(a) + z * math.sin(a), -x * math.sin(a) + z * math.cos(a)
        a = math.radians(rz)
        x, y = x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a)
        return (x, y, z)

    return (rot(X_AX), rot(Y_AX), rot(Z_AX))


def rod(bm, a, b, r, *, r1=None, seg=10, mat=0, ease=None) -> None:
    from blender_lib.craft_kit import add_rod

    add_rod(bm, tuple(a), tuple(b), r, r1, segments=seg, end_ease=ease, mat_idx=mat)


def lathe(bm, profile, origin, *, axis=Z_AX, seg=24, mat=0) -> None:
    from blender_lib.craft_kit import add_lathe_axis

    add_lathe_axis(bm, profile, origin=tuple(origin), axis=tuple(axis), segments=seg, mat_idx=mat)


def ring(bm, r, tube, origin, *, axis=Z_AX, seg=24, tseg=2, mat=0) -> None:
    """Torus-like hoop: ring radius ``r``, round-ish tube section ``tube`` thick."""
    from blender_lib.craft_kit import add_ring, rounded_rect_profile

    sec = rounded_rect_profile(tube, tube, tube * 0.45, segments=tseg, center=(r, 0.0))
    add_ring(bm, sec, origin=tuple(origin), axis=tuple(axis), segments=seg, mat_idx=mat)


def sweep(bm, w, h, path, *, r=None, up=Z_AX, mat=0, ease=0.0, closed=False, seg=2) -> None:
    """Rounded-rectangle section ``w`` x ``h`` swept along ``path``."""
    from blender_lib.craft_kit import add_sweep, rounded_rect_profile

    rr = 0.45 * min(w, h) if r is None else r
    sec = rounded_rect_profile(w, h, rr, segments=seg)
    add_sweep(
        bm,
        sec,
        [tuple(p) for p in path],
        up=tuple(up),
        closed_path=closed,
        end_ease=ease,
        mat_idx=mat,
    )


def screw(bm, origin, axis, r=0.004, *, mat=0) -> None:
    from blender_lib.craft_kit import add_screw_head

    add_screw_head(bm, tuple(origin), tuple(axis), r, segments=8, mat_idx=mat)


def plank_top(bm, x, y, z0, sx, sy, sz, *, mat=0, corner=0.01) -> None:
    """Slab / plank with a profiled (thumbnail) edge and rounded plan corners."""
    from blender_lib.craft_kit import add_loft, profiled_slab_rings

    e = min(0.006, sz * 0.3)
    edge = ((e, 0.0), (0.0, sz * 0.35), (0.0, sz * 0.75), (e * 0.5, sz))
    add_loft(
        bm,
        profiled_slab_rings(
            (x, y), z0, (sx, sy), edge=edge, corner_r=min(corner, 0.4 * min(sx, sy))
        ),
        mat_idx=mat,
    )


def spoked_wheel(
    bm, center, r, *, axis=X_AX, spokes=18, tire=0.04, tire_mat=0, rim_mat=0, hub_len=0.09
) -> None:
    """Bicycle-style wheel: rubber tyre, steel rim, turned hub, laced spokes to both flanges."""
    import math

    ax = tuple(axis)
    ref = (0.0, 0.0, 1.0) if abs(ax[2]) < 0.9 else (1.0, 0.0, 0.0)
    u = (
        ax[1] * ref[2] - ax[2] * ref[1],
        ax[2] * ref[0] - ax[0] * ref[2],
        ax[0] * ref[1] - ax[1] * ref[0],
    )
    n = math.sqrt(sum(c * c for c in u))
    u = tuple(c / n for c in u)
    v = (
        ax[1] * u[2] - ax[2] * u[1],
        ax[2] * u[0] - ax[0] * u[2],
        ax[0] * u[1] - ax[1] * u[0],
    )
    c = tuple(center)
    ring(bm, r - tire * 0.5, tire, c, axis=ax, seg=32, tseg=2, mat=tire_mat)
    r_rim = r - tire - 0.006
    ring(bm, r_rim, 0.016, c, axis=ax, seg=32, tseg=1, mat=rim_mat)
    h = hub_len * 0.5
    lathe(
        bm,
        [
            (0.004, -h),
            (0.03, -h),
            (0.03, -h + 0.008),
            (0.016, -h + 0.02),
            (0.016, h - 0.02),
            (0.03, h - 0.008),
            (0.03, h),
            (0.004, h),
        ],
        c,
        axis=ax,
        seg=12,
        mat=rim_mat,
    )
    for k in range(spokes):
        a = 2.0 * math.pi * k / spokes
        side = h - 0.006 if k % 2 == 0 else -(h - 0.006)
        cs, sn = math.cos(a), math.sin(a)
        p0 = tuple(c[i] + ax[i] * side + 0.026 * (u[i] * cs + v[i] * sn) for i in range(3))
        p1 = tuple(c[i] + (r_rim - 0.006) * (u[i] * cs + v[i] * sn) for i in range(3))
        rod(bm, p0, p1, 0.0025, seg=4, mat=rim_mat)


# --------------------------------------------------------------------------- foliage (P6c-5)


def _v_norm(v):
    import math

    n = math.sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2])
    return (v[0] / n, v[1] / n, v[2] / n) if n > 1e-9 else (0.0, 0.0, 1.0)


def _v_cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def leaf_card(bm, pos, normal, half, spin, *, bow=0.18, mat=0) -> None:
    """One bowed two-quad alpha-cutout sprig card with its own ``[0, 1]`` UVs.

    The UVs are written only on a real ``bmesh`` (``build_mesh_object`` keeps pre-authored UVs
    and box-projects the rest); offline the recording mesh just takes the geometry.
    """
    import math

    nrm = _v_norm(normal)
    ref = (0.0, 0.0, 1.0) if abs(nrm[2]) < 0.85 else (1.0, 0.0, 0.0)
    u = _v_norm(_v_cross(nrm, ref))
    v = _v_cross(u, nrm)
    cs, sn = math.cos(spin), math.sin(spin)
    ax = tuple(u[i] * cs + v[i] * sn for i in range(3))
    ay = tuple(-u[i] * sn + v[i] * cs for i in range(3))
    b = tuple(nrm[i] * half * bow for i in range(3))

    def p(sx, sy, lift):
        return tuple(pos[i] + ax[i] * half * sx + ay[i] * half * sy + b[i] * lift for i in range(3))

    vs = [
        bm.verts.new(c)
        for c in (p(-1, -1, 0), p(0, -1, 1), p(1, -1, 0), p(-1, 1, 0), p(0, 1, 1), p(1, 1, 0))
    ]
    quads = (
        ((0, 1, 4, 3), ((0.0, 0.0), (0.5, 0.0), (0.5, 1.0), (0.0, 1.0))),
        ((1, 2, 5, 4), ((0.5, 0.0), (1.0, 0.0), (1.0, 1.0), (0.5, 1.0))),
    )
    layer = bm.loops.layers.uv.verify() if hasattr(bm, "loops") else None
    for idx, uvs in quads:
        f = bm.faces.new([vs[i] for i in idx])
        f.material_index = mat
        if layer is not None:
            for loop, uv in zip(f.loops, uvs, strict=True):
                loop[layer].uv = uv


def leaf_cluster(bm, center, radii, seed, *, cards=26, size=0.5, mat=0, shell=0.42) -> None:
    """Feathery clump of outward-facing sprig cards on a golden-angle spheroid shell."""
    import math

    for k in range(cards):
        t = (k + 0.5) / cards
        phi = k * 2.39996323 + seed * 0.71
        zu = 1.0 - 2.0 * t
        rxy = math.sqrt(max(0.0, 1.0 - zu * zu))
        s = shell + (1.0 - shell) * hash01(seed * 31 + k, 1)
        off = (
            math.cos(phi) * rxy * radii[0] * s,
            math.sin(phi) * rxy * radii[1] * s,
            zu * radii[2] * s,
        )
        pos = tuple(center[i] + off[i] for i in range(3))
        half = size * (0.4 + 0.22 * hash01(seed + k, 2))
        leaf_card(bm, pos, off, half, 2.0 * math.pi * hash01(seed, k + 3), mat=mat)


def blob(bm, center, radii, seed, *, noise=0.2, lon=10, lat=7, flat=0.3, mat=0) -> None:
    """Lumpy closed spheroid (dense foliage core, hedge body, rock) - loft of latitude rings."""
    from blender_lib.kits.nature import _blob

    _blob(
        bm,
        tuple(center),
        tuple(radii),
        float(seed),
        noise=noise,
        lon=lon,
        lat=lat,
        flat=flat,
        mat=mat,
    )


def limb(bm, pts, radii, *, segs=8, n=8, mat=0, bark=0.0) -> None:
    """Tapered limb / vine / trunk along a smooth curve through ``pts`` (capped loft)."""
    from blender_lib.kits.nature import _tube

    _tube(bm, [tuple(p) for p in pts], list(radii), segs=segs, n=n, mat=mat, bark=bark)
