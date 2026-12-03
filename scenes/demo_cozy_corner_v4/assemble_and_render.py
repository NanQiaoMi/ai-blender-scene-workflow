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
        scene_assembler,
    )
    from blender_lib._compat import ensure_collection

    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    master_blend = SCENE_DIR / "scene_master.blend"
    _reset_scene_in_place()
    bpy.ops.wm.save_as_mainfile(filepath=str(master_blend))

    # 1. Assemble all standalone `asset.blend` modules cleanly
    assembly_report = scene_assembler.assemble_scene(MANIFEST_PATH, clear_existing=True, link=False)

    # 2. Bind v4 physical shaders & HeightLerp puddles & Raycast weathering
    slot_mats = _build_slot_materials()
    replaced = _bind_all_slot_materials(slot_mats)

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

    # 7. Cinema Lighting: 4-layer dusk twilight + procedural cloud sky + distant bokeh + Gobo
    lights = lighting_env.setup_four_layer_lighting(manifest, enable_rim_light=True)
    lighting_env.setup_twilight_cloud_sky(
        horizon_hex="#685878",
        mid_sky_hex="#20335C",
        zenith_hex="#0B1328",
        cloud_hex="#2D3C5C",
        cloud_highlight_hex="#C48366",
        cloud_coverage=0.48,
        cloud_scale=2.8,
        strength=1.18,
    )
    lighting_env.add_distant_bokeh_practicals(
        [(-12.2, 0.2, 4.6), (-12.2, 5.2, 4.6), (10.5, -5.8, 5.2)],
        color_hex="#FF9E44",
        energy=220.0,
        bulb_radius_m=0.14,
    )

    atmo = lighting_env.setup_atmosphere(manifest, bounds_m=(14.0, 14.0, 8.0))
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
        ]
    )
    for pname in ("InteriorTeaAmberFill", "DuskRoofCoolRim"):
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
        mist_start_m=4.2,
        mist_depth_m=22.0,
        mist_tint_hex="#2B4272",
        mist_strength=0.14,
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

    # 9. Automated Gate 4 v6 QA Audits (Collision, Frustum, Metric UV, Grounding & Enclosure)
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

    extra_angles = (
        {
            "filename": "09_v6_angle_left_3q.png",
            "location": (-3.85, -4.45, 1.85),
            "target": (0.15, 0.10, 1.35),
            "lens": 38.0,
            "fstop": 5.6,
            "focus": (0.0, -0.35, 1.35),
        },
        {
            "filename": "10_v6_angle_front_low.png",
            "location": (0.35, -3.95, 0.92),
            "target": (-0.05, 0.20, 1.55),
            "lens": 35.0,
            "fstop": 5.6,
            "focus": (0.0, -0.35, 1.35),
        },
        {
            "filename": "11_v6_angle_hero_closeup.png",
            "location": (-2.28, -2.35, 0.96),
            "target": (-1.52, -1.18, 0.55),
            "lens": 52.0,
            "fstop": 3.2,
            "focus": (-1.62, -1.28, 0.54),
        },
        {
            "filename": "12_v6_angle_high_birdseye.png",
            "location": (4.65, -4.55, 4.35),
            "target": (-0.15, -0.10, 1.10),
            "lens": 36.0,
            "fstop": 8.0,
            "focus": (0.0, 0.10, 1.25),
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
        }
    ]
    probe_cams: list[Any] = [cam_obj] if cam_obj is not None else []
    for idx, spec in enumerate(extra_angles):
        p_data = bpy.data.cameras.new(f"EnclosureProbeCam_{idx}")
        p_data.lens = float(spec["lens"])
        p_cam = bpy.data.objects.new(f"EnclosureProbeCam_{idx}", p_data)
        p_loc = Vector(spec["location"])
        p_tgt = Vector(spec["target"])
        p_cam.location = p_loc
        p_cam.rotation_euler = (p_tgt - p_loc).to_track_quat("-Z", "Y").to_euler()
        bpy.context.scene.collection.objects.link(p_cam)
        probe_cams.append(p_cam)
    bpy.context.view_layer.update()
    enclosure_audit = asset_qa.audit_environment_enclosure(
        probe_cams, ground_objs, max_ground_dist_m=20.0
    )
    for p_cam in probe_cams:
        if p_cam.name.startswith("EnclosureProbeCam_"):
            bpy.data.objects.remove(p_cam, do_unlink=True)
    if not enclosure_audit["passed"]:
        raise RuntimeError(f"v6 enclosure QA failed: {enclosure_audit['errors']}")

    bpy.ops.wm.save_as_mainfile(filepath=str(master_blend))

    # 10. Render main same-camera v6 Cycles frame, VFX Lookdev calibration & 4 extra angles
    RENDERS_DIR.mkdir(parents=True, exist_ok=True)
    main_render = RENDERS_DIR / "04_final_cycles_v6.png"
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
        calib_render = RENDERS_DIR / "05_vfx_lookdev_calibration_v6.png"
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
        "main_render": str(main_render),
        "calibration_render": str(calib_render) if calib_render else None,
        "angle_renders": angle_renders,
    }
    print(json.dumps(summary, indent=2, ensure_ascii=False, default=str))
    return summary


if __name__ == "__main__":
    build_and_render(samples=96, render_calibration=True)
