"""Stage 4 Lookdev, Animation FX, and Cycles OPTIX + AgX Final Film Render pipeline.

Rebuilds upgraded botanical foliage & street/county assets, assembles all 106 standalone campus
& county-town assets + 115 v2 instances, builds `materials_library.blend` with full hand-painted
PBR shaders + hero storytelling decals, injects physical Nishita sky, volumetric sunbeams, dust
motes, courtyard leaf scatter, and 24 fps animation keyframes, then renders 8 final Cycles
OPTIX + AgX film shots + 4-frame animation dolly test strip + blue-hour dusk mood shot.

Usage (headless Blender 5.1+):
    blender --background --factory-startup --python-exit-code 1 \
        --python scenes/vintage_old_school/lookdev_and_render.py
"""

from __future__ import annotations

import contextlib
import importlib
import json
import math
import os
import random
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import bmesh  # noqa: E402
import bpy  # noqa: E402

from blender_lib._compat import (  # noqa: E402
    ensure_collection,
    ensure_node_tree,
    find_node_by_type,
    get_socket,
)
from blender_lib.lighting_env import (  # noqa: E402
    configure_cycles_and_compositor,
    setup_nishita_sky,
)
from blender_lib.scene_assembler import (  # noqa: E402
    _load_instance_template_collection,
    bind_material_library,
    plan_assembly,
    plan_instances,
    setup_all_cameras,
)
from blender_lib.stylized_shader import (  # noqa: E402
    build_alpha_foliage_material,
    build_uv_handpainted_material,
)
from scenes.vintage_old_school.assets._geo_utils import reset_empty_scene  # noqa: E402

SCENE_DIR = Path(__file__).resolve().parent
MANIFEST_PATH = SCENE_DIR / "scene_manifest.json"
TEX_DIR = SCENE_DIR / "refs" / "textures"
RENDERS_DIR = SCENE_DIR / "renders"

# Assets whose geometry was upgraded for PR 6 close-up micro-detail & 360-deg world realism.
REBUILD_ASSETS = (
    "env_corner_tuck_shop",
    "env_vintage_apartment_block",
    "env_street_utility_poles",
    "env_street_newspaper_kiosk",
    "env_alley_courtyard_house",
    "env_vintage_payphone_booth",
    "env_street_repair_stall",
    "env_county_landmarks_tower",
    "env_town_supply_coop",
    "env_town_cinema_hall",
    "env_town_post_clinic",
    "env_town_two_story_shophouse",
    "env_town_courtyard_compound",
    "prop_town_bus_stop_kiosk",
    "prop_vintage_standing_fan",
    "prop_street_vendor_pushcart",
    "prop_vintage_cargo_tricycle",
    "prop_street_bulletin_signpost",
    "prop_street_coal_stove_set",
    "furn_curtain_rod_sheer",
    "furn_student_chair_vintage",
    "furn_back_storage_locker",
    "furn_wall_clock_vintage",
    "furn_chalkboard_framed",
    "arch_corridor_ceiling_slab",
    "arch_wall_front_blackboard",
    "arch_staircase_flight",
    "ext_facade_wall_bay_l2",
    "ext_facade_east_l2_wall",
    "ext_facade_north_south_ends",
    "ext_entrance_portico_canopy",
    "ext_entrance_stone_steps",
    "ext_school_nameplate_sign",
    "ext_pitched_roof_main",
    "ext_roof_ridge_and_eaves",
    "ext_adjacent_school_wing",
    "site_courtyard_terrain",
    "site_perimeter_brick_wall",
    "site_main_iron_gate",
    "yard_guard_booth_small",
    "yard_notice_kiosk",
    "yard_flagpole_and_flag",
    "yard_outdoor_faucet_post",
    "yard_pingpong_table_concrete",
    "yard_basketball_hoop",
    "yard_vintage_bicycle",
    "yard_trash_bin_vintage",
    "yard_wooden_bench",
    "yard_playground_swing",
    "yard_bicycle_shed",
    "prop_ceramic_wash_trough",
    "prop_trophy_notice_cabinet",
    "prop_chalk_box_eraser",
    "prop_tin_pencil_case",
    "prop_open_textbook",
    "prop_enamel_thermos_mug",
    "prop_vintage_globe",
    "prop_fire_extinguisher_box",
    "prop_corridor_coat_hooks",
    "prop_book_stack_set",
    "prop_wall_speaker_pa",
    "prop_cleaning_corner_set",
    "context_distant_hills_3d",
    "context_distant_treeline_3d",
    "context_distant_town_roofs_3d",
    "foliage_climbing_wall_ivy",
    "tree_sycamore_hero_a",
    "tree_sycamore_hero_b",
    "tree_locust_old_courtyard",
    "tree_cypress_perimeter",
    "foliage_courtyard_hedge",
    "foliage_flowerbed_shrubs",
)


def _tex_stem(base_name: str) -> tuple[Path, Path | None, Path | None, Path | None]:
    """Return (albedo_seamless_or_raw, normal, bump, roughness) paths for `base_name`."""
    raw = TEX_DIR / f"{base_name}_albedo.png"
    seamless = TEX_DIR / f"{base_name}_albedo_seamless.png"
    albedo = seamless if seamless.is_file() else raw
    normal = TEX_DIR / f"{base_name}_normal.png"
    bump = TEX_DIR / f"{base_name}_bump.png"
    rough = TEX_DIR / f"{base_name}_roughness.png"
    return (
        albedo,
        normal if normal.is_file() else None,
        bump if bump.is_file() else None,
        rough if rough.is_file() else None,
    )


def _add_translucency_to_material(
    mat: bpy.types.Material,
    *,
    translucent_factor: float = 0.38,
    tint_rgba: tuple[float, float, float, float] = (1.0, 0.94, 0.78, 1.0),
) -> bpy.types.Material:
    """Mix a physical Translucent BSDF into an existing Principled PBR material for backlit glow."""
    nt = ensure_node_tree(mat)
    out = find_node_by_type(nt, "OUTPUT_MATERIAL")
    bsdf = find_node_by_type(nt, "BSDF_PRINCIPLED")
    if out is None or bsdf is None:
        return mat

    transl = nt.nodes.new("ShaderNodeBsdfTranslucent")
    transl.location = (bsdf.location.x, bsdf.location.y - 380)
    col_in = get_socket(transl.inputs, "Color")
    if col_in is not None:
        # Reuse albedo image texture if linked to Base Color for rich colored transmission
        base_in = get_socket(bsdf.inputs, "Base Color")
        if base_in is not None and base_in.is_linked:
            nt.links.new(base_in.links[0].from_socket, col_in)
        else:
            col_in.default_value = tint_rgba

    mix = nt.nodes.new("ShaderNodeMixShader")
    mix.location = (out.location.x - 160, out.location.y)
    mix.inputs[0].default_value = translucent_factor
    nt.links.new(bsdf.outputs[0], mix.inputs[1])
    nt.links.new(transl.outputs[0], mix.inputs[2])
    surf_in = get_socket(out.inputs, "Surface")
    if surf_in is not None:
        nt.links.new(mix.outputs[0], surf_in)
    return mat


def _build_decal_material(
    name: str,
    image_path: Path,
    *,
    roughness: float = 0.72,
    axis: str = "XZ",
    flip_x: bool = False,
    emission_strength: float = 0.0,
) -> bpy.types.Material:
    """Build a crisp flat-projected hero decal material (for slogan, map, clock, school plaque)."""
    mat = bpy.data.materials.new(name)
    nt = ensure_node_tree(mat)
    out = find_node_by_type(nt, "OUTPUT_MATERIAL") or nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = find_node_by_type(nt, "BSDF_PRINCIPLED") or nt.nodes.new("ShaderNodeBsdfPrincipled")

    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    mapping = nt.nodes.new("ShaderNodeMapping")
    if flip_x:
        mapping.inputs["Scale"].default_value = (-1.0, 1.0, 1.0)
        mapping.inputs["Location"].default_value = (1.0, 0.0, 0.0)
    tex = nt.nodes.new("ShaderNodeTexImage")
    img = bpy.data.images.load(str(image_path), check_existing=True)
    img.colorspace_settings.name = "sRGB"
    tex.image = img
    tex.extension = "EXTEND"

    # Use Generated [0..1] X/Z or Y/Z coordinates so decals fill the plaque cleanly without tiling
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    comb = nt.nodes.new("ShaderNodeCombineXYZ")
    nt.links.new(tex_coord.outputs["Generated"], sep.inputs["Vector"])
    if axis == "YZ":
        nt.links.new(sep.outputs["Y"], comb.inputs["X"])
        nt.links.new(sep.outputs["Z"], comb.inputs["Y"])
    else:
        nt.links.new(sep.outputs["X"], comb.inputs["X"])
        nt.links.new(sep.outputs["Z"], comb.inputs["Y"])
    nt.links.new(comb.outputs["Vector"], mapping.inputs["Vector"])
    nt.links.new(mapping.outputs["Vector"], tex.inputs["Vector"])

    base_in = get_socket(bsdf.inputs, "Base Color")
    rough_in = get_socket(bsdf.inputs, "Roughness")
    if base_in is not None:
        nt.links.new(tex.outputs["Color"], base_in)
    if rough_in is not None:
        rough_in.default_value = roughness
    if emission_strength > 0.0:
        em_col = get_socket(bsdf.inputs, "Emission Color")
        em_str = get_socket(bsdf.inputs, "Emission Strength")
        if em_col is not None:
            nt.links.new(tex.outputs["Color"], em_col)
        if em_str is not None:
            em_str.default_value = emission_strength
    nt.links.new(bsdf.outputs[0], get_socket(out.inputs, "Surface"))
    return mat


def _build_spherical_globe_material(
    name: str,
    image_path: Path,
    *,
    roughness: float = 0.28,
    coat: float = 0.45,
) -> bpy.types.Material:
    """Bind an equirectangular world map via spherical object/generated projection."""
    mat = bpy.data.materials.new(name)
    nt = ensure_node_tree(mat)
    bsdf = find_node_by_type(nt, "BSDF_PRINCIPLED")
    out = find_node_by_type(nt, "OUTPUT_MATERIAL") or nt.nodes.new("ShaderNodeOutputMaterial")
    if bsdf is None:
        return mat

    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(str(image_path), check_existing=True)
    if hasattr(tex, "projection"):
        tex.projection = "SPHERE"
    if hasattr(tex.image, "colorspace_settings"):
        with contextlib.suppress(TypeError):
            tex.image.colorspace_settings.name = "sRGB"

    nt.links.new(tex_coord.outputs["Generated"], tex.inputs["Vector"])
    base_in = get_socket(bsdf.inputs, "Base Color")
    rough_in = get_socket(bsdf.inputs, "Roughness")
    coat_in = get_socket(bsdf.inputs, "Coat Weight")
    if base_in is not None:
        nt.links.new(tex.outputs["Color"], base_in)
    if rough_in is not None:
        rough_in.default_value = roughness
    if coat_in is not None:
        coat_in.default_value = coat
    nt.links.new(bsdf.outputs[0], get_socket(out.inputs, "Surface"))
    return mat


