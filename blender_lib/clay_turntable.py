"""EEVEE clay turntable verification stage for independent 3D asset QA (Gate 3)."""

from __future__ import annotations

import math
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from blender_lib._compat import (
    compute_look_at_rotation_euler,
    ensure_collection,
    ensure_node_tree,
    find_node_by_type,
    get_socket,
    hex_to_rgba,
    set_render_engine,
)


def compute_turntable_camera_views(
    bbox_min: Sequence[float],
    bbox_max: Sequence[float],
    *,
    margin: float = 1.35,
    include_top: bool = False,
) -> dict[str, dict[str, Any]]:
    """Compute Front, Side (+X), Back (+Y), 3/4, and optional Top (+Z) camera specs around a bbox.

    All orthographic views share the identical `ortho_scale` and center target so rendered
    turnarounds align directly against `clay_ortho.png` reference sheets.
    """
    cx = 0.5 * (bbox_min[0] + bbox_max[0])
    cy = 0.5 * (bbox_min[1] + bbox_max[1])
    cz = 0.5 * (bbox_min[2] + bbox_max[2])
    target = (cx, cy, cz)

    w = max(0.05, bbox_max[0] - bbox_min[0])
    d = max(0.05, bbox_max[1] - bbox_min[1])
    h = max(0.05, bbox_max[2] - bbox_min[2])
    max_dim = max(w, d, h)
    ortho_scale = max_dim * margin
    ortho_dist = max_dim * 2.5

    front_loc = (cx, cy - ortho_dist, cz)
    side_loc = (cx + ortho_dist, cy, cz)
    back_loc = (cx, cy + ortho_dist, cz)
    persp_dist = max_dim * 2.1
    three_q_loc = (cx + persp_dist * 0.72, cy - persp_dist * 0.85, cz + persp_dist * 0.52)

    views: dict[str, dict[str, Any]] = {
        "front": {
            "type": "ORTHO",
            "location": front_loc,
            "target": target,
            "rotation_euler": compute_look_at_rotation_euler(front_loc, target),
            "ortho_scale": ortho_scale,
        },
        "side": {
            "type": "ORTHO",
            "location": side_loc,
            "target": target,
            "rotation_euler": compute_look_at_rotation_euler(side_loc, target),
            "ortho_scale": ortho_scale,
        },
        "back": {
            "type": "ORTHO",
            "location": back_loc,
            "target": target,
            "rotation_euler": compute_look_at_rotation_euler(back_loc, target),
            "ortho_scale": ortho_scale,
        },
        "three_quarter": {
            "type": "PERSP",
            "location": three_q_loc,
            "target": target,
            "rotation_euler": compute_look_at_rotation_euler(three_q_loc, target),
            "lens_mm": 45.0,
        },
    }
    if include_top:
        top_loc = (cx, cy, cz + ortho_dist)
        views["top"] = {
            "type": "ORTHO",
            "location": top_loc,
            "target": target,
            "rotation_euler": compute_look_at_rotation_euler(top_loc, target),
            "ortho_scale": ortho_scale,
        }
    return views


def create_clay_material(
    name: str = "Clay_Verify_Mat",
    base_color_hex: str = "#C8C8C8",
    roughness: float = 0.78,
) -> Any:
    """Create a uniform matte light-gray clay shader with subtle AO for bevel readability."""
    import bpy

    existing = bpy.data.materials.get(name)
    if existing is not None:
        bpy.data.materials.remove(existing)

    mat = bpy.data.materials.new(name=name)
    nt = ensure_node_tree(mat)
    bsdf = find_node_by_type(nt, "BSDF_PRINCIPLED")
    if bsdf is None:
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")

    base_rgba = hex_to_rgba(base_color_hex)
    rough_sock = get_socket(bsdf.inputs, "Roughness")
    if rough_sock is not None:
        rough_sock.default_value = roughness

    spec_sock = get_socket(bsdf.inputs, "Specular IOR Level", "Specular")
    if spec_sock is not None:
        spec_sock.default_value = 0.25

    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.samples = 8
    dist_sock = get_socket(ao.inputs, "Distance")
    if dist_sock is not None:
        dist_sock.default_value = 0.25
    ao_color_sock = get_socket(ao.inputs, "Color")
    if ao_color_sock is not None:
        ao_color_sock.default_value = base_rgba

    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.blend_type = "MULTIPLY"
    fac_sock = get_socket(mix.inputs, "Factor_Float", "Factor", "Fac")
    if fac_sock is not None:
        fac_sock.default_value = 0.35
    a_sock = get_socket(mix.inputs, "A_Color", "A")
    b_sock = get_socket(mix.inputs, "B_Color", "B")
    if a_sock is not None:
        a_sock.default_value = base_rgba

    ao_out = get_socket(ao.outputs, "AO")
    if ao_out is not None and b_sock is not None:
        nt.links.new(ao_out, b_sock)

    res_out = get_socket(mix.outputs, "Result_Color", "Result")
    base_in = get_socket(bsdf.inputs, "Base Color")
    if res_out is not None and base_in is not None:
        nt.links.new(res_out, base_in)

    return mat


