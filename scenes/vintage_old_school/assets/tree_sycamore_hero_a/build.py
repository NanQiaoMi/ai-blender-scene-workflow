"""Standalone asset builder: tree_sycamore_hero_a (7.80 x 7.60 x 9.80 m).

Upgraded to studio botanical quality:
- Zero blocky icosphere blobs!
- Every canopy cluster is built from 24 intersecting curved 3D leaf-branch cards with
  explicit `[0..1]` UVs mapped to the alpha-cutout sycamore leaf sprig texture,
  creating feathery, backlit Ghibli-style tree crowns and crisp dappled sunlight shadows.
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import bmesh  # noqa: E402
import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402

from scenes.vintage_old_school.assets._geo_utils import (  # noqa: E402
    ensure_slot_material,
    run_build_and_save,
)

ASSET_ID = "tree_sycamore_hero_a"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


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


def build() -> bpy.types.Object:
    bm = bmesh.new()

    # 1. Continuous welded organic sycamore trunk with flared root buttress (zero horizontal seams!)
    p3 = Vector((0.04, 0.02, 4.15))
    _add_welded_trunk(
        bm,
        [
            (Vector((0.0, 0.0, -0.05)), 0.56),
            (Vector((0.04, -0.03, 0.55)), 0.39),
            (Vector((0.08, -0.06, 1.55)), 0.32),
            (Vector((-0.04, 0.04, 2.85)), 0.27),
            (p3, 0.22),
        ],
        segs=16,
        mat_idx=0,
    )

    # 2. 6 primary limbs + 18 secondary boughs + feathery alpha-cutout 3D foliage clusters
    limb_specs = [
        (0.0, 2.7, 6.4, 0.16),
        (58.0, 3.0, 6.8, 0.17),
        (122.0, 2.8, 6.2, 0.16),
        (185.0, 2.9, 6.9, 0.17),
        (248.0, 2.6, 6.3, 0.15),
        (305.0, 2.5, 7.2, 0.16),
    ]
    seed = 1
    for deg, reach, top_z, r_base in limb_specs:
        ang = math.radians(deg)
        ca, sa = math.cos(ang), math.sin(ang)
        mid = p3 + Vector((ca * reach * 0.55, sa * reach * 0.55, (top_z - p3.z) * 0.58))
        tip = Vector((ca * reach, sa * reach, top_z))
        _add_branch(bm, p3, mid, r_base, r_base * 0.68, segs=8, mat_idx=0)
        _add_branch(bm, mid, tip, r_base * 0.68, r_base * 0.32, segs=7, mat_idx=0)

        for sub_i, sub_ang in enumerate((-0.45, 0.0, 0.48)):
            sa_tot = ang + sub_ang
            sub_tip = tip + Vector(
                (math.cos(sa_tot) * 1.15, math.sin(sa_tot) * 1.15, 0.85 + 0.35 * (sub_i % 2))
            )
            _add_branch(bm, mid, sub_tip, r_base * 0.42, 0.035, segs=6, mat_idx=0)
            _add_leaf_cluster(
                bm,
                sub_tip,
                1.35,
                1.28,
                1.00,
                seed,
                mat_idx=1,
                num_cards=38,
                card_scale=0.68,
                max_card_size=0.86,
            )
            seed += 1
        _add_leaf_cluster(
            bm,
            tip + Vector((0.0, 0.0, 0.55)),
            1.50,
            1.42,
            1.10,
            seed,
            mat_idx=1,
            num_cards=38,
            card_scale=0.68,
            max_card_size=0.86,
        )
        seed += 1
        if deg in (0.0, 122.0, 248.0):
            spray_tip = tip + Vector((ca * 1.25, sa * 1.25, 1.15))
            _add_branch(bm, tip, spray_tip, 0.045, 0.022, segs=5, mat_idx=0)
            _add_leaf_cluster(
                bm,
                spray_tip,
                0.85,
                0.82,
                0.68,
                seed,
                mat_idx=1,
                num_cards=24,
                card_scale=0.68,
                max_card_size=0.76,
            )
            seed += 1

    for cx, cy, cz, cr in (
        (0.0, 0.0, 8.65, 1.75),
        (0.95, 0.75, 8.10, 1.48),
        (-0.95, 0.65, 8.20, 1.48),
        (0.65, -0.95, 8.05, 1.45),
        (-0.85, -0.80, 8.15, 1.45),
    ):
        _add_leaf_cluster(
            bm,
            Vector((cx, cy, cz)),
            cr,
            cr * 0.95,
            cr * 0.74,
            seed,
            mat_idx=1,
            num_cards=38,
            card_scale=0.68,
            max_card_size=0.86,
        )
        seed += 1

    return _finalize_tree_mesh(ASSET_ID, bm, ["SLOT_BARK_TREE", "SLOT_FOLIAGE_LEAF"])


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