def _build_simple_pbr(
    name: str,
    rgba: tuple[float, float, float, float],
    *,
    roughness: float = 0.62,
    metallic: float = 0.0,
    coat: float = 0.0,
    translucent: float = 0.0,
) -> bpy.types.Material:
    mat = bpy.data.materials.new(name)
    nt = ensure_node_tree(mat)
    bsdf = find_node_by_type(nt, "BSDF_PRINCIPLED")
    if bsdf is not None:
        for sock_name, val in (
            ("Base Color", rgba),
            ("Roughness", roughness),
            ("Metallic", metallic),
            ("Coat Weight", coat),
        ):
            s = get_socket(bsdf.inputs, sock_name)
            if s is not None:
                s.default_value = val
    if translucent > 0.0:
        _add_translucency_to_material(mat, translucent_factor=translucent, tint_rgba=rgba)
    return mat


def _add_physical_edge_bevel_and_weathering(
    mat: bpy.types.Material,
    *,
    bevel_radius_m: float = 0.026,
    grunge_scale: float = 0.32,
    grunge_strength: float = 0.24,
) -> bpy.types.Material:
    """Enhance a Cycles PBR shader with ShaderNodeBevel edge-rounding & world weathering."""
    nt = ensure_node_tree(mat)
    bsdf = find_node_by_type(nt, "BSDF_PRINCIPLED")
    if bsdf is None:
        return mat

    # 1. Cycles raytraced Bevel node: softly rounds every 90-deg masonry/concrete/wood corner!
    bevel_node = nt.nodes.new("ShaderNodeBevel")
    bevel_node.samples = 4
    rad_in = get_socket(bevel_node.inputs, "Radius")
    if rad_in is not None:
        rad_in.default_value = bevel_radius_m

    norm_in = get_socket(bsdf.inputs, "Normal")
    if norm_in is not None:
        if norm_in.is_linked:
            prev_norm = norm_in.links[0].from_socket
            bev_norm_in = get_socket(bevel_node.inputs, "Normal")
            if bev_norm_in is not None:
                nt.links.new(prev_norm, bev_norm_in)
        bev_out = get_socket(bevel_node.outputs, "Normal")
        if bev_out is not None:
            nt.links.new(bev_out, norm_in)

    # 2. World-space multi-scale weathering grunge (breaks flat tiling on big walls & streets)
    if grunge_strength > 0.0:
        base_in = get_socket(bsdf.inputs, "Base Color")
        if base_in is not None and base_in.is_linked:
            prev_col = base_in.links[0].from_socket
            tcoord = nt.nodes.new("ShaderNodeTexCoord")
            noise = nt.nodes.new("ShaderNodeTexNoise")
            noise.inputs["Scale"].default_value = grunge_scale
            noise.inputs["Detail"].default_value = 6.0
            noise.inputs["Roughness"].default_value = 0.65
            nt.links.new(tcoord.outputs["Object"], noise.inputs["Vector"])

            ramp = nt.nodes.new("ShaderNodeMapRange")
            ramp.inputs["From Min"].default_value = 0.28
            ramp.inputs["From Max"].default_value = 0.74
            ramp.inputs["To Min"].default_value = 1.0 - grunge_strength
            ramp.inputs["To Max"].default_value = 1.0 + grunge_strength * 0.35
            nt.links.new(noise.outputs["Fac"], ramp.inputs["Value"])

            mix = nt.nodes.new("ShaderNodeMix")
            mix.data_type = "RGBA"
            mix.blend_type = "MULTIPLY"
            fac_s = get_socket(mix.inputs, "Factor_Float", "Factor", "Fac")
            a_s = get_socket(mix.inputs, "A_Color", "A")
            b_s = get_socket(mix.inputs, "B_Color", "B")
            res_s = get_socket(mix.outputs, "Result_Color", "Result")
            if fac_s is not None:
                fac_s.default_value = 1.0
            if a_s is not None:
                nt.links.new(prev_col, a_s)
            if b_s is not None:
                nt.links.new(ramp.outputs["Result"], b_s)
            if res_s is not None:
                nt.links.new(res_s, base_in)

    return mat


def _build_fresnel_glass_material(
    name: str,
    *,
    tint_rgba: tuple[float, float, float, float] = (0.90, 0.96, 0.95, 1.0),
    min_refl: float = 0.14,
    max_refl: float = 0.88,
    roughness: float = 0.030,
    waviness_strength: float = 0.014,
) -> bpy.types.Material:
    """Build physical Fresnel reflective + transparent glass with Cycles shadow-ray bypass."""
    mat = bpy.data.materials.new(name)
    nt = ensure_node_tree(mat)
    out = find_node_by_type(nt, "OUTPUT_MATERIAL") or nt.nodes.new("ShaderNodeOutputMaterial")
    for n in list(nt.nodes):
        if n != out:
            nt.nodes.remove(n)

    transp = nt.nodes.new("ShaderNodeBsdfTransparent")
    transp.inputs["Color"].default_value = tint_rgba

    glossy = nt.nodes.new("ShaderNodeBsdfGlossy")
    glossy.inputs["Color"].default_value = (0.94, 0.98, 1.0, 1.0)
    glossy.inputs["Roughness"].default_value = roughness

    if waviness_strength > 0.0:
        geom = nt.nodes.new("ShaderNodeNewGeometry")
        w_noise = nt.nodes.new("ShaderNodeTexNoise")
        w_noise.inputs["Scale"].default_value = 1.8
        w_noise.inputs["Detail"].default_value = 2.0
        nt.links.new(geom.outputs["Position"], w_noise.inputs["Vector"])
        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = waviness_strength
        bump.inputs["Distance"].default_value = 0.02
        nt.links.new(w_noise.outputs["Fac"], bump.inputs["Height"])
        nt.links.new(bump.outputs["Normal"], glossy.inputs["Normal"])

    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.30
    fres_map = nt.nodes.new("ShaderNodeMapRange")
    fres_map.inputs["To Min"].default_value = min_refl
    fres_map.inputs["To Max"].default_value = max_refl
    nt.links.new(lw.outputs["Fresnel"], fres_map.inputs["Value"])

    mix_refl = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(fres_map.outputs["Result"], mix_refl.inputs["Fac"])
    nt.links.new(transp.outputs[0], mix_refl.inputs[1])
    nt.links.new(glossy.outputs[0], mix_refl.inputs[2])

    lp = nt.nodes.new("ShaderNodeLightPath")
    mix_sh = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(lp.outputs["Is Shadow Ray"], mix_sh.inputs["Fac"])
    nt.links.new(mix_refl.outputs[0], mix_sh.inputs[1])
    nt.links.new(transp.outputs[0], mix_sh.inputs[2])
    nt.links.new(mix_sh.outputs[0], out.inputs["Surface"])
    return mat


def _build_tinted_sprig_foliage(
    name: str,
    tint_rgba: tuple[float, float, float, float],
    translucent_hex: str,
) -> bpy.types.Material:
    """Build an alpha-cutout sprig foliage shader tinted for distinct tree species."""
    sprig_alb = TEX_DIR / "foliage_leaf_sprig_cutout.png"
    sprig_alpha = TEX_DIR / "foliage_leaf_sprig_cutout_alpha.png"
    if sprig_alb.is_file() and sprig_alpha.is_file():
        mat = build_alpha_foliage_material(
            name,
            sprig_alb,
            alpha_path=sprig_alpha,
            translucent_factor=0.42,
            translucent_tint_hex=translucent_hex,
            roughness_default=0.58,
            ao_strength=0.28,
        )
    else:
        return _build_simple_pbr(name, tint_rgba, roughness=0.65, translucent=0.35)

    nt = ensure_node_tree(mat)
    bsdf = find_node_by_type(nt, "BSDF_PRINCIPLED")
    if bsdf is not None:
        base_in = get_socket(bsdf.inputs, "Base Color")
        if base_in is not None and base_in.is_linked:
            prev_col = base_in.links[0].from_socket
            mix = nt.nodes.new("ShaderNodeMix")
            mix.data_type = "RGBA"
            mix.blend_type = "MULTIPLY"
            fac_s = get_socket(mix.inputs, "Factor_Float", "Factor", "Fac")
            a_s = get_socket(mix.inputs, "A_Color", "A")
            b_s = get_socket(mix.inputs, "B_Color", "B")
            res_s = get_socket(mix.outputs, "Result_Color", "Result")
            if fac_s is not None:
                fac_s.default_value = 1.0
            if a_s is not None:
                nt.links.new(prev_col, a_s)
            if b_s is not None:
                b_s.default_value = tint_rgba
            if res_s is not None:
                nt.links.new(res_s, base_in)
    return mat


