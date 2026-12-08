"""demo_cozy_corner_v4 lookdev hooks: the scene-specific half of the old ``assemble_and_render.py``.

`tools.lookdev` (blender_lib/lookdev_runtime.py) assembles the manifest — including the ``land``
terrain/forest, the ``ave`` north avenue and the ``yardtree`` courtyard tree kits — then calls:

* ``build_v4_slot`` / ``build_v4_jar_glaze``: every SLOT_* material is a hook material, ported
  verbatim from the old script (Raycast weathering, HeightLerp puddles, interior parallax, atlas
  sign boxes, biome terrain …) so the look does not drift with the generic builders;
* ``after_assembly``: v8 district blocks, courtyard walls, the v10 hill terminus (stairs, paifang,
  lanterns) standing on the ``land`` kit's height field, the urban courtyard trees, the street
  furniture and courtyard micro-dressing;
* ``after_lookdev``: Machiya window swap, cobble micro-displacement, ivy, wet fallen leaves, RGBA
  decals and curb grass tufts;
* ``before_mood``: the blue-hour twilight rig (key/rim, cloud sky, bokeh practicals, haze,
  lantern pools, negative fill, gobo, DOF) on top of the manifest practicals the rig built.

What moved to kits and is *not* rebuilt here: the north avenue apron/sidewalks, the old 150 m
terrain mesh and the layered hill / stair-flank forests.
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any

import bpy

from blender_lib._compat import ensure_collection, ensure_node_tree, find_node_by_type, get_socket

HERO_CAMERA = "Cam_01_Kiosk"
# Slots that reuse another slot's recipe (built as a copy so each keeps its own name).
SLOT_ALIASES = {
    "SLOT_TREE_BARK": "SLOT_AGED_CEDAR",
    "SLOT_METAL_IRON": "SLOT_WROUGHT_IRON",
}
_STATE: dict[str, Any] = {}


# --- Paths -----------------------------------------------------------------------------------


def _dirs(ctx: Any) -> tuple[Path, Path, Path]:
    refs = ctx.scene_dir / "refs"
    return ctx.texture_dir, refs / "decals", refs / "interiors"


def _tex_paths(tex_dir: Path, stem: str) -> tuple[Path, Path, Path]:
    cal = tex_dir / f"{stem}_albedo_calibrated.png"
    alb = cal if cal.is_file() else (tex_dir / f"{stem}_albedo.png")
    return alb, tex_dir / f"{stem}_normal.png", tex_dir / f"{stem}_roughness.png"


def _opt(path: Path) -> Path | None:
    return path if path.is_file() else None


# --- Materials (ported from assemble_and_render.py) ---------------------------------------------


def _build_solid_pbr_mat(
    name: str, hex_color: str, *, metallic: float = 0.0, roughness: float = 0.45
) -> Any:
    from blender_lib._compat import hex_to_rgba

    mat = bpy.data.materials.new(name)
    nt = ensure_node_tree(mat)
    bsdf = find_node_by_type(nt, "BSDF_PRINCIPLED") or nt.nodes.new("ShaderNodeBsdfPrincipled")
    for sock_name, val in (
        ("Base Color", hex_to_rgba(hex_color)),
        ("Metallic", metallic),
        ("Roughness", roughness),
    ):
        sock = get_socket(bsdf.inputs, sock_name)
        if sock is not None:
            sock.default_value = val
    return mat


def _build_washi_lantern_mat(tex_dir: Path) -> Any:
    from blender_lib._compat import hex_to_rgba

    mat = bpy.data.materials.new("Mat_LanternWashi_V5")
    nt = ensure_node_tree(mat)
    bsdf = find_node_by_type(nt, "BSDF_PRINCIPLED") or nt.nodes.new("ShaderNodeBsdfPrincipled")

    washi_alb, washi_nrm, washi_rgh = _tex_paths(tex_dir, "washi_paper_v5")
    if washi_alb.is_file():
        tc = nt.nodes.new("ShaderNodeTexCoord")
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (1.6, 1.6, 1.6)
        nt.links.new(tc.outputs["UV"], mp.inputs["Vector"])

        alb_tex = nt.nodes.new("ShaderNodeTexImage")
        alb_tex.image = bpy.data.images.load(str(washi_alb.resolve()), check_existing=True)
        nt.links.new(mp.outputs["Vector"], alb_tex.inputs["Vector"])

        tint_mix = nt.nodes.new("ShaderNodeMix")
        tint_mix.data_type = "RGBA"
        tint_mix.blend_type = "MULTIPLY"
        tint_mix.inputs["Factor"].default_value = 1.0
        tint_mix.inputs[7].default_value = hex_to_rgba("#FFB868")
        nt.links.new(alb_tex.outputs["Color"], tint_mix.inputs[6])

        b_in = get_socket(bsdf.inputs, "Base Color")
        e_in = get_socket(bsdf.inputs, "Emission Color")
        if b_in is not None:
            nt.links.new(alb_tex.outputs["Color"], b_in)
        if e_in is not None:
            nt.links.new(tint_mix.outputs[2], e_in)

        if washi_nrm.is_file():
            nrm_tex = nt.nodes.new("ShaderNodeTexImage")
            nrm_tex.image = bpy.data.images.load(str(washi_nrm.resolve()), check_existing=True)
            nrm_tex.image.colorspace_settings.name = "Non-Color"
            nt.links.new(mp.outputs["Vector"], nrm_tex.inputs["Vector"])
            nrm_map = nt.nodes.new("ShaderNodeNormalMap")
            nrm_map.inputs["Strength"].default_value = 0.45
            nt.links.new(nrm_tex.outputs["Color"], nrm_map.inputs["Color"])
            n_in = get_socket(bsdf.inputs, "Normal")
            if n_in is not None:
                nt.links.new(nrm_map.outputs["Normal"], n_in)

        if washi_rgh.is_file():
            rgh_tex = nt.nodes.new("ShaderNodeTexImage")
            rgh_tex.image = bpy.data.images.load(str(washi_rgh.resolve()), check_existing=True)
            rgh_tex.image.colorspace_settings.name = "Non-Color"
            nt.links.new(mp.outputs["Vector"], rgh_tex.inputs["Vector"])
            r_in = get_socket(bsdf.inputs, "Roughness")
            if r_in is not None:
                nt.links.new(rgh_tex.outputs["Color"], r_in)

    for name, val in (
        ("Roughness", 0.68),
        ("Subsurface Weight", 0.42),
        ("Emission Strength", 5.8),
    ):
        sock = get_socket(bsdf.inputs, name)
        if sock is not None and not sock.is_linked:
            sock.default_value = val
    return mat


def _build_slot_materials(ctx: Any) -> dict[str, Any]:  # noqa: PLR0915 - verbatim port
    from blender_lib import stylized_shader as ss

    tex_dir, _decal_dir, interior_dir = _dirs(ctx)
    mats: dict[str, Any] = {}

    # 1. Timber, plaster, roof tile, brick garden wall & dressed granite plinth
    for slot, stem, preset, tile_m, coat_w, damp_h, contact_moss in (
        ("SLOT_AGED_CEDAR", "aged_cedar_v4", "bare_wood", 1.1, 0.0, 0.55, 0.24),
        ("SLOT_WEATHERED_PLASTER", "weathered_plaster_v4", "aged_plaster", 1.5, 0.0, 0.65, 0.26),
        ("SLOT_ROOF_TILE", "clay_roof_tile_v4", "brick_masonry", 0.9, 0.14, 0.35, 0.18),
        ("SLOT_BRICK_WALL", "brick_garden_wall_v4", "brick_masonry", 1.4, 0.0, 0.70, 0.30),
        ("SLOT_STONE_PLINTH", "stone_plinth_v5", "brick_masonry", 1.1, 0.0, 0.42, 0.36),
    ):
        alb, nrm, rgh = _tex_paths(tex_dir, stem)
        m = ss.build_physical_pbr_material(
            f"Mat_{stem}",
            alb,
            preset=preset,
            normal_path=_opt(nrm),
            roughness_path=_opt(rgh),
            real_world_tile_m=tile_m,
            projection="UV",
            coat_weight=coat_w,
            bevel_radius_m=0.014,
            weathering={
                "top_dust_strength": 0.14,
                "rising_damp_strength": 0.28,
                "rising_damp_height_m": damp_h,
                "rain_streaks_strength": 0.16,
                "edge_wear_strength": 0.14,
                "macro_grunge_strength": 0.18,
                "ground_z_m": 0.15,
                "use_raycast_occlusion": True,
                "eave_ray_length_m": 3.5,
                "contact_moss_strength": contact_moss,
                "contact_ray_length_m": 0.18,
            },
            ao_strength=0.35,
            normal_strength=0.88,
        )
        ss.add_detail_normal_and_object_variation(
            m, detail_scale=16.0, detail_bump_strength=0.09, hue_jitter=0.015, value_jitter=0.07
        )
        mats[slot] = m

    # 2. HeightLerp puddle cobblestone with true displacement
    cob_alb, cob_nrm, cob_rgh = _tex_paths(tex_dir, "mossy_cobble_v4")
    mats["SLOT_MOSSY_COBBLE"] = ss.build_height_lerp_puddle_material(
        "Mat_MossyCobblePuddle_V5",
        cob_alb,
        base_height_path=_opt(tex_dir / "mossy_cobble_v4_bump.png"),
        base_normal_path=_opt(cob_nrm),
        base_roughness_path=_opt(cob_rgh),
        tile_size_m=1.4,
        puddle_level=0.52,
        puddle_roughness=0.012,
        puddle_ripple_strength=0.010,
        wetness_band_width=0.24,
        height_contrast=0.10,
        displacement_scale_m=0.018,
        enable_displacement=True,
    )

    # 3. Signboard & chalkboard menu
    for slot, mat_name, stem, nrm_s, rgh_d in (
        ("SLOT_SIGNBOARD", "Mat_Signboard_V4", "tea_kiosk_signboard_v4", 0.75, 0.52),
        ("SLOT_CHALKBOARD_MENU", "Mat_ChalkboardMenu_V5", "chalkboard_menu_v5", 0.35, 0.78),
    ):
        alb, nrm, rgh = _tex_paths(tex_dir, stem)
        mats[slot] = ss.build_uv_handpainted_material(
            mat_name,
            alb,
            normal_path=_opt(nrm),
            roughness_path=_opt(rgh),
            uv_scale=(1.0, 1.0),
            normal_strength=nrm_s,
            roughness_default=rgh_d,
        )

    # 4. Interior-mapping parallax tea room window
    int_path = interior_dir / "tea_shop_interior_lit.png"
    mats["SLOT_INTERIOR_WINDOW"] = ss.build_interior_mapping_window_material(
        "Mat_InteriorParallax_V5",
        int_path,
        room_depth=1.4,
        emission_strength=1.95,
        glass_ior=1.5,
        glass_roughness=0.03,
        randomize_per_object=False,
    )

    # 5. Fresnel glass with subtle waviness (kit lamp lanterns get a clearer pane)
    mats["SLOT_GLASS_WINDOW"] = ss.build_thin_glass_material(
        "Mat_GlassRipple_V4",
        tint_hex="#E2EEEB",
        roughness=0.025,
        ior=1.50,
        reflection_blend=0.22,
        waviness_strength=0.014,
    )
    mats["SLOT_GLASS_CLEAR"] = ss.build_thin_glass_material(
        "Mat_GlassClear_V4",
        tint_hex="#F2F5F2",
        roughness=0.02,
        ior=1.50,
        reflection_blend=0.18,
        waviness_strength=0.006,
    )

    # 6. Woven indigo linen noren
    nor_alb, nor_nrm, nor_rgh = _tex_paths(tex_dir, "noren_cloth_v5")
    for slot, mat_name, uv, tint in (
        ("SLOT_NOREN_CENTER", "Mat_NorenCenterCalligraphy_V5", (1.0, 1.0), "#283546"),
        ("SLOT_NOREN_FABRIC", "Mat_NorenIndigoLinen_V5", (0.18, 0.18), "#233142"),
    ):
        mats[slot] = ss.build_sheer_fabric_material(
            mat_name,
            nor_alb,
            normal_path=_opt(nor_nrm),
            roughness_path=_opt(nor_rgh),
            uv_scale=uv,
            translucent_factor=0.32,
            transparent_factor=0.03,
            sheen_weight=0.58,
            tint_hex=tint,
        )
    side_mapping = find_node_by_type(ensure_node_tree(mats["SLOT_NOREN_FABRIC"]), "MAPPING")
    if side_mapping is not None:
        side_mapping.inputs["Location"].default_value = (0.04, 0.04, 0.0)

    # 7. Foliage alpha cutout + translucency
    mats["SLOT_FOLIAGE_LEAF"] = ss.build_alpha_foliage_material(
        "Mat_FoliageLeaf_V4",
        tex_dir / "sycamore_leaf_sprig_v4_albedo.png",
        alpha_path=_opt(tex_dir / "sycamore_leaf_sprig_v4_alpha.png"),
        normal_path=_opt(tex_dir / "sycamore_leaf_sprig_v4_normal.png"),
        roughness_path=_opt(tex_dir / "sycamore_leaf_sprig_v4_roughness.png"),
        translucent_factor=0.32,
        translucent_tint_hex="#7EA650",
        roughness_default=0.52,
        normal_strength=0.45,
        ao_strength=0.14,
    )

    # Restrain the brick wall so the warm foreground kiosk leads visually
    brick_nt = ensure_node_tree(mats["SLOT_BRICK_WALL"])
    brick_bsdf = find_node_by_type(brick_nt, "BSDF_PRINCIPLED")
    if brick_bsdf is not None and brick_bsdf.inputs["Base Color"].is_linked:
        src_sock = brick_bsdf.inputs["Base Color"].links[0].from_socket
        brick_nt.links.remove(brick_bsdf.inputs["Base Color"].links[0])
        hsv = brick_nt.nodes.new("ShaderNodeHueSaturation")
        hsv.inputs["Hue"].default_value = 0.5
        hsv.inputs["Saturation"].default_value = 0.68
        hsv.inputs["Value"].default_value = 0.56
        brick_nt.links.new(src_sock, hsv.inputs["Color"])
        brick_nt.links.new(hsv.outputs["Color"], brick_bsdf.inputs["Base Color"])

    # 8. Wrought iron, road paint, wet asphalt & wet fallen leaves
    mats["SLOT_WROUGHT_IRON"] = _build_solid_pbr_mat(
        "Mat_WroughtIron_V4", "#282A30", metallic=0.88, roughness=0.42
    )
    mats["SLOT_ROAD_PAINT"] = _build_solid_pbr_mat(
        "Mat_RoadPaint_V6", "#62656A", metallic=0.0, roughness=0.76
    )
    asp_alb, asp_nrm, asp_rgh = _tex_paths(tex_dir, "wet_asphalt_v6")
    mats["SLOT_WET_ASPHALT"] = ss.build_height_lerp_puddle_material(
        "Mat_WetAsphaltPuddle_V6",
        asp_alb,
        base_height_path=_opt(tex_dir / "wet_asphalt_v6_bump.png"),
        base_normal_path=_opt(asp_nrm),
        base_roughness_path=_opt(asp_rgh),
        tile_size_m=2.6,
        puddle_level=0.45,
        puddle_roughness=0.016,
        puddle_ripple_strength=0.008,
        wetness_band_width=0.22,
        height_contrast=0.10,
        enable_displacement=False,
    )
    mats["SLOT_FALLEN_LEAF"] = ss.build_alpha_foliage_material(
        "Mat_FallenLeaf_V6",
        tex_dir / "fallen_leaves_v6_albedo.png",
        alpha_path=_opt(tex_dir / "fallen_leaves_v6_alpha.png"),
        normal_path=_opt(tex_dir / "fallen_leaves_v6_normal.png"),
        roughness_path=_opt(tex_dir / "fallen_leaves_v6_roughness.png"),
        translucent_factor=0.12,
        translucent_tint_hex="#C4783A",
        roughness_default=0.24,
        normal_strength=0.40,
        ao_strength=0.10,
    )
    mats["SLOT_LANTERN_WASHI"] = _build_washi_lantern_mat(tex_dir)

    # 9. v8 district: dark oak, awnings, yakisugi, lit sign boxes, biome terrain, windows
    mats["SLOT_DARK_OAK"] = _build_solid_pbr_mat(
        "Mat_DarkOak_V8", "#2B1E17", metallic=0.0, roughness=0.66
    )
    mats["SLOT_AWNING_STRIPE"] = _build_solid_pbr_mat(
        "Mat_AwningAccent_V8", "#6B3028", metallic=0.0, roughness=0.74
    )
    ced_alb, ced_nrm, ced_rgh = _tex_paths(tex_dir, "aged_cedar_v4")
    yakisugi = ss.build_physical_pbr_material(
        "Mat_YakisugiCharred_V8",
        ced_alb,
        preset="bare_wood",
        normal_path=_opt(ced_nrm),
        roughness_path=_opt(ced_rgh),
        real_world_tile_m=1.1,
        projection="UV",
        weathering={
            "top_dust_strength": 0.12,
            "rising_damp_strength": 0.22,
            "macro_grunge_strength": 0.18,
        },
        ao_strength=0.35,
        normal_strength=0.88,
    )
    ss.add_instance_palette_variation(
        yakisugi,
        palette_hexes=("#2A2422", "#332A26", "#232022", "#3B302B"),
        tint_strength=0.72,
        hue_jitter=0.015,
        value_jitter=0.08,
    )
    mats["SLOT_YAKISUGI_CHARRED"] = yakisugi

    mats["SLOT_LIT_SIGNBOX"] = ss.build_atlas_signbox_material(
        "Mat_LitSignbox_V9",
        atlas_path=_opt(tex_dir / "district_signboards_v9.png"),
        atlas_grid=(2, 2),
        emission_strength=1.25,
        roughness=0.28,
    )
    mats["SLOT_BIOME_TERRAIN"] = ss.build_biome_terrain_material(
        "Mat_BiomeTerrain_V10",
        grass_hex="#233A1E",
        soil_hex="#332B21",
        rock_hex="#47443E",
        slope_rock_start=0.52,
        slope_rock_end=0.82,
        altitude_forest_m=0.8,
        ground_albedo_path=_opt(tex_dir / "mossy_cobble_v4_albedo_seamless.png"),
        ground_normal_path=_opt(tex_dir / "mossy_cobble_v4_normal.png"),
        rock_albedo_path=_opt(tex_dir / "stone_plinth_v5_albedo_seamless.png"),
        rock_normal_path=_opt(tex_dir / "stone_plinth_v5_normal.png"),
        tile_size_m=5.5,
        strata_strength=0.18,
    )
    rooms_atlas = interior_dir / "district_rooms_atlas_v9.png"
    mats["SLOT_DISTRICT_WINDOW"] = ss.build_multi_window_interior_material(
        "Mat_DistrictWindow_V9",
        room_atlas_path=rooms_atlas if rooms_atlas.is_file() else _opt(int_path),
        atlas_grid=(3, 2) if rooms_atlas.is_file() else (1, 1),
        lit_ratio=0.60,
        warm_hex="#FFD28E",
        cool_dim_hex="#18243A",
        emission_strength=2.6,
        glass_ior=1.50,
        glass_roughness=0.05,
    )
    for slot, mat_name, stem, preset, tile_m, palette, tint_s in (
        (
            "SLOT_DISTRICT_PLASTER",
            "Mat_DistrictPlaster_V8",
            "weathered_plaster_v4",
            "aged_plaster",
            1.5,
            ("#D2C4AD", "#C2B49D", "#B2A592", "#C9B193"),
            0.30,
        ),
        (
            "SLOT_DISTRICT_BRICK",
            "Mat_DistrictBrick_V8",
            "brick_garden_wall_v4",
            "brick_masonry",
            1.4,
            ("#8C4B3B", "#7A4035", "#9B5B47", "#6B3D36", "#A46952"),
            0.34,
        ),
    ):
        alb, nrm, rgh = _tex_paths(tex_dir, stem)
        m = ss.build_physical_pbr_material(
            mat_name,
            alb,
            preset=preset,
            normal_path=_opt(nrm),
            roughness_path=_opt(rgh),
            real_world_tile_m=tile_m,
            projection="UV",
            weathering={
                "top_dust_strength": 0.14,
                "rising_damp_strength": 0.24 if preset == "aged_plaster" else 0.28,
                "macro_grunge_strength": 0.18 if preset == "aged_plaster" else 0.20,
            },
            ao_strength=0.30 if preset == "aged_plaster" else 0.32,
            normal_strength=0.82 if preset == "aged_plaster" else 0.85,
        )
        ss.add_instance_palette_variation(
            m,
            palette_hexes=palette,
            tint_strength=tint_s,
            hue_jitter=0.025 if preset == "aged_plaster" else 0.02,
            value_jitter=0.10,
        )
        mats[slot] = m

    for alias, src in SLOT_ALIASES.items():
        mats[alias] = mats[src].copy()
        mats[alias].name = f"{mats[src].name}_{alias.removeprefix('SLOT_').lower()}"
    return mats


def build_v4_slot(ctx: Any, rec: dict[str, Any]) -> Any:
    """Hook builder for every ported SLOT_*: build the whole v4 library once, hand out one."""
    if _STATE.get("mats_ctx") is not ctx:
        _STATE["mats"] = _build_slot_materials(ctx)
        _STATE["mats_ctx"] = ctx
    name = rec["name"]
    if name not in _STATE["mats"]:
        raise RuntimeError(f"build_v4_slot: no v4 recipe for {name}")
    return _STATE["mats"][name]


def build_v4_jar_glaze(ctx: Any, rec: dict[str, Any]) -> Any:
    """Celadon-over-iron stoneware glaze for the procedural tea jar (no projected texture).

    Thick glaze pools darker where it runs (pointiness), a fine crackle breaks the clear coat,
    and the unglazed foot below the glaze-stop bead reads as warm biscuit clay.
    """
    from blender_lib._compat import hex_to_rgba

    mat = bpy.data.materials.new("Mat_CeladonJarGlaze_V6")
    nt = ensure_node_tree(mat)
    bsdf = find_node_by_type(nt, "BSDF_PRINCIPLED") or nt.nodes.new("ShaderNodeBsdfPrincipled")
    links = nt.links

    geo = nt.nodes.new("ShaderNodeNewGeometry")
    pool = nt.nodes.new("ShaderNodeValToRGB")
    pool.color_ramp.elements[0].position = 0.42
    pool.color_ramp.elements[0].color = hex_to_rgba("#3F5E50")
    pool.color_ramp.elements[1].position = 0.58
    pool.color_ramp.elements[1].color = hex_to_rgba("#7E9C86")
    links.new(geo.outputs["Pointiness"], pool.inputs["Fac"])

    # Unglazed foot: object-space height below the glaze-stop bead (z ≈ 0.062 m).
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    links.new(tc.outputs["Object"], sep.inputs["Vector"])
    foot = nt.nodes.new("ShaderNodeMapRange")
    foot.inputs["From Min"].default_value = 0.058
    foot.inputs["From Max"].default_value = 0.066
    links.new(sep.outputs["Z"], foot.inputs["Value"])
    body = nt.nodes.new("ShaderNodeMix")
    body.data_type = "RGBA"
    body.inputs[6].default_value = hex_to_rgba("#8A6A4E")  # biscuit clay
    links.new(foot.outputs["Result"], body.inputs["Factor"])
    links.new(pool.outputs["Color"], body.inputs[7])
    links.new(body.outputs[2], get_socket(bsdf.inputs, "Base Color"))

    rough = nt.nodes.new("ShaderNodeMapRange")
    rough.inputs["To Min"].default_value = 0.78
    rough.inputs["To Max"].default_value = 0.16
    links.new(foot.outputs["Result"], rough.inputs["Value"])
    links.new(rough.outputs["Result"], get_socket(bsdf.inputs, "Roughness"))

    crackle = nt.nodes.new("ShaderNodeTexVoronoi")
    crackle.feature = "DISTANCE_TO_EDGE"
    crackle.inputs["Scale"].default_value = 140.0
    links.new(tc.outputs["Object"], crackle.inputs["Vector"])
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.08
    bump.inputs["Distance"].default_value = 0.0004
    links.new(crackle.outputs["Distance"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], get_socket(bsdf.inputs, "Normal"))

    for sock_name, val in (("Coat Weight", 0.55), ("Coat Roughness", 0.06), ("IOR", 1.52)):
        sock = get_socket(bsdf.inputs, sock_name)
        if sock is not None:
            sock.default_value = val
    coat = get_socket(bsdf.inputs, "Coat Weight")
    if coat is not None:  # clear coat only where glazed
        coat_amt = nt.nodes.new("ShaderNodeMath")
        coat_amt.operation = "MULTIPLY"
        coat_amt.inputs[1].default_value = 0.55
        links.new(foot.outputs["Result"], coat_amt.inputs[0])
        links.new(coat_amt.outputs["Value"], coat)
    return mat


# --- after_assembly: district, terminus, street & courtyard -------------------------------------


def _land_height_fn(ctx: Any):
    """World ground height of the ``land`` terrain kit, never below the town's street level."""
    from blender_lib.kits import plan_environments
    from blender_lib.kits.nature import terrain_height

    for plan in plan_environments(ctx.manifest):
        if plan.kit != "terrain":
            continue
        env = next(e for e in ctx.manifest["environments"] if e["id"] == plan.environment)
        ox, oy, oz = (list(env.get("origin") or [0.0, 0.0, 0.0]) + [0.0, 0.0, 0.0])[:3]
        ground = next(p for p in plan.parts if p.piece == "terrain")
        tp = ground.params
        return lambda x, y: max(0.0, oz + terrain_height(x - ox, y - oy, tp))
    return lambda _x, _y: 0.0


