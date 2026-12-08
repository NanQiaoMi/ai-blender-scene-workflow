"""Automated 3D geometry, orientation, collision, and camera-clearance QA gates.

Implements Gate 3 (standalone asset QA) and Gate 4 (assembled scene QA) checks:
- Zero `None` unbound material slots.
- Bottom-center `(0, 0, 0)` origin and real-meter bounding-box verification.
- Minimum polygon complexity guard (blocks lazy un-subdivided cubes) & UV layer check.
- Per-tier / per-material detail budget (box-assembly ratio, raw 90 deg edges, sub-part count,
  masonry relief) via `blender_lib.detail_metrics`.
- Pitched roof outward/upward normal check (catches inverted V-shaped roofs).
- Hard AABB collision detection between props / buildings.
- Camera forward clearance & trapped-inside-solid raycast detection.

All `bpy`/`mathutils` imports are deferred inside functions so pure-Python math helpers remain
unit-testable offline outside Blender.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Mapping, Sequence
from typing import Any

from blender_lib.detail_metrics import compute_mesh_detail_metrics, evaluate_detail_budget
from blender_lib.scene_assembler import find_unbound_material_slots

# ---------------------------------------------------------------------------
# Pure-Python 3D QA helpers (offline unit-testable)
# ---------------------------------------------------------------------------


def is_inst_lib_collection_name(name: str) -> bool:
    """Return True if collection name is an internal `scene_assembler` instance library."""
    return str(name).startswith("_InstLib_")


def aabb_overlap_volume(
    a_min: Sequence[float],
    a_max: Sequence[float],
    b_min: Sequence[float],
    b_max: Sequence[float],
    *,
    margin: float = 0.02,
) -> float:
    """Return intersection volume after shrinking both AABBs inward by `margin`."""
    ox = max(
        0.0, min(a_max[0] - margin, b_max[0] - margin) - max(a_min[0] + margin, b_min[0] + margin)
    )
    oy = max(
        0.0, min(a_max[1] - margin, b_max[1] - margin) - max(a_min[1] + margin, b_min[1] + margin)
    )
    oz = max(
        0.0, min(a_max[2] - margin, b_max[2] - margin) - max(a_min[2] + margin, b_min[2] + margin)
    )
    return float(ox * oy * oz)


def check_bbox_against_manifest(
    bbox_min: Sequence[float],
    bbox_max: Sequence[float],
    expected_dims: dict[str, float],
    *,
    origin_tol_m: float = 0.05,
    dim_tol_ratio: float = 0.18,
) -> list[str]:
    """Validate bottom-center `(0, 0, 0)` origin and expected metric dimensions."""
    errors: list[str] = []
    cx = 0.5 * (float(bbox_min[0]) + float(bbox_max[0]))
    cy = 0.5 * (float(bbox_min[1]) + float(bbox_max[1]))
    min_z = float(bbox_min[2])

    if abs(cx) > origin_tol_m or abs(cy) > origin_tol_m or abs(min_z) > origin_tol_m:
        errors.append(
            f"ORIGIN_OFF_BOTTOM_CENTER: center_xy=({cx:.3f}, {cy:.3f}), min_z={min_z:.3f} "
            f"(expected within ±{origin_tol_m:.3f}m of (0,0,0))"
        )

    actual = {
        "width_x": max(0.0, float(bbox_max[0]) - float(bbox_min[0])),
        "depth_y": max(0.0, float(bbox_max[1]) - float(bbox_min[1])),
        "height_z": max(0.0, float(bbox_max[2]) - float(bbox_min[2])),
    }
    for key in ("width_x", "depth_y", "height_z"):
        exp = float(expected_dims.get(key, 0.0))
        if exp <= 0.0:
            continue
        tol = max(0.03, exp * dim_tol_ratio)
        if abs(actual[key] - exp) > tol:
            errors.append(
                f"DIMENSION_MISMATCH({key}): actual={actual[key]:.3f}m vs "
                f"expected={exp:.3f}m (±{tol:.3f}m)"
            )
    return errors


def check_pitched_roof_normals(
    world_normals_and_centers: Sequence[tuple[Any, ...]],
    *,
    ridge_x: float,
    max_inverted_area_ratio: float = 0.25,
) -> list[str]:
    """Verify dominant top-facing roof slopes tilt outward away from `ridge_x` (blocks V-roofs).

    Accepts `(normal, center)` or area-weighted `(normal, center, area)` items so tiny
    chamfer/bevel faces on architectural trim do not false-positive against primary roof slopes.
    """
    inverted_left = 0
    inverted_right = 0
    valid_slopes = 0
    inverted_weight = 0.0
    valid_weight = 0.0

    for item in world_normals_and_centers:
        nrm, center = item[0], item[1]
        weight = max(1e-6, float(item[2])) if len(item) >= 3 else 1.0
        nx, _, nz = float(nrm[0]), float(nrm[1]), float(nrm[2])
        cx = float(center[0])
        if nz <= 0.15 or not (0.15 < abs(nx) < 0.95):
            continue
        if cx < ridge_x - 0.05:
            if nx > 0.12:
                inverted_left += 1
                inverted_weight += weight
            elif nx < -0.12:
                valid_slopes += 1
                valid_weight += weight
        elif cx > ridge_x + 0.05:
            if nx < -0.12:
                inverted_right += 1
                inverted_weight += weight
            elif nx > 0.12:
                valid_slopes += 1
                valid_weight += weight

    total_weight = inverted_weight + valid_weight
    if total_weight > 0.0 and (inverted_weight / total_weight) > max_inverted_area_ratio:
        return [
            f"INVERTED_V_ROOF: detected {inverted_left} left-side and {inverted_right} right-side "
            f"inward-tilted roof faces around ridge_x={ridge_x:.2f} "
            f"(inverted_weight={inverted_weight:.3f}, valid_weight={valid_weight:.3f}, "
            f"valid_faces={valid_slopes})"
        ]
    return []


def _vec_sub(a: Sequence[float], b: Sequence[float]) -> tuple[float, float, float]:
    return (float(a[0]) - float(b[0]), float(a[1]) - float(b[1]), float(a[2]) - float(b[2]))


def _vec_dot(a: Sequence[float], b: Sequence[float]) -> float:
    return float(a[0]) * float(b[0]) + float(a[1]) * float(b[1]) + float(a[2]) * float(b[2])


def _vec_cross(a: Sequence[float], b: Sequence[float]) -> tuple[float, float, float]:
    return (
        float(a[1]) * float(b[2]) - float(a[2]) * float(b[1]),
        float(a[2]) * float(b[0]) - float(a[0]) * float(b[2]),
        float(a[0]) * float(b[1]) - float(a[1]) * float(b[0]),
    )


def _vec_norm(v: Sequence[float]) -> tuple[float, float, float]:
    length = math.sqrt(float(v[0]) ** 2 + float(v[1]) ** 2 + float(v[2]) ** 2)
    if length <= 1e-8:
        return (0.0, 0.0, 0.0)
    return (float(v[0]) / length, float(v[1]) / length, float(v[2]) / length)


def check_camera_focus_in_frustum(
    cam_loc: Sequence[float],
    cam_target: Sequence[float],
    focus_point: Sequence[float],
    *,
    lens_mm: float = 35.0,
    sensor_width_mm: float = 36.0,
    aspect: float = 16.0 / 9.0,
    safe_margin: float = 0.05,
) -> list[str]:
    """Verify DOF focus point projects inside camera frustum with margin (pre-render DOF gate)."""
    fwd = _vec_norm(_vec_sub(cam_target, cam_loc))
    if _vec_dot(fwd, fwd) <= 1e-6:
        return ["FOCUS_INVALID_CAMERA: camera location equals target location"]

    world_up = (0.0, 0.0, 1.0)
    right = _vec_norm(_vec_cross(fwd, world_up))
    if _vec_dot(right, right) <= 1e-6:
        right = _vec_norm(_vec_cross(fwd, (0.0, 1.0, 0.0)))
    up = _vec_norm(_vec_cross(right, fwd))

    delta = _vec_sub(focus_point, cam_loc)
    x_c = _vec_dot(delta, right)
    y_c = _vec_dot(delta, up)
    z_c = _vec_dot(delta, fwd)

    if z_c <= 0.05:
        return [f"FOCUS_BEHIND_CAMERA: focus depth z_cam={z_c:.3f}m <= 0.05m"]

    tan_hx = (float(sensor_width_mm) * 0.5) / max(float(lens_mm), 1e-3)
    tan_hy = tan_hx / max(float(aspect), 1e-3)
    ndc_x = x_c / (z_c * tan_hx)
    ndc_y = y_c / (z_c * tan_hy)
    limit = max(0.1, 1.0 - float(safe_margin))

    if abs(ndc_x) > limit or abs(ndc_y) > limit:
        return [
            f"FOCUS_OUT_OF_FRUSTUM: ndc=({ndc_x:.2f}, {ndc_y:.2f}) exceeds ±{limit:.2f} "
            f"(z_cam={z_c:.2f}m)"
        ]
    return []


def compute_metric_texel_density_ratio(uv_area: float, world_area: float) -> float:
    """Return `sqrt(uv_area / world_area)`; ideal `1 UV = 1m` equals `1.0`."""
    return float(math.sqrt(max(0.0, float(uv_area)) / max(float(world_area), 1e-8)))


def classify_grounding_clearance(
    min_clearance_m: float,
    *,
    max_float_m: float = 0.005,
    max_sink_m: float = 0.015,
) -> str:
    """Classify prop vertical clearance vs supporting ground (`GROUNDED` / `FLOATING` / `SUNK`)."""
    val = float(min_clearance_m)
    if val > float(max_float_m):
        return "FLOATING"
    if val < -float(max_sink_m):
        return "SUNK"
    return "GROUNDED"


_FACTORY_DEFAULT_NAMES = frozenset({"Cube", "Camera", "Light"})


def find_factory_default_leaks(object_names: Sequence[str]) -> list[str]:
    """Return any factory-startup default names (`Cube`, `Camera`, `Light`) left in an asset."""
    return [str(name) for name in object_names if str(name) in _FACTORY_DEFAULT_NAMES]


# ---------------------------------------------------------------------------
# Blender runtime QA checks (Gate 3 & Gate 4)
# ---------------------------------------------------------------------------


def _world_bbox_with_matrix(
    obj: Any,
    matrix_world: Any,
) -> tuple[tuple[float, float, float], tuple[float, float, float]]:
    from mathutils import Vector

    pts = [matrix_world @ Vector(c) for c in obj.bound_box]
    xs = [p.x for p in pts]
    ys = [p.y for p in pts]
    zs = [p.z for p in pts]
    return (min(xs), min(ys), min(zs)), (max(xs), max(ys), max(zs))


def _world_bbox(obj: Any) -> tuple[tuple[float, float, float], tuple[float, float, float]]:
    return _world_bbox_with_matrix(obj, obj.matrix_world)


def _combined_world_bbox(
    objects: Sequence[Any],
) -> tuple[tuple[float, float, float], tuple[float, float, float]]:
    xs: list[float] = []
    ys: list[float] = []
    zs: list[float] = []
    for obj in objects:
        if getattr(obj, "type", None) != "MESH":
            continue
        bmin, bmax = _world_bbox(obj)
        xs.extend((bmin[0], bmax[0]))
        ys.extend((bmin[1], bmax[1]))
        zs.extend((bmin[2], bmax[2]))
    if not xs:
        return (0.0, 0.0, 0.0), (0.0, 0.0, 0.0)
    return (min(xs), min(ys), min(zs)), (max(xs), max(ys), max(zs))


def _mesh_world_slope_samples_with_matrix(
    obj: Any,
    matrix_world: Any,
) -> list[tuple[tuple[float, float, float], tuple[float, float, float], float]]:
    m3 = matrix_world.to_3x3()
    nmat = m3.inverted_safe().transposed()
    area_scale = max(1e-6, abs(float(m3.determinant())) ** (2.0 / 3.0))
    samples: list[tuple[tuple[float, float, float], tuple[float, float, float], float]] = []
    for poly in obj.data.polygons:
        wn = (nmat @ poly.normal).normalized()
        wc = matrix_world @ poly.center
        samples.append(((wn.x, wn.y, wn.z), (wc.x, wc.y, wc.z), float(poly.area) * area_scale))
    return samples


def _mesh_world_slope_samples(
    obj: Any,
) -> list[tuple[tuple[float, float, float], tuple[float, float, float], float]]:
    return _mesh_world_slope_samples_with_matrix(obj, obj.matrix_world)


def audit_standalone_asset(
    objects: Sequence[Any],
    *,
    expected_dims: dict[str, float] | None = None,
    required_pivots: Sequence[str] = (),
    min_poly_count: int = 12,
    check_roof_ridge_x: float | None = None,
    check_factory_leaks: bool = True,
    detail_budget: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Run Gate 3 standalone asset checks on newly built Blender objects.

    Pass ``detail_budget`` (from `detail_metrics.resolve_detail_budget`) to also enforce the
    per-tier / per-material construction-detail budget; its findings are errors.
    """
    errors: list[str] = []
    warnings: list[str] = []

    if check_factory_leaks:
        try:
            import bpy

            scene_names = [getattr(o, "name", "") for o in bpy.data.objects]
        except ImportError:
            scene_names = [getattr(o, "name", "") for o in objects]
        for leak in find_factory_default_leaks(scene_names):
            errors.append(
                f"FACTORY_DEFAULT_LEAK: leftover factory object `{leak}` found in scene; "
                "call `begin_clean_asset_scene()` before building assets"
            )

    mesh_objs = [o for o in objects if getattr(o, "type", None) == "MESH"]
    if not mesh_objs:
        errors.append("NO_MESH_OBJECTS: asset produced zero mesh objects")
        return {"passed": False, "errors": errors, "warnings": warnings, "metrics": {}}

    poly_count = sum(len(o.data.polygons) for o in mesh_objs if o.data is not None)
    if poly_count < int(min_poly_count):
        errors.append(
            f"LOW_DETAIL_POLY_COUNT: total_polys={poly_count} < min_poly_count={min_poly_count}"
        )

    for obj in mesh_objs:
        if obj.data is not None and len(obj.data.uv_layers) == 0:
            errors.append(f"MISSING_UV_LAYER: mesh `{obj.name}` has zero UV layers")

    for slot_err in find_unbound_material_slots(mesh_objs, check_placeholders=False):
        errors.append(f"UNBOUND_MATERIAL_SLOT: {slot_err}")

    bmin, bmax = _combined_world_bbox(mesh_objs)
    if expected_dims is not None:
        errors.extend(check_bbox_against_manifest(bmin, bmax, expected_dims))

    obj_names = {getattr(o, "name", "") for o in objects}
    for pname in required_pivots:
        if pname not in obj_names and not any(n.startswith(pname) for n in obj_names):
            errors.append(f"MISSING_RIG_PIVOT: `{pname}` not found in asset objects")

    if check_roof_ridge_x is not None:
        all_samples: list[tuple[tuple[float, float, float], tuple[float, float, float]]] = []
        for obj in mesh_objs:
            all_samples.extend(_mesh_world_slope_samples(obj))
        errors.extend(check_pitched_roof_normals(all_samples, ridge_x=float(check_roof_ridge_x)))

    detail: dict[str, Any] | None = None
    if detail_budget is not None:
        detail = audit_asset_detail_budget(objects, detail_budget)
        errors.extend(detail["issues"])

    return {
        "passed": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
        "metrics": {
            "mesh_count": len(mesh_objs),
            "poly_count": poly_count,
            "bbox_min": bmin,
            "bbox_max": bmax,
            "detail": detail["metrics"] if detail else None,
        },
    }


