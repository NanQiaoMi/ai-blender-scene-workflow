"""Shared legacy procedural tree mesh helpers for `vintage_old_school` assets."""

from __future__ import annotations

import math

import bmesh
import bpy
from mathutils import Vector

from scenes.vintage_old_school.assets._geo_utils import ensure_slot_material


def _add_branch(
    bm: bmesh.types.BMesh,
    p0: Vector,
    p1: Vector,
    r0: float,
    r1: float,
    *,
    segs: int = 8,
    mat_idx: int = 0,
) -> None:
    vec = p1 - p0
    length = vec.length
    if length < 1e-4:
        return
    z_axis = vec.normalized()
    up = Vector((1.0, 0.0, 0.0)) if abs(z_axis.z) > 0.9 else Vector((0.0, 0.0, 1.0))
    x_axis = up.cross(z_axis).normalized()
    y_axis = z_axis.cross(x_axis).normalized()

    uv_layer = bm.loops.layers.uv.verify()
    ring0, ring1 = [], []
    for i in range(segs):
        ang = (2.0 * math.pi * i) / segs
        ca, sa = math.cos(ang), math.sin(ang)
        d = x_axis * ca + y_axis * sa
        ring0.append(bm.verts.new(p0 + d * r0))
        ring1.append(bm.verts.new(p1 + d * r1))
    for i in range(segs):
        j = (i + 1) % segs
        f = bm.faces.new((ring0[i], ring0[j], ring1[j], ring1[i]))
        f.material_index = mat_idx
        u0, u1 = i / segs, (i + 1) / segs
        v0, v1 = 0.0, length * 0.65
        for loop, uv in zip(f.loops, ((u0, v0), (u1, v0), (u1, v1), (u0, v1)), strict=False):
            loop[uv_layer].uv = uv


def _add_leaf_cluster(
    bm: bmesh.types.BMesh,
    center: Vector,
    rx: float,
    ry: float,
    rz: float,
    seed: int,
    mat_idx: int = 1,
    *,
    num_cards: int = 26,
    max_card_size: float | None = None,
    card_scale: float = 1.18,
) -> None:
    """Create a feathery volumetric cluster of intersecting alpha-cutout 3D leaf sprig cards."""
    uv_layer = bm.loops.layers.uv.verify()
    card_size = max(0.42, min(rx, ry) * card_scale)
    if max_card_size is not None:
        card_size = min(card_size, max_card_size)

    for k in range(num_cards):
        # Golden-angle Fibonacci distribution across the ellipsoid shell & interior
        t = (k + 0.5) / num_cards
        phi = k * 2.39996323 + seed * 0.71
        z_unit = 1.0 - 2.0 * t
        r_xy = math.sqrt(max(0.0, 1.0 - z_unit * z_unit))
        shell_r = 0.42 + 0.58 * (((k * 7 + seed * 3) % 11) / 10.0)

        offset = Vector(
            (
                math.cos(phi) * r_xy * rx * shell_r,
                math.sin(phi) * r_xy * ry * shell_r,
                z_unit * rz * shell_r,
            )
        )
        pos = center + offset

        # Orient card outward & slightly tilted so light catches every angle naturally
        normal = offset.normalized() if offset.length > 1e-4 else Vector((0.0, 0.0, 1.0))
        ref_up = Vector((0.0, 0.0, 1.0)) if abs(normal.z) < 0.85 else Vector((1.0, 0.0, 0.0))
        u_dir = normal.cross(ref_up).normalized()
        v_dir = u_dir.cross(normal).normalized()

        # Spin card randomly in its tangent plane so leaf branches never align artificially
        spin = (k * 1.37 + seed * 0.93) % math.tau
        cs, ss = math.cos(spin), math.sin(spin)
        ax = u_dir * cs + v_dir * ss
        ay = -u_dir * ss + v_dir * cs

        half = card_size * (0.40 + 0.22 * ((k + seed) % 3) * 0.5)
        bow = normal * (half * 0.18)

        # Slightly bowed 2-quad leaf sprig card for soft 3D depth (zero flat cardboard look)
        v_bl = bm.verts.new(pos - ax * half - ay * half)
        v_bm = bm.verts.new(pos - ay * half + bow)
        v_br = bm.verts.new(pos + ax * half - ay * half)
        v_tl = bm.verts.new(pos - ax * half + ay * half)
        v_tm = bm.verts.new(pos + ay * half + bow)
        v_tr = bm.verts.new(pos + ax * half + ay * half)

        for verts_q, uvs_q in (
            ((v_bl, v_bm, v_tm, v_tl), ((0.0, 0.0), (0.5, 0.0), (0.5, 1.0), (0.0, 1.0))),
            ((v_bm, v_br, v_tr, v_tm), ((0.5, 0.0), (1.0, 0.0), (1.0, 1.0), (0.5, 1.0))),
        ):
            f = bm.faces.new(verts_q)
            f.material_index = mat_idx
            for loop, uv in zip(f.loops, uvs_q, strict=False):
                loop[uv_layer].uv = uv