def _build_material_library() -> dict[str, bpy.types.Material]:
    """Create all 11 physically-tuned `SLOT_*` PBR materials from generated seamless textures."""
    specs: list[tuple[str, str, float, float, float, float, float]] = [
        # (slot_name, tex_base, uv_scale, metallic, bump_str, normal_str, ao_str)
        ("SLOT_WOOD_DESK", "wood_desk_aged", 1.2, 0.0, 0.14, 0.75, 0.34),
        ("SLOT_WOOD_FLOOR", "wood_floor_planks", 0.55, 0.0, 0.16, 0.85, 0.30),
        ("SLOT_WALL_PLASTER", "wall_plaster_aged", 0.45, 0.0, 0.15, 0.70, 0.36),
        ("SLOT_DADO_GREEN", "wall_dado_green", 0.55, 0.0, 0.12, 0.65, 0.32),
        ("SLOT_CHALKBOARD", "chalkboard_slate", 0.35, 0.0, 0.08, 0.45, 0.20),
        ("SLOT_TERRAZZO_FLOOR", "terrazzo_corridor", 0.60, 0.0, 0.08, 0.50, 0.22),
        ("SLOT_BRICK_RED", "brick_red_weathered", 0.95, 0.0, 0.24, 1.18, 0.38),
        ("SLOT_STUCCO_EXTERIOR", "wall_plaster_aged", 0.40, 0.0, 0.18, 0.80, 0.35),
        ("SLOT_CONCRETE_AGED", "concrete_aged", 0.35, 0.0, 0.20, 0.95, 0.36),
        ("SLOT_METAL_IRON", "metal_iron_aged", 1.2, 0.55, 0.14, 0.65, 0.30),
        ("SLOT_BARK_TREE", "bark_sycamore", 0.65, 0.0, 0.25, 1.15, 0.35),
    ]

    lib: dict[str, bpy.types.Material] = {}
    for slot, base, uv_s, met, b_str, n_str, ao_s in specs:
        albedo, normal, bump, rough = _tex_stem(base)
        mat = build_uv_handpainted_material(
            slot,
            albedo,
            normal_path=normal,
            bump_path=bump,
            roughness_path=rough,
            uv_scale=(uv_s, uv_s),
            metallic=met,
            bump_strength=b_str,
            normal_strength=n_str,
            ao_strength=ao_s,
        )
        # Apply Cycles raytraced edge bevel + organic weathering variation to architectural slots
        if slot in (
            "SLOT_BRICK_RED",
            "SLOT_CONCRETE_AGED",
            "SLOT_WALL_PLASTER",
            "SLOT_STUCCO_EXTERIOR",
            "SLOT_DADO_GREEN",
            "SLOT_WOOD_DESK",
            "SLOT_METAL_IRON",
        ):
            _add_physical_edge_bevel_and_weathering(
                mat,
                bevel_radius_m=0.018 if "BRICK" in slot or "CONCRETE" in slot else 0.015,
                grunge_scale=0.35 if "BRICK" in slot or "CONCRETE" in slot else 0.55,
                grunge_strength=0.26 if "BRICK" in slot or "CONCRETE" in slot else 0.16,
            )
        lib[slot] = mat

    # Translucent + slightly sheer backlit linen curtain shader (sunlight glows through gauze!)
    c_alb, c_norm, c_bump, c_rough = _tex_stem("curtain_linen_sheer")
    curtain_mat = build_uv_handpainted_material(
        "SLOT_FABRIC_CURTAIN",
        c_alb,
        normal_path=c_norm,
        bump_path=c_bump,
        roughness_path=c_rough,
        uv_scale=(2.6, 2.6),
        bump_strength=0.14,
        normal_strength=0.65,
        ao_strength=0.15,
    )
    _add_translucency_to_material(
        curtain_mat, translucent_factor=0.56, tint_rgba=(1.0, 0.94, 0.78, 1.0)
    )
    # Mix 18% physical Transparent BSDF so sheer cotton gauze gently reveals exterior light/trees
    cnt = ensure_node_tree(curtain_mat)
    cout = find_node_by_type(cnt, "OUTPUT_MATERIAL")
    if cout is not None and cout.inputs["Surface"].is_linked:
        prev_sock = cout.inputs["Surface"].links[0].from_socket
        transp = cnt.nodes.new("ShaderNodeBsdfTransparent")
        transp.inputs["Color"].default_value = (1.0, 0.96, 0.88, 1.0)
        sheer_mix = cnt.nodes.new("ShaderNodeMixShader")
        sheer_mix.inputs[0].default_value = 0.20
        cnt.links.new(prev_sock, sheer_mix.inputs[1])
        cnt.links.new(transp.outputs[0], sheer_mix.inputs[2])
        cnt.links.new(sheer_mix.outputs[0], cout.inputs["Surface"])
    lib["SLOT_FABRIC_CURTAIN"] = curtain_mat

    # Feathery alpha-cutout backlit sycamore foliage shader (zero blocky icosphere blobs!)
    sprig_alb = TEX_DIR / "foliage_leaf_sprig_cutout.png"
    sprig_alpha = TEX_DIR / "foliage_leaf_sprig_cutout_alpha.png"
    if sprig_alb.is_file() and sprig_alpha.is_file():
        lib["SLOT_FOLIAGE_LEAF"] = build_alpha_foliage_material(
            "SLOT_FOLIAGE_LEAF",
            sprig_alb,
            alpha_path=sprig_alpha,
            translucent_factor=0.45,
            translucent_tint_hex="#b5bd3a",
            roughness_default=0.58,
            ao_strength=0.28,
        )
    else:
        f_alb, f_norm, f_bump, f_rough = _tex_stem("foliage_sycamore_leaf")
        foliage_mat = build_uv_handpainted_material(
            "SLOT_FOLIAGE_LEAF",
            f_alb,
            normal_path=f_norm,
            bump_path=f_bump,
            roughness_path=f_rough,
            uv_scale=(0.85, 0.85),
            bump_strength=0.18,
            normal_strength=0.80,
            ao_strength=0.25,
        )
        _add_translucency_to_material(
            foliage_mat, translucent_factor=0.42, tint_rgba=(0.68, 0.72, 0.22, 1.0)
        )
        lib["SLOT_FOLIAGE_LEAF"] = foliage_mat

    # Physical Fresnel reflective + shadow-bypassing architectural window glass
    lib["SLOT_GLASS_CLEAR"] = _build_fresnel_glass_material(
        "SLOT_GLASS_CLEAR",
        tint_rgba=(0.90, 0.96, 0.95, 1.0),
        min_refl=0.14,
        max_refl=0.88,
        roughness=0.028,
        waviness_strength=0.012,
    )

    # Weathered clay roof tiles directly in shared library so SLOT_ROOF_TILE never stays unbound
    rt_alb, rt_norm, rt_bump, rt_rough = _tex_stem("roof_tiles_clay")
    if rt_alb.is_file():
        lib["SLOT_ROOF_TILE"] = _add_physical_edge_bevel_and_weathering(
            build_uv_handpainted_material(
                "SLOT_ROOF_TILE",
                rt_alb,
                normal_path=rt_norm,
                bump_path=rt_bump,
                roughness_path=rt_rough,
                uv_scale=(0.55, 0.55),
                bump_strength=0.25,
                normal_strength=1.25,
                ao_strength=0.40,
            ),
            bevel_radius_m=0.025,
            grunge_scale=0.35,
            grunge_strength=0.26,
        )

    return lib


def _build_mountain_basin_material() -> bpy.types.Material:
    """Build slope- & elevation-blended wooded-foothill, rocky-crag & misty-peak mountain shader."""
    mat = bpy.data.materials.new("HeroMat_MountainBasinRidges")
    nt = ensure_node_tree(mat)
    bsdf = find_node_by_type(nt, "BSDF_PRINCIPLED")
    if bsdf is None:
        return mat

    geom = nt.nodes.new("ShaderNodeNewGeometry")
    sep_pos = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(geom.outputs["Position"], sep_pos.inputs["Vector"])
    sep_nrm = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(geom.outputs["Normal"], sep_nrm.inputs["Vector"])

    # Multi-scale forest canopy clumps & mountain rock strata breakup
    noise_macro = nt.nodes.new("ShaderNodeTexNoise")
    noise_macro.inputs["Scale"].default_value = 0.024
    noise_macro.inputs["Detail"].default_value = 9.0
    noise_macro.inputs["Roughness"].default_value = 0.72
    nt.links.new(geom.outputs["Position"], noise_macro.inputs["Vector"])

    noise_canopy = nt.nodes.new("ShaderNodeTexNoise")
    noise_canopy.inputs["Scale"].default_value = 0.24
    noise_canopy.inputs["Detail"].default_value = 8.0
    noise_canopy.inputs["Roughness"].default_value = 0.78
    nt.links.new(geom.outputs["Position"], noise_canopy.inputs["Vector"])

    noise_rock = nt.nodes.new("ShaderNodeTexVoronoi")
    noise_rock.feature = "F1"
    noise_rock.inputs["Scale"].default_value = 0.09
    nt.links.new(geom.outputs["Position"], noise_rock.inputs["Vector"])

    # Perturb world Z with macro noise so wooded elevation bands weave organically across slopes
    z_jitter = nt.nodes.new("ShaderNodeMath")
    z_jitter.operation = "MULTIPLY_ADD"
    z_jitter.inputs[1].default_value = 28.0
    z_jitter.inputs[2].default_value = -14.0
    nt.links.new(noise_macro.outputs["Fac"], z_jitter.inputs[0])

    z_add = nt.nodes.new("ShaderNodeMath")
    z_add.operation = "ADD"
    nt.links.new(sep_pos.outputs["Z"], z_add.inputs[0])
    nt.links.new(z_jitter.outputs["Value"], z_add.inputs[1])

    z_norm = nt.nodes.new("ShaderNodeMapRange")
    z_norm.inputs["From Min"].default_value = 2.0
    z_norm.inputs["From Max"].default_value = 96.0
    z_norm.inputs["To Min"].default_value = 0.0
    z_norm.inputs["To Max"].default_value = 1.0
    nt.links.new(z_add.outputs["Value"], z_norm.inputs["Value"])

    # 4-stop Chinese mountain forest palette: mossy foothill -> deep pine -> jade -> misty peak
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    cr = ramp.color_ramp
    cr.elements[0].position = 0.0
    cr.elements[0].color = (0.08, 0.14, 0.05, 1.0)
    cr.elements[1].position = 0.34
    cr.elements[1].color = (0.05, 0.11, 0.06, 1.0)
    e_mid = cr.elements.new(0.68)
    e_mid.color = (0.07, 0.13, 0.11, 1.0)
    e_top = cr.elements.new(0.95)
    e_top.color = (0.13, 0.19, 0.22, 1.0)
    nt.links.new(z_norm.outputs["Result"], ramp.inputs["Fac"])

    # Expose weathered rocky crags only on sheer steep cliff faces (Normal.Z < 0.58)
    slope_mask = nt.nodes.new("ShaderNodeMapRange")
    slope_mask.inputs["From Min"].default_value = 0.36
    slope_mask.inputs["From Max"].default_value = 0.58
    slope_mask.inputs["To Min"].default_value = 0.78
    slope_mask.inputs["To Max"].default_value = 0.0
    nt.links.new(sep_nrm.outputs["Z"], slope_mask.inputs["Value"])

    rock_mix = nt.nodes.new("ShaderNodeMix")
    rock_mix.data_type = "RGBA"
    rock_mix.blend_type = "MIX"
    rfac = get_socket(rock_mix.inputs, "Factor_Float", "Factor", "Fac")
    ra = get_socket(rock_mix.inputs, "A_Color", "A")
    rb = get_socket(rock_mix.inputs, "B_Color", "B")
    rres = get_socket(rock_mix.outputs, "Result_Color", "Result")
    if rfac is not None:
        nt.links.new(slope_mask.outputs["Result"], rfac)
    if ra is not None:
        nt.links.new(ramp.outputs["Color"], ra)
    if rb is not None:
        rb.default_value = (0.20, 0.19, 0.17, 1.0)

    # Strong wooded-canopy light/shadow clumping breakup so slopes never read flat
    shade_map = nt.nodes.new("ShaderNodeMapRange")
    shade_map.inputs["From Min"].default_value = 0.22
    shade_map.inputs["From Max"].default_value = 0.78
    shade_map.inputs["To Min"].default_value = 0.56
    shade_map.inputs["To Max"].default_value = 1.28
    nt.links.new(noise_canopy.outputs["Fac"], shade_map.inputs["Value"])

    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.blend_type = "MULTIPLY"
    fac_s = get_socket(mix.inputs, "Factor_Float", "Factor", "Fac")
    a_s = get_socket(mix.inputs, "A_Color", "A")
    b_s = get_socket(mix.inputs, "B_Color", "B")
    res_s = get_socket(mix.outputs, "Result_Color", "Result")
    if fac_s is not None:
        fac_s.default_value = 1.0
    if a_s is not None and rres is not None:
        nt.links.new(rres, a_s)
    if b_s is not None:
        nt.links.new(shade_map.outputs["Result"], b_s)
    base_in = get_socket(bsdf.inputs, "Base Color")
    if base_in is not None and res_s is not None:
        nt.links.new(res_s, base_in)

    # Layered forest-canopy + rock-ridge relief bump
    bump_sum = nt.nodes.new("ShaderNodeMath")
    bump_sum.operation = "MULTIPLY_ADD"
    bump_sum.inputs[1].default_value = 0.65
    nt.links.new(noise_canopy.outputs["Fac"], bump_sum.inputs[0])
    nt.links.new(noise_rock.outputs["Distance"], bump_sum.inputs[2])

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.82
    bump.inputs["Distance"].default_value = 2.8
    nt.links.new(bump_sum.outputs["Value"], bump.inputs["Height"])
    norm_in = get_socket(bsdf.inputs, "Normal")
    if norm_in is not None:
        nt.links.new(bump.outputs["Normal"], norm_in)
    rough_in = get_socket(bsdf.inputs, "Roughness")
    if rough_in is not None:
        rough_in.default_value = 0.95
    return mat


