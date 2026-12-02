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

    mat = bpy.data.materials.new("Mat_LanternWashi_V4")
    nt = ensure_node_tree(mat)
    bsdf = find_node_by_type(nt, "BSDF_PRINCIPLED") or nt.nodes.new("ShaderNodeBsdfPrincipled")
    # Warm 2400K glowing translucent Japanese paper core with soft edge falloff
    for name, val in (
        ("Base Color", hex_to_rgba("#FFE4B8")),
        ("Roughness", 0.62),
        ("Subsurface Weight", 0.35),
        ("Emission Color", hex_to_rgba("#FFA448")),
        ("Emission Strength", 6.5),
    ):
        sock = get_socket(bsdf.inputs, name)
        if sock is not None:
            sock.default_value = val
    return mat


def _build_slot_materials() -> dict[str, Any]:
    from blender_lib import stylized_shader as ss

    mats: dict[str, Any] = {}

    # 1. Weathered timber, plaster, clay roof tile, brick garden wall with Raycast weathering
    for slot, stem, preset, tile_m, coat_w, damp_h in (
        ("SLOT_AGED_CEDAR", "aged_cedar_v4", "bare_wood", 1.1, 0.0, 0.55),
        ("SLOT_WEATHERED_PLASTER", "weathered_plaster_v4", "aged_plaster", 1.5, 0.0, 0.65),
        ("SLOT_ROOF_TILE", "clay_roof_tile_v4", "brick_masonry", 0.9, 0.12, 0.35),
        ("SLOT_BRICK_WALL", "brick_garden_wall_v4", "brick_masonry", 1.4, 0.0, 0.70),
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
            ao_strength=0.35,
            normal_strength=0.88,
        )
        ss.add_directional_weathering_stack(
            m,
            top_dust_strength=0.14,
            rising_damp_strength=0.28,
            rising_damp_height_m=damp_h,
            rain_streaks_strength=0.16,
            edge_wear_strength=0.14,
            macro_grunge_strength=0.18,
            ground_z_m=0.15,
            use_raycast_occlusion=True,
            eave_ray_length_m=3.5,
            contact_moss_strength=0.26,
            contact_ray_length_m=0.18,
        )
        ss.add_detail_normal_and_object_variation(
            m, detail_scale=16.0, detail_bump_strength=0.09, hue_jitter=0.015, value_jitter=0.07
        )
        mats[slot] = m

    # 2. HeightLerp Puddle Cobblestone for wet rain-slicked dusk street
    cob_alb, cob_nrm, cob_rgh = _tex_paths("mossy_cobble_v4")
    cob_bump = TEX_DIR / "mossy_cobble_v4_bump.png"
    mats["SLOT_MOSSY_COBBLE"] = ss.build_height_lerp_puddle_material(
        "Mat_MossyCobblePuddle_V4",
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
    )

    # 3. Signboard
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

    # 4. Interior Mapping Parallax Tea Room Window
    int_path = INTERIOR_DIR / "tea_shop_interior_lit.png"
    mats["SLOT_INTERIOR_WINDOW"] = ss.build_interior_mapping_window_material(
        "Mat_InteriorParallax_V4",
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

    # 6. Woven Linen Noren Curtain (`sheer_fabric`)
    cedar_alb, cedar_nrm, cedar_rgh = _tex_paths("aged_cedar_v4")
    mats["SLOT_NOREN_FABRIC"] = ss.build_sheer_fabric_material(
        "Mat_NorenLinen_V4",
        cedar_alb,
        normal_path=cedar_nrm if cedar_nrm.is_file() else None,
        roughness_path=cedar_rgh if cedar_rgh.is_file() else None,
        uv_scale=(2.2, 2.2),
        translucent_factor=0.38,
        transparent_factor=0.04,
        sheen_weight=0.55,
        tint_hex="#C9A882",
    )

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

    # 8. Wrought Iron & Washi Lantern Core
    mats["SLOT_WROUGHT_IRON"] = _build_solid_pbr_mat(
        "Mat_WroughtIron_V4", "#282A30", metallic=0.88, roughness=0.42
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

    # 3. Enable 8GB-safe adaptive micro-displacement ONLY on near cobble deck
    cobble_deck = bpy.data.objects.get("CobbleBase_Deck")
    if cobble_deck is not None:
        geonodes_craft.apply_safe_adaptive_displacement(
            cobble_deck,
            slot_mats["SLOT_MOSSY_COBBLE"],
            camera_dist_m=5.8,
            dicing_rate=1.8,
            max_subdivisions=5,
            offscreen_dicing_scale=8.0,
        )

    # 4. Grow 3D creeping ivy vine onto tea kiosk right plaster side & front eave edge
    foliage_col = ensure_collection("04_Foliage")
    kiosk_shell = bpy.data.objects.get("TeaKiosk_Shell")
    if kiosk_shell is not None:
        vine_obj = geonodes_craft.build_surface_creeping_vine(
            "KioskCreepingIvy_V4",
            kiosk_shell,
            start_point=(0.98, 0.92, 0.55),
            num_stems=3,
            max_length_m=1.9,
            step_m=0.15,
            seed=77,
            stem_slot="SLOT_AGED_CEDAR",
            leaf_slot="SLOT_FOLIAGE_LEAF",
            collection=foliage_col,
        )
        vine_obj.data.materials[0] = slot_mats["SLOT_AGED_CEDAR"]
        vine_obj.data.materials[1] = slot_mats["SLOT_FOLIAGE_LEAF"]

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

    # 7. Cinema Lighting: 4-layer dusk twilight + practical glow + Negative Fill + Alpha Gobo
    lights = lighting_env.setup_four_layer_lighting(manifest, enable_rim_light=True)
    atmo = lighting_env.setup_atmosphere(manifest, bounds_m=(14.0, 14.0, 8.0))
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

    bpy.context.view_layer.update()

    # 9. Automated Gate 4 v4 QA Audits (Collision, Frustum Focus, Metric UV, Grounding Clearance)
    qa_scene = asset_qa.audit_assembled_scene(
        manifest,
        collision_margin_m=0.08,
        min_collision_volume_m3=0.12,
        check_focus_frustum=True,
        check_metric_uv=False,
        ignore_collision_prefixes=(
            "CobbleBase",
            "TwilightBackdrop",
            "CourtyardTree",
            "KioskCreepingIvy",
            "Decal_",
            "GrassTuft",
            "TeaKiosk_InteriorParallax",
            "TeaKiosk_Noren",
            "Fog",
            "Volume",
        ),
    )
    uv_audit = asset_qa.audit_metric_uv_density(
        [
            o
            for o in bpy.data.objects
            if o.type == "MESH"
            and o.name
            in {"CobbleBase_Deck", "TeaKiosk_Shell", "WoodenBench_V4", "TwilightBackdrop_V4"}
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

    bpy.ops.wm.save_as_mainfile(filepath=str(master_blend))

    # 10. Render main same-camera v4 Cycles frame + optional VFX Lookdev calibration frame
    RENDERS_DIR.mkdir(parents=True, exist_ok=True)
    main_render = RENDERS_DIR / "04_final_cycles_v4.png"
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
        calib_render = RENDERS_DIR / "05_vfx_lookdev_calibration.png"
        scene.render.filepath = str(calib_render)
        bpy.ops.render.render(write_still=True)
        for obj in list(rig.get("objects", [])):
            bpy.data.objects.remove(obj, do_unlink=True)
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
        "main_render": str(main_render),
        "calibration_render": str(calib_render) if calib_render else None,
    }
    print(json.dumps(summary, indent=2, ensure_ascii=False, default=str))
    return summary


if __name__ == "__main__":
    build_and_render(samples=96, render_calibration=True)
