"""Reusable high-craft architectural, hard-surface, and catenary `bmesh` modeling primitives.

Implements the physical construction standards documented in `docs/MODELING_CRAFT_GUIDE.md`:
- Bottom-center `(0, 0, 0)` origin, `-Y` front-facing, real-world meters.
- Recessed window reveals with outward-sloped sills and drip undercuts.
- Physical grounding plinths with 2-4mm shadow gaps.
- Mathematically verified upward-sloping pitched roofs (zero V-roof inversion) + sealed gables.
- Double-sided upright-UV signboards (zero blank backs or mirrored text).
- Continuous welded curved tubes (`add_welded_tube`), catenary cables, thick manifold cloth shells,
  `Bevel + WeightedNormal` hard-surface stacks, and deterministic human micro-jitter.

All `bpy`/`bmesh`/`mathutils` imports are deferred inside functions so pure-math helpers remain
safely importable and testable outside Blender.
"""

from __future__ import annotations

import math
import random
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from blender_lib._compat import ensure_node_tree, find_node_by_type, get_socket

SLOT_PREVIEW_COLORS: dict[str, tuple[float, float, float, float]] = {
    "SLOT_WOOD_FLOOR": (0.46, 0.30, 0.17, 1.0),
    "SLOT_WOOD_DESK": (0.52, 0.34, 0.18, 1.0),
    "SLOT_WALL_PLASTER": (0.76, 0.72, 0.65, 1.0),
    "SLOT_DADO_GREEN": (0.32, 0.45, 0.36, 1.0),
    "SLOT_CHALKBOARD": (0.12, 0.19, 0.15, 1.0),
    "SLOT_METAL_IRON": (0.22, 0.24, 0.26, 1.0),
    "SLOT_GLASS_CLEAR": (0.76, 0.86, 0.90, 1.0),
    "SLOT_FABRIC_CURTAIN": (0.82, 0.78, 0.70, 1.0),
    "SLOT_FOLIAGE_LEAF": (0.28, 0.46, 0.22, 1.0),
    "SLOT_TERRAZZO_FLOOR": (0.64, 0.62, 0.57, 1.0),
    "SLOT_CONCRETE_AGED": (0.52, 0.51, 0.48, 1.0),
    "SLOT_BRICK_RED": (0.52, 0.24, 0.17, 1.0),
    "SLOT_STUCCO_EXTERIOR": (0.72, 0.68, 0.60, 1.0),
    "SLOT_BARK_TREE": (0.30, 0.24, 0.19, 1.0),
    "SLOT_ROOF_TILE": (0.36, 0.22, 0.18, 1.0),
}


# ---------------------------------------------------------------------------
# Pure-Python deterministic math helpers (offline unit-testable)
# ---------------------------------------------------------------------------


def compute_micro_jitter_transform(
    seed: int,
    index: int,
    *,
    pos_m: float = 0.002,
    rot_deg: float = 1.0,
    scale_pct: float = 0.015,
) -> dict[str, tuple[float, float, float]]:
    """Return deterministic human-imperfection micro-jitter offsets for repeated assets."""
    rng = random.Random(int(seed) * 10007 + int(index) * 97 + 13)
    return {
        "loc_offset": (
            rng.uniform(-pos_m, pos_m),
            rng.uniform(-pos_m, pos_m),
            rng.uniform(-pos_m * 0.5, pos_m * 0.5),
        ),
        "rot_offset_deg": (
            rng.uniform(-rot_deg * 0.4, rot_deg * 0.4),
            rng.uniform(-rot_deg * 0.4, rot_deg * 0.4),
            rng.uniform(-rot_deg, rot_deg),
        ),
        "scale_mult": (
            1.0 + rng.uniform(-scale_pct, scale_pct),
            1.0 + rng.uniform(-scale_pct, scale_pct),
            1.0 + rng.uniform(-scale_pct, scale_pct),
        ),
    }


def compute_catenary_points(
    p0: Sequence[float],
    p1: Sequence[float],
    *,
    sag_m: float = 0.25,
    segments: int = 16,
) -> list[tuple[float, float, float]]:
    """Compute realistic gravity-sagged 3D cable points between `p0` and `p1`."""
    if segments < 2:
        raise ValueError("`segments` must be >= 2.")
    x0, y0, z0 = float(p0[0]), float(p0[1]), float(p0[2])
    x1, y1, z1 = float(p1[0]), float(p1[1]), float(p1[2])
    pts: list[tuple[float, float, float]] = []
    for i in range(segments + 1):
        t = i / float(segments)
        sag_profile = 4.0 * t * (1.0 - t)
        pts.append(
            (
                x0 + (x1 - x0) * t,
                y0 + (y1 - y0) * t,
                z0 + (z1 - z0) * t - sag_m * sag_profile,
            )
        )
    return pts