def _apply_hero_storytelling_overrides() -> None:
    """Bind bespoke decals & textured PBR hero shaders for photographic realism."""
    slogan_file = (
        "slogan_banner_decal_cropped.png"
        if (TEX_DIR / "slogan_banner_decal_cropped.png").is_file()
        else "slogan_banner_decal.png"
    )
    decal_map: list[tuple[str, str, str, float]] = [
        ("prop_slogan_banner", slogan_file, "XZ", 0.78),
        ("prop_china_wall_map", "china_map_decal.png", "XZ", 0.80),
        ("ext_school_nameplate_sign_Face", "school_plaque_decal.png", "YZ", 0.52),
        ("prop_fire_extinguisher_box_Sign", "fire_hydrant_decal.png", "YZ", 0.42),
        ("env_corner_tuck_shop_Sign", "tuck_shop_sign_decal.png", "XZ", 0.62),
        ("env_corner_tuck_shop_Menu", "tuck_shop_menu_decal.png", "XZ", 0.84),
        ("env_street_newspaper_kiosk_Sign", "newspaper_kiosk_decal.png", "XZ", 0.56),
        ("env_vintage_apartment_block_Sign", "shopfront_sign_decal.png", "XZ", 0.58),
        ("env_vintage_payphone_booth_Sign", "payphone_sign_decal.png", "XZ", 0.48),
        ("env_street_repair_stall_Sign", "repair_stall_sign_decal.png", "XZ", 0.72),
        ("prop_street_bulletin_signpost_Board", "street_bulletin_decal.png", "XZ", 0.84),
        ("prop_street_bulletin_signpost_Sign", "street_sign_decal.png", "XZ", 0.34),
        ("prop_street_vendor_pushcart_Sign", "pushcart_sign_decal.png", "XZ", 0.64),
        ("yard_flagpole_and_flag_Flag", "red_flag_fabric.png", "XZ", 0.78),
        ("yard_notice_kiosk_Board", "notice_kiosk_decal.png", "XZ", 0.84),
        ("yard_notice_kiosk_BoardBack", "notice_kiosk_decal.png", "XZ", 0.84),
        ("site_main_iron_gate_Sign", "gate_arch_sign_decal.png", "XZ", 0.55),
        ("site_main_iron_gate_SignBack", "gate_arch_sign_back_decal.png", "XZ", 0.55),
        ("env_town_supply_coop_Sign", "town_coop_sign_decal.png", "XZ", 0.55),
        ("env_town_cinema_hall_Sign", "town_cinema_sign_decal.png", "XZ", 0.58),
        ("env_town_post_clinic_Sign", "town_post_sign_decal.png", "XZ", 0.55),
        ("env_town_two_story_shophouse_Sign", "town_shophouse_sign_decal.png", "XZ", 0.72),
        ("prop_town_bus_stop_kiosk_Sign", "town_bus_stop_decal.png", "XZ", 0.65),
    ]
    flip_x_prefixes = {
        "env_corner_tuck_shop_Sign",
        "env_corner_tuck_shop_Menu",
        "env_street_newspaper_kiosk_Sign",
        "env_vintage_apartment_block_Sign",
        "ext_school_nameplate_sign_Face",
        "prop_fire_extinguisher_box_Sign",
        "yard_notice_kiosk_BoardBack",
        "site_main_iron_gate_SignBack",
    }
    decal_mats: dict[str, bpy.types.Material] = {}
    for prefix, fname, axis, rough in decal_map:
        img_p = TEX_DIR / fname
        if img_p.is_file():
            em_str = 0.30 if prefix.startswith("yard_notice_kiosk_Board") else 0.0
            dmat = _build_decal_material(
                f"HeroDecal_{prefix}",
                img_p,
                roughness=rough,
                axis=axis,
                flip_x=(prefix in flip_x_prefixes),
                emission_strength=em_str,
            )
            if prefix == "yard_flagpole_and_flag_Flag":
                _add_translucency_to_material(
                    dmat, translucent_factor=0.22, tint_rgba=(0.85, 0.14, 0.08, 1.0)
                )
            decal_mats[prefix] = dmat

    chalkboard_p = TEX_DIR / "chalkboard_slate_albedo.png"
    chalkboard_mat = (
        _build_decal_material("HeroDecal_Chalkboard", chalkboard_p, roughness=0.88, axis="XZ")
        if chalkboard_p.is_file()
        else None
    )

    clock_dial_p = TEX_DIR / "clock_dial_decal.png"
    clock_mat = (
        _build_decal_material("HeroDecal_ClockDial", clock_dial_p, roughness=0.55, axis="XZ")
        if clock_dial_p.is_file()
        else None
    )

    # Textured weathered clay roof tiles for pitched roofs & town roofs
    r_alb, r_norm, r_bump, r_rough = _tex_stem("roof_tiles_clay")
    roof_tile_mat = (
        _add_physical_edge_bevel_and_weathering(
            build_uv_handpainted_material(
                "HeroMat_ClayRoofTiles",
                r_alb,
                normal_path=r_norm,
                bump_path=r_bump,
                roughness_path=r_rough,
                uv_scale=(0.55, 0.55),
                bump_strength=0.25,
                normal_strength=1.25,
                ao_strength=0.40,
            ),
            bevel_radius_m=0.025,
            grunge_scale=0.35,
            grunge_strength=0.26,
        )
        if r_alb.is_file()
        else None
    )

    # Textured weathered vintage green-painted wood for classroom casement windows (not flat RGB!)
    g_alb, g_norm, g_bump, g_rough = _tex_stem("wall_dado_green")
    window_green_mat = build_uv_handpainted_material(
        "HeroMat_WindowGreenWood",
        g_alb,
        normal_path=g_norm,
        bump_path=g_bump,
        roughness_path=g_rough,
        uv_scale=(1.4, 1.4),
        bump_strength=0.18,
        normal_strength=0.85,
        ao_strength=0.36,
    )

    # Textured lush meadow grass ground (solid, non-alpha) for 320 m surrounding terrain skirt
    f_alb, f_norm, f_bump, f_rough = _tex_stem("foliage_sycamore_leaf")
    ground_grass_mat = build_uv_handpainted_material(
        "HeroMat_MeadowGrassGround",
        f_alb,
        normal_path=f_norm,
        bump_path=f_bump,
        roughness_path=f_rough,
        uv_scale=(0.25, 0.25),
        bump_strength=0.20,
        normal_strength=0.75,
        ao_strength=0.30,
    )

    # Period-accurate accent shaders for signature 1980s props
    satchel_mat = _build_simple_pbr("Accent_OliveCanvas", (0.24, 0.27, 0.16, 1.0), roughness=0.88)
    pencil_mat = _build_simple_pbr(
        "Accent_VintageGreenTin", (0.14, 0.28, 0.18, 1.0), roughness=0.36, metallic=0.65, coat=0.25
    )
    paper_mat = _build_simple_pbr("Accent_AgedPaper", (0.86, 0.81, 0.68, 1.0), roughness=0.86)
    enamel_mug_mat = _build_simple_pbr(
        "Accent_CreamEnamel", (0.90, 0.88, 0.82, 1.0), roughness=0.18, coat=0.65
    )
    globe_mat = _build_simple_pbr(
        "Accent_VintageGlobe", (0.28, 0.48, 0.56, 1.0), roughness=0.35, coat=0.35
    )
    globe_map_p = TEX_DIR / "globe_world_map_decal.png"
    globe_map_mat = (
        _build_spherical_globe_material("HeroDecal_VintageGlobeMap", globe_map_p)
        if globe_map_p.is_file()
        else globe_mat
    )
    dark_leather_mat = _build_simple_pbr(
        "Accent_DarkLeather", (0.14, 0.06, 0.03, 1.0), roughness=0.42, coat=0.25
    )
    chrome_bright_mat = _build_simple_pbr(
        "Accent_ChromeBright", (0.84, 0.86, 0.88, 1.0), roughness=0.14, metallic=0.95
    )
    couplet_red_mat = _build_simple_pbr(
        "Accent_CoupletRed", (0.64, 0.04, 0.03, 1.0), roughness=0.68
    )
    ember_glow_mat = _build_simple_pbr("Accent_EmberGlow", (0.95, 0.28, 0.04, 1.0), roughness=0.55)
    em_bsdf = find_node_by_type(ensure_node_tree(ember_glow_mat), "BSDF_PRINCIPLED")
    if em_bsdf is not None:
        ec_s = get_socket(em_bsdf.inputs, "Emission Color")
        es_s = get_socket(em_bsdf.inputs, "Emission Strength")
        if ec_s is not None:
            ec_s.default_value = (1.0, 0.36, 0.06, 1.0)
        if es_s is not None:
            es_s.default_value = 4.5
    flag_red_mat = _build_simple_pbr(
        "Accent_RedFlagCloth", (0.62, 0.03, 0.03, 1.0), roughness=0.80, translucent=0.18
    )
    enamel_lamp_mat = _build_simple_pbr(
        "Accent_EnamelGreenLamp", (0.10, 0.24, 0.16, 1.0), roughness=0.22, metallic=0.35, coat=0.55
    )
    fan_mint_mat = _build_simple_pbr(
        "Accent_VintageMintFan", (0.48, 0.62, 0.56, 1.0), roughness=0.34, metallic=0.45
    )
    distant_hills_mat = _build_mountain_basin_material()
    wash_trough_mat = _build_simple_pbr(
        "Accent_AgedPorcelain", (0.84, 0.82, 0.76, 1.0), roughness=0.22, coat=0.55
    )
    fire_box_mat = _build_simple_pbr(
        "Accent_FireRedEnamel", (0.52, 0.055, 0.045, 1.0), roughness=0.34, metallic=0.40, coat=0.35
    )
    brass_gold_mat = _build_simple_pbr(
        "Accent_BrassGold", (0.82, 0.62, 0.22, 1.0), roughness=0.26, metallic=0.88, coat=0.20
    )
    basketball_orange_mat = _build_simple_pbr(
        "Accent_BasketballOrange", (0.72, 0.22, 0.05, 1.0), roughness=0.62
    )
    enamel_rim_blue_mat = _build_simple_pbr(
        "Accent_EnamelBlueRim", (0.06, 0.14, 0.36, 1.0), roughness=0.22, coat=0.55
    )
    chalk_yellow_mat = _build_simple_pbr(
        "Accent_ChalkYellow", (0.94, 0.80, 0.28, 1.0), roughness=0.92
    )
    dark_rubber_mat = _build_simple_pbr(
        "Accent_DarkRubber", (0.04, 0.04, 0.045, 1.0), roughness=0.68
    )
    navy_cloth_mat = _build_simple_pbr(
        "Accent_NavyCottonJacket", (0.09, 0.14, 0.24, 1.0), roughness=0.88
    )
    straw_mat = _build_simple_pbr("Accent_WovenStrawCoir", (0.68, 0.54, 0.30, 1.0), roughness=0.86)
    book_red_mat = _build_simple_pbr(
        "Accent_TextbookCrimson", (0.48, 0.10, 0.08, 1.0), roughness=0.72
    )
    book_blue_mat = _build_simple_pbr(
        "Accent_TextbookSlateBlue", (0.12, 0.22, 0.36, 1.0), roughness=0.72
    )
    acoustic_cloth_mat = _build_simple_pbr(
        "Accent_SpeakerCloth", (0.34, 0.29, 0.22, 1.0), roughness=0.92
    )
    porch_bulb_glow_mat = _build_simple_pbr(
        "Accent_PorchWarmBulb", (1.0, 0.86, 0.60, 1.0), roughness=0.18, coat=0.45
    )
    p_bsdf = find_node_by_type(ensure_node_tree(porch_bulb_glow_mat), "BSDF_PRINCIPLED")
    if p_bsdf is not None:
        em_col = get_socket(p_bsdf.inputs, "Emission Color")
        em_str = get_socket(p_bsdf.inputs, "Emission Strength")
        if em_col is not None:
            em_col.default_value = (1.0, 0.78, 0.42, 1.0)
        if em_str is not None:
            em_str.default_value = 1.6
    laundry_sky_blue_mat = _build_simple_pbr(
        "Accent_LaundrySkyBlue", (0.36, 0.56, 0.74, 1.0), roughness=0.88, translucent=0.16
    )
    laundry_floral_coral_mat = _build_simple_pbr(
        "Accent_LaundryFloralCoral", (0.76, 0.24, 0.22, 1.0), roughness=0.86, translucent=0.14
    )
    laundry_cream_linen_mat = _build_simple_pbr(
        "Accent_LaundryCreamLinen", (0.92, 0.88, 0.78, 1.0), roughness=0.88, translucent=0.20
    )
    laundry_indigo_mat = _build_simple_pbr(
        "Accent_LaundryIndigo", (0.11, 0.17, 0.30, 1.0), roughness=0.88
    )
    terracotta_pot_mat = _build_simple_pbr(
        "Accent_TerracottaPot", (0.54, 0.24, 0.14, 1.0), roughness=0.76
    )
    balcony_foliage_mat = _build_simple_pbr(
        "Accent_BalconyFoliage", (0.16, 0.34, 0.14, 1.0), roughness=0.68, translucent=0.22
    )
    blossom_gold_red_mat = _build_simple_pbr(
        "Accent_BlossomGoldRed", (0.84, 0.18, 0.10, 1.0), roughness=0.62
    )
    arch_glass_mat = _build_fresnel_glass_material(
        "HeroMat_ArchReflectiveGlass",
        tint_rgba=(0.30, 0.38, 0.42, 1.0),
        min_refl=0.24,
        max_refl=0.92,
        roughness=0.032,
        waviness_strength=0.018,
    )
    clear_display_glass_mat = _build_fresnel_glass_material(
        "HeroMat_ClearDisplayGlass",
        tint_rgba=(0.95, 0.97, 0.96, 1.0),
        min_refl=0.05,
        max_refl=0.42,
        roughness=0.022,
        waviness_strength=0.008,
    )
    distant_glass_mat = _build_simple_pbr(
        "HeroMat_DistantReflectiveGlass",
        (0.04, 0.08, 0.11, 1.0),
        roughness=0.04,
        metallic=0.15,
        coat=0.88,
    )
    dark_room_mat = _build_simple_pbr(
        "Accent_DarkRoomInterior", (0.035, 0.04, 0.05, 1.0), roughness=0.94
    )
    warm_room_mat = _build_simple_pbr("Accent_WarmLitRoom", (0.86, 0.72, 0.50, 1.0), roughness=0.90)
    w_bsdf = find_node_by_type(ensure_node_tree(warm_room_mat), "BSDF_PRINCIPLED")
    if w_bsdf is not None:
        w_ec = get_socket(w_bsdf.inputs, "Emission Color")
        w_es = get_socket(w_bsdf.inputs, "Emission Strength")
        if w_ec is not None:
            w_ec.default_value = (1.0, 0.76, 0.42, 1.0)
        if w_es is not None:
            w_es.default_value = 0.65

    foliage_deep_pine = _build_tinted_sprig_foliage(
        "Foliage_DeepPineGreen", (0.24, 0.56, 0.30, 1.0), "#204a28"
    )
    foliage_jade_green = _build_tinted_sprig_foliage(
        "Foliage_ForestJadeGreen", (0.38, 0.72, 0.34, 1.0), "#35682a"
    )
    foliage_autumn_amber = _build_tinted_sprig_foliage(
        "Foliage_AutumnAmber", (1.22, 0.72, 0.24, 1.0), "#b56a1e"
    )

    for obj in list(bpy.data.objects):
        if obj.type != "MESH" or obj.data is None:
            continue
        name = obj.name

        for prefix, dmat in sorted(decal_mats.items(), key=lambda kv: -len(kv[0])):
            if name.startswith(prefix) and len(obj.data.materials) > 0:
                obj.data.materials[0] = dmat
                break
        if (
            name.startswith("furn_chalkboard_framed")
            and chalkboard_mat is not None
            and len(obj.data.materials) > 1
        ):
            obj.data.materials[1] = chalkboard_mat
            if len(obj.data.materials) > 5:
                obj.data.materials[2] = brass_gold_mat
                obj.data.materials[3] = paper_mat
                obj.data.materials[4] = chalk_yellow_mat
                obj.data.materials[5] = flag_red_mat
        if (
            name.startswith("furn_wall_clock_vintage")
            and clock_mat is not None
            and len(obj.data.materials) > 1
        ):
            obj.data.materials[1] = clock_mat
            if len(obj.data.materials) > 4:
                obj.data.materials[3] = brass_gold_mat
                obj.data.materials[4] = flag_red_mat

        if roof_tile_mat is not None and name.startswith(
            ("ext_pitched_roof_main", "ext_roof_ridge_and_eaves")
        ):
            obj.data.materials[0] = roof_tile_mat
        elif (
            roof_tile_mat is not None
            and name.startswith("context_distant_town_roofs_3d")
            and len(obj.data.materials) > 1
        ):
            obj.data.materials[1] = roof_tile_mat
            if len(obj.data.materials) > 3:
                obj.data.materials[3] = distant_glass_mat
            if len(obj.data.materials) > 8:
                obj.data.materials[6] = laundry_floral_coral_mat
                obj.data.materials[7] = laundry_sky_blue_mat
                obj.data.materials[8] = balcony_foliage_mat
            if len(obj.data.materials) > 9:
                obj.data.materials[9] = warm_room_mat
        elif (
            name.startswith(
                (
                    "env_town_supply_coop",
                    "env_town_cinema_hall",
                    "env_town_post_clinic",
                    "env_town_two_story_shophouse",
                    "env_town_courtyard_compound",
                    "prop_town_bus_stop_kiosk",
                )
            )
            and "_Sign" not in name
            and len(obj.data.materials) >= 15
        ):
            obj.data.materials[3] = arch_glass_mat
            if roof_tile_mat is not None:
                obj.data.materials[4] = roof_tile_mat
            obj.data.materials[8] = dark_room_mat
            obj.data.materials[9] = warm_room_mat
            obj.data.materials[10] = porch_bulb_glow_mat
            obj.data.materials[11] = couplet_red_mat
            obj.data.materials[12] = enamel_lamp_mat
            obj.data.materials[13] = laundry_sky_blue_mat
            obj.data.materials[14] = balcony_foliage_mat
        elif (
            roof_tile_mat is not None
            and len(obj.data.materials) > 6
            and name.startswith("env_vintage_apartment_block")
            and not name.startswith("env_vintage_apartment_block_Sign")
        ):
            obj.data.materials[4] = arch_glass_mat
            obj.data.materials[6] = roof_tile_mat
            if len(obj.data.materials) > 13:
                obj.data.materials[7] = laundry_sky_blue_mat
                obj.data.materials[8] = laundry_floral_coral_mat
                obj.data.materials[9] = laundry_cream_linen_mat
                obj.data.materials[10] = laundry_indigo_mat
                obj.data.materials[11] = terracotta_pot_mat
                obj.data.materials[12] = balcony_foliage_mat
                obj.data.materials[13] = blossom_gold_red_mat
            if len(obj.data.materials) > 16:
                obj.data.materials[15] = dark_room_mat
                obj.data.materials[16] = warm_room_mat
            if len(obj.data.materials) > 17:
                obj.data.materials[17] = porch_bulb_glow_mat
        elif (
            roof_tile_mat is not None
            and len(obj.data.materials) > 6
            and name.startswith("env_corner_tuck_shop")
            and not name.startswith(("env_corner_tuck_shop_Sign", "env_corner_tuck_shop_Menu"))
        ):
            obj.data.materials[6] = roof_tile_mat
            if len(obj.data.materials) > 9:
                obj.data.materials[7] = arch_glass_mat
                obj.data.materials[8] = dark_room_mat
                obj.data.materials[9] = warm_room_mat
        elif (
            name.startswith("yard_notice_kiosk")
            and not name.startswith(("yard_notice_kiosk_Board", "yard_notice_kiosk_BoardBack"))
            and len(obj.data.materials) > 4
        ):
            obj.data.materials[1] = clear_display_glass_mat
            if roof_tile_mat is not None:
                obj.data.materials[3] = roof_tile_mat
            obj.data.materials[4] = brass_gold_mat
        elif (
            roof_tile_mat is not None
            and name.startswith(("env_alley_courtyard_house", "ext_adjacent_school_wing"))
            and len(obj.data.materials) > 4
        ):
            obj.data.materials[3] = arch_glass_mat
            obj.data.materials[4] = roof_tile_mat
            if name.startswith("env_alley_courtyard_house") and len(obj.data.materials) > 15:
                obj.data.materials[8] = laundry_sky_blue_mat
                obj.data.materials[9] = laundry_floral_coral_mat
                obj.data.materials[10] = laundry_cream_linen_mat
                obj.data.materials[11] = terracotta_pot_mat
                obj.data.materials[12] = balcony_foliage_mat
                obj.data.materials[13] = blossom_gold_red_mat
                obj.data.materials[14] = dark_room_mat
                obj.data.materials[15] = warm_room_mat
            if name.startswith("env_alley_courtyard_house") and len(obj.data.materials) > 16:
                obj.data.materials[16] = porch_bulb_glow_mat
            if name.startswith("env_alley_courtyard_house") and len(obj.data.materials) > 18:
                obj.data.materials[17] = brass_gold_mat
                obj.data.materials[18] = couplet_red_mat
            elif name.startswith("ext_adjacent_school_wing") and len(obj.data.materials) > 8:
                obj.data.materials[6] = dark_room_mat
                obj.data.materials[7] = warm_room_mat
                obj.data.materials[8] = laundry_cream_linen_mat
        elif name.startswith("ext_facade_north_south_ends") and len(obj.data.materials) > 6:
            obj.data.materials[3] = arch_glass_mat
            obj.data.materials[4] = dark_room_mat
            obj.data.materials[5] = warm_room_mat
            obj.data.materials[6] = laundry_cream_linen_mat
        elif name.startswith("ext_facade_wall_bay_l2") and len(obj.data.materials) > 6:
            obj.data.materials[2] = arch_glass_mat
            obj.data.materials[4] = dark_room_mat
            obj.data.materials[5] = warm_room_mat
            obj.data.materials[6] = laundry_cream_linen_mat
        elif name.startswith("ext_facade_east_l2_wall") and len(obj.data.materials) > 5:
            obj.data.materials[3] = arch_glass_mat
            obj.data.materials[5] = dark_room_mat
        elif (
            roof_tile_mat is not None
            and name.startswith("yard_guard_booth_small")
            and len(obj.data.materials) > 5
        ):
            obj.data.materials[3] = arch_glass_mat
            obj.data.materials[5] = roof_tile_mat
            if len(obj.data.materials) > 9:
                obj.data.materials[7] = warm_room_mat
                obj.data.materials[8] = laundry_cream_linen_mat
                obj.data.materials[9] = porch_bulb_glow_mat
        elif name.startswith("site_courtyard_terrain") and len(obj.data.materials) > 1:
            obj.data.materials[1] = ground_grass_mat
        elif name.startswith("prop_canvas_schoolbag"):
            obj.data.materials[0] = satchel_mat
        elif name.startswith("prop_tin_pencil_case"):
            obj.data.materials[0] = pencil_mat
            if len(obj.data.materials) > 2:
                obj.data.materials[2] = brass_gold_mat
            if len(obj.data.materials) > 4:
                obj.data.materials[4] = paper_mat
        elif name.startswith("prop_open_textbook"):
            obj.data.materials[0] = paper_mat
            if len(obj.data.materials) > 3:
                obj.data.materials[3] = flag_red_mat
        elif name.startswith("prop_book_stack_set"):
            obj.data.materials[0] = paper_mat
            if len(obj.data.materials) > 3:
                obj.data.materials[1] = book_red_mat
                obj.data.materials[2] = book_blue_mat
                obj.data.materials[3] = satchel_mat
        elif name.startswith("prop_wall_speaker_pa") and len(obj.data.materials) > 2:
            obj.data.materials[1] = acoustic_cloth_mat
            obj.data.materials[2] = brass_gold_mat
        elif name.startswith("prop_cleaning_corner_set") and len(obj.data.materials) > 4:
            obj.data.materials[2] = straw_mat
            obj.data.materials[3] = enamel_mug_mat
            obj.data.materials[4] = flag_red_mat
        elif name.startswith("prop_corridor_coat_hooks") and len(obj.data.materials) > 5:
            obj.data.materials[1] = brass_gold_mat
            obj.data.materials[2] = satchel_mat
            obj.data.materials[3] = navy_cloth_mat
            obj.data.materials[4] = flag_red_mat
            obj.data.materials[5] = straw_mat
        elif name.startswith("ext_entrance_stone_steps") and len(obj.data.materials) > 2:
            obj.data.materials[2] = straw_mat
        elif name.startswith("ext_entrance_portico_canopy") and len(obj.data.materials) > 3:
            obj.data.materials[3] = porch_bulb_glow_mat
        elif (
            name.startswith("ext_school_nameplate_sign")
            and not name.startswith("ext_school_nameplate_sign_Face")
            and len(obj.data.materials) > 1
        ):
            obj.data.materials[1] = brass_gold_mat
        elif name.startswith("yard_trash_bin_vintage") and len(obj.data.materials) > 3:
            obj.data.materials[2] = enamel_lamp_mat
            obj.data.materials[3] = paper_mat
        elif name.startswith("yard_wooden_bench") and len(obj.data.materials) > 2:
            obj.data.materials[2] = brass_gold_mat
        elif name.startswith("prop_chalk_box_eraser") and len(obj.data.materials) > 2:
            obj.data.materials[1] = paper_mat
            obj.data.materials[2] = chalk_yellow_mat
        elif name.startswith("prop_enamel_thermos_mug"):
            obj.data.materials[0] = enamel_mug_mat
            if len(obj.data.materials) > 1:
                obj.data.materials[1] = enamel_rim_blue_mat
            if len(obj.data.materials) > 3:
                obj.data.materials[3] = fire_box_mat
        elif name.startswith("yard_basketball_hoop") and len(obj.data.materials) > 3:
            obj.data.materials[3] = basketball_orange_mat
        elif name.startswith("prop_vintage_globe_Sphere"):
            obj.data.materials[0] = globe_map_mat
            if len(obj.data.materials) > 1:
                obj.data.materials[1] = brass_gold_mat
        elif name.startswith("prop_vintage_globe") and len(obj.data.materials) > 1:
            obj.data.materials[1] = brass_gold_mat
        elif name.startswith("yard_vintage_bicycle") and len(obj.data.materials) > 3:
            obj.data.materials[1] = dark_leather_mat
            obj.data.materials[2] = chrome_bright_mat
            obj.data.materials[3] = satchel_mat
        elif (
            name.startswith("yard_flagpole_and_flag")
            and not name.startswith("yard_flagpole_and_flag_Flag")
            and len(obj.data.materials) > 2
        ):
            obj.data.materials[2] = brass_gold_mat
        elif name.startswith(("arch_casement_window_sash", "arch_transom_hopper_window")):
            obj.data.materials[0] = window_green_mat
        elif name.startswith("furn_pendant_enamel_lamp"):
            obj.data.materials[0] = enamel_lamp_mat
        elif name.startswith("furn_ceiling_fan_vintage"):
            obj.data.materials[0] = fan_mint_mat
        elif name.startswith("prop_vintage_standing_fan"):
            if len(obj.data.materials) > 0:
                obj.data.materials[0] = fan_mint_mat
            if len(obj.data.materials) > 2:
                obj.data.materials[2] = enamel_mug_mat
            if len(obj.data.materials) > 3:
                obj.data.materials[3] = dark_rubber_mat
        elif (
            name.startswith("env_street_newspaper_kiosk")
            and not name.startswith("env_street_newspaper_kiosk_Sign")
            and len(obj.data.materials) > 4
        ):
            obj.data.materials[2] = arch_glass_mat
            obj.data.materials[4] = flag_red_mat
        elif (
            name.startswith("env_vintage_payphone_booth")
            and not name.startswith("env_vintage_payphone_booth_Sign")
            and len(obj.data.materials) > 4
        ):
            obj.data.materials[0] = enamel_lamp_mat
            obj.data.materials[1] = arch_glass_mat
            obj.data.materials[3] = fire_box_mat
            obj.data.materials[4] = porch_bulb_glow_mat
        elif (
            name.startswith("env_street_repair_stall")
            and not name.startswith("env_street_repair_stall_Sign")
            and len(obj.data.materials) > 5
        ):
            obj.data.materials[2] = dark_rubber_mat
            obj.data.materials[3] = book_blue_mat
            obj.data.materials[4] = enamel_mug_mat
            obj.data.materials[5] = fire_box_mat
            if len(obj.data.materials) > 6:
                obj.data.materials[6] = porch_bulb_glow_mat
        elif name.startswith("env_street_utility_poles") and len(obj.data.materials) > 3:
            obj.data.materials[3] = porch_bulb_glow_mat
        elif (
            name.startswith("prop_street_vendor_pushcart")
            and not name.startswith("prop_street_vendor_pushcart_Sign")
            and len(obj.data.materials) > 5
        ):
            obj.data.materials[2] = enamel_mug_mat
            obj.data.materials[3] = dark_rubber_mat
            obj.data.materials[4] = enamel_lamp_mat
            obj.data.materials[5] = flag_red_mat
        elif name.startswith("prop_vintage_cargo_tricycle") and len(obj.data.materials) > 4:
            obj.data.materials[2] = dark_rubber_mat
            obj.data.materials[3] = straw_mat
            obj.data.materials[4] = pencil_mat
        elif name.startswith("prop_street_coal_stove_set") and len(obj.data.materials) > 3:
            obj.data.materials[1] = dark_rubber_mat
            obj.data.materials[3] = enamel_mug_mat
            if len(obj.data.materials) > 5:
                obj.data.materials[5] = ember_glow_mat
        elif (
            roof_tile_mat is not None
            and name.startswith("prop_street_bulletin_signpost")
            and not name.startswith(
                ("prop_street_bulletin_signpost_Board", "prop_street_bulletin_signpost_Sign")
            )
            and len(obj.data.materials) > 3
        ):
            obj.data.materials[3] = roof_tile_mat
        elif (
            roof_tile_mat is not None
            and name.startswith("env_county_landmarks_tower")
            and len(obj.data.materials) > 5
        ):
            obj.data.materials[4] = roof_tile_mat
            obj.data.materials[5] = distant_glass_mat
        elif name.startswith("context_distant_hills_3d"):
            obj.data.materials[0] = distant_hills_mat
        elif name.startswith("context_distant_treeline_3d") and len(obj.data.materials) > 4:
            obj.data.materials[2] = foliage_jade_green
            obj.data.materials[3] = foliage_autumn_amber
            obj.data.materials[4] = foliage_deep_pine
        elif name.startswith("prop_ceramic_wash_trough"):
            obj.data.materials[0] = wash_trough_mat
            if len(obj.data.materials) > 4:
                obj.data.materials[3] = enamel_lamp_mat
                obj.data.materials[4] = flag_red_mat
        elif name.startswith("yard_bicycle_shed") and len(obj.data.materials) > 3:
            obj.data.materials[3] = enamel_lamp_mat
            if len(obj.data.materials) > 5:
                obj.data.materials[5] = porch_bulb_glow_mat
        elif name.startswith("prop_fire_extinguisher_box") and not name.startswith(
            ("prop_fire_extinguisher_box_Sign", "prop_fire_extinguisher_box_Glass")
        ):
            obj.data.materials[0] = fire_box_mat
            if len(obj.data.materials) > 4:
                obj.data.materials[2] = brass_gold_mat
                obj.data.materials[3] = dark_rubber_mat
                obj.data.materials[4] = enamel_mug_mat
        elif name.startswith("prop_trophy_notice_cabinet") and len(obj.data.materials) > 4:
            obj.data.materials[2] = brass_gold_mat
            obj.data.materials[3] = flag_red_mat
            obj.data.materials[4] = paper_mat
        elif name.startswith("tree_"):
            if len(obj.data.materials) > 0 and obj.data.materials[0] is None:
                bark_mat = bpy.data.materials.get("SLOT_BARK_TREE")
                if bark_mat is not None:
                    obj.data.materials[0] = bark_mat
            if len(obj.data.materials) > 1:
                if name.startswith("tree_cypress_perimeter"):
                    obj.data.materials[1] = foliage_deep_pine
                elif name.startswith(("tree_locust_old_courtyard", "tree_sycamore_hero_b")):
                    obj.data.materials[1] = foliage_jade_green


