"""Manifest-driven scene camera matching, Gate 2 blockout, and non-destructive assembly."""

from __future__ import annotations

import importlib.util
import json
import math
import re
from collections.abc import Sequence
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
    "07_Horizon",
)

_BLENDER_DUP_SUFFIX_RE = re.compile(r"\.\d{3,}$")


def normalize_slot_name(name: str) -> str:
    """Strip Blender's `.001`-style duplicate numeric suffix from a material slot name."""
    return _BLENDER_DUP_SUFFIX_RE.sub("", name.strip())


def resolve_asset_blend_path(scene_dir: Path, asset_id: str) -> Path:
    """Return the canonical standalone `.blend` asset path for `asset_id`."""
    return scene_dir / "assets" / asset_id / "asset.blend"


def _kit_source_time(piece: str) -> float:
    """Latest geometry source for a generated piece, including its shared profile builders."""
    from blender_lib.kits import pieces

    pieces._register_outdoor()
    builder = pieces.PIECES.get(piece)
    if builder is None:
        return 0.0
    folder = Path(pieces.__file__).parent
    sources = [
        folder / "pieces.py",
        folder / "harness.py",
        folder.parent / "craft_kit.py",
        folder.parent / "geo_primitives.py",
        Path(builder.__code__.co_filename),
    ]
    helpers = {
        "wall": ["plaster"],
        "facade_wall": ["plaster"],
        "roof": ["porch", "profile_resolution"],
        "portico": ["porch", "profile_resolution"],
        "street_lamp": ["profile_resolution"],
        "tree_broadleaf": ["tree_forms", "profile_resolution"],
        "tree_conifer": ["tree_forms", "profile_resolution"],
    }
    sources.extend(folder / f"{name}.py" for name in helpers.get(piece, ()))
    return max(path.stat().st_mtime for path in sources if path.is_file())


def find_stale_assets(manifest_path: Path) -> list[dict[str, Any]]:
    """Find missing assets and builds older than their script or kit geometry sources."""
    kit_times = {}
    manifest = _load_manifest_safe(manifest_path, validate=False)
    scene_dir = manifest_path.parent
    stale: list[dict[str, Any]] = []
    for asset in manifest.get("assets", []):
        if asset.get("source") != "bpy_script":
            continue
        aid = asset["id"]
        build_py = scene_dir / "assets" / aid / "build.py"
        blend_path = resolve_asset_blend_path(scene_dir, aid)
        reason: str | None = None
        if not blend_path.is_file():
            reason = "missing_blend"
        elif build_py.is_file() and build_py.stat().st_mtime > blend_path.stat().st_mtime:
            reason = "build_py_newer"
        elif build_py.is_file() and (piece := (asset.get("generated_by") or {}).get("piece")):
            if piece not in kit_times:
                kit_times[piece] = _kit_source_time(piece)
            if kit_times[piece] > blend_path.stat().st_mtime:
                reason = "kit_source_newer"
        if reason is not None:
            stale.append(
                {
                    "id": aid,
                    "build_py": build_py,
                    "blend_path": blend_path,
                    "reason": reason,
                }
            )
    return stale


def rebuild_stale_assets(
    manifest_path: Path, *, force_all: bool = False, ids: Sequence[str] | None = None
) -> list[str]:
    """Rebuild `bpy_script` assets in Blender and save `asset.blend`.

    Default: only missing or stale ones. ``force_all``: every one. ``ids``: exactly these
    (in this order), stale or not.
    """
    import bpy

    if force_all or ids is not None:
        manifest = _load_manifest_safe(manifest_path, validate=False)
        scene_dir = manifest_path.parent
        script_ids = [
            a["id"] for a in manifest.get("assets", []) if a.get("source") == "bpy_script"
        ]
        wanted = [i for i in ids if i in set(script_ids)] if ids is not None else script_ids
        targets = [
            {
                "id": aid,
                "build_py": scene_dir / "assets" / aid / "build.py",
                "blend_path": resolve_asset_blend_path(scene_dir, aid),
            }
            for aid in wanted
        ]
    else:
        targets = find_stale_assets(manifest_path)

    rebuilt: list[str] = []
    for item in targets:
        build_py: Path = item["build_py"]
        blend_path: Path = item["blend_path"]
        if not build_py.is_file():
            continue
        spec = importlib.util.spec_from_file_location(f"_rebuild_{item['id']}", build_py)
        if spec is None or spec.loader is None:
            continue
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)

        _clear_scene_objects()
        if hasattr(mod, "build"):
            mod.build()
        elif hasattr(mod, "build_asset"):
            mod.build_asset()
        else:
            continue

        blend_path.parent.mkdir(parents=True, exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=str(blend_path), copy=True)
        rebuilt.append(item["id"])
    return rebuilt


