"""Four-layer lighting, atmospheric fog/dust/gobo, and Cycles + AgX compositor setup."""

from __future__ import annotations

import contextlib
import math
import random
from collections.abc import Sequence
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


def setup_nishita_sky(sky_cfg: dict[str, Any], scene: Any | None = None) -> Any:
    """Configure a physically based Nishita sky texture on the scene World."""
    import bpy

    target_scene = scene if scene is not None else bpy.context.scene
    world = target_scene.world
    if world is None:
        world = bpy.data.worlds.new("SceneWorld")
        target_scene.world = world

    nt = ensure_node_tree(world)
    for node in list(nt.nodes):
        if getattr(node, "type", None) != "OUTPUT_WORLD":
            nt.nodes.remove(node)
    out_node = find_node_by_type(nt, "OUTPUT_WORLD") or nt.nodes.new("ShaderNodeOutputWorld")

    sky_tex = nt.nodes.new("ShaderNodeTexSky")
    if hasattr(sky_tex, "sky_type"):
        # Blender 4.x uses "NISHITA"; Blender 5.x uses "MULTIPLE_SCATTERING" / "SINGLE_SCATTERING".
        for sky_enum in ("NISHITA", "MULTIPLE_SCATTERING", "SINGLE_SCATTERING"):
            try:
                sky_tex.sky_type = sky_enum
                break
            except TypeError:
                continue
    if hasattr(sky_tex, "sun_disc"):
        sky_tex.sun_disc = bool(sky_cfg.get("sun_disc", True))
    if "sun_intensity" in sky_cfg and hasattr(sky_tex, "sun_intensity"):
        sky_tex.sun_intensity = float(sky_cfg["sun_intensity"])
    if "sun_size_deg" in sky_cfg and hasattr(sky_tex, "sun_size"):
        sky_tex.sun_size = math.radians(float(sky_cfg["sun_size_deg"]))
    if hasattr(sky_tex, "sun_elevation"):
        sky_tex.sun_elevation = math.radians(float(sky_cfg.get("sun_elevation_deg", 22.0)))
    if hasattr(sky_tex, "sun_rotation"):
        sky_tex.sun_rotation = math.radians(float(sky_cfg.get("sun_rotation_deg", 35.0)))
    if hasattr(sky_tex, "altitude"):
        sky_tex.altitude = float(sky_cfg.get("altitude_m", 100.0))
    if hasattr(sky_tex, "air_density"):
        sky_tex.air_density = float(sky_cfg.get("air_density", 1.2))
    if hasattr(sky_tex, "dust_density"):
        sky_tex.dust_density = float(sky_cfg.get("dust_density", 1.5))
    if hasattr(sky_tex, "ozone_density"):
        sky_tex.ozone_density = float(sky_cfg.get("ozone_density", 1.0))

    bg = nt.nodes.new("ShaderNodeBackground")
    str_in = get_socket(bg.inputs, "Strength")
    if str_in is not None:
        str_in.default_value = float(sky_cfg.get("strength", 0.7))

    sky_out = get_socket(sky_tex.outputs, "Color")
    bg_col = get_socket(bg.inputs, "Color")
    if sky_out is not None and bg_col is not None:
        nt.links.new(sky_out, bg_col)

    bg_out = get_socket(bg.outputs, "Background")
    world_surf = get_socket(out_node.inputs, "Surface")
    if bg_out is not None and world_surf is not None:
        nt.links.new(bg_out, world_surf)

    return world