def _rebuild_upgraded_foliage() -> None:
    """Rebuild PR 6 upgraded botanical foliage & ivy .blend files before assembly."""
    for aid in REBUILD_ASSETS:
        mod = importlib.import_module(f"scenes.vintage_old_school.assets.{aid}.build")
        reset_empty_scene()
        mod.build()
        out_blend = SCENE_DIR / "assets" / aid / "asset.blend"
        bpy.ops.wm.save_as_mainfile(filepath=str(out_blend), copy=True)


def _assemble_campus(manifest: dict[str, Any]) -> tuple[int, dict[str, Any]]:
    reset_empty_scene()
    items = plan_assembly(MANIFEST_PATH)
    inst_plan = plan_instances(MANIFEST_PATH)

    loaded = 0
    for item in items:
        blend_path: Path = item["blend_path"]
        if not blend_path.is_file():
            continue
        col = ensure_collection(item["collection"])
        with bpy.data.libraries.load(str(blend_path), link=False) as (data_from, data_to):
            data_to.objects = list(data_from.objects)

        root_empty = bpy.data.objects.new(f"{item['id']}_ROOT", None)
        loc = list(item["location_m"])
        # Pull chalkboard & slogan 5.5 cm clear of front wall face (y=4.68) to prevent Z-fighting
        if item["id"] in ("furn_chalkboard_framed", "prop_slogan_banner", "prop_china_wall_map"):
            loc[1] -= 0.055
        root_empty.location = tuple(loc)
        root_empty.rotation_euler = item["rotation_rad"]
        root_empty.scale = item["scale"]
        col.objects.link(root_empty)
        for obj in data_to.objects:
            if obj is None:
                continue
            col.objects.link(obj)
            if obj.parent is None:
                obj.parent = root_empty
        loaded += 1

    for group_key in ("instances", "override_instances"):
        for rec in inst_plan[group_key]:
            if not rec["blend_path"].is_file():
                continue
            col = ensure_collection(rec["collection"])
            tmpl_col = _load_instance_template_collection(
                rec["asset_id"], rec["blend_path"], link=False
            )
            inst_empty = bpy.data.objects.new(rec["id"], None)
            inst_empty.instance_type = "COLLECTION"
            inst_empty.instance_collection = tmpl_col
            inst_empty.location = rec["location_m"]
            inst_empty.rotation_euler = rec["rotation_rad"]
            inst_empty.scale = rec["scale"]
            # Swing the middle override window sash open 36 deg for authentic breeze & light!
            if rec["id"] == "ovr_window_sash_open_mid":
                inst_empty.rotation_euler = (0.0, 0.0, math.radians(36.0))
            col.objects.link(inst_empty)

    cameras = setup_all_cameras(manifest)
    return loaded, cameras


