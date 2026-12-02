"""8GB-VRAM-safe adaptive micro-displacement, 3D staggered roof tiles, and creeping vines."""

from __future__ import annotations

import math
import random
from collections.abc import Sequence
from typing import Any

from blender_lib.geo_primitives import (
    add_box,
    add_welded_tube,
    build_mesh_object,
    validate_roof_pitch_orientation,
)

VRAM_8GB_DISPLACEMENT_LIMITS: dict[str, float | int] = {
    "max_camera_distance_m": 8.0,
    "min_dicing_rate_px": 1.5,
    "max_subdivisions": 6,
    "offscreen_dicing_scale": 8.0,
}


def validate_vram_displacement_budget(
    camera_dist_m: float,
    *,
    dicing_rate: float = 1.8,
    max_subdivisions: int = 6,
    offscreen_dicing_scale: float = 8.0,
) -> dict[str, Any]:
    """Clamp Adaptive Subdivision parameters strictly within RTX 4060 8GB VRAM limits."""
    safe_dist = max(0.0, float(camera_dist_m))
    max_cam_dist = float(VRAM_8GB_DISPLACEMENT_LIMITS["max_camera_distance_m"])
    min_dice = float(VRAM_8GB_DISPLACEMENT_LIMITS["min_dicing_rate_px"])
    cap_subdiv = int(VRAM_8GB_DISPLACEMENT_LIMITS["max_subdivisions"])

    eff_dice = max(min_dice, float(dicing_rate))
    eff_subdiv = max(1, min(cap_subdiv, int(max_subdivisions)))
    eff_offscreen = max(4.0, float(offscreen_dicing_scale))
    adaptive_allowed = safe_dist <= max_cam_dist

    return {
        "adaptive_allowed": adaptive_allowed,
        "camera_dist_m": safe_dist,
        "dicing_rate_px": eff_dice,
        "max_subdivisions": eff_subdiv,
        "offscreen_dicing_scale": eff_offscreen,
    }


def compute_roof_tile_grid(
    span_x: float,
    length_y: float,
    z_eave: float,
    *,
    pitch_deg: float = 26.0,
    eave_overhang: float = 0.45,
    tile_w: float = 0.22,
    tile_l: float = 0.34,
    seed: int = 42,
    missing_ratio: float = 0.02,
) -> list[dict[str, Any]]:
    """Compute staggered outward-sloping 3D roof tiles across both pitches + ridge cap."""
    pitch = validate_roof_pitch_orientation(pitch_deg)
    ang = math.radians(pitch)
    half_span = span_x * 0.5 + eave_overhang
    slope_len = half_span / math.cos(ang)
    roof_len_y = length_y + 2.0 * eave_overhang

    rng = random.Random(int(seed))
    eff_step_s = max(0.08, tile_l * 0.82)
    eff_step_y = max(0.08, tile_w * 0.92)
    num_rows = max(2, int(slope_len / eff_step_s))
    num_cols = max(2, int(roof_len_y / eff_step_y))

    tiles: list[dict[str, Any]] = []
    for side in (-1, 1):
        for r_idx in range(num_rows):
            s_dist = (r_idx + 0.5) * (slope_len / float(num_rows))
            # `s_dist = 0` starts at outer eave (`x = side*half_span`) and rises to ridge (`0`)
            px = side * (half_span - s_dist * math.cos(ang))
            pz = z_eave + s_dist * math.sin(ang) + 0.035
            row_stagger = (0.5 * eff_step_y) if (r_idx % 2 == 1) else 0.0
            for c_idx in range(num_cols):
                if missing_ratio > 0.0 and r_idx > 0 and rng.random() < missing_ratio:
                    continue
                py = -roof_len_y * 0.5 + (c_idx + 0.5) * (roof_len_y / float(num_cols))
                py += row_stagger * 0.45
                if abs(py) > roof_len_y * 0.52:
                    continue
                micro_rx = rng.uniform(-1.2, 1.2)
                micro_ry = rng.uniform(-2.0, 2.0)  # Never flips outward slope
                micro_rz = rng.uniform(-1.5, 1.5)
                tiles.append(
                    {
                        "center": (px, py, pz + r_idx * 0.004),
                        "size": (tile_l, tile_w, 0.026),
                        "rot_deg": (micro_rx, side * pitch + micro_ry, micro_rz),
                        "is_ridge": False,
                    }
                )

    ridge_z = z_eave + half_span * math.tan(ang) + 0.085
    num_ridge = max(3, int(roof_len_y / max(0.15, tile_w * 1.1)))
    for k in range(num_ridge):
        ry = -roof_len_y * 0.48 + (roof_len_y * 0.96 * k) / max(1, num_ridge - 1)
        tiles.append(
            {
                "center": (0.0, ry, ridge_z),
                "size": (0.24, max(0.18, roof_len_y / num_ridge), 0.075),
                "rot_deg": (0.0, 0.0, rng.uniform(-0.8, 0.8)),
                "is_ridge": True,
            }
        )
    return tiles