_DISPLACEMENT_MODIFIERS = {"DISPLACE", "NODES", "MULTIRES", "OCEAN"}


def _material_has_displacement(mat: Any) -> bool:
    tree = getattr(mat, "node_tree", None) if getattr(mat, "use_nodes", False) else None
    if tree is None:
        return False
    for node in tree.nodes:
        if node.bl_idname == "ShaderNodeOutputMaterial":
            sock = node.inputs.get("Displacement")
            if sock is not None and sock.is_linked:
                return True
    return False


def collect_detail_mesh_data(objects: Sequence[Any]) -> dict[str, Any]:
    """World-space evaluated geometry of all mesh objects (modifiers applied).

    Returns ``{"verts", "faces", "face_materials", "has_displacement"}`` ready for
    `detail_metrics.compute_mesh_detail_metrics`.
    """
    import bpy

    depsgraph = bpy.context.evaluated_depsgraph_get()
    verts: list[tuple[float, float, float]] = []
    faces: list[tuple[int, ...]] = []
    face_materials: list[str] = []
    has_disp = False
    for obj in objects:
        if getattr(obj, "type", None) != "MESH":
            continue
        if any(m.type in _DISPLACEMENT_MODIFIERS for m in obj.modifiers):
            has_disp = True
        slot_names = [s.material.name if s.material else "" for s in obj.material_slots]
        if any(_material_has_displacement(s.material) for s in obj.material_slots if s.material):
            has_disp = True
        eval_obj = obj.evaluated_get(depsgraph)
        mesh = eval_obj.to_mesh()
        try:
            mw = obj.matrix_world
            base = len(verts)
            verts.extend(tuple(mw @ v.co) for v in mesh.vertices)
            for poly in mesh.polygons:
                faces.append(tuple(base + i for i in poly.vertices))
                mi = poly.material_index
                face_materials.append(slot_names[mi] if mi < len(slot_names) else "")
        finally:
            eval_obj.to_mesh_clear()
    return {
        "verts": verts,
        "faces": faces,
        "face_materials": face_materials,
        "has_displacement": has_disp,
    }


