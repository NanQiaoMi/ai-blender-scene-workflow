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

    # Multi-octave rocky ridge profile breaking up smooth hills with organic crags
    ridge_a = 0.5 + 0.5 * math.sin(fx * wf + ph) * math.cos(fy * wf * 0.85 - ph * 0.5)
    ridge_b = 0.5 + 0.5 * math.sin((fx * 0.65 - fy * 0.76) * wf * 2.1 + ph * 1.3)
    ridge_c = 0.5 + 0.5 * math.sin((fx * 1.18 + fy * 0.92) * wf * 4.4 + ph * 2.1)
    north_bias = _smoothstep01((fy - f_rad * 0.35) / max(12.0, trans * 1.4)) * 0.55
    radial_lift = _smoothstep01((r - f_rad) / max(18.0, trans * 2.2)) * 0.45

    raw_h = float(hill_amp_m) * (
        0.38 * ridge_a + 0.24 * ridge_b + 0.14 * ridge_c + north_bias + radial_lift
    )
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

        # spacing first: it is far cheaper than sampling the terrain height and slope
        too_close = False
        for prev in pts:
            dx = px - prev["x"]
            dy = py - prev["y"]
            if dx * dx + dy * dy < spacing_sq:
                too_close = True
                break
        if too_close:
            continue

        pz = float(fn(px, py))
        if pz < float(min_altitude_m):
            continue

        slope = sample_terrain_slope_deg(px, py, height_fn=fn)
        if slope > float(max_slope_deg):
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