def _soften_exterior_silhouettes_and_scatter_weeds() -> None:
    """Add real 3D Bevel modifiers to exterior masonry/buildings & wall-base weed tufts."""
    # 1. Physical Bevel modifier softens hard 90-deg silhouettes on all exterior buildings & props
    bevel_prefixes = ("ext_", "env_", "site_", "yard_")
    for obj in list(bpy.data.objects):
        if obj.type != "MESH" or not obj.name.startswith(bevel_prefixes):
            continue
        if (
            "terrain" in obj.name
            or "flag" in obj.name
            or "bicycle" in obj.name
            or "landmarks_tower" in obj.name
            or "repair_stall" in obj.name
            or "payphone_booth" in obj.name
            or obj.name.endswith(("_Sign", "_Menu", "_Board", "_Glass"))
        ):
            continue
        mod = obj.modifiers.new(name="ExteriorSoftBevel", type="BEVEL")
        mod.width = 0.016
        mod.segments = 2
        mod.limit_method = "ANGLE"
        mod.angle_limit = math.radians(32.0)
        mod.harden_normals = False

    # 2. Scatter organic 3D grass/weed tufts strictly along real wall/plinth seams
    grass_blend = SCENE_DIR / "assets" / "foliage_grass_tuft_cluster" / "asset.blend"
    if grass_blend.is_file():
        tmpl_grass = _load_instance_template_collection(
            "foliage_grass_tuft_cluster", grass_blend, link=False
        )
        fol_col = ensure_collection("04_Foliage")
        rng = random.Random(1991)
        # Hug masonry wall-to-ground seams only; skip main iron gate opening (x in [-12.2, -6.2])
        edge_zones = [
            (-24.0, -12.5, -20.95, -20.65),  # perimeter brick wall west of main gate
            (-5.8, 8.5, -20.95, -20.65),  # perimeter brick wall east of main gate
            (-4.2, -3.7, -4.5, 6.5),  # main school west plinth
            (-16.0, -15.2, -4.5, 10.0),  # adjacent school wing base
            (-30.5, -13.5, -33.75, -33.50),  # south apartment block wall plinth seam
        ]
        idx = 0
        for x0, x1, y0, y1 in edge_zones:
            for _ in range(14):
                inst = bpy.data.objects.new(f"Scatter_WallWeed_{idx:03d}", None)
                inst.instance_type = "COLLECTION"
                inst.instance_collection = tmpl_grass
                inst.location = (rng.uniform(x0, x1), rng.uniform(y0, y1), -0.05)
                inst.rotation_euler = (0.0, 0.0, rng.uniform(0.0, math.tau))
                sc = rng.uniform(0.65, 1.35)
                inst.scale = (sc, sc, sc * rng.uniform(0.65, 1.15))
                fol_col.objects.link(inst)
                idx += 1