def audit_asset_detail_budget(
    objects: Sequence[Any],
    budget: Mapping[str, Any],
    *,
    label: str = "asset",
) -> dict[str, Any]:
    """Measure construction detail of built Blender objects against a resolved budget."""
    data = collect_detail_mesh_data(objects)
    metrics = compute_mesh_detail_metrics(
        data["verts"],
        data["faces"],
        face_materials=data["face_materials"],
        family_map=budget.get("family_map"),
    )
    issues = evaluate_detail_budget(
        metrics, budget, has_displacement=data["has_displacement"], label=label
    )
    return {
        "passed": not issues,
        "issues": issues,
        "metrics": metrics,
        "has_displacement": data["has_displacement"],
    }


def _root_ancestor(obj: Any) -> str:
    cur = obj
    while getattr(cur, "parent", None) is not None:
        cur = cur.parent
    return str(getattr(cur, "name", getattr(obj, "name", "")))


def _collection_group(obj: Any) -> str:
    for col in getattr(obj, "users_collection", ()) or ():
        cname = str(getattr(col, "name", ""))
        if cname in {"01_Architecture", "02_Hero", "03_Props", "04_Foliage", "07_Horizon"}:
            return cname
    return ""


def audit_metric_uv_density(
    objects: Sequence[Any],
    *,
    uv_name: str = "UVMap",
    min_ratio: float = 0.75,
    max_ratio: float = 1.30,
    ignore_slot_tokens: Sequence[str] = (
        "slot_foliage",
        "slot_leaf",
        "slot_decal",
        "slot_signboard",
        "slot_interior",
        "slot_glass",
        "slot_lantern",
        "slot_blossom",
        "leaf",
        "foliage",
        "decal",
        "signboard",
        "interior",
        "glass",
    ),
) -> dict[str, Any]:
    """Audit `1 UV = 1 meter` texel density ratio across mesh objects using `UVMap`."""
    errors: list[str] = []
    object_ratios: dict[str, float] = {}
    ignore_low = tuple(tok.lower() for tok in ignore_slot_tokens)

    for obj in objects:
        if getattr(obj, "type", None) != "MESH" or getattr(obj, "data", None) is None:
            continue
        mesh = obj.data
        uv_layer = mesh.uv_layers.get(uv_name) or mesh.uv_layers.active
        if uv_layer is None:
            continue

        mat_names = [
            str(getattr(slot.material, "name", "")).lower() if slot.material else ""
            for slot in obj.material_slots
        ]
        world_area_sum = 0.0
        uv_area_sum = 0.0
        m_world = obj.matrix_world

        for poly in mesh.polygons:
            m_name = mat_names[poly.material_index] if poly.material_index < len(mat_names) else ""
            if any(tok in m_name for tok in ignore_low):
                continue
            loop_indices = list(poly.loop_indices)
            if len(loop_indices) < 3:
                continue

            v0 = m_world @ mesh.vertices[mesh.loops[loop_indices[0]].vertex_index].co
            uv0 = uv_layer.data[loop_indices[0]].uv
            for k in range(1, len(loop_indices) - 1):
                v1 = m_world @ mesh.vertices[mesh.loops[loop_indices[k]].vertex_index].co
                v2 = m_world @ mesh.vertices[mesh.loops[loop_indices[k + 1]].vertex_index].co
                world_area_sum += 0.5 * float((v1 - v0).cross(v2 - v0).length)

                uv1 = uv_layer.data[loop_indices[k]].uv
                uv2 = uv_layer.data[loop_indices[k + 1]].uv
                uv_area_sum += 0.5 * abs(
                    (float(uv1[0]) - float(uv0[0])) * (float(uv2[1]) - float(uv0[1]))
                    - (float(uv2[0]) - float(uv0[0])) * (float(uv1[1]) - float(uv0[1]))
                )

        if world_area_sum <= 1e-6:
            continue
        ratio = compute_metric_texel_density_ratio(uv_area_sum, world_area_sum)
        object_ratios[obj.name] = round(ratio, 3)
        if ratio < float(min_ratio) or ratio > float(max_ratio):
            errors.append(
                f"UV_TEXEL_DENSITY_OUT_OF_RANGE: `{obj.name}` ratio={ratio:.3f} "
                f"(expected [{min_ratio:.2f}, {max_ratio:.2f}])"
            )

    return {
        "passed": len(errors) == 0,
        "errors": errors,
        "object_ratios": object_ratios,
    }


def audit_grounding_clearance(
    prop_objects: Sequence[Any],
    ground_objects: Sequence[Any],
    *,
    max_float_m: float = 0.005,
    max_sink_m: float = 0.015,
    sample_bottom_band_m: float = 0.06,
    ray_start_offset_m: float = 0.5,
) -> dict[str, Any]:
    """Raycast lowest vertices of prop meshes down onto ground BVHs to catch float/sink."""
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree

    bvhs: list[BVHTree] = []
    for gobj in ground_objects:
        if getattr(gobj, "type", None) != "MESH" or getattr(gobj, "data", None) is None:
            continue
        gm = gobj.data
        verts_world = [gobj.matrix_world @ v.co for v in gm.vertices]
        tris: list[tuple[int, int, int]] = []
        for poly in gm.polygons:
            vids = list(poly.vertices)
            for k in range(1, len(vids) - 1):
                tris.append((vids[0], vids[k], vids[k + 1]))
        if verts_world and tris:
            bvhs.append(BVHTree.FromPolygons(verts_world, tris))

    errors: list[str] = []
    clearances: dict[str, float] = {}
    if not bvhs:
        return {"passed": True, "errors": errors, "clearances_m": clearances}

    down_dir = Vector((0.0, 0.0, -1.0))
    for prop in prop_objects:
        if getattr(prop, "type", None) != "MESH" or getattr(prop, "data", None) is None:
            continue
        pts_world = [prop.matrix_world @ v.co for v in prop.data.vertices]
        if not pts_world:
            continue
        min_z = min(p.z for p in pts_world)
        band = [p for p in pts_world if p.z <= min_z + float(sample_bottom_band_m)]
        band.sort(key=lambda p: p.z)
        samples = band[:64]

        prop_clearances: list[float] = []
        for pt in samples:
            origin = Vector((pt.x, pt.y, pt.z + float(ray_start_offset_m)))
            best_z: float | None = None
            for bvh in bvhs:
                loc, _, _, _ = bvh.ray_cast(origin, down_dir, float(ray_start_offset_m) + 10.0)
                if loc is not None and (best_z is None or loc.z > best_z):
                    best_z = float(loc.z)
            if best_z is not None:
                prop_clearances.append(float(pt.z) - best_z)

        if not prop_clearances:
            continue
        min_clr = min(prop_clearances)
        clearances[prop.name] = round(min_clr, 4)
        status = classify_grounding_clearance(
            min_clr, max_float_m=max_float_m, max_sink_m=max_sink_m
        )
        if status == "FLOATING":
            errors.append(
                f"PROP_FLOATING: `{prop.name}` min_clearance={min_clr:.4f}m > {max_float_m:.4f}m"
            )
        elif status == "SUNK":
            errors.append(
                f"PROP_SUNK: `{prop.name}` min_clearance={min_clr:.4f}m < -{max_sink_m:.4f}m"
            )

    return {"passed": len(errors) == 0, "errors": errors, "clearances_m": clearances}


