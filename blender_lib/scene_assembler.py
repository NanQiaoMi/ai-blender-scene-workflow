"""Manifest-driven scene camera matching, Gate 2 blockout, and non-destructive assembly."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

from blender_lib._compat import (
    compute_look_at_rotation_euler,
    ensure_collection,
    ensure_node_tree,
    find_node_by_type,
    get_socket,
    set_render_engine,
)

STANDARD_COLLECTIONS = (
    "01_Architecture",
    "02_Hero",
    "03_Props",
    "04_Foliage",
    "05_Lights_Cam",
    "06_Atmosphere",
)


def resolve_asset_blend_path(scene_dir: Path, asset_id: str) -> Path:
    """Return the canonical standalone `.blend` asset path for `asset_id`."""
    return scene_dir / "assets" / asset_id / "asset.blend"


def _load_manifest_safe(manifest_path: Path, *, validate: bool = True) -> dict[str, Any]:
    """Load manifest and run full schema validation when `jsonschema` is available."""
    try:
        from tools.manifest_tool import load_manifest, validate_manifest

        if validate:
            errors = validate_manifest(manifest_path)
            if errors:
                joined = "\n  - ".join(errors)
                raise ValueError(f"Invalid manifest `{manifest_path}`:\n  - {joined}")
        return load_manifest(manifest_path)
    except ImportError:
        # Fallback for Blender's embedded Python where `jsonschema` is not installed.
        data = json.loads(manifest_path.read_text(encoding="utf-8"))
        if not isinstance(data, dict) or "assets" not in data or "camera" not in data:
            raise ValueError(f"Invalid manifest `{manifest_path}`") from None
        return data


def plan_assembly(manifest_path: Path) -> list[dict[str, Any]]:
    """Validate `manifest_path` and produce pure-Python assembly records."""
    manifest = _load_manifest_safe(manifest_path, validate=True)
    scene_dir = manifest_path.parent
    plan: list[dict[str, Any]] = []
    for asset in manifest["assets"]:
        blend_path = resolve_asset_blend_path(scene_dir, asset["id"])
        tf = asset["transform"]
        rot_deg = tf["rotation_deg"]
        plan.append(
            {
                "id": asset["id"],
                "name": asset["name"],
                "tier": asset["tier"],
                "collection": asset["collection"],
                "source": asset["source"],
                "blend_path": blend_path,
                "blend_exists": blend_path.is_file(),
                "dimensions_m": dict(asset["dimensions_m"]),
                "location_m": tuple(float(v) for v in tf["location_m"]),
                "rotation_rad": tuple(math.radians(float(v)) for v in rot_deg),
                "scale": tuple(float(v) for v in tf["scale"]),
                "materials": list(asset.get("materials", [])),
            }
        )
    return plan


def setup_scene_camera(manifest: dict[str, Any], collection_name: str = "05_Lights_Cam") -> Any:
    """Create or update `MainCamera` and scene resolution from `manifest['camera']`."""
    import bpy

    cam_cfg = manifest["camera"]
    scene = bpy.context.scene
    res_x, res_y = int(cam_cfg["resolution"][0]), int(cam_cfg["resolution"][1])
    scene.render.resolution_x = res_x
    scene.render.resolution_y = res_y

    col = ensure_collection(collection_name)
    cam_obj = bpy.data.objects.get("MainCamera")
    if cam_obj is None:
        cam_data = bpy.data.cameras.new("MainCamera")
        cam_obj = bpy.data.objects.new("MainCamera", cam_data)
        col.objects.link(cam_obj)
    elif cam_obj.name not in col.objects:
        col.objects.link(cam_obj)

    loc = tuple(float(v) for v in cam_cfg["location_m"])
    tgt = tuple(float(v) for v in cam_cfg["target_m"])

    cam_obj.data.type = "PERSP"
    cam_obj.data.lens = float(cam_cfg["lens_mm"])
    cam_obj.location = loc
    cam_obj.rotation_euler = compute_look_at_rotation_euler(loc, tgt)

    if "dof_fstop" in cam_cfg:
        cam_obj.data.dof.use_dof = True
        cam_obj.data.dof.aperture_fstop = float(cam_cfg["dof_fstop"])
        cam_obj.data.dof.focus_distance = math.dist(loc, tgt)

    scene.camera = cam_obj
    return cam_obj


def _clear_scene_objects() -> None:
    import bpy

    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for col in list(bpy.data.collections):
        bpy.data.collections.remove(col)


def _create_bottom_center_box(
    name: str,
    dimensions_m: dict[str, float],
    location_m: tuple[float, float, float],
    rotation_rad: tuple[float, float, float],
    scale: tuple[float, float, float],
    collection: Any,
    material: Any | None = None,
) -> Any:
    import bmesh
    import bpy

    wx = float(dimensions_m["width_x"])
    dy = float(dimensions_m["depth_y"])
    hz = float(dimensions_m["height_z"])

    mesh = bpy.data.meshes.new(f"{name}_mesh")
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= wx
        v.co.y *= dy
        v.co.z = (v.co.z + 0.5) * hz
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    obj.location = location_m
    obj.rotation_euler = rotation_rad
    obj.scale = scale
    if material is not None:
        obj.data.materials.append(material)
    collection.objects.link(obj)
    return obj


def build_blockout(
    manifest_path: Path,
    *,
    clear_existing: bool = True,
    render_path: Path | None = None,
) -> dict[str, Any]:
    """Generate Gate 2 spatial blockout boxes and MainCamera directly from `scene_manifest.json`."""
    import bpy

    items = plan_assembly(manifest_path)
    manifest = _load_manifest_safe(manifest_path, validate=False)

    if clear_existing:
        _clear_scene_objects()

    collections = {name: ensure_collection(name) for name in STANDARD_COLLECTIONS}

    proxy_mat = bpy.data.materials.new("Blockout_Gray")
    nt = ensure_node_tree(proxy_mat)
    bsdf = find_node_by_type(nt, "BSDF_PRINCIPLED")
    if bsdf is not None:
        base_in = get_socket(bsdf.inputs, "Base Color")
        rough_in = get_socket(bsdf.inputs, "Roughness")
        if base_in is not None:
            base_in.default_value = (0.55, 0.55, 0.58, 1.0)
        if rough_in is not None:
            rough_in.default_value = 0.85

    created_proxies: list[str] = []
    for item in items:
        col = collections.get(item["collection"]) or ensure_collection(item["collection"])
        proxy = _create_bottom_center_box(
            f"{item['id']}_BLOCKOUT",
            item["dimensions_m"],
            item["location_m"],
            item["rotation_rad"],
            item["scale"],
            col,
            material=proxy_mat,
        )
        created_proxies.append(proxy.name)

    cam = setup_scene_camera(manifest)

    # Neutral sun for readable Gate 2 shadows
    sun_data = bpy.data.lights.new("Blockout_Sun", type="SUN")
    sun_data.energy = 2.5
    sun_obj = bpy.data.objects.new("Blockout_Sun", sun_data)
    sun_obj.rotation_euler = (math.radians(52.0), 0.0, math.radians(38.0))
    collections["05_Lights_Cam"].objects.link(sun_obj)

    rendered_file: Path | None = None
    if render_path is not None:
        render_path.parent.mkdir(parents=True, exist_ok=True)
        scene = bpy.context.scene
        set_render_engine(scene, "eevee")
        scene.render.image_settings.file_format = "PNG"
        scene.render.filepath = str(render_path)
        bpy.ops.render.render(write_still=True)
        rendered_file = render_path

    return {
        "proxies": created_proxies,
        "camera": cam.name,
        "render_path": rendered_file,
    }


def assemble_scene(
    manifest_path: Path,
    *,
    clear_existing: bool = True,
    link: bool = False,
) -> dict[str, Any]:
    """Import standalone `asset.blend` files into layered collections per manifest transforms."""
    import bpy

    items = plan_assembly(manifest_path)
    manifest = _load_manifest_safe(manifest_path, validate=False)

    if clear_existing:
        _clear_scene_objects()

    collections = {name: ensure_collection(name) for name in STANDARD_COLLECTIONS}
    assembled: list[str] = []
    missing: list[str] = []

    for item in items:
        col = collections.get(item["collection"]) or ensure_collection(item["collection"])
        blend_path: Path = item["blend_path"]
        if not blend_path.is_file():
            proxy = _create_bottom_center_box(
                f"{item['id']}_MISSING_PROXY",
                item["dimensions_m"],
                item["location_m"],
                item["rotation_rad"],
                item["scale"],
                col,
            )
            missing.append(proxy.name)
            continue

        root = bpy.data.objects.new(f"{item['id']}_root", None)
        root.empty_display_type = "PLAIN_AXES"
        root.empty_display_size = 0.25
        root.location = item["location_m"]
        root.rotation_euler = item["rotation_rad"]
        root.scale = item["scale"]
        col.objects.link(root)

        with bpy.data.libraries.load(str(blend_path), link=link) as (data_from, data_to):
            data_to.objects = list(data_from.objects)

        for imported_obj in data_to.objects:
            if imported_obj is None:
                continue
            col.objects.link(imported_obj)
            if imported_obj.parent is None:
                imported_obj.parent = root
        assembled.append(item["id"])

    cam = setup_scene_camera(manifest)
    return {
        "assembled_assets": assembled,
        "missing_assets": missing,
        "camera": cam.name,
    }
