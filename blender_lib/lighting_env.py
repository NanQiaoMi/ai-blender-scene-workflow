"""Four-layer lighting, atmospheric fog/dust/gobo, and Cycles + AgX compositor setup."""

from __future__ import annotations

import contextlib
import math
import random
from typing import Any

from blender_lib._compat import (
    compute_look_at_rotation_euler,
    ensure_collection,
    ensure_node_tree,
    find_node_by_type,
    get_socket,
    hex_to_rgba,
    set_render_engine,
    set_view_transform_safe,
)


def setup_world_sky(lighting_cfg: dict[str, Any], scene: Any | None = None) -> Any:
    """Configure Layer 1 World ambient sky color and strength."""
    import bpy

    target_scene = scene if scene is not None else bpy.context.scene
    world = target_scene.world
    if world is None:
        world = bpy.data.worlds.new("SceneWorld")
        target_scene.world = world

    nt = ensure_node_tree(world)
    bg = find_node_by_type(nt, "BACKGROUND") or nt.nodes.new("ShaderNodeBackground")

    color_hex = lighting_cfg.get("world_color_hex", "#3A4E7A")
    strength = float(lighting_cfg.get("world_strength", 0.6))
    col_in = get_socket(bg.inputs, "Color")
    str_in = get_socket(bg.inputs, "Strength")
    if col_in is not None:
        col_in.default_value = hex_to_rgba(color_hex)
    if str_in is not None:
        str_in.default_value = strength
    return world


def setup_four_layer_lighting(
    manifest: dict[str, Any],
    collection_name: str = "05_Lights_Cam",
    scene: Any | None = None,
) -> dict[str, Any]:
    """Build 4-layer lighting: World sky -> Key -> Practical story lights -> Rim/Fill."""
    import bpy

    lighting_cfg = manifest["lighting"]
    world = setup_world_sky(lighting_cfg, scene=scene)
    col = ensure_collection(collection_name)

    # Layer 2: Key light
    key_cfg = lighting_cfg["key_light"]
    key_data = bpy.data.lights.new("KeyLight", type=key_cfg["type"])
    key_data.energy = float(key_cfg["energy"])
    key_rgba = hex_to_rgba(key_cfg["color_hex"])
    key_data.color = key_rgba[:3]
    softness = key_cfg.get("softness_deg_or_size")
    if softness is not None:
        if key_cfg["type"] == "SUN" and hasattr(key_data, "angle"):
            key_data.angle = math.radians(float(softness))
        elif hasattr(key_data, "size"):
            key_data.size = float(softness)

    key_obj = bpy.data.objects.new("KeyLight", key_data)
    key_rot = [math.radians(float(a)) for a in key_cfg["rotation_deg"]]
    key_obj.rotation_euler = tuple(key_rot)
    if "location_m" in key_cfg:
        key_obj.location = tuple(float(v) for v in key_cfg["location_m"])
    col.objects.link(key_obj)

    # Layer 3: Practical story lights
    practical_names: list[str] = []
    for item in lighting_cfg.get("practical_lights", []):
        pdata = bpy.data.lights.new(item["name"], type=item["type"])
        pdata.energy = float(item["energy"])
        pdata.color = hex_to_rgba(item["color_hex"])[:3]
        if "radius_m" in item and hasattr(pdata, "shadow_soft_size"):
            pdata.shadow_soft_size = float(item["radius_m"])
        pobj = bpy.data.objects.new(item["name"], pdata)
        pobj.location = tuple(float(v) for v in item["location_m"])
        col.objects.link(pobj)
        practical_names.append(pobj.name)

    # Layer 4: Subtle opposite rim/fill Area light to preserve silhouette separation
    cam_target = tuple(float(v) for v in manifest["camera"]["target_m"])
    rim_loc = (cam_target[0] - 4.5, cam_target[1] + 5.5, cam_target[2] + 3.2)
    rim_data = bpy.data.lights.new("RimFillLight", type="AREA")
    rim_data.energy = max(25.0, float(key_cfg["energy"]) * 18.0)
    rim_data.color = hex_to_rgba(lighting_cfg.get("world_color_hex", "#5A78B8"))[:3]
    if hasattr(rim_data, "size"):
        rim_data.size = 3.5
    rim_obj = bpy.data.objects.new("RimFillLight", rim_data)
    rim_obj.location = rim_loc
    rim_obj.rotation_euler = compute_look_at_rotation_euler(rim_loc, cam_target)
    col.objects.link(rim_obj)

    return {
        "world": world.name,
        "key_light": key_obj.name,
        "practical_lights": practical_names,
        "rim_light": rim_obj.name,
    }


