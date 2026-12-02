"""Normalize external AI-3D meshes into bottom-center meters, `1 UV = 1m` `UVMap`, and `BakeUV`."""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from blender_lib.geo_primitives import apply_box_uv, ensure_slot_material
from blender_lib.hero_projection import ensure_bake_uv_layer


def compute_normalization_transform(
    bbox_min: Sequence[float],
    bbox_max: Sequence[float],
    target_dims: Mapping[str, float],
    *,
    uniform_scale: bool = True,
) -> dict[str, tuple[float, float, float]]:
    """Compute `(scale_xyz, translate_xyz)` aligning bbox bottom-center to `(0, 0, 0)`."""
    min_x, min_y, min_z = float(bbox_min[0]), float(bbox_min[1]), float(bbox_min[2])
    max_x, max_y, max_z = float(bbox_max[0]), float(bbox_max[1]), float(bbox_max[2])

    cur_wx = max(1e-5, max_x - min_x)
    cur_dy = max(1e-5, max_y - min_y)
    cur_hz = max(1e-5, max_z - min_z)

    tgt_wx = max(1e-4, float(target_dims.get("width_x", cur_wx)))
    tgt_dy = max(1e-4, float(target_dims.get("depth_y", cur_dy)))
    tgt_hz = max(1e-4, float(target_dims.get("height_z", cur_hz)))

    if uniform_scale:
        u_scale = max(tgt_wx, tgt_dy, tgt_hz) / max(cur_wx, cur_dy, cur_hz)
        sx = sy = sz = float(u_scale)
    else:
        sx = tgt_wx / cur_wx
        sy = tgt_dy / cur_dy
        sz = tgt_hz / cur_hz

    cx = 0.5 * (min_x + max_x)
    cy = 0.5 * (min_y + max_y)
    return {
        "scale_xyz": (sx, sy, sz),
        "translate_xyz": (-cx * sx, -cy * sy, -min_z * sz),
    }


def normalize_mesh_object(
    obj: Any,
    target_dims: Mapping[str, float],
    *,
    face_forward_deg: float = 0.0,
    uniform_scale: bool = True,
    primary_slot: str = "SLOT_WOOD_DESK",
) -> Any:
    """Normalize an existing Blender MESH into meters, `(0,0,0)` bottom-center, and dual UVs."""
    import bmesh
    from mathutils import Euler, Matrix

    if getattr(obj, "type", None) != "MESH":
        raise TypeError("`obj` must be a Blender MESH object.")

    mesh = obj.data
    bm = bmesh.new()
    bm.from_mesh(mesh)

    if abs(face_forward_deg) > 1e-6:
        rot_m = Euler((0.0, 0.0, math.radians(face_forward_deg)), "XYZ").to_matrix().to_4x4()
        bmesh.ops.transform(bm, matrix=rot_m, verts=bm.verts)

    if len(bm.verts) > 0:
        xs = [v.co.x for v in bm.verts]
        ys = [v.co.y for v in bm.verts]
        zs = [v.co.z for v in bm.verts]
        xf = compute_normalization_transform(
            (min(xs), min(ys), min(zs)),
            (max(xs), max(ys), max(zs)),
            target_dims,
            uniform_scale=uniform_scale,
        )
        sx, sy, sz = xf["scale_xyz"]
        tx, ty, tz = xf["translate_xyz"]
        scale_mat = Matrix.Diagonal((sx, sy, sz, 1.0))
        trans_mat = Matrix.Translation((tx, ty, tz))
        bmesh.ops.transform(bm, matrix=trans_mat @ scale_mat, verts=bm.verts)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    # Remove old UV layers so `UVMap` (1 UV = 1m) is strictly canonical index 0
    while len(bm.loops.layers.uv) > 0:
        bm.loops.layers.uv.remove(bm.loops.layers.uv[0])
    apply_box_uv(bm, uv_scale=1.0)
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()

    obj.location = (0.0, 0.0, 0.0)
    obj.rotation_euler = (0.0, 0.0, 0.0)
    obj.scale = (1.0, 1.0, 1.0)

    if len(mesh.uv_layers) > 0:
        mesh.uv_layers[0].name = "UVMap"
    ensure_bake_uv_layer(obj, uv_name="BakeUV")
    if len(mesh.uv_layers) > 0:
        mesh.uv_layers.active = mesh.uv_layers["UVMap"]
        mesh.uv_layers["UVMap"].active_render = True

    if len(mesh.materials) == 0:
        mesh.materials.append(ensure_slot_material(primary_slot))
    else:
        for idx, mat in enumerate(mesh.materials):
            if mat is None:
                mesh.materials[idx] = ensure_slot_material(primary_slot)
    return obj


