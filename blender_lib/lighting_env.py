"""Physical sky, Kelvin practicals, Light Portals, Light Linking, and Cycles + AgX presets."""

from __future__ import annotations

import contextlib
import math
import random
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
    set_view_transform_safe,
    srgb_to_linear,
)

DIAGNOSTIC_AOV_PASSES: tuple[str, ...] = (
    "use_pass_diffuse_color",
    "use_pass_glossy_direct",
    "use_pass_normal",
    "use_pass_ambient_occlusion",
    "use_pass_mist",
    "use_pass_cryptomatte_object",
    "use_pass_cryptomatte_material",
)

# Canonical 24-patch Macbeth ColorChecker (6 columns x 4 rows, top-left to bottom-right)
MACBETH_COLORCHECKER_SRGB: tuple[tuple[int, int, int], ...] = (
    (115, 82, 68),
    (194, 150, 130),
    (98, 122, 157),
    (87, 108, 67),
    (133, 128, 177),
    (103, 189, 170),
    (214, 126, 44),
    (80, 91, 166),
    (193, 90, 99),
    (94, 60, 108),
    (157, 188, 64),
    (224, 163, 46),
    (56, 61, 150),
    (70, 148, 73),
    (175, 54, 60),
    (231, 199, 31),
    (187, 86, 149),
    (8, 133, 161),
    (243, 243, 242),
    (200, 200, 200),
    (160, 160, 160),
    (122, 122, 121),
    (85, 85, 85),
    (52, 52, 52),
)


def compute_negative_fill_placement(
    camera_loc: Sequence[float],
    target_loc: Sequence[float],
    *,
    side: str = "left",
    distance_m: float = 3.5,
) -> dict[str, tuple[float, float, float]]:
    """Compute off-camera black flag location and look-at Euler facing `target_loc`."""
    cx, cy, _ = float(camera_loc[0]), float(camera_loc[1]), float(camera_loc[2])
    tx, ty, tz = float(target_loc[0]), float(target_loc[1]), float(target_loc[2])
    fx, fy = tx - cx, ty - cy
    horiz = math.hypot(fx, fy)
    if horiz < 1e-5:
        fx, fy = 0.0, 1.0
    else:
        fx, fy = fx / horiz, fy / horiz

    # Camera right = (fy, -fx, 0); left = (-fy, fx, 0)
    sign = -1.0 if side.strip().lower() == "left" else 1.0
    rx, ry = sign * fy, sign * (-fx)
    dist = max(0.5, float(distance_m))
    # Place slightly forward of target perpendicular plane to stay cleanly out of frame
    flag_loc = (tx + rx * dist - fx * 0.4, ty + ry * dist - fy * 0.4, tz)
    flag_rot = compute_look_at_rotation_euler(flag_loc, (tx, ty, tz))
    return {"location_m": flag_loc, "rotation_euler": flag_rot}


LIGHTING_PRESETS: dict[str, dict[str, Any]] = {
    "golden_hour": {
        "sky": {
            "sun_elevation_deg": 17.0,
            "sun_rotation_deg": 228.0,
            "sun_intensity": 1.0,
            "sun_size_deg": 1.15,
            "air_density": 1.45,
            "aerosol_density": 2.15,
            "ozone_density": 1.65,
            "sun_disc": True,
            "strength": 1.05,
        },
        "exterior_ev": -2.05,
        "interior_ev": 0.15,
        "look": "AgX - Punchy",
        "color_balance": ((0.985, 0.996, 1.018), (1.012, 1.000, 0.985), (1.035, 1.008, 0.955)),
        "dual_stage_glare": True,
        "streaks_threshold": 10.0,
        "streaks_strength": 0.18,
        "streaks_count": 6,
        "glare_threshold": 4.5,
        "glare_strength": 0.18,
        "sample_clamp_direct": 12.0,
    },
    "blue_hour_dusk": {
        "sky": {
            "sun_elevation_deg": -1.0,
            "sun_rotation_deg": 258.0,
            "sun_intensity": 0.45,
            "sun_size_deg": 1.50,
            "air_density": 1.60,
            "aerosol_density": 1.05,
            "ozone_density": 3.60,
            "sun_disc": False,
            "strength": 0.30,
        },
        "exterior_ev": -1.10,
        "interior_ev": -0.50,
        "look": "AgX - Punchy",
        "color_balance": ((0.960, 0.975, 1.030), (1.000, 0.995, 1.005), (1.050, 1.005, 0.945)),
        "dual_stage_glare": False,
        "streaks_threshold": 4.0,
        "streaks_strength": 0.0,
        "streaks_count": 4,
        "glare_threshold": 1.8,
        "glare_strength": 0.24,
        "sample_clamp_direct": 10.0,
    },
    "backlit_cinema": {
        "sky": {
            "sun_elevation_deg": 18.5,
            "sun_rotation_deg": 225.0,
            "sun_intensity": 1.35,
            "sun_size_deg": 1.75,
            "air_density": 1.55,
            "aerosol_density": 2.95,
            "ozone_density": 1.50,
            "sun_disc": True,
            "strength": 1.12,
        },
        "exterior_ev": -2.45,
        "interior_ev": 0.10,
        "look": "AgX - Punchy",
        "color_balance": ((0.985, 0.980, 0.990), (1.020, 1.005, 0.985), (1.070, 1.015, 0.935)),
        "dual_stage_glare": True,
        "streaks_threshold": 8.5,
        "streaks_strength": 0.24,
        "streaks_count": 6,
        "glare_threshold": 3.8,
        "glare_strength": 0.24,
        "sample_clamp_direct": 0.0,
    },
    "overcast_soft": {
        "sky": {
            "sun_elevation_deg": 42.0,
            "sun_rotation_deg": 180.0,
            "sun_intensity": 0.35,
            "sun_size_deg": 12.0,
            "air_density": 1.30,
            "aerosol_density": 3.80,
            "ozone_density": 1.20,
            "sun_disc": False,
            "strength": 0.90,
        },
        "exterior_ev": -1.45,
        "interior_ev": 0.45,
        "look": "AgX - Medium High Contrast",
        "color_balance": ((0.990, 0.995, 1.010), (1.000, 1.000, 1.000), (1.010, 1.005, 0.995)),
        "dual_stage_glare": False,
        "streaks_threshold": 5.0,
        "streaks_strength": 0.0,
        "streaks_count": 4,
        "glare_threshold": 4.0,
        "glare_strength": 0.12,
        "sample_clamp_direct": 10.0,
    },
}


def kelvin_to_rgb(kelvin: float) -> tuple[float, float, float]:
    """Convert blackbody temperature in Kelvin (1500..15000) to linear Blender RGB."""
    temp = max(1000.0, min(40000.0, float(kelvin))) / 100.0
    if temp <= 66.0:
        r_srgb = 1.0
        g_srgb = max(0.0, min(1.0, (99.4708025861 * math.log(temp) - 161.1195681661) / 255.0))
        if temp <= 19.0:
            b_srgb = 0.0
        else:
            b_srgb = max(
                0.0, min(1.0, (138.5177312231 * math.log(temp - 10.0) - 305.0447927307) / 255.0)
            )
    else:
        r_srgb = max(0.0, min(1.0, (329.698727446 * ((temp - 60.0) ** -0.1332047592)) / 255.0))
        g_srgb = max(0.0, min(1.0, (288.1221695283 * ((temp - 60.0) ** -0.0755148492)) / 255.0))
        b_srgb = 1.0
    return (srgb_to_linear(r_srgb), srgb_to_linear(g_srgb), srgb_to_linear(b_srgb))