def audit_assembled_scene(
    manifest: dict[str, Any] | None = None,
    *,
    collision_margin_m: float = 0.08,
    min_collision_volume_m3: float = 0.05,
    camera_clearance_m: float = 0.35,
    roof_object_prefixes: Sequence[str] = (),
    check_focus_frustum: bool = True,
    check_metric_uv: bool = False,
    ignore_collision_prefixes: Sequence[str] = (
        "site_courtyard",
        "context_",
        "ground",
        "terrain",
        "Fog",
        "Volume",
        "Dust",
        "SmokeGround",
    ),
) -> dict[str, Any]:
    """Run Gate 4 full-scene checks: zero None slots, roof orientation, collisions & cameras."""
    import bpy
    from mathutils import Vector

    bpy.context.view_layer.update()
    errors: list[str] = []
    warnings: list[str] = []

    # 1. Zero None unbound material slots across entire scene
    for slot_err in find_unbound_material_slots(check_placeholders=False):
        errors.append(f"UNBOUND_MATERIAL_SLOT: {slot_err}")

    # Collect evaluated mesh instances via depsgraph (covers Collection Instances,
    # ignores unlinked `_InstLib_*` origin templates, and evaluates true world matrices).
    depsgraph = bpy.context.evaluated_depsgraph_get()
    evaluated_meshes: list[tuple[Any, str, str, str, Any]] = []
    for inst in depsgraph.object_instances:
        inst_obj = getattr(inst, "object", None)
        if inst_obj is None or getattr(inst_obj, "type", None) != "MESH":
            continue
        if getattr(inst_obj, "hide_render", False):
            continue
        is_inst = bool(getattr(inst, "is_instance", False))
        parent_obj = getattr(inst, "parent", None) if is_inst else None
        if not is_inst and any(
            is_inst_lib_collection_name(getattr(c, "name", ""))
            for c in getattr(inst_obj, "users_collection", ()) or ()
        ):
            continue
        if parent_obj is not None:
            if getattr(parent_obj, "hide_render", False):
                continue
            display_name = f"{parent_obj.name}::{inst_obj.name}"
            root_name = _root_ancestor(parent_obj)
            grp_name = _collection_group(parent_obj) or _collection_group(inst_obj)
        else:
            display_name = inst_obj.name
            root_name = _root_ancestor(inst_obj)
            grp_name = _collection_group(inst_obj)
        evaluated_meshes.append(
            (inst_obj, display_name, root_name, grp_name, inst.matrix_world.copy())
        )

    # 2. Pitched roof orientation checks (across evaluated meshes & instances)
    roof_prefixes = list(roof_object_prefixes)
    if manifest is not None:
        for asset in manifest.get("assets", []):
            if asset.get("has_pitched_roof") or "roof" in asset["id"]:
                roof_prefixes.append(asset["id"])

    roof_checked = 0
    for inst_obj, display_name, _, _, mat_world in evaluated_meshes:
        if (
            any(
                display_name.startswith(pref) or inst_obj.name.startswith(pref)
                for pref in roof_prefixes
            )
            or "roof" in display_name.lower()
        ):
            bmin, bmax = _world_bbox_with_matrix(inst_obj, mat_world)
            ridge_x = 0.5 * (bmin[0] + bmax[0])
            roof_errs = check_pitched_roof_normals(
                _mesh_world_slope_samples_with_matrix(inst_obj, mat_world),
                ridge_x=ridge_x,
            )
            for err in roof_errs:
                errors.append(f"{err} [object={display_name}]")
            roof_checked += 1

    # 3. Hard AABB collision check (evaluated props vs props; buildings vs buildings)
    ignore_lower = tuple(p.lower() for p in ignore_collision_prefixes)
    candidates: list[
        tuple[str, str, str, tuple[float, float, float], tuple[float, float, float]]
    ] = []
    for inst_obj, display_name, root_name, grp_name, mat_world in evaluated_meshes:
        name_low = display_name.lower()
        raw_low = inst_obj.name.lower()
        if any(
            name_low.startswith(p) or raw_low.startswith(p) or p in name_low for p in ignore_lower
        ):
            continue
        bmin, bmax = _world_bbox_with_matrix(inst_obj, mat_world)
        candidates.append((display_name, root_name, grp_name, bmin, bmax))

    collision_count = 0
    for i in range(len(candidates)):
        name_a, root_a, grp_a, min_a, max_a = candidates[i]
        for j in range(i + 1, len(candidates)):
            name_b, root_b, grp_b, min_b, max_b = candidates[j]
            if root_a == root_b:
                continue
            # Do not flag interior furniture sitting inside a surrounding building shell
            if (grp_a == "01_Architecture" and grp_b in {"02_Hero", "03_Props"}) or (
                grp_b == "01_Architecture" and grp_a in {"02_Hero", "03_Props"}
            ):
                continue
            vol = aabb_overlap_volume(min_a, max_a, min_b, max_b, margin=collision_margin_m)
            if vol >= min_collision_volume_m3:
                collision_count += 1
                errors.append(
                    f"HARD_COLLISION: `{name_a}` overlaps `{name_b}` "
                    f"(overlap_vol={vol:.3f}m^3 >= {min_collision_volume_m3:.3f}m^3)"
                )

    # 4. Camera forward clearance & trapped-inside-solid-mesh raycast checks
    scene = bpy.context.scene
    cam_checked = 0
    cardinal_dirs = (
        Vector((1.0, 0.0, 0.0)),
        Vector((-1.0, 0.0, 0.0)),
        Vector((0.0, 1.0, 0.0)),
        Vector((0.0, -1.0, 0.0)),
        Vector((0.0, 0.0, 1.0)),
        Vector((0.0, 0.0, -1.0)),
    )
    for obj in bpy.data.objects:
        if getattr(obj, "type", None) != "CAMERA":
            continue
        cam_checked += 1
        cam_loc = obj.matrix_world.translation.copy()
        cam_fwd = (obj.matrix_world.to_quaternion() @ Vector((0.0, 0.0, -1.0))).normalized()

        hit, _, _, _, hit_obj, _ = scene.ray_cast(
            depsgraph, cam_loc, cam_fwd, distance=float(camera_clearance_m)
        )
        if hit and hit_obj is not None:
            hname = hit_obj.name.lower()
            if not any(tok in hname for tok in ("fog", "volume", "dust", "glass")):
                errors.append(
                    f"CAMERA_OBSTRUCTED: `{obj.name}` blocked forward by `{hit_obj.name}` "
                    f"within {camera_clearance_m:.2f}m"
                )
                continue

        # Detect camera trapped inside a closed outward-facing solid block
        backface_hits: dict[str, int] = {}
        for dvec in cardinal_dirs:
            c_hit, _, c_norm, _, c_obj, _ = scene.ray_cast(depsgraph, cam_loc, dvec, distance=25.0)
            if c_hit and c_obj is not None and c_norm.dot(dvec) > 0.15:
                cname_low = c_obj.name.lower()
                if any(tok in cname_low for tok in ("fog", "volume", "dust", "glass")):
                    continue
                backface_hits[c_obj.name] = backface_hits.get(c_obj.name, 0) + 1
        trapped_in = [name for name, cnt in backface_hits.items() if cnt >= 4]
        if trapped_in:
            errors.append(
                f"CAMERA_OBSTRUCTED: `{obj.name}` appears trapped inside solid `{trapped_in[0]}`"
            )

        if check_focus_frustum and getattr(obj.data, "dof", None) is not None:
            dof = obj.data.dof
            focus_obj = getattr(dof, "focus_object", None)
            if getattr(dof, "use_dof", False) and focus_obj is not None:
                aspect = float(scene.render.resolution_x) / max(
                    1.0, float(scene.render.resolution_y)
                )
                f_errs = check_camera_focus_in_frustum(
                    tuple(cam_loc),
                    tuple(cam_loc + cam_fwd * 5.0),
                    tuple(focus_obj.matrix_world.translation),
                    lens_mm=float(obj.data.lens),
                    sensor_width_mm=float(obj.data.sensor_width),
                    aspect=aspect,
                )
                for err in f_errs:
                    errors.append(f"{err} [camera={obj.name}, focus={focus_obj.name}]")

    uv_report: dict[str, Any] | None = None
    if check_metric_uv:
        non_inst_meshes = [
            obj
            for obj in bpy.data.objects
            if getattr(obj, "type", None) == "MESH"
            and not getattr(obj, "hide_render", False)
            and not any(
                is_inst_lib_collection_name(getattr(c, "name", ""))
                for c in getattr(obj, "users_collection", ()) or ()
            )
        ]
        uv_report = audit_metric_uv_density(non_inst_meshes)
        errors.extend(uv_report["errors"])

    return {
        "passed": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
        "metrics": {
            "roofs_checked": roof_checked,
            "collision_pairs": collision_count,
            "cameras_checked": cam_checked,
            "uv_checked": len(uv_report["object_ratios"]) if uv_report is not None else 0,
        },
    }


