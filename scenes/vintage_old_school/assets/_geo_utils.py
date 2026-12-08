"""Shared procedural modeling helpers for vintage_old_school standalone assets.

Every asset built with these helpers conforms to `docs/ARCH_GRID.md`:
- Real meters, bottom-center origin at `(0, 0, 0)`, front facing `-Y`.
- Named `SLOT_*` placeholder materials for centralized lookdev rebinding.
- Named `PIVOT_*` empties for animation-ready doors, windows, fans, clocks, curtains.
- Clean cubic UV projection so seamless hand-painted textures tile without stretching.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

from blender_lib._compat import ensure_node_tree, find_node_by_type, get_socket

# Default preview colors for SLOT_* placeholder materials (overridden in Stage 4 Lookdev).
SLOT_PREVIEW_COLORS: dict[str, tuple[float, float, float, float]] = {
    "SLOT_WOOD_FLOOR": (0.46, 0.30, 0.17, 1.0),
    "SLOT_WOOD_DESK": (0.52, 0.34, 0.18, 1.0),
    "SLOT_WALL_PLASTER": (0.86, 0.83, 0.76, 1.0),
    "SLOT_DADO_GREEN": (0.36, 0.49, 0.39, 1.0),
    "SLOT_CHALKBOARD": (0.14, 0.22, 0.18, 1.0),
    "SLOT_METAL_IRON": (0.24, 0.26, 0.28, 1.0),
    "SLOT_GLASS_CLEAR": (0.76, 0.86, 0.90, 1.0),
    "SLOT_FABRIC_CURTAIN": (0.94, 0.90, 0.82, 1.0),
    "SLOT_FOLIAGE_LEAF": (0.30, 0.50, 0.24, 1.0),
    "SLOT_TERRAZZO_FLOOR": (0.70, 0.68, 0.63, 1.0),
    "SLOT_CONCRETE_AGED": (0.60, 0.59, 0.56, 1.0),
    "SLOT_BRICK_RED": (0.56, 0.27, 0.19, 1.0),
    "SLOT_STUCCO_EXTERIOR": (0.82, 0.78, 0.70, 1.0),
    "SLOT_BARK_TREE": (0.34, 0.28, 0.22, 1.0),
}


def reset_empty_scene() -> None:
    """Clear all objects, meshes, materials, collections & cameras in-place."""
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for col in list(bpy.data.collections):
        bpy.data.collections.remove(col)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat)
    for cam in list(bpy.data.cameras):
        bpy.data.cameras.remove(cam)
    for light in list(bpy.data.lights):
        bpy.data.lights.remove(light)


def ensure_slot_material(slot_name: str) -> bpy.types.Material:
    """Get or create a `SLOT_*` placeholder material with sensible preview shading."""
    mat = bpy.data.materials.get(slot_name)
    if mat is not None:
        return mat

    mat = bpy.data.materials.new(slot_name)
    nt = ensure_node_tree(mat)
    bsdf = find_node_by_type(nt, "BSDF_PRINCIPLED")
    if bsdf is not None:
        rgba = SLOT_PREVIEW_COLORS.get(slot_name, (0.62, 0.60, 0.58, 1.0))
        base_in = get_socket(bsdf.inputs, "Base Color")
        rough_in = get_socket(bsdf.inputs, "Roughness")
        if base_in is not None:
            base_in.default_value = rgba
        if rough_in is not None:
            rough_in.default_value = 0.22 if "GLASS" in slot_name else 0.72
        if "GLASS" in slot_name:
            alpha_in = get_socket(bsdf.inputs, "Alpha")
            if alpha_in is not None:
                alpha_in.default_value = 0.24
    return mat


def apply_box_uv(bm: bmesh.types.BMesh, uv_scale: float = 1.0) -> None:
    """Project clean tri-planar box UVs onto all faces of `bm`."""
    bm.normal_update()
    uv_layer = bm.loops.layers.uv.verify()
    s = float(uv_scale)
    for face in bm.faces:
        n = face.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for loop in face.loops:
            co = loop.vert.co
            if az >= ax and az >= ay:
                u, v = co.x * s, co.y * s
            elif ax >= ay:
                u, v = co.y * s, co.z * s
            else:
                u, v = co.x * s, co.z * s
            loop[uv_layer].uv = (u, v)


def _assign_mat_index(faces: Sequence[bmesh.types.BMFace], mat_idx: int) -> None:
    for f in faces:
        f.material_index = mat_idx


def add_box(
    bm: bmesh.types.BMesh,
    center: tuple[float, float, float],
    size: tuple[float, float, float],
    *,
    rot_deg: tuple[float, float, float] = (0.0, 0.0, 0.0),
    bevel: float = 0.0,
    bevel_segments: int = 1,
    mat_idx: int = 0,
) -> list[bmesh.types.BMVert]:
    """Add a box centered at `center` with dimensions `size` and optional edge bevel."""
    sx, sy, sz = size
    mat_scale = Matrix.Diagonal((sx, sy, sz, 1.0))
    mat_rot = Euler(tuple(math.radians(a) for a in rot_deg), "XYZ").to_matrix().to_4x4()
    mat_loc = Matrix.Translation(Vector(center))
    xform = mat_loc @ mat_rot @ mat_scale

    res = bmesh.ops.create_cube(bm, size=1.0, matrix=xform)
    verts: list[bmesh.types.BMVert] = res["verts"]
    vert_set = set(verts)
    faces = [f for f in bm.faces if all(v in vert_set for v in f.verts)]
    _assign_mat_index(faces, mat_idx)

    if bevel > 0.0:
        edges = [e for e in bm.edges if e.verts[0] in vert_set and e.verts[1] in vert_set]
        bev = bmesh.ops.bevel(
            bm,
            geom=edges,
            offset=bevel,
            offset_type="OFFSET",
            segments=bevel_segments,
            profile=0.5,
            affect="EDGES",
            clamp_overlap=True,
        )
        _assign_mat_index(bev.get("faces", []), mat_idx)
        return list(bev.get("verts", verts))
    return verts


def add_box_bottom(
    bm: bmesh.types.BMesh,
    cx: float,
    cy: float,
    z_bottom: float,
    sx: float,
    sy: float,
    sz: float,
    *,
    rot_deg: tuple[float, float, float] = (0.0, 0.0, 0.0),
    bevel: float = 0.0,
    bevel_segments: int = 1,
    mat_idx: int = 0,
) -> list[bmesh.types.BMVert]:
    """Add a box whose bottom face sits at `z_bottom`."""
    return add_box(
        bm,
        (cx, cy, z_bottom + sz * 0.5),
        (sx, sy, sz),
        rot_deg=rot_deg,
        bevel=bevel,
        bevel_segments=bevel_segments,
        mat_idx=mat_idx,
    )


def add_cylinder(
    bm: bmesh.types.BMesh,
    center: tuple[float, float, float],
    radius1: float,
    radius2: float,
    depth: float,
    *,
    segments: int = 16,
    rot_deg: tuple[float, float, float] = (0.0, 0.0, 0.0),
    mat_idx: int = 0,
) -> list[bmesh.types.BMVert]:
    """Add a capped cylinder/cone centered at `center`."""
    mat_rot = Euler(tuple(math.radians(a) for a in rot_deg), "XYZ").to_matrix().to_4x4()
    mat_loc = Matrix.Translation(Vector(center))
    res = bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=segments,
        radius1=radius1,
        radius2=radius2,
        depth=depth,
        matrix=mat_loc @ mat_rot,
    )
    verts: list[bmesh.types.BMVert] = res["verts"]
    vert_set = set(verts)
    faces = [f for f in bm.faces if all(v in vert_set for v in f.verts)]
    _assign_mat_index(faces, mat_idx)
    return verts


def add_sphere(
    bm: bmesh.types.BMesh,
    center: tuple[float, float, float],
    radius: float,
    *,
    u_segments: int = 24,
    v_segments: int = 16,
    mat_idx: int = 0,
) -> list[bmesh.types.BMVert]:
    """Add a UV sphere centered at `center`."""
    res = bmesh.ops.create_uvsphere(
        bm,
        u_segments=u_segments,
        v_segments=v_segments,
        radius=radius,
        matrix=Matrix.Translation(Vector(center)),
    )
    verts: list[bmesh.types.BMVert] = res["verts"]
    vert_set = set(verts)
    faces = [f for f in bm.faces if all(v in vert_set for v in f.verts)]
    _assign_mat_index(faces, mat_idx)
    return verts


def add_lathe(
    bm: bmesh.types.BMesh,
    profile_rz: Sequence[tuple[float, float]],
    *,
    segments: int = 24,
    center: tuple[float, float, float] = (0.0, 0.0, 0.0),
    close_bottom: bool = False,
    close_top: bool = False,
    mat_idx: int = 0,
) -> list[bmesh.types.BMVert]:
    """Revolve a `(radius, z)` profile around Z to build lampshades, mugs, pedestals, rims."""
    cx, cy, cz = center
    rings: list[list[bmesh.types.BMVert]] = []
    all_verts: list[bmesh.types.BMVert] = []
    for r, z in profile_rz:
        ring: list[bmesh.types.BMVert] = []
        for i in range(segments):
            ang = (2.0 * math.pi * i) / segments
            v = bm.verts.new((cx + r * math.cos(ang), cy + r * math.sin(ang), cz + z))
            ring.append(v)
            all_verts.append(v)
        rings.append(ring)

    new_faces: list[bmesh.types.BMFace] = []
    for ri in range(len(rings) - 1):
        r0, r1 = rings[ri], rings[ri + 1]
        for i in range(segments):
            j = (i + 1) % segments
            new_faces.append(bm.faces.new((r0[i], r0[j], r1[j], r1[i])))

    if close_bottom and len(rings[0]) >= 3:
        new_faces.append(bm.faces.new(list(reversed(rings[0]))))
    if close_top and len(rings[-1]) >= 3:
        new_faces.append(bm.faces.new(rings[-1]))

    _assign_mat_index(new_faces, mat_idx)
    return all_verts


def build_mesh_object(
    name: str,
    bm: bmesh.types.BMesh,
    slots: Sequence[str],
    *,
    collection: bpy.types.Collection | None = None,
    uv_scale: float = 1.0,
    smooth_angle_deg: float | None = None,
) -> bpy.types.Object:
    """Convert `bm` into a Blender mesh object with `SLOT_*` materials and clean box UVs."""
    apply_box_uv(bm, uv_scale=uv_scale)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new(f"{name}_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    for slot in slots:
        mesh.materials.append(ensure_slot_material(slot))

    if smooth_angle_deg is not None:
        mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))

    obj = bpy.data.objects.new(name, mesh)
    target_col = collection or bpy.context.scene.collection
    target_col.objects.link(obj)
    return obj


def add_pivot_empty(
    name: str,
    location_m: tuple[float, float, float],
    *,
    parent: bpy.types.Object | None = None,
    collection: bpy.types.Collection | None = None,
    axis_display_size: float = 0.12,
) -> bpy.types.Object:
    """Create a named `PIVOT_*` empty for animation rigging."""
    empty = bpy.data.objects.new(name, None)
    empty.empty_display_type = "ARROWS"
    empty.empty_display_size = axis_display_size
    empty.location = location_m
    target_col = collection or bpy.context.scene.collection
    target_col.objects.link(empty)
    if parent is not None:
        empty.parent = parent
    return empty


def save_asset_blend(out_path: Path) -> Path:
    """Save the current standalone asset `.blend` file."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(out_path), copy=True)
    return out_path