def recommend_camera_exposure_ev(preset: str, *, is_interior: bool = False) -> float:
    """Return physical camera exposure EV calibrated for interior vs exterior vistas."""
    cfg = LIGHTING_PRESETS.get(preset, LIGHTING_PRESETS["golden_hour"])
    return float(cfg["interior_ev"] if is_interior else cfg["exterior_ev"])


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
        # Blender 5.x prefers MULTIPLE_SCATTERING; fallback cleanly to NISHITA / SINGLE_SCATTERING.
        prefer_multi = bool(sky_cfg.get("prefer_multiple_scattering", True))
        enum_order = (
            ("MULTIPLE_SCATTERING", "NISHITA", "SINGLE_SCATTERING")
            if prefer_multi
            else ("NISHITA", "MULTIPLE_SCATTERING", "SINGLE_SCATTERING")
        )
        for sky_enum in enum_order:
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
    aerosol = float(sky_cfg.get("aerosol_density", sky_cfg.get("dust_density", 1.5)))
    if hasattr(sky_tex, "aerosol_density"):
        sky_tex.aerosol_density = aerosol
    if hasattr(sky_tex, "dust_density"):
        sky_tex.dust_density = aerosol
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
    """Configure Layer 1 World ambient sky (solid color or physical multiple-scattering sky)."""
    if lighting_cfg.get("sky_type") in {"nishita", "multiple_scattering"}:
        sky_cfg = dict(lighting_cfg.get("nishita_sky", {}))
        if lighting_cfg.get("sky_type") == "multiple_scattering":
            sky_cfg.setdefault("prefer_multiple_scattering", True)
        return setup_nishita_sky(sky_cfg, scene=scene)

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
    # Avoid double-sun conflict when sky dome sun_disc is active alongside SUN KeyLight
    if str(key_cfg.get("type", "")).upper() == "SUN":
        w_nt = getattr(world, "node_tree", None)
        if w_nt is not None:
            sky_node = find_node_by_type(w_nt, "TEX_SKY")
            if sky_node is not None and hasattr(sky_node, "sun_disc"):
                sky_node.sun_disc = False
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
        loc_m = tuple(float(v) for v in item["location_m"])
        pobj.location = loc_m
        if (
            str(item["type"]).upper() == "AREA"
            and not bool(item.get("allow_glossy_reflection", False))
            and hasattr(pobj, "visible_glossy")
        ):
            pobj.visible_glossy = False
        if "rotation_deg" in item and item["rotation_deg"] is not None:
            pobj.rotation_euler = tuple(math.radians(float(a)) for a in item["rotation_deg"])
        elif "target_m" in item and item["target_m"] is not None:
            pobj.rotation_euler = compute_look_at_rotation_euler(
                loc_m, tuple(float(v) for v in item["target_m"])
            )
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
        if hasattr(rim_obj, "visible_glossy"):
            rim_obj.visible_glossy = False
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
        dust_obj.visible_shadow = False
        dust_mat = bpy.data.materials.new("DustMotes_Mat")
        d_nt = ensure_node_tree(dust_mat)
        bsdf = find_node_by_type(d_nt, "BSDF_PRINCIPLED") or d_nt.nodes.new(
            "ShaderNodeBsdfPrincipled"
        )
        base_col = get_socket(bsdf.inputs, "Base Color")
        alpha_in = get_socket(bsdf.inputs, "Alpha")
        em_col = get_socket(bsdf.inputs, "Emission Color")
        em_str = get_socket(bsdf.inputs, "Emission Strength")
        if base_col is not None:
            base_col.default_value = (1.0, 0.95, 0.85, 1.0)
        if alpha_in is not None:
            alpha_in.default_value = float(atmo.get("dust_alpha", 0.25))
        if em_col is not None:
            em_col.default_value = (1.0, 0.93, 0.78, 1.0)
        if em_str is not None:
            em_str.default_value = float(atmo.get("dust_emission_strength", 0.08))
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


