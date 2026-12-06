"""End-to-end v4 Game-CG scene assembler, LookDev binder, QA auditor & RTX 4060 renderer."""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path
from typing import Any

SCENE_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCENE_DIR.parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

MANIFEST_PATH = SCENE_DIR / "scene_manifest.json"
TEX_DIR = SCENE_DIR / "refs" / "textures"
DECAL_DIR = SCENE_DIR / "refs" / "decals"
INTERIOR_DIR = SCENE_DIR / "refs" / "interiors"
RENDERS_DIR = SCENE_DIR / "renders"


def _reset_scene_in_place() -> None:
    import bpy

    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for col in list(bpy.data.collections):
        bpy.data.collections.remove(col)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat)
    for light in list(bpy.data.lights):
        bpy.data.lights.remove(light)
    for cam in list(bpy.data.cameras):
        bpy.data.cameras.remove(cam)


def _tex_paths(stem: str) -> tuple[Path, Path, Path]:
    cal = TEX_DIR / f"{stem}_albedo_calibrated.png"
    alb = cal if cal.is_file() else (TEX_DIR / f"{stem}_albedo.png")
    nrm = TEX_DIR / f"{stem}_normal.png"
    rgh = TEX_DIR / f"{stem}_roughness.png"
    return alb, nrm, rgh


def _build_solid_pbr_mat(
    name: str, hex_color: str, *, metallic: float = 0.0, roughness: float = 0.45
) -> Any:
    import bpy

    from blender_lib._compat import ensure_node_tree, find_node_by_type, get_socket, hex_to_rgba

    mat = bpy.data.materials.new(name)
    nt = ensure_node_tree(mat)
    bsdf = find_node_by_type(nt, "BSDF_PRINCIPLED") or nt.nodes.new("ShaderNodeBsdfPrincipled")
    b_in = get_socket(bsdf.inputs, "Base Color")
    m_in = get_socket(bsdf.inputs, "Metallic")
    r_in = get_socket(bsdf.inputs, "Roughness")
    if b_in is not None:
        b_in.default_value = hex_to_rgba(hex_color)
    if m_in is not None:
        m_in.default_value = metallic
    if r_in is not None:
        r_in.default_value = roughness
    return mat


def _build_washi_lantern_mat() -> Any:
    import bpy

    from blender_lib._compat import ensure_node_tree, find_node_by_type, get_socket, hex_to_rgba

    mat = bpy.data.materials.new("Mat_LanternWashi_V5")
    nt = ensure_node_tree(mat)
    bsdf = find_node_by_type(nt, "BSDF_PRINCIPLED") or nt.nodes.new("ShaderNodeBsdfPrincipled")

    washi_alb, washi_nrm, washi_rgh = _tex_paths("washi_paper_v5")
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


