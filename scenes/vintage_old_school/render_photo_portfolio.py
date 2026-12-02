"""Render a curated 16-angle high-res photography portfolio from `scene_master.blend`.

Designed around 4 distinct photographic series (1600x1066 3:2, Cycles OPTIX + AgX Punchy):
- Series A (Shots 01-05): Backlit golden-hour halo, rim-light & sunstar flare portraits
- Series B (Shots 06-09): Nostalgic classroom & corridor storytelling close-ups (shallow DoF + dusk)
- Series C (Shots 10-13): Architectural & 1980s old-county street-life portraits
- Series D (Shots 14-16): Grand aerial schoolyard & forested mountain-basin vistas

Usage (headless Blender 5.1+):
    blender --background --python scenes/vintage_old_school/render_photo_portfolio.py -- --shots all
"""

from __future__ import annotations

import argparse
import contextlib
import math
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from blender_lib._compat import ensure_node_tree, get_socket  # noqa: E402
from blender_lib.lighting_env import (  # noqa: E402
    configure_cycles_and_compositor,
    ensure_collection,
    setup_nishita_sky,
)

SCENE_DIR = Path(__file__).resolve().parent
MASTER_BLEND = SCENE_DIR / "scene_master.blend"
DEFAULT_OUT_DIR = Path(
    r"C:\Users\Legion\.gemini\antigravity\brain\c6a9fe77-8f69-49f3-9ac0-394240340dc1\scratch\photo_portfolio"
)