def validate_roof_pitch_orientation(pitch_deg: float) -> float:
    """Validate pitched roof slope angle is strictly in (0, 75) degrees."""
    val = float(pitch_deg)
    if not (0.0 < val < 75.0):
        raise ValueError(f"Roof `pitch_deg` must be in (0, 75), got {pitch_deg}")
    return val


def compute_pitched_roof_slope_normal(side: int, pitch_deg: float) -> tuple[float, float, float]:
    """Return outward/upward unit normal for left (`side=-1`) or right (`side=+1`) roof slope."""
    if side not in (-1, 1):
        raise ValueError("`side` must be -1 (left/-X) or +1 (right/+X).")
    ang = math.radians(validate_roof_pitch_orientation(pitch_deg))
    # Rotate (0, 0, +1) around Y by +side * ang -> (side*sin(ang), 0, cos(ang)), guaranteed nz > 0.
    return (side * math.sin(ang), 0.0, math.cos(ang))


# ---------------------------------------------------------------------------
# Blender material & UV helpers
# ---------------------------------------------------------------------------


def ensure_slot_material(slot_name: str) -> Any:
    """Get or create a `SLOT_*` placeholder material in-place (never deletes existing slots)."""
    import bpy

    mat = bpy.data.materials.get(slot_name)
    if mat is not None:
        return mat

    mat = bpy.data.materials.new(slot_name)
    nt = ensure_node_tree(mat)
    bsdf = find_node_by_type(nt, "BSDF_PRINCIPLED")
    if bsdf is not None:
        rgba = SLOT_PREVIEW_COLORS.get(slot_name, (0.58, 0.56, 0.54, 1.0))
        base_in = get_socket(bsdf.inputs, "Base Color")
        rough_in = get_socket(bsdf.inputs, "Roughness")
        if base_in is not None:
            base_in.default_value = rgba
        if rough_in is not None:
            rough_in.default_value = 0.22 if "GLASS" in slot_name else 0.72
        if "GLASS" in slot_name:
            alpha_in = get_socket(bsdf.inputs, "Alpha")
            if alpha_in is not None:
                alpha_in.default_value = 0.24
    return mat


def apply_box_uv(bm: Any, uv_scale: float = 1.0, *, overwrite: bool = False) -> None:
    """Project tri-planar box UVs onto faces (preserving pre-authored UVs unless overwrite=True)."""
    bm.normal_update()
    uv_layer = bm.loops.layers.uv.verify()
    s = float(uv_scale)
    for face in bm.faces:
        if not overwrite and any(
            abs(loop[uv_layer].uv.x) > 1e-6 or abs(loop[uv_layer].uv.y) > 1e-6
            for loop in face.loops
        ):
            continue
        n = face.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for loop in face.loops:
            co = loop.vert.co
            if az >= ax and az >= ay:
                u, v = co.x * s, co.y * s
            elif ax >= ay:
                u, v = co.y * s, co.z * s
            else:
                u, v = co.x * s, co.z * s
            loop[uv_layer].uv = (u, v)


def _assign_mat_index(faces: Sequence[Any], mat_idx: int) -> None:
    for f in faces:
        f.material_index = mat_idx


# ---------------------------------------------------------------------------
# Core BMesh building blocks
# ---------------------------------------------------------------------------


def add_box(
    bm: Any,
    center: tuple[float, float, float],
    size: tuple[float, float, float],
    *,
    rot_deg: tuple[float, float, float] = (0.0, 0.0, 0.0),
    bevel: float = 0.0,
    bevel_segments: int = 1,
    mat_idx: int = 0,
) -> list[Any]:
    """Add a box centered at `center` with optional edge bevel."""
    import bmesh
    from mathutils import Euler, Matrix, Vector

    sx, sy, sz = size
    mat_scale = Matrix.Diagonal((sx, sy, sz, 1.0))
    mat_rot = Euler(tuple(math.radians(a) for a in rot_deg), "XYZ").to_matrix().to_4x4()
    mat_loc = Matrix.Translation(Vector(center))
    xform = mat_loc @ mat_rot @ mat_scale

    res = bmesh.ops.create_cube(bm, size=1.0, matrix=xform)
    verts = list(res["verts"])
    vert_set = set(verts)
    faces = [f for f in bm.faces if all(v in vert_set for v in f.verts)]
    _assign_mat_index(faces, mat_idx)

    if bevel > 0.0:
        edges = [e for e in bm.edges if e.verts[0] in vert_set and e.verts[1] in vert_set]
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
        _assign_mat_index(bev.get("faces", []), mat_idx)
        return list(bev.get("verts", verts))
    return verts