def import_and_normalize_mesh(
    mesh_path: Path,
    asset_id: str,
    target_dims: Mapping[str, float],
    *,
    face_forward_deg: float = 0.0,
    uniform_scale: bool = True,
    primary_slot: str = "SLOT_WOOD_DESK",
    collection: Any | None = None,
) -> Any:
    """Import `.glb/.gltf/.obj/.fbx` headlessly and normalize into v4 dual-UV asset standard."""
    import bmesh
    import bpy

    resolved = mesh_path.resolve()
    if not resolved.is_file():
        raise FileNotFoundError(f"3D mesh file not found: {resolved}")

    ext = resolved.suffix.lower()
    before_objs = set(bpy.data.objects)
    if ext in {".glb", ".gltf"}:
        bpy.ops.import_scene.gltf(filepath=str(resolved))
    elif ext == ".obj":
        if hasattr(bpy.ops.wm, "obj_import"):
            bpy.ops.wm.obj_import(filepath=str(resolved))
        else:
            bpy.ops.import_scene.obj(filepath=str(resolved))
    elif ext == ".fbx":
        bpy.ops.import_scene.fbx(filepath=str(resolved))
    else:
        raise ValueError(f"Unsupported mesh extension `{ext}` (expected .glb/.gltf/.obj/.fbx)")

    new_meshes = [o for o in bpy.data.objects if o not in before_objs and o.type == "MESH"]
    other_new = [o for o in bpy.data.objects if o not in before_objs and o.type != "MESH"]
    if not new_meshes:
        raise RuntimeError(f"Imported `{resolved}` produced zero MESH objects.")

    # Merge into a single clean world-baked bmesh and drop raw importer hierarchy empties
    combined_bm = bmesh.new()
    for m_obj in new_meshes:
        tmp_bm = bmesh.new()
        tmp_bm.from_mesh(m_obj.data)
        bmesh.ops.transform(tmp_bm, matrix=m_obj.matrix_world, verts=tmp_bm.verts)
        tmp_mesh = bpy.data.meshes.new("__tmp_merge")
        tmp_bm.to_mesh(tmp_mesh)
        tmp_bm.free()
        combined_bm.from_mesh(tmp_mesh)
        bpy.data.meshes.remove(tmp_mesh)
        bpy.data.objects.remove(m_obj, do_unlink=True)
    for extra in other_new:
        bpy.data.objects.remove(extra, do_unlink=True)

    merged_mesh = bpy.data.meshes.new(f"{asset_id}_Mesh")
    combined_bm.to_mesh(merged_mesh)
    combined_bm.free()
    if len(merged_mesh.polygons) > 0:
        merged_mesh.polygons.foreach_set("use_smooth", [True] * len(merged_mesh.polygons))

    out_obj = bpy.data.objects.new(asset_id, merged_mesh)
    target_col = collection or bpy.context.scene.collection
    target_col.objects.link(out_obj)
    return normalize_mesh_object(
        out_obj,
        target_dims,
        face_forward_deg=face_forward_deg,
        uniform_scale=uniform_scale,
        primary_slot=primary_slot,
    )