def check_ground_horizon_coverage(
    camera_loc: Sequence[float],
    camera_target: Sequence[float],
    ground_bbox_min: Sequence[float],
    ground_bbox_max: Sequence[float],
    *,
    lens_mm: float = 40.0,
    sensor_width_mm: float = 36.0,
    aspect: float = 16.0 / 9.0,
    max_ground_dist_m: float = 20.0,
) -> list[str]:
    """Flag floating-slab ground edges visible inside the camera's lower frustum."""
    cx, cy, cz = (float(camera_loc[0]), float(camera_loc[1]), float(camera_loc[2]))
    tx, ty, tz = (float(camera_target[0]), float(camera_target[1]), float(camera_target[2]))
    fx, fy, fz = tx - cx, ty - cy, tz - cz
    flen = math.sqrt(fx * fx + fy * fy + fz * fz)
    if flen < 1e-6:
        return ["CAMERA_INVALID: camera_loc coincides with camera_target"]
    fx, fy, fz = fx / flen, fy / flen, fz / flen

    # Right vector = fwd x world_up (+Z)
    rx, ry, rz = fy * 1.0 - fz * 0.0, fz * 0.0 - fx * 1.0, 0.0
    rlen = math.hypot(rx, ry)
    if rlen < 1e-6:
        rx, ry = 1.0, 0.0
    else:
        rx, ry = rx / rlen, ry / rlen
    # Up vector = right x fwd
    ux = ry * fz - rz * fy
    uy = rz * fx - rx * fz
    uz = rx * fy - ry * fx

    half_w = (0.5 * float(sensor_width_mm)) / max(1.0, float(lens_mm))
    half_h = half_w / max(0.2, float(aspect))
    gx0, gy0 = float(ground_bbox_min[0]), float(ground_bbox_min[1])
    gx1, gy1 = float(ground_bbox_max[0]), float(ground_bbox_max[1])
    gz = float(ground_bbox_max[2])

    issues: list[str] = []
    for ny in (-0.95, -0.65, -0.30):
        for label, nx in (
            ("far-left", -0.95),
            ("left", -0.5),
            ("center", 0.0),
            ("right", 0.5),
            ("far-right", 0.95),
        ):
            dx = fx + rx * (nx * half_w) + ux * (ny * half_h)
            dy = fy + ry * (nx * half_w) + uy * (ny * half_h)
            dz = fz + rz * (nx * half_w) + uz * (ny * half_h)
            if dz >= -0.015:
                continue
            t_hit = (gz - cz) / dz
            if 0.0 < t_hit <= float(max_ground_dist_m):
                hx = cx + dx * t_hit
                hy = cy + dy * t_hit
                if not (gx0 <= hx <= gx1 and gy0 <= hy <= gy1):
                    issues.append(
                        f"GROUND_HORIZON_VOID_EXPOSED: {label}(y={ny:.2f}) ray hits void at "
                        f"({hx:.2f}, {hy:.2f}, {gz:.2f}) beyond ground [{gx0:.1f}..{gx1:.1f}, "
                        f"{gy0:.1f}..{gy1:.1f}]"
                    )
                    return issues
    return issues


def audit_environment_enclosure(
    camera_objects: Sequence[Any],
    ground_objects: Sequence[Any],
    *,
    max_ground_dist_m: float = 20.0,
) -> dict[str, Any]:
    """Audit that every camera's lower frustum stays enclosed by continuous ground geometry."""
    import bpy
    from mathutils import Vector

    meshes = [o for o in ground_objects if getattr(o, "type", None) == "MESH"]
    if not meshes:
        return {"passed": False, "errors": ["GROUND_HORIZON_VOID_EXPOSED: no ground meshes"]}

    g_min, g_max = _combined_world_bbox(meshes)
    scene = bpy.context.scene
    aspect = float(scene.render.resolution_x) / max(1.0, float(scene.render.resolution_y))
    errors: list[str] = []
    checked = 0
    for cam in camera_objects:
        if getattr(cam, "type", None) != "CAMERA":
            continue
        checked += 1
        loc = cam.matrix_world.translation
        fwd = cam.matrix_world.to_quaternion() @ Vector((0.0, 0.0, -1.0))
        tgt = loc + fwd * 5.0
        for err in check_ground_horizon_coverage(
            tuple(loc),
            tuple(tgt),
            g_min,
            g_max,
            lens_mm=float(cam.data.lens),
            sensor_width_mm=float(cam.data.sensor_width),
            aspect=aspect,
            max_ground_dist_m=max_ground_dist_m,
        ):
            errors.append(f"{err} [camera={cam.name}]")

    return {"passed": len(errors) == 0, "errors": errors, "cameras_checked": checked}


# ---------------------------------------------------------------------------
# v7 Anti-Box, 4-Facade Relief, Terrain Grounding & VRAM Instancing QA Gate
# ---------------------------------------------------------------------------


def check_anti_box_structure_complexity(
    name: str,
    bbox_dims_xyz: Sequence[float],
    poly_count: int,
    *,
    min_structure_dim_m: float = 2.0,
    min_height_m: float = 1.5,
    min_polys_per_large_structure: int = 48,
    min_polys_per_surface_m2: float = 0.35,
) -> list[str]:
    """Block low-poly lazy cubes/boxes disguised as mid-ground or background buildings."""
    wx, dy, hz = float(bbox_dims_xyz[0]), float(bbox_dims_xyz[1]), float(bbox_dims_xyz[2])
    if max(wx, dy) < float(min_structure_dim_m) or hz < float(min_height_m):
        return []

    surface_m2 = max(1.0, 2.0 * (wx * dy + wx * hz + dy * hz))
    density = float(poly_count) / surface_m2
    if int(poly_count) < int(min_polys_per_large_structure) or density < float(
        min_polys_per_surface_m2
    ):
        return [
            f"LAZY_BOX_STRUCTURE: {name} dims=({wx:.2f}, {dy:.2f}, {hz:.2f})m has only "
            f"{int(poly_count)} polys ({density:.3f} polys/m^2 < "
            f"{min_polys_per_surface_m2:.2f}; min_polys={min_polys_per_large_structure})"
        ]
    return []


def check_facade_geometric_relief(
    name: str,
    facade_plane_coords: dict[str, Sequence[float]],
    *,
    min_relief_depth_m: float = 0.04,
    min_articulated_sides: int = 3,
) -> list[str]:
    """Verify buildings have real 3D window/eave relief across >= `min_articulated_sides` walls."""
    sides = ("+X", "-X", "+Y", "-Y")
    articulated: list[str] = []
    flat_sides: list[str] = []

    for side in sides:
        vals = [float(v) for v in facade_plane_coords.get(side, ())]
        if len(vals) >= 4 and (max(vals) - min(vals)) >= float(min_relief_depth_m):
            articulated.append(side)
        else:
            flat_sides.append(side)

    if len(articulated) < int(min_articulated_sides):
        return [
            f"BARE_FLAT_FACADE: {name} only has geometric relief >= {min_relief_depth_m:.2f}m "
            f"on {len(articulated)}/4 facades ({articulated}); bare sides={flat_sides}"
        ]
    return []


def check_terrain_grounding_clearance(
    name: str,
    obj_min_z: float,
    corner_ground_zs: Sequence[float],
    *,
    max_float_m: float = 0.06,
) -> list[str]:
    """Verify sloped-terrain structures do not float above any footprint corner."""
    if not corner_ground_zs:
        return []
    lowest_ground = min(float(z) for z in corner_ground_zs)
    gap = float(obj_min_z) - lowest_ground
    if gap > float(max_float_m):
        return [
            f"FLOATING_ON_TERRAIN: {name} min_z={float(obj_min_z):.3f}m floats "
            f"{gap:.3f}m above lowest terrain corner {lowest_ground:.3f}m "
            f"(max_float={max_float_m:.3f}m)"
        ]
    return []


def check_vram_instancing_budget(
    unique_mesh_polys: dict[str, int],
    instance_mesh_names: Sequence[str],
    *,
    max_unique_polys: int = 1_200_000,
    min_instancing_ratio: float = 1.25,
    min_instances_for_ratio: int = 12,
) -> list[str]:
    """Enforce 8 GB VRAM unique-polygon ceiling and district/forest shared-mesh instancing."""
    errors: list[str] = []
    total_unique = sum(max(0, int(v)) for v in unique_mesh_polys.values())
    unique_cnt = max(1, len(unique_mesh_polys))
    inst_cnt = len(instance_mesh_names)
    ratio = float(inst_cnt) / float(unique_cnt)

    if total_unique > int(max_unique_polys):
        errors.append(
            f"VRAM_UNIQUE_POLY_BUDGET_EXCEEDED: {total_unique:,} unique polys across "
            f"{len(unique_mesh_polys)} meshes exceeds {int(max_unique_polys):,} limit"
        )
    if inst_cnt >= int(min_instances_for_ratio) and ratio < float(min_instancing_ratio):
        errors.append(
            f"LOW_INSTANCING_RATIO: {inst_cnt} objects use {len(unique_mesh_polys)} unique meshes "
            f"(ratio={ratio:.2f}x < {min_instancing_ratio:.2f}x)"
        )
    return errors


