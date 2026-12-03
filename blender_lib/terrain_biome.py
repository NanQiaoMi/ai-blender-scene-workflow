"""Heightfield terrain, sloped retaining walls, foundation skirts, and instanced biome scatter.

Supports both smooth urban-to-hillside transitions (`flat_radius_m > 0`) and pure natural open
mountain/valley worlds (`flat_radius_m == 0.0`). Builds VRAM-safe shared-mesh botanical trees,
shrubs, and angular boulders grounded cleanly onto terrain slopes.
"""

from __future__ import annotations

import math
import random
from collections.abc import Callable, Sequence
from typing import Any

from blender_lib import env_details
from blender_lib import geo_primitives as gp

# ---------------------------------------------------------------------------
# Pure-Python terrain & biome engine (unit-testable offline without bpy)
# ---------------------------------------------------------------------------


def _smoothstep01(t: float) -> float:
    x = max(0.0, min(1.0, float(t)))
    return x * x * (3.0 - 2.0 * x)


def sample_terrain_height(
    x: float,
    y: float,
    *,
    flat_radius_m: float = 22.0,
    transition_m: float = 18.0,
    hill_amp_m: float = 14.0,
    ridge_freq: float = 0.022,
    seed: int = 42,
) -> float:
    """Sample deterministic continuous heightfield with smooth flat-to-hill transition."""
    fx, fy = float(x), float(y)
    r = math.hypot(fx, fy)
    f_rad = max(0.0, float(flat_radius_m))
    trans = max(0.5, float(transition_m))

    if f_rad > 0.0 and r <= f_rad:
        return 0.0

    blend = 1.0 if f_rad <= 0.0 else _smoothstep01((r - f_rad) / trans)
    ph = (int(seed) % 97) * 0.37
    wf = max(0.002, float(ridge_freq))

    # Multi-octave rolling ridge profile with mild directional hill rise behind urban core (+Y)
    ridge_a = 0.5 + 0.5 * math.sin(fx * wf + ph) * math.cos(fy * wf * 0.85 - ph * 0.5)
    ridge_b = 0.5 + 0.5 * math.sin((fx * 0.65 - fy * 0.76) * wf * 2.1 + ph * 1.3)
    north_bias = _smoothstep01((fy - f_rad * 0.35) / max(12.0, trans * 1.4)) * 0.55
    radial_lift = _smoothstep01((r - f_rad) / max(18.0, trans * 2.2)) * 0.45

    raw_h = float(hill_amp_m) * (0.42 * ridge_a + 0.24 * ridge_b + north_bias + radial_lift)
    return round(blend * max(0.0, raw_h), 5)


def sample_terrain_slope_deg(
    x: float,
    y: float,
    *,
    eps_m: float = 0.5,
    height_fn: Callable[[float, float], float] | None = None,
    **height_kwargs: Any,
) -> float:
    """Compute central finite-difference terrain slope angle in degrees `[0, 90)`."""
    eps = max(0.05, float(eps_m))
    fn = (
        height_fn
        if height_fn is not None
        else (lambda px, py: sample_terrain_height(px, py, **height_kwargs))
    )
    dz_dx = (fn(x + eps, y) - fn(x - eps, y)) / (2.0 * eps)
    dz_dy = (fn(x, y + eps) - fn(x, y - eps)) / (2.0 * eps)
    grad = math.hypot(dz_dx, dz_dy)
    return round(math.degrees(math.atan(grad)), 3)


def compute_foundation_skirt_depth(
    corners_xy: Sequence[tuple[float, float]],
    height_fn: Callable[[float, float], float],
    target_floor_z: float,
    *,
    min_embed_m: float = 0.35,
) -> float:
    """Compute foundation skirt depth so every corner extends `>= min_embed_m` into terrain."""
    if not corners_xy:
        return max(0.1, float(min_embed_m))
    min_ground = min(float(height_fn(float(x), float(y))) for x, y in corners_xy)
    return round(
        max(float(min_embed_m), float(target_floor_z) - min_ground + float(min_embed_m)), 4
    )


def _point_in_any_rect(
    x: float, y: float, rects: Sequence[tuple[float, float, float, float]]
) -> bool:
    return any(r[0] <= x <= r[1] and r[2] <= y <= r[3] for r in rects)