def apply_safe_adaptive_displacement(
    obj: Any,
    material: Any | None = None,
    *,
    camera_dist_m: float = 4.0,
    dicing_rate: float = 1.8,
    max_subdivisions: int = 6,
    offscreen_dicing_scale: float = 8.0,
    fallback_levels: int = 2,
) -> dict[str, Any]:
    """Configure 8GB-VRAM-guarded Blender 5.1 Adaptive Subdivision on `obj` and `material`."""
    import bpy

    if getattr(obj, "type", None) != "MESH":
        raise TypeError("`obj` must be a Blender MESH object.")

    budget = validate_vram_displacement_budget(
        camera_dist_m,
        dicing_rate=dicing_rate,
        max_subdivisions=max_subdivisions,
        offscreen_dicing_scale=offscreen_dicing_scale,
    )

    subsurf = next((m for m in obj.modifiers if m.type == "SUBSURF"), None)
    if subsurf is None:
        subsurf = obj.modifiers.new(name="SafeMicroDisplace", type="SUBSURF")
    subsurf.subdivision_type = "CATMULL_CLARK"
    subsurf.levels = min(2, int(fallback_levels))
    subsurf.render_levels = min(3, int(fallback_levels))

    if budget["adaptive_allowed"] and hasattr(subsurf, "use_adaptive_subdivision"):
        subsurf.use_adaptive_subdivision = True
        if hasattr(subsurf, "adaptive_space"):
            subsurf.adaptive_space = "PIXEL"
        if hasattr(subsurf, "adaptive_pixel_size"):
            subsurf.adaptive_pixel_size = float(budget["dicing_rate_px"])

    cycles = getattr(bpy.context.scene, "cycles", None)
    if cycles is not None:
        if hasattr(cycles, "offscreen_dicing_scale"):
            cycles.offscreen_dicing_scale = float(budget["offscreen_dicing_scale"])
        if hasattr(cycles, "max_subdivisions"):
            cycles.max_subdivisions = int(budget["max_subdivisions"])

    if material is not None and hasattr(material, "displacement_method"):
        material.displacement_method = "BOTH"

    return {
        "object": obj.name,
        "adaptive_enabled": bool(getattr(subsurf, "use_adaptive_subdivision", False)),
        **budget,
    }


def build_3d_interlocking_roof_tiles(
    name: str,
    span_x: float,
    length_y: float,
    z_eave: float,
    *,
    pitch_deg: float = 26.0,
    eave_overhang: float = 0.45,
    tile_w: float = 0.22,
    tile_l: float = 0.34,
    seed: int = 42,
    missing_ratio: float = 0.02,
    tile_slot: str = "SLOT_ROOF_TILE",
    collection: Any | None = None,
) -> Any:
    """Build real 3D staggered roof tiles with outward-sloping normals and `1 UV = 1m` UVs."""
    import bmesh

    specs = compute_roof_tile_grid(
        span_x,
        length_y,
        z_eave,
        pitch_deg=pitch_deg,
        eave_overhang=eave_overhang,
        tile_w=tile_w,
        tile_l=tile_l,
        seed=seed,
        missing_ratio=missing_ratio,
    )
    bm = bmesh.new()
    for sp in specs:
        add_box(
            bm,
            sp["center"],
            sp["size"],
            rot_deg=sp["rot_deg"],
            bevel=0.004,
            mat_idx=0,
        )
    return build_mesh_object(
        name,
        bm,
        [tile_slot],
        collection=collection,
        uv_scale=1.0,
        smooth_shading=True,
    )