def find_unbound_material_slots(
    objects: Sequence[Any] | None = None,
    *,
    check_placeholders: bool = False,
) -> list[str]:
    """Return `obj[idx]` identifiers for `None` (or optionally raw `SLOT_*`) material slots."""
    if objects is None:
        import bpy

        target_objects: Sequence[Any] = list(bpy.data.objects)
    else:
        target_objects = objects

    unbound: list[str] = []
    for obj in target_objects:
        if getattr(obj, "type", None) != "MESH":
            continue
        mesh = getattr(obj, "data", None)
        mats = getattr(mesh, "materials", None)
        if mats is None:
            continue
        for idx, mat in enumerate(mats):
            if mat is None:
                unbound.append(f"{getattr(obj, 'name', 'Mesh')}[{idx}]")
            elif check_placeholders and normalize_slot_name(getattr(mat, "name", "")).startswith(
                "SLOT_"
            ):
                unbound.append(f"{getattr(obj, 'name', 'Mesh')}[{idx}]({mat.name})")
    return unbound


def is_unbuilt_split_part(asset: dict[str, Any]) -> bool:
    """A part split out of a box building (tools/asset_split.py) whose geometry is not built yet."""
    return bool(asset.get("split_of")) and asset.get("status") == "planned"


def active_manifest(manifest: dict[str, Any]) -> dict[str, Any]:
    """``manifest`` without unbuilt split parts and their placements (shallow copy).

    The parent shell still carries those parts until its D4/D7 rebuild; placing the scaffold
    boxes on top would double them, so assembly and stale rebuilds skip them.
    """
    skip = {a["id"] for a in manifest.get("assets", []) if is_unbuilt_split_part(a)}
    if not skip:
        return manifest
    out = dict(manifest)
    out["assets"] = [a for a in manifest.get("assets", []) if a["id"] not in skip]
    for key in ("instances", "override_instances"):
        if key in manifest:
            out[key] = [i for i in manifest.get(key) or [] if i.get("asset_id") not in skip]
    return out


def _load_manifest_safe(manifest_path: Path, *, validate: bool = True) -> dict[str, Any]:
    """Load manifest (minus unbuilt split parts) with schema validation when available."""
    return active_manifest(_load_manifest_raw(manifest_path, validate=validate))


def _load_manifest_raw(manifest_path: Path, *, validate: bool = True) -> dict[str, Any]:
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


def plan_instances(manifest_path: Path) -> dict[str, list[dict[str, Any]]]:
    """Produce pure-Python assembly records for v2 `instances` and `override_instances`."""
    manifest = _load_manifest_safe(manifest_path, validate=True)
    scene_dir = manifest_path.parent
    assets_by_id = {asset["id"]: asset for asset in manifest.get("assets", [])}

    def _build_records(group_key: str) -> list[dict[str, Any]]:
        records: list[dict[str, Any]] = []
        for entry in manifest.get(group_key, []):
            aid = entry["asset_id"]
            src_asset = assets_by_id.get(aid, {})
            blend_path = resolve_asset_blend_path(scene_dir, aid)
            tf = entry["transform"]
            rot_deg = tf["rotation_deg"]
            rec: dict[str, Any] = {
                "id": entry["id"],
                "asset_id": aid,
                "collection": entry.get("collection") or src_asset.get("collection", "03_Props"),
                "zone": entry.get("zone") or src_asset.get("zone"),
                "blend_path": blend_path,
                "blend_exists": blend_path.is_file(),
                "dimensions_m": dict(
                    src_asset.get("dimensions_m", {"width_x": 1.0, "depth_y": 1.0, "height_z": 1.0})
                ),
                "location_m": tuple(float(v) for v in tf["location_m"]),
                "rotation_rad": tuple(math.radians(float(v)) for v in rot_deg),
                "scale": tuple(float(v) for v in tf["scale"]),
            }
            if group_key == "override_instances":
                rec["overrides"] = dict(entry.get("overrides", {}))
            records.append(rec)
        return records

    return {
        "instances": _build_records("instances"),
        "override_instances": _build_records("override_instances"),
    }