def _configure_glare_node(
    glare_node: Any,
    *,
    glare_type_choices: Sequence[str] = ("FOG_GLOW", "Fog Glow", "BLOOM", "Bloom"),
    threshold: float,
    strength: float,
    streaks: int | None = None,
    size: int = 8,
) -> None:
    type_sock = get_socket(glare_node.inputs, "Type")
    if type_sock is not None:
        for choice in glare_type_choices:
            try:
                type_sock.default_value = choice
                break
            except (TypeError, ValueError):
                continue
    elif hasattr(glare_node, "glare_type"):
        for choice in glare_type_choices:
            try:
                glare_node.glare_type = choice.upper().replace(" ", "_")
                break
            except TypeError:
                continue

    thresh_sock = get_socket(glare_node.inputs, "Highlights Threshold", "Threshold")
    if thresh_sock is not None:
        thresh_sock.default_value = float(threshold)
    elif hasattr(glare_node, "threshold"):
        glare_node.threshold = float(threshold)

    str_sock = get_socket(glare_node.inputs, "Strength")
    if str_sock is not None:
        str_sock.default_value = max(0.0, min(1.0, float(strength)))
    elif hasattr(glare_node, "mix"):
        glare_node.mix = -0.6

    if streaks is not None:
        s_sock = get_socket(glare_node.inputs, "Streaks")
        if s_sock is not None:
            s_sock.default_value = int(streaks)
        elif hasattr(glare_node, "streaks"):
            glare_node.streaks = int(streaks)

    sz_sock = get_socket(glare_node.inputs, "Size")
    if sz_sock is not None:
        with contextlib.suppress(TypeError):
            sz_sock.default_value = int(size)
    elif hasattr(glare_node, "size"):
        with contextlib.suppress(TypeError):
            glare_node.size = int(size)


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
    dual_stage_glare: bool = False,
    streaks_threshold: float = 2.8,
    streaks_strength: float = 0.22,
    streaks_count: int = 6,
    lens_dispersion: float = 0.0,
    enable_gpu: bool = True,
    max_bounces: int = 8,
    diffuse_bounces: int = 4,
    glossy_bounces: int = 4,
    transmission_bounces: int = 8,
    transparent_max_bounces: int = 24,
    volume_bounces: int = 2,
    adaptive_threshold: float = 0.012,
    use_light_tree: bool = True,
    denoising_input_passes: str = "RGB_ALBEDO_NORMAL",
    sample_clamp_direct: float | None = None,
    sample_clamp_indirect: float = 10.0,
    exposure_ev: float | None = None,
    enable_mist_pass: bool = False,
    mist_start_m: float = 5.0,
    mist_depth_m: float = 60.0,
    mist_tint_hex: str = "#B9C9DC",
    mist_strength: float = 0.18,
    enable_halation: bool = False,
    halation_strength: float = 0.14,
    halation_size_px: float = 18.0,
    film_grain_strength: float = 0.0,
    enable_diagnostic_aovs: bool = False,
    look: str | None = None,
    color_balance: tuple[
        tuple[float, float, float],
        tuple[float, float, float],
        tuple[float, float, float],
    ]
    | None = None,
) -> dict[str, Any]:
    """Configure Cycles (GPU, OIDN, AgX, EV) and safe Glare (STREAKS + FOG_GLOW, zero GHOSTS)."""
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
    if exposure_ev is not None and hasattr(target_scene, "view_settings"):
        with contextlib.suppress(TypeError, AttributeError):
            target_scene.view_settings.exposure = float(exposure_ev)

    gpu_info = (
        enable_cycles_gpu(target_scene)
        if enable_gpu
        else {"device": "CPU", "backend": None, "gpu_names": []}
    )

    if hasattr(target_scene, "cycles"):
        target_scene.cycles.samples = samples
        if hasattr(target_scene.cycles, "use_adaptive_sampling"):
            target_scene.cycles.use_adaptive_sampling = True
        if hasattr(target_scene.cycles, "adaptive_threshold"):
            target_scene.cycles.adaptive_threshold = float(adaptive_threshold)
        if hasattr(target_scene.cycles, "use_denoising"):
            target_scene.cycles.use_denoising = True
        if hasattr(target_scene.cycles, "denoiser"):
            with contextlib.suppress(TypeError):
                target_scene.cycles.denoiser = "OPENIMAGEDENOISE"
        if hasattr(target_scene.cycles, "denoising_input_passes"):
            with contextlib.suppress(TypeError):
                target_scene.cycles.denoising_input_passes = str(denoising_input_passes)
        if hasattr(target_scene.cycles, "use_light_tree"):
            target_scene.cycles.use_light_tree = bool(use_light_tree)
        if hasattr(target_scene.cycles, "max_bounces"):
            target_scene.cycles.max_bounces = int(max_bounces)
        if hasattr(target_scene.cycles, "diffuse_bounces"):
            target_scene.cycles.diffuse_bounces = int(diffuse_bounces)
        if hasattr(target_scene.cycles, "glossy_bounces"):
            target_scene.cycles.glossy_bounces = int(glossy_bounces)
        if hasattr(target_scene.cycles, "transmission_bounces"):
            target_scene.cycles.transmission_bounces = int(transmission_bounces)
        if hasattr(target_scene.cycles, "transparent_max_bounces"):
            target_scene.cycles.transparent_max_bounces = int(transparent_max_bounces)
        if hasattr(target_scene.cycles, "volume_bounces"):
            target_scene.cycles.volume_bounces = int(volume_bounces)
        if sample_clamp_direct is not None and hasattr(target_scene.cycles, "sample_clamp_direct"):
            target_scene.cycles.sample_clamp_direct = float(sample_clamp_direct)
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

    diagnostic_aovs: list[str] = []
    if enable_diagnostic_aovs:
        diagnostic_aovs = configure_diagnostic_aovs(target_scene, enable_cryptomatte=True)

    if hasattr(target_scene, "use_nodes"):
        target_scene.use_nodes = True

    def _populate_compositor_tree(tree: Any, *, is_v5_group: bool) -> dict[str, bool]:
        tree.nodes.clear()
        rl = tree.nodes.new("CompositorNodeRLayers")
        last_img = get_socket(rl.outputs, "Image")
        mist_wired = False
        halation_wired = False
        grain_wired = False

        if mist_enabled and mist_strength > 0.0:
            mist_out = get_socket(rl.outputs, "Mist")
            if mist_out is not None and last_img is not None:
                mul_m = tree.nodes.new("ShaderNodeMath")
                # Named so lighting_rig.set_aerial_mist can switch haze per shot.
                mul_m.name = "AerialMistStrength"
                mul_m.operation = "MULTIPLY"
                mul_m.use_clamp = True
                tree.links.new(mist_out, mul_m.inputs[0])
                mul_m.inputs[1].default_value = max(0.0, min(1.0, float(mist_strength)))

                try:
                    mist_mix = tree.nodes.new("ShaderNodeMix")
                    mist_mix.data_type = "RGBA"
                    mist_mix.blend_type = "MIX"
                    m_fac = get_socket(mist_mix.inputs, "Factor_Float", "Factor", "Fac")
                    m_a = get_socket(mist_mix.inputs, "A_Color", "A")
                    m_b = get_socket(mist_mix.inputs, "B_Color", "B")
                    m_res = get_socket(mist_mix.outputs, "Result_Color", "Result")
                except RuntimeError:
                    mist_mix = tree.nodes.new("CompositorNodeMixRGB")
                    mist_mix.blend_type = "MIX"
                    m_fac = get_socket(mist_mix.inputs, "Fac")
                    m_a = mist_mix.inputs[1]
                    m_b = mist_mix.inputs[2]
                    m_res = get_socket(mist_mix.outputs, "Image")

                if m_fac is not None and m_a is not None and m_b is not None and m_res is not None:
                    tree.links.new(mul_m.outputs["Value"], m_fac)
                    tree.links.new(last_img, m_a)
                    m_b.default_value = hex_to_rgba(mist_tint_hex)
                    last_img = m_res
                    mist_wired = True

        def _chain(node: Any) -> None:
            nonlocal last_img
            img_in = get_socket(node.inputs, "Image")
            img_out = get_socket(node.outputs, "Image")
            if last_img and img_in and img_out:
                tree.links.new(last_img, img_in)
                last_img = img_out

        # Safe dual-stage glare: STREAKS + FOG_GLOW only (NEVER GHOSTS dot artifacts)
        if dual_stage_glare and streaks_strength > 0.0:
            g_streaks = tree.nodes.new("CompositorNodeGlare")
            _configure_glare_node(
                g_streaks,
                glare_type_choices=("STREAKS", "Streaks"),
                threshold=streaks_threshold,
                strength=streaks_strength,
                streaks=streaks_count,
            )
            _chain(g_streaks)

        g_glow = tree.nodes.new("CompositorNodeGlare")
        _configure_glare_node(
            g_glow,
            glare_type_choices=("FOG_GLOW", "Fog Glow", "BLOOM", "Bloom"),
            threshold=glare_threshold,
            strength=glare_strength,
            size=8,
        )
        _chain(g_glow)

        cb = tree.nodes.new("CompositorNodeColorBalance")
        if color_balance is not None:
            _configure_color_balance_node(cb, color_balance)
        _chain(cb)

        if lens_dispersion > 0.0:
            with contextlib.suppress(RuntimeError, TypeError):
                ld = tree.nodes.new("CompositorNodeLensdist")
                disp_in = get_socket(ld.inputs, "Dispersion")
                if disp_in is not None:
                    disp_in.default_value = float(lens_dispersion)
                _chain(ld)

        # Warm crimson film halation on highlights > 0.65
        if enable_halation and halation_strength > 0.0 and last_img is not None:
            with contextlib.suppress(RuntimeError, TypeError):
                hl_sub = tree.nodes.new("ShaderNodeVectorMath")
                hl_sub.operation = "SUBTRACT"
                hl_sub.inputs[1].default_value = (0.65, 0.65, 0.65)
                tree.links.new(last_img, hl_sub.inputs[0])

                hl_max = tree.nodes.new("ShaderNodeVectorMath")
                hl_max.operation = "MAXIMUM"
                hl_max.inputs[1].default_value = (0.0, 0.0, 0.0)
                tree.links.new(hl_sub.outputs["Vector"], hl_max.inputs[0])

                blur = tree.nodes.new("CompositorNodeBlur")
                size_in = get_socket(blur.inputs, "Size")
                if size_in is not None:
                    sz = float(halation_size_px)
                    try:
                        size_in.default_value = (sz, sz)
                    except TypeError:
                        size_in.default_value = (sz, sz, 0.0)
                else:
                    if hasattr(blur, "size_x"):
                        blur.size_x = int(halation_size_px)
                    if hasattr(blur, "size_y"):
                        blur.size_y = int(halation_size_px)
                b_img_in = get_socket(blur.inputs, "Image")
                b_img_out = get_socket(blur.outputs, "Image")
                if b_img_in is not None and b_img_out is not None:
                    tree.links.new(hl_max.outputs["Vector"], b_img_in)
                    tint_mul = tree.nodes.new("ShaderNodeVectorMath")
                    tint_mul.operation = "MULTIPLY"
                    tint_mul.inputs[1].default_value = (1.0, 0.28, 0.12)
                    tree.links.new(b_img_out, tint_mul.inputs[0])

                    hal_mix = tree.nodes.new("ShaderNodeMix")
                    hal_mix.data_type = "RGBA"
                    hal_mix.blend_type = "ADD"
                    h_fac = get_socket(hal_mix.inputs, "Factor_Float", "Factor", "Fac")
                    h_a = get_socket(hal_mix.inputs, "A_Color", "A")
                    h_b = get_socket(hal_mix.inputs, "B_Color", "B")
                    h_res = get_socket(hal_mix.outputs, "Result_Color", "Result")
                    if (
                        h_fac is not None
                        and h_a is not None
                        and h_b is not None
                        and h_res is not None
                    ):
                        h_fac.default_value = max(0.0, min(1.0, float(halation_strength)))
                        tree.links.new(last_img, h_a)
                        tree.links.new(tint_mul.outputs["Vector"], h_b)
                        last_img = h_res
                        halation_wired = True

        # Fine film grain overlay
        if film_grain_strength > 0.0 and last_img is not None:
            with contextlib.suppress(RuntimeError, TypeError):
                grain_noise = tree.nodes.new("ShaderNodeTexNoise")
                g_scale = get_socket(grain_noise.inputs, "Scale")
                if g_scale is not None:
                    g_scale.default_value = 280.0
                grain_mix = tree.nodes.new("ShaderNodeMix")
                grain_mix.data_type = "RGBA"
                grain_mix.blend_type = "OVERLAY"
                g_fac = get_socket(grain_mix.inputs, "Factor_Float", "Factor", "Fac")
                g_a = get_socket(grain_mix.inputs, "A_Color", "A")
                g_b = get_socket(grain_mix.inputs, "B_Color", "B")
                g_res = get_socket(grain_mix.outputs, "Result_Color", "Result")
                if g_fac is not None and g_a is not None and g_b is not None and g_res is not None:
                    g_fac.default_value = max(0.0, min(0.5, float(film_grain_strength)))
                    tree.links.new(last_img, g_a)
                    tree.links.new(grain_noise.outputs["Color"], g_b)
                    last_img = g_res
                    grain_wired = True

        out = tree.nodes.new("NodeGroupOutput" if is_v5_group else "CompositorNodeComposite")
        out_in = get_socket(out.inputs, "Image")
        if last_img and out_in:
            tree.links.new(last_img, out_in)
        return {
            "mist_wired": mist_wired,
            "halation_wired": halation_wired,
            "grain_wired": grain_wired,
        }

    compositor_mode = "none"
    comp_flags = {"mist_wired": False, "halation_wired": False, "grain_wired": False}
    if hasattr(target_scene, "compositing_node_group"):
        ng = target_scene.compositing_node_group
        if ng is None:
            ng = bpy.data.node_groups.new(f"{target_scene.name}_Compositor", "CompositorNodeTree")
            target_scene.compositing_node_group = ng
        if hasattr(ng, "interface") and not any(
            getattr(item, "name", "") == "Image" and getattr(item, "in_out", "") == "OUTPUT"
            for item in ng.interface.items_tree
        ):
            ng.interface.new_socket(
                name="Image",
                in_out="OUTPUT",
                socket_type="NodeSocketColor",
            )
        comp_flags = _populate_compositor_tree(ng, is_v5_group=True)
        compositor_mode = "compositing_node_group_v5"
    elif hasattr(target_scene, "node_tree") and target_scene.node_tree is not None:
        comp_flags = _populate_compositor_tree(target_scene.node_tree, is_v5_group=False)
        compositor_mode = "scene_node_tree_v4"

    return {
        "engine": engine,
        "view_transform": view_transform,
        "samples": samples,
        "device": gpu_info["device"],
        "gpu_backend": gpu_info["backend"],
        "mist_pass_enabled": mist_enabled,
        "mist_wired": comp_flags["mist_wired"],
        "halation_wired": comp_flags["halation_wired"],
        "grain_wired": comp_flags["grain_wired"],
        "diagnostic_aovs": diagnostic_aovs,
        "compositor_mode": compositor_mode,
    }


