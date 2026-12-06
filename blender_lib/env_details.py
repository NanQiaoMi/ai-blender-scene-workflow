"""Botanical Leonardo trees and lived-in environment set-dressing builders.

Promotes proven micro-modeling patterns (botanical trees with welded trunks & alpha-cutout
leaf clusters, terracotta flowerpots, sculpted draped laundry, slatted crates, enamel basins,
and edge-seam grounding scatter) into reusable cross-scene modules.
"""

from __future__ import annotations

import math
import random
from collections.abc import Sequence
from typing import Any

from blender_lib._compat import ensure_collection
from blender_lib.geo_primitives import (
    add_box,
    add_box_bottom,
    add_lathe,
    add_sphere,
    add_thick_cloth_grid,
    add_welded_tube,
    ensure_slot_material,
)

# ---------------------------------------------------------------------------
# Pure-Python botanical math (offline unit-testable)
# ---------------------------------------------------------------------------


def leonardo_child_radii(
    parent_radius: float,
    child_weights: Sequence[float],
) -> list[float]:
    """Compute child branch radii preserving cross-sectional area (`sum(r_i^2) == R^2`)."""
    if parent_radius <= 0.0:
        raise ValueError("`parent_radius` must be > 0.0")
    if not child_weights or any(w <= 0.0 for w in child_weights):
        raise ValueError("`child_weights` must be non-empty positive weights.")

    total_w = float(sum(child_weights))
    parent_area = float(parent_radius) ** 2
    return [math.sqrt(parent_area * (float(w) / total_w)) for w in child_weights]


def generate_tree_skeleton(
    seed: int,
    *,
    trunk_height: float = 4.2,
    trunk_radius: float = 0.26,
    levels: int = 3,
    spread_deg: float = 34.0,
) -> list[dict[str, Any]]:
    """Generate a deterministic phototropic tree skeleton honoring Leonardo's rule."""
    if levels < 1:
        raise ValueError("`levels` must be >= 1.")
    rng = random.Random(int(seed))
    branches: list[dict[str, Any]] = []

    # Continuous curved central-leader trunk tapering organically into upper crown (zero stump cut)
    fork_z = trunk_height * 0.48
    lean_x = rng.uniform(-0.14, 0.14)
    lean_y = rng.uniform(-0.14, 0.14)
    leader_top_z = trunk_height * 0.82
    trunk_pts = [
        (0.0, 0.0, 0.0),
        (lean_x * 0.25, lean_y * 0.25, trunk_height * 0.24),
        (lean_x * 0.70, lean_y * 0.70, fork_z),
        (lean_x * 0.95, lean_y * 0.95, trunk_height * 0.65),
        (lean_x * 0.65, lean_y * 0.65, leader_top_z),
    ]
    trunk_radii = [
        trunk_radius * 1.25,  # flared root collar
        trunk_radius * 0.86,
        trunk_radius * 0.62,
        trunk_radius * 0.36,
        trunk_radius * 0.11,
    ]
    branches.append({"level": 0, "points": trunk_pts, "radii": trunk_radii})

    def _grow_limb(
        start: tuple[float, float, float],
        base_rad: float,
        az: float,
        elev_deg: float,
        length: float,
        level: int,
    ) -> None:
        el = math.radians(elev_deg)
        dx = math.cos(az) * math.cos(el)
        dy = math.sin(az) * math.cos(el)
        dz = math.sin(el)
        mid = (
            start[0] + dx * length * 0.52 + rng.uniform(-0.08, 0.08),
            start[1] + dy * length * 0.52 + rng.uniform(-0.08, 0.08),
            start[2] + dz * length * 0.48,
        )
        # Phototropic upward tip curve
        end = (
            start[0] + dx * length,
            start[1] + dy * length,
            start[2] + (dz + 0.14) * length,
        )
        tip_rad = base_rad * (0.58 if level < levels else 0.35)
        start_rad = base_rad * 1.12 if level == 1 else base_rad
        branches.append(
            {
                "level": level,
                "points": [start, mid, end],
                "radii": [start_rad, 0.5 * (start_rad + tip_rad), tip_rad],
            }
        )
        if level >= levels:
            return

        n_children = 3 if level == 1 else 2
        weights = [rng.uniform(0.75, 1.25) for _ in range(n_children)]
        child_rads = leonardo_child_radii(tip_rad * 1.05, weights)
        for ci, crad in enumerate(child_rads):
            c_az = az + (ci - (n_children - 1) * 0.5) * math.radians(spread_deg * 1.35)
            c_az += rng.uniform(-0.22, 0.22)
            c_elev = max(14.0, elev_deg + rng.uniform(-10.0, 16.0))
            _grow_limb(end, crad, c_az, c_elev, length * rng.uniform(0.62, 0.78), level + 1)

    n_primary = 4
    primary_weights = [rng.uniform(0.85, 1.15) for _ in range(n_primary)]
    primary_rads = leonardo_child_radii(trunk_radii[2] * 0.92, primary_weights)
    base_az = rng.uniform(0.0, math.tau)
    for idx, p_rad in enumerate(primary_rads):
        t_stagger = idx / float(max(1, n_primary - 1))
        limb_start = (
            trunk_pts[2][0] + (trunk_pts[3][0] - trunk_pts[2][0]) * t_stagger,
            trunk_pts[2][1] + (trunk_pts[3][1] - trunk_pts[2][1]) * t_stagger,
            trunk_pts[2][2] + (trunk_pts[3][2] - trunk_pts[2][2]) * t_stagger,
        )
        az = base_az + (math.tau * idx) / n_primary + rng.uniform(-0.25, 0.25)
        _grow_limb(
            limb_start,
            p_rad,
            az,
            elev_deg=50.0 + rng.uniform(-6.0, 14.0),
            length=trunk_height * rng.uniform(0.32, 0.42),
            level=1,
        )

    return branches