def setup_world_sky(lighting_cfg: dict[str, Any], scene: Any | None = None) -> Any:
    """Configure Layer 1 World ambient sky (solid color or physical Nishita sky)."""
    if lighting_cfg.get("sky_type") == "nishita":
        return setup_nishita_sky(lighting_cfg.get("nishita_sky", {}), scene=scene)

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
    *,
    enable_rim_light: bool | None = None,
) -> dict[str, Any]:
    """Build 4-layer lighting: World sky -> Key -> Practical story lights -> optional Rim/Fill."""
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

    # Layer 4: Optional opposite rim/fill Area light to preserve silhouette separation
    use_rim = (
        bool(lighting_cfg.get("enable_rim_light", True))
        if enable_rim_light is None
        else bool(enable_rim_light)
    )
    rim_name: str | None = None
    if use_rim:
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
        rim_name = rim_obj.name

    return {
        "world": world.name,
        "key_light": key_obj.name,
        "practical_lights": practical_names,
        "rim_light": rim_name,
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
        r_range = atmo.get("dust_mote_radius_range", (0.0018, 0.0045))
        r_min, r_max = float(r_range[0]), float(r_range[1])
        dust_mesh = bpy.data.meshes.new("DustMotes_mesh")
        bm = bmesh.new()
        for _ in range(140):
            cx = rng.uniform(-bounds_m[0] * 0.35, bounds_m[0] * 0.35)
            cy = rng.uniform(-bounds_m[1] * 0.35, bounds_m[1] * 0.35)
            cz = rng.uniform(0.3, bounds_m[2] * 0.55)
            ret = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=rng.uniform(r_min, r_max))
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
            em_col.default_value = (1.0, 0.93, 0.78, 1.0)
        if em_str is not None:
            em_str.default_value = 0.9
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


def enable_cycles_gpu(
    scene: Any | None = None,
    *,
    preferred_backends: Sequence[str] = ("OPTIX", "CUDA", "HIP", "ONEAPI"),
    cycles_prefs: Any | None = None,
) -> dict[str, Any]:
    """Auto-detect and enable the first available Cycles GPU backend, or fall back to CPU."""
    target_scene = scene
    prefs = cycles_prefs
    if target_scene is None or prefs is None:
        import bpy

        if target_scene is None:
            target_scene = bpy.context.scene
        if prefs is None:
            addon = bpy.context.preferences.addons.get("cycles")
            prefs = getattr(addon, "preferences", None)

    if prefs is not None:
        for backend in preferred_backends:
            try:
                prefs.compute_device_type = backend
                if hasattr(prefs, "get_devices"):
                    prefs.get_devices()
                gpu_devices = [
                    d for d in getattr(prefs, "devices", []) if getattr(d, "type", "CPU") == backend
                ]
                if gpu_devices:
                    for dev in getattr(prefs, "devices", []):
                        dev.use = getattr(dev, "type", "CPU") == backend
                    if hasattr(target_scene, "cycles"):
                        target_scene.cycles.device = "GPU"
                    return {
                        "device": "GPU",
                        "backend": backend,
                        "gpu_names": [str(getattr(d, "name", backend)) for d in gpu_devices],
                    }
            except (TypeError, ValueError, RuntimeError):
                continue

        with contextlib.suppress(TypeError, ValueError, AttributeError):
            prefs.compute_device_type = "NONE"

    if hasattr(target_scene, "cycles"):
        with contextlib.suppress(TypeError, AttributeError):
            target_scene.cycles.device = "CPU"
    return {"device": "CPU", "backend": None, "gpu_names": []}


def _configure_color_balance_node(
    cb: Any,
    color_balance: tuple[
        tuple[float, float, float],
        tuple[float, float, float],
        tuple[float, float, float],
    ],
) -> None:
    """Safely configure Lift / Gamma / Gain on CompositorNodeColorBalance (Blender 4 & 5)."""
    with contextlib.suppress(AttributeError, TypeError):
        cb.correction_method = "LIFT_GAMMA_GAIN"
    lift, gamma, gain = color_balance
    for attr_name, sock_name, rgb in (
        ("lift", "Lift", lift),
        ("gamma", "Gamma", gamma),
        ("gain", "Gain", gain),
    ):
        rgba = (float(rgb[0]), float(rgb[1]), float(rgb[2]), 1.0)
        rgb3 = (float(rgb[0]), float(rgb[1]), float(rgb[2]))
        if hasattr(cb, attr_name):
            for val in (rgb3, rgba):
                try:
                    setattr(cb, attr_name, val)
                    break
                except TypeError:
                    continue
        sock = get_socket(getattr(cb, "inputs", ()), sock_name)
        if sock is not None and hasattr(sock, "default_value"):
            for val in (rgba, rgb3):
                try:
                    sock.default_value = val
                    break
                except TypeError:
                    continue


