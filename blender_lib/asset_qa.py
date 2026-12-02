"""Automated 3D geometry, orientation, collision, and camera-clearance QA gates.

Implements Gate 3 (standalone asset QA) and Gate 4 (assembled scene QA) checks:
- Zero `None` unbound material slots.
- Bottom-center `(0, 0, 0)` origin and real-meter bounding-box verification.
- Minimum polygon complexity guard (blocks lazy un-subdivided cubes) & UV layer check.
- Pitched roof outward/upward normal check (catches inverted V-shaped roofs).
- Hard AABB collision detection between props / buildings.
- Camera forward clearance & trapped-inside-solid raycast detection.

All `bpy`/`mathutils` imports are deferred inside functions so pure-Python math helpers remain
unit-testable offline outside Blender.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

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
) -> dict[str, Any]:
    """Run Gate 3 standalone asset checks on newly built Blender objects."""
    errors: list[str] = []
    warnings: list[str] = []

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

    return {
        "passed": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
        "metrics": {
            "mesh_count": len(mesh_objs),
            "poly_count": poly_count,
            "bbox_min": bmin,
            "bbox_max": bmax,
        },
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


def audit_assembled_scene(
    manifest: dict[str, Any] | None = None,
    *,
    collision_margin_m: float = 0.08,
    min_collision_volume_m3: float = 0.05,
    camera_clearance_m: float = 0.35,
    roof_object_prefixes: Sequence[str] = (),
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
                backface_hits[c_obj.name] = backface_hits.get(c_obj.name, 0) + 1
        trapped_in = [name for name, cnt in backface_hits.items() if cnt >= 4]
        if trapped_in:
            errors.append(
                f"CAMERA_OBSTRUCTED: `{obj.name}` appears trapped inside solid `{trapped_in[0]}`"
            )

    return {
        "passed": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
        "metrics": {
            "roofs_checked": roof_checked,
            "collision_pairs": collision_count,
            "cameras_checked": cam_checked,
        },
    }