SHOTS: list[dict[str, Any]] = [
    # ------------------------------------------------------------------
    # Series A: Backlit Golden-Hour Halo & Rim-Light (逆光光晕大片)
    # ------------------------------------------------------------------
    {
        "index": 1,
        "slug": "01_backlit_curtain_sunbeam_halo",
        "series": "A_backlit_halo",
        "title": "Backlit Curtain & Sunbeam Halo",
        "is_interior": True,
        "loc": (1.85, -0.35, 1.05),
        "target": (-3.75, -1.85, 2.35),
        "lens_mm": 36.0,
        "exposure": 0.25,
        "dof_fstop": 3.5,
        "focus_point": (-3.55, -1.65, 1.95),
        "glare_profile": "backlit",
        "godray_box": True,
        "sun_override": {
            "sun_elevation_deg": 21.5,
            "sun_rotation_deg": 252.0,
            "sun_intensity": 1.65,
            "sun_size_deg": 1.85,
            "sun_disc": True,
            "air_density": 1.50,
            "dust_density": 3.00,
            "ozone_density": 1.45,
            "strength": 1.25,
        },
    },
    {
        "index": 2,
        "slug": "02_backlit_sycamore_canopy_flare",
        "series": "A_backlit_halo",
        "title": "Backlit Sycamore Canopy Flare",
        "is_interior": False,
        "loc": (-4.60, 5.20, 1.55),
        "target": (-10.00, -1.20, 4.20),
        "lens_mm": 28.0,
        "exposure": -2.35,
        "dof_fstop": None,
        "focus_point": None,
        "glare_profile": "backlit",
        "sun_override": {
            "sun_elevation_deg": 15.5,
            "sun_rotation_deg": 221.0,
            "sun_intensity": 1.35,
            "sun_size_deg": 1.75,
            "sun_disc": True,
            "air_density": 1.55,
            "dust_density": 2.95,
            "ozone_density": 1.50,
            "strength": 1.12,
        },
    },
    {
        "index": 3,
        "slug": "03_backlit_red_flag_sunset_rim",
        "series": "A_backlit_halo",
        "title": "Backlit Red Flag Sunset Rim",
        "is_interior": False,
        "frame_no": 18,
        "loc": (4.60, -12.40, 1.48),
        "target": (-4.50, -9.80, 6.95),
        "lens_mm": 36.0,
        "exposure": -2.35,
        "dof_fstop": None,
        "focus_point": None,
        "glare_profile": "backlit",
        "sun_override": {
            "sun_elevation_deg": 18.8,
            "sun_rotation_deg": 284.0,
            "sun_intensity": 1.40,
            "sun_size_deg": 1.75,
            "sun_disc": True,
            "air_density": 1.55,
            "dust_density": 2.95,
            "ozone_density": 1.50,
            "strength": 1.12,
        },
    },
    {
        "index": 4,
        "slug": "04_backlit_basketball_courtyard_halo",
        "series": "A_backlit_halo",
        "title": "Backlit Basketball Hoop & Courtyard Halo",
        "is_interior": False,
        "loc": (-5.90, -10.40, 1.95),
        "target": (-13.60, -15.60, 4.90),
        "lens_mm": 30.0,
        "exposure": -2.30,
        "dof_fstop": None,
        "focus_point": None,
        "glare_profile": "backlit",
        "sun_override": {
            "sun_elevation_deg": 17.5,
            "sun_rotation_deg": 236.0,
            "sun_intensity": 1.35,
            "sun_size_deg": 1.75,
            "sun_disc": True,
            "air_density": 1.55,
            "dust_density": 2.95,
            "ozone_density": 1.50,
            "strength": 1.12,
        },
    },
    {
        "index": 5,
        "slug": "05_backlit_old_street_silhouettes",
        "series": "A_backlit_halo",
        "title": "Backlit Old Street Silhouettes",
        "is_interior": False,
        "loc": (11.50, -27.60, 1.42),
        "target": (-18.00, -28.60, 4.20),
        "lens_mm": 42.0,
        "exposure": -2.35,
        "dof_fstop": None,
        "focus_point": None,
        "glare_profile": "backlit",
        "sun_override": {
            "sun_elevation_deg": 13.8,
            "sun_rotation_deg": 266.5,
            "sun_intensity": 1.35,
            "sun_size_deg": 1.70,
            "sun_disc": True,
            "air_density": 1.60,
            "dust_density": 3.10,
            "ozone_density": 1.45,
            "strength": 1.12,
        },
    },
    # ------------------------------------------------------------------
    # Series B: Nostalgic Interior & Storytelling Close-Ups (室内静物)
    # ------------------------------------------------------------------
    {
        "index": 6,
        "slug": "06_classroom_lectern_globe_bokeh",
        "series": "B_interior_story",
        "title": "Lectern Globe & Chalkboard Bokeh",
        "is_interior": True,
        "loc": (-1.35, 1.55, 1.38),
        "target": (0.35, 3.55, 1.32),
        "lens_mm": 52.0,
        "exposure": 0.05,
        "dof_fstop": 2.8,
        "focus_point": (0.10, 3.48, 1.30),
        "glare_profile": "standard",
    },
    {
        "index": 7,
        "slug": "07_classroom_blue_hour_twilight",
        "series": "B_interior_story",
        "title": "Blue-Hour Twilight Pendant Study",
        "is_interior": False,
        "loc": (2.85, -3.55, 1.48),
        "target": (-0.85, 3.45, 1.42),
        "lens_mm": 30.0,
        "exposure": -0.45,
        "dof_fstop": None,
        "focus_point": None,
        "glare_profile": "warm_lamps",
        "dusk_mode": True,
    },
    {
        "index": 8,
        "slug": "08_corridor_wash_trough_stairwell",
        "series": "B_interior_story",
        "title": "Corridor Ceramic Trough & Stairwell",
        "is_interior": True,
        "loc": (4.28, -0.45, 1.28),
        "target": (5.25, 3.15, 1.05),
        "lens_mm": 36.0,
        "exposure": 0.15,
        "dof_fstop": 3.5,
        "focus_point": (5.50, 2.40, 0.90),
        "glare_profile": "standard",
    },
    {
        "index": 9,
        "slug": "09_classroom_reverse_desks_fan",
        "series": "B_interior_story",
        "title": "Classroom Desks, Map & Standing Fan",
        "is_interior": True,
        "loc": (-2.55, -3.55, 1.48),
        "target": (1.45, 3.95, 1.52),
        "lens_mm": 30.0,
        "exposure": 0.10,
        "dof_fstop": None,
        "focus_point": None,
        "glare_profile": "standard",
    },
    # ------------------------------------------------------------------
    # Series C: Architectural & Street-Life Portraits (建筑市井)
    # ------------------------------------------------------------------
    {
        "index": 10,
        "slug": "10_tuck_shop_warm_counter_portrait",
        "series": "C_street_architecture",
        "title": "Sunlight Tuck Shop & Freezer Cart",
        "is_interior": False,
        "loc": (3.20, -26.80, 1.62),
        "target": (-1.80, -33.60, 1.75),
        "lens_mm": 34.0,
        "exposure": -2.00,
        "dof_fstop": 4.0,
        "focus_point": (-2.20, -33.50, 1.60),
        "glare_profile": "standard",
    },
    {
        "index": 11,
        "slug": "11_alley_house_porch_lantern_tea",
        "series": "C_street_architecture",
        "title": "East Alley House Porch & Lantern",
        "is_interior": False,
        "loc": (12.20, -12.80, 1.62),
        "target": (17.80, -6.60, 1.85),
        "lens_mm": 38.0,
        "exposure": -2.00,
        "dof_fstop": 3.5,
        "focus_point": (17.50, -6.80, 1.70),
        "glare_profile": "standard",
    },
    {
        "index": 12,
        "slug": "12_newsstand_payphone_school_wall",
        "series": "C_street_architecture",
        "title": "People Newsstand, Payphone & School Gate",
        "is_interior": False,
        "loc": (-5.00, -29.80, 1.65),
        "target": (-11.60, -21.20, 2.25),
        "lens_mm": 32.0,
        "exposure": -2.05,
        "dof_fstop": 4.5,
        "focus_point": (-11.60, -21.50, 2.00),
        "glare_profile": "standard",
    },
    {
        "index": 13,
        "slug": "13_apartment_balconies_solar_roof",
        "series": "C_street_architecture",
        "title": "Red-Brick Apartment Balconies & Solar Roof",
        "is_interior": False,
        "loc": (-12.50, -24.50, 3.85),
        "target": (-22.20, -35.80, 7.20),
        "lens_mm": 42.0,
        "exposure": -2.10,
        "dof_fstop": None,
        "focus_point": None,
        "glare_profile": "standard",
    },
    # ------------------------------------------------------------------
    # Series D: Grand Mountain-Basin Vistas & Aerials (山城多维全景)
    # ------------------------------------------------------------------
    {
        "index": 14,
        "slug": "14_aerial_campus_courtyard_birdseye",
        "series": "D_basin_panoramas",
        "title": "Campus Courtyard High Bird's-Eye",
        "is_interior": False,
        "loc": (20.50, -24.00, 17.50),
        "target": (-6.50, -6.00, 2.20),
        "lens_mm": 28.0,
        "exposure": -2.15,
        "dof_fstop": None,
        "focus_point": None,
        "glare_profile": "standard",
    },
    {
        "index": 15,
        "slug": "15_county_town_watertower_skyline",
        "series": "D_basin_panoramas",
        "title": "County Watertower & Smokestack Skyline",
        "is_interior": False,
        "loc": (8.00, -48.00, 19.00),
        "target": (-62.00, -22.00, 18.00),
        "lens_mm": 40.0,
        "exposure": -2.15,
        "dof_fstop": None,
        "focus_point": None,
        "glare_profile": "standard",
        "chimney_steam": True,
    },
    {
        "index": 16,
        "slug": "16_mountain_basin_golden_panorama",
        "series": "D_basin_panoramas",
        "title": "Southwest Ridge Mountain-Basin Panorama",
        "is_interior": False,
        "loc": (-46.00, -82.00, 29.00),
        "target": (-2.00, -6.00, 16.50),
        "lens_mm": 22.0,
        "exposure": -2.15,
        "dof_fstop": None,
        "focus_point": None,
        "glare_profile": "standard",
    },
]