def add_box_bottom(
    bm: Any,
    cx: float,
    cy: float,
    z_bottom: float,
    sx: float,
    sy: float,
    sz: float,
    *,
    rot_deg: tuple[float, float, float] = (0.0, 0.0, 0.0),
    bevel: float = 0.0,
    bevel_segments: int = 1,
    mat_idx: int = 0,
) -> list[Any]:
    """Add a box whose bottom face sits at `z_bottom`."""
    return add_box(
        bm,
        (cx, cy, z_bottom + sz * 0.5),
        (sx, sy, sz),
        rot_deg=rot_deg,
        bevel=bevel,
        bevel_segments=bevel_segments,
        mat_idx=mat_idx,
    )


def add_cylinder(
    bm: Any,
    center: tuple[float, float, float],
    radius1: float,
    radius2: float,
    depth: float,
    *,
    segments: int = 16,
    rot_deg: tuple[float, float, float] = (0.0, 0.0, 0.0),
    mat_idx: int = 0,
) -> list[Any]:
    """Add a capped cylinder or tapered cone centered at `center`."""
    import bmesh
    from mathutils import Euler, Matrix, Vector

    mat_rot = Euler(tuple(math.radians(a) for a in rot_deg), "XYZ").to_matrix().to_4x4()
    mat_loc = Matrix.Translation(Vector(center))
    res = bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=segments,
        radius1=radius1,
        radius2=radius2,
        depth=depth,
        matrix=mat_loc @ mat_rot,
    )
    verts = list(res["verts"])
    vert_set = set(verts)
    faces = [f for f in bm.faces if all(v in vert_set for v in f.verts)]
    _assign_mat_index(faces, mat_idx)
    return verts


def add_sphere(
    bm: Any,
    center: tuple[float, float, float],
    radius: float,
    *,
    u_segments: int = 24,
    v_segments: int = 16,
    mat_idx: int = 0,
) -> list[Any]:
    """Add a UV sphere centered at `center`."""
    import bmesh
    from mathutils import Matrix, Vector

    res = bmesh.ops.create_uvsphere(
        bm,
        u_segments=u_segments,
        v_segments=v_segments,
        radius=radius,
        matrix=Matrix.Translation(Vector(center)),
    )
    verts = list(res["verts"])
    vert_set = set(verts)
    faces = [f for f in bm.faces if all(v in vert_set for v in f.verts)]
    _assign_mat_index(faces, mat_idx)
    return verts


def add_lathe(
    bm: Any,
    profile_rz: Sequence[tuple[float, float]],
    *,
    segments: int = 24,
    center: tuple[float, float, float] = (0.0, 0.0, 0.0),
    close_bottom: bool = False,
    close_top: bool = False,
    mat_idx: int = 0,
) -> list[Any]:
    """Revolve a `(radius, z)` profile around Z for ceramic bowls, lampshades, pots & rims."""
    cx, cy, cz = center
    rings: list[list[Any]] = []
    all_verts: list[Any] = []
    for r, z in profile_rz:
        ring: list[Any] = []
        for i in range(segments):
            ang = (2.0 * math.pi * i) / segments
            v = bm.verts.new((cx + r * math.cos(ang), cy + r * math.sin(ang), cz + z))
            ring.append(v)
            all_verts.append(v)
        rings.append(ring)

    new_faces: list[Any] = []
    for ri in range(len(rings) - 1):
        r0, r1 = rings[ri], rings[ri + 1]
        for i in range(segments):
            j = (i + 1) % segments
            new_faces.append(bm.faces.new((r0[i], r0[j], r1[j], r1[i])))

    if close_bottom and len(rings[0]) >= 3:
        new_faces.append(bm.faces.new(list(reversed(rings[0]))))
    if close_top and len(rings[-1]) >= 3:
        new_faces.append(bm.faces.new(rings[-1]))

    _assign_mat_index(new_faces, mat_idx)
    return all_verts