def generate_biome_scatter_points(
    bounds_xy: tuple[float, float, float, float],
    *,
    height_fn: Callable[[float, float], float] | None = None,
    exclude_rects: Sequence[tuple[float, float, float, float]] = (),
    count: int = 180,
    min_spacing_m: float = 2.2,
    min_altitude_m: float = 0.15,
    max_slope_deg: float = 38.0,
    seed: int = 77,
) -> list[dict[str, Any]]:
    """Generate deterministic slope/altitude-filtered biome scatter points without overlaps."""
    if count <= 0:
        return []
    bx0, bx1, by0, by1 = (float(v) for v in bounds_xy)
    fn = height_fn if height_fn is not None else sample_terrain_height
    rng = random.Random(int(seed))
    spacing = max(0.3, float(min_spacing_m))
    spacing_sq = spacing * spacing

    pts: list[dict[str, Any]] = []
    max_attempts = max(200, int(count) * 18)

    for _ in range(max_attempts):
        if len(pts) >= int(count):
            break
        px = rng.uniform(bx0, bx1)
        py = rng.uniform(by0, by1)
        if _point_in_any_rect(px, py, exclude_rects):
            continue

        pz = float(fn(px, py))
        if pz < float(min_altitude_m):
            continue

        slope = sample_terrain_slope_deg(px, py, height_fn=fn)
        if slope > float(max_slope_deg):
            continue

        too_close = False
        for prev in pts:
            dx = px - prev["x"]
            dy = py - prev["y"]
            if dx * dx + dy * dy < spacing_sq:
                too_close = True
                break
        if too_close:
            continue

        # Assign biome kind realistically by slope & altitude
        roll = rng.random()
        if slope > 27.0:
            kind = "boulder" if roll < 0.70 else "shrub"
        elif pz > 5.0 and roll < 0.55:
            kind = "pine_tree"
        elif roll < 0.42:
            kind = "canopy_tree"
        elif roll < 0.72:
            kind = "shrub"
        elif roll < 0.88:
            kind = "boulder"
        else:
            kind = "grass_tuft"

        scale_range = (
            (0.85, 1.35)
            if kind in ("canopy_tree", "pine_tree")
            else ((0.70, 1.45) if kind == "boulder" else (0.75, 1.25))
        )
        pts.append(
            {
                "x": round(px, 3),
                "y": round(py, 3),
                "z": round(pz, 4),
                "slope_deg": slope,
                "kind": kind,
                "scale": round(rng.uniform(*scale_range), 3),
                "yaw_deg": round(rng.uniform(0.0, 360.0), 2),
                "variant_idx": rng.randint(0, 7),
            }
        )
    return pts


# ---------------------------------------------------------------------------
# Blender 3D terrain & biome builders (bpy/bmesh deferred inside helpers)
# ---------------------------------------------------------------------------