def apply_lighting_preset(
    preset_name: str,
    *,
    scene: Any | None = None,
    is_interior: bool = False,
    sun_elevation_override: float | None = None,
    sun_rotation_override: float | None = None,
    samples: int = 96,
    enable_gpu: bool = True,
) -> dict[str, Any]:
    """Apply a complete physical lighting preset (sky + EV100 + Cycles + safe dual glare)."""
    if preset_name not in LIGHTING_PRESETS:
        raise ValueError(
            f"Unknown lighting preset `{preset_name}`; expected one of {sorted(LIGHTING_PRESETS)}"
        )
    preset = LIGHTING_PRESETS[preset_name]
    sky_cfg = dict(preset["sky"])
    if sun_elevation_override is not None:
        sky_cfg["sun_elevation_deg"] = float(sun_elevation_override)
    if sun_rotation_override is not None:
        sky_cfg["sun_rotation_deg"] = float(sun_rotation_override)

    world = setup_nishita_sky(sky_cfg, scene=scene)
    ev = recommend_camera_exposure_ev(preset_name, is_interior=is_interior)
    cycles_info = configure_cycles_and_compositor(
        scene=scene,
        samples=samples,
        glare_threshold=float(preset["glare_threshold"]),
        glare_strength=float(preset["glare_strength"]),
        dual_stage_glare=bool(preset["dual_stage_glare"]),
        streaks_threshold=float(preset["streaks_threshold"]),
        streaks_strength=float(preset["streaks_strength"]),
        streaks_count=int(preset["streaks_count"]),
        sample_clamp_direct=float(preset["sample_clamp_direct"]),
        exposure_ev=ev,
        look=str(preset["look"]),
        color_balance=preset["color_balance"],
        enable_gpu=enable_gpu,
    )
    return {"preset": preset_name, "world": world.name, "exposure_ev": ev, **cycles_info}


def add_window_light_portals(
    portal_specs: Sequence[dict[str, Any]],
    *,
    collection_name: str = "05_Lights_Cam",
) -> list[str]:
    """Place Cycles Area Light Portals over interior window/door openings to cut noise."""
    import bpy

    col = ensure_collection(collection_name)
    created: list[str] = []
    for spec in portal_specs:
        name = str(spec["name"])
        ldata = bpy.data.lights.new(name, type="AREA")
        ldata.shape = "RECTANGLE"
        sx, sy = spec.get("size_xy_m", (1.8, 1.8))
        ldata.size = float(sx)
        if hasattr(ldata, "size_y"):
            ldata.size_y = float(sy)
        if hasattr(ldata, "is_portal"):
            ldata.is_portal = True
        elif hasattr(ldata, "cycles") and hasattr(ldata.cycles, "is_portal"):
            ldata.cycles.is_portal = True

        lobj = bpy.data.objects.new(name, ldata)
        lobj.location = tuple(float(v) for v in spec["location_m"])
        lobj.rotation_euler = tuple(math.radians(float(a)) for a in spec["rotation_deg"])
        col.objects.link(lobj)
        created.append(lobj.name)
    return created


def apply_light_linking(light_obj: Any, receiver_collection: Any) -> bool:
    """Restrict a light to illuminate only `receiver_collection` via Blender 4/5 Light Linking."""
    ll = getattr(light_obj, "light_linking", None)
    if ll is None or not hasattr(ll, "receiver_collection"):
        return False
    ll.receiver_collection = receiver_collection
    return True