def build_surface_creeping_vine(
    name: str,
    target_obj: Any,
    start_point: Sequence[float],
    *,
    num_stems: int = 3,
    max_length_m: float = 2.8,
    step_m: float = 0.16,
    seed: int = 42,
    stem_slot: str = "SLOT_BARK_TREE",
    leaf_slot: str = "SLOT_FOLIAGE_LEAF",
    collection: Any | None = None,
) -> Any:
    """Grow procedural climbing stems clinging to `target_obj` via closest-point queries."""
    import bmesh
    import bpy
    from mathutils import Vector

    from blender_lib.geo_primitives import ensure_slot_material

    if getattr(target_obj, "type", None) != "MESH":
        raise TypeError("`target_obj` must be a Blender MESH object.")

    rng = random.Random(int(seed))
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.verify()

    mw = target_obj.matrix_world
    inv_mw = mw.inverted_safe()
    nmat = mw.to_3x3().inverted_safe().transposed()
    steps = max(4, int(max_length_m / max(0.05, step_m)))

    for si in range(max(1, int(num_stems))):
        cur = Vector(
            (
                float(start_point[0]) + rng.uniform(-0.18, 0.18) * si,
                float(start_point[1]),
                float(start_point[2]),
            )
        )
        pts: list[tuple[float, float, float]] = []
        radii: list[float] = []
        stem_normals: list[Vector] = []

        for step_idx in range(steps):
            ok, l_pt, l_nrm, _ = target_obj.closest_point_on_mesh(inv_mw @ cur)
            if ok:
                w_pt = mw @ l_pt
                w_nrm = (nmat @ l_nrm).normalized()
                snapped = w_pt + w_nrm * 0.014
            else:
                w_nrm = Vector((0.0, -1.0, 0.0))
                snapped = cur
            pts.append((float(snapped.x), float(snapped.y), float(snapped.z)))
            stem_normals.append(w_nrm)
            frac = step_idx / float(max(1, steps - 1))
            radii.append(max(0.005, 0.016 * (1.0 - 0.65 * frac)))

            drift = Vector((rng.uniform(-0.07, 0.07), rng.uniform(-0.04, 0.04), step_m))
            cur = snapped + drift

        add_welded_tube(bm, pts, radii, segments=5, cap_ends=True, mat_idx=0)

        # Attach V-folded leaf cards along stem while keeping [0,1] leaf UVs intact
        for idx, (pt, nrm) in enumerate(zip(pts[1:], stem_normals[1:], strict=True)):
            if idx % 2 != 0:
                continue
            center = Vector(pt) + nrm * 0.028
            side_vec = nrm.cross(Vector((0.0, 0.0, 1.0)))
            if side_vec.length < 1e-4:
                side_vec = Vector((1.0, 0.0, 0.0))
            side_vec.normalize()
            up_vec = side_vec.cross(nrm).normalized()

            sz = rng.uniform(0.07, 0.12)
            v0 = bm.verts.new(center - side_vec * sz - up_vec * (sz * 0.5))
            v1 = bm.verts.new(center + side_vec * sz - up_vec * (sz * 0.5))
            v2 = bm.verts.new(center + side_vec * sz + up_vec * (sz * 0.7) + nrm * 0.02)
            v3 = bm.verts.new(center - side_vec * sz + up_vec * (sz * 0.7) + nrm * 0.02)
            face = bm.faces.new((v0, v1, v2, v3))
            face.material_index = 1
            for loop, uv in zip(face.loops, ((0, 0), (1, 0), (1, 1), (0, 1)), strict=True):
                loop[uv_layer].uv = uv

    # Box-UV ONLY stem faces (`material_index == 0`) so [0, 1] leaf card UVs stay intact
    for face in bm.faces:
        if face.material_index == 0:
            n = face.normal
            for loop in face.loops:
                co = loop.vert.co
                if abs(n.z) >= max(abs(n.x), abs(n.y)):
                    loop[uv_layer].uv = (co.x, co.y)
                elif abs(n.x) >= abs(n.y):
                    loop[uv_layer].uv = (co.y, co.z)
                else:
                    loop[uv_layer].uv = (co.x, co.z)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(f"{name}_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    for slot in (stem_slot, leaf_slot):
        mesh.materials.append(ensure_slot_material(slot))
    if len(mesh.polygons) > 0:
        mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    obj = bpy.data.objects.new(name, mesh)
    target_col = collection or bpy.context.scene.collection
    target_col.objects.link(obj)
    return obj