def _add_atmosphere_and_scatter() -> None:
    """Add bounded physical classroom Tyndall volume, sunlit dust motes & courtyard leaf scatter."""
    atmo_col = ensure_collection("06_Atmosphere")

    # 1. Bounded volumetric air inside classroom for real physical Tyndall sunbeam god-rays
    vol_mesh = bpy.data.meshes.new("Classroom_Tyndall_Volume_Mesh")
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= 6.8
        v.co.y *= 9.0
        v.co.z = (v.co.z + 0.5) * 3.1
    bm.to_mesh(vol_mesh)
    bm.free()
    vol_obj = bpy.data.objects.new("Classroom_Tyndall_Volume", vol_mesh)
    vol_obj.location = (0.0, 0.0, 0.08)
    vol_mat = bpy.data.materials.new("Classroom_Volume_Scatter")
    nt = ensure_node_tree(vol_mat)
    out = find_node_by_type(nt, "OUTPUT_MATERIAL") or nt.nodes.new("ShaderNodeOutputMaterial")
    for n in list(nt.nodes):
        if n != out:
            nt.nodes.remove(n)
    scatter = nt.nodes.new("ShaderNodeVolumeScatter")
    scatter.inputs["Color"].default_value = (1.0, 0.90, 0.72, 1.0)
    scatter.inputs["Density"].default_value = 0.011
    scatter.inputs["Anisotropy"].default_value = 0.80
    nt.links.new(scatter.outputs["Volume"], out.inputs["Volume"])
    vol_obj.data.materials.append(vol_mat)
    atmo_col.objects.link(vol_obj)

    # 2. Delicate sunlit micro dust motes concentrated strictly inside the window sunbeams
    rng = random.Random(1988)
    dust_bm = bmesh.new()
    for _ in range(95):
        px = rng.uniform(-3.1, -0.4)
        py = rng.uniform(-2.2, 2.8)
        pz = rng.uniform(0.95, 2.45)
        r = rng.uniform(0.0012, 0.0022)
        res = bmesh.ops.create_icosphere(dust_bm, subdivisions=1, radius=r)
        for v in res["verts"]:
            v.co.x += px
            v.co.y += py
            v.co.z += pz
    dust_mesh = bpy.data.meshes.new("Sunlit_Dust_Motes_Mesh")
    dust_bm.to_mesh(dust_mesh)
    dust_bm.free()
    dust_obj = bpy.data.objects.new("Sunlit_Dust_Motes", dust_mesh)
    dust_mat = bpy.data.materials.new("Dust_Mote_Glow")
    dnt = ensure_node_tree(dust_mat)
    dbsdf = find_node_by_type(dnt, "BSDF_PRINCIPLED")
    if dbsdf is not None:
        em_col = get_socket(dbsdf.inputs, "Emission Color")
        em_str = get_socket(dbsdf.inputs, "Emission Strength")
        if em_col is not None:
            em_col.default_value = (1.0, 0.88, 0.58, 1.0)
        if em_str is not None:
            em_str.default_value = 1.15
    dust_obj.data.materials.append(dust_mat)
    atmo_col.objects.link(dust_obj)

    # 3. Courtyard fallen autumn sycamore leaves scatter (140 3D instances)
    leaf_blend = SCENE_DIR / "assets" / "foliage_fallen_leaf_geo" / "asset.blend"
    if leaf_blend.is_file():
        tmpl_leaf = _load_instance_template_collection(
            "foliage_fallen_leaf_geo", leaf_blend, link=False
        )
        fol_col = ensure_collection("04_Foliage")
        for idx in range(140):
            inst = bpy.data.objects.new(f"Scatter_FallenLeaf_{idx:03d}", None)
            inst.instance_type = "COLLECTION"
            inst.instance_collection = tmpl_leaf
            inst.location = (
                rng.uniform(-16.0, -4.5),
                rng.uniform(-18.0, 5.0),
                -0.04,
            )
            inst.rotation_euler = (0.0, 0.0, rng.uniform(0.0, math.tau))
            sc = rng.uniform(0.85, 1.45)
            inst.scale = (sc, sc, sc)
            fol_col.objects.link(inst)


def _setup_24fps_animation() -> None:
    """Configure 24 fps timeline (1..120) and keyframe fans, clock hands, swings & dolly."""
    scene = bpy.context.scene
    scene.render.fps = 24
    scene.frame_start = 1
    scene.frame_end = 120
    scene.frame_set(1)

    for obj in bpy.data.objects:
        if obj.name.startswith("PIVOT_FAN_BLADES_STAND"):
            # Standing fan rotor faces -Y (XZ plane) -> spin around local Y axis
            obj.rotation_euler = (0.0, 0.0, 0.0)
            obj.keyframe_insert(data_path="rotation_euler", frame=1)
            obj.rotation_euler = (0.0, math.radians(1080.0), 0.0)
            obj.keyframe_insert(data_path="rotation_euler", frame=120)
        elif obj.name.startswith("PIVOT_FAN_BLADES"):
            # Ceiling fan rotor lies in XY plane -> spin around local Z axis
            obj.rotation_euler = (0.0, 0.0, 0.0)
            obj.keyframe_insert(data_path="rotation_euler", frame=1)
            obj.rotation_euler = (0.0, 0.0, math.radians(720.0))
            obj.keyframe_insert(data_path="rotation_euler", frame=120)
        elif obj.name.startswith("PIVOT_SWING_SEAT"):
            sign = 1.0 if obj.name.endswith("_L") else -1.0
            for f, deg in ((1, 5.0 * sign), (60, -6.0 * sign), (120, 5.0 * sign)):
                obj.rotation_euler = (math.radians(deg), 0.0, 0.0)
                obj.keyframe_insert(data_path="rotation_euler", frame=f)


def _add_practical_dusk_lamps() -> list[bpy.types.Object]:
    """Create warm tungsten pendant spotlights & cool dusk sky fill for blue-hour twilight."""
    light_col = ensure_collection("05_Lights_Cam")
    lamps: list[bpy.types.Object] = []
    for name, loc, energy in (
        ("Dusk_Lamp_L", (-1.55, 2.25, 2.50), 340.0),
        ("Dusk_Lamp_R", (1.65, 2.25, 2.50), 340.0),
        ("Dusk_Lamp_Center", (0.0, -0.80, 2.55), 180.0),
    ):
        ld = bpy.data.lights.new(name, type="SPOT")
        ld.energy = energy
        ld.color = (1.0, 0.62, 0.24)
        ld.spot_size = math.radians(115.0)
        ld.spot_blend = 0.45
        ld.shadow_soft_size = 0.12
        lo = bpy.data.objects.new(name, ld)
        lo.location = loc
        light_col.objects.link(lo)
        lamps.append(lo)

    # Soft warm lectern/blackboard bounce + cool cobalt twilight coming through west windows
    fw_data = bpy.data.lights.new("Dusk_FrontWall_Glow", type="POINT")
    fw_data.energy = 55.0
    fw_data.shadow_soft_size = 0.35
    fw_data.color = (1.0, 0.72, 0.36)
    fw_obj = bpy.data.objects.new("Dusk_FrontWall_Glow", fw_data)
    fw_obj.location = (0.2, 3.55, 2.45)
    light_col.objects.link(fw_obj)
    lamps.append(fw_obj)

    sky_data = bpy.data.lights.new("Dusk_Window_BlueHour", type="AREA")
    sky_data.energy = 22.0
    sky_data.size = 3.8
    sky_data.color = (0.26, 0.48, 1.0)
    sky_obj = bpy.data.objects.new("Dusk_Window_BlueHour", sky_data)
    sky_obj.location = (-3.3, 1.0, 2.0)
    sky_obj.rotation_euler = (0.0, math.radians(-90.0), 0.0)
    light_col.objects.link(sky_obj)
    lamps.append(sky_obj)
    return lamps