def after_assembly(ctx: Any) -> None:  # noqa: PLR0915 - verbatim port
    import bmesh

    from blender_lib import env_worldbuilding, modular_arch_kit, street_dressing, terrain_biome
    from blender_lib import geo_primitives as gp

    height_fn = _land_height_fn(ctx)
    v7_street_col = ensure_collection("07_V7_StreetEco")
    district_col = ensure_collection("07_V7_District")
    terrain_col = ensure_collection("07_V7_TerrainBiome")

    road_corridors = [(-110.0, 110.0, -10.2, -2.4), (-10.6, -2.8, -110.0, 110.0)]
    grid = modular_arch_kit.plan_parcel_street_grid(
        hero_clear_rect=(-2.9, 10.8, -2.5, 8.6),
        south_road_y=(-10.2, -2.4),
        west_road_x=(-10.6, -2.8),
        district_extent_m=34.0,
        alley_gap_m=1.1,
        wall_setback_m=1.65,
        open_shopfront_gaps=True,
        seed=42,
    )
    west_opp_pad = (-17.8, -11.5, -1.8, 4.8)
    plots: list[dict[str, Any]] = []
    parcel_rects: list[tuple[float, float, float, float]] = []
    for p, r in zip(grid["plots"], grid["parcel_rects"], strict=True):
        if not (
            r[1] <= west_opp_pad[0]
            or west_opp_pad[1] <= r[0]
            or r[3] <= west_opp_pad[2]
            or west_opp_pad[3] <= r[2]
        ):
            continue
        plots.append(p)
        parcel_rects.append(r)

    modular_arch_kit.build_instanced_building_district(
        "V8_TownDistrict",
        plots,
        template_variants=6,
        height_fn=lambda _x, _y: 0.145,
        slots=None,
        collection=district_col,
    )

    bm_courtyard = bmesh.new()
    for wall_spec in grid["courtyard_wall_specs"]:
        env_worldbuilding.build_layered_garden_wall_segment(
            bm_courtyard,
            wall_spec["start_xy"],
            wall_spec["end_xy"],
            z_bottom=0.145,
            wall_h=1.75,
            thickness=0.30,
            plinth_h=0.34,
            pier_spacing_m=3.2,
            include_timber_gate_at=wall_spec["gate_t"],
            add_tile_coping=True,
            add_weep_holes=False,
            mat_wall=0,
            mat_plinth=1,
            mat_coping=2,
            mat_wood=3,
            mat_iron=4,
        )
    gp.build_mesh_object(
        "V8_CourtyardWalls",
        bm_courtyard,
        [
            "SLOT_BRICK_WALL",
            "SLOT_STONE_PLINTH",
            "SLOT_ROOF_TILE",
            "SLOT_AGED_CEDAR",
            "SLOT_WROUGHT_IRON",
        ],
        collection=district_col,
        uv_scale=1.0,
        smooth_shading=True,
        add_weighted_normals=True,
        auto_sharp_angle_deg=35.0,
    )

    # Hill terminus (stairs, paifang, lanterns, mirror) at the end of the `ave` street kit,
    # standing on the `land` kit's height field.
    terminus_plan = terrain_biome.plan_hillside_road_terminus(
        road_center_x=-6.7,
        terminus_y=44.5,
        road_width_m=7.8,
        wall_span_x=32.0,
        stair_width_m=3.2,
        stair_steps=18,
    )
    terminus_res = terrain_biome.build_hillside_road_terminus(
        "V10_NorthHillTerminus", terminus_plan, height_fn=height_fn, collection=terrain_col
    )
    _STATE["terminus_lanterns"] = list(terminus_res.get("lantern_positions_xyz") or [])

    # Urban courtyard trees only: the hill and stair-flank forests are the `land` kit now.
    veg_pad = 2.2
    exclude = [
        (r[0] - veg_pad, r[1] + veg_pad, r[2] - veg_pad, r[3] + veg_pad) for r in parcel_rects
    ] + [
        (-5.4, 13.0, -5.2, 11.2),
        (-19.5, -10.0, -4.0, 7.0),
        (-48.0, 48.0, -12.6, 0.0),
        (-13.0, -0.4, -48.0, 46.0),
        (-10.8, -2.6, 43.0, 54.5),
    ]
    urban_pts = terrain_biome.generate_biome_scatter_points(
        (-32.0, 32.0, -30.0, 32.0),
        height_fn=lambda _x, _y: 0.145,
        exclude_rects=exclude,
        count=36,
        min_spacing_m=3.0,
        min_altitude_m=0.0,
        max_slope_deg=15.0,
        seed=309,
    )
    terrain_biome.build_instanced_biome_vegetation(
        "V8_CourtyardForest",
        list(urban_pts),
        tree_variants=3,
        shrub_variants=2,
        rock_variants=2,
        bark_slot="SLOT_TREE_BARK",
        leaf_slot="SLOT_FOLIAGE_LEAF",
        rock_slot="SLOT_STONE_PLINTH",
        collection=terrain_col,
    )

    extended_curbs = [
        (3.4, -2.4, 32.0, -2.4, 0.0, 1.0),
        (-32.0, -2.4, -10.8, -2.4, 0.0, 1.0),
        (-2.8, 3.2, -2.8, 35.5, 1.0, 0.0),
        (-10.6, -10.4, -10.6, 35.5, -1.0, 0.0),
        (-10.6, -32.0, -10.6, -10.4, -1.0, 0.0),
        (-32.0, -10.2, 32.0, -10.2, 0.0, -1.0),
    ]
    street_plan = street_dressing.plan_street_furniture_along_curbs(
        extended_curbs,
        lamp_spacing_m=12.0,
        tree_spacing_m=11.0,
        prop_spacing_m=9.5,
        min_clearance_m=1.4,
        clear_zones=[
            (-12.0, -1.5, -11.5, -1.0),
            (-4.2, 4.0, -3.8, 3.2),
            (-9.5, -3.8, -26.0, -18.0),
        ],
        seed=42,
    )
    street_res = street_dressing.populate_street_ecosystem(
        "V7_StreetEco",
        street_plan,
        road_markings=street_dressing.plan_road_markings(
            (-10.2, -2.4), (-10.6, -2.8), extent_m=42.0
        ),
        z_sidewalk=0.145,
        z_road=0.0,
        slots={
            "iron": "SLOT_WROUGHT_IRON",
            "stone": "SLOT_STONE_PLINTH",
            "wood": "SLOT_AGED_CEDAR",
            "bark": "SLOT_TREE_BARK",
            "leaf": "SLOT_FOLIAGE_LEAF",
            "glass": "SLOT_LANTERN_WASHI",
            "paint": "SLOT_ROAD_PAINT",
            "kiosk": "SLOT_DISTRICT_PLASTER",
        },
        collection=v7_street_col,
    )
    _STATE["lamp_positions"] = list(street_res.get("lamp_positions_xyz") or [])

    cy_items = street_dressing.plan_courtyard_micro_dressing(
        (-31.0, 31.0, -31.0, 31.0),
        building_rects=parcel_rects,
        road_corridors=road_corridors,
        wall_segments=grid["courtyard_wall_segments"],
        exclude_rects=[(-5.2, 4.5, -4.5, 4.5), (-18.5, -11.0, -2.5, 5.5)],
        count=34,
        min_spacing_m=2.4,
        seed=314,
    )
    street_dressing.populate_courtyard_dressing(
        "V10_CourtyardEco", cy_items, z_ground=0.145, collection=v7_street_col
    )