def _extract_local_facade_coords(obj: Any) -> dict[str, list[float]]:
    """Sample outer-shell wall face coordinate spreads on local `+X`, `-X`, `+Y`, `-Y` walls."""
    mesh = getattr(obj, "data", None)
    if mesh is None or len(getattr(mesh, "vertices", ())) == 0:
        return {"+X": [], "-X": [], "+Y": [], "-Y": []}

    xs = [float(v.co.x) for v in mesh.vertices]
    ys = [float(v.co.y) for v in mesh.vertices]
    zs = [float(v.co.z) for v in mesh.vertices]
    lx0, lx1 = min(xs), max(xs)
    ly0, ly1 = min(ys), max(ys)
    lz0, lz1 = min(zs), max(zs)
    span_x = max(1e-4, lx1 - lx0)
    span_y = max(1e-4, ly1 - ly0)
    wall_base_z = max(0.0, lz0) if lz0 < -0.1 else lz0
    wall_span_z = max(1e-4, lz1 - wall_base_z)
    cx_mid = 0.5 * (lx0 + lx1)
    cy_mid = 0.5 * (ly0 + ly1)
    z_lo = wall_base_z + 0.16 * wall_span_z
    z_hi = lz1 - 0.16 * wall_span_z

    sx, sy, _ = obj.matrix_world.to_scale()
    ax_x = abs(float(sx))
    ax_y = abs(float(sy))

    coords: dict[str, list[float]] = {"+X": [], "-X": [], "+Y": [], "-Y": []}
    for poly in mesh.polygons:
        c = poly.center
        if not (z_lo <= c.z <= z_hi):
            continue
        n = poly.normal
        if n.x >= 0.75 and c.x >= cx_mid + 0.15 * span_x:
            coords["+X"].append(float(c.x) * ax_x)
        elif n.x <= -0.75 and c.x <= cx_mid - 0.15 * span_x:
            coords["-X"].append(float(c.x) * ax_x)
        elif n.y >= 0.75 and c.y >= cy_mid + 0.15 * span_y:
            coords["+Y"].append(float(c.y) * ax_y)
        elif n.y <= -0.75 and c.y <= cy_mid - 0.15 * span_y:
            coords["-Y"].append(float(c.y) * ax_y)
    return coords


def audit_large_scene_fidelity(
    building_objects: Sequence[Any],
    *,
    terrain_height_fn: Callable[[float, float], float] | None = None,
    all_scene_objects: Sequence[Any] | None = None,
    min_polys_per_large_structure: int = 48,
    min_polys_per_surface_m2: float = 0.35,
    min_relief_depth_m: float = 0.04,
    min_articulated_sides: int = 3,
    max_float_m: float = 0.06,
    max_unique_polys: int = 1_200_000,
    min_instancing_ratio: float = 1.25,
    min_instances_for_ratio: int = 12,
) -> dict[str, Any]:
    """Run v7 4-rule Anti-Box, 4-Facade Relief, Terrain Grounding & VRAM Instancing QA Gate."""
    import bpy

    if getattr(bpy.context, "view_layer", None) is not None:
        bpy.context.view_layer.update()

    errors: list[str] = []
    audited_buildings = 0

    for obj in building_objects:
        if getattr(obj, "type", None) != "MESH" or getattr(obj, "hide_render", False):
            continue
        audited_buildings += 1
        bmin, bmax = _world_bbox(obj)
        dims = (bmax[0] - bmin[0], bmax[1] - bmin[1], bmax[2] - bmin[2])
        poly_cnt = len(obj.data.polygons)

        errors.extend(
            check_anti_box_structure_complexity(
                obj.name,
                dims,
                poly_cnt,
                min_polys_per_large_structure=min_polys_per_large_structure,
                min_polys_per_surface_m2=min_polys_per_surface_m2,
            )
        )
        facade_coords = _extract_local_facade_coords(obj)
        errors.extend(
            check_facade_geometric_relief(
                obj.name,
                facade_coords,
                min_relief_depth_m=min_relief_depth_m,
                min_articulated_sides=min_articulated_sides,
            )
        )
        if terrain_height_fn is not None:
            sample_pts = (
                (bmin[0], bmin[1]),
                (bmax[0], bmin[1]),
                (bmax[0], bmax[1]),
                (bmin[0], bmax[1]),
                (0.5 * (bmin[0] + bmax[0]), 0.5 * (bmin[1] + bmax[1])),
            )
            ground_zs = [float(terrain_height_fn(px, py)) for px, py in sample_pts]
            errors.extend(
                check_terrain_grounding_clearance(
                    obj.name,
                    bmin[2],
                    ground_zs,
                    max_float_m=max_float_m,
                )
            )

    pool_objs = list(all_scene_objects) if all_scene_objects is not None else list(building_objects)
    unique_mesh_polys: dict[str, int] = {}
    instance_mesh_names: list[str] = []
    for obj in pool_objs:
        if getattr(obj, "type", None) != "MESH" or getattr(obj, "hide_render", False):
            continue
        if any(
            is_inst_lib_collection_name(getattr(c, "name", ""))
            for c in getattr(obj, "users_collection", ()) or ()
        ):
            continue
        mesh = obj.data
        unique_mesh_polys[mesh.name] = len(mesh.polygons)
        instance_mesh_names.append(mesh.name)

    errors.extend(
        check_vram_instancing_budget(
            unique_mesh_polys,
            instance_mesh_names,
            max_unique_polys=max_unique_polys,
            min_instancing_ratio=min_instancing_ratio,
            min_instances_for_ratio=min_instances_for_ratio,
        )
    )

    return {
        "passed": len(errors) == 0,
        "errors": errors,
        "metrics": {
            "buildings_checked": audited_buildings,
            "unique_meshes": len(unique_mesh_polys),
            "unique_polys": sum(unique_mesh_polys.values()),
            "total_instances": len(instance_mesh_names),
        },
    }


# ---------------------------------------------------------------------------
# v8 Crossroad Continuity, Tree/Building Clearance & Material Diversity Guards
# ---------------------------------------------------------------------------


def check_road_corridor_unobstructed(
    road_corridors: Sequence[tuple[float, float, float, float]],
    blocker_rects: Sequence[tuple[str, tuple[float, float, float, float]]],
    *,
    margin_m: float = 0.05,
) -> list[str]:
    """Flag any sidewalk slab or building footprint encroaching onto main road corridors."""
    errors: list[str] = []
    m = float(margin_m)
    for b_name, rect in blocker_rects:
        bx0, bx1, by0, by1 = (float(v) for v in rect)
        for rx0, rx1, ry0, ry1 in road_corridors:
            if (
                bx1 - m > float(rx0)
                and bx0 + m < float(rx1)
                and by1 - m > float(ry0)
                and by0 + m < float(ry1)
            ):
                errors.append(
                    f"ROAD_CORRIDOR_BLOCKED: {b_name} [{bx0:.2f}..{bx1:.2f}, {by0:.2f}..{by1:.2f}] "
                    f"intrudes into road [{float(rx0):.1f}..{float(rx1):.1f}, "
                    f"{float(ry0):.1f}..{float(ry1):.1f}]"
                )
                break
    return errors


def check_vegetation_building_clearance(
    veg_footprints: Sequence[tuple[str, float, float, float]],
    building_rects: Sequence[tuple[str, tuple[float, float, float, float]]],
    *,
    min_clearance_m: float = 0.25,
) -> list[str]:
    """Flag any tree/shrub trunk or canopy intersecting a building XY footprint."""
    errors: list[str] = []
    pad_extra = max(0.0, float(min_clearance_m))
    for v_name, vx, vy, v_rad in veg_footprints:
        pad = max(0.1, float(v_rad)) + pad_extra
        fx, fy = float(vx), float(vy)
        for b_name, rect in building_rects:
            bx0, bx1, by0, by1 = (float(v) for v in rect)
            if (bx0 - pad) < fx < (bx1 + pad) and (by0 - pad) < fy < (by1 + pad):
                errors.append(
                    f"VEGETATION_PIERCING_BUILDING: {v_name} at "
                    f"({fx:.2f}, {fy:.2f}, r={v_rad:.2f}m) intrudes on "
                    f"building {b_name} [{bx0:.1f}..{bx1:.1f}, {by0:.1f}..{by1:.1f}]"
                )
                break
    return errors


def check_district_material_diversity(
    building_primary_materials: Sequence[str],
    *,
    min_unique_materials: int = 3,
    min_buildings: int = 8,
) -> list[str]:
    """Block homogeneous toy-set districts sharing fewer than `min_unique_materials` wall mats."""
    if len(building_primary_materials) < int(min_buildings):
        return []
    distinct = sorted({str(m).strip() for m in building_primary_materials if str(m).strip()})
    if len(distinct) < int(min_unique_materials):
        return [
            f"MONOTONE_DISTRICT_MATERIALS: {len(building_primary_materials)} buildings share only "
            f"{len(distinct)} primary wall materials ({distinct} < min {min_unique_materials})"
        ]
    return []