def compute_clay_light_specs(
    bbox_min: Sequence[float] = (-1.0, -1.0, 0.0),
    bbox_max: Sequence[float] = (1.0, 1.0, 2.0),
) -> list[dict[str, Any]]:
    """Compute 3-point soft neutral studio light specs scaled to the asset's center and radius."""
    cx = 0.5 * (bbox_min[0] + bbox_max[0])
    cy = 0.5 * (bbox_min[1] + bbox_max[1])
    cz = 0.5 * (bbox_min[2] + bbox_max[2])
    target = (cx, cy, cz)

    w = max(0.05, bbox_max[0] - bbox_min[0])
    d = max(0.05, bbox_max[1] - bbox_min[1])
    h = max(0.05, bbox_max[2] - bbox_min[2])
    radius = max(0.25, 0.5 * math.sqrt(w * w + d * d + h * h))
    # Reference radius ~1.732m (2x2x2m cube): linear distance/size, quadratic energy.
    scale = radius / 1.732
    energy_scale = scale * scale

    raw_specs = [
        ("ClayStudio_Key", (4.0, -4.5, 4.0), 180.0, 3.0),
        ("ClayStudio_Fill", (-4.5, -2.5, 1.5), 75.0, 4.0),
        ("ClayStudio_Rim", (0.5, 4.5, 2.8), 110.0, 2.5),
    ]
    result: list[dict[str, Any]] = []
    for name, offset, base_energy, base_size in raw_specs:
        loc = (
            cx + offset[0] * scale,
            cy + offset[1] * scale,
            cz + offset[2] * scale,
        )
        result.append(
            {
                "name": name,
                "type": "AREA",
                "location": loc,
                "target": target,
                "rotation_euler": compute_look_at_rotation_euler(loc, target),
                "energy": base_energy * energy_scale,
                "size": max(0.2, base_size * scale),
            }
        )
    return result


def setup_clay_studio_lights(
    collection_name: str = "_ClayStudio",
    *,
    bbox_min: Sequence[float] | None = None,
    bbox_max: Sequence[float] | None = None,
) -> list[Any]:
    """Create 3-point soft neutral studio lights scaled to optional asset bbox."""
    import bpy

    col = ensure_collection(collection_name)
    if bbox_min is not None and bbox_max is not None:
        specs = compute_clay_light_specs(bbox_min, bbox_max)
    else:
        specs = compute_clay_light_specs()

    created: list[Any] = []
    for spec in specs:
        ldata = bpy.data.lights.new(name=spec["name"], type=spec["type"])
        ldata.energy = spec["energy"]
        ldata.color = (1.0, 1.0, 1.0)
        if hasattr(ldata, "size"):
            ldata.size = spec["size"]
        lobj = bpy.data.objects.new(name=spec["name"], object_data=ldata)
        lobj.location = spec["location"]
        lobj.rotation_euler = spec["rotation_euler"]
        col.objects.link(lobj)
        created.append(lobj)
    return created


def _combined_world_bbox(
    objects: Sequence[Any],
) -> tuple[tuple[float, float, float], tuple[float, ...]]:
    from mathutils import Vector

    xs: list[float] = []
    ys: list[float] = []
    zs: list[float] = []
    for obj in objects:
        if getattr(obj, "type", None) != "MESH":
            continue
        for corner in obj.bound_box:
            world_pt = obj.matrix_world @ Vector(corner)
            xs.append(world_pt.x)
            ys.append(world_pt.y)
            zs.append(world_pt.z)
    if not xs:
        return ((-0.5, -0.5, 0.0), (0.5, 0.5, 1.0))
    return ((min(xs), min(ys), min(zs)), (max(xs), max(ys), max(zs)))