# --- after_lookdev: displacement, ivy, leaves, decals, tufts ------------------------------------


def _add_grass_tuft_template(collection: Any, leaf_mat: Any) -> Any:
    """Tiny crossed grass tuft template for edge grounding scatter."""
    import bmesh

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.verify()
    for rot_z_deg in (-35.0, 25.0, 85.0):
        ang = math.radians(rot_z_deg)
        dx, dy = math.cos(ang) * 0.045, math.sin(ang) * 0.045
        nx, ny = -dy * 0.25, dx * 0.25
        v0 = bm.verts.new((-dx, -dy, 0.0))
        v1 = bm.verts.new((dx, dy, 0.0))
        v2 = bm.verts.new((dx * 0.8 + nx, dy * 0.8 + ny, 0.085))
        v3 = bm.verts.new((-dx * 0.8 + nx, -dy * 0.8 + ny, 0.085))
        face = bm.faces.new((v0, v1, v2, v3))
        for loop, uv in zip(
            face.loops, ((0.2, 0.05), (0.8, 0.05), (0.8, 0.95), (0.2, 0.95)), strict=True
        ):
            loop[uv_layer].uv = uv
    mesh = bpy.data.meshes.new("GrassTuft_V4_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new("GrassTuft_V4", mesh)
    collection.objects.link(obj)
    obj.data.materials.append(leaf_mat)
    return obj


def after_lookdev(ctx: Any) -> None:  # noqa: PLR0915 - verbatim port
    from blender_lib import decal_system, env_details, env_worldbuilding, geonodes_craft

    mats = ctx.materials
    _tex_dir, decal_dir, _interior_dir = _dirs(ctx)

    # Townhouses behind the wall: randomized multi-window twilight glass.
    for mach_name in (
        "MachiyaHouse_LeftRear_V7",
        "MachiyaHouse_RightRear_V7",
        "MachiyaHouse_WestOpposite_V7",
    ):
        m_obj = bpy.data.objects.get(mach_name)
        if m_obj is not None and m_obj.data is not None:
            for si, slot in enumerate(m_obj.material_slots):
                if slot.material is not None and "Interior" in slot.material.name:
                    m_obj.data.materials[si] = mats["SLOT_DISTRICT_WINDOW"]

    # 8GB-safe SIMPLE adaptive micro-displacement only on the near cobble deck.
    cobble_deck = bpy.data.objects.get("CobbleBase_Deck")
    if cobble_deck is not None:
        geonodes_craft.apply_safe_adaptive_displacement(
            cobble_deck,
            mats["SLOT_MOSSY_COBBLE"],
            camera_dist_m=5.8,
            dicing_rate=1.8,
            max_subdivisions=5,
            offscreen_dicing_scale=8.0,
            subdivision_type="SIMPLE",
        )

    # Creeping ivy on the kiosk and the garden wall.
    foliage_col = ensure_collection("04_Foliage")
    vines: list[tuple[str, Any, tuple[float, float, float], int, float]] = []
    kiosk_shell = bpy.data.objects.get("TeaKiosk_Shell")
    if kiosk_shell is not None:
        vines.append(("KioskCreepingIvy_V6", kiosk_shell, (0.98, 0.92, 0.55), 77, 1.85))
    garden_walls = bpy.data.objects.get("GardenPerimeterWalls_V6")
    if garden_walls is not None:
        vines.append(("GardenWallIvy_V6_Right", garden_walls, (2.55, 1.38, 0.45), 108, 1.65))
        vines.append(("GardenWallIvy_V6_Left", garden_walls, (-3.25, 1.38, 0.45), 214, 1.65))
    for v_name, host, start_pt, seed, length in vines:
        vine = geonodes_craft.build_surface_creeping_vine(
            v_name,
            host,
            start_point=start_pt,
            num_stems=4,
            max_length_m=length,
            step_m=0.14,
            seed=seed,
            stem_slot="SLOT_AGED_CEDAR",
            leaf_slot="SLOT_FOLIAGE_LEAF",
            collection=foliage_col,
        )
        vine.data.materials[0] = mats["SLOT_AGED_CEDAR"]
        vine.data.materials[1] = mats["SLOT_FOLIAGE_LEAF"]

    leaves = env_worldbuilding.build_wet_fallen_leaves_cluster(
        "WetFallenLeaves_V6",
        curb_segments=[
            (-2.70, -2.32, 2.70, -2.32, 0.0, 1.0),
            (-2.72, -2.20, -2.72, 1.40, 1.0, 0.0),
            (-1.40, -0.45, 1.40, -0.45, 0.0, -1.0),
            (-4.20, 1.35, 3.80, 1.35, 0.0, -1.0),
        ],
        z_ground=0.149,
        count_per_segment=24,
        band_width_m=0.45,
        leaf_size_m=0.075,
        seed=707,
        leaf_slot="SLOT_FALLEN_LEAF",
        collection=foliage_col,
    )
    leaves.data.materials[0] = mats["SLOT_FALLEN_LEAF"]

    # True RGBA surface decals on the kiosk shell (no shadow).
    props_col = ensure_collection("03_Props")
    rain = decal_dir / "rain_streak_decal.png"
    poster = decal_dir / "vintage_tea_poster.png"
    if kiosk_shell is not None:
        decals = []
        if rain.is_file():
            decals += [
                ("Decal_RainStreak_LeftSill", rain, (-0.48, -1.20, 0.72), (0, 1, 0), 0.58, 0.42, 0),
                ("Decal_RainStreak_RightSill", rain, (0.50, -1.20, 0.72), (0, 1, 0), 0.56, 0.42, 0),
            ]
        else:
            ctx.report["warnings"].append("v4 hooks: refs/decals/rain_streak_decal.png missing")
        if poster.is_file():
            decals.append(
                ("Decal_VintageTeaPoster", poster, (1.80, 0.42, 1.48), (-1, 0, 0), 0.42, 0.54, 2.5)
            )
        else:
            ctx.report["warnings"].append("v4 hooks: refs/decals/vintage_tea_poster.png missing")
        for name, img, origin, direction, w, h, roll in decals:
            decal_system.snap_decal_to_mesh(
                name,
                img,
                kiosk_shell,
                ray_origin=origin,
                ray_direction=tuple(float(v) for v in direction),
                width_m=w,
                height_m=h,
                offset_m=0.004,
                roll_deg=roll,
                collection=props_col,
            )

    # Edge grass tufts at curb / plinth joints.
    tuft_tpl = _add_grass_tuft_template(ensure_collection("07_Horizon"), mats["SLOT_FOLIAGE_LEAF"])
    tuft_tpl.hide_render = True
    tuft_col = bpy.data.collections.new("_InstLib_GrassTuft")
    tuft_col.objects.link(tuft_tpl)
    env_details.scatter_edge_grounding_tufts(
        tuft_col,
        [
            (-1.35, -0.58, 1.35, -0.58, 0.145),
            (-2.55, -2.16, 2.55, -2.16, 0.145),
            (1.10, -0.58, 1.85, -0.15, 0.145),
        ],
        count_per_segment=10,
        seed=2048,
        scale_range=(0.7, 1.25),
        collection_name="04_Foliage",
    )

    # Anything the dressing created with a SLOT_* placeholder gets the library material.
    from blender_lib.lookdev_runtime import _bind_slots

    _bind_slots(ctx)


# --- before_mood: blue-hour twilight rig ----------------------------------------------------------


def _look_at(obj: Any, target: tuple[float, float, float]) -> None:
    from mathutils import Vector

    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat("-Z", "Y").to_euler()


def _key_and_rim(ctx: Any) -> None:
    """KeyLight (low warm sun) + cool RimFillLight, as `setup_four_layer_lighting` made them;
    the rig already built the manifest practicals, so that helper is not called again."""
    from blender_lib._compat import hex_to_rgba

    col = ensure_collection("05_Lights_Cam")
    lighting = ctx.manifest["lighting"]
    key_cfg = lighting["key_light"]
    if bpy.data.objects.get("KeyLight") is None:
        data = bpy.data.lights.new("KeyLight", type=key_cfg["type"])
        data.energy = 0.65
        data.color = (1.0, 0.62, 0.44)
        if hasattr(data, "angle"):
            data.angle = math.radians(5.5)
        key = bpy.data.objects.new("KeyLight", data)
        key.rotation_euler = tuple(math.radians(float(a)) for a in key_cfg["rotation_deg"])
        col.objects.link(key)
    if bpy.data.objects.get("RimFillLight") is None:
        cam = next(c for c in ctx.manifest["cameras"] if c["id"] == HERO_CAMERA)
        tx, ty, tz = (float(v) for v in cam["target_m"])
        data = bpy.data.lights.new("RimFillLight", type="AREA")
        data.energy = max(25.0, float(key_cfg["energy"]) * 18.0)
        data.color = hex_to_rgba(lighting.get("world_color_hex", "#5A78B8"))[:3]
        data.size = 3.5
        rim = bpy.data.objects.new("RimFillLight", data)
        rim.location = (tx - 4.5, ty + 5.5, tz + 3.2)
        _look_at(rim, (tx, ty, tz))
        rim.visible_glossy = False
        col.objects.link(rim)


def before_mood(ctx: Any, mood: str) -> None:  # noqa: PLR0915 - verbatim port
    from blender_lib import lighting_env

    if mood != "dusk":
        return
    _, decal_dir, _ = _dirs(ctx)
    _key_and_rim(ctx)
    # Rig sun lamp (if any) would fight the low KeyLight at blue hour.
    for obj in bpy.data.objects:
        if obj.type == "LIGHT" and obj.data.type == "SUN" and obj.name != "KeyLight":
            obj.hide_render = True

    lighting_env.setup_twilight_cloud_sky(
        horizon_hex="#5A4B6E",
        horizon_glow_hex="#7A515E",
        mid_sky_hex="#182A52",
        zenith_hex="#080F22",
        cloud_hex="#233354",
        cloud_highlight_hex="#B8765C",
        cloud_coverage=0.50,
        cloud_scale=2.8,
        strength=1.15,
    )
    lamp_pts = sorted(_STATE.get("lamp_positions") or [], key=lambda p: p[0] ** 2 + p[1] ** 2)[:16]
    if not lamp_pts:
        lamp_pts = [(-12.2, 0.2, 4.6), (-12.2, 5.2, 4.6), (10.5, -5.8, 5.2)]
    lighting_env.add_distant_bokeh_practicals(
        lamp_pts, color_hex="#FF9B42", energy=280.0, bulb_radius_m=0.12
    )
    foot = _STATE.get("terminus_lanterns") or []
    if foot:
        lights = [
            {
                "name": f"TerminusStairLight_{i}",
                "type": "POINT",
                "location_m": (lx, ly - 0.15, lz + 0.15),
                "color_hex": "#FF9D45",
                "energy": 95.0,
                "radius_m": 0.25,
            }
            for i, (lx, ly, lz) in enumerate(foot[:2])
        ]
        lighting_env.add_shadow_pocket_practicals(lights)
        for li in lights:
            obj = bpy.data.objects.get(li["name"])
            if obj is not None:
                obj.visible_glossy = False

    lighting_env.setup_atmosphere(ctx.manifest, bounds_m=(14.0, 14.0, 8.0))
    lighting_env.setup_aerial_perspective_haze(
        clear_radius_m=15.0,
        max_radius_m=155.0,
        max_height_m=48.0,
        base_density=0.00095,
        height_falloff_m=18.0,
        haze_color_hex="#2E4470",
        anisotropy=0.50,
    )
    lighting_env.add_radial_volume_fog(
        "LanternAtmosphereGlow_V5",
        location=(-0.72, -0.90, 1.55),
        scale=(2.1, 2.1, 1.3),
        density_peak=0.005,
        anisotropy=0.72,
        color_hex="#FFE2B8",
    )
    # Keep the window spill area lamp from reflecting as a white box on the glass.
    win = bpy.data.objects.get("WindowWarmSpill")
    if win is not None:
        win.location = (0.0, 0.08, 1.68)
        win.data.energy = 38.0
        win.rotation_euler = (math.radians(52.0), 0.0, 0.0)
        win.visible_glossy = False
        win.visible_transmission = False

    pockets = [
        ("InteriorTeaAmberFill", "POINT", (0.0, 0.25, 1.48), "#FF9A3C", 60.0, 0.20),
        ("DuskRoofCoolRim", "AREA", (1.8, -2.6, 4.4), "#8EB4FF", 95.0, 1.6),
        ("BenchJarWarmBounce", "POINT", (-1.55, -2.15, 0.88), "#FFD6A0", 14.0, 0.45),
    ]
    lighting_env.add_shadow_pocket_practicals(
        [
            {"name": n, "type": t, "location_m": loc, "color_hex": c, "energy": e, "radius_m": r}
            for n, t, loc, c, e, r in pockets
        ]
    )
    for name, *_ in pockets:
        obj = bpy.data.objects.get(name)
        if obj is not None:
            obj.visible_glossy = False
    rim_fill = bpy.data.objects.get("DuskRoofCoolRim")
    if rim_fill is not None:
        rim_fill.rotation_euler = (math.radians(48.0), 0.0, math.radians(24.0))
    lantern = bpy.data.objects.get("LanternGlow")
    if lantern is not None:
        lantern.data.energy = 140.0

    cam = next(c for c in ctx.manifest["cameras"] if c["id"] == HERO_CAMERA)
    lighting_env.add_negative_fill_flag(
        "CinemaNegativeFill_Left",
        target_loc=cam["target_m"],
        camera_loc=cam["location_m"],
        side="left",
        distance_m=4.6,
        size_xy_m=(3.0, 2.5),
        visible_glossy=False,
        visible_shadow=False,
    )
    gobo = decal_dir / "tree_canopy_gobo.png"
    if gobo.is_file():
        lighting_env.add_alpha_gobo_card(
            "TreeCanopyGobo_Sun",
            gobo,
            light_location=(5.4, -3.8, 5.4),
            target_location=(0.5, 0.2, 0.8),
            distance_from_light_m=1.6,
            size_m=2.8,
        )

    # DOF focused on the kiosk counter window.
    cam_obj = ctx.cameras.get(HERO_CAMERA)
    if cam_obj is not None and bpy.data.objects.get("CameraFocus_Counter") is None:
        focus = bpy.data.objects.new("CameraFocus_Counter", None)
        focus.location = (0.0, -0.35, 1.35)
        ensure_collection("05_Lights_Cam").objects.link(focus)
        cam_obj.data.dof.use_dof = True
        cam_obj.data.dof.focus_object = focus
        cam_obj.data.dof.aperture_fstop = float(cam.get("dof_fstop", 5.6))

    for h_name in ("CinemaNegativeFill_Left", "TreeCanopyGobo_Sun", "GoboShadowCaster"):
        obj = bpy.data.objects.get(h_name)
        if obj is not None:
            obj.visible_camera = False