def run_build_and_save(
    asset_id: str,
    builder_fn: Any,
    out_blend: Path,
) -> bpy.types.Object:
    """Reset scene, invoke `builder_fn()`, save `asset.blend`, and return root object.

    After saving, the asset is measured against its manifest detail budget
    (docs/DETAIL_BUDGET.md) and the findings are printed, so a box-assembly regression shows
    up the moment the build script runs instead of at the final Gate 3 audit. Strict by
    default (exit non-zero when the budget is missed, after the save); set
    ``DETAIL_AUDIT_STRICT=0`` to only print the findings.
    """
    reset_empty_scene()
    root_obj = builder_fn()
    save_asset_blend(out_blend)
    report_detail_budget(asset_id)
    return root_obj


MANIFEST_PATH = Path(__file__).resolve().parents[1] / "scene_manifest.json"


def report_detail_budget(asset_id: str, manifest_path: Path = MANIFEST_PATH) -> list[str]:
    """Print the detail-budget verdict for the meshes now in the scene; return the findings."""
    import json

    from blender_lib.asset_qa import audit_asset_detail_budget
    from blender_lib.detail_metrics import detail_audit_strict, resolve_detail_budget

    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        asset = next((a for a in manifest.get("assets", []) if a.get("id") == asset_id), None)
        if asset is None:
            print(f"[detail] {asset_id}: not in manifest, budget not checked")
            return []
        budget = resolve_detail_budget(asset, manifest, scene_dir=manifest_path.parent)
        meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
        result = audit_asset_detail_budget(meshes, budget, label=asset_id)
    except Exception as exc:  # advisory: never lose a saved build to a metrics failure
        print(f"[detail] {asset_id}: audit skipped ({type(exc).__name__}: {exc})")
        return []
    m = result["metrics"]
    print(
        f"[detail] {asset_id} tier={budget.get('tier')} polys={m['polys']} "
        f"parts={m['subparts']} raw_box_area={m['box_area_ratio']:.2f} "
        f"cuboid_share={m['cuboid_part_ratio']:.2f} sharp={m['sharp_edge_ratio']:.2f} "
        f"cuboid_area={m.get('cuboid_area_ratio', 0.0):.2f} "
        f"plain={m.get('plain_area_ratio', 0.0):.2f} "
        f"outline={max((m.get('silhouette') or {'-': 0.0}).values()):.2f} "
        f"-> {'PASS' if result['passed'] else 'FAIL'}"
    )
    for issue in result["issues"]:
        print(f"[detail]   {issue}")
    if result["issues"] and detail_audit_strict():
        raise SystemExit(f"{asset_id}: detail budget not met ({len(result['issues'])} findings)")
    return list(result["issues"])