def audit_v8_urban_integrity(
    building_objects: Sequence[Any],
    vegetation_objects: Sequence[Any],
    sidewalk_objects: Sequence[Any],
    road_corridors: Sequence[tuple[float, float, float, float]],
    *,
    tree_clearance_radius_m: float = 1.1,
    min_unique_wall_materials: int = 3,
) -> dict[str, Any]:
    """Run v8 road-continuity, tree-building anti-clipping & material diversity QA gates."""
    import bpy

    if getattr(bpy.context, "view_layer", None) is not None:
        bpy.context.view_layer.update()

    building_rects: list[tuple[str, tuple[float, float, float, float]]] = []
    wall_mats: list[str] = []
    for obj in building_objects:
        if getattr(obj, "type", None) != "MESH" or getattr(obj, "hide_render", False):
            continue
        bmin, bmax = _world_bbox(obj)
        building_rects.append((obj.name, (bmin[0], bmax[0], bmin[1], bmax[1])))
        if obj.data.materials and obj.data.materials[0] is not None:
            wall_mats.append(obj.data.materials[0].name)

    sidewalk_rects: list[tuple[str, tuple[float, float, float, float]]] = []
    for sw in sidewalk_objects:
        if getattr(sw, "type", None) != "MESH" or getattr(sw, "hide_render", False):
            continue
        # Inspect actual world XY bbox of each top-facing sidewalk polygon
        mw = sw.matrix_world
        nmat = mw.to_3x3().inverted_safe().transposed()
        for idx, poly in enumerate(sw.data.polygons):
            wn = (nmat @ poly.normal).normalized()
            if wn.z < 0.75:
                continue
            pts = [mw @ sw.data.vertices[vi].co for vi in poly.vertices]
            if not pts:
                continue
            xs = [float(p.x) for p in pts]
            ys = [float(p.y) for p in pts]
            sidewalk_rects.append((f"{sw.name}[face_{idx}]", (min(xs), max(xs), min(ys), max(ys))))

    veg_footprints: list[tuple[str, float, float, float]] = []
    for veg in vegetation_objects:
        if getattr(veg, "type", None) != "MESH" or getattr(veg, "hide_render", False):
            continue
        bmin, bmax = _world_bbox(veg)
        cx, cy = 0.5 * (bmin[0] + bmax[0]), 0.5 * (bmin[1] + bmax[1])
        height_z = bmax[2] - bmin[2]
        rad = float(tree_clearance_radius_m) if height_z >= 2.2 else 0.45
        veg_footprints.append((veg.name, cx, cy, rad))

    errors: list[str] = []
    errors.extend(check_road_corridor_unobstructed(road_corridors, sidewalk_rects, margin_m=0.15))
    errors.extend(check_road_corridor_unobstructed(road_corridors, building_rects, margin_m=0.45))
    errors.extend(
        check_vegetation_building_clearance(veg_footprints, building_rects, min_clearance_m=0.25)
    )
    errors.extend(
        check_district_material_diversity(
            wall_mats, min_unique_materials=min_unique_wall_materials, min_buildings=8
        )
    )

    return {
        "passed": len(errors) == 0,
        "errors": errors,
        "metrics": {
            "buildings_checked": len(building_rects),
            "vegetation_checked": len(veg_footprints),
            "unique_wall_materials": sorted(set(wall_mats)),
        },
    }


# ---------------------------------------------------------------------------
# v9 Non-Hero Architectural Richness & Window/Signbox Atlas UV QA Gate
# ---------------------------------------------------------------------------


def check_lod0_architectural_richness(
    name: str,
    poly_count: int,
    material_slot_count: int,
    *,
    min_lod0_polys: int = 450,
    min_material_slots: int = 6,
) -> list[str]:
    """Enforce rich LOD0 multi-material secondary detailing (wainscot, tile ribs, props)."""
    errors: list[str] = []
    if int(poly_count) < int(min_lod0_polys) or int(material_slot_count) < int(min_material_slots):
        errors.append(
            f"UNDERDETAILED_LOD0_BUILDING: {name} has {int(poly_count)} polys across "
            f"{int(material_slot_count)} slots (required >= {int(min_lod0_polys)} polys and "
            f">= {int(min_material_slots)} material slots)"
        )
    return errors


def check_explicit_uv_range(
    name: str,
    uv_coords: Sequence[tuple[float, float]],
    *,
    tol: float = 0.02,
) -> list[str]:
    """Verify explicit [0, 1] atlas UVs were not clobbered by world-scale Box UV."""
    if not uv_coords:
        return []
    t = max(0.0, float(tol))
    us = [float(uv[0]) for uv in uv_coords]
    vs = [float(uv[1]) for uv in uv_coords]
    min_u, max_u = min(us), max(us)
    min_v, max_v = min(vs), max(vs)
    if min_u < -t or max_u > 1.0 + t or min_v < -t or max_v > 1.0 + t:
        return [
            f"CLOBBERED_ATLAS_UV: {name} atlas UVs escaped [0, 1] "
            f"(u=[{min_u:.3f}..{max_u:.3f}], v=[{min_v:.3f}..{max_v:.3f}])"
        ]
    return []


def audit_v9_arch_detail_fidelity(
    lod0_building_objects: Sequence[Any],
    *,
    min_lod0_polys: int = 450,
    min_material_slots: int = 6,
    check_window_sign_uvs: bool = True,
) -> dict[str, Any]:
    """Run v9 architectural detail density, multi-slot & window/signbox [0, 1] UV QA gate."""
    import bpy

    if getattr(bpy.context, "view_layer", None) is not None:
        bpy.context.view_layer.update()

    errors: list[str] = []
    checked = 0
    uv_faces_checked = 0
    poly_counts: list[int] = []

    for obj in lod0_building_objects:
        if getattr(obj, "type", None) != "MESH" or getattr(obj, "hide_render", False):
            continue
        mesh = obj.data
        if mesh is None:
            continue
        checked += 1
        p_cnt = len(mesh.polygons)
        s_cnt = len(mesh.materials)
        poly_counts.append(p_cnt)
        errors.extend(
            check_lod0_architectural_richness(
                obj.name,
                p_cnt,
                s_cnt,
                min_lod0_polys=min_lod0_polys,
                min_material_slots=min_material_slots,
            )
        )
        if check_window_sign_uvs and getattr(mesh, "uv_layers", None) and mesh.uv_layers.active:
            uv_data = mesh.uv_layers.active.data
            atlas_uvs: list[tuple[float, float]] = []
            for poly in mesh.polygons:
                if poly.material_index in (4, 7):
                    uv_faces_checked += 1
                    for li in poly.loop_indices:
                        uv = uv_data[li].uv
                        atlas_uvs.append((float(uv.x), float(uv.y)))
            errors.extend(check_explicit_uv_range(obj.name, atlas_uvs))

    return {
        "passed": len(errors) == 0,
        "errors": errors,
        "metrics": {
            "lod0_buildings_checked": checked,
            "min_poly_count": min(poly_counts) if poly_counts else 0,
            "avg_poly_count": round(sum(poly_counts) / max(1, len(poly_counts)), 1),
            "atlas_uv_faces_checked": uv_faces_checked,
        },
    }


# ---------------------------------------------------------------------------
# v10 Hillside Coverage, Wall Clearance, Rig Hygiene & Signboard Anti-Mirror QA
# ---------------------------------------------------------------------------


def _point_to_seg_dist_xy(
    px: float, py: float, x0: float, y0: float, x1: float, y1: float
) -> float:
    vx, vy = x1 - x0, y1 - y0
    len_sq = vx * vx + vy * vy
    if len_sq <= 1e-8:
        return math.hypot(px - x0, py - y0)
    t = max(0.0, min(1.0, ((px - x0) * vx + (py - y0) * vy) / len_sq))
    return math.hypot(px - (x0 + t * vx), py - (y0 + t * vy))


def check_hillside_vegetation_coverage(
    veg_points_xy: Sequence[tuple[float, float]],
    *,
    fringe_radii: tuple[float, float] = (35.0, 47.0),
    north_slope_bounds: tuple[float, float, float, float] = (-55.0, 55.0, 47.0, 76.0),
    min_fringe_count: int = 20,
    min_north_slope_count: int = 35,
) -> list[str]:
    """Catch bald town-edge transition bands and bare mid-slope hillside walls."""
    r0, r1 = float(fringe_radii[0]), float(fringe_radii[1])
    nx0, nx1, ny0, ny1 = (float(v) for v in north_slope_bounds)
    fringe_hits = 0
    slope_hits = 0
    for px, py in veg_points_xy:
        fx, fy = float(px), float(py)
        r = math.hypot(fx, fy)
        if r0 <= r < r1:
            fringe_hits += 1
        if nx0 <= fx <= nx1 and ny0 <= fy <= ny1:
            slope_hits += 1

    errors: list[str] = []
    if fringe_hits < int(min_fringe_count):
        errors.append(
            f"EMPTY_TOWN_FRINGE_RING: only {fringe_hits} vegetation items in "
            f"r=[{r0:.1f}..{r1:.1f}]m (min {int(min_fringe_count)})"
        )
    if slope_hits < int(min_north_slope_count):
        errors.append(
            f"BALD_HILLSIDE_SLOPE: only {slope_hits} vegetation items in north slope "
            f"[{nx0:.0f}..{nx1:.0f}, {ny0:.0f}..{ny1:.0f}] (min {int(min_north_slope_count)})"
        )
    return errors