def _parse_args() -> argparse.Namespace:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(description="Render 16-angle photography portfolio stills.")
    parser.add_argument("--shots", default="all", help="Comma-separated 1-based shot IDs or 'all'.")
    parser.add_argument("--width", type=int, default=1600, help="Render width (default 1600).")
    parser.add_argument("--height", type=int, default=1066, help="Render height (default 1066).")
    parser.add_argument("--samples", type=int, default=80, help="Cycles samples per still.")
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR, help="Output folder.")
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Re-render stills even if target PNG already exists.",
    )
    return parser.parse_args(argv)


def _set_glare_params(
    glare_node: Any,
    *,
    type_choices: tuple[str, ...],
    threshold: float,
    strength: float,
    streaks: int | None = None,
    fade: float | None = None,
    size: int | None = None,
    angle_offset_rad: float | None = None,
) -> None:
    """Configure CompositorNodeGlare defensively across Blender 4.x and 5.x sockets."""
    type_sock = get_socket(glare_node.inputs, "Type")
    if type_sock is not None:
        for choice in type_choices:
            try:
                type_sock.default_value = choice
                break
            except (TypeError, ValueError):
                continue
    elif hasattr(glare_node, "glare_type"):
        for choice in type_choices:
            with contextlib.suppress(TypeError):
                glare_node.glare_type = choice
                break

    thresh_sock = get_socket(glare_node.inputs, "Highlights Threshold", "Threshold")
    if thresh_sock is not None:
        thresh_sock.default_value = float(threshold)
    elif hasattr(glare_node, "threshold"):
        glare_node.threshold = float(threshold)

    str_sock = get_socket(glare_node.inputs, "Strength")
    if str_sock is not None:
        str_sock.default_value = max(0.0, min(1.0, float(strength)))
    elif hasattr(glare_node, "mix"):
        glare_node.mix = max(-1.0, min(1.0, (2.0 * float(strength)) - 1.0))

    if streaks is not None:
        s_sock = get_socket(glare_node.inputs, "Streaks")
        if s_sock is not None:
            s_sock.default_value = int(streaks)
        elif hasattr(glare_node, "streaks"):
            glare_node.streaks = int(streaks)

    if fade is not None:
        f_sock = get_socket(glare_node.inputs, "Fade")
        if f_sock is not None:
            f_sock.default_value = float(fade)
        elif hasattr(glare_node, "fade"):
            glare_node.fade = float(fade)

    if size is not None:
        sz_sock = get_socket(glare_node.inputs, "Size")
        if sz_sock is not None:
            sz_sock.default_value = int(size)
        elif hasattr(glare_node, "size"):
            glare_node.size = int(size)

    if angle_offset_rad is not None:
        ao_sock = get_socket(glare_node.inputs, "Angle Offset")
        if ao_sock is not None:
            ao_sock.default_value = float(angle_offset_rad)
        elif hasattr(glare_node, "angle_offset"):
            glare_node.angle_offset = float(angle_offset_rad)


