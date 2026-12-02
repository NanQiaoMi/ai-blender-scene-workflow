"""Render 30 curated widescreen backlit cinema stills from `scene_master.blend`.

Designed across 6 atmospheric chapters (1600x900 16:9 widescreen, Cycles OPTIX + AgX Punchy)
with view-aligned low sun (`sun_disc=True`), unclamped direct rays, and 4 backlit optical moods:
- `golden_flare` : crisp golden afternoon sunstar + warm rim bloom
- `amber_sunset` : rich tangerine dusk + subtle optical lens ghosts + amber rays
- `dreamy_haze`  : Shunji Iwai pastel dreamy halation bloom across curtains & foliage
- `crimson_dusk` : deep crimson-gold low sun vs cool cobalt shadows & street silhouettes

Usage (headless Blender 5.1+):
    blender -b -P scenes/vintage_old_school/render_backlit_cinema30.py -- --shots all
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
    r"C:\Users\Legion\.gemini\antigravity\brain\c6a9fe77-8f69-49f3-9ac0-394240340dc1\scratch\backlit_cinema30"
)

MOOD_SKY_PRESETS: dict[str, dict[str, Any]] = {
    "golden_flare": {
        "sun_intensity": 1.35,
        "sun_size_deg": 1.75,
        "sun_disc": True,
        "air_density": 1.55,
        "dust_density": 2.95,
        "ozone_density": 1.50,
        "strength": 1.12,
    },
    "amber_sunset": {
        "sun_intensity": 1.45,
        "sun_size_deg": 1.95,
        "sun_disc": True,
        "air_density": 1.75,
        "dust_density": 3.45,
        "ozone_density": 1.95,
        "strength": 1.15,
    },
    "dreamy_haze": {
        "sun_intensity": 1.50,
        "sun_size_deg": 2.10,
        "sun_disc": True,
        "air_density": 1.60,
        "dust_density": 3.20,
        "ozone_density": 1.40,
        "strength": 1.22,
    },
    "crimson_dusk": {
        "sun_intensity": 1.50,
        "sun_size_deg": 2.05,
        "sun_disc": True,
        "air_density": 1.90,
        "dust_density": 3.70,
        "ozone_density": 2.85,
        "strength": 1.18,
    },
}

SHOTS: list[dict[str, Any]] = [
    # ------------------------------------------------------------------
    # Chapter 1: 教室与走廊逆光诗意（01-05）
    # ------------------------------------------------------------------
    {
        "index": 1,
        "slug": "01_classroom_textbook_godrays",
        "mood": "dreamy_haze",
        "is_interior": True,
        "loc": (0.55, -0.10, 1.02),
        "target": (-3.65, -1.75, 1.65),
        "lens_mm": 45.0,
        "exposure": 0.15,
        "dof_fstop": 2.4,
        "focus_point": (-0.42, -0.55, 0.78),
        "sun_el": 20.5,
        "sun_d_az": 2.0,
        "sun_intensity_mult": 1.25,
        "godray_box": True,
    },
    {
        "index": 2,
        "slug": "02_classroom_standing_fan_rim",
        "mood": "golden_flare",
        "is_interior": True,
        "loc": (3.15, 3.95, 1.38),
        "target": (-3.60, -0.60, 1.85),
        "lens_mm": 35.0,
        "exposure": 0.15,
        "dof_fstop": 2.8,
        "focus_point": (2.75, 3.45, 1.15),
        "sun_el": 21.0,
        "sun_d_az": -2.0,
        "sun_intensity_mult": 1.25,
        "godray_box": True,
    },
    {
        "index": 3,
        "slug": "03_classroom_globe_silhouette_flare",
        "mood": "amber_sunset",
        "is_interior": True,
        "loc": (1.75, 4.10, 1.48),
        "target": (-3.60, 0.80, 1.95),
        "lens_mm": 48.0,
        "exposure": 0.10,
        "dof_fstop": 2.5,
        "focus_point": (0.10, 3.48, 1.35),
        "sun_el": 21.5,
        "sun_d_az": 0.0,
        "sun_intensity_mult": 1.25,
        "godray_box": True,
    },
    {
        "index": 4,
        "slug": "04_corridor_window_long_shadows",
        "mood": "golden_flare",
        "is_interior": True,
        "loc": (4.65, -3.90, 1.35),
        "target": (5.65, 4.80, 2.05),
        "lens_mm": 32.0,
        "exposure": 0.05,
        "dof_fstop": 3.5,
        "focus_point": (5.62, 2.40, 1.05),
        "sun_el": 20.0,
        "sun_d_az": 6.0,
    },
    {
        "index": 5,
        "slug": "05_portico_steps_golden_exit",
        "mood": "amber_sunset",
        "is_interior": False,
        "loc": (4.55, -6.55, 1.55),
        "target": (-6.00, -13.80, 3.60),
        "lens_mm": 28.0,
        "exposure": -2.10,
        "dof_fstop": None,
        "focus_point": None,
        "sun_el": 16.5,
        "sun_d_az": 8.0,
    },
    # ------------------------------------------------------------------
    # Chapter 2: 操场器物与单车树影（06-10）
    # ------------------------------------------------------------------
    {
        "index": 6,
        "slug": "06_swings_chains_sunset_bokeh",
        "mood": "dreamy_haze",
        "is_interior": False,
        "loc": (-13.60, -14.20, 1.18),
        "target": (-18.50, -15.20, 2.25),
        "lens_mm": 38.0,
        "exposure": -2.25,
        "dof_fstop": 2.6,
        "focus_point": (-17.50, -14.50, 1.45),
        "sun_el": 17.5,
        "sun_d_az": -4.0,
    },
    {
        "index": 7,
        "slug": "07_bicycle_shed_spokes_flare",
        "mood": "amber_sunset",
        "is_interior": False,
        "loc": (-11.40, -13.20, 1.05),
        "target": (-14.80, -9.40, 1.65),
        "lens_mm": 36.0,
        "exposure": -2.15,
        "dof_fstop": 2.8,
        "focus_point": (-14.10, -9.75, 0.85),
        "sun_el": 17.5,
        "sun_d_az": 8.0,
    },
    {
        "index": 8,
        "slug": "08_pingpong_table_golden_rim",
        "mood": "golden_flare",
        "is_interior": False,
        "loc": (-8.60, -5.80, 1.18),
        "target": (-14.20, -9.80, 2.95),
        "lens_mm": 38.0,
        "exposure": -2.30,
        "dof_fstop": 3.0,
        "focus_point": (-11.50, -7.80, 0.85),
        "sun_el": 18.5,
        "sun_d_az": 4.0,
    },
    {
        "index": 9,
        "slug": "09_courtyard_bench_fallen_leaves",
        "mood": "dreamy_haze",
        "is_interior": False,
        "loc": (-4.80, -4.60, 1.15),
        "target": (-10.80, -10.50, 2.65),
        "lens_mm": 38.0,
        "exposure": -2.25,
        "dof_fstop": 2.8,
        "focus_point": (-6.20, -6.50, 0.70),
        "sun_el": 17.5,
        "sun_d_az": 3.0,
    },
    {
        "index": 10,
        "slug": "10_outdoor_faucet_sycamore_rays",
        "mood": "golden_flare",
        "is_interior": False,
        "loc": (-4.30, 3.60, 1.15),
        "target": (-9.20, -0.60, 4.10),
        "lens_mm": 32.0,
        "exposure": -2.30,
        "dof_fstop": 2.8,
        "focus_point": (-5.60, 1.60, 0.95),
        "sun_el": 20.0,
        "sun_d_az": 3.0,
    },
    # ------------------------------------------------------------------
    # Chapter 3: 校门旗帜与红砖教学楼（11-15）
    # ------------------------------------------------------------------
    {
        "index": 11,
        "slug": "11_school_gate_front_sunburst",
        "mood": "golden_flare",
        "is_interior": False,
        "loc": (-8.60, -26.80, 1.38),
        "target": (-9.40, -18.50, 4.65),
        "lens_mm": 30.0,
        "exposure": -2.30,
        "dof_fstop": None,
        "focus_point": None,
        "sun_el": 22.5,
        "sun_d_az": 6.0,
    },
    {
        "index": 12,
        "slug": "12_red_flag_crimson_glow_telephoto",
        "mood": "amber_sunset",
        "is_interior": False,
        "frame_no": 22,
        "loc": (3.20, -13.50, 2.20),
        "target": (-4.50, -9.80, 7.60),
        "lens_mm": 68.0,
        "exposure": -2.35,
        "dof_fstop": None,
        "focus_point": None,
        "sun_el": 21.5,
        "sun_d_az": -2.0,
    },
    {
        "index": 13,
        "slug": "13_school_facade_roof_eaves_rim",
        "mood": "crimson_dusk",
        "is_interior": False,
        "loc": (-11.50, -17.80, 1.50),
        "target": (-1.20, -2.50, 5.40),
        "lens_mm": 30.0,
        "exposure": -2.25,
        "dof_fstop": None,
        "focus_point": None,
        "sun_el": 19.5,
        "sun_d_az": -10.0,
    },
    {
        "index": 14,
        "slug": "14_north_wing_courtyard_trees_flare",
        "mood": "golden_flare",
        "is_interior": False,
        "loc": (-6.20, 6.80, 1.55),
        "target": (-16.80, 0.50, 4.80),
        "lens_mm": 30.0,
        "exposure": -2.30,
        "dof_fstop": None,
        "focus_point": None,
        "sun_el": 18.5,
        "sun_d_az": 2.0,
    },
    {
        "index": 15,
        "slug": "15_guard_booth_lamppost_dusk_halo",
        "mood": "crimson_dusk",
        "is_interior": False,
        "loc": (-6.00, -28.20, 1.65),
        "target": (-5.20, -18.60, 2.95),
        "lens_mm": 32.0,
        "exposure": -2.15,
        "dof_fstop": 3.5,
        "focus_point": (-4.50, -19.20, 1.80),
        "sun_el": 19.5,
        "sun_d_az": 8.0,
    },
    # ------------------------------------------------------------------
    # Chapter 4: 红星路市井烟火剪影（16-21）
    # ------------------------------------------------------------------
    {
        "index": 16,
        "slug": "16_popsicle_cart_umbrella_rim",
        "mood": "amber_sunset",
        "is_interior": False,
        "loc": (7.60, -29.80, 1.28),
        "target": (-4.50, -30.80, 3.10),
        "lens_mm": 45.0,
        "exposure": -2.25,
        "dof_fstop": 2.6,
        "focus_point": (3.30, -30.50, 1.25),
        "sun_el": 15.5,
        "sun_d_az": 3.0,
    },
    {
        "index": 17,
        "slug": "17_cargo_tricycle_long_shadow",
        "mood": "crimson_dusk",
        "is_interior": False,
        "loc": (3.40, -25.40, 0.85),
        "target": (-16.50, -27.20, 3.60),
        "lens_mm": 38.0,
        "exposure": -2.25,
        "dof_fstop": 2.8,
        "focus_point": (-1.40, -26.00, 0.95),
        "sun_el": 14.8,
        "sun_d_az": -2.0,
    },
    {
        "index": 18,
        "slug": "18_tuck_shop_awning_backlight",
        "mood": "golden_flare",
        "is_interior": False,
        "loc": (3.80, -26.20, 1.52),
        "target": (-4.80, -34.20, 3.65),
        "lens_mm": 32.0,
        "exposure": -2.15,
        "dof_fstop": 3.2,
        "focus_point": (-2.50, -33.50, 1.80),
        "sun_el": 19.5,
        "sun_d_az": 5.0,
    },
    {
        "index": 19,
        "slug": "19_newsstand_mailbox_golden_flare",
        "mood": "amber_sunset",
        "is_interior": False,
        "loc": (-9.20, -28.60, 1.45),
        "target": (-17.20, -21.80, 3.85),
        "lens_mm": 36.0,
        "exposure": -2.25,
        "dof_fstop": 3.0,
        "focus_point": (-15.60, -22.80, 1.80),
        "sun_el": 20.5,
        "sun_d_az": -4.0,
    },
    {
        "index": 20,
        "slug": "20_payphone_booth_sunset_glass",
        "mood": "crimson_dusk",
        "is_interior": False,
        "loc": (1.80, -25.60, 1.48),
        "target": (-8.20, -22.20, 3.40),
        "lens_mm": 45.0,
        "exposure": -2.20,
        "dof_fstop": 2.6,
        "focus_point": (-4.40, -22.60, 1.65),
        "sun_el": 17.5,
        "sun_d_az": 4.0,
    },
    {
        "index": 21,
        "slug": "21_bicycle_repair_stall_backlit",
        "mood": "amber_sunset",
        "is_interior": False,
        "loc": (-3.40, -30.50, 1.35),
        "target": (-14.80, -33.80, 3.65),
        "lens_mm": 36.0,
        "exposure": -2.20,
        "dof_fstop": 3.0,
        "focus_point": (-9.60, -33.30, 1.50),
        "sun_el": 17.5,
        "sun_d_az": 2.0,
    },
    # ------------------------------------------------------------------
    # Chapter 5: 巷陌炊烟与家属楼暮光（22-25）
    # ------------------------------------------------------------------
    {
        "index": 22,
        "slug": "22_east_alley_laundry_sunbeams",
        "mood": "dreamy_haze",
        "is_interior": False,
        "loc": (12.40, -15.50, 1.52),
        "target": (16.80, -3.50, 3.85),
        "lens_mm": 38.0,
        "exposure": -1.80,
        "dof_fstop": 2.8,
        "focus_point": (16.50, -7.50, 1.80),
        "sun_el": 23.0,
        "sun_d_az": -8.0,
        "alley_steam": True,
    },
    {
        "index": 23,
        "slug": "23_coal_stove_kettle_steam_rim",
        "mood": "amber_sunset",
        "is_interior": False,
        "loc": (13.40, -10.80, 1.15),
        "target": (16.60, -7.80, 1.65),
        "lens_mm": 44.0,
        "exposure": -1.75,
        "dof_fstop": 2.4,
        "focus_point": (16.00, -8.50, 1.05),
        "sun_el": 23.5,
        "sun_d_az": 8.0,
        "alley_steam": True,
    },
    {
        "index": 24,
        "slug": "24_apartment_balconies_quilt_glow",
        "mood": "dreamy_haze",
        "is_interior": False,
        "loc": (-11.50, -26.50, 1.95),
        "target": (-24.50, -36.50, 9.80),
        "lens_mm": 36.0,
        "exposure": -2.30,
        "dof_fstop": None,
        "focus_point": None,
        "sun_el": 23.0,
        "sun_d_az": 4.0,
    },
    {
        "index": 25,
        "slug": "25_west_street_canyon_wires_flare",
        "mood": "crimson_dusk",
        "is_interior": False,
        "loc": (22.50, -28.00, 2.10),
        "target": (-28.00, -28.60, 8.20),
        "lens_mm": 50.0,
        "exposure": -2.30,
        "dof_fstop": None,
        "focus_point": None,
        "sun_el": 14.5,
        "sun_d_az": 0.0,
    },
    # ------------------------------------------------------------------
    # Chapter 6: 屋脊天线、工业水塔与山城落日全景（26-30）
    # ------------------------------------------------------------------
    {
        "index": 26,
        "slug": "26_rooftop_antennas_solar_sunset",
        "mood": "amber_sunset",
        "is_interior": False,
        "loc": (8.50, -24.50, 14.50),
        "target": (-26.00, -36.50, 17.50),
        "lens_mm": 48.0,
        "exposure": -2.35,
        "dof_fstop": None,
        "focus_point": None,
        "sun_el": 15.5,
        "sun_d_az": 11.0,
    },
    {
        "index": 27,
        "slug": "27_watertower_smokestack_backlit_steam",
        "mood": "crimson_dusk",
        "is_interior": False,
        "loc": (-14.00, -36.00, 15.50),
        "target": (-76.00, -23.50, 24.50),
        "lens_mm": 50.0,
        "exposure": -2.35,
        "dof_fstop": None,
        "focus_point": None,
        "sun_el": 15.5,
        "sun_d_az": 13.0,
        "chimney_steam": True,
    },
    {
        "index": 28,
        "slug": "28_campus_aerial_golden_veil",
        "mood": "golden_flare",
        "is_interior": False,
        "loc": (26.00, 18.00, 22.00),
        "target": (-14.00, -18.00, 6.50),
        "lens_mm": 28.0,
        "exposure": -2.35,
        "dof_fstop": None,
        "focus_point": None,
        "sun_el": 13.5,
        "sun_d_az": 3.0,
    },
    {
        "index": 29,
        "slug": "29_street_aerial_sunset_corridor",
        "mood": "amber_sunset",
        "is_interior": False,
        "loc": (32.00, -27.50, 13.50),
        "target": (-38.00, -28.50, 16.50),
        "lens_mm": 32.0,
        "exposure": -2.35,
        "dof_fstop": None,
        "focus_point": None,
        "sun_el": 13.0,
        "sun_d_az": -1.0,
    },
    {
        "index": 30,
        "slug": "30_mountain_basin_epic_sunset_finale",
        "mood": "crimson_dusk",
        "is_interior": False,
        "loc": (68.00, 26.00, 36.00),
        "target": (-32.00, -26.00, 18.00),
        "lens_mm": 26.0,
        "exposure": -2.35,
        "dof_fstop": None,
        "focus_point": None,
        "sun_el": 11.5,
        "sun_d_az": 2.0,
    },
]


def _parse_shot_selection(spec: str) -> set[int] | None:
    """Parse `--shots all|1-15|1,3,5-8` into 1-based shot indices, or None for all."""
    cleaned = spec.strip().lower()
    if cleaned == "all":
        return None
    wanted: set[int] = set()
    for part in cleaned.split(","):
        token = part.strip()
        if not token:
            continue
        if "-" in token:
            start_s, end_s = token.split("-", 1)
            start_i, end_i = int(start_s.strip()), int(end_s.strip())
            if end_i < start_i:
                start_i, end_i = end_i, start_i
            wanted.update(range(start_i, end_i + 1))
        else:
            wanted.add(int(token))
    return wanted


def _parse_args() -> argparse.Namespace:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(description="Render 30 backlit cinema photography stills.")
    parser.add_argument(
        "--shots", default="all", help="Ranges or IDs (e.g. '1-15', '1,4,12', or 'all')."
    )
    parser.add_argument("--width", type=int, default=1600, help="Render width (default 1600).")
    parser.add_argument("--height", type=int, default=900, help="Render height (default 900).")
    parser.add_argument("--samples", type=int, default=72, help="Cycles samples per still.")
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR, help="Output folder.")
    parser.add_argument("--overwrite", action="store_true", help="Re-render existing stills.")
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


def _apply_mood_compositor(scene: Any, mood: str) -> None:
    """Build Blender 5.x compositing_node_group tuned for the requested backlit cinema mood."""
    import bpy

    if not hasattr(scene, "compositing_node_group"):
        return

    ng = scene.compositing_node_group
    if ng is None:
        ng = bpy.data.node_groups.new(f"{scene.name}_Cinema30Comp", "CompositorNodeTree")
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

    def _chain(node: Any) -> None:
        nonlocal last_img
        img_in = get_socket(node.inputs, "Image")
        img_out = get_socket(node.outputs, "Image")
        if last_img and img_in and img_out:
            ng.links.new(last_img, img_in)
            last_img = img_out

    if mood == "amber_sunset":
        g1 = ng.nodes.new("CompositorNodeGlare")
        _set_glare_params(
            g1,
            type_choices=("STREAKS", "Streaks"),
            threshold=3.2,
            strength=0.22,
            streaks=6,
            fade=0.88,
            angle_offset_rad=math.radians(14.0),
        )
        _chain(g1)
        g2 = ng.nodes.new("CompositorNodeGlare")
        _set_glare_params(
            g2,
            type_choices=("FOG_GLOW", "Fog Glow", "BLOOM", "Bloom"),
            threshold=1.08,
            strength=0.44,
            size=8,
        )
        _chain(g2)
        grade = ((0.985, 0.975, 0.975), (1.030, 1.005, 0.975), (1.090, 1.015, 0.915))
    elif mood == "dreamy_haze":
        g1 = ng.nodes.new("CompositorNodeGlare")
        _set_glare_params(
            g1,
            type_choices=("STREAKS", "Streaks"),
            threshold=3.4,
            strength=0.16,
            streaks=4,
            fade=0.86,
            angle_offset_rad=math.radians(22.0),
        )
        _chain(g1)
        g2 = ng.nodes.new("CompositorNodeGlare")
        _set_glare_params(
            g2,
            type_choices=("FOG_GLOW", "Fog Glow", "BLOOM", "Bloom"),
            threshold=0.90,
            strength=0.50,
            size=9,
        )
        _chain(g2)
        grade = ((1.005, 1.000, 0.995), (1.025, 1.012, 0.995), (1.050, 1.015, 0.960))
    elif mood == "crimson_dusk":
        g1 = ng.nodes.new("CompositorNodeGlare")
        _set_glare_params(
            g1,
            type_choices=("STREAKS", "Streaks"),
            threshold=3.1,
            strength=0.24,
            streaks=6,
            fade=0.88,
            angle_offset_rad=math.radians(15.0),
        )
        _chain(g1)
        g2 = ng.nodes.new("CompositorNodeGlare")
        _set_glare_params(
            g2,
            type_choices=("FOG_GLOW", "Fog Glow", "BLOOM", "Bloom"),
            threshold=1.05,
            strength=0.46,
            size=8,
        )
        _chain(g2)
        grade = ((0.965, 0.978, 1.025), (1.020, 0.995, 0.985), (1.100, 1.005, 0.900))
    else:  # golden_flare
        g1 = ng.nodes.new("CompositorNodeGlare")
        _set_glare_params(
            g1,
            type_choices=("STREAKS", "Streaks"),
            threshold=2.6,
            strength=0.28,
            streaks=6,
            fade=0.88,
            angle_offset_rad=math.radians(18.0),
        )
        _chain(g1)
        g2 = ng.nodes.new("CompositorNodeGlare")
        _set_glare_params(
            g2,
            type_choices=("FOG_GLOW", "Fog Glow", "BLOOM", "Bloom"),
            threshold=1.05,
            strength=0.45,
            size=8,
        )
        _chain(g2)
        grade = ((0.990, 0.985, 0.980), (1.020, 1.005, 0.985), (1.060, 1.015, 0.940))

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


def _create_radial_volume_puffs(
    prefix: str,
    mat_name: str,
    specs: tuple[tuple[float, float, float, float, float, float], ...],
    *,
    density_peak: float,
    anisotropy: float,
) -> list[Any]:
    """Create smooth radial-falloff volumetric scatter puffs (zero hard edges)."""
    import bmesh
    import bpy

    col = ensure_collection("99_Cinema30_Temp")
    mat = bpy.data.materials.new(mat_name)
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
    map_r.inputs["To Min"].default_value = float(density_peak)
    map_r.inputs["To Max"].default_value = 0.0
    vol = nt.nodes.new("ShaderNodeVolumeScatter")
    vol.inputs["Color"].default_value = (0.97, 0.93, 0.87, 1.0)
    vol.inputs["Anisotropy"].default_value = float(anisotropy)

    nt.links.new(tex_coord.outputs["Object"], vec_len.inputs[0])
    nt.links.new(vec_len.outputs["Value"], map_r.inputs["Value"])
    nt.links.new(map_r.outputs["Result"], vol.inputs["Density"])
    nt.links.new(vol.outputs["Volume"], out.inputs["Volume"])

    objs: list[Any] = []
    for idx, (dx, dy, dz, sx, sy, sz) in enumerate(specs):
        mesh = bpy.data.meshes.new(f"{prefix}_{idx}_mesh")
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0)
        bm.to_mesh(mesh)
        bm.free()
        obj = bpy.data.objects.new(f"{prefix}_{idx}", mesh)
        obj.location = (dx, dy, dz)
        obj.scale = (sx, sy, sz)
        obj.data.materials.append(mat)
        col.objects.link(obj)
        objs.append(obj)
    return objs


def _create_temp_godray_box() -> list[Any]:
    """Create a subtle golden classroom Tyndall volume box."""
    import bmesh
    import bpy

    col = ensure_collection("99_Cinema30_Temp")
    mesh = bpy.data.meshes.new("Cinema30_GodRayBox_mesh")
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bm.to_mesh(mesh)
    bm.free()

    mat = bpy.data.materials.new("Cinema30_GodRay_Mat")
    nt = ensure_node_tree(mat)
    for node in list(nt.nodes):
        if getattr(node, "type", None) != "OUTPUT_MATERIAL":
            nt.nodes.remove(node)
    out = next(
        (n for n in nt.nodes if getattr(n, "type", None) == "OUTPUT_MATERIAL"),
        nt.nodes.new("ShaderNodeOutputMaterial"),
    )
    vol = nt.nodes.new("ShaderNodeVolumeScatter")
    vol.inputs["Color"].default_value = (1.0, 0.89, 0.70, 1.0)
    vol.inputs["Density"].default_value = 0.0095
    vol.inputs["Anisotropy"].default_value = 0.80
    nt.links.new(vol.outputs["Volume"], out.inputs["Volume"])

    obj = bpy.data.objects.new("Cinema30_GodRayBox", mesh)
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


def _orient_camera(cam_obj: Any, shot: dict[str, Any]) -> None:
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
    wanted = _parse_shot_selection(args.shots)
    selected = SHOTS if wanted is None else [s for s in SHOTS if s["index"] in wanted]
    if not selected:
        raise ValueError(f"No matching shots for --shots={args.shots!r}")

    args.out_dir.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.open_mainfile(filepath=str(MASTER_BLEND))
    scene = bpy.context.scene

    configure_cycles_and_compositor(
        scene,
        samples=args.samples,
        glare_threshold=1.05,
        glare_strength=0.45,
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
    scene.cycles.diffuse_bounces = 5
    scene.cycles.sample_clamp_direct = 45.0
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.022
    with contextlib.suppress(TypeError):
        scene.cycles.denoiser = "OPTIX"

    cam_col = ensure_collection("05_Lights_Cam")
    cam_data = bpy.data.cameras.new("Cinema30_Cam_data")
    cam_obj = bpy.data.objects.new("Cinema30_Cam", cam_data)
    cam_col.objects.link(cam_obj)

    tyndall_vol = bpy.data.objects.get("Classroom_Tyndall_Volume")
    last_mood: str | None = None

    for shot in selected:
        out_png = args.out_dir / f"{shot['slug']}.png"
        if out_png.is_file() and out_png.stat().st_size > 0 and not args.overwrite:
            print(f"[SKIP] Shot {shot['index']:02d}/30: {out_png.name} exists.")
            continue

        scene.frame_set(int(shot.get("frame_no", 1)))

        lx, ly, _ = shot["loc"]
        tx, ty, _ = shot["target"]
        cam_az = math.degrees(math.atan2(tx - lx, ty - ly)) % 360.0
        sun_rot = (cam_az + float(shot["sun_d_az"])) % 360.0

        mood = str(shot["mood"])
        sky_cfg = dict(MOOD_SKY_PRESETS[mood])
        sky_cfg["sun_elevation_deg"] = float(shot["sun_el"])
        sky_cfg["sun_rotation_deg"] = sun_rot
        if "sun_intensity_mult" in shot:
            sky_cfg["sun_intensity"] = float(sky_cfg["sun_intensity"]) * float(
                shot["sun_intensity_mult"]
            )
            sky_cfg["strength"] = float(sky_cfg["strength"]) * 1.06

        setup_nishita_sky(sky_cfg, scene=scene)
        world = getattr(scene, "world", None)
        nt = getattr(world, "node_tree", None) if world is not None else None
        if nt is not None:
            for node in nt.nodes:
                if getattr(node, "type", None) == "TEX_SKY":
                    if hasattr(node, "sun_disc"):
                        node.sun_disc = True
                    if hasattr(node, "aerosol_density"):
                        node.aerosol_density = float(sky_cfg["dust_density"])

        if mood != last_mood:
            _apply_mood_compositor(scene, mood)
            last_mood = mood

        if tyndall_vol is not None:
            tyndall_vol.hide_render = not bool(shot.get("is_interior"))

        temp_objs: list[Any] = []
        if shot.get("godray_box"):
            temp_objs.extend(_create_temp_godray_box())
        if shot.get("chimney_steam"):
            temp_objs.extend(
                _create_radial_volume_puffs(
                    "Cinema30_ChimneySteam",
                    "Cinema30_ChimneySteam_Mat",
                    (
                        (-78.0, -24.0, 26.8, 1.5, 1.4, 1.8),
                        (-77.4, -23.5, 28.0, 2.2, 1.8, 2.1),
                        (-76.5, -22.7, 29.4, 2.9, 2.3, 2.5),
                        (-75.4, -21.8, 30.8, 3.6, 2.7, 2.8),
                        (-74.0, -20.7, 32.2, 4.3, 3.1, 3.0),
                        (-72.5, -19.5, 33.4, 4.9, 3.4, 3.2),
                    ),
                    density_peak=0.065,
                    anisotropy=0.55,
                )
            )
        if shot.get("alley_steam"):
            temp_objs.extend(
                _create_radial_volume_puffs(
                    "Cinema30_AlleySteam",
                    "Cinema30_AlleySteam_Mat",
                    (
                        (16.00, -8.50, 1.08, 0.24, 0.22, 0.28),
                        (16.06, -8.46, 1.32, 0.34, 0.30, 0.36),
                        (16.14, -8.38, 1.62, 0.45, 0.38, 0.44),
                        (16.24, -8.28, 1.96, 0.56, 0.46, 0.50),
                    ),
                    density_peak=0.14,
                    anisotropy=0.55,
                )
            )

        try:
            _orient_camera(cam_obj, shot)
            scene.camera = cam_obj
            scene.view_settings.exposure = float(shot["exposure"])
            scene.render.filepath = str(out_png)
            bpy.ops.render.render(write_still=True)
            print(
                f"[OK] Shot {shot['index']:02d}/30 ({mood}, sun={sun_rot:.1f}°/"
                f"{shot['sun_el']:.1f}°) -> {out_png.name}"
            )
        finally:
            if temp_objs:
                _cleanup_temp_objects(temp_objs)

    print("[DONE] 30-shot backlit cinema render finished cleanly (scene_master.blend untouched).")


if __name__ == "__main__":
    main()
