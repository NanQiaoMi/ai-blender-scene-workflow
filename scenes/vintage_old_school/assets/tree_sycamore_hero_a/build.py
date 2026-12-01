"""Standalone asset builder: tree_sycamore_hero_a (7.80 x 7.60 x 9.80 m).

Full 3D branching campus sycamore (Platanus) with flared trunk, primary & secondary limbs,
and layered Ghibli-style volumetric 3D foliage clusters that cast dappled sunlight through
the classroom windows.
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
from mathutils import Matrix, Vector  # noqa: E402

from scenes.vintage_old_school.assets._geo_utils import (  # noqa: E402
    build_mesh_object,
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


def _add_leaf_cluster(
    bm: bmesh.types.BMesh,
    center: Vector,
    rx: float,
    ry: float,
    rz: float,
    seed: int,
    mat_idx: int = 1,
) -> None:
    """Create a Ghibli-style volumetric foliage cluster wrapped with 3D peripheral leaf sprigs."""
    res = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0)
    verts = res["verts"]
    vset = set(verts)
    for idx, v in enumerate(verts):
        n = 0.78 + 0.30 * math.sin(idx * 1.9 + seed * 3.1) * math.cos(v.co.z * 2.7 + seed)
        v.co = Vector(
            (center.x + v.co.x * rx * n, center.y + v.co.y * ry * n, center.z + v.co.z * rz * n)
        )
    for f in bm.faces:
        if all(v in vset for v in f.verts):
            f.material_index = mat_idx

    # Add 18 angled 3D leaf-sprig cards around the perimeter for feathery backlit Gobo silhouettes
    for k in range(18):
        phi = (2.0 * math.pi * k) / 18.0 + seed * 0.37
        elev = -0.35 + 0.85 * ((k * 7 + seed) % 9) / 8.0
        ce, se = math.cos(elev), math.sin(elev)
        dir_v = Vector((math.cos(phi) * ce, math.sin(phi) * ce, se))
        pos = center + Vector((dir_v.x * rx * 0.92, dir_v.y * ry * 0.92, dir_v.z * rz * 0.92))
        up = Vector((0.0, 0.0, 1.0)) if abs(dir_v.z) < 0.85 else Vector((1.0, 0.0, 0.0))
        t1 = dir_v.cross(up).normalized()
        t2 = dir_v.cross(t1).normalized()
        lw = min(rx, ry) * 0.28
        lh = lw * 1.15
        v0 = bm.verts.new(pos - t1 * lw * 0.5 - t2 * lh * 0.4)
        v1 = bm.verts.new(pos + t1 * lw * 0.5 - t2 * lh * 0.3)
        v2 = bm.verts.new(pos + t1 * lw * 0.35 + t2 * lh * 0.65)
        v3 = bm.verts.new(pos - t1 * lw * 0.35 + t2 * lh * 0.65)
        f = bm.faces.new((v0, v1, v2, v3))
        f.material_index = mat_idx


def build() -> bpy.types.Object:
    bm = bmesh.new()

    # 1. Flared curving sycamore trunk (z = 0.0 .. 4.1 m, SLOT_BARK_TREE = index 0)
    p0 = Vector((0.0, 0.0, 0.0))
    p1 = Vector((0.08, -0.06, 1.45))
    p2 = Vector((-0.05, 0.05, 2.95))
    p3 = Vector((0.04, 0.02, 4.15))
    _add_branch(bm, p0, p1, 0.44, 0.32, segs=12, mat_idx=0)
    _add_branch(bm, p1, p2, 0.32, 0.27, segs=10, mat_idx=0)
    _add_branch(bm, p2, p3, 0.27, 0.22, segs=10, mat_idx=0)

    # 2. 6 primary limbs + 18 secondary boughs + 3D leaf clusters (SLOT_FOLIAGE_LEAF = 1)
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

        # Secondary forks & clusters around each primary limb
        for sub_i, sub_ang in enumerate((-0.45, 0.0, 0.48)):
            sa_tot = ang + sub_ang
            sub_tip = tip + Vector(
                (math.cos(sa_tot) * 1.15, math.sin(sa_tot) * 1.15, 0.85 + 0.35 * (sub_i % 2))
            )
            _add_branch(bm, mid, sub_tip, r_base * 0.42, 0.035, segs=6, mat_idx=0)
            _add_leaf_cluster(bm, sub_tip, 1.25, 1.18, 0.92, seed, mat_idx=1)
            seed += 1
        _add_leaf_cluster(bm, tip + Vector((0.0, 0.0, 0.55)), 1.45, 1.38, 1.05, seed, mat_idx=1)
        seed += 1

    # Central upper crown dome clusters (up to z = 9.8 m)
    for cx, cy, cz, cr in (
        (0.0, 0.0, 8.65, 1.65),
        (0.95, 0.75, 8.10, 1.40),
        (-0.95, 0.65, 8.20, 1.42),
        (0.65, -0.95, 8.05, 1.38),
        (-0.85, -0.80, 8.15, 1.40),
    ):
        _add_leaf_cluster(bm, Vector((cx, cy, cz)), cr, cr * 0.95, cr * 0.74, seed, mat_idx=1)
        seed += 1

    # Keep Matrix imported/clean
    _ = Matrix.Identity(4)
    return build_mesh_object(
        ASSET_ID, bm, ["SLOT_BARK_TREE", "SLOT_FOLIAGE_LEAF"], uv_scale=0.5, smooth_angle_deg=45.0
    )


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