def add_shadow_pocket_practicals(
    practical_specs: Sequence[dict[str, Any]],
    *,
    collection_name: str = "05_Lights_Cam",
) -> list[str]:
    """Create Kelvin-calibrated practical story lights with optional Light Linking."""
    import bpy

    col = ensure_collection(collection_name)
    created: list[str] = []
    for spec in practical_specs:
        ltype = str(spec.get("type", "POINT")).upper()
        ldata = bpy.data.lights.new(str(spec["name"]), type=ltype)
        ldata.energy = float(spec["energy"])
        if "kelvin" in spec and spec["kelvin"] is not None:
            ldata.color = kelvin_to_rgb(float(spec["kelvin"]))
        else:
            ldata.color = hex_to_rgba(str(spec.get("color_hex", "#FFA95C")))[:3]
        if "radius_m" in spec and hasattr(ldata, "shadow_soft_size"):
            ldata.shadow_soft_size = float(spec["radius_m"])
        if ltype == "SPOT":
            if "spot_size_deg" in spec and hasattr(ldata, "spot_size"):
                ldata.spot_size = math.radians(float(spec["spot_size_deg"]))
            if "spot_blend" in spec and hasattr(ldata, "spot_blend"):
                ldata.spot_blend = float(spec["spot_blend"])

        lobj = bpy.data.objects.new(str(spec["name"]), ldata)
        loc_m = tuple(float(v) for v in spec["location_m"])
        lobj.location = loc_m
        if not bool(spec.get("allow_glossy_reflection", False)) and hasattr(lobj, "visible_glossy"):
            lobj.visible_glossy = False
        if "rotation_deg" in spec and spec["rotation_deg"] is not None:
            lobj.rotation_euler = tuple(math.radians(float(a)) for a in spec["rotation_deg"])
        elif "target_m" in spec and spec["target_m"] is not None:
            lobj.rotation_euler = compute_look_at_rotation_euler(
                loc_m, tuple(float(v) for v in spec["target_m"])
            )
        col.objects.link(lobj)

        link_col_name = spec.get("light_link_collection")
        if link_col_name:
            target_col = bpy.data.collections.get(str(link_col_name))
            if target_col is not None:
                apply_light_linking(lobj, target_col)
        created.append(lobj.name)
    return created


def add_radial_volume_fog(
    name: str,
    location: tuple[float, float, float],
    scale: tuple[float, float, float],
    *,
    density_peak: float = 0.012,
    anisotropy: float = 0.75,
    color_hex: str = "#FFE8C2",
    collection_name: str = "06_Atmosphere",
) -> Any:
    """Create a smooth radial-falloff volumetric scatter domain with zero hard cube seams."""
    import bmesh
    import bpy

    col = ensure_collection(collection_name)
    mesh = bpy.data.meshes.new(f"{name}_Mesh")
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0)
    bm.to_mesh(mesh)
    bm.free()

    mat = bpy.data.materials.new(f"{name}_Mat")
    nt = ensure_node_tree(mat)
    for node in list(nt.nodes):
        if getattr(node, "type", None) != "OUTPUT_MATERIAL":
            nt.nodes.remove(node)
    out = find_node_by_type(nt, "OUTPUT_MATERIAL") or nt.nodes.new("ShaderNodeOutputMaterial")

    tcoord = nt.nodes.new("ShaderNodeTexCoord")
    vec_len = nt.nodes.new("ShaderNodeVectorMath")
    vec_len.operation = "LENGTH"
    map_r = nt.nodes.new("ShaderNodeMapRange")
    map_r.clamp = True
    map_r.inputs["From Min"].default_value = 0.0
    map_r.inputs["From Max"].default_value = 0.98
    map_r.inputs["To Min"].default_value = float(density_peak)
    map_r.inputs["To Max"].default_value = 0.0

    vol = nt.nodes.new("ShaderNodeVolumeScatter")
    col_in = get_socket(vol.inputs, "Color")
    ani_in = get_socket(vol.inputs, "Anisotropy")
    den_in = get_socket(vol.inputs, "Density")
    if col_in is not None:
        col_in.default_value = hex_to_rgba(color_hex)
    if ani_in is not None:
        ani_in.default_value = float(anisotropy)

    nt.links.new(tcoord.outputs["Object"], vec_len.inputs[0])
    nt.links.new(vec_len.outputs["Value"], map_r.inputs["Value"])
    if den_in is not None:
        nt.links.new(map_r.outputs["Result"], den_in)
    vol_out = get_socket(vol.outputs, "Volume")
    surf_vol = get_socket(out.inputs, "Volume")
    if vol_out is not None and surf_vol is not None:
        nt.links.new(vol_out, surf_vol)

    obj = bpy.data.objects.new(name, mesh)
    obj.location = location
    obj.scale = scale
    obj.data.materials.append(mat)
    col.objects.link(obj)
    return obj


# ---------------------------------------------------------------------------
# Cinema grip (negative fill, Alpha Gobo, IES), diagnostic AOVs & VFX rig
# ---------------------------------------------------------------------------


def configure_diagnostic_aovs(
    scene: Any | None = None,
    *,
    enable_cryptomatte: bool = True,
) -> list[str]:
    """Enable Cycles diagnostic AOV passes (Albedo, GlossyDirect, Normal, AO, Mist, Cryptomatte)."""
    import bpy

    target_scene = scene if scene is not None else bpy.context.scene
    view_layers = getattr(target_scene, "view_layers", None)
    if not view_layers:
        return []
    vl = view_layers[0]
    enabled: list[str] = []
    for attr in DIAGNOSTIC_AOV_PASSES:
        if "cryptomatte" in attr and not enable_cryptomatte:
            continue
        if hasattr(vl, attr):
            setattr(vl, attr, True)
            enabled.append(attr)
    return enabled