def render_asset_clay_views(
    objects: Sequence[Any],
    out_dir: Path,
    *,
    resolution: tuple[int, int] = (768, 768),
    views: Sequence[str] = ("front", "side", "back", "three_quarter"),
    create_contact_grid: bool = True,
) -> dict[str, Path]:
    """Render standardized EEVEE clay turnarounds and restore all original object materials."""
    import bpy

    out_dir.mkdir(parents=True, exist_ok=True)
    scene = bpy.context.scene

    bbox_min, bbox_max = _combined_world_bbox(objects)
    view_specs = compute_turntable_camera_views(
        bbox_min,
        bbox_max,
        include_top=("top" in views),
    )

    mesh_objs = [o for o in objects if getattr(o, "type", None) == "MESH"]
    saved_mats = {obj.name: list(obj.data.materials) for obj in mesh_objs}
    target_names = {obj.name for obj in objects}

    prev_engine = scene.render.engine
    prev_cam = scene.camera
    prev_res = (scene.render.resolution_x, scene.render.resolution_y)
    prev_filepath = scene.render.filepath
    prev_fmt = scene.render.image_settings.file_format

    clay_mat = create_clay_material()
    studio_col = ensure_collection("_ClayStudio")
    studio_lights = setup_clay_studio_lights(
        "_ClayStudio",
        bbox_min=bbox_min,
        bbox_max=bbox_max,
    )
    cam_data = bpy.data.cameras.new("_ClayStudioCam")
    cam_obj = bpy.data.objects.new("_ClayStudioCam", cam_data)
    studio_col.objects.link(cam_obj)

    studio_names = {lobj.name for lobj in studio_lights} | {cam_obj.name}
    saved_hide_render: dict[str, bool] = {}
    for scene_obj in list(bpy.data.objects):
        if scene_obj.name in studio_names:
            continue
        saved_hide_render[scene_obj.name] = bool(scene_obj.hide_render)

    rendered: dict[str, Path] = {}
    try:
        # Temporarily isolate target objects from the rest of the scene
        for scene_obj in list(bpy.data.objects):
            if scene_obj.name in studio_names:
                continue
            scene_obj.hide_render = scene_obj.name not in target_names

        for obj in mesh_objs:
            obj.data.materials.clear()
            obj.data.materials.append(clay_mat)

        set_render_engine(scene, "eevee")
        scene.camera = cam_obj
        scene.render.resolution_x = resolution[0]
        scene.render.resolution_y = resolution[1]
        scene.render.image_settings.file_format = "PNG"

        for view_name in views:
            if view_name not in view_specs:
                raise ValueError(f"Unsupported clay view `{view_name}`")
            spec = view_specs[view_name]
            cam_data.type = spec["type"]
            if spec["type"] == "ORTHO":
                cam_data.ortho_scale = spec["ortho_scale"]
            else:
                cam_data.lens = spec["lens_mm"]
            cam_obj.location = spec["location"]
            cam_obj.rotation_euler = spec["rotation_euler"]

            out_path = out_dir / f"clay_{view_name}.png"
            scene.render.filepath = str(out_path)
            bpy.ops.render.render(write_still=True)
            rendered[view_name] = out_path

        if create_contact_grid and rendered:
            try:
                from tools.compare_sheet import create_grid

                grid_path = out_dir / "clay_render_grid.png"
                create_grid(
                    list(rendered.values()),
                    grid_path,
                    cols=2,
                    labels=[v.replace("_", " ").title() for v in rendered],
                )
                rendered["grid"] = grid_path
            except ImportError:
                # Blender's embedded Python may omit Pillow; CLI `tools.compare_sheet` builds it.
                pass
    finally:
        for obj_name, orig_hidden in saved_hide_render.items():
            restored = bpy.data.objects.get(obj_name)
            if restored is not None:
                restored.hide_render = orig_hidden

        for obj in mesh_objs:
            obj.data.materials.clear()
            for orig_mat in saved_mats.get(obj.name, []):
                obj.data.materials.append(orig_mat)

        for lobj in studio_lights:
            ldata = lobj.data
            bpy.data.objects.remove(lobj, do_unlink=True)
            bpy.data.lights.remove(ldata)
        bpy.data.objects.remove(cam_obj, do_unlink=True)
        bpy.data.cameras.remove(cam_data)
        if studio_col.name in bpy.data.collections:
            bpy.data.collections.remove(studio_col)
        if clay_mat.name in bpy.data.materials:
            bpy.data.materials.remove(clay_mat)

        scene.render.engine = prev_engine
        scene.camera = prev_cam
        scene.render.resolution_x, scene.render.resolution_y = prev_res
        scene.render.filepath = prev_filepath
        scene.render.image_settings.file_format = prev_fmt

    return rendered