def _apply_compositor_profile(scene: Any, profile: str) -> None:
    """Rebuild Blender 5.x compositing_node_group for standard, backlit, or warm_lamps."""
    import bpy

    if not hasattr(scene, "compositing_node_group"):
        return

    ng = scene.compositing_node_group
    if ng is None:
        ng = bpy.data.node_groups.new(f"{scene.name}_PortfolioComp", "CompositorNodeTree")
        scene.compositing_node_group = ng

    ng.nodes.clear()
    if hasattr(ng, "interface") and not any(
        getattr(item, "name", "") == "Image" and getattr(item, "in_out", "") == "OUTPUT"
        for item in ng.interface.items_tree
    ):
        ng.interface.new_socket(name="Image", in_out="OUTPUT", socket_type="NodeSocketColor")

    rl = ng.nodes.new("CompositorNodeRLayers")
    cb = ng.nodes.new("CompositorNodeColorBalance")
    with contextlib.suppress(AttributeError, TypeError):
        cb.correction_method = "LIFT_GAMMA_GAIN"
    out = ng.nodes.new("NodeGroupOutput")

    last_img = get_socket(rl.outputs, "Image")

    if profile == "backlit":
        glare_streaks = ng.nodes.new("CompositorNodeGlare")
        _set_glare_params(
            glare_streaks,
            type_choices=("STREAKS", "Streaks"),
            threshold=2.6,
            strength=0.28,
            streaks=6,
            fade=0.88,
            angle_offset_rad=math.radians(18.0),
        )
        glare_glow = ng.nodes.new("CompositorNodeGlare")
        _set_glare_params(
            glare_glow,
            type_choices=("FOG_GLOW", "Fog Glow", "BLOOM", "Bloom"),
            threshold=1.00,
            strength=0.48,
            size=8,
        )
        if last_img and get_socket(glare_streaks.inputs, "Image"):
            ng.links.new(last_img, get_socket(glare_streaks.inputs, "Image"))
            last_img = get_socket(glare_streaks.outputs, "Image")
        if last_img and get_socket(glare_glow.inputs, "Image"):
            ng.links.new(last_img, get_socket(glare_glow.inputs, "Image"))
            last_img = get_socket(glare_glow.outputs, "Image")
        grade = ((0.990, 0.985, 0.980), (1.020, 1.005, 0.985), (1.060, 1.015, 0.940))
    elif profile == "warm_lamps":
        glare_glow = ng.nodes.new("CompositorNodeGlare")
        _set_glare_params(
            glare_glow,
            type_choices=("FOG_GLOW", "Fog Glow", "BLOOM", "Bloom"),
            threshold=0.95,
            strength=0.38,
            size=7,
        )
        if last_img and get_socket(glare_glow.inputs, "Image"):
            ng.links.new(last_img, get_socket(glare_glow.inputs, "Image"))
            last_img = get_socket(glare_glow.outputs, "Image")
        grade = ((0.960, 0.980, 1.040), (0.990, 1.000, 1.020), (1.040, 1.000, 0.950))
    else:
        glare_glow = ng.nodes.new("CompositorNodeGlare")
        _set_glare_params(
            glare_glow,
            type_choices=("FOG_GLOW", "Fog Glow", "BLOOM", "Bloom"),
            threshold=1.35,
            strength=0.22,
            size=7,
        )
        if last_img and get_socket(glare_glow.inputs, "Image"):
            ng.links.new(last_img, get_socket(glare_glow.inputs, "Image"))
            last_img = get_socket(glare_glow.outputs, "Image")
        grade = ((0.990, 0.994, 1.008), (1.008, 1.000, 0.990), (1.025, 1.004, 0.965))

    for attr_name, sock_name, rgb in zip(
        ("lift", "gamma", "gain"), ("Lift", "Gamma", "Gain"), grade, strict=True
    ):
        rgb3 = (float(rgb[0]), float(rgb[1]), float(rgb[2]))
        rgba = (*rgb3, 1.0)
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

    cb_in = get_socket(cb.inputs, "Image")
    cb_out = get_socket(cb.outputs, "Image")
    out_in = get_socket(out.inputs, "Image")
    if last_img and cb_in:
        ng.links.new(last_img, cb_in)
    if cb_out and out_in:
        ng.links.new(cb_out, out_in)