def smooth_polyline_catmull_rom(
    points: Sequence[tuple[float, float, float]],
    radii: Sequence[float],
    *,
    subdivisions: int = 2,
) -> tuple[list[tuple[float, float, float]], list[float]]:
    """Interpolate branch polylines with Catmull-Rom splines to eliminate sharp bends."""
    pts = [tuple(float(v) for v in p) for p in points]
    rads = [float(r) for r in radii]
    if len(pts) < 3 or subdivisions <= 0:
        return pts, rads

    ext_p = [pts[0], *pts, pts[-1]]
    ext_r = [rads[0], *rads, rads[-1]]
    out_pts: list[tuple[float, float, float]] = [pts[0]]
    out_rads: list[float] = [rads[0]]

    for i in range(1, len(ext_p) - 2):
        p0, p1, p2, p3 = ext_p[i - 1], ext_p[i], ext_p[i + 1], ext_p[i + 2]
        r0, r1, r2, r3 = ext_r[i - 1], ext_r[i], ext_r[i + 1], ext_r[i + 2]
        for step in range(1, subdivisions + 2):
            t = step / float(subdivisions + 1)
            t2 = t * t
            t3 = t2 * t
            coord = tuple(
                0.5
                * (
                    (2.0 * p1[k])
                    + (-p0[k] + p2[k]) * t
                    + (2.0 * p0[k] - 5.0 * p1[k] + 4.0 * p2[k] - p3[k]) * t2
                    + (-p0[k] + 3.0 * p1[k] - 3.0 * p2[k] + p3[k]) * t3
                )
                for k in range(3)
            )
            r_interp = max(
                0.004,
                0.5
                * (
                    (2.0 * r1)
                    + (-r0 + r2) * t
                    + (2.0 * r0 - 5.0 * r1 + 4.0 * r2 - r3) * t2
                    + (-r0 + 3.0 * r1 - 3.0 * r2 + r3) * t3
                ),
            )
            out_pts.append(coord)  # type: ignore[arg-type]
            out_rads.append(r_interp)

    return out_pts, out_rads