def bind_material_library(
    materials_by_slot: dict[str, Any],
    objects: Sequence[Any] | None = None,
) -> dict[str, int]:
    """Rebind `SLOT_*` placeholder material slots across meshes to shared library materials.

    Works both inside Blender (defaults to `bpy.data.objects`) and offline with mock objects.
    """
    if objects is None:
        import bpy

        target_objects: Sequence[Any] = list(bpy.data.objects)
    else:
        target_objects = objects

    normalized_lib = {normalize_slot_name(k): v for k, v in materials_by_slot.items()}
    counts: dict[str, int] = {normalize_slot_name(k): 0 for k in materials_by_slot}

    for obj in target_objects:
        if getattr(obj, "type", None) != "MESH":
            continue
        mesh = getattr(obj, "data", None)
        mats = getattr(mesh, "materials", None)
        if mats is None:
            continue
        for idx in range(len(mats)):
            existing = mats[idx]
            if existing is None:
                continue
            slot_key = normalize_slot_name(getattr(existing, "name", ""))
            if slot_key in normalized_lib:
                mats[idx] = normalized_lib[slot_key]
                counts[slot_key] = counts.get(slot_key, 0) + 1
    return counts


def _apply_camera_config(cam_obj: Any, cam_cfg: dict[str, Any]) -> None:
    loc = tuple(float(v) for v in cam_cfg["location_m"])
    tgt = tuple(float(v) for v in cam_cfg["target_m"])

    cam_obj.data.type = "PERSP"
    cam_obj.data.lens = float(cam_cfg["lens_mm"])
    cam_obj.location = loc
    cam_obj.rotation_euler = compute_look_at_rotation_euler(loc, tgt)

    if "shift_x" in cam_cfg and hasattr(cam_obj.data, "shift_x"):
        cam_obj.data.shift_x = float(cam_cfg["shift_x"])
    if "shift_y" in cam_cfg and hasattr(cam_obj.data, "shift_y"):
        cam_obj.data.shift_y = float(cam_cfg["shift_y"])
    if "clip_start" in cam_cfg and hasattr(cam_obj.data, "clip_start"):
        cam_obj.data.clip_start = float(cam_cfg["clip_start"])
    if "clip_end" in cam_cfg and hasattr(cam_obj.data, "clip_end"):
        cam_obj.data.clip_end = float(cam_cfg["clip_end"])

    if "dof_fstop" in cam_cfg:
        cam_obj.data.dof.use_dof = True
        cam_obj.data.dof.aperture_fstop = float(cam_cfg["dof_fstop"])
        cam_obj.data.dof.focus_distance = float(
            cam_cfg.get("dof_focus_distance_m", math.dist(loc, tgt))
        )
    elif hasattr(cam_obj.data, "dof"):
        cam_obj.data.dof.use_dof = False

    if hasattr(cam_obj, "__setitem__"):
        for meta_key in ("exposure_ev", "lighting_preset", "is_interior"):
            if meta_key in cam_cfg:
                cam_obj[meta_key] = cam_cfg[meta_key]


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

    _apply_camera_config(cam_obj, cam_cfg)
    scene.camera = cam_obj
    return cam_obj


def setup_all_cameras(
    manifest: dict[str, Any],
    collection_name: str = "05_Lights_Cam",
) -> dict[str, Any]:
    """Create/update `MainCamera` plus all named v2 cameras from `manifest.get('cameras', [])`."""
    import bpy

    scene = bpy.context.scene
    col = ensure_collection(collection_name)
    main_cam = setup_scene_camera(manifest, collection_name=collection_name)
    cameras: dict[str, Any] = {main_cam.name: main_cam}

    for cam_cfg in manifest.get("cameras", []):
        cam_name = str(cam_cfg.get("id") or cam_cfg.get("name"))
        cam_obj = bpy.data.objects.get(cam_name)
        if cam_obj is None:
            cam_data = bpy.data.cameras.new(cam_name)
            cam_obj = bpy.data.objects.new(cam_name, cam_data)
            col.objects.link(cam_obj)
        elif cam_obj.name not in col.objects:
            col.objects.link(cam_obj)

        _apply_camera_config(cam_obj, cam_cfg)
        cameras[cam_name] = cam_obj

        if cam_cfg.get("is_main"):
            scene.camera = cam_obj
            if "resolution" in cam_cfg:
                scene.render.resolution_x = int(cam_cfg["resolution"][0])
                scene.render.resolution_y = int(cam_cfg["resolution"][1])

    return cameras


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


def _load_instance_template_collection(
    asset_id: str,
    blend_path: Path,
    *,
    link: bool = False,
) -> Any:
    """Load an asset `.blend` once into a detached template collection for Collection Instancing."""
    import bpy

    col_name = f"_InstLib_{asset_id}"
    existing = bpy.data.collections.get(col_name)
    if existing is not None:
        return existing

    template_col = bpy.data.collections.new(col_name)
    with bpy.data.libraries.load(str(blend_path), link=link) as (data_from, data_to):
        data_to.objects = list(data_from.objects)

    for imported_obj in data_to.objects:
        if imported_obj is not None:
            template_col.objects.link(imported_obj)
    return template_col