def _build_slot_materials() -> dict[str, Any]:
    from blender_lib import stylized_shader as ss
    from blender_lib._compat import ensure_node_tree, find_node_by_type

    mats: dict[str, Any] = {}

    # 1. Timber, plaster, roof tile, brick garden wall & dressed granite plinth (single weathering)
    for slot, stem, preset, tile_m, coat_w, damp_h, contact_moss in (
        ("SLOT_AGED_CEDAR", "aged_cedar_v4", "bare_wood", 1.1, 0.0, 0.55, 0.24),
        ("SLOT_WEATHERED_PLASTER", "weathered_plaster_v4", "aged_plaster", 1.5, 0.0, 0.65, 0.26),
        ("SLOT_ROOF_TILE", "clay_roof_tile_v4", "brick_masonry", 0.9, 0.14, 0.35, 0.18),
        ("SLOT_BRICK_WALL", "brick_garden_wall_v4", "brick_masonry", 1.4, 0.0, 0.70, 0.30),
        ("SLOT_STONE_PLINTH", "stone_plinth_v5", "brick_masonry", 1.1, 0.0, 0.42, 0.36),
    ):
        alb, nrm, rgh = _tex_paths(stem)
        m = ss.build_physical_pbr_material(
            f"Mat_{stem}",
            alb,
            preset=preset,
            normal_path=nrm if nrm.is_file() else None,
            roughness_path=rgh if rgh.is_file() else None,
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

    # 2. HeightLerp Puddle Cobblestone with ShaderNodeDisplacement (`displacement_scale_m=0.018`)
    cob_alb, cob_nrm, cob_rgh = _tex_paths("mossy_cobble_v4")
    cob_bump = TEX_DIR / "mossy_cobble_v4_bump.png"
    mats["SLOT_MOSSY_COBBLE"] = ss.build_height_lerp_puddle_material(
        "Mat_MossyCobblePuddle_V5",
        cob_alb,
        base_height_path=cob_bump if cob_bump.is_file() else None,
        base_normal_path=cob_nrm if cob_nrm.is_file() else None,
        base_roughness_path=cob_rgh if cob_rgh.is_file() else None,
        tile_size_m=1.4,
        puddle_level=0.52,
        puddle_roughness=0.012,
        puddle_ripple_strength=0.010,
        wetness_band_width=0.24,
        height_contrast=0.10,
        displacement_scale_m=0.018,
        enable_displacement=True,
    )

    # 3. Signboard & Handwritten A-frame Chalkboard Menu
    sig_alb, sig_nrm, sig_rgh = _tex_paths("tea_kiosk_signboard_v4")
    mats["SLOT_SIGNBOARD"] = ss.build_uv_handpainted_material(
        "Mat_Signboard_V4",
        sig_alb,
        normal_path=sig_nrm if sig_nrm.is_file() else None,
        roughness_path=sig_rgh if sig_rgh.is_file() else None,
        uv_scale=(1.0, 1.0),
        normal_strength=0.75,
        roughness_default=0.52,
    )
    chk_alb, chk_nrm, chk_rgh = _tex_paths("chalkboard_menu_v5")
    mats["SLOT_CHALKBOARD_MENU"] = ss.build_uv_handpainted_material(
        "Mat_ChalkboardMenu_V5",
        chk_alb,
        normal_path=chk_nrm if chk_nrm.is_file() else None,
        roughness_path=chk_rgh if chk_rgh.is_file() else None,
        uv_scale=(1.0, 1.0),
        normal_strength=0.35,
        roughness_default=0.78,
    )

    # 4. Interior Mapping Parallax Tea Room Window (with v5 depth-box UV & EXTEND edge clamping)
    int_path = INTERIOR_DIR / "tea_shop_interior_lit.png"
    mats["SLOT_INTERIOR_WINDOW"] = ss.build_interior_mapping_window_material(
        "Mat_InteriorParallax_V5",
        int_path,
        room_depth=1.4,
        emission_strength=1.95,
        glass_ior=1.5,
        glass_roughness=0.03,
        randomize_per_object=False,
    )

    # 5. Physical Fresnel Glass with subtle waviness
    mats["SLOT_GLASS_WINDOW"] = ss.build_thin_glass_material(
        "Mat_GlassRipple_V4",
        tint_hex="#E2EEEB",
        roughness=0.025,
        ior=1.50,
        reflection_blend=0.22,
        waviness_strength=0.014,
    )

    # 6. Woven Indigo Linen Noren Curtains (Center calligraphy; Sides weave corner sample)
    nor_alb, nor_nrm, nor_rgh = _tex_paths("noren_cloth_v5")
    mats["SLOT_NOREN_CENTER"] = ss.build_sheer_fabric_material(
        "Mat_NorenCenterCalligraphy_V5",
        nor_alb,
        normal_path=nor_nrm if nor_nrm.is_file() else None,
        roughness_path=nor_rgh if nor_rgh.is_file() else None,
        uv_scale=(1.0, 1.0),
        translucent_factor=0.32,
        transparent_factor=0.03,
        sheen_weight=0.58,
        tint_hex="#283546",
    )
    mats["SLOT_NOREN_FABRIC"] = ss.build_sheer_fabric_material(
        "Mat_NorenIndigoLinen_V5",
        nor_alb,
        normal_path=nor_nrm if nor_nrm.is_file() else None,
        roughness_path=nor_rgh if nor_rgh.is_file() else None,
        uv_scale=(0.18, 0.18),
        translucent_factor=0.32,
        transparent_factor=0.03,
        sheen_weight=0.58,
        tint_hex="#233142",
    )
    side_mapping = find_node_by_type(ensure_node_tree(mats["SLOT_NOREN_FABRIC"]), "MAPPING")
    if side_mapping is not None:
        side_mapping.inputs["Location"].default_value = (0.04, 0.04, 0.0)

    # 7. Botanical Foliage Alpha Cutout + Translucency
    leaf_alb = TEX_DIR / "sycamore_leaf_sprig_v4_albedo.png"
    leaf_alpha = TEX_DIR / "sycamore_leaf_sprig_v4_alpha.png"
    leaf_nrm = TEX_DIR / "sycamore_leaf_sprig_v4_normal.png"
    leaf_rgh = TEX_DIR / "sycamore_leaf_sprig_v4_roughness.png"
    mats["SLOT_FOLIAGE_LEAF"] = ss.build_alpha_foliage_material(
        "Mat_FoliageLeaf_V4",
        leaf_alb,
        alpha_path=leaf_alpha if leaf_alpha.is_file() else None,
        normal_path=leaf_nrm if leaf_nrm.is_file() else None,
        roughness_path=leaf_rgh if leaf_rgh.is_file() else None,
        translucent_factor=0.32,
        translucent_tint_hex="#7EA650",
        roughness_default=0.52,
        normal_strength=0.45,
        ao_strength=0.14,
    )

    # Restrain L2 brick wall saturation & brightness so warm foreground kiosk leads visually
    if "SLOT_BRICK_WALL" in mats:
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

    # 8. Wrought Iron, Road Paint, Wet Asphalt & Wet Fallen Leaves
    mats["SLOT_WROUGHT_IRON"] = _build_solid_pbr_mat(
        "Mat_WroughtIron_V4", "#282A30", metallic=0.88, roughness=0.42
    )
    mats["SLOT_ROAD_PAINT"] = _build_solid_pbr_mat(
        "Mat_RoadPaint_V6", "#62656A", metallic=0.0, roughness=0.76
    )
    asp_alb, asp_nrm, asp_rgh = _tex_paths("wet_asphalt_v6")
    asp_bump = TEX_DIR / "wet_asphalt_v6_bump.png"
    mats["SLOT_WET_ASPHALT"] = ss.build_height_lerp_puddle_material(
        "Mat_WetAsphaltPuddle_V6",
        asp_alb,
        base_height_path=asp_bump if asp_bump.is_file() else None,
        base_normal_path=asp_nrm if asp_nrm.is_file() else None,
        base_roughness_path=asp_rgh if asp_rgh.is_file() else None,
        tile_size_m=2.6,
        puddle_level=0.45,
        puddle_roughness=0.016,
        puddle_ripple_strength=0.008,
        wetness_band_width=0.22,
        height_contrast=0.10,
        enable_displacement=False,
    )
    fl_alb = TEX_DIR / "fallen_leaves_v6_albedo.png"
    fl_alpha = TEX_DIR / "fallen_leaves_v6_alpha.png"
    fl_nrm = TEX_DIR / "fallen_leaves_v6_normal.png"
    fl_rgh = TEX_DIR / "fallen_leaves_v6_roughness.png"
    mats["SLOT_FALLEN_LEAF"] = ss.build_alpha_foliage_material(
        "Mat_FallenLeaf_V6",
        fl_alb,
        alpha_path=fl_alpha if fl_alpha.is_file() else None,
        normal_path=fl_nrm if fl_nrm.is_file() else None,
        roughness_path=fl_rgh if fl_rgh.is_file() else None,
        translucent_factor=0.12,
        translucent_tint_hex="#C4783A",
        roughness_default=0.24,
        normal_strength=0.40,
        ao_strength=0.10,
    )
    mats["SLOT_LANTERN_WASHI"] = _build_washi_lantern_mat()

    # 9. v8 Multi-Block District (4 distinct styles), Lit Signboxes, Biome Terrain & Curtain Windows
    mats["SLOT_TREE_BARK"] = mats["SLOT_AGED_CEDAR"]
    mats["SLOT_DARK_OAK"] = _build_solid_pbr_mat(
        "Mat_DarkOak_V8", "#2B1E17", metallic=0.0, roughness=0.66
    )
    mats["SLOT_AWNING_STRIPE"] = _build_solid_pbr_mat(
        "Mat_AwningAccent_V8", "#6B3028", metallic=0.0, roughness=0.74
    )

    ced_alb, ced_nrm, ced_rgh = _tex_paths("aged_cedar_v4")
    yakisugi_mat = ss.build_physical_pbr_material(
        "Mat_YakisugiCharred_V8",
        ced_alb,
        preset="bare_wood",
        normal_path=ced_nrm if ced_nrm.is_file() else None,
        roughness_path=ced_rgh if ced_rgh.is_file() else None,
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
        yakisugi_mat,
        palette_hexes=("#2A2422", "#332A26", "#232022", "#3B302B"),
        tint_strength=0.72,
        hue_jitter=0.015,
        value_jitter=0.08,
    )
    mats["SLOT_YAKISUGI_CHARRED"] = yakisugi_mat

    v9_signs_atlas = TEX_DIR / "district_signboards_v9.png"
    mats["SLOT_LIT_SIGNBOX"] = ss.build_atlas_signbox_material(
        "Mat_LitSignbox_V9",
        atlas_path=v9_signs_atlas if v9_signs_atlas.is_file() else None,
        atlas_grid=(2, 2),
        emission_strength=1.25,
        roughness=0.28,
    )

    soil_alb = TEX_DIR / "mossy_cobble_v4_albedo_seamless.png"
    soil_nrm = TEX_DIR / "mossy_cobble_v4_normal.png"
    rock_alb = TEX_DIR / "stone_plinth_v5_albedo_seamless.png"
    rock_nrm = TEX_DIR / "stone_plinth_v5_normal.png"
    mats["SLOT_BIOME_TERRAIN"] = ss.build_biome_terrain_material(
        "Mat_BiomeTerrain_V10",
        grass_hex="#233A1E",
        soil_hex="#332B21",
        rock_hex="#47443E",
        slope_rock_start=0.52,
        slope_rock_end=0.82,
        altitude_forest_m=0.8,
        ground_albedo_path=soil_alb if soil_alb.is_file() else None,
        ground_normal_path=soil_nrm if soil_nrm.is_file() else None,
        rock_albedo_path=rock_alb if rock_alb.is_file() else None,
        rock_normal_path=rock_nrm if rock_nrm.is_file() else None,
        tile_size_m=5.5,
        strata_strength=0.18,
    )
    v9_rooms_atlas = INTERIOR_DIR / "district_rooms_atlas_v9.png"
    mats["SLOT_DISTRICT_WINDOW"] = ss.build_multi_window_interior_material(
        "Mat_DistrictWindow_V9",
        room_atlas_path=v9_rooms_atlas
        if v9_rooms_atlas.is_file()
        else (int_path if int_path.is_file() else None),
        atlas_grid=(3, 2) if v9_rooms_atlas.is_file() else (1, 1),
        lit_ratio=0.60,
        warm_hex="#FFD28E",
        cool_dim_hex="#18243A",
        emission_strength=2.6,
        glass_ior=1.50,
        glass_roughness=0.05,
    )
    pl_alb, pl_nrm, pl_rgh = _tex_paths("weathered_plaster_v4")
    dist_plaster = ss.build_physical_pbr_material(
        "Mat_DistrictPlaster_V8",
        pl_alb,
        preset="aged_plaster",
        normal_path=pl_nrm if pl_nrm.is_file() else None,
        roughness_path=pl_rgh if pl_rgh.is_file() else None,
        real_world_tile_m=1.5,
        projection="UV",
        weathering={
            "top_dust_strength": 0.14,
            "rising_damp_strength": 0.24,
            "macro_grunge_strength": 0.18,
        },
        ao_strength=0.30,
        normal_strength=0.82,
    )
    ss.add_instance_palette_variation(
        dist_plaster,
        palette_hexes=("#D2C4AD", "#C2B49D", "#B2A592", "#C9B193"),
        tint_strength=0.30,
        hue_jitter=0.025,
        value_jitter=0.10,
    )
    mats["SLOT_DISTRICT_PLASTER"] = dist_plaster

    br_alb, br_nrm, br_rgh = _tex_paths("brick_garden_wall_v4")
    dist_brick = ss.build_physical_pbr_material(
        "Mat_DistrictBrick_V8",
        br_alb,
        preset="brick_masonry",
        normal_path=br_nrm if br_nrm.is_file() else None,
        roughness_path=br_rgh if br_rgh.is_file() else None,
        real_world_tile_m=1.4,
        projection="UV",
        weathering={
            "top_dust_strength": 0.14,
            "rising_damp_strength": 0.28,
            "macro_grunge_strength": 0.20,
        },
        ao_strength=0.32,
        normal_strength=0.85,
    )
    ss.add_instance_palette_variation(
        dist_brick,
        palette_hexes=("#8C4B3B", "#7A4035", "#9B5B47", "#6B3D36", "#A46952"),
        tint_strength=0.34,
        hue_jitter=0.02,
        value_jitter=0.10,
    )
    mats["SLOT_DISTRICT_BRICK"] = dist_brick
    return mats


def _bind_all_slot_materials(slot_materials: dict[str, Any]) -> int:
    import bpy

    from blender_lib.scene_assembler import normalize_slot_name

    replaced = 0
    for obj in bpy.data.objects:
        if obj.type != "MESH" or obj.data is None:
            continue
        for idx, slot in enumerate(obj.material_slots):
            if slot.material is None:
                continue
            key = normalize_slot_name(slot.material.name)
            if key in slot_materials:
                obj.data.materials[idx] = slot_materials[key]
                replaced += 1
    return replaced


def _add_grass_tuft_template(collection: Any, leaf_mat: Any) -> Any:
    """Create a tiny crossed grass tuft template object for edge grounding scatter."""
    import bmesh
    import bpy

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


def build_and_render(
    *,
    samples: int = 96,
    render_calibration: bool = True,
) -> dict[str, Any]:
    """Assemble full v4 scene, run QA gates, and render benchmark + VFX calibration on RTX 4060."""
    import bpy

    from blender_lib import (
        asset_qa,
        decal_system,
        env_details,
        env_worldbuilding,
        geonodes_craft,
        lighting_env,
        modular_arch_kit,
        scene_assembler,
        street_dressing,
        terrain_biome,
    )
    from blender_lib._compat import ensure_collection

    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    master_blend = SCENE_DIR / "scene_master.blend"
    _reset_scene_in_place()
    bpy.ops.wm.save_as_mainfile(filepath=str(master_blend))

    # 1. Assemble all standalone `asset.blend` modules cleanly
    assembly_report = scene_assembler.assemble_scene(MANIFEST_PATH, clear_existing=True, link=False)

    # 2. Bind v4/v7 physical shaders, HeightLerp puddles & Raycast weathering
    slot_mats = _build_slot_materials()
    replaced = _bind_all_slot_materials(slot_mats)

    # Swap neighborhood townhouses behind wall to randomized multi-window twilight glass
    for mach_name in (
        "MachiyaHouse_LeftRear_V7",
        "MachiyaHouse_RightRear_V7",
        "MachiyaHouse_WestOpposite_V7",
    ):
        m_obj = bpy.data.objects.get(mach_name)
        if m_obj is not None and m_obj.data is not None:
            for si, slot in enumerate(m_obj.material_slots):
                if slot.material is not None and "Interior" in slot.material.name:
                    m_obj.data.materials[si] = slot_mats["SLOT_DISTRICT_WINDOW"]

    # 3. Enable 8GB-safe SIMPLE adaptive micro-displacement ONLY on near cobble deck
    cobble_deck = bpy.data.objects.get("CobbleBase_Deck")
    if cobble_deck is not None:
        geonodes_craft.apply_safe_adaptive_displacement(
            cobble_deck,
            slot_mats["SLOT_MOSSY_COBBLE"],
            camera_dist_m=5.8,
            dicing_rate=1.8,
            max_subdivisions=5,
            offscreen_dicing_scale=8.0,
            subdivision_type="SIMPLE",
        )

    # 4. Grow branched v6 creeping ivy vines on kiosk & front brick wall + wet fallen leaves
    foliage_col = ensure_collection("04_Foliage")
    kiosk_shell = bpy.data.objects.get("TeaKiosk_Shell")
    if kiosk_shell is not None:
        vine_obj = geonodes_craft.build_surface_creeping_vine(
            "KioskCreepingIvy_V6",
            kiosk_shell,
            start_point=(0.98, 0.92, 0.55),
            num_stems=4,
            max_length_m=1.85,
            step_m=0.14,
            seed=77,
            stem_slot="SLOT_AGED_CEDAR",
            leaf_slot="SLOT_FOLIAGE_LEAF",
            collection=foliage_col,
        )
        vine_obj.data.materials[0] = slot_mats["SLOT_AGED_CEDAR"]
        vine_obj.data.materials[1] = slot_mats["SLOT_FOLIAGE_LEAF"]

    garden_walls = bpy.data.objects.get("GardenPerimeterWalls_V6")
    if garden_walls is not None:
        for v_name, start_pt, v_seed in (
            ("GardenWallIvy_V6_Right", (2.55, 1.38, 0.45), 108),
            ("GardenWallIvy_V6_Left", (-3.25, 1.38, 0.45), 214),
        ):
            wall_vine = geonodes_craft.build_surface_creeping_vine(
                v_name,
                garden_walls,
                start_point=start_pt,
                num_stems=4,
                max_length_m=1.65,
                step_m=0.14,
                seed=v_seed,
                stem_slot="SLOT_AGED_CEDAR",
                leaf_slot="SLOT_FOLIAGE_LEAF",
                collection=foliage_col,
            )
            wall_vine.data.materials[0] = slot_mats["SLOT_AGED_CEDAR"]
            wall_vine.data.materials[1] = slot_mats["SLOT_FOLIAGE_LEAF"]

    leaves_obj = env_worldbuilding.build_wet_fallen_leaves_cluster(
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
    leaves_obj.data.materials[0] = slot_mats["SLOT_FALLEN_LEAF"]

    # 5. Snap true RGBA surface decals onto `TeaKiosk_Shell` (`visible_shadow=False`)
    props_col = ensure_collection("03_Props")
    rain_decal = DECAL_DIR / "rain_streak_decal.png"
    if rain_decal.is_file() and kiosk_shell is not None:
        decal_system.snap_decal_to_mesh(
            "Decal_RainStreak_LeftSill",
            rain_decal,
            kiosk_shell,
            ray_origin=(-0.48, -1.20, 0.72),
            ray_direction=(0.0, 1.0, 0.0),
            width_m=0.58,
            height_m=0.42,
            offset_m=0.004,
            collection=props_col,
        )
        decal_system.snap_decal_to_mesh(
            "Decal_RainStreak_RightSill",
            rain_decal,
            kiosk_shell,
            ray_origin=(0.50, -1.20, 0.72),
            ray_direction=(0.0, 1.0, 0.0),
            width_m=0.56,
            height_m=0.42,
            offset_m=0.004,
            collection=props_col,
        )
    poster_decal = DECAL_DIR / "vintage_tea_poster.png"
    if poster_decal.is_file() and kiosk_shell is not None:
        decal_system.snap_decal_to_mesh(
            "Decal_VintageTeaPoster",
            poster_decal,
            kiosk_shell,
            ray_origin=(1.80, 0.42, 1.48),
            ray_direction=(-1.0, 0.0, 0.0),
            width_m=0.42,
            height_m=0.54,
            offset_m=0.004,
            roll_deg=2.5,
            collection=props_col,
        )

    # 6. Scatter subtle edge grass tufts at curb/plinth joints
    tuft_tpl = _add_grass_tuft_template(
        ensure_collection("07_Horizon"), slot_mats["SLOT_FOLIAGE_LEAF"]
    )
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

    # 6.5 v10 Open Streetscape, Road Terminus, Layered Hillside Forest & Courtyard Eco
    def v7_height_fn(x: float, y: float) -> float:
        return terrain_biome.sample_terrain_height(
            x,
            y,
            flat_radius_m=47.0,
            transition_m=24.0,
            hill_amp_m=20.0,
            ridge_freq=0.024,
            seed=42,
        )

    import bmesh

    from blender_lib import geo_primitives as gp

    # Extend north avenue asphalt cleanly out to hill terminus without obstructing road corridors
    v7_street_col = ensure_collection("07_V7_StreetEco")
    bm_ext_road = bmesh.new()
    gp.add_box_bottom(bm_ext_road, -6.7, 39.8, -0.06, 7.8, 12.0, 0.06, mat_idx=0)
    gp.build_mesh_object(
        "V7_NorthAvenueApron",
        bm_ext_road,
        ["SLOT_WET_ASPHALT"],
        collection=v7_street_col,
        uv_scale=1.0,
        smooth_shading=True,
        auto_sharp_angle_deg=35.0,
    )
    bm_ext_sw = bmesh.new()
    gp.add_box_bottom(bm_ext_sw, -12.2, 39.8, 0.0, 3.2, 12.0, 0.145, bevel=0.008, mat_idx=0)
    gp.add_box_bottom(bm_ext_sw, -1.2, 39.8, 0.0, 3.2, 12.0, 0.145, bevel=0.008, mat_idx=0)
    north_ext_sw = gp.build_mesh_object(
        "V7_NorthAvenueSidewalks",
        bm_ext_sw,
        ["SLOT_STONE_PLINTH"],
        collection=v7_street_col,
        uv_scale=1.0,
        smooth_shading=True,
        auto_sharp_angle_deg=35.0,
    )

    district_col = ensure_collection("07_V7_District")
    terrain_col = ensure_collection("07_V7_TerrainBiome")
    road_corridors = [
        (-110.0, 110.0, -10.2, -2.4),
        (-10.6, -2.8, -110.0, 110.0),
    ]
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
    filtered_parcel_rects: list[tuple[float, float, float, float]] = []
    for p, prect in zip(grid["plots"], grid["parcel_rects"], strict=True):
        if not (
            prect[1] <= west_opp_pad[0]
            or west_opp_pad[1] <= prect[0]
            or prect[3] <= west_opp_pad[2]
            or west_opp_pad[3] <= prect[2]
        ):
            continue
        plots.append(p)
        filtered_parcel_rects.append(prect)

    district_res = modular_arch_kit.build_instanced_building_district(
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

    terrain_obj = terrain_biome.build_heightfield_terrain_mesh(
        "V7_HillsTerrain",
        extent_m=150.0,
        subdivisions=128,
        height_fn=v7_height_fn,
        z_offset=-0.03,
        material_slot="SLOT_BIOME_TERRAIN",
        collection=terrain_col,
    )
    terminus_plan = terrain_biome.plan_hillside_road_terminus(
        road_center_x=-6.7,
        terminus_y=44.5,
        road_width_m=7.8,
        wall_span_x=32.0,
        stair_width_m=3.2,
        stair_steps=18,
    )
    terminus_res = terrain_biome.build_hillside_road_terminus(
        "V10_NorthHillTerminus",
        terminus_plan,
        height_fn=v7_height_fn,
        collection=terrain_col,
    )

    veg_pad = 2.2
    all_bld_exclude_rects: list[tuple[float, float, float, float]] = [
        (r[0] - veg_pad, r[1] + veg_pad, r[2] - veg_pad, r[3] + veg_pad)
        for r in filtered_parcel_rects
    ] + [
        (-5.4, 13.0, -5.2, 11.2),
        (-19.5, -10.0, -4.0, 7.0),
        (-48.0, 48.0, -12.6, 0.0),
        (-13.0, -0.4, -48.0, 46.0),
        (-10.8, -2.6, 43.0, 54.5),
    ]

    layered_hill_pts = terrain_biome.plan_layered_hillside_biome(
        (-105.0, 105.0, -60.0, 115.0),
        height_fn=v7_height_fn,
        exclude_rects=[(-35.5, 35.5, -35.5, 35.5), *all_bld_exclude_rects],
        town_radius_m=35.5,
        hill_start_radius_m=47.0,
        fringe_count=160,
        mid_slope_count=360,
        ridge_count=260,
        max_slope_deg=68.0,
        min_spacing_m=2.0,
        seed=108,
    )
    urban_courtyard_pts = terrain_biome.generate_biome_scatter_points(
        (-32.0, 32.0, -30.0, 32.0),
        height_fn=lambda _x, _y: 0.145,
        exclude_rects=all_bld_exclude_rects,
        count=36,
        min_spacing_m=3.0,
        min_altitude_m=0.0,
        max_slope_deg=15.0,
        seed=309,
    )
    stair_flank_veil_pts = terrain_biome.generate_biome_scatter_points(
        (-24.0, 12.0, 47.0, 72.0),
        height_fn=v7_height_fn,
        exclude_rects=[(-10.8, -2.6, 43.0, 54.5)],
        count=55,
        min_spacing_m=2.0,
        min_altitude_m=0.0,
        max_slope_deg=68.0,
        seed=512,
    )
    biome_veg_res = terrain_biome.build_instanced_biome_vegetation(
        "V8_HillsForest",
        layered_hill_pts + list(urban_courtyard_pts) + list(stair_flank_veil_pts),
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
    street_clear_zones = [
        (-12.0, -1.5, -11.5, -1.0),
        (-4.2, 4.0, -3.8, 3.2),
        (-9.5, -3.8, -26.0, -18.0),
    ]
    street_plan = street_dressing.plan_street_furniture_along_curbs(
        extended_curbs,
        lamp_spacing_m=12.0,
        tree_spacing_m=11.0,
        prop_spacing_m=9.5,
        min_clearance_m=1.4,
        clear_zones=street_clear_zones,
        seed=42,
    )
    road_markings = street_dressing.plan_road_markings((-10.2, -2.4), (-10.6, -2.8), extent_m=42.0)
    street_res = street_dressing.populate_street_ecosystem(
        "V7_StreetEco",
        street_plan,
        road_markings=road_markings,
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
    cy_items = street_dressing.plan_courtyard_micro_dressing(
        (-31.0, 31.0, -31.0, 31.0),
        building_rects=filtered_parcel_rects,
        road_corridors=road_corridors,
        wall_segments=grid["courtyard_wall_segments"],
        exclude_rects=[(-5.2, 4.5, -4.5, 4.5), (-18.5, -11.0, -2.5, 5.5)],
        count=34,
        min_spacing_m=2.4,
        seed=314,
    )
    courtyard_res = street_dressing.populate_courtyard_dressing(
        "V10_CourtyardEco",
        cy_items,
        z_ground=0.145,
        collection=v7_street_col,
    )
    # Bind all SLOT_* materials onto shared meshes, terminus, street props & courtyard props
    _bind_all_slot_materials(slot_mats)

    # 7. True Blue-Hour Twilight Lighting + Cool Sky + Warm Streetlamp/Stair Lantern Pools
    lights = lighting_env.setup_four_layer_lighting(manifest, enable_rim_light=True)
    key_obj = bpy.data.objects.get("KeyLight")
    if key_obj is not None and key_obj.data is not None:
        key_obj.data.energy = 0.65
        key_obj.data.color = (1.0, 0.62, 0.44)
        if hasattr(key_obj.data, "angle"):
            key_obj.data.angle = math.radians(5.5)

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
    lamp_pts = sorted(
        street_res["lamp_positions_xyz"],
        key=lambda p: p[0] * p[0] + p[1] * p[1],
    )[:16]
    if not lamp_pts:
        lamp_pts = [(-12.2, 0.2, 4.6), (-12.2, 5.2, 4.6), (10.5, -5.8, 5.2)]
    lighting_env.add_distant_bokeh_practicals(
        lamp_pts,
        color_hex="#FF9B42",
        energy=280.0,
        bulb_radius_m=0.12,
    )
    if terminus_res.get("lantern_positions_xyz"):
        foot_lights = [
            {
                "name": f"TerminusStairLight_{li}",
                "type": "POINT",
                "location_m": (lx, ly - 0.15, lz + 0.15),
                "color_hex": "#FF9D45",
                "energy": 95.0,
                "radius_m": 0.25,
            }
            for li, (lx, ly, lz) in enumerate(terminus_res["lantern_positions_xyz"][:2])
        ]
        lighting_env.add_shadow_pocket_practicals(foot_lights)
        for li in range(len(foot_lights)):
            fl_obj = bpy.data.objects.get(f"TerminusStairLight_{li}")
            if fl_obj is not None:
                fl_obj.visible_glossy = False

    atmo = lighting_env.setup_atmosphere(manifest, bounds_m=(14.0, 14.0, 8.0))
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
    # Prevent WindowWarmSpill area lamp from reflecting as a bright white box on glass!
    win_light = bpy.data.objects.get("WindowWarmSpill")
    if win_light is not None:
        win_light.location = (0.0, 0.08, 1.68)
        win_light.data.energy = 38.0
        win_light.rotation_euler = (math.radians(52.0), 0.0, 0.0)
        win_light.visible_glossy = False
        win_light.visible_transmission = False

    # Soft lantern pool boost + interior warm bounce + cool blue-hour sky rim on tiles & cobble
    lighting_env.add_shadow_pocket_practicals(
        [
            {
                "name": "InteriorTeaAmberFill",
                "type": "POINT",
                "location_m": (0.0, 0.25, 1.48),
                "color_hex": "#FF9A3C",
                "energy": 60.0,
                "radius_m": 0.20,
            },
            {
                "name": "DuskRoofCoolRim",
                "type": "AREA",
                "location_m": (1.8, -2.6, 4.4),
                "color_hex": "#8EB4FF",
                "energy": 95.0,
                "radius_m": 1.6,
            },
            {
                "name": "BenchJarWarmBounce",
                "type": "POINT",
                "location_m": (-1.55, -2.15, 0.88),
                "color_hex": "#FFD6A0",
                "energy": 14.0,
                "radius_m": 0.45,
            },
        ]
    )
    for pname in ("InteriorTeaAmberFill", "DuskRoofCoolRim", "BenchJarWarmBounce"):
        p_obj = bpy.data.objects.get(pname)
        if p_obj is not None:
            p_obj.visible_glossy = False
    rim_fill = bpy.data.objects.get("DuskRoofCoolRim")
    if rim_fill is not None:
        rim_fill.rotation_euler = (math.radians(48.0), 0.0, math.radians(24.0))
    lantern_pt = bpy.data.objects.get("LanternGlow")
    if lantern_pt is not None:
        lantern_pt.data.energy = 140.0

    cam_loc = manifest["camera"]["location_m"]
    cam_tgt = manifest["camera"]["target_m"]
    lighting_env.add_negative_fill_flag(
        "CinemaNegativeFill_Left",
        target_loc=cam_tgt,
        camera_loc=cam_loc,
        side="left",
        distance_m=4.6,
        size_xy_m=(3.0, 2.5),
        visible_glossy=False,
        visible_shadow=False,
    )
    gobo_img = DECAL_DIR / "tree_canopy_gobo.png"
    if gobo_img.is_file():
        lighting_env.add_alpha_gobo_card(
            "TreeCanopyGobo_Sun",
            gobo_img,
            light_location=(5.4, -3.8, 5.4),
            target_location=(0.5, 0.2, 0.8),
            distance_from_light_m=1.6,
            size_m=2.8,
        )

    # Enable subtle DOF focused directly on tea kiosk counter window (`[0.0, -0.4, 1.35]`)
    cam_obj = bpy.data.objects.get("MainCamera") or bpy.context.scene.camera
    if cam_obj is not None:
        cam_obj.data.clip_end = 350.0
        focus_empty = bpy.data.objects.new("CameraFocus_Counter", None)
        focus_empty.location = (0.0, -0.35, 1.35)
        ensure_collection("05_Lights_Cam").objects.link(focus_empty)
        cam_obj.data.dof.use_dof = True
        cam_obj.data.dof.focus_object = focus_empty
        cam_obj.data.dof.aperture_fstop = 5.6

    # 8. Configure Cycles GPU + AgX + lifted filmic twilight exposure (+0.55 EV) + Halation + AOVs
    cycles = lighting_env.configure_cycles_and_compositor(
        samples=samples,
        enable_gpu=True,
        look="AgX - Base Contrast",
        exposure_ev=0.55,
        enable_mist_pass=True,
        mist_start_m=8.0,
        mist_depth_m=75.0,
        mist_tint_hex="#233866",
        mist_strength=0.09,
        enable_halation=True,
        halation_strength=0.12,
        halation_size_px=16.0,
        glare_threshold=1.35,
        glare_strength=0.22,
        film_grain_strength=0.008,
        enable_diagnostic_aovs=True,
    )

    # Keep helper cards invisible across multi-angle cameras
    for h_name in ("CinemaNegativeFill_Left", "TreeCanopyGobo_Sun", "GoboShadowCaster"):
        helper_obj = bpy.data.objects.get(h_name)
        if helper_obj is not None:
            helper_obj.visible_camera = False

    bpy.context.view_layer.update()

    # 9. Automated Gate 4 v7+v8 QA Audits (Collision, Frustum, UV, Grounding, Enclosure, Anti-Box)
    qa_scene = asset_qa.audit_assembled_scene(
        manifest,
        collision_margin_m=0.08,
        min_collision_volume_m3=0.12,
        check_focus_frustum=True,
        check_metric_uv=False,
        ignore_collision_prefixes=(
            "CobbleBase",
            "TwilightBackdrop",
            "StreetCorner_V6",
            "GardenPerimeterWalls_V6",
            "MachiyaHouse_",
            "UtilityPoles_V6",
            "HorizonSkyline_V6",
            "WetFallenLeaves_V6",
            "DistantStreetLamp_",
            "CourtyardTree",
            "KioskCreepingIvy",
            "GardenWallIvy",
            "Decal_",
            "GrassTuft",
            "TeaKiosk_InteriorParallax",
            "TeaKiosk_Noren",
            "Fog",
            "Volume",
            "LanternAtmosphereGlow",
            "AerialPerspectiveHaze",
            "V7_",
            "V8_",
            "V10_",
        ),
    )
    uv_audit = asset_qa.audit_metric_uv_density(
        [
            o
            for o in bpy.data.objects
            if o.type == "MESH"
            and o.name
            in {"CobbleBase_Deck", "TeaKiosk_Shell", "WoodenBench_V4", "GardenPerimeterWalls_V6"}
        ]
    )
    ground_audit = asset_qa.audit_grounding_clearance(
        [
            o
            for o in bpy.data.objects
            if o.name
            in {
                "WoodenBench_V4",
                "HangingLanternPost_V4",
                "PlanterBox_V4",
                "StoryProp_MenuBoard",
                "StoryProp_UmbrellaStand",
                "StoryProp_TeaCrate",
            }
        ],
        [o for o in bpy.data.objects if o.name == "CobbleBase_Deck"],
        max_float_m=0.008,
        max_sink_m=0.020,
    )
    jar_ground_audit = asset_qa.audit_grounding_clearance(
        [o for o in bpy.data.objects if o.name == "ceramic_tea_jar_hero"],
        [o for o in bpy.data.objects if o.name == "StoryProp_TeaCrate"],
        max_float_m=0.008,
        max_sink_m=0.020,
    )

    from mathutils import Vector

    # 6 Devil's-Advocate Cameras: Main, Corridor, 68mm Telephoto, Aerial, Macro & Arch-Craft Closeup
    extra_angles = (
        {
            "filename": "09_v10_cam2_street_corridor.png",
            "location": (-6.7, -23.5, 2.25),
            "target": (-6.7, 22.0, 3.6),
            "lens": 30.0,
            "fstop": 8.0,
            "focus": (-6.7, 8.0, 3.0),
        },
        {
            "filename": "10_v10_cam3_midfar_telephoto.png",
            "location": (-5.0, -4.0, 4.9),
            "target": (-16.2, 16.5, 4.6),
            "lens": 68.0,
            "fstop": 8.0,
            "focus": (-15.5, 13.5, 4.5),
        },
        {
            "filename": "11_v10_cam4_aerial_overview.png",
            "location": (26.0, -34.0, 25.0),
            "target": (-3.5, 2.5, 2.5),
            "lens": 28.0,
            "fstop": 11.0,
            "focus": (-3.0, 2.0, 3.0),
        },
        {
            "filename": "12_v10_cam5_micro_detail.png",
            "location": (-1.05, -2.35, 1.12),
            "target": (-1.58, -1.18, 0.56),
            "lens": 42.0,
            "fstop": 5.0,
            "focus": (-1.62, -1.28, 0.54),
        },
        {
            "filename": "13_v10_cam6_arch_craft_closeup.png",
            "location": (-6.0, -5.2, 3.8),
            "target": (-14.6, 2.6, 4.0),
            "lens": 42.0,
            "fstop": 8.0,
            "focus": (-13.5, 1.8, 3.8),
        },
    )

    # Audit 360-deg horizon enclosure across Main + 4 multi-angle views
    ground_objs = [
        o
        for o in bpy.data.objects
        if o.name
        in {
            "CobbleBase_Deck",
            "StreetCorner_V6_AsphaltRoad",
            "StreetCorner_V6_OuterSidewalks",
            "V7_NorthAvenueApron",
            north_ext_sw.name,
            terrain_obj.name,
        }
    ]
    probe_cams: list[Any] = [cam_obj] if cam_obj is not None else []
    for idx, spec in enumerate(extra_angles):
        p_data = bpy.data.cameras.new(f"EnclosureProbeCam_{idx}")
        p_data.lens = float(spec["lens"])
        p_data.clip_end = 350.0
        p_cam = bpy.data.objects.new(f"EnclosureProbeCam_{idx}", p_data)
        p_loc = Vector(spec["location"])
        p_tgt = Vector(spec["target"])
        p_cam.location = p_loc
        p_cam.rotation_euler = (p_tgt - p_loc).to_track_quat("-Z", "Y").to_euler()
        bpy.context.scene.collection.objects.link(p_cam)
        probe_cams.append(p_cam)
    bpy.context.view_layer.update()
    enclosure_audit = asset_qa.audit_environment_enclosure(
        probe_cams, ground_objs, max_ground_dist_m=120.0
    )
    for p_cam in probe_cams:
        if p_cam.name.startswith("EnclosureProbeCam_"):
            bpy.data.objects.remove(p_cam, do_unlink=True)
    if not enclosure_audit["passed"]:
        raise RuntimeError(f"v8 enclosure QA failed: {enclosure_audit['errors']}")

    # Run v7 4-Rule Anti-Box Large Scene Fidelity QA Gate
    v8_buildings = list(district_res["objects"]) + [
        o
        for o in (
            bpy.data.objects.get("MachiyaHouse_LeftRear_V7"),
            bpy.data.objects.get("MachiyaHouse_RightRear_V7"),
            bpy.data.objects.get("MachiyaHouse_WestOpposite_V7"),
        )
        if o is not None
    ]
    v8_instanced_pool = (
        list(district_res["objects"])
        + list(biome_veg_res["objects"])
        + list(street_res["objects"])
        + list(courtyard_res["objects"])
    )
    v7_fidelity_audit = asset_qa.audit_large_scene_fidelity(
        v8_buildings,
        terrain_height_fn=v7_height_fn,
        all_scene_objects=v8_instanced_pool,
    )
    if not v7_fidelity_audit["passed"]:
        raise RuntimeError(f"v7 anti-box fidelity QA failed: {v7_fidelity_audit['errors']}")

    # Run v8 Road-Continuity, Vegetation-Clearance & District Material Diversity QA Gate
    sidewalk_objs = [
        o
        for o in bpy.data.objects
        if o.name in {"StreetCorner_V6_OuterSidewalks", north_ext_sw.name}
    ]
    v8_urban_audit = asset_qa.audit_v8_urban_integrity(
        v8_buildings,
        biome_veg_res["objects"],
        sidewalk_objs,
        road_corridors,
        tree_clearance_radius_m=1.1,
        min_unique_wall_materials=3,
    )
    if not v8_urban_audit["passed"]:
        raise RuntimeError(f"v8 urban integrity QA failed: {v8_urban_audit['errors']}")

    # Run v9 Architectural Richness & Multi-Room/Signbox Atlas [0, 1] UV QA Gate
    v9_lod0_buildings = [
        o for o, p in zip(district_res["objects"], plots, strict=True) if p.get("lod") == "LOD0"
    ] + [
        o
        for o in (
            bpy.data.objects.get("MachiyaHouse_LeftRear_V7"),
            bpy.data.objects.get("MachiyaHouse_RightRear_V7"),
            bpy.data.objects.get("MachiyaHouse_WestOpposite_V7"),
        )
        if o is not None
    ]
    v9_detail_audit = asset_qa.audit_v9_arch_detail_fidelity(
        v9_lod0_buildings,
        min_lod0_polys=450,
        min_material_slots=9,
        check_window_sign_uvs=True,
    )
    if not v9_detail_audit["passed"]:
        raise RuntimeError(f"v9 arch detail QA failed: {v9_detail_audit['errors']}")

    # Run v10 Hillside Coverage, Wall Clearance, Rig Hygiene & Signboard Anti-Mirror QA Gate
    v10_env_audit = asset_qa.audit_v10_environment_craft(
        biome_veg_res["objects"],
        street_res["objects"],
        grid["courtyard_wall_segments"],
        v9_lod0_buildings,
        min_fringe_count=20,
        min_north_slope_count=35,
        min_wall_clearance_m=0.35,
    )
    if not v10_env_audit["passed"]:
        raise RuntimeError(f"v10 environment craft QA failed: {v10_env_audit['errors']}")

    bpy.ops.wm.save_as_mainfile(filepath=str(master_blend))

    # 10. Render main same-camera v10 Cycles frame, VFX Lookdev calibration & 5 extra angles
    RENDERS_DIR.mkdir(parents=True, exist_ok=True)
    main_render = RENDERS_DIR / "04_final_cycles_v10.png"
    scene = bpy.context.scene
    scene.render.image_settings.file_format = "PNG"
    scene.render.filepath = str(main_render)
    bpy.ops.render.render(write_still=True)

    calib_render: Path | None = None
    if render_calibration:
        rig = lighting_env.create_vfx_lookdev_calibration_rig(
            location_m=(0.25, -1.02, 0.145), sphere_radius_m=0.10
        )
        scene.cycles.samples = max(48, samples // 2)
        calib_render = RENDERS_DIR / "05_vfx_lookdev_calibration_v10.png"
        scene.render.filepath = str(calib_render)
        bpy.ops.render.render(write_still=True)
        for rig_name in (rig.get("chrome_ball"), rig.get("gray_ball"), rig.get("macbeth_board")):
            rig_obj = bpy.data.objects.get(str(rig_name)) if rig_name else None
            if rig_obj is not None:
                bpy.data.objects.remove(rig_obj, do_unlink=True)
        scene.cycles.samples = samples

    angle_renders: list[str] = []
    if cam_obj is not None:
        orig_loc = cam_obj.location.copy()
        orig_rot = cam_obj.rotation_euler.copy()
        orig_lens = float(cam_obj.data.lens)
        orig_fstop = float(cam_obj.data.dof.aperture_fstop)
        focus_obj = cam_obj.data.dof.focus_object
        orig_focus = (
            focus_obj.location.copy() if focus_obj is not None else Vector((0.0, -0.35, 1.35))
        )

        scene.cycles.samples = max(48, min(64, samples))
        for spec in extra_angles:
            loc_v = Vector(spec["location"])
            tgt_v = Vector(spec["target"])
            cam_obj.location = loc_v
            cam_obj.rotation_euler = (tgt_v - loc_v).to_track_quat("-Z", "Y").to_euler()
            cam_obj.data.lens = float(spec["lens"])
            cam_obj.data.dof.aperture_fstop = float(spec["fstop"])
            if focus_obj is not None:
                focus_obj.location = Vector(spec["focus"])
            bpy.context.view_layer.update()

            out_png = RENDERS_DIR / str(spec["filename"])
            scene.render.filepath = str(out_png)
            bpy.ops.render.render(write_still=True)
            angle_renders.append(str(out_png))

        cam_obj.location = orig_loc
        cam_obj.rotation_euler = orig_rot
        cam_obj.data.lens = orig_lens
        cam_obj.data.dof.aperture_fstop = orig_fstop
        if focus_obj is not None:
            focus_obj.location = orig_focus
        scene.cycles.samples = samples

    summary = {
        "assembly": assembly_report,
        "slots_replaced": replaced,
        "lights": lights,
        "atmosphere": atmo,
        "cycles": cycles,
        "qa_scene": qa_scene,
        "qa_metric_uv": uv_audit,
        "qa_grounding": ground_audit,
        "qa_jar_grounding": jar_ground_audit,
        "qa_enclosure": enclosure_audit,
        "qa_v7_fidelity": v7_fidelity_audit,
        "qa_v8_urban": v8_urban_audit,
        "qa_v9_arch_detail": v9_detail_audit,
        "qa_v10_env": v10_env_audit,
        "v8_district": {
            "instances": district_res["instance_count"],
            "unique_meshes": district_res["unique_meshes"],
            "lod0": district_res["lod0_count"],
            "lod1": district_res["lod1_count"],
        },
        "v8_biome_veg": {
            "instances": biome_veg_res["instance_count"],
            "unique_meshes": biome_veg_res["unique_meshes"],
        },
        "v8_street": {
            "instances": street_res["instance_count"],
            "unique_meshes": street_res["unique_meshes"],
        },
        "v10_courtyard": {
            "instances": courtyard_res["instance_count"],
            "unique_meshes": courtyard_res["unique_meshes"],
        },
        "main_render": str(main_render),
        "calibration_render": str(calib_render) if calib_render else None,
        "angle_renders": angle_renders,
    }
    print(json.dumps(summary, indent=2, ensure_ascii=False, default=str))
    return summary


if __name__ == "__main__":
    build_and_render(samples=96, render_calibration=True)