def add_welded_tube(
    bm: Any,
    points: Sequence[Sequence[float]],
    radii: Sequence[float] | float,
    *,
    segments: int = 12,
    cap_ends: bool = True,
    mat_idx: int = 0,
) -> list[Any]:
    """Build a continuous welded ring-lofted curved tube along 3D points (zero segment seams)."""
    from mathutils import Vector

    if len(points) < 2:
        raise ValueError("`points` must contain at least 2 3D coordinates.")
    if isinstance(radii, int | float):
        r_list = [float(radii)] * len(points)
    else:
        r_list = [float(r) for r in radii]
        if len(r_list) != len(points):
            raise ValueError("`radii` length must match `points` length.")

    pts = [Vector((float(p[0]), float(p[1]), float(p[2]))) for p in points]
    rings: list[list[Any]] = []
    all_verts: list[Any] = []

    prev_u: Vector | None = None
    for idx, pt in enumerate(pts):
        if idx == 0:
            tangent = pts[1] - pts[0]
        elif idx == len(pts) - 1:
            tangent = pts[-1] - pts[-2]
        else:
            tangent = pts[idx + 1] - pts[idx - 1]
        if tangent.length < 1e-8:
            tangent = Vector((0.0, 0.0, 1.0))
        tangent = tangent.normalized()

        if prev_u is None:
            ref = Vector((1.0, 0.0, 0.0)) if abs(tangent.x) < 0.85 else Vector((0.0, 1.0, 0.0))
            u_axis = tangent.cross(ref).normalized()
        else:
            # Parallel-transport frame prevents sudden twist flips along curved limbs/cables
            proj = prev_u - tangent * prev_u.dot(tangent)
            if proj.length < 1e-6:
                ref = Vector((1.0, 0.0, 0.0)) if abs(tangent.x) < 0.85 else Vector((0.0, 1.0, 0.0))
                u_axis = tangent.cross(ref).normalized()
            else:
                u_axis = proj.normalized()
        v_axis = tangent.cross(u_axis).normalized()
        prev_u = u_axis

        rad = max(1e-4, r_list[idx])
        ring: list[Any] = []
        for si in range(segments):
            ang = (2.0 * math.pi * si) / segments
            offset = u_axis * (rad * math.cos(ang)) + v_axis * (rad * math.sin(ang))
            vert = bm.verts.new(pt + offset)
            ring.append(vert)
            all_verts.append(vert)
        rings.append(ring)

    new_faces: list[Any] = []
    for ri in range(len(rings) - 1):
        r0, r1 = rings[ri], rings[ri + 1]
        for si in range(segments):
            sj = (si + 1) % segments
            new_faces.append(bm.faces.new((r0[si], r0[sj], r1[sj], r1[si])))

    if cap_ends:
        new_faces.append(bm.faces.new(list(reversed(rings[0]))))
        new_faces.append(bm.faces.new(rings[-1]))

    _assign_mat_index(new_faces, mat_idx)
    return all_verts


def add_thick_cloth_grid(
    bm: Any,
    grid: Sequence[Sequence[Sequence[float]]],
    thick_dirs: Sequence[Sequence[Sequence[float]]],
    thickness: float,
    mat_idx: int = 0,
) -> list[Any]:
    """Turn a `(rows x cols)` grid of 3D points into a watertight manifold cloth shell."""
    from mathutils import Vector

    rows = len(grid)
    cols = len(grid[0]) if rows > 0 else 0
    if rows < 2 or cols < 2:
        return []

    half_t = thickness * 0.5
    front_v: list[list[Any]] = []
    back_v: list[list[Any]] = []
    all_verts: list[Any] = []

    for r in range(rows):
        fv_row: list[Any] = []
        bv_row: list[Any] = []
        for c in range(cols):
            p = Vector(grid[r][c])
            d = Vector(thick_dirs[r][c])
            if d.length > 1e-8:
                d = d.normalized()
            fv = bm.verts.new(p + d * half_t)
            bv = bm.verts.new(p - d * half_t)
            fv_row.append(fv)
            bv_row.append(bv)
            all_verts.extend((fv, bv))
        front_v.append(fv_row)
        back_v.append(bv_row)

    new_faces: list[Any] = []
    for r in range(rows - 1):
        for c in range(cols - 1):
            new_faces.append(
                bm.faces.new(
                    (front_v[r][c], front_v[r][c + 1], front_v[r + 1][c + 1], front_v[r + 1][c])
                )
            )
            new_faces.append(
                bm.faces.new(
                    (back_v[r][c], back_v[r + 1][c], back_v[r + 1][c + 1], back_v[r][c + 1])
                )
            )

    for c in range(cols - 1):
        new_faces.append(
            bm.faces.new((front_v[0][c], back_v[0][c], back_v[0][c + 1], front_v[0][c + 1]))
        )
        new_faces.append(
            bm.faces.new((front_v[-1][c], front_v[-1][c + 1], back_v[-1][c + 1], back_v[-1][c]))
        )
    for r in range(rows - 1):
        new_faces.append(
            bm.faces.new((front_v[r][0], front_v[r + 1][0], back_v[r + 1][0], back_v[r][0]))
        )
        new_faces.append(
            bm.faces.new((front_v[r][-1], back_v[r][-1], back_v[r + 1][-1], front_v[r + 1][-1]))
        )

    _assign_mat_index(new_faces, mat_idx)
    return all_verts