def _capture_baseline_sky(scene: Any) -> dict[str, Any]:
    """Read current Nishita Sky & World Background parameters so each shot resets cleanly."""
    baseline: dict[str, Any] = {
        "sun_elevation_deg": 16.5,
        "sun_rotation_deg": 228.0,
        "sun_intensity": 0.92,
        "sun_size_deg": 1.15,
        "sun_disc": True,
        "air_density": 1.45,
        "dust_density": 2.15,
        "ozone_density": 1.65,
        "strength": 1.05,
        "golden_bounce_energy": 28.0,
    }
    world = getattr(scene, "world", None)
    nt = getattr(world, "node_tree", None) if world is not None else None
    if nt is not None:
        for node in nt.nodes:
            if getattr(node, "type", None) == "TEX_SKY":
                if hasattr(node, "sun_elevation"):
                    baseline["sun_elevation_deg"] = math.degrees(float(node.sun_elevation))
                if hasattr(node, "sun_rotation"):
                    baseline["sun_rotation_deg"] = math.degrees(float(node.sun_rotation))
                if hasattr(node, "sun_intensity"):
                    baseline["sun_intensity"] = float(node.sun_intensity)
                if hasattr(node, "sun_size"):
                    baseline["sun_size_deg"] = math.degrees(float(node.sun_size))
                if hasattr(node, "sun_disc"):
                    baseline["sun_disc"] = bool(node.sun_disc)
                if hasattr(node, "air_density"):
                    baseline["air_density"] = float(node.air_density)
                if hasattr(node, "dust_density"):
                    baseline["dust_density"] = float(node.dust_density)
                elif hasattr(node, "aerosol_density"):
                    baseline["dust_density"] = float(node.aerosol_density)
                if hasattr(node, "ozone_density"):
                    baseline["ozone_density"] = float(node.ozone_density)
            elif getattr(node, "type", None) == "BACKGROUND":
                str_sock = get_socket(node.inputs, "Strength")
                if str_sock is not None:
                    baseline["strength"] = float(str_sock.default_value)
    import bpy

    bounce = bpy.data.lights.get("Golden_Classroom_Bounce")
    if bounce is not None:
        baseline["golden_bounce_energy"] = float(bounce.energy)
    return baseline