def add_negative_fill_flag(
    name: str,
    target_loc: Sequence[float],
    camera_loc: Sequence[float],
    *,
    side: str = "left",
    distance_m: float = 3.5,
    size_xy_m: tuple[float, float] = (3.2, 2.8),
    visible_glossy: bool = False,
    visible_shadow: bool = False,
    collection_name: str = "05_Lights_Cam",
) -> Any:
    """Spawn off-camera black negative-fill grip flag without shadow/reflection leaks."""
    import bmesh
    import bpy

    xf = compute_negative_fill_placement(camera_loc, target_loc, side=side, distance_m=distance_m)
    col = ensure_collection(collection_name)

    hw, hh = float(size_xy_m[0]) * 0.5, float(size_xy_m[1]) * 0.5
    bm = bmesh.new()
    v0 = bm.verts.new((-hw, -hh, 0.0))
    v1 = bm.verts.new((hw, -hh, 0.0))
    v2 = bm.verts.new((hw, hh, 0.0))
    v3 = bm.verts.new((-hw, hh, 0.0))
    bm.faces.new((v0, v1, v2, v3))

    mesh = bpy.data.meshes.new(f"{name}_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    mat = bpy.data.materials.get(f"{name}_Mat") or bpy.data.materials.new(f"{name}_Mat")
    nt = ensure_node_tree(mat)
    bsdf = find_node_by_type(nt, "BSDF_PRINCIPLED") or nt.nodes.new("ShaderNodeBsdfPrincipled")
    base_in = get_socket(bsdf.inputs, "Base Color")
    rough_in = get_socket(bsdf.inputs, "Roughness")
    spec_in = get_socket(bsdf.inputs, "Specular IOR Level", "Specular")
    if base_in is not None:
        base_in.default_value = (0.01, 0.01, 0.01, 1.0)
    if rough_in is not None:
        rough_in.default_value = 1.0
    if spec_in is not None:
        spec_in.default_value = 0.0
    mesh.materials.append(mat)

    obj = bpy.data.objects.new(name, mesh)
    obj.location = xf["location_m"]
    obj.rotation_euler = xf["rotation_euler"]
    obj.visible_camera = False
    if hasattr(obj, "visible_glossy"):
        obj.visible_glossy = bool(visible_glossy)
    if hasattr(obj, "visible_shadow"):
        obj.visible_shadow = bool(visible_shadow)
    col.objects.link(obj)
    return obj


def add_alpha_gobo_card(
    name: str,
    alpha_image_path: Path,
    light_location: Sequence[float],
    target_location: Sequence[float],
    *,
    distance_from_light_m: float = 1.8,
    size_m: float = 2.5,
    collection_name: str = "06_Atmosphere",
) -> Any:
    """Place a transparent-PNG foliage/lattice shadow gobo between key light and scene target."""
    import bmesh
    import bpy
    from mathutils import Vector

    resolved = alpha_image_path.resolve()
    if not resolved.is_file():
        raise FileNotFoundError(f"Gobo alpha image not found: {resolved}")

    col = ensure_collection(collection_name)
    l_vec = Vector(light_location)
    t_vec = Vector(target_location)
    fwd = (t_vec - l_vec).normalized()
    pos = l_vec + fwd * float(distance_from_light_m)

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.verify()
    half = float(size_m) * 0.5
    corners = (
        (-half, -half, 0.0, 0.0, 0.0),
        (half, -half, 0.0, 1.0, 0.0),
        (half, half, 0.0, 1.0, 1.0),
        (-half, half, 0.0, 0.0, 1.0),
    )
    verts = [bm.verts.new((cx, cy, cz)) for cx, cy, cz, _, _ in corners]
    face = bm.faces.new(verts)
    for loop, (_, _, _, u, v) in zip(face.loops, corners, strict=True):
        loop[uv_layer].uv = (u, v)

    mesh = bpy.data.meshes.new(f"{name}_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    mat = bpy.data.materials.get(f"{name}_Mat") or bpy.data.materials.new(f"{name}_Mat")
    nt = ensure_node_tree(mat)
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(str(resolved), check_existing=True)
    tex.extension = "CLIP"

    transp = nt.nodes.new("ShaderNodeBsdfTransparent")
    opaque = nt.nodes.new("ShaderNodeBsdfDiffuse")
    opaque.inputs["Color"].default_value = (0.02, 0.02, 0.02, 1.0)
    mix = nt.nodes.new("ShaderNodeMixShader")

    alpha_out = get_socket(tex.outputs, "Alpha") or get_socket(tex.outputs, "Color")
    if alpha_out is not None:
        nt.links.new(alpha_out, mix.inputs["Fac"])
    nt.links.new(transp.outputs["BSDF"], mix.inputs[1])
    nt.links.new(opaque.outputs["BSDF"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
    mesh.materials.append(mat)

    obj = bpy.data.objects.new(name, mesh)
    obj.location = (float(pos.x), float(pos.y), float(pos.z))
    obj.rotation_euler = compute_look_at_rotation_euler(
        (pos.x, pos.y, pos.z), (t_vec.x, t_vec.y, t_vec.z)
    )
    obj.visible_camera = False
    col.objects.link(obj)
    return obj


def attach_ies_profile(
    light_obj: Any,
    ies_path: Path,
    *,
    strength: float = 1.0,
) -> Any:
    """Attach an external photometric `.ies` profile to a Cycles light node tree."""
    resolved = ies_path.resolve()
    if not resolved.is_file():
        raise FileNotFoundError(f"IES profile not found: {resolved}")
    ldata = getattr(light_obj, "data", None)
    if ldata is None:
        raise TypeError("`light_obj` must be a Blender LIGHT object.")

    nt = ensure_node_tree(ldata)
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputLight")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (*tuple(ldata.color), 1.0)

    ies = nt.nodes.new("ShaderNodeTexIES")
    ies.mode = "EXTERNAL"
    ies.filepath = str(resolved)
    s_in = get_socket(ies.inputs, "Strength")
    if s_in is not None:
        s_in.default_value = float(strength)

    nt.links.new(ies.outputs["Fac"], em.inputs["Strength"])
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    return ldata


def create_vfx_lookdev_calibration_rig(
    location_m: tuple[float, float, float] = (0.0, 0.0, 0.0),
    *,
    sphere_radius_m: float = 0.14,
    collection_name: str = "05_Lights_Cam",
) -> dict[str, Any]:
    """Create chrome ball, 18% middle-gray ball & 24-patch Macbeth ColorChecker for lookdev."""
    import bmesh
    import bpy

    col = ensure_collection(collection_name)
    lx, ly, lz = (float(v) for v in location_m)
    r = max(0.04, float(sphere_radius_m))

    def _make_ball(
        b_name: str, offset_x: float, metallic: float, rough: float, col_lin: tuple
    ) -> Any:
        mesh = bpy.data.meshes.new(f"{b_name}_Mesh")
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=16, radius=r)
        for f in bm.faces:
            f.smooth = True
        bm.to_mesh(mesh)
        bm.free()

        mat = bpy.data.materials.new(f"{b_name}_Mat")
        nt = ensure_node_tree(mat)
        bsdf = find_node_by_type(nt, "BSDF_PRINCIPLED") or nt.nodes.new("ShaderNodeBsdfPrincipled")
        bsdf.inputs["Base Color"].default_value = col_lin
        bsdf.inputs["Metallic"].default_value = metallic
        bsdf.inputs["Roughness"].default_value = rough
        mesh.materials.append(mat)

        obj = bpy.data.objects.new(b_name, mesh)
        obj.location = (lx + offset_x, ly, lz + r)
        col.objects.link(obj)
        return obj

    chrome = _make_ball("Lookdev_ChromeBall", -r * 1.4, 1.0, 0.01, (0.95, 0.95, 0.95, 1.0))
    gray18 = _make_ball("Lookdev_Gray18Ball", r * 1.4, 0.0, 0.55, (0.18, 0.18, 0.18, 1.0))

    # 24-patch Macbeth ColorChecker (6 cols x 4 rows) seated centered above balls
    bm_board = bmesh.new()
    mesh_board = bpy.data.meshes.new("Lookdev_MacbethBoard_Mesh")
    patch_w = r * 0.48
    gap = r * 0.06
    cell = patch_w + gap
    start_x = -2.5 * cell
    start_z = lz + r * 2.4 + 3.0 * cell

    for idx, (sr, sg, sb) in enumerate(MACBETH_COLORCHECKER_SRGB):
        row = idx // 6
        col_i = idx % 6
        px = lx + start_x + col_i * cell
        pz = start_z - row * cell
        hw = patch_w * 0.5
        v0 = bm_board.verts.new((px - hw, ly, pz - hw))
        v1 = bm_board.verts.new((px + hw, ly, pz - hw))
        v2 = bm_board.verts.new((px + hw, ly, pz + hw))
        v3 = bm_board.verts.new((px - hw, ly, pz + hw))
        face = bm_board.faces.new((v0, v1, v2, v3))
        face.material_index = idx

        pmat = bpy.data.materials.new(f"Macbeth_{idx:02d}")
        p_nt = ensure_node_tree(pmat)
        p_bsdf = find_node_by_type(p_nt, "BSDF_PRINCIPLED") or p_nt.nodes.new(
            "ShaderNodeBsdfPrincipled"
        )
        p_bsdf.inputs["Base Color"].default_value = (
            srgb_to_linear(sr / 255.0),
            srgb_to_linear(sg / 255.0),
            srgb_to_linear(sb / 255.0),
            1.0,
        )
        p_bsdf.inputs["Roughness"].default_value = 0.72
        mesh_board.materials.append(pmat)

    bmesh.ops.recalc_face_normals(bm_board, faces=bm_board.faces)
    bm_board.to_mesh(mesh_board)
    bm_board.free()
    board_obj = bpy.data.objects.new("Lookdev_MacbethBoard", mesh_board)
    col.objects.link(board_obj)

    return {
        "chrome_ball": chrome.name,
        "gray_ball": gray18.name,
        "macbeth_board": board_obj.name,
        "patch_count": len(MACBETH_COLORCHECKER_SRGB),
    }


def setup_twilight_cloud_sky(
    *,
    horizon_hex: str = "#63587A",
    horizon_glow_hex: str = "#8C5E58",
    mid_sky_hex: str = "#223661",
    zenith_hex: str = "#0C142B",
    cloud_hex: str = "#2B3856",
    cloud_highlight_hex: str = "#B97D64",
    cloud_coverage: float = 0.46,
    cloud_scale: float = 2.8,
    strength: float = 1.15,
    scene: Any | None = None,
) -> Any:
    """Build procedural blue-hour twilight sky dome with perspective-receding layered clouds."""
    import bpy

    target_scene = scene if scene is not None else bpy.context.scene
    world = target_scene.world
    if world is None:
        world = bpy.data.worlds.new("TwilightCloudWorld")
        target_scene.world = world

    nt = ensure_node_tree(world)
    for node in list(nt.nodes):
        if getattr(node, "type", None) != "OUTPUT_WORLD":
            nt.nodes.remove(node)
    out = find_node_by_type(nt, "OUTPUT_WORLD") or nt.nodes.new("ShaderNodeOutputWorld")

    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])

    # Sky dome vertical gradient: warm low dusk glow -> indigo mid-sky -> deep zenith
    sky_ramp = nt.nodes.new("ShaderNodeValToRGB")
    s_elts = sky_ramp.color_ramp.elements
    s_elts[0].position = 0.0
    s_elts[0].color = hex_to_rgba(horizon_glow_hex)
    s_elts[1].position = 0.55
    s_elts[1].color = hex_to_rgba(zenith_hex)
    horiz_stop = sky_ramp.color_ramp.elements.new(0.07)
    horiz_stop.color = hex_to_rgba(horizon_hex)
    mid_stop = sky_ramp.color_ramp.elements.new(0.20)
    mid_stop.color = hex_to_rgba(mid_sky_hex)
    nt.links.new(sep.outputs["Z"], sky_ramp.inputs["Fac"])

    # Perspective cloud projection: (X, Y) / max(0.12, Z + 0.08)
    z_lift = nt.nodes.new("ShaderNodeMath")
    z_lift.operation = "ADD"
    nt.links.new(sep.outputs["Z"], z_lift.inputs[0])
    z_lift.inputs[1].default_value = 0.08

    z_clamp = nt.nodes.new("ShaderNodeMath")
    z_clamp.operation = "MAXIMUM"
    nt.links.new(z_lift.outputs["Value"], z_clamp.inputs[0])
    z_clamp.inputs[1].default_value = 0.12

    div_x = nt.nodes.new("ShaderNodeMath")
    div_x.operation = "DIVIDE"
    nt.links.new(sep.outputs["X"], div_x.inputs[0])
    nt.links.new(z_clamp.outputs["Value"], div_x.inputs[1])

    div_y = nt.nodes.new("ShaderNodeMath")
    div_y.operation = "DIVIDE"
    nt.links.new(sep.outputs["Y"], div_y.inputs[0])
    nt.links.new(z_clamp.outputs["Value"], div_y.inputs[1])

    cloud_vec = nt.nodes.new("ShaderNodeCombineXYZ")
    nt.links.new(div_x.outputs["Value"], cloud_vec.inputs["X"])
    nt.links.new(div_y.outputs["Value"], cloud_vec.inputs["Y"])
    cloud_vec.inputs["Z"].default_value = 0.35

    cloud_noise = nt.nodes.new("ShaderNodeTexNoise")
    cloud_noise.inputs["Scale"].default_value = float(cloud_scale)
    cloud_noise.inputs["Detail"].default_value = 8.0
    cloud_noise.inputs["Roughness"].default_value = 0.58
    nt.links.new(cloud_vec.outputs["Vector"], cloud_noise.inputs["Vector"])

    # Dual-octave wispy secondary layer softens geometric edges of primary clouds
    cloud_wisp = nt.nodes.new("ShaderNodeTexNoise")
    cloud_wisp.inputs["Scale"].default_value = float(cloud_scale) * 2.3
    cloud_wisp.inputs["Detail"].default_value = 6.0
    cloud_wisp.inputs["Roughness"].default_value = 0.65
    nt.links.new(cloud_vec.outputs["Vector"], cloud_wisp.inputs["Vector"])

    cloud_blend = nt.nodes.new("ShaderNodeMath")
    cloud_blend.operation = "MULTIPLY"
    nt.links.new(cloud_noise.outputs["Fac"], cloud_blend.inputs[0])
    nt.links.new(cloud_wisp.outputs["Fac"], cloud_blend.inputs[1])

    cloud_shape = nt.nodes.new("ShaderNodeMath")
    cloud_shape.operation = "ADD"
    nt.links.new(cloud_noise.outputs["Fac"], cloud_shape.inputs[0])
    nt.links.new(cloud_blend.outputs["Value"], cloud_shape.inputs[1])

    cloud_norm = nt.nodes.new("ShaderNodeMath")
    cloud_norm.operation = "MULTIPLY"
    nt.links.new(cloud_shape.outputs["Value"], cloud_norm.inputs[0])
    cloud_norm.inputs[1].default_value = 0.66

    # Coverage mask + horizon fade so clouds dissolve gracefully near misty horizon
    cov_lo = max(0.15, min(0.75, 0.88 - float(cloud_coverage) * 0.72))
    cov_range = nt.nodes.new("ShaderNodeMapRange")
    cov_range.clamp = True
    cov_range.inputs["From Min"].default_value = cov_lo
    cov_range.inputs["From Max"].default_value = min(0.95, cov_lo + 0.24)
    nt.links.new(cloud_norm.outputs["Value"], cov_range.inputs["Value"])

    horiz_fade = nt.nodes.new("ShaderNodeMapRange")
    horiz_fade.clamp = True
    horiz_fade.inputs["From Min"].default_value = 0.02
    horiz_fade.inputs["From Max"].default_value = 0.20
    nt.links.new(sep.outputs["Z"], horiz_fade.inputs["Value"])

    cloud_mask = nt.nodes.new("ShaderNodeMath")
    cloud_mask.operation = "MULTIPLY"
    nt.links.new(cov_range.outputs["Result"], cloud_mask.inputs[0])
    nt.links.new(horiz_fade.outputs["Result"], cloud_mask.inputs[1])

    # Blend subtle warm dusk under-lighting near low cloud horizon
    cloud_tint = nt.nodes.new("ShaderNodeMix")
    cloud_tint.data_type = "RGBA"
    nt.links.new(horiz_fade.outputs["Result"], cloud_tint.inputs["Factor"])
    cloud_tint.inputs[6].default_value = hex_to_rgba(cloud_highlight_hex)
    cloud_tint.inputs[7].default_value = hex_to_rgba(cloud_hex)

    sky_final = nt.nodes.new("ShaderNodeMix")
    sky_final.data_type = "RGBA"
    nt.links.new(cloud_mask.outputs["Value"], sky_final.inputs["Factor"])
    nt.links.new(sky_ramp.outputs["Color"], sky_final.inputs[6])
    nt.links.new(cloud_tint.outputs[2], sky_final.inputs[7])

    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Strength"].default_value = float(strength)
    nt.links.new(sky_final.outputs[2], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])
    return world