# ---------------------------------------------------------------------------
# Professional architectural & detail craft builders
# ---------------------------------------------------------------------------


def add_architectural_window_bay(
    bm: Any,
    center: tuple[float, float, float],
    *,
    width_x: float = 1.8,
    height_z: float = 1.8,
    wall_thickness: float = 0.24,
    reveal_depth: float = 0.12,
    sill_overhang: float = 0.06,
    mullions_xy: tuple[int, int] = (2, 3),
    mat_frame: int = 0,
    mat_sill: int = 1,
    mat_glass: int = 2,
) -> None:
    """Build a recessed window unit with deep reveal, sloped drip-sill, muntins & thin glass."""
    cx, cy, cz = center
    frame_t = 0.065
    frame_d = max(0.06, min(wall_thickness, reveal_depth))
    recess_y = cy + max(0.0, wall_thickness * 0.5 - frame_d * 0.5)

    # Outer timber/steel perimeter jambs + lintel + bottom frame
    inner_w = max(0.2, width_x - 2.0 * frame_t)
    inner_h = max(0.2, height_z - 2.0 * frame_t)
    for sx in (-1.0, 1.0):
        add_box(
            bm,
            (cx + sx * (width_x - frame_t) * 0.5, recess_y, cz),
            (frame_t, frame_d, height_z),
            bevel=0.004,
            mat_idx=mat_frame,
        )
    for sz in (-1.0, 1.0):
        add_box(
            bm,
            (cx, recess_y, cz + sz * (height_z - frame_t) * 0.5),
            (inner_w, frame_d, frame_t),
            bevel=0.004,
            mat_idx=mat_frame,
        )

    # Outward-sloped concrete/stone exterior sill + undercut drip groove
    sill_z = cz - height_z * 0.5 - 0.032
    add_box(
        bm,
        (cx, cy - sill_overhang * 0.45, sill_z),
        (width_x + 0.10, wall_thickness + sill_overhang, 0.064),
        rot_deg=(-4.0, 0.0, 0.0),
        bevel=0.005,
        mat_idx=mat_sill,
    )
    # Recessed lintel cap header above opening
    add_box(
        bm,
        (cx, cy - 0.015, cz + height_z * 0.5 + 0.05),
        (width_x + 0.12, wall_thickness + 0.03, 0.10),
        bevel=0.005,
        mat_idx=mat_sill,
    )

    # Interior sash muntin grid
    nx, nz = max(1, int(mullions_xy[0])), max(1, int(mullions_xy[1]))
    bar = 0.028
    for ix in range(1, nx):
        mx = cx - inner_w * 0.5 + (inner_w * ix) / nx
        add_box(
            bm,
            (mx, recess_y, cz),
            (bar, frame_d * 0.55, inner_h),
            bevel=0.002,
            mat_idx=mat_frame,
        )
    for iz in range(1, nz):
        mz = cz - inner_h * 0.5 + (inner_h * iz) / nz
        add_box(
            bm,
            (cx, recess_y, mz),
            (inner_w, frame_d * 0.55, bar),
            bevel=0.002,
            mat_idx=mat_frame,
        )

    # Thin physical architectural glass pane recessed deep inside frame
    add_box(
        bm,
        (cx, recess_y + 0.004, cz),
        (inner_w, 0.008, inner_h),
        mat_idx=mat_glass,
    )


def add_molded_plinth_and_shadow_gap(
    bm: Any,
    center_xy: tuple[float, float],
    size_xy: tuple[float, float],
    *,
    z_bottom: float = 0.0,
    plinth_h: float = 0.35,
    overhang: float = 0.03,
    shadow_gap_h: float = 0.004,
    shadow_gap_inset: float = 0.004,
    mat_plinth: int = 0,
    mat_gap: int = 0,
) -> float:
    """Add a grounded stone/brick plinth topped by a 4mm physical shadow gap; return top Z."""
    cx, cy = center_xy
    wx, dy = size_xy
    body_h = max(0.02, plinth_h - shadow_gap_h)
    add_box_bottom(
        bm,
        cx,
        cy,
        z_bottom,
        wx + 2.0 * overhang,
        dy + 2.0 * overhang,
        body_h,
        bevel=0.006,
        mat_idx=mat_plinth,
    )
    add_box_bottom(
        bm,
        cx,
        cy,
        z_bottom + body_h,
        max(0.05, wx - 2.0 * shadow_gap_inset),
        max(0.05, dy - 2.0 * shadow_gap_inset),
        shadow_gap_h,
        mat_idx=mat_gap,
    )
    return z_bottom + plinth_h