def _create_temp_dusk_lights() -> list[Any]:
    """Create temporary dusk practical pendant spotlights & cobalt window fill."""
    import bpy

    col = ensure_collection("99_Portfolio_Temp")
    created: list[Any] = []
    for name, loc, energy in (
        ("Portfolio_Dusk_Lamp_L", (-1.55, 2.25, 2.50), 340.0),
        ("Portfolio_Dusk_Lamp_R", (1.65, 2.25, 2.50), 340.0),
        ("Portfolio_Dusk_Lamp_Center", (0.0, -0.80, 2.55), 180.0),
    ):
        ld = bpy.data.lights.new(name, type="SPOT")
        ld.energy = energy
        ld.color = (1.0, 0.62, 0.24)
        ld.spot_size = math.radians(115.0)
        ld.spot_blend = 0.45
        ld.shadow_soft_size = 0.12
        lo = bpy.data.objects.new(name, ld)
        lo.location = loc
        col.objects.link(lo)
        created.append(lo)

    fw_data = bpy.data.lights.new("Portfolio_Dusk_FrontGlow", type="POINT")
    fw_data.energy = 55.0
    fw_data.shadow_soft_size = 0.35
    fw_data.color = (1.0, 0.72, 0.36)
    fw_obj = bpy.data.objects.new("Portfolio_Dusk_FrontGlow", fw_data)
    fw_obj.location = (0.2, 3.55, 2.45)
    col.objects.link(fw_obj)
    created.append(fw_obj)

    sky_data = bpy.data.lights.new("Portfolio_Dusk_BlueWindow", type="AREA")
    sky_data.energy = 24.0
    sky_data.size = 3.8
    sky_data.color = (0.26, 0.48, 1.0)
    sky_obj = bpy.data.objects.new("Portfolio_Dusk_BlueWindow", sky_data)
    sky_obj.location = (-3.3, 1.0, 2.0)
    sky_obj.rotation_euler = (0.0, math.radians(-90.0), 0.0)
    col.objects.link(sky_obj)
    created.append(sky_obj)
    return created


def _create_temp_chimney_steam() -> list[Any]:
    """Spawn 4 soft radial-falloff volumetric steam puffs above the county smokestack."""
    import bmesh
    import bpy

    col = ensure_collection("99_Portfolio_Temp")
    mat = bpy.data.materials.new("Portfolio_Steam_Mat")
    nt = ensure_node_tree(mat)
    for node in list(nt.nodes):
        if getattr(node, "type", None) != "OUTPUT_MATERIAL":
            nt.nodes.remove(node)
    out = next(
        (n for n in nt.nodes if getattr(n, "type", None) == "OUTPUT_MATERIAL"),
        nt.nodes.new("ShaderNodeOutputMaterial"),
    )
    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    vec_len = nt.nodes.new("ShaderNodeVectorMath")
    vec_len.operation = "LENGTH"
    map_r = nt.nodes.new("ShaderNodeMapRange")
    map_r.clamp = True
    map_r.inputs["From Min"].default_value = 0.0
    map_r.inputs["From Max"].default_value = 0.98
    map_r.inputs["To Min"].default_value = 0.065
    map_r.inputs["To Max"].default_value = 0.0
    vol = nt.nodes.new("ShaderNodeVolumeScatter")
    vol.inputs["Color"].default_value = (0.94, 0.93, 0.90, 1.0)
    vol.inputs["Anisotropy"].default_value = 0.45

    nt.links.new(tex_coord.outputs["Object"], vec_len.inputs[0])
    nt.links.new(vec_len.outputs["Value"], map_r.inputs["Value"])
    nt.links.new(map_r.outputs["Result"], vol.inputs["Density"])
    nt.links.new(vol.outputs["Volume"], out.inputs["Volume"])

    objs: list[Any] = []
    for idx, (dx, dy, dz, sx, sy, sz) in enumerate(
        (
            (-78.0, -24.0, 26.8, 1.5, 1.4, 1.8),
            (-77.4, -23.5, 28.0, 2.2, 1.8, 2.1),
            (-76.5, -22.7, 29.4, 2.9, 2.3, 2.5),
            (-75.4, -21.8, 30.8, 3.6, 2.7, 2.8),
            (-74.0, -20.7, 32.2, 4.3, 3.1, 3.0),
            (-72.5, -19.5, 33.4, 4.9, 3.4, 3.2),
        )
    ):
        mesh = bpy.data.meshes.new(f"Portfolio_Steam_{idx}_mesh")
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0)
        bm.to_mesh(mesh)
        bm.free()
        obj = bpy.data.objects.new(f"Portfolio_Steam_{idx}", mesh)
        obj.location = (dx, dy, dz)
        obj.scale = (sx, sy, sz)
        obj.data.materials.append(mat)
        col.objects.link(obj)
        objs.append(obj)
    return objs