def add_distant_bokeh_practicals(
    positions_xyz: Sequence[tuple[float, float, float]],
    *,
    color_hex: str = "#FFAA52",
    energy: float = 280.0,
    bulb_radius_m: float = 0.18,
    collection_name: str = "05_Lights_Cam",
) -> list[Any]:
    """Place distant warm streetlamp globes + point lights for out-of-focus bokeh pools."""
    import bmesh
    import bpy

    col = ensure_collection(collection_name)
    created: list[Any] = []
    rgba = hex_to_rgba(color_hex)

    mat = bpy.data.materials.get("Mat_DistantBokehBulb_V6")
    if mat is None:
        mat = bpy.data.materials.new("Mat_DistantBokehBulb_V6")
        nt = ensure_node_tree(mat)
        bsdf = find_node_by_type(nt, "BSDF_PRINCIPLED") or nt.nodes.new("ShaderNodeBsdfPrincipled")
        bsdf.inputs["Base Color"].default_value = rgba
        if "Emission Color" in bsdf.inputs:
            bsdf.inputs["Emission Color"].default_value = rgba
        if "Emission Strength" in bsdf.inputs:
            bsdf.inputs["Emission Strength"].default_value = 28.0

    for idx, (lx, ly, lz) in enumerate(positions_xyz):
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=8, radius=float(bulb_radius_m))
        mesh = bpy.data.meshes.new(f"DistantStreetLamp_Bulb_{idx:02d}_Mesh")
        bm.to_mesh(mesh)
        bm.free()
        mesh.materials.append(mat)
        bulb = bpy.data.objects.new(f"DistantStreetLamp_Bulb_{idx:02d}", mesh)
        bulb.location = (float(lx), float(ly), float(lz))
        bulb.visible_shadow = False
        col.objects.link(bulb)
        created.append(bulb)

        pt_data = bpy.data.lights.new(f"DistantStreetLamp_Pt_{idx:02d}", type="POINT")
        pt_data.color = rgba[:3]
        pt_data.energy = float(energy)
        pt_data.shadow_soft_size = float(bulb_radius_m) * 1.5
        pt_obj = bpy.data.objects.new(f"DistantStreetLamp_Pt_{idx:02d}", pt_data)
        pt_obj.location = (float(lx), float(ly), float(lz) - 0.15)
        col.objects.link(pt_obj)
        created.append(pt_obj)
    return created