def plan_layered_hillside_biome(
    bounds_xy: tuple[float, float, float, float],
    *,
    height_fn: Callable[[float, float], float] | None = None,
    exclude_rects: Sequence[tuple[float, float, float, float]] = (),
    town_radius_m: float = 35.0,
    hill_start_radius_m: float = 47.0,
    fringe_count: int = 150,
    mid_slope_count: int = 320,
    ridge_count: int = 220,
    max_slope_deg: float = 68.0,
    min_spacing_m: float = 2.0,
    seed: int = 108,
) -> list[dict[str, Any]]:
    """Plan 3-band biome scatter covering flat town-fringe, steep mid-slopes, and upper ridges."""
    bx0, bx1, by0, by1 = (float(v) for v in bounds_xy)
    fn = height_fn if height_fn is not None else sample_terrain_height
    rng = random.Random(int(seed))
    r_town = max(4.0, float(town_radius_m))
    r_hill = max(r_town + 1.0, float(hill_start_radius_m))
    r_mid_outer = r_hill + 32.0
    spacing_sq = max(0.3, float(min_spacing_m)) ** 2
    pts: list[dict[str, Any]] = []

    def _spacing_ok(px: float, py: float, band_min_sq: float) -> bool:
        for prev in pts:
            dx = px - float(prev["x"])
            dy = py - float(prev["y"])
            if dx * dx + dy * dy < band_min_sq:
                return False
        return True

    def _pick_kind_and_scale(band: str, slope: float, pz: float) -> tuple[str, float]:
        roll = rng.random()
        if band == "fringe":
            if roll < 0.30:
                return "canopy_tree", rng.uniform(0.85, 1.25)
            if roll < 0.70:
                return "shrub", rng.uniform(0.80, 1.30)
            if roll < 0.85:
                return "boulder", rng.uniform(0.65, 1.25)
            return "grass_tuft", rng.uniform(0.75, 1.20)
        if band == "mid_slope":
            if slope > 38.0:
                if roll < 0.32:
                    return "boulder", rng.uniform(1.10, 2.10)
                if roll < 0.62:
                    return "pine_tree", rng.uniform(0.95, 1.40)
                if roll < 0.80:
                    return "canopy_tree", rng.uniform(0.90, 1.30)
                return "shrub", rng.uniform(0.90, 1.45)
            if roll < 0.45:
                return "pine_tree", rng.uniform(0.95, 1.42)
            if roll < 0.73:
                return "canopy_tree", rng.uniform(0.90, 1.32)
            if roll < 0.90:
                return "shrub", rng.uniform(0.85, 1.35)
            return "boulder", rng.uniform(0.95, 1.65)
        # Upper ridges: lush conifers & broadleaves
        if pz > 5.0 and roll < 0.58:
            return "pine_tree", rng.uniform(0.95, 1.45)
        if roll < 0.82:
            return "canopy_tree", rng.uniform(0.90, 1.35)
        if roll < 0.94:
            return "shrub", rng.uniform(0.80, 1.30)
        return "boulder", rng.uniform(0.85, 1.60)

    def _add_point(px: float, py: float, band: str, band_min_sq: float) -> bool:
        if not (bx0 <= px <= bx1 and by0 <= py <= by1):
            return False
        if _point_in_any_rect(px, py, exclude_rects):
            return False
        slope = sample_terrain_slope_deg(px, py, height_fn=fn)
        if slope > float(max_slope_deg):
            return False
        if not _spacing_ok(px, py, band_min_sq):
            return False
        pz = float(fn(px, py))
        kind, sc = _pick_kind_and_scale(band, slope, pz)
        pts.append(
            {
                "x": round(px, 3),
                "y": round(py, 3),
                "z": round(pz, 4),
                "slope_deg": slope,
                "kind": kind,
                "band": band,
                "scale": round(sc, 3),
                "yaw_deg": round(rng.uniform(0.0, 360.0), 2),
                "variant_idx": rng.randint(0, 7),
            }
        )
        return True

    # Band 1: Town-edge flat transition ring (`town_radius_m <= r < hill_start_radius_m`)
    fringe_added = 0
    for _ in range(max(120, int(fringe_count) * 16)):
        if fringe_added >= int(fringe_count):
            break
        ang = rng.uniform(0.0, math.tau)
        rad = math.sqrt(rng.uniform(r_town * r_town, r_hill * r_hill))
        if _add_point(rad * math.cos(ang), rad * math.sin(ang), "fringe", spacing_sq):
            fringe_added += 1

    # Band 2: Mid-slope (handles steep 45..60 deg front hillside with trees, shrubs & boulders)
    mid_added = 0
    for _ in range(max(240, int(mid_slope_count) * 16)):
        if mid_added >= int(mid_slope_count):
            break
        ang = rng.uniform(0.0, math.tau)
        rad = math.sqrt(rng.uniform(r_hill * r_hill, r_mid_outer * r_mid_outer))
        if _add_point(rad * math.cos(ang), rad * math.sin(ang), "mid_slope", spacing_sq * 0.90):
            mid_added += 1

    # Band 3: Upper hillside & outer ridge basin (`r >= hill_start_radius_m + 24.0`)
    ridge_added = 0
    r_ridge_min = r_hill + 24.0
    for _ in range(max(240, int(ridge_count) * 16)):
        if ridge_added >= int(ridge_count):
            break
        px = rng.uniform(bx0, bx1)
        py = rng.uniform(by0, by1)
        if math.hypot(px, py) < r_ridge_min:
            continue
        if _add_point(px, py, "ridge", spacing_sq):
            ridge_added += 1

    return pts