def _create_temp_godray_box() -> list[Any]:
    """Create a subtle golden volumetric Tyndall domain box in the classroom."""
    import bmesh
    import bpy

    col = ensure_collection("99_Portfolio_Temp")
    mesh = bpy.data.meshes.new("Portfolio_GodRayBox_mesh")
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bm.to_mesh(mesh)
    bm.free()

    mat = bpy.data.materials.new("Portfolio_GodRay_Mat")
    nt = ensure_node_tree(mat)
    for node in list(nt.nodes):
        if getattr(node, "type", None) != "OUTPUT_MATERIAL":
            nt.nodes.remove(node)
    out = next(
        (n for n in nt.nodes if getattr(n, "type", None) == "OUTPUT_MATERIAL"),
        nt.nodes.new("ShaderNodeOutputMaterial"),
    )
    vol = nt.nodes.new("ShaderNodeVolumeScatter")
    vol.inputs["Color"].default_value = (1.0, 0.88, 0.68, 1.0)
    vol.inputs["Density"].default_value = 0.011
    vol.inputs["Anisotropy"].default_value = 0.78
    nt.links.new(vol.outputs["Volume"], out.inputs["Volume"])

    obj = bpy.data.objects.new("Portfolio_GodRayBox", mesh)
    obj.location = (-0.2, 0.0, 1.65)
    obj.scale = (6.6, 8.6, 3.1)
    obj.data.materials.append(mat)
    col.objects.link(obj)
    return [obj]


def _cleanup_temp_objects(objs: list[Any]) -> None:
    import bpy

    for obj in objs:
        data = getattr(obj, "data", None)
        with contextlib.suppress(RuntimeError, ReferenceError):
            bpy.data.objects.remove(obj, do_unlink=True)
        if data is not None and getattr(data, "users", 0) == 0:
            if isinstance(data, bpy.types.Mesh):
                bpy.data.meshes.remove(data)
            elif isinstance(data, bpy.types.Light):
                bpy.data.lights.remove(data)


def _orient_portfolio_camera(cam_obj: Any, shot: dict[str, Any]) -> None:
    from mathutils import Vector

    loc = Vector(shot["loc"])
    tgt = Vector(shot["target"])
    cam_obj.constraints.clear()
    cam_obj.animation_data_clear()
    cam_obj.location = loc
    cam_obj.rotation_mode = "XYZ"
    cam_obj.rotation_euler = (tgt - loc).to_track_quat("-Z", "Y").to_euler("XYZ")
    cam_obj.data.lens = float(shot["lens_mm"])
    cam_obj.data.sensor_width = 36.0
    cam_obj.data.clip_start = 0.05
    cam_obj.data.clip_end = 1500.0

    dof_fstop = shot.get("dof_fstop")
    if dof_fstop is not None:
        focus_pt = Vector(shot.get("focus_point") or shot["target"])
        cam_obj.data.dof.use_dof = True
        cam_obj.data.dof.aperture_fstop = float(dof_fstop)
        cam_obj.data.dof.focus_distance = max(0.35, (focus_pt - loc).length)
    else:
        cam_obj.data.dof.use_dof = False