def configure_cycles_and_compositor(
    scene: Any | None = None,
    *,
    samples: int = 96,
    glare_threshold: float = 1.2,
    glare_strength: float = 0.35,
    enable_gpu: bool = True,
    max_bounces: int = 8,
    transparent_max_bounces: int = 24,
    volume_bounces: int = 0,
    sample_clamp_indirect: float = 10.0,
    enable_mist_pass: bool = False,
    mist_start_m: float = 5.0,
    mist_depth_m: float = 60.0,
    look: str | None = None,
    color_balance: tuple[
        tuple[float, float, float],
        tuple[float, float, float],
        tuple[float, float, float],
    ]
    | None = None,
) -> dict[str, Any]:
    """Configure Cycles (GPU, denoising, AgX, Mist Pass) and Glare/ColorBalance compositor."""
    import bpy

    target_scene = scene if scene is not None else bpy.context.scene
    engine = set_render_engine(target_scene, "cycles")
    view_transform = set_view_transform_safe(target_scene, ("AgX", "Filmic", "Standard"))
    if look is not None and hasattr(target_scene, "view_settings"):
        for cand in (look, "AgX - Medium High Contrast", "AgX - Punchy"):
            try:
                target_scene.view_settings.look = cand
                break
            except TypeError:
                continue

    gpu_info = (
        enable_cycles_gpu(target_scene)
        if enable_gpu
        else {"device": "CPU", "backend": None, "gpu_names": []}
    )

    if hasattr(target_scene, "cycles"):
        target_scene.cycles.samples = samples
        if hasattr(target_scene.cycles, "use_adaptive_sampling"):
            target_scene.cycles.use_adaptive_sampling = True
        if hasattr(target_scene.cycles, "use_denoising"):
            target_scene.cycles.use_denoising = True
        if hasattr(target_scene.cycles, "denoiser"):
            with contextlib.suppress(TypeError):
                target_scene.cycles.denoiser = "OPENIMAGEDENOISE"
        if hasattr(target_scene.cycles, "max_bounces"):
            target_scene.cycles.max_bounces = int(max_bounces)
        if hasattr(target_scene.cycles, "transparent_max_bounces"):
            target_scene.cycles.transparent_max_bounces = int(transparent_max_bounces)
        if hasattr(target_scene.cycles, "volume_bounces"):
            target_scene.cycles.volume_bounces = int(volume_bounces)
        if hasattr(target_scene.cycles, "sample_clamp_indirect"):
            target_scene.cycles.sample_clamp_indirect = float(sample_clamp_indirect)

    mist_enabled = False
    view_layers = getattr(target_scene, "view_layers", None)
    if view_layers and len(view_layers) > 0 and hasattr(view_layers[0], "use_pass_mist"):
        view_layers[0].use_pass_mist = bool(enable_mist_pass)
        mist_enabled = bool(enable_mist_pass)
    if enable_mist_pass:
        world = getattr(target_scene, "world", None)
        mist_settings = getattr(world, "mist_settings", None)
        if mist_settings is not None:
            if hasattr(mist_settings, "start"):
                mist_settings.start = float(mist_start_m)
            if hasattr(mist_settings, "depth"):
                mist_settings.depth = float(mist_depth_m)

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
        if color_balance is not None:
            _configure_color_balance_node(cb, color_balance)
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
        if color_balance is not None:
            _configure_color_balance_node(cb, color_balance)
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
        "device": gpu_info["device"],
        "gpu_backend": gpu_info["backend"],
        "mist_pass_enabled": mist_enabled,
        "compositor_mode": compositor_mode,
    }