def plan_hillside_road_terminus(
    *,
    road_center_x: float = -6.7,
    terminus_y: float = 44.5,
    road_width_m: float = 7.8,
    wall_span_x: float = 32.0,
    stair_width_m: float = 3.2,
    stair_steps: int = 18,
    stair_rise_m: float = 0.22,
    stair_run_m: float = 0.42,
) -> dict[str, Any]:
    """Plan stone staircase, flanking retaining walls, wooden lanterns, and convex mirror."""
    rcx = float(road_center_x)
    ty = float(terminus_y)
    rw = max(3.0, float(road_width_m))
    wx = max(abs(rcx) + 8.0, float(wall_span_x))
    sw = max(1.6, float(stair_width_m))
    n_steps = max(4, int(stair_steps))
    rise = max(0.12, float(stair_rise_m))
    run = max(0.25, float(stair_run_m))
    stair_half = sw * 0.5 + 0.35

    left_retaining_wall = [(-wx, ty), (round(rcx - stair_half, 3), ty)]
    right_retaining_wall = [(round(rcx + stair_half, 3), ty), (wx, ty)]

    steps_spec: list[dict[str, float | int]] = []
    for i in range(n_steps):
        cy = ty + 0.4 + (i + 0.5) * run
        z_bot = 0.05 + i * rise
        z_top = 0.05 + (i + 1) * rise
        steps_spec.append(
            {
                "index": i,
                "cx": round(rcx, 3),
                "cy": round(cy, 3),
                "z_bot": round(z_bot, 4),
                "z_top": round(z_top, 4),
                "width_m": round(sw, 3),
                "run_m": round(run, 3),
            }
        )

    gate_arch = {
        "cx": round(rcx, 3),
        "cy": round(ty + 0.35, 3),
        "z_base": 0.14,
        "width_m": round(sw + 0.8, 3),
        "height_m": 3.95,
    }

    mid_idx = n_steps // 2
    mid_y = ty + 0.4 + (mid_idx + 0.5) * run
    mid_z = 0.05 + mid_idx * rise + 1.45
    lantern_positions_xyz = [
        (round(rcx - stair_half - 0.18, 3), round(ty - 0.15, 3), 2.35),
        (round(rcx + stair_half + 0.18, 3), round(ty - 0.15, 3), 2.35),
        (round(rcx - stair_half - 0.25, 3), round(mid_y, 3), round(mid_z, 3)),
        (round(rcx + stair_half + 0.25, 3), round(mid_y, 3), round(mid_z, 3)),
    ]

    guardrail_segments = [
        (
            round(rcx - rw * 0.5 - 1.2, 3),
            round(ty - 0.65, 3),
            round(rcx - stair_half - 0.3, 3),
            round(ty - 0.45, 3),
        ),
        (
            round(rcx + stair_half + 0.3, 3),
            round(ty - 0.45, 3),
            round(rcx + rw * 0.5 + 1.2, 3),
            round(ty - 0.65, 3),
        ),
    ]

    convex_mirror = {
        "x": round(rcx + stair_half + 0.95, 3),
        "y": round(ty - 0.55, 3),
        "z_base": 0.145,
        "pole_h": 2.95,
        "yaw_deg": -145.0,
    }

    embankment_boulders: list[dict[str, float]] = []
    for idx in range(10):
        side = -1.0 if idx % 2 == 0 else 1.0
        row = idx // 2
        bx = rcx + side * (stair_half + 1.15 + (row % 2) * 0.85)
        by = ty + 1.1 + row * (n_steps * run * 0.18)
        embankment_boulders.append(
            {
                "x": round(bx, 3),
                "y": round(by, 3),
                "scale": round(1.05 + 0.25 * (row % 3), 2),
                "yaw_deg": round((idx * 53.0) % 360.0, 1),
            }
        )

    return {
        "road_center_x": rcx,
        "terminus_y": ty,
        "left_retaining_wall": left_retaining_wall,
        "right_retaining_wall": right_retaining_wall,
        "stair_steps": steps_spec,
        "gate_arch": gate_arch,
        "lantern_positions_xyz": lantern_positions_xyz,
        "guardrail_segments": guardrail_segments,
        "convex_mirror": convex_mirror,
        "embankment_boulders": embankment_boulders,
    }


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