def setup_atmosphere(
    manifest: dict[str, Any],
    *,
    bounds_m: tuple[float, float, float] = (14.0, 14.0, 8.0),
    collection_name: str = "06_Atmosphere",
) -> dict[str, Any]:
    """Create localized volume fog, floating dust motes, and overhead gobo shadow caster."""
    import bmesh
    import bpy

    atmo = manifest["lighting"]["atmosphere"]
    col = ensure_collection(collection_name)
    created: dict[str, Any] = {"fog": None, "dust_motes": None, "gobo": None}

    fog_density = float(atmo.get("volume_fog_density", 0.0))
    if fog_density > 0.0:
        fog_mesh = bpy.data.meshes.new("FogVolume_mesh")
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0)
        for v in bm.verts:
            v.co.x *= bounds_m[0]
            v.co.y *= bounds_m[1]
            v.co.z = (v.co.z + 0.5) * bounds_m[2]
        bm.to_mesh(fog_mesh)
        bm.free()

        fog_obj = bpy.data.objects.new("FogVolume", fog_mesh)
        fog_mat = bpy.data.materials.new("FogVolume_Mat")
        nt = ensure_node_tree(fog_mat)
        for node in list(nt.nodes):
            if getattr(node, "type", None) != "OUTPUT_MATERIAL":
                nt.nodes.remove(node)
        out_node = find_node_by_type(nt, "OUTPUT_MATERIAL") or nt.nodes.new(
            "ShaderNodeOutputMaterial"
        )
        vp = nt.nodes.new("ShaderNodeVolumePrincipled")
        col_in = get_socket(vp.inputs, "Color")
        den_in = get_socket(vp.inputs, "Density")
        ani_in = get_socket(vp.inputs, "Anisotropy")
        if col_in is not None:
            col_in.default_value = hex_to_rgba(atmo.get("volume_fog_color_hex", "#7A8EB5"))
        if den_in is not None:
            den_in.default_value = fog_density
        if ani_in is not None:
            ani_in.default_value = 0.45

        vp_out = get_socket(vp.outputs, "Volume")
        mat_vol_in = get_socket(out_node.inputs, "Volume")
        if vp_out is not None and mat_vol_in is not None:
            nt.links.new(vp_out, mat_vol_in)

        fog_obj.data.materials.append(fog_mat)
        col.objects.link(fog_obj)
        created["fog"] = fog_obj.name

    if atmo.get("dust_motes_enabled"):
        rng = random.Random(42)
        dust_mesh = bpy.data.meshes.new("DustMotes_mesh")
        bm = bmesh.new()
        for _ in range(90):
            cx = rng.uniform(-bounds_m[0] * 0.35, bounds_m[0] * 0.35)
            cy = rng.uniform(-bounds_m[1] * 0.30, bounds_m[1] * 0.35)
            cz = rng.uniform(0.5, bounds_m[2] * 0.65)
            ret = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=rng.uniform(0.0025, 0.005))
            for vert in ret["verts"]:
                vert.co.x += cx
                vert.co.y += cy
                vert.co.z += cz
        bm.to_mesh(dust_mesh)
        bm.free()

        dust_obj = bpy.data.objects.new("DustMotes", dust_mesh)
        dust_mat = bpy.data.materials.new("DustMotes_Mat")
        d_nt = ensure_node_tree(dust_mat)
        bsdf = find_node_by_type(d_nt, "BSDF_PRINCIPLED") or d_nt.nodes.new(
            "ShaderNodeBsdfPrincipled"
        )
        em_col = get_socket(bsdf.inputs, "Emission Color")
        em_str = get_socket(bsdf.inputs, "Emission Strength")
        if em_col is not None:
            em_col.default_value = (1.0, 0.92, 0.76, 1.0)
        if em_str is not None:
            em_str.default_value = 1.6
        dust_obj.data.materials.append(dust_mat)
        col.objects.link(dust_obj)
        created["dust_motes"] = dust_obj.name

    if atmo.get("gobo_tree_shadow"):
        gobo_mesh = bpy.data.meshes.new("GoboShadowCaster_mesh")
        bm = bmesh.new()
        bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=4.5)
        bm.to_mesh(gobo_mesh)
        bm.free()

        gobo_obj = bpy.data.objects.new("GoboShadowCaster", gobo_mesh)
        gobo_obj.location = (2.5, -2.0, bounds_m[2] * 0.8)
        gobo_obj.visible_camera = False

        gobo_mat = bpy.data.materials.new("GoboTree_Mat")
        g_nt = ensure_node_tree(gobo_mat)
        bsdf = find_node_by_type(g_nt, "BSDF_PRINCIPLED") or g_nt.nodes.new(
            "ShaderNodeBsdfPrincipled"
        )
        vor = g_nt.nodes.new("ShaderNodeTexVoronoi")
        scale_in = get_socket(vor.inputs, "Scale")
        if scale_in is not None:
            scale_in.default_value = 3.5
        ramp = g_nt.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].position = 0.42
        ramp.color_ramp.elements[1].position = 0.62

        vor_dist = get_socket(vor.outputs, "Distance")
        ramp_fac = get_socket(ramp.inputs, "Fac")
        if vor_dist is not None and ramp_fac is not None:
            g_nt.links.new(vor_dist, ramp_fac)

        ramp_col = get_socket(ramp.outputs, "Color")
        alpha_in = get_socket(bsdf.inputs, "Alpha")
        if ramp_col is not None and alpha_in is not None:
            g_nt.links.new(ramp_col, alpha_in)

        gobo_obj.data.materials.append(gobo_mat)
        col.objects.link(gobo_obj)
        created["gobo"] = gobo_obj.name

    return created