def build_heightfield_terrain_mesh(
    name: str,
    *,
    extent_m: float = 160.0,
    subdivisions: int = 96,
    height_fn: Callable[[float, float], float] | None = None,
    z_offset: float = 0.0,
    material_slot: str = "SLOT_BIOME_TERRAIN",
    collection: Any | None = None,
) -> Any:
    """Build a subdivided continuous heightfield terrain mesh (`1 UV = 1m`) around the world."""
    import bmesh
    import bpy

    target_col = collection or bpy.context.scene.collection
    fn = height_fn if height_fn is not None else sample_terrain_height
    ext = max(16.0, float(extent_m))
    segs = max(8, int(subdivisions))

    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=segs, y_segments=segs, size=0.5)
    for v in bm.verts:
        wx = v.co.x * (2.0 * ext)
        wy = v.co.y * (2.0 * ext)
        v.co.x = wx
        v.co.y = wy
        v.co.z = float(fn(wx, wy)) + float(z_offset)

    uv_layer = bm.loops.layers.uv.verify()
    for face in bm.faces:
        face.smooth = True
        for loop in face.loops:
            loop[uv_layer].uv = (loop.vert.co.x, loop.vert.co.y)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(f"{name}_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(gp.ensure_slot_material(material_slot))

    obj = bpy.data.objects.new(name, mesh)
    target_col.objects.link(obj)
    return obj


def build_terraced_retaining_wall(
    name: str,
    polyline_xy: Sequence[tuple[float, float]],
    *,
    height_fn: Callable[[float, float], float] | None = None,
    wall_top_z: float = 1.6,
    thickness: float = 0.45,
    pier_spacing_m: float = 3.2,
    stone_slot: str = "SLOT_STONE_PLINTH",
    coping_slot: str = "SLOT_ROOF_TILE",
    collection: Any | None = None,
) -> Any:
    """Build a continuous stone retaining wall with buttress piers anchored below slope height."""
    import bmesh
    import bpy

    if len(polyline_xy) < 2:
        raise ValueError("`polyline_xy` must contain at least 2 points.")

    fn = height_fn if height_fn is not None else (lambda _x, _y: 0.0)
    target_col = collection or bpy.context.scene.collection
    bm = bmesh.new()

    for idx in range(len(polyline_xy) - 1):
        x0, y0 = float(polyline_xy[idx][0]), float(polyline_xy[idx][1])
        x1, y1 = float(polyline_xy[idx + 1][0]), float(polyline_xy[idx + 1][1])
        dx, dy = x1 - x0, y1 - y0
        seg_len = math.hypot(dx, dy)
        if seg_len < 0.25:
            continue
        yaw = math.degrees(math.atan2(dy, dx))
        cx, cy = 0.5 * (x0 + x1), 0.5 * (y0 + y1)

        min_g = min(float(fn(x0, y0)), float(fn(cx, cy)), float(fn(x1, y1)))
        z_bot = min_g - 0.55
        z_top = max(float(wall_top_z), min_g + 1.15)
        wall_h = max(0.8, z_top - z_bot)

        gp.add_box_bottom(
            bm,
            cx,
            cy,
            z_bot,
            seg_len + 0.08,
            float(thickness),
            wall_h,
            bevel=0.01,
            rot_deg=(0.0, 0.0, yaw),
            mat_idx=0,
        )
        gp.add_box_bottom(
            bm,
            cx,
            cy,
            z_top,
            seg_len + 0.14,
            float(thickness) + 0.14,
            0.09,
            bevel=0.012,
            rot_deg=(0.0, 0.0, yaw),
            mat_idx=1,
        )

        # Structural buttress piers along retaining wall
        n_piers = max(2, int(round(seg_len / max(1.2, float(pier_spacing_m)))) + 1)
        for pi in range(n_piers):
            t = pi / float(n_piers - 1)
            px = x0 + dx * t
            py = y0 + dy * t
            gp.add_box_bottom(
                bm,
                px,
                py,
                z_bot,
                0.52,
                float(thickness) + 0.22,
                wall_h + 0.12,
                bevel=0.01,
                rot_deg=(0.0, 0.0, yaw),
                mat_idx=0,
            )

    return gp.build_mesh_object(
        name,
        bm,
        [stone_slot, coping_slot],
        collection=target_col,
        uv_scale=1.0,
        smooth_shading=True,
        add_weighted_normals=True,
        auto_sharp_angle_deg=35.0,
    )


def _build_shrub_template_mesh(
    name: str,
    seed: int,
    bark_slot: str,
    leaf_slot: str,
    target_col: Any,
) -> Any:
    """Build a multi-stem woody shrub template mesh with arched UV leaf sprigs."""
    import bmesh
    import bpy

    rng = random.Random(int(seed))
    bm = bmesh.new()
    tips: list[tuple[float, float, float]] = []

    for si in range(5):
        az = (math.tau * si) / 5.0 + rng.uniform(-0.3, 0.3)
        h = rng.uniform(0.75, 1.25)
        r_out = rng.uniform(0.32, 0.58)
        pts = [
            (0.0, 0.0, 0.0),
            (math.cos(az) * r_out * 0.45, math.sin(az) * r_out * 0.45, h * 0.55),
            (math.cos(az) * r_out, math.sin(az) * r_out, h),
        ]
        gp.add_welded_tube(bm, pts, (0.038, 0.025, 0.014), segments=6, mat_idx=0)
        tips.append(pts[-1])

    for tip in tips:
        for _ in range(5):
            lx = tip[0] + rng.uniform(-0.22, 0.22)
            ly = tip[1] + rng.uniform(-0.22, 0.22)
            lz = tip[2] + rng.uniform(-0.15, 0.18)
            env_details._add_curved_leaf_sprig(
                bm,
                (lx, ly, lz),
                rng.uniform(0.24, 0.36),
                (rng.uniform(-35, 35), rng.uniform(-30, 30), rng.uniform(0, 360)),
                mat_idx=1,
            )

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(f"{name}_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(gp.ensure_slot_material(bark_slot))
    mesh.materials.append(gp.ensure_slot_material(leaf_slot))
    if len(mesh.polygons) > 0:
        mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    del target_col
    return mesh


def _build_rock_template_mesh(name: str, seed: int, rock_slot: str) -> Any:
    """Build an angular sculpted natural boulder template mesh (not a raw box or sphere)."""
    import bmesh
    import bpy

    rng = random.Random(int(seed))
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=2, radius=0.65)
    for v in bm.verts:
        nx, ny, nz = v.co.x, v.co.y, v.co.z
        warp = 1.0 + 0.22 * math.sin(nx * 4.3 + seed) * math.cos(ny * 3.9 - seed)
        v.co.x = nx * warp * rng.uniform(0.95, 1.05)
        v.co.y = ny * warp * 0.85
        v.co.z = max(-0.25, nz * 0.58 * warp + 0.20)
    gp.apply_box_uv(bm, uv_scale=1.0)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new(f"{name}_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(gp.ensure_slot_material(rock_slot))
    if len(mesh.polygons) > 0:
        mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    return mesh


def build_instanced_biome_vegetation(
    name: str,
    scatter_points: Sequence[dict[str, Any]],
    *,
    tree_variants: int = 3,
    shrub_variants: int = 2,
    rock_variants: int = 2,
    bark_slot: str = "SLOT_TREE_BARK",
    leaf_slot: str = "SLOT_FOLIAGE_LEAF",
    rock_slot: str = "SLOT_STONE_PLINTH",
    collection: Any | None = None,
) -> dict[str, Any]:
    """Spawn VRAM-safe shared-mesh trees, shrubs, boulders, and grass tufts onto terrain."""
    import bpy

    target_col = collection or bpy.context.scene.collection
    n_trees = max(1, int(tree_variants))
    n_shrubs = max(1, int(shrub_variants))
    n_rocks = max(1, int(rock_variants))

    tree_meshes: list[Any] = []
    for ti in range(n_trees):
        t_obj = env_details.build_botanical_tree(
            f"_TmpBiomeTree_{ti}",
            seed=200 + ti * 31,
            trunk_height=5.2 + (ti % 2) * 1.4,
            trunk_radius=0.30,
            levels=3,
            leaf_clusters_per_tip=7,
            leaf_card_size=0.68,
            sky_hole_ratio=0.18,
            bark_slot=bark_slot,
            leaf_slot=leaf_slot,
            collection=target_col,
        )
        t_mesh = t_obj.data
        t_mesh.name = f"{name}_TreeTpl_{ti}"
        bpy.data.objects.remove(t_obj, do_unlink=True)
        tree_meshes.append(t_mesh)

    shrub_meshes = [
        _build_shrub_template_mesh(
            f"{name}_ShrubTpl_{si}", 500 + si * 19, bark_slot, leaf_slot, target_col
        )
        for si in range(n_shrubs)
    ]
    rock_meshes = [
        _build_rock_template_mesh(f"{name}_RockTpl_{ri}", 800 + ri * 23, rock_slot)
        for ri in range(n_rocks)
    ]

    created_objs: list[Any] = []
    for idx, sp in enumerate(scatter_points):
        kind = str(sp.get("kind", "shrub"))
        v_idx = int(sp.get("variant_idx", idx))
        if kind in ("canopy_tree", "pine_tree"):
            mesh = tree_meshes[v_idx % len(tree_meshes)]
            z_embed = -0.10
        elif kind == "boulder":
            mesh = rock_meshes[v_idx % len(rock_meshes)]
            z_embed = -0.12
        else:
            mesh = shrub_meshes[v_idx % len(shrub_meshes)]
            z_embed = -0.05

        inst = bpy.data.objects.new(f"{name}_{kind}_{idx:03d}", mesh)
        sc = float(sp.get("scale", 1.0)) * (
            1.25
            if kind in ("canopy_tree", "pine_tree")
            else (0.55 if kind == "grass_tuft" else 1.0)
        )
        z_scale = sc * (1.28 if kind == "pine_tree" else 1.0)
        inst.location = (float(sp["x"]), float(sp["y"]), float(sp["z"]) + z_embed)
        inst.rotation_euler = (0.0, 0.0, math.radians(float(sp.get("yaw_deg", 0.0))))
        inst.scale = (sc, sc, z_scale)
        target_col.objects.link(inst)
        created_objs.append(inst)

    unique_count = len(tree_meshes) + len(shrub_meshes) + len(rock_meshes)
    return {
        "objects": created_objs,
        "unique_meshes": unique_count,
        "instance_count": len(created_objs),
    }