def compute_sky_hole_pruned_tips(
    tips: Sequence[tuple[float, float, float]],
    seed: int,
    *,
    sky_hole_ratio: float = 0.28,
) -> list[tuple[float, float, float]]:
    """Prune 25%-35% of interior/overlapping tips deterministically for natural sky holes."""
    tip_list = list(tips)
    if len(tip_list) <= 3 or sky_hole_ratio <= 0.0:
        return tip_list

    clamped = max(0.0, min(0.5, float(sky_hole_ratio)))
    rng = random.Random(int(seed) + 409)
    # Keep outermost perimeter tips preferentially; prune a fraction of clustered tips
    kept = [t for t in tip_list if rng.random() >= clamped]
    return kept if kept else tip_list[: max(1, len(tip_list) // 2)]


# ---------------------------------------------------------------------------
# Blender 3D botanical & environment prop builders
# ---------------------------------------------------------------------------


def _add_curved_leaf_sprig(
    bm: Any,
    center: tuple[float, float, float],
    size: float,
    rot_deg: tuple[float, float, float],
    mat_idx: int,
) -> None:
    """Build a 2x2 V-folded & arched leaf sprig card preserving exact `[0, 1]` UVs."""
    from mathutils import Euler, Matrix, Vector

    uv_layer = bm.loops.layers.uv.verify()
    half = size * 0.5
    arch = size * 0.14
    v_fold = size * 0.11
    xf = (
        Matrix.Translation(Vector(center))
        @ Euler(tuple(math.radians(a) for a in rot_deg), "XYZ").to_matrix().to_4x4()
    )

    grid: list[list[Any]] = []
    for _iy, v in enumerate((0.0, 0.5, 1.0)):
        ly = (v - 0.5) * size
        row: list[Any] = []
        for _ix, u in enumerate((0.0, 0.5, 1.0)):
            lx = (u - 0.5) * size
            # Arch along length (Y) + V-crease across center rib (X=0)
            lz = arch * (1.0 - 4.0 * (v - 0.5) ** 2) + v_fold * abs(u - 0.5) * 2.0
            row.append(bm.verts.new(xf @ Vector((lx, ly, lz))))
        grid.append(row)

    del half
    u_vals = (0.0, 0.5, 1.0)
    v_vals = (0.0, 0.5, 1.0)
    for iy in range(2):
        for ix in range(2):
            verts = (grid[iy][ix], grid[iy][ix + 1], grid[iy + 1][ix + 1], grid[iy + 1][ix])
            face = bm.faces.new(verts)
            face.material_index = mat_idx
            face.smooth = True
            uvs = (
                (u_vals[ix], v_vals[iy]),
                (u_vals[ix + 1], v_vals[iy]),
                (u_vals[ix + 1], v_vals[iy + 1]),
                (u_vals[ix], v_vals[iy + 1]),
            )
            for loop, uv in zip(face.loops, uvs, strict=True):
                loop[uv_layer].uv = uv


def _add_uv_leaf_card(
    bm: Any,
    center: tuple[float, float, float],
    size: float,
    rot_deg: tuple[float, float, float],
    mat_idx: int,
) -> None:
    _add_curved_leaf_sprig(bm, center, size, rot_deg, mat_idx)


def build_botanical_tree(
    name: str,
    *,
    seed: int = 42,
    trunk_height: float = 4.2,
    trunk_radius: float = 0.26,
    levels: int = 4,
    leaf_clusters_per_tip: int = 6,
    leaf_card_size: float = 0.42,
    sky_hole_ratio: float = 0.28,
    transfer_canopy_normals: bool = True,
    normal_transfer_mix: float = 0.80,
    bark_slot: str = "SLOT_BARK_TREE",
    leaf_slot: str = "SLOT_FOLIAGE_LEAF",
    collection: Any | None = None,
) -> Any:
    """Build an AAA botanical tree with smoothed bark, sky holes, curved sprigs & canopy normals."""
    import bmesh
    import bpy

    skeleton = generate_tree_skeleton(
        seed, trunk_height=trunk_height, trunk_radius=trunk_radius, levels=levels
    )
    rng = random.Random(int(seed) + 991)

    # 1. Smoothed trunk & 4-level branching bark mesh with 1 UV = 1m mapping
    bark_bm = bmesh.new()
    uv_bark = bark_bm.loops.layers.uv.verify()
    raw_tips: list[tuple[float, float, float]] = []
    for br in skeleton:
        lvl = int(br["level"])
        segs = 14 if lvl == 0 else (9 if lvl == 1 else (7 if lvl == 2 else 5))
        s_pts, s_rads = smooth_polyline_catmull_rom(br["points"], br["radii"], subdivisions=2)
        add_welded_tube(bark_bm, s_pts, s_rads, segments=segs, cap_ends=True, mat_idx=0)
        if lvl >= max(1, levels - 1):
            raw_tips.append(tuple(s_pts[-1]))

    for face in bark_bm.faces:
        face.smooth = True
        n = face.normal
        for loop in face.loops:
            co = loop.vert.co
            if abs(n.z) >= max(abs(n.x), abs(n.y)):
                loop[uv_bark].uv = (co.x, co.y)
            elif abs(n.x) >= abs(n.y):
                loop[uv_bark].uv = (co.y, co.z)
            else:
                loop[uv_bark].uv = (co.x, co.z)

    bmesh.ops.recalc_face_normals(bark_bm, faces=bark_bm.faces)
    bark_mesh = bpy.data.meshes.new(f"{name}_Mesh")
    bark_bm.to_mesh(bark_mesh)
    bark_bm.free()
    bark_mesh.materials.append(ensure_slot_material(bark_slot))

    target_col = collection or bpy.context.scene.collection
    trunk_obj = bpy.data.objects.new(name, bark_mesh)
    target_col.objects.link(trunk_obj)

    # 2. Curved V-folded leaf sprig cards around pruned sky-hole tips (preserving [0, 1] UVs!)
    pruned_tips = compute_sky_hole_pruned_tips(raw_tips, seed, sky_hole_ratio=sky_hole_ratio)
    leaf_bm = bmesh.new()
    canopy_centers: list[tuple[float, float, float]] = []
    for tip in pruned_tips:
        for _ in range(leaf_clusters_per_tip):
            cx = tip[0] + rng.uniform(-leaf_card_size * 0.72, leaf_card_size * 0.72)
            cy = tip[1] + rng.uniform(-leaf_card_size * 0.72, leaf_card_size * 0.72)
            cz = tip[2] + rng.uniform(-leaf_card_size * 0.40, leaf_card_size * 0.60)
            sz = leaf_card_size * rng.uniform(0.75, 1.18)
            rz = rng.uniform(0.0, 360.0)
            rx = rng.uniform(-45.0, 45.0)
            ry = rng.uniform(-35.0, 35.0)
            _add_curved_leaf_sprig(leaf_bm, (cx, cy, cz), sz, (rx, ry, rz), mat_idx=0)
            _add_curved_leaf_sprig(
                leaf_bm, (cx, cy, cz), sz * 0.90, (rx + 56.0, ry, rz + 78.0), mat_idx=0
            )
            canopy_centers.append((cx, cy, cz))

    if len(leaf_bm.faces) == 0:
        leaf_bm.free()
        bark_mesh.materials.append(ensure_slot_material(leaf_slot))
        return trunk_obj

    bmesh.ops.recalc_face_normals(leaf_bm, faces=leaf_bm.faces)
    leaf_mesh = bpy.data.meshes.new(f"__TmpLeafMesh_{name}")
    leaf_bm.to_mesh(leaf_mesh)
    leaf_bm.free()
    leaf_mesh.materials.append(ensure_slot_material(leaf_slot))

    leaf_obj = bpy.data.objects.new(f"__TmpLeafObj_{name}", leaf_mesh)
    target_col.objects.link(leaf_obj)

    proxy_obj: Any | None = None
    if transfer_canopy_normals and len(canopy_centers) >= 4:
        proxy_bm = bmesh.new()
        for pt in canopy_centers:
            proxy_bm.verts.new(pt)
        bmesh.ops.convex_hull(proxy_bm, input=proxy_bm.verts)
        for face in proxy_bm.faces:
            face.smooth = True
        bmesh.ops.recalc_face_normals(proxy_bm, faces=proxy_bm.faces)
        proxy_mesh = bpy.data.meshes.new(f"__TmpCanopyProxy_{name}")
        proxy_bm.to_mesh(proxy_mesh)
        proxy_bm.free()
        proxy_obj = bpy.data.objects.new(f"__TmpCanopyProxy_{name}", proxy_mesh)
        target_col.objects.link(proxy_obj)

        dt = leaf_obj.modifiers.new(name="CanopyNormals", type="DATA_TRANSFER")
        dt.object = proxy_obj
        dt.use_loop_data = True
        dt.data_types_loops = {"CUSTOM_NORMAL"}
        dt.loop_mapping = "POLYINTERP_NEAREST"
        dt.mix_mode = "REPLACE"
        dt.mix_factor = max(0.0, min(1.0, float(normal_transfer_mix)))

        depsgraph = bpy.context.evaluated_depsgraph_get()
        eval_leaf = leaf_obj.evaluated_get(depsgraph)
        baked_leaf_mesh = bpy.data.meshes.new_from_object(
            eval_leaf, preserve_all_data_layers=True, depsgraph=depsgraph
        )
        baked_leaf_mesh.materials.clear()
        baked_leaf_mesh.materials.append(ensure_slot_material(leaf_slot))
        leaf_obj.modifiers.remove(dt)
        leaf_obj.data = baked_leaf_mesh
        if leaf_mesh.users == 0:
            bpy.data.meshes.remove(leaf_mesh)

    if proxy_obj is not None:
        p_mesh = proxy_obj.data
        bpy.data.objects.remove(proxy_obj, do_unlink=True)
        if p_mesh is not None and p_mesh.users == 0:
            bpy.data.meshes.remove(p_mesh)

    # Merge baked foliage cleanly into `trunk_obj` so a single clean tree object is returned
    bpy.ops.object.select_all(action="DESELECT")
    trunk_obj.select_set(True)
    leaf_obj.select_set(True)
    bpy.context.view_layer.objects.active = trunk_obj
    bpy.ops.object.join()
    return trunk_obj


def add_botanical_flowerpot(
    bm: Any,
    pos: tuple[float, float, float],
    radius: float,
    height: float,
    mat_pot: int,
    mat_leaf: int,
    *,
    mat_flower: int | None = None,
    seed: int = 0,
) -> None:
    """Build a lathed terracotta flowerpot with saucer, soil & fanned 3D leaf blades."""
    px, py, pz = pos
    add_lathe(
        bm,
        [
            (radius * 0.92, 0.0),
            (radius * 1.02, 0.028),
            (radius * 0.96, 0.032),
            (radius * 0.72, 0.030),
            (radius * 0.96, height * 0.86),
            (radius * 1.06, height * 0.90),
            (radius * 1.06, height),
            (radius * 0.90, height),
            (radius * 0.86, height * 0.84),
        ],
        segments=14,
        center=(px, py, pz),
        close_bottom=True,
        close_top=True,
        mat_idx=mat_pot,
    )

    soil_z = pz + height * 0.86
    num_leaves = 11
    for li in range(num_leaves):
        az = (2.0 * math.pi * li) / num_leaves + ((seed * 37 + li * 19) % 11) * 0.05
        pitch = 26.0 + ((li * 23 + seed * 13) % 42)
        leaf_len = radius * (1.25 + ((li + seed) % 3) * 0.30)
        leaf_w = radius * 0.42
        rad_p = math.radians(pitch)
        dx = math.cos(az) * math.sin(rad_p)
        dy = math.sin(az) * math.sin(rad_p)
        dz = math.cos(rad_p)
        mid = (
            px + dx * leaf_len * 0.52,
            py + dy * leaf_len * 0.52,
            soil_z + dz * leaf_len * 0.52,
        )
        add_box(
            bm,
            mid,
            (leaf_w, leaf_w * 0.18, leaf_len),
            rot_deg=(0.0, pitch, math.degrees(az)),
            bevel=0.002,
            mat_idx=mat_leaf,
        )

    if mat_flower is not None:
        for fi in range(4):
            az = (2.0 * math.pi * fi) / 4.0 + seed * 0.7
            fr = radius * 0.46
            add_sphere(
                bm,
                (
                    px + fr * math.cos(az),
                    py + fr * math.sin(az),
                    soil_z + height * (0.65 + (fi % 2) * 0.18),
                ),
                radius * 0.24,
                u_segments=7,
                v_segments=5,
                mat_idx=mat_flower,
            )


def add_draped_laundry_item(
    bm: Any,
    pole_pos: tuple[float, float, float],
    *,
    kind: str = "quilt",
    width: float = 0.65,
    drop_h: float = 0.75,
    facing_y: float = 1.0,
    mat_cloth: int = 0,
    mat_trim: int = 1,
    phase: float = 0.0,
) -> None:
    """Build sculpted hanging 3D laundry (`quilt` draped over pole or pleated `shirt`)."""
    px, py, pz = pole_pos
    sway = 1.0 if facing_y >= 0.0 else -1.0
    if kind == "shirt":
        rows, cols = 7, 7
        grid: list[list[tuple[float, float, float]]] = []
        dirs: list[list[tuple[float, float, float]]] = []
        for r in range(rows):
            v = r / (rows - 1)
            cur_w = width * (0.92 + 0.14 * math.sin(v * math.pi * 0.85))
            breeze_y = sway * (0.042 * (v**1.35))
            row_pts: list[tuple[float, float, float]] = []
            row_dirs: list[tuple[float, float, float]] = []
            for c in range(cols):
                u = (c / (cols - 1)) * 2.0 - 1.0
                pleat_y = 0.018 * v * math.sin(u * math.pi * 2.5 + phase + v * 1.4)
                row_pts.append(
                    (px + u * cur_w * 0.5, py + breeze_y + pleat_y, pz - 0.06 - v * drop_h)
                )
                row_dirs.append((0.0, 1.0, 0.0))
            grid.append(row_pts)
            dirs.append(row_dirs)
        add_thick_cloth_grid(bm, grid, dirs, 0.014, mat_cloth)
        return

    # Continuous quilt/sheet draped smoothly over pole crown
    pole_r = 0.024
    front_steps, arc_steps, back_steps = 5, 4, 4
    total_rows = front_steps + arc_steps + back_steps
    cols = 9
    q_grid: list[list[tuple[float, float, float]]] = []
    q_dirs: list[list[tuple[float, float, float]]] = []
    for ri in range(total_rows):
        if ri < front_steps:
            t = 1.0 - ri / front_steps
            base_y = pole_r * sway + sway * 0.042 * (t**1.4)
            base_z = pz - t * drop_h
            normal_dir = (0.0, sway, 0.0)
        elif ri < front_steps + arc_steps:
            t_arc = (ri - front_steps) / max(1, arc_steps - 1)
            ang = t_arc * math.pi
            base_y = sway * pole_r * math.cos(ang)
            base_z = pz + pole_r * math.sin(ang)
            normal_dir = (0.0, sway * math.cos(ang), math.sin(ang))
        else:
            t = (ri - front_steps - arc_steps + 1) / back_steps
            base_y = -pole_r * sway + sway * 0.016 * (t**1.3)
            base_z = pz - t * (drop_h * 0.88)
            normal_dir = (0.0, -sway, 0.0)

        hang_amt = max(0.0, (pz - base_z) / max(0.2, drop_h))
        row_pts = []
        row_dirs = []
        for c in range(cols):
            u = (c / (cols - 1)) * 2.0 - 1.0
            wave = 0.022 * hang_amt * math.sin(u * math.pi * 3.0 + phase + hang_amt * 1.1)
            row_pts.append(
                (
                    px + u * width * 0.5,
                    py + base_y + wave,
                    base_z - 0.012 * hang_amt * math.cos(u * math.pi * 2.0),
                )
            )
            row_dirs.append(normal_dir)
        q_grid.append(row_pts)
        q_dirs.append(row_dirs)

    add_thick_cloth_grid(bm, q_grid, q_dirs, 0.018, mat_cloth)
    for clip_u in (-0.36, 0.36):
        add_box(bm, (px + clip_u * width, py, pz + 0.036), (0.016, 0.030, 0.052), mat_idx=mat_trim)


def add_slatted_crate(
    bm: Any,
    pos: tuple[float, float, float],
    size: tuple[float, float, float],
    mat_wood: int,
) -> None:
    """Build an open-top slatted wooden storage crate with corner posts and gapped side planks."""
    cx, cy, zb = pos
    wx, dy, hz = size
    post = 0.028
    add_box_bottom(bm, cx, cy, zb, wx, dy, 0.018, mat_idx=mat_wood)
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            add_box_bottom(
                bm,
                cx + sx * (wx * 0.5 - post * 0.5),
                cy + sy * (dy * 0.5 - post * 0.5),
                zb,
                post,
                post,
                hz,
                mat_idx=mat_wood,
            )
    slat_h = hz * 0.24
    for row_i in range(3):
        sz = zb + 0.03 + row_i * (hz * 0.32)
        for sy in (-1.0, 1.0):
            add_box_bottom(
                bm, cx, cy + sy * (dy * 0.5 - 0.008), sz, wx, 0.014, slat_h, mat_idx=mat_wood
            )
        for sx in (-1.0, 1.0):
            add_box_bottom(
                bm, cx + sx * (wx * 0.5 - 0.008), cy, sz, 0.014, dy, slat_h, mat_idx=mat_wood
            )


def add_enamel_basin(
    bm: Any,
    pos: tuple[float, float, float],
    radius: float,
    mat_body: int,
    mat_rim: int,
) -> None:
    """Build a flared enamel washbasin with rolled contrasting rim."""
    h = radius * 0.46
    add_lathe(
        bm,
        [
            (radius * 0.62, 0.0),
            (radius * 0.92, h * 0.85),
            (radius * 1.00, h * 0.94),
            (radius * 0.88, h * 0.82),
            (radius * 0.58, 0.015),
        ],
        segments=16,
        center=pos,
        close_bottom=True,
        close_top=True,
        mat_idx=mat_body,
    )
    add_lathe(
        bm,
        [(radius * 0.96, h * 0.88), (radius * 1.04, h * 0.96), (radius * 0.94, h * 1.02)],
        segments=16,
        center=pos,
        mat_idx=mat_rim,
    )


def scatter_edge_grounding_tufts(
    template_col: Any,
    edge_segments: Sequence[tuple[float, float, float, float, float]],
    *,
    count_per_segment: int = 10,
    seed: int = 1988,
    scale_range: tuple[float, float] = (0.7, 1.3),
    collection_name: str = "04_Foliage",
) -> list[str]:
    """Scatter 3D grass/weed grounding instances strictly along wall/plinth contact seams."""
    import bpy

    fol_col = ensure_collection(collection_name)
    rng = random.Random(int(seed))
    created: list[str] = []
    idx = 0
    for x0, y0, x1, y1, z_base in edge_segments:
        for _ in range(count_per_segment):
            t = rng.uniform(0.02, 0.98)
            px = x0 + (x1 - x0) * t + rng.uniform(-0.08, 0.08)
            py = y0 + (y1 - y0) * t + rng.uniform(-0.08, 0.08)
            inst = bpy.data.objects.new(f"Scatter_GroundingTuft_{idx:03d}", None)
            inst.instance_type = "COLLECTION"
            inst.instance_collection = template_col
            inst.location = (px, py, z_base)
            inst.rotation_euler = (0.0, 0.0, rng.uniform(0.0, math.tau))
            sc = rng.uniform(scale_range[0], scale_range[1])
            inst.scale = (sc, sc, sc * rng.uniform(0.75, 1.15))
            fol_col.objects.link(inst)
            created.append(inst.name)
            idx += 1
    return created