def main() -> None:
    import bpy

    args = _parse_args()
    if args.shots.strip().lower() == "all":
        selected = SHOTS
    else:
        wanted = {int(x.strip()) for x in args.shots.split(",") if x.strip()}
        selected = [s for s in SHOTS if s["index"] in wanted]

    if not selected:
        raise ValueError(f"No matching shots for --shots={args.shots!r}")

    args.out_dir.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.open_mainfile(filepath=str(MASTER_BLEND))
    scene = bpy.context.scene
    scene.frame_set(1)

    baseline_sky = _capture_baseline_sky(scene)
    configure_cycles_and_compositor(
        scene,
        samples=args.samples,
        glare_threshold=1.35,
        glare_strength=0.22,
        enable_gpu=True,
        max_bounces=8,
        transparent_max_bounces=24,
        volume_bounces=1,
        sample_clamp_indirect=10.0,
        enable_mist_pass=True,
        mist_start_m=24.0,
        mist_depth_m=260.0,
        look="AgX - Punchy",
    )

    scene.render.resolution_x = args.width
    scene.render.resolution_y = args.height
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.image_settings.color_depth = "8"
    scene.render.image_settings.compression = 15
    scene.render.use_persistent_data = True
    scene.cycles.samples = args.samples
    scene.cycles.diffuse_bounces = 6
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.02
    with contextlib.suppress(TypeError):
        scene.cycles.denoiser = "OPTIX"

    cam_col = ensure_collection("05_Lights_Cam")
    cam_data = bpy.data.cameras.new("Portfolio_Cam_data")
    cam_obj = bpy.data.objects.new("Portfolio_Cam", cam_data)
    cam_col.objects.link(cam_obj)

    tyndall_vol = bpy.data.objects.get("Classroom_Tyndall_Volume")
    bounce_light = bpy.data.lights.get("Golden_Classroom_Bounce")
    last_profile: str | None = None

    for shot in selected:
        out_png = args.out_dir / f"{shot['slug']}.png"
        if out_png.is_file() and out_png.stat().st_size > 0 and not args.overwrite:
            print(f"[SKIP] Shot {shot['index']:02d}: {out_png.name} already exists.")
            continue

        scene.frame_set(int(shot.get("frame_no", 1)))

        # Restore baseline sky & bounce energy before per-shot tweaks
        if bounce_light is not None:
            bounce_light.energy = float(baseline_sky["golden_bounce_energy"])

        sky_cfg = dict(baseline_sky)
        sky_cfg.pop("golden_bounce_energy", None)
        if shot.get("dusk_mode"):
            if bounce_light is not None:
                bounce_light.energy = 0.0
            sky_cfg.update(
                {
                    "sun_elevation_deg": -1.0,
                    "sun_rotation_deg": 258.0,
                    "air_density": 1.6,
                    "dust_density": 1.0,
                    "ozone_density": 3.6,
                    "strength": 0.30,
                }
            )
        elif shot.get("sun_override"):
            sky_cfg.update(shot["sun_override"])

        setup_nishita_sky(sky_cfg, scene=scene)
        # Ensure physical sun disc & unclamped direct radiance on backlit shots for strong halos
        world = getattr(scene, "world", None)
        nt = getattr(world, "node_tree", None) if world is not None else None
        if nt is not None:
            for node in nt.nodes:
                if getattr(node, "type", None) == "TEX_SKY":
                    if hasattr(node, "sun_disc"):
                        node.sun_disc = bool(sky_cfg.get("sun_disc", True))
                    if hasattr(node, "aerosol_density") and "dust_density" in sky_cfg:
                        node.aerosol_density = float(sky_cfg["dust_density"])

        profile = str(shot.get("glare_profile", "standard"))
        scene.cycles.sample_clamp_direct = 0.0 if profile == "backlit" else 18.0
        if profile != last_profile:
            _apply_compositor_profile(scene, profile)
            last_profile = profile

        if tyndall_vol is not None:
            tyndall_vol.hide_render = not bool(shot.get("is_interior"))

        temp_objs: list[Any] = []
        if shot.get("dusk_mode"):
            temp_objs.extend(_create_temp_dusk_lights())
        if shot.get("godray_box"):
            temp_objs.extend(_create_temp_godray_box())
        if shot.get("chimney_steam"):
            temp_objs.extend(_create_temp_chimney_steam())

        try:
            _orient_portfolio_camera(cam_obj, shot)
            scene.camera = cam_obj
            scene.view_settings.exposure = float(shot["exposure"])
            scene.render.filepath = str(out_png)
            bpy.ops.render.render(write_still=True)
            print(f"[OK] Shot {shot['index']:02d}/16 rendered -> {out_png.name}")
        finally:
            if temp_objs:
                _cleanup_temp_objects(temp_objs)

    print("[DONE] Portfolio render pass finished cleanly (scene_master.blend untouched).")


if __name__ == "__main__":
    main()