def check_street_furniture_wall_clearance(
    furniture_items: Sequence[tuple[str, float, float]],
    wall_segments: Sequence[tuple[float, ...]],
    *,
    min_clearance_m: float = 0.35,
) -> list[str]:
    """Flag street furniture placed inside or overlapping courtyard garden walls."""
    min_d = max(0.05, float(min_clearance_m))
    errors: list[str] = []
    for name, fx, fy in furniture_items:
        px, py = float(fx), float(fy)
        for seg in wall_segments:
            if len(seg) < 4:
                continue
            d = _point_to_seg_dist_xy(
                px, py, float(seg[0]), float(seg[1]), float(seg[2]), float(seg[3])
            )
            if d < min_d:
                errors.append(
                    f"FURNITURE_CLIPPING_WALL: {name} at ({px:.2f}, {py:.2f}) is only "
                    f"{d:.2f}m from courtyard wall (< min {min_d:.2f}m)"
                )
                break
    return errors


def check_helper_light_rig_cleanliness(
    helper_specs: Sequence[dict[str, Any]],
) -> list[str]:
    """Block studio black flags or rim area lights leaking shadows/reflections onto streets."""
    errors: list[str] = []
    for spec in helper_specs:
        name = str(spec.get("name", "HelperObj"))
        kind = str(spec.get("kind", "")).lower()
        vis_glossy = bool(spec.get("visible_glossy", False))
        vis_shadow = bool(spec.get("visible_shadow", False))
        is_neg = kind == "negative_fill" or "negativefill" in name.lower()
        is_fill = kind in ("rim_light", "area_fill") or name in {
            "RimFillLight",
            "WindowWarmSpill",
            "DuskRoofCoolRim",
        }
        if is_neg:
            if vis_glossy:
                errors.append(f"STUDIO_RIG_REFLECTION_LEAK: {name} has visible_glossy=True")
            if vis_shadow:
                errors.append(f"NEGATIVE_FILL_SHADOW_LEAK: {name} has visible_shadow=True")
        elif is_fill and vis_glossy:
            errors.append(f"STUDIO_RIG_REFLECTION_LEAK: {name} has visible_glossy=True")
    return errors


def check_signboard_uv_orientation(
    face_samples: Sequence[dict[str, Any]],
) -> list[str]:
    """Verify vertical signboard faces map U left-to-right when viewed from outside."""
    errors: list[str] = []
    for sample in face_samples:
        name = str(sample.get("name", "Signboard"))
        nx, ny = (float(v) for v in sample["normal_xy"])
        tx, ty = (float(v) for v in sample["u_tangent_xy"])
        if math.hypot(nx, ny) < 1e-5 or math.hypot(tx, ty) < 1e-5:
            continue
        det = nx * ty - ny * tx
        if det <= 0.0:
            errors.append(
                f"MIRRORED_SIGNBOARD_UV: {name} face normal=({nx:.2f}, {ny:.2f}) has "
                f"flipped U-tangent=({tx:.2f}, {ty:.2f}) (det={det:.3f})"
            )
    return errors


def audit_v10_environment_craft(
    vegetation_objects: Sequence[Any],
    furniture_objects: Sequence[Any],
    wall_segments: Sequence[tuple[float, ...]],
    signboard_building_objects: Sequence[Any],
    *,
    scene_objects: Sequence[Any] | None = None,
    fringe_radii: tuple[float, float] = (35.0, 47.0),
    north_slope_bounds: tuple[float, float, float, float] = (-55.0, 55.0, 47.0, 76.0),
    min_fringe_count: int = 20,
    min_north_slope_count: int = 35,
    min_wall_clearance_m: float = 0.35,
) -> dict[str, Any]:
    """Run v10 hillside biome, wall clearance, studio rig hygiene & signboard UV QA gate."""
    import bpy

    if getattr(bpy.context, "view_layer", None) is not None:
        bpy.context.view_layer.update()

    veg_xy = [
        (float(o.location.x), float(o.location.y))
        for o in vegetation_objects
        if getattr(o, "type", None) == "MESH" and not getattr(o, "hide_render", False)
    ]
    furn_xy = [
        (o.name, float(o.location.x), float(o.location.y))
        for o in furniture_objects
        if getattr(o, "type", None) == "MESH"
        and not getattr(o, "hide_render", False)
        and "RoadMarkings" not in o.name
        and "storm_drains" not in o.name
    ]

    pool = list(scene_objects) if scene_objects is not None else list(bpy.data.objects)
    helper_specs: list[dict[str, Any]] = []
    for obj in pool:
        oname = str(getattr(obj, "name", ""))
        if "NegativeFill" in oname:
            helper_specs.append(
                {
                    "name": oname,
                    "kind": "negative_fill",
                    "visible_glossy": getattr(obj, "visible_glossy", False),
                    "visible_shadow": getattr(obj, "visible_shadow", False),
                }
            )
        elif oname in {"RimFillLight", "WindowWarmSpill", "DuskRoofCoolRim"}:
            helper_specs.append(
                {
                    "name": oname,
                    "kind": "area_fill",
                    "visible_glossy": getattr(obj, "visible_glossy", False),
                    "visible_shadow": getattr(obj, "visible_shadow", False),
                }
            )

    face_samples: list[dict[str, Any]] = []
    for obj in signboard_building_objects:
        if getattr(obj, "type", None) != "MESH" or obj.data is None:
            continue
        mesh = obj.data
        if not getattr(mesh, "uv_layers", None) or mesh.uv_layers.active is None:
            continue
        uv_data = mesh.uv_layers.active.data
        mw = obj.matrix_world
        nmat = mw.to_3x3().inverted_safe().transposed()
        for poly in mesh.polygons:
            if poly.material_index != 7 or len(poly.loop_indices) < 3:
                continue
            wn = (nmat @ poly.normal).normalized()
            if abs(float(wn.z)) >= 0.7:
                continue
            l_idxs = list(poly.loop_indices)
            best_edge: tuple[float, tuple[float, float]] | None = None
            for idx in range(len(l_idxs)):
                la = l_idxs[idx]
                lb = l_idxs[(idx + 1) % len(l_idxs)]
                uva = uv_data[la].uv
                uvb = uv_data[lb].uv
                du = float(uvb.x) - float(uva.x)
                dv = float(uvb.y) - float(uva.y)
                if abs(du) > 1e-4 and abs(dv) < 0.35 * abs(du):
                    pa = mw @ mesh.vertices[mesh.loops[la].vertex_index].co
                    pb = mw @ mesh.vertices[mesh.loops[lb].vertex_index].co
                    sign = 1.0 if du > 0.0 else -1.0
                    tx, ty = sign * float(pb.x - pa.x), sign * float(pb.y - pa.y)
                    if best_edge is None or abs(du) > best_edge[0]:
                        best_edge = (abs(du), (tx, ty))
            if best_edge is not None:
                face_samples.append(
                    {
                        "name": obj.name,
                        "normal_xy": (float(wn.x), float(wn.y)),
                        "u_tangent_xy": best_edge[1],
                    }
                )

    errors: list[str] = []
    errors.extend(
        check_hillside_vegetation_coverage(
            veg_xy,
            fringe_radii=fringe_radii,
            north_slope_bounds=north_slope_bounds,
            min_fringe_count=min_fringe_count,
            min_north_slope_count=min_north_slope_count,
        )
    )
    errors.extend(
        check_street_furniture_wall_clearance(
            furn_xy, wall_segments, min_clearance_m=min_wall_clearance_m
        )
    )
    errors.extend(check_helper_light_rig_cleanliness(helper_specs))
    errors.extend(check_signboard_uv_orientation(face_samples))

    return {
        "passed": len(errors) == 0,
        "errors": errors,
        "metrics": {
            "vegetation_checked": len(veg_xy),
            "furniture_checked": len(furn_xy),
            "helpers_checked": len(helper_specs),
            "signboard_faces_checked": len(face_samples),
        },
    }