def add_safe_pitched_roof(
    bm: Any,
    center_xy: tuple[float, float],
    span_x: float,
    length_y: float,
    z_eave: float,
    *,
    pitch_deg: float = 26.0,
    eave_overhang: float = 0.45,
    thickness: float = 0.14,
    ridge_cap_h: float = 0.10,
    add_fascia: bool = True,
    add_rafters: bool = True,
    seal_gables: bool = True,
    mat_roof: int = 0,
    mat_trim: int = 1,
    mat_gable: int = 2,
) -> float:
    """Build a guaranteed upward-sloping pitched roof (zero V-roof inversion) + sealed gables."""
    pitch = validate_roof_pitch_orientation(pitch_deg)
    ang = math.radians(pitch)
    cx, cy = center_xy
    half_span = span_x * 0.5 + eave_overhang
    slope_len = half_span / math.cos(ang)
    roof_len_y = length_y + 2.0 * eave_overhang
    ridge_z = z_eave + half_span * math.tan(ang)

    # Left (-X) and Right (+X) roof slopes with verified outward-upward orientation:
    # A box rotated around Y by `+side * pitch` rises toward center X=cx (`normal.z > 0`).
    for side in (-1, 1):
        mid_x = cx + side * half_span * 0.5
        mid_z = z_eave + (half_span * 0.5) * math.tan(ang) + thickness * 0.5
        add_box(
            bm,
            (mid_x, cy, mid_z),
            (slope_len + 0.04, roof_len_y, thickness),
            rot_deg=(0.0, side * pitch, 0.0),
            bevel=0.008,
            mat_idx=mat_roof,
        )
        if add_fascia:
            add_box(
                bm,
                (cx + side * half_span, cy, z_eave + 0.01),
                (0.035, roof_len_y + 0.02, 0.16),
                bevel=0.004,
                mat_idx=mat_trim,
            )
        if add_rafters:
            num_rafters = max(3, int(roof_len_y / 0.9))
            for ri in range(num_rafters):
                ry = cy - roof_len_y * 0.48 + (roof_len_y * 0.96 * ri) / max(1, num_rafters - 1)
                add_box(
                    bm,
                    (cx + side * (half_span - 0.18), ry, z_eave - 0.04),
                    (0.55, 0.065, 0.09),
                    rot_deg=(0.0, side * pitch, 0.0),
                    bevel=0.003,
                    mat_idx=mat_trim,
                )

    # Raised ridge cap beam sealing top crest
    add_box(
        bm,
        (cx, cy, ridge_z + thickness * 0.5 + ridge_cap_h * 0.35),
        (0.24, roof_len_y + 0.04, ridge_cap_h),
        bevel=0.012,
        mat_idx=mat_roof,
    )

    # Solid triangular masonry gables closing north/south ends against sky leaks
    if seal_gables:
        inner_half = span_x * 0.5
        gable_peak_z = z_eave + inner_half * math.tan(ang)
        gable_t = 0.24
        for sy in (-1.0, 1.0):
            gy0 = cy + sy * (length_y * 0.5 - gable_t)
            gy1 = cy + sy * (length_y * 0.5)
            v_fl = bm.verts.new((cx - inner_half, gy0, z_eave))
            v_fr = bm.verts.new((cx + inner_half, gy0, z_eave))
            v_ft = bm.verts.new((cx, gy0, gable_peak_z))
            v_bl = bm.verts.new((cx - inner_half, gy1, z_eave))
            v_br = bm.verts.new((cx + inner_half, gy1, z_eave))
            v_bt = bm.verts.new((cx, gy1, gable_peak_z))
            faces = [
                bm.faces.new((v_fl, v_fr, v_ft)),
                bm.faces.new((v_br, v_bl, v_bt)),
                bm.faces.new((v_fl, v_bl, v_br, v_fr)),
                bm.faces.new((v_fr, v_br, v_bt, v_ft)),
                bm.faces.new((v_bl, v_fl, v_ft, v_bt)),
            ]
            _assign_mat_index(faces, mat_gable)

    return ridge_z + thickness * 0.5 + ridge_cap_h