def _finalize_vegetation_mesh(name: str, bm: Any, bark_slot: str, leaf_slot: str) -> Any:
    import bmesh
    import bpy

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(f"{name}_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(gp.ensure_slot_material(bark_slot))
    mesh.materials.append(gp.ensure_slot_material(leaf_slot))
    if len(mesh.polygons) > 0:
        mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    return mesh


def _build_layered_conifer_mesh(name: str, seed: int, bark_slot: str, leaf_slot: str) -> Any:
    """Build a conical Japanese cedar/pine (`sugi`) with 7 overlapping tiers from 20% height up."""
    import bmesh

    rng = random.Random(int(seed))
    bm = bmesh.new()
    h = rng.uniform(6.2, 8.2)
    r_base = rng.uniform(0.24, 0.30)

    # Tapered trunk with slight wind sway + bark UV
    lean_x = rng.uniform(-0.18, 0.18)
    lean_y = rng.uniform(-0.18, 0.18)
    trunk_pts = [
        (0.0, 0.0, 0.0),
        (lean_x * 0.35, lean_y * 0.35, h * 0.35),
        (lean_x * 0.75, lean_y * 0.75, h * 0.70),
        (lean_x, lean_y, h),
    ]
    gp.add_welded_tube(
        bm, trunk_pts, (r_base * 1.2, r_base * 0.75, r_base * 0.42, 0.03), segments=8, mat_idx=0
    )

    tiers = 7
    tier_anchors: list[tuple[tuple[float, float, float], float]] = []
    for ti in range(tiers):
        frac = ti / float(tiers - 1)
        z_t = h * (0.20 + 0.74 * frac)
        cx_t = lean_x * (z_t / h)
        cy_t = lean_y * (z_t / h)
        bough_len = (2.35 - 1.75 * (frac**1.15)) * rng.uniform(0.92, 1.08)
        n_boughs = max(4, int(round(7 - 3 * frac)))
        az_off = rng.uniform(0.0, math.tau)
        for bi in range(n_boughs):
            az = az_off + (math.tau * bi) / float(n_boughs) + rng.uniform(-0.18, 0.18)
            dx, dy = math.cos(az), math.sin(az)
            mid = (cx_t + dx * bough_len * 0.52, cy_t + dy * bough_len * 0.52, z_t - 0.18)
            tip = (cx_t + dx * bough_len, cy_t + dy * bough_len, z_t - 0.34 + 0.10 * frac)
            gp.add_welded_tube(
                bm, [(cx_t, cy_t, z_t), mid, tip], (0.065, 0.042, 0.018), segments=5, mat_idx=0
            )
            tier_anchors.append((mid, 0.72))
            tier_anchors.append((tip, 0.85))
    tier_anchors.append(((lean_x, lean_y, h + 0.15), 0.65))

    # Apply bark box UV before spawning arched [0, 1] leaf sprig cards
    gp.apply_box_uv(bm, uv_scale=1.0)
    for pos, sz_mul in tier_anchors:
        for _ in range(5):
            lx = pos[0] + rng.uniform(-0.46, 0.46) * sz_mul
            ly = pos[1] + rng.uniform(-0.46, 0.46) * sz_mul
            lz = pos[2] + rng.uniform(-0.26, 0.28)
            env_details._add_curved_leaf_sprig(
                bm,
                (lx, ly, lz),
                rng.uniform(0.62, 0.88) * sz_mul,
                (rng.uniform(-28, 32), rng.uniform(-24, 24), rng.uniform(0, 360)),
                mat_idx=1,
            )
    return _finalize_vegetation_mesh(name, bm, bark_slot, leaf_slot)


def _build_lush_broadleaf_mesh(name: str, seed: int, bark_slot: str, leaf_slot: str) -> Any:
    """Build a low-forking broadleaf tree with full layered mid-canopy & outer crown foliage."""
    import bmesh

    rng = random.Random(int(seed))
    bm = bmesh.new()
    h = rng.uniform(5.2, 6.8)
    fork_z = h * 0.28
    lean_x, lean_y = rng.uniform(-0.16, 0.16), rng.uniform(-0.16, 0.16)
    gp.add_welded_tube(
        bm,
        [(0.0, 0.0, 0.0), (lean_x * 0.4, lean_y * 0.4, fork_z * 0.5), (lean_x, lean_y, fork_z)],
        (0.32, 0.24, 0.19),
        segments=9,
        mat_idx=0,
    )

    leaf_anchors: list[tuple[float, float, float]] = []
    n_limbs = 6
    for li in range(n_limbs):
        az = (math.tau * li) / float(n_limbs) + rng.uniform(-0.22, 0.22)
        reach = rng.uniform(1.5, 2.4)
        top_z = fork_z + rng.uniform(h * 0.46, h * 0.76)
        mid = (
            lean_x + math.cos(az) * reach * 0.55,
            lean_y + math.sin(az) * reach * 0.55,
            0.5 * (fork_z + top_z),
        )
        tip = (lean_x + math.cos(az) * reach, lean_y + math.sin(az) * reach, top_z)
        gp.add_welded_tube(
            bm, [(lean_x, lean_y, fork_z), mid, tip], (0.14, 0.085, 0.042), segments=6, mat_idx=0
        )
        leaf_anchors.extend((mid, tip))
        for si in (-1.0, 1.0):
            s_az = az + si * 0.52
            sub_tip = (
                mid[0] + math.cos(s_az) * 1.15,
                mid[1] + math.sin(s_az) * 1.15,
                mid[2] + rng.uniform(0.45, 1.05),
            )
            gp.add_welded_tube(bm, [mid, sub_tip], (0.065, 0.025), segments=5, mat_idx=0)
            leaf_anchors.append(sub_tip)

    gp.apply_box_uv(bm, uv_scale=1.0)
    for pt in leaf_anchors:
        for _ in range(7):
            cx = pt[0] + rng.uniform(-0.62, 0.62)
            cy = pt[1] + rng.uniform(-0.62, 0.62)
            cz = pt[2] + rng.uniform(-0.36, 0.48)
            env_details._add_curved_leaf_sprig(
                bm,
                (cx, cy, cz),
                rng.uniform(0.66, 0.96),
                (rng.uniform(-40, 40), rng.uniform(-34, 34), rng.uniform(0, 360)),
                mat_idx=1,
            )
    return _finalize_vegetation_mesh(name, bm, bark_slot, leaf_slot)


def _build_shrub_template_mesh(
    name: str,
    seed: int,
    bark_slot: str,
    leaf_slot: str,
    target_col: Any,
) -> Any:
    """Build a dense `1.4-2.0m` understory shrub cluster with curved UV leaf sprigs."""
    import bmesh

    rng = random.Random(int(seed))
    bm = bmesh.new()
    tips: list[tuple[float, float, float]] = []

    for si in range(7):
        az = (math.tau * si) / 7.0 + rng.uniform(-0.28, 0.28)
        h = rng.uniform(0.95, 1.55)
        r_out = rng.uniform(0.55, 0.92)
        pts = [
            (0.0, 0.0, 0.0),
            (math.cos(az) * r_out * 0.45, math.sin(az) * r_out * 0.45, h * 0.55),
            (math.cos(az) * r_out, math.sin(az) * r_out, h),
        ]
        gp.add_welded_tube(bm, pts, (0.045, 0.028, 0.016), segments=6, mat_idx=0)
        tips.append(pts[1])
        tips.append(pts[-1])

    gp.apply_box_uv(bm, uv_scale=1.0)
    for tip in tips:
        for _ in range(5):
            lx = tip[0] + rng.uniform(-0.32, 0.32)
            ly = tip[1] + rng.uniform(-0.32, 0.32)
            lz = tip[2] + rng.uniform(-0.18, 0.24)
            env_details._add_curved_leaf_sprig(
                bm,
                (lx, ly, lz),
                rng.uniform(0.36, 0.54),
                (rng.uniform(-38, 38), rng.uniform(-32, 32), rng.uniform(0, 360)),
                mat_idx=1,
            )

    del target_col
    return _finalize_vegetation_mesh(name, bm, bark_slot, leaf_slot)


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

    conifer_meshes = [
        _build_layered_conifer_mesh(f"{name}_ConiferTpl_{ti}", 210 + ti * 37, bark_slot, leaf_slot)
        for ti in range(n_trees)
    ]
    broadleaf_meshes = [
        _build_lush_broadleaf_mesh(f"{name}_BroadleafTpl_{ti}", 310 + ti * 41, bark_slot, leaf_slot)
        for ti in range(n_trees)
    ]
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
        if kind == "pine_tree":
            mesh = conifer_meshes[v_idx % len(conifer_meshes)]
            z_embed = -0.14
        elif kind == "canopy_tree":
            mesh = broadleaf_meshes[v_idx % len(broadleaf_meshes)]
            z_embed = -0.12
        elif kind == "boulder":
            mesh = rock_meshes[v_idx % len(rock_meshes)]
            z_embed = -0.14
        else:
            mesh = shrub_meshes[v_idx % len(shrub_meshes)]
            z_embed = -0.06
        slope_deg = float(sp.get("slope_deg", 0.0))
        if slope_deg > 28.0:
            z_embed -= min(0.45, (slope_deg - 25.0) * 0.012)

        inst = bpy.data.objects.new(f"{name}_{kind}_{idx:03d}", mesh)
        sc = float(sp.get("scale", 1.0)) * (
            1.18
            if kind in ("canopy_tree", "pine_tree")
            else (0.65 if kind == "grass_tuft" else 1.0)
        )
        z_scale = sc * (1.20 if kind == "pine_tree" else 1.0)
        inst.location = (float(sp["x"]), float(sp["y"]), float(sp["z"]) + z_embed)
        inst.rotation_euler = (0.0, 0.0, math.radians(float(sp.get("yaw_deg", 0.0))))
        inst.scale = (sc, sc, z_scale)
        target_col.objects.link(inst)
        created_objs.append(inst)

    unique_count = (
        len(conifer_meshes) + len(broadleaf_meshes) + len(shrub_meshes) + len(rock_meshes)
    )
    return {
        "objects": created_objs,
        "unique_meshes": unique_count,
        "instance_count": len(created_objs),
    }


def build_hillside_road_terminus(
    name: str,
    plan: dict[str, Any],
    *,
    height_fn: Callable[[float, float], float] | None = None,
    slots: dict[str, str] | None = None,
    collection: Any | None = None,
) -> dict[str, Any]:
    """Build articulated hillside road terminus: stone stairs, gate arch, lanterns & mirror."""
    import bmesh
    import bpy

    target_col = collection or bpy.context.scene.collection
    fn = height_fn if height_fn is not None else (lambda _x, _y: 0.0)
    s_map = {
        "stone": "SLOT_STONE_PLINTH",
        "roof": "SLOT_ROOF_TILE",
        "wood": "SLOT_AGED_CEDAR",
        "iron": "SLOT_WROUGHT_IRON",
        "glass": "SLOT_LANTERN_WASHI",
        "accent": "SLOT_AWNING_STRIPE",
    }
    if slots:
        s_map.update(slots)

    created: list[Any] = []
    # 1. Flanking stone retaining walls left & right of stone stairway
    created.append(
        build_terraced_retaining_wall(
            f"{name}_LeftWall",
            plan["left_retaining_wall"],
            height_fn=fn,
            wall_top_z=1.75,
            stone_slot=s_map["stone"],
            coping_slot=s_map["roof"],
            collection=target_col,
        )
    )
    created.append(
        build_terraced_retaining_wall(
            f"{name}_RightWall",
            plan["right_retaining_wall"],
            height_fn=fn,
            wall_top_z=1.75,
            stone_slot=s_map["stone"],
            coping_slot=s_map["roof"],
            collection=target_col,
        )
    )

    # 2. Cut stone steps, stepped stone cheek walls, iron handrails, timber archway & lanterns
    bm = bmesh.new()
    steps = plan["stair_steps"]
    rcx = float(plan["road_center_x"])
    half_sw = float(steps[0]["width_m"]) * 0.5 if steps else 1.6

    prev_top = 0.05
    step_tops: list[float] = []
    for st in steps:
        scx, scy = float(st["cx"]), float(st["cy"])
        z_top = max(float(st["z_top"]), float(fn(scx, scy)) + 0.20, prev_top + 0.18)
        prev_top = z_top
        step_tops.append(z_top)
        z_base = min(float(st["z_bot"]), float(fn(scx, scy)) - 0.35)
        gp.add_box_bottom(
            bm,
            scx,
            scy,
            z_base,
            float(st["width_m"]),
            float(st["run_m"]) + 0.04,
            max(0.25, z_top - z_base),
            bevel=0.008,
            mat_idx=0,
        )
        # Flanking granite cheek curbs & wrought-iron handrail posts every 4 steps
        for side in (-1.0, 1.0):
            kx = scx + side * (half_sw + 0.18)
            gp.add_box_bottom(
                bm,
                kx,
                scy,
                z_base,
                0.34,
                float(st["run_m"]) + 0.06,
                max(0.45, z_top + 0.34 - z_base),
                bevel=0.01,
                mat_idx=0,
            )
            if int(st["index"]) % 4 == 0:
                gp.add_cylinder(
                    bm, (kx, scy, z_top + 0.72), 0.024, 0.024, 0.80, segments=8, mat_idx=3
                )

    if len(steps) >= 2:
        y0, y1 = float(steps[0]["cy"]), float(steps[-1]["cy"])
        z0, z1 = step_tops[0] + 1.08, step_tops[-1] + 1.08
        for side in (-1.0, 1.0):
            kx = rcx + side * (half_sw + 0.18)
            gp.add_welded_tube(bm, [(kx, y0, z0), (kx, y1, z1)], 0.026, segments=8, mat_idx=3)

    # Roofed timber entry archway at the staircase foot
    ga = plan["gate_arch"]
    gx, gy, gz, gw, gh = (
        float(ga["cx"]),
        float(ga["cy"]),
        float(ga["z_base"]),
        float(ga["width_m"]),
        float(ga["height_m"]),
    )
    for side in (-1.0, 1.0):
        px = gx + side * (gw * 0.5)
        gp.add_box_bottom(bm, px, gy, gz - 0.15, 0.24, 0.24, 0.42, bevel=0.01, mat_idx=0)
        gp.add_box_bottom(bm, px, gy, gz + 0.25, 0.18, 0.18, gh - 0.35, bevel=0.008, mat_idx=2)
    # Double tie beams + gabled tiled rooflet over gateway
    gp.add_box_bottom(bm, gx, gy, gz + gh - 0.45, gw + 0.55, 0.22, 0.18, bevel=0.008, mat_idx=2)
    gp.add_box_bottom(bm, gx, gy, gz + gh - 0.15, gw + 0.75, 0.28, 0.16, bevel=0.008, mat_idx=2)
    for slope_side in (-1.0, 1.0):
        gp.add_box(
            bm,
            (gx, gy + slope_side * 0.36, gz + gh + 0.14),
            (gw + 1.05, 0.78, 0.08),
            rot_deg=(-18.0 * slope_side, 0.0, 0.0),
            bevel=0.01,
            mat_idx=1,
        )
    gp.add_box(bm, (gx, gy, gz + gh + 0.28), (gw + 1.12, 0.18, 0.11), bevel=0.01, mat_idx=1)

    # Flanking warm wood/washi lanterns along the staircase
    for idx, (lx, ly, lz) in enumerate(plan["lantern_positions_xyz"]):
        ground_z = max(0.14, float(fn(lx, ly)))
        eff_lz = float(lz)
        if idx >= 2 and step_tops:
            mid_s = step_tops[len(step_tops) // 2]
            eff_lz = max(eff_lz, mid_s + 1.35)
        post_h = max(1.0, eff_lz - ground_z - 0.15)
        gp.add_box_bottom(bm, lx, ly, ground_z - 0.15, 0.22, 0.22, 0.35, bevel=0.008, mat_idx=0)
        gp.add_box_bottom(bm, lx, ly, ground_z + 0.18, 0.11, 0.11, post_h, bevel=0.006, mat_idx=2)
        gp.add_box(bm, (lx, ly, eff_lz), (0.19, 0.19, 0.26), mat_idx=4)
        gp.add_box(bm, (lx, ly, eff_lz + 0.18), (0.32, 0.32, 0.07), bevel=0.008, mat_idx=1)

    # Curved/angled roadside guardrails at the T-junction base
    for gx0, gy0, gx1, gy1 in plan["guardrail_segments"]:
        gdx, gdy = gx1 - gx0, gy1 - gy0
        glen = max(0.3, math.hypot(gdx, gdy))
        gyaw = math.degrees(math.atan2(gdy, gdx))
        n_posts = max(2, int(round(glen / 1.4)) + 1)
        for pi in range(n_posts):
            t = pi / float(n_posts - 1)
            px, py = gx0 + gdx * t, gy0 + gdy * t
            gp.add_cylinder(bm, (px, py, 0.42), 0.032, 0.032, 0.86, segments=8, mat_idx=3)
        for rz in (0.42, 0.76):
            gp.add_box(
                bm,
                (0.5 * (gx0 + gx1), 0.5 * (gy0 + gy1), rz),
                (glen + 0.08, 0.055, 0.09),
                rot_deg=(0.0, 0.0, gyaw),
                bevel=0.006,
                mat_idx=3,
            )

    # Roadside orange-hooded convex traffic mirror at the north T-bend (metallic mirror disc)
    cm = plan["convex_mirror"]
    mx, my, mz, mph = float(cm["x"]), float(cm["y"]), float(cm["z_base"]), float(cm["pole_h"])
    myaw = float(cm["yaw_deg"])
    gp.add_cylinder(bm, (mx, my, mz + mph * 0.5), 0.045, 0.042, mph, segments=10, mat_idx=5)
    m_head_z = mz + mph - 0.12
    ang = math.radians(myaw)
    fx, fy = -math.sin(ang), math.cos(ang)
    gp.add_cylinder(
        bm,
        (mx + fx * 0.08, my + fy * 0.08, m_head_z),
        0.34,
        0.34,
        0.07,
        segments=20,
        rot_deg=(90.0, 0.0, myaw),
        mat_idx=5,
    )
    gp.add_cylinder(
        bm,
        (mx + fx * 0.12, my + fy * 0.12, m_head_z),
        0.29,
        0.27,
        0.03,
        segments=20,
        rot_deg=(90.0, 0.0, myaw),
        mat_idx=3,
    )

    gp.apply_box_uv(bm, uv_scale=1.0)
    terminus_obj = gp.build_mesh_object(
        f"{name}_StairAndGate",
        bm,
        [
            s_map["stone"],
            s_map["roof"],
            s_map["wood"],
            s_map["iron"],
            s_map["glass"],
            s_map["accent"],
        ],
        collection=target_col,
        uv_scale=1.0,
        smooth_shading=True,
        add_weighted_normals=True,
        auto_sharp_angle_deg=35.0,
    )
    created.append(terminus_obj)

    # 3. Flank stairway cheek slopes with mossy granite boulders
    rock_mesh = _build_rock_template_mesh(f"{name}_EmbankmentRock_Mesh", 905, s_map["stone"])
    for idx, rb in enumerate(plan.get("embankment_boulders", [])):
        rx, ry = float(rb["x"]), float(rb["y"])
        r_obj = bpy.data.objects.new(f"{name}_EmbankmentRock_{idx:02d}", rock_mesh)
        r_obj.location = (rx, ry, float(fn(rx, ry)) - 0.18)
        r_obj.rotation_euler = (0.0, 0.0, math.radians(float(rb.get("yaw_deg", 0.0))))
        sc = float(rb.get("scale", 1.1))
        r_obj.scale = (sc, sc, sc * 0.9)
        target_col.objects.link(r_obj)
        created.append(r_obj)

    top_step = (
        steps[-1] if steps else {"cx": rcx, "cy": float(plan["terminus_y"]) + 6.0, "z_top": 3.5}
    )
    return {
        "objects": created,
        "lantern_positions_xyz": list(plan["lantern_positions_xyz"]),
        "stair_top_xyz": (
            float(top_step["cx"]),
            float(top_step["cy"]),
            float(top_step["z_top"]),
        ),
    }