def _configure_glare_node(glare_node: Any, *, threshold: float, strength: float) -> None:
    type_sock = get_socket(glare_node.inputs, "Type")
    if type_sock is not None:
        for choice in ("FOG_GLOW", "Fog Glow", "BLOOM", "Bloom"):
            try:
                type_sock.default_value = choice
                break
            except (TypeError, ValueError):
                continue
    elif hasattr(glare_node, "glare_type"):
        for choice in ("FOG_GLOW", "BLOOM"):
            try:
                glare_node.glare_type = choice
                break
            except TypeError:
                continue

    thresh_sock = get_socket(glare_node.inputs, "Highlights Threshold", "Threshold")
    if thresh_sock is not None:
        thresh_sock.default_value = threshold
    elif hasattr(glare_node, "threshold"):
        glare_node.threshold = threshold

    str_sock = get_socket(glare_node.inputs, "Strength")
    if str_sock is not None:
        str_sock.default_value = max(0.0, min(1.0, strength))
    elif hasattr(glare_node, "mix"):
        glare_node.mix = -0.6


def configure_cycles_and_compositor(
    scene: Any | None = None,
    *,
    samples: int = 96,
    glare_threshold: float = 1.2,
    glare_strength: float = 0.35,
) -> dict[str, Any]:
    """Switch to Cycles + denoising + AgX and install Glare/ColorBalance compositor."""
    import bpy

    target_scene = scene if scene is not None else bpy.context.scene
    engine = set_render_engine(target_scene, "cycles")
    view_transform = set_view_transform_safe(target_scene, ("AgX", "Filmic", "Standard"))

    if hasattr(target_scene, "cycles"):
        # Enable GPU acceleration automatically when available (OPTIX / CUDA / HIP / ONEAPI)
        with contextlib.suppress(Exception):
            prefs = bpy.context.preferences.addons["cycles"].preferences
            for backend in ("OPTIX", "CUDA", "HIP", "ONEAPI"):
                try:
                    prefs.compute_device_type = backend
                    prefs.get_devices()
                    gpu_found = False
                    for dev in prefs.devices:
                        if dev.type != "CPU":
                            dev.use = True
                            gpu_found = True
                    if gpu_found:
                        target_scene.cycles.device = "GPU"
                        break
                except Exception:
                    continue

        target_scene.cycles.samples = samples
        if hasattr(target_scene.cycles, "use_adaptive_sampling"):
            target_scene.cycles.use_adaptive_sampling = True
        if hasattr(target_scene.cycles, "use_denoising"):
            target_scene.cycles.use_denoising = True
        if hasattr(target_scene.cycles, "volume_bounces"):
            target_scene.cycles.volume_bounces = 0
        if hasattr(target_scene.cycles, "max_bounces"):
            target_scene.cycles.max_bounces = 6
        if hasattr(target_scene.cycles, "denoiser"):
            with contextlib.suppress(TypeError):
                target_scene.cycles.denoiser = "OPENIMAGEDENOISE"

    if hasattr(target_scene, "use_nodes"):
        target_scene.use_nodes = True

    compositor_mode = "none"
    if hasattr(target_scene, "compositing_node_group"):
        ng = target_scene.compositing_node_group
        if ng is None:
            ng = bpy.data.node_groups.new(f"{target_scene.name}_Compositor", "CompositorNodeTree")
            target_scene.compositing_node_group = ng
        ng.nodes.clear()
        if hasattr(ng, "interface") and not any(
            getattr(item, "name", "") == "Image" and getattr(item, "in_out", "") == "OUTPUT"
            for item in ng.interface.items_tree
        ):
            ng.interface.new_socket(
                name="Image",
                in_out="OUTPUT",
                socket_type="NodeSocketColor",
            )
        rl = ng.nodes.new("CompositorNodeRLayers")
        glare = ng.nodes.new("CompositorNodeGlare")
        _configure_glare_node(glare, threshold=glare_threshold, strength=glare_strength)
        cb = ng.nodes.new("CompositorNodeColorBalance")
        out = ng.nodes.new("NodeGroupOutput")

        rl_img = get_socket(rl.outputs, "Image")
        gl_in = get_socket(glare.inputs, "Image")
        gl_out = get_socket(glare.outputs, "Image")
        cb_in = get_socket(cb.inputs, "Image")
        cb_out = get_socket(cb.outputs, "Image")
        out_in = get_socket(out.inputs, "Image")
        if rl_img and gl_in:
            ng.links.new(rl_img, gl_in)
        if gl_out and cb_in:
            ng.links.new(gl_out, cb_in)
        if cb_out and out_in:
            ng.links.new(cb_out, out_in)
        compositor_mode = "compositing_node_group_v5"
    elif hasattr(target_scene, "node_tree") and target_scene.node_tree is not None:
        nt = target_scene.node_tree
        nt.nodes.clear()
        rl = nt.nodes.new("CompositorNodeRLayers")
        glare = nt.nodes.new("CompositorNodeGlare")
        _configure_glare_node(glare, threshold=glare_threshold, strength=glare_strength)
        cb = nt.nodes.new("CompositorNodeColorBalance")
        comp = nt.nodes.new("CompositorNodeComposite")

        rl_img = get_socket(rl.outputs, "Image")
        gl_in = get_socket(glare.inputs, "Image")
        gl_out = get_socket(glare.outputs, "Image")
        cb_in = get_socket(cb.inputs, "Image")
        cb_out = get_socket(cb.outputs, "Image")
        comp_in = get_socket(comp.inputs, "Image")
        if rl_img and gl_in:
            nt.links.new(rl_img, gl_in)
        if gl_out and cb_in:
            nt.links.new(gl_out, cb_in)
        if cb_out and comp_in:
            nt.links.new(cb_out, comp_in)
        compositor_mode = "scene_node_tree_v4"

    return {
        "engine": engine,
        "view_transform": view_transform,
        "samples": samples,
        "compositor_mode": compositor_mode,
    }