def add_double_sided_signboard(
    bm: Any,
    center: tuple[float, float, float],
    width_x: float,
    height_z: float,
    thickness: float = 0.04,
    *,
    frame_width: float = 0.03,
    mat_frame: int = 0,
    mat_front: int = 1,
    mat_back: int = 2,
) -> None:
    """Build a framed signboard with separate upright-UV front (-Y) and back (+Y) decal panels."""
    cx, cy, cz = center
    uv_layer = bm.loops.layers.uv.verify()

    # Perimeter timber/iron frame
    inner_w = max(0.05, width_x - 2.0 * frame_width)
    inner_h = max(0.05, height_z - 2.0 * frame_width)
    for sx in (-1.0, 1.0):
        add_box(
            bm,
            (cx + sx * (width_x - frame_width) * 0.5, cy, cz),
            (frame_width, thickness, height_z),
            bevel=0.003,
            mat_idx=mat_frame,
        )
    for sz in (-1.0, 1.0):
        add_box(
            bm,
            (cx, cy, cz + sz * (height_z - frame_width) * 0.5),
            (inner_w, thickness, frame_width),
            bevel=0.003,
            mat_idx=mat_frame,
        )

    # Core backing board
    add_box(bm, (cx, cy, cz), (inner_w, max(0.01, thickness * 0.65), inner_h), mat_idx=mat_frame)

    # Explicit front (-Y) and back (+Y) decal quads with upright un-mirrored [0..1] UVs
    hx = inner_w * 0.5
    hz = inner_h * 0.5
    hy = thickness * 0.36
    panels = [
        (
            cy - hy,
            [
                (cx - hx, cz - hz, 0.0, 0.0),
                (cx + hx, cz - hz, 1.0, 0.0),
                (cx + hx, cz + hz, 1.0, 1.0),
                (cx - hx, cz + hz, 0.0, 1.0),
            ],
            mat_front,
        ),
        (
            cy + hy,
            [
                (cx + hx, cz - hz, 0.0, 0.0),
                (cx - hx, cz - hz, 1.0, 0.0),
                (cx - hx, cz + hz, 1.0, 1.0),
                (cx + hx, cz + hz, 0.0, 1.0),
            ],
            mat_back,
        ),
    ]
    for py, corners, mat_idx in panels:
        verts = [bm.verts.new((px, py, pz)) for px, pz, _, _ in corners]
        face = bm.faces.new(verts)
        face.material_index = mat_idx
        for loop, (_, _, u, v) in zip(face.loops, corners, strict=True):
            loop[uv_layer].uv = (u, v)


def add_catenary_cable(
    bm: Any,
    p0: Sequence[float],
    p1: Sequence[float],
    *,
    sag_m: float = 0.25,
    radius: float = 0.008,
    segments: int = 16,
    mat_idx: int = 0,
) -> list[Any]:
    """Build a seamless curved catenary utility wire or clothesline between two 3D points."""
    pts = compute_catenary_points(p0, p1, sag_m=sag_m, segments=segments)
    return add_welded_tube(bm, pts, radius, segments=8, cap_ends=True, mat_idx=mat_idx)


# ---------------------------------------------------------------------------
# Mesh object assembly & hard-surface modifier stack
# ---------------------------------------------------------------------------


def apply_hard_surface_bevel_and_weighted_normals(
    obj: Any,
    *,
    width: float = 0.008,
    segments: int = 2,
    angle_limit_deg: float = 30.0,
) -> None:
    """Attach non-destructive `BEVEL` + `WEIGHTED_NORMAL` stack for artifact-free highlights."""
    if getattr(obj, "type", None) != "MESH":
        return
    if hasattr(obj.data, "polygons"):
        obj.data.polygons.foreach_set("use_smooth", [True] * len(obj.data.polygons))

    bev = obj.modifiers.new(name="CraftBevel", type="BEVEL")
    bev.width = float(width)
    bev.segments = int(segments)
    bev.limit_method = "ANGLE"
    bev.angle_limit = math.radians(float(angle_limit_deg))
    bev.harden_normals = False

    wn = obj.modifiers.new(name="CraftWeightedNormal", type="WEIGHTED_NORMAL")
    wn.mode = "FACE_AREA"
    if hasattr(wn, "keep_sharp"):
        wn.keep_sharp = True


def mark_sharp_edges_by_angle(bm: Any, angle_deg: float = 35.0) -> int:
    """Mark manifold edges sharper than `angle_deg` (`edge.smooth = False`) to stop wall creases."""
    thresh = math.radians(float(angle_deg))
    marked = 0
    for edge in bm.edges:
        if len(edge.link_faces) == 2:
            if edge.calc_face_angle(0.0) >= thresh:
                edge.smooth = False
                marked += 1
            else:
                edge.smooth = True
    return marked