def assemble_scene(
    manifest_path: Path,
    *,
    clear_existing: bool = True,
    link: bool = False,
    material_library: dict[str, Any] | None = None,
    auto_rebuild_stale: bool = False,
) -> dict[str, Any]:
    """Import standalone `asset.blend` files, v2 Collection Instances, and Override Instances."""
    import bpy

    rebuilt_assets: list[str] = []
    if auto_rebuild_stale:
        rebuilt_assets = rebuild_stale_assets(manifest_path)

    items = plan_assembly(manifest_path)
    inst_plan = plan_instances(manifest_path)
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

    # v2 lightweight Collection Instancing
    instanced: list[str] = []
    for inst in inst_plan["instances"]:
        col = collections.get(inst["collection"]) or ensure_collection(inst["collection"])
        blend_path = inst["blend_path"]
        if not blend_path.is_file():
            proxy = _create_bottom_center_box(
                f"{inst['id']}_MISSING_PROXY",
                inst["dimensions_m"],
                inst["location_m"],
                inst["rotation_rad"],
                inst["scale"],
                col,
            )
            missing.append(proxy.name)
            continue

        template_col = _load_instance_template_collection(inst["asset_id"], blend_path, link=link)
        inst_empty = bpy.data.objects.new(inst["id"], None)
        inst_empty.instance_type = "COLLECTION"
        inst_empty.instance_collection = template_col
        inst_empty.location = inst["location_m"]
        inst_empty.rotation_euler = inst["rotation_rad"]
        inst_empty.scale = inst["scale"]
        col.objects.link(inst_empty)
        instanced.append(inst["id"])

    # v2 real-copy Override Instances (per-instance material/pivot overrides)
    overridden: list[str] = []
    for oinst in inst_plan["override_instances"]:
        col = collections.get(oinst["collection"]) or ensure_collection(oinst["collection"])
        blend_path = oinst["blend_path"]
        if not blend_path.is_file():
            proxy = _create_bottom_center_box(
                f"{oinst['id']}_MISSING_PROXY",
                oinst["dimensions_m"],
                oinst["location_m"],
                oinst["rotation_rad"],
                oinst["scale"],
                col,
            )
            missing.append(proxy.name)
            continue

        root = bpy.data.objects.new(f"{oinst['id']}_root", None)
        root.empty_display_type = "PLAIN_AXES"
        root.empty_display_size = 0.25
        root.location = oinst["location_m"]
        root.rotation_euler = oinst["rotation_rad"]
        root.scale = oinst["scale"]
        col.objects.link(root)

        with bpy.data.libraries.load(str(blend_path), link=False) as (data_from, data_to):
            data_to.objects = list(data_from.objects)

        imported_objs = [obj for obj in data_to.objects if obj is not None]
        for imported_obj in imported_objs:
            col.objects.link(imported_obj)
            if imported_obj.parent is None:
                imported_obj.parent = root

        overrides = oinst.get("overrides", {})
        slot_overrides = overrides.get("material_slots", {})
        if slot_overrides:
            mat_map: dict[str, Any] = {}
            for slot, mat_name in slot_overrides.items():
                if material_library and mat_name in material_library:
                    mat_map[slot] = material_library[mat_name]
                elif mat_name in bpy.data.materials:
                    mat_map[slot] = bpy.data.materials[mat_name]
                else:
                    mat_map[slot] = bpy.data.materials.new(name=mat_name)
            bind_material_library(mat_map, objects=imported_objs)

        pivot_rots = overrides.get("pivot_rotations_deg", {})
        if pivot_rots:
            for imported_obj in imported_objs:
                base_name = normalize_slot_name(imported_obj.name)
                if base_name in pivot_rots:
                    deg = pivot_rots[base_name]
                    imported_obj.rotation_euler = tuple(math.radians(float(a)) for a in deg)

        overridden.append(oinst["id"])

    if manifest.get("cameras"):
        cam_map = setup_all_cameras(manifest)
        active_cam_name = (
            bpy.context.scene.camera.name if bpy.context.scene.camera else "MainCamera"
        )
        camera_names = list(cam_map.keys())
    else:
        cam = setup_scene_camera(manifest)
        active_cam_name = cam.name
        camera_names = [cam.name]

    return {
        "assembled_assets": assembled,
        "missing_assets": missing,
        "instances": instanced,
        "override_instances": overridden,
        "rebuilt_assets": rebuilt_assets,
        "unbound_none_slots": find_unbound_material_slots(),
        "camera": active_cam_name,
        "cameras": camera_names,
    }