def _finalize_tree_mesh(
    name: str,
    bm: bmesh.types.BMesh,
    slots: list[str],
) -> bpy.types.Object:
    """Finalize tree mesh preserving explicit per-card `[0..1]` UVs (no box UV overwrite)."""
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(f"{name}_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    for slot in slots:
        mesh.materials.append(ensure_slot_material(slot))
    mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def _add_welded_trunk(
    bm: bmesh.types.BMesh,
    points_and_radii: list[tuple[Vector, float]],
    *,
    segs: int = 14,
    mat_idx: int = 0,
) -> None:
    """Build a continuous, smooth, welded organic trunk with flared root buttress (zero seams)."""
    uv_layer = bm.loops.layers.uv.verify()
    rings: list[list[bmesh.types.BMVert]] = []
    v_accum = 0.0
    v_coords: list[float] = []

    for idx, (pt, rad) in enumerate(points_and_radii):
        if idx > 0:
            v_accum += (pt - points_and_radii[idx - 1][0]).length * 0.65
        v_coords.append(v_accum)

        if idx == 0:
            tangent = (points_and_radii[1][0] - pt).normalized()
        elif idx == len(points_and_radii) - 1:
            tangent = (pt - points_and_radii[idx - 1][0]).normalized()
        else:
            tangent = (points_and_radii[idx + 1][0] - points_and_radii[idx - 1][0]).normalized()

        up = Vector((1.0, 0.0, 0.0)) if abs(tangent.z) > 0.9 else Vector((0.0, 0.0, 1.0))
        x_axis = up.cross(tangent).normalized()
        y_axis = tangent.cross(x_axis).normalized()

        ring: list[bmesh.types.BMVert] = []
        for i in range(segs):
            ang = (2.0 * math.pi * i) / segs
            # Organic root buttress fluting near ground (idx == 0..1) + subtle bark gnarl
            root_flute = 1.0 + (
                0.24 * math.cos(ang * 5.0)
                if idx == 0
                else (0.08 * math.cos(ang * 5.0) if idx == 1 else 0.0)
            )
            gnarl = 1.0 + 0.045 * math.sin(ang * 3.0 + idx * 1.4)
            r_local = rad * root_flute * gnarl
            d = x_axis * math.cos(ang) + y_axis * math.sin(ang)
            ring.append(bm.verts.new(pt + d * r_local))
        rings.append(ring)

    for ri in range(len(rings) - 1):
        r0, r1 = rings[ri], rings[ri + 1]
        v0, v1 = v_coords[ri], v_coords[ri + 1]
        for i in range(segs):
            j = (i + 1) % segs
            f = bm.faces.new((r0[i], r0[j], r1[j], r1[i]))
            f.material_index = mat_idx
            u0, u1 = i / segs, (i + 1) / segs
            for loop, uv in zip(f.loops, ((u0, v0), (u1, v0), (u1, v1), (u0, v1)), strict=False):
                loop[uv_layer].uv = uv