def build_mesh_object(
    name: str,
    bm: Any,
    slots: Sequence[str],
    *,
    collection: Any | None = None,
    uv_scale: float = 1.0,
    smooth_shading: bool = False,
    add_bevel: bool = False,
    bevel_width: float = 0.008,
    bevel_segments: int = 2,
    add_weighted_normals: bool = False,
    auto_sharp_angle_deg: float | None = 35.0,
) -> Any:
    """Convert `bm` into a Blender mesh object with outward normals, UVs, and `SLOT_*` materials."""
    import bmesh
    import bpy

    apply_box_uv(bm, uv_scale=uv_scale)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if smooth_shading and auto_sharp_angle_deg is not None:
        mark_sharp_edges_by_angle(bm, angle_deg=float(auto_sharp_angle_deg))

    mesh = bpy.data.meshes.new(f"{name}_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    for slot in slots:
        mesh.materials.append(ensure_slot_material(slot))

    if smooth_shading and len(mesh.polygons) > 0:
        mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))

    obj = bpy.data.objects.new(name, mesh)
    target_col = collection or bpy.context.scene.collection
    target_col.objects.link(obj)

    if add_bevel and add_weighted_normals:
        apply_hard_surface_bevel_and_weighted_normals(
            obj, width=bevel_width, segments=bevel_segments
        )
    elif add_weighted_normals:
        wn = obj.modifiers.new(name="CraftWeightedNormal", type="WEIGHTED_NORMAL")
        wn.mode = "FACE_AREA"
        if hasattr(wn, "keep_sharp"):
            wn.keep_sharp = True
    elif add_bevel:
        bev = obj.modifiers.new(name="CraftBevel", type="BEVEL")
        bev.width = float(bevel_width)
        bev.segments = int(bevel_segments)
        bev.limit_method = "ANGLE"
        bev.angle_limit = math.radians(30.0)
    elif smooth_shading and auto_sharp_angle_deg is not None:
        split = obj.modifiers.new(name="CraftEdgeSplit", type="EDGE_SPLIT")
        split.use_edge_angle = False
        split.use_edge_sharp = True
    return obj


def add_pivot_empty(
    name: str,
    location_m: tuple[float, float, float],
    *,
    parent: Any | None = None,
    collection: Any | None = None,
    axis_display_size: float = 0.12,
) -> Any:
    """Create a named `PIVOT_*` empty for animation rigging."""
    import bpy

    empty = bpy.data.objects.new(name, None)
    empty.empty_display_type = "ARROWS"
    empty.empty_display_size = axis_display_size
    empty.location = location_m
    target_col = collection or bpy.context.scene.collection
    target_col.objects.link(empty)
    if parent is not None:
        empty.parent = parent
    return empty


def apply_micro_jitter_to_object(
    obj: Any,
    seed: int,
    index: int,
    *,
    pos_m: float = 0.002,
    rot_deg: float = 1.0,
    scale_pct: float = 0.015,
) -> None:
    """Apply subtle deterministic human micro-jitter onto an existing Blender object."""
    tf = compute_micro_jitter_transform(
        seed, index, pos_m=pos_m, rot_deg=rot_deg, scale_pct=scale_pct
    )
    lx, ly, lz = tf["loc_offset"]
    rx, ry, rz = tf["rot_offset_deg"]
    sx, sy, sz = tf["scale_mult"]
    obj.location = (obj.location[0] + lx, obj.location[1] + ly, obj.location[2] + lz)
    obj.rotation_euler = (
        obj.rotation_euler[0] + math.radians(rx),
        obj.rotation_euler[1] + math.radians(ry),
        obj.rotation_euler[2] + math.radians(rz),
    )
    obj.scale = (obj.scale[0] * sx, obj.scale[1] * sy, obj.scale[2] * sz)


def begin_clean_asset_scene() -> None:
    """Remove factory-startup `Cube`/`Camera`/`Light` objects & orphans before building an asset."""
    import bpy

    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for datablock in (bpy.data.meshes, bpy.data.cameras, bpy.data.lights, bpy.data.materials):
        for item in list(datablock):
            if item.users == 0:
                datablock.remove(item)


def save_asset_blend(out_path: Path) -> Path:
    """Save standalone `.blend` asset file cleanly using `copy=True` (MCP-safe)."""
    import bpy

    from blender_lib.build_stamp import write_stamp

    out_path.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(out_path), copy=True)
    write_stamp(out_path)
    return out_path