def setup_aerial_perspective_haze(
    *,
    clear_radius_m: float = 14.0,
    max_radius_m: float = 160.0,
    max_height_m: float = 45.0,
    base_density: float = 0.0020,
    height_falloff_m: float = 16.0,
    haze_color_hex: str = "#4A5E8A",
    anisotropy: float = 0.52,
    collection_name: str = "06_Atmosphere",
) -> Any:
    """Create distance- & altitude-graded Cycles haze preserving crisp hero foreground contrast."""
    import bmesh
    import bpy

    col = ensure_collection(collection_name)
    r_max = max(24.0, float(max_radius_m))
    h_max = max(12.0, float(max_height_m))

    mesh = bpy.data.meshes.new("AerialPerspectiveHaze_Mesh")
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= 2.0 * r_max
        v.co.y *= 2.0 * r_max
        v.co.z = (v.co.z + 0.5) * h_max
    bm.to_mesh(mesh)
    bm.free()

    mat = bpy.data.materials.new("AerialPerspectiveHaze_Mat")
    nt = ensure_node_tree(mat)
    for node in list(nt.nodes):
        if getattr(node, "type", None) != "OUTPUT_MATERIAL":
            nt.nodes.remove(node)
    out = find_node_by_type(nt, "OUTPUT_MATERIAL") or nt.nodes.new("ShaderNodeOutputMaterial")

    geom = nt.nodes.new("ShaderNodeNewGeometry")
    sep_pos = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(geom.outputs["Position"], sep_pos.inputs["Vector"])

    # Horizontal distance sqrt(X^2 + Y^2) -> 0 inside clear_radius_m, 1 near outer horizon
    comb_xy = nt.nodes.new("ShaderNodeCombineXYZ")
    nt.links.new(sep_pos.outputs["X"], comb_xy.inputs["X"])
    nt.links.new(sep_pos.outputs["Y"], comb_xy.inputs["Y"])
    comb_xy.inputs["Z"].default_value = 0.0

    dist_len = nt.nodes.new("ShaderNodeVectorMath")
    dist_len.operation = "LENGTH"
    nt.links.new(comb_xy.outputs["Vector"], dist_len.inputs[0])

    dist_ramp = nt.nodes.new("ShaderNodeMapRange")
    dist_ramp.clamp = True
    dist_ramp.inputs["From Min"].default_value = max(2.0, float(clear_radius_m))
    dist_ramp.inputs["From Max"].default_value = max(float(clear_radius_m) + 8.0, r_max * 0.65)
    dist_ramp.inputs["To Min"].default_value = 0.0
    dist_ramp.inputs["To Max"].default_value = 1.0
    nt.links.new(dist_len.outputs["Value"], dist_ramp.inputs["Value"])

    # Soft height decay so elevated hills/roofs keep clear twilight silhouettes
    h_decay = nt.nodes.new("ShaderNodeMapRange")
    h_decay.clamp = True
    h_decay.inputs["From Min"].default_value = 0.0
    h_decay.inputs["From Max"].default_value = max(4.0, float(height_falloff_m))
    h_decay.inputs["To Min"].default_value = 1.0
    h_decay.inputs["To Max"].default_value = 0.25
    nt.links.new(sep_pos.outputs["Z"], h_decay.inputs["Value"])

    fac_mul = nt.nodes.new("ShaderNodeMath")
    fac_mul.operation = "MULTIPLY"
    nt.links.new(dist_ramp.outputs["Result"], fac_mul.inputs[0])
    nt.links.new(h_decay.outputs["Result"], fac_mul.inputs[1])

    den_mul = nt.nodes.new("ShaderNodeMath")
    den_mul.operation = "MULTIPLY"
    den_mul.inputs[1].default_value = max(0.0, float(base_density))
    nt.links.new(fac_mul.outputs["Value"], den_mul.inputs[0])

    vol = nt.nodes.new("ShaderNodeVolumeScatter")
    col_in = get_socket(vol.inputs, "Color")
    ani_in = get_socket(vol.inputs, "Anisotropy")
    den_in = get_socket(vol.inputs, "Density")
    if col_in is not None:
        col_in.default_value = hex_to_rgba(haze_color_hex)
    if ani_in is not None:
        ani_in.default_value = float(anisotropy)
    if den_in is not None:
        nt.links.new(den_mul.outputs["Value"], den_in)

    vol_out = get_socket(vol.outputs, "Volume")
    surf_vol = get_socket(out.inputs, "Volume")
    if vol_out is not None and surf_vol is not None:
        nt.links.new(vol_out, surf_vol)

    obj = bpy.data.objects.new("AerialPerspectiveHaze", mesh)
    obj.data.materials.append(mat)
    col.objects.link(obj)
    return obj