def main() -> None:
    RENDERS_DIR.mkdir(parents=True, exist_ok=True)
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))

    # 1. Rebuild upgraded close-up foliage & ivy .blend assets
    _rebuild_upgraded_foliage()

    # 2. Assemble all 106 standalone assets + 115 v2 instances
    loaded, cameras = _assemble_campus(manifest)

    # 3. Build shared PBR materials library, save materials_library.blend, bind all SLOT_* slots
    mat_lib = _build_material_library()
    bound_counts = bind_material_library(mat_lib)
    _apply_hero_storytelling_overrides()
    none_slots = [
        f"{o.name}[{idx}]"
        for o in bpy.data.objects
        if o.type == "MESH" and o.data is not None
        for idx, m in enumerate(o.data.materials)
        if m is None
    ]
    print(f"NONE_SLOTS: {none_slots}")

    # 4. Inject physical volumetric sunbeams, dust motes, leaf scatter, bevel softening & animation
    _add_atmosphere_and_scatter()
    _soften_exterior_silhouettes_and_scatter_weeds()
    _setup_24fps_animation()

    scene = bpy.context.scene

    # 5. Physical Nishita Golden Hour Sky + Cycles OPTIX GPU + AgX Punchy + Film Grade
    # Dramatic golden-hour low sun angle (16.5 deg) + rich key/fill contrast + azure sky dome
    setup_nishita_sky(
        {
            "sun_elevation_deg": 16.5,
            "sun_rotation_deg": 228.0,
            "sun_intensity": 0.92,
            "sun_size_deg": 1.15,
            "air_density": 1.45,
            "dust_density": 2.15,
            "ozone_density": 1.65,
            "strength": 1.05,
        },
        scene=scene,
    )
    light_col = ensure_collection("05_Lights_Cam")

    # Gentle warm window-bounce & cool corridor-side fill for warm-vs-cool cinema contrast
    for lname, loc, rot_deg, energy, size, col_rgb in (
        (
            "Golden_Classroom_Bounce",
            (-2.6, 0.2, 1.8),
            (0.0, -90.0, 0.0),
            28.0,
            4.6,
            (1.0, 0.80, 0.52),
        ),
        (
            "Classroom_Cool_Corridor_Fill",
            (3.1, 0.2, 2.2),
            (0.0, 90.0, 0.0),
            16.0,
            4.5,
            (0.72, 0.85, 1.0),
        ),
        ("Corridor_Sky_Bounce", (5.45, 0.8, 2.0), (0.0, 90.0, 0.0), 32.0, 5.5, (0.86, 0.93, 1.0)),
    ):
        ld = bpy.data.lights.new(lname, type="AREA")
        ld.energy = energy
        ld.size = size
        ld.color = col_rgb
        lo = bpy.data.objects.new(lname, ld)
        lo.location = loc
        lo.rotation_euler = tuple(math.radians(a) for a in rot_deg)
        light_col.objects.link(lo)

    # Warm 2700K localized shadow-pocket practicals & glowing lamps (keeps global exposure)
    for pname, loc, energy, radius in (
        ("Practical_Classroom_Lamp_L", (-1.65, 2.25, 2.40), 22.0, 0.14),
        ("Practical_Classroom_Lamp_R", (1.65, 2.25, 2.40), 22.0, 0.14),
        ("Practical_Corridor_CageLamp", (4.8, 0.0, 3.05), 24.0, 0.16),
        ("Practical_UnderStair_Bulb", (5.15, 4.35, 1.85), 16.0, 0.18),
        ("Practical_TrophyCabinet_Glow", (3.85, 2.20, 1.85), 10.0, 0.15),
        ("Practical_Stairwell_Landing", (4.8, 5.35, 3.05), 32.0, 0.22),
        ("Practical_Portico_Lamp", (4.8, -6.07, 2.92), 38.0, 0.14),
        ("Practical_School_L2_InteriorGlow", (0.0, 1.0, 5.4), 140.0, 0.80),
        ("Practical_BikeShed_Lamp_N", (-13.8, -8.3, 1.98), 48.0, 0.14),
        ("Practical_BikeShed_Lamp_S", (-13.8, -11.3, 1.98), 48.0, 0.14),
        ("Practical_NoticeKiosk_Light", (-6.35, -14.8, 1.85), 28.0, 0.16),
        ("Practical_GuardBooth_Light", (-5.95, -18.6, 2.15), 45.0, 0.18),
        ("Practical_TuckShop_WarmGlow", (-3.25, -32.6, 1.85), 125.0, 0.38),
        ("Practical_TuckShop_PorchLamp", (-1.85, -31.85, 2.18), 85.0, 0.14),
        ("Practical_Newsstand_Lamp", (-15.32, -22.8, 1.85), 75.0, 0.14),
        ("Practical_Payphone_Light", (-4.4, -22.6, 2.02), 55.0, 0.14),
        ("Practical_RepairStall_Lamp", (-9.6, -33.3, 1.88), 75.0, 0.14),
        ("Practical_WestApt_EntryLamp", (-41.4, -29.0, 2.48), 145.0, 0.22),
        ("Practical_WestApt_Shop_N", (-41.4, -22.2, 2.18), 80.0, 0.18),
        ("Practical_WestApt_Shop_S", (-41.4, -35.8, 2.18), 80.0, 0.18),
        ("Practical_SouthApt_EntryLamp", (-22.0, -33.0, 2.48), 95.0, 0.20),
        ("Practical_SouthApt_ShopLamp", (-15.2, -33.0, 2.18), 85.0, 0.18),
        ("Practical_Streetlamp_W", (-24.5, -24.76, 6.12), 55.0, 0.22),
        ("Practical_Streetlamp_M", (-13.5, -24.76, 6.12), 55.0, 0.22),
        ("Practical_Streetlamp_E", (-2.5, -24.76, 6.12), 55.0, 0.22),
        ("Practical_Town_Coop_Portico", (71.0, -18.8, 3.05), 115.0, 0.24),
        ("Practical_Town_Cinema_Marquee", (61.0, 11.0, 3.20), 150.0, 0.28),
        ("Practical_Town_PostClinic_Porch", (71.0, -34.8, 2.75), 95.0, 0.20),
        ("Practical_Town_Shophouse_Awning", (86.0, -23.1, 2.65), 95.0, 0.20),
        ("Practical_Town_BusStop_East", (64.8, -23.4, 2.55), 75.0, 0.18),
        ("Practical_Town_BusStop_West", (30.0, -33.2, 2.55), 75.0, 0.18),
    ):
        pld = bpy.data.lights.new(pname, type="POINT")
        pld.energy = energy
        pld.shadow_soft_size = radius
        pld.color = (1.0, 0.74, 0.42)
        plo = bpy.data.objects.new(pname, pld)
        plo.location = loc
        light_col.objects.link(plo)

    gpu_info = configure_cycles_and_compositor(
        scene,
        samples=96,
        glare_threshold=2.0,
        glare_strength=0.18,
        enable_gpu=True,
        max_bounces=10,
        transparent_max_bounces=24,
        volume_bounces=1,
        enable_mist_pass=True,
        mist_start_m=24.0,
        mist_depth_m=260.0,
        look="AgX - Punchy",
        color_balance=((0.985, 0.996, 1.018), (1.012, 1.00, 0.985), (1.035, 1.008, 0.955)),
    )
    scene.cycles.diffuse_bounces = 8
    scene.view_settings.exposure = -1.95
    scene.render.image_settings.file_format = "PNG"

    # Save final fully-lookdeved & animation-ready master scene (gitignored)
    bpy.ops.wm.save_as_mainfile(filepath=str(SCENE_DIR / "scene_master.blend"), copy=True)

    # 6. Render Golden-Hour Film Stills with per-camera physical exposure (interior vs exterior)
    shots: list[tuple[str, str, int, int, int, float]] = [
        ("Cam_01_ClassroomHero", "05_final_cam01_classroom_golden.png", 1536, 1024, 96, 0.15),
        ("Cam_02_WindowToCourtyard", "05_final_cam02_window_courtyard.png", 1280, 854, 72, -0.95),
        ("Cam_03_CorridorTracking", "05_final_cam03_corridor_golden.png", 1280, 854, 72, 0.10),
        ("Cam_04_ExteriorFacadeWide", "05_final_cam04_exterior_facade.png", 1280, 854, 72, -2.15),
        ("Cam_05_CourtyardOrbit", "05_final_cam05_courtyard_orbit.png", 1280, 854, 72, -2.15),
        (
            "Cam_06_NeighborhoodStreet",
            "05_final_cam06_neighborhood_street.png",
            1280,
            854,
            72,
            -2.05,
        ),
        (
            "Cam_07_CountyBasinOverview",
            "05_final_cam07_county_basin_overview.png",
            1280,
            854,
            72,
            -2.15,
        ),
        (
            "Cam_08_StreetDetailsCloseup",
            "05_final_cam08_street_details_closeup.png",
            1280,
            854,
            72,
            -2.00,
        ),
    ]
    only_cams_env = os.environ.get("ONLY_CAMS", "").strip()
    only_cams = (
        {c.strip() for c in only_cams_env.split(",") if c.strip()} if only_cams_env else None
    )

    for cam_id, fname, rx, ry, smp, exp_ev in shots:
        if only_cams is not None and cam_id not in only_cams:
            continue
        scene.camera = cameras[cam_id]
        scene.view_settings.exposure = exp_ev
        scene.render.resolution_x = rx
        scene.render.resolution_y = ry
        scene.cycles.samples = smp
        scene.render.filepath = str(RENDERS_DIR / fname)
        bpy.ops.render.render(write_still=True)

    if only_cams is not None:
        print(f"[OK] Rendered filtered cameras {sorted(only_cams)} (loaded={loaded}).")
        return

    # 7. Render 4-frame classroom animation dolly + fan spin test strip (frames 1, 40, 80, 120)
    hero_cam = cameras["Cam_01_ClassroomHero"]
    base_loc = hero_cam.location.copy()
    scene.camera = hero_cam
    scene.view_settings.exposure = 0.25
    scene.render.resolution_x = 640
    scene.render.resolution_y = 426
    scene.cycles.samples = 40
    for idx, frame_no in enumerate((1, 40, 80, 120)):
        scene.frame_set(frame_no)
        hero_cam.location = (base_loc.x - 0.14 * idx, base_loc.y + 0.22 * idx, base_loc.z)
        scene.render.filepath = str(RENDERS_DIR / f"05_anim_f{frame_no:03d}.png")
        bpy.ops.render.render(write_still=True)
    hero_cam.location = base_loc
    scene.frame_set(1)

    # 8. Render Blue-Hour Dusk Twilight Mood Shot (warm glowing pendant lamps vs deep indigo sky)
    bounce_light = bpy.data.lights.get("Golden_Classroom_Bounce")
    if bounce_light is not None:
        bounce_light.energy = 0.0
    setup_nishita_sky(
        {
            "sun_elevation_deg": -1.0,
            "sun_rotation_deg": 258.0,
            "air_density": 1.6,
            "dust_density": 1.0,
            "ozone_density": 3.6,
            "strength": 0.30,
        },
        scene=scene,
    )
    _add_practical_dusk_lamps()
    scene.camera = hero_cam
    scene.view_settings.exposure = -0.50
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 854
    scene.cycles.samples = 72
    scene.render.filepath = str(RENDERS_DIR / "05_final_cam01_dusk_mood.png")
    bpy.ops.render.render(write_still=True)

    print(
        f"[OK] Stage 4 Lookdev & Final Film Renders complete! "
        f"loaded={loaded}, slots_bound={sum(bound_counts.values())}, gpu={gpu_info}"
    )


if __name__ == "__main__":
    main()
