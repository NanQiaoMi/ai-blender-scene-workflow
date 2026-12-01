"""Headless Blender 5.1+ batch builder, Gate 3 Batch 3 clay QA & Cycles GPU smoke test (Zones 4-5).

Builds all 30 standalone Zone 4 (Courtyard/Gate/Playground) & Zone 5 (3D Foliage/Horizon)
`assets/<id>/asset.blend` files, renders 8 hero clay turntables, assembles the COMPLETE
93-asset campus for EEVEE clay QA (`Cam_05_CourtyardOrbit`, `Cam_04_ExteriorFacadeWide`,
`Cam_02_WindowToCourtyard`), and runs a Cycles OPTIX GPU smoke render to validate VRAM & stability.

Usage:
    blender --background --factory-startup --python-exit-code 1 \
        --python scenes/vintage_old_school/build_zone45.py
"""

from __future__ import annotations

import importlib
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import bpy  # noqa: E402

from blender_lib._compat import (  # noqa: E402
    ensure_collection,
    ensure_node_tree,
    find_node_by_type,
    get_socket,
    set_render_engine,
)
from blender_lib.clay_turntable import (  # noqa: E402
    create_clay_material,
    render_asset_clay_views,
)
from blender_lib.lighting_env import (  # noqa: E402
    configure_cycles_and_compositor,
    setup_nishita_sky,
)
from blender_lib.scene_assembler import (  # noqa: E402
    _load_instance_template_collection,
    plan_assembly,
    plan_instances,
    setup_all_cameras,
)
from scenes.vintage_old_school.assets._geo_utils import reset_empty_scene  # noqa: E402

SCENE_DIR = Path(__file__).resolve().parent
MANIFEST_PATH = SCENE_DIR / "scene_manifest.json"
RENDERS_DIR = SCENE_DIR / "renders"

TARGET_ZONES = ("zone_04_courtyard", "zone_05_foliage_context")

HERO_QA_ASSETS = [
    "site_main_iron_gate",
    "yard_flagpole_and_flag",
    "yard_vintage_bicycle",
    "yard_basketball_hoop",
    "yard_notice_kiosk",
    "yard_wooden_bench",
    "yard_pingpong_table_concrete",
    "tree_sycamore_hero_a",
]


def _build_zone45_assets(manifest: dict) -> list[str]:
    z45_ids = [a["id"] for a in manifest["assets"] if a.get("zone") in TARGET_ZONES]
    for aid in z45_ids:
        mod_name = f"scenes.vintage_old_school.assets.{aid}.build"
        mod = importlib.import_module(mod_name)
        reset_empty_scene()
        mod.build()
        out_blend = SCENE_DIR / "assets" / aid / "asset.blend"
        out_blend.parent.mkdir(parents=True, exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=str(out_blend), copy=True)

        if aid in HERO_QA_ASSETS:
            clay_dir = SCENE_DIR / "assets" / aid / "clay_renders"
            mesh_objs = [o for o in bpy.data.objects if o.type == "MESH"]
            render_asset_clay_views(
                mesh_objs,
                clay_dir,
                views=("three_quarter",),
                resolution=(512, 512),
                create_contact_grid=False,
            )
    return z45_ids


def _assemble_full_93_campus(manifest: dict) -> tuple[int, dict]:
    """Import all 93 standalone assets + 20 v2 instances into a single master campus scene."""
    reset_empty_scene()
    RENDERS_DIR.mkdir(parents=True, exist_ok=True)

    items = plan_assembly(MANIFEST_PATH)
    inst_plan = plan_instances(MANIFEST_PATH)

    loaded_count = 0
    for item in items:
        blend_path: Path = item["blend_path"]
        if not blend_path.is_file():
            continue
        col = ensure_collection(item["collection"])
        with bpy.data.libraries.load(str(blend_path), link=False) as (data_from, data_to):
            data_to.objects = list(data_from.objects)

        root_empty = bpy.data.objects.new(f"{item['id']}_ROOT", None)
        root_empty.location = item["location_m"]
        root_empty.rotation_euler = item["rotation_rad"]
        root_empty.scale = item["scale"]
        col.objects.link(root_empty)
        for obj in data_to.objects:
            if obj is None:
                continue
            col.objects.link(obj)
            if obj.parent is None:
                obj.parent = root_empty
        loaded_count += 1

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
            col.objects.link(inst_empty)

    cameras = setup_all_cameras(manifest)
    return loaded_count, cameras


def _render_full_campus_clay_and_cycles_smoke(manifest: dict) -> dict[str, object]:
    loaded_count, cameras = _assemble_full_93_campus(manifest)

    # Save assembled 93-asset master blend (gitignored) for Stage 4 Lookdev
    bpy.ops.wm.save_as_mainfile(filepath=str(SCENE_DIR / "scene_master.blend"), copy=True)

    # 1. EEVEE clay QA renders across full 93-asset campus (Cam_05, Cam_04, Cam_02)
    clay_mat = create_clay_material("Gate3_FullCampus_Clay")
    for obj in list(bpy.data.objects):
        if obj.type != "MESH" or obj.data is None:
            continue
        for idx, existing in enumerate(obj.data.materials):
            if existing is not None and "GLASS" in existing.name.upper():
                continue
            obj.data.materials[idx] = clay_mat

    light_col = ensure_collection("05_Lights_Cam")
    world = bpy.data.worlds.new("FullCampus_Clay_World")
    bpy.context.scene.world = world
    nt = ensure_node_tree(world)
    bg = find_node_by_type(nt, "BACKGROUND")
    if bg is not None:
        col_in = get_socket(bg.inputs, "Color")
        str_in = get_socket(bg.inputs, "Strength")
        if col_in is not None:
            col_in.default_value = (0.76, 0.84, 0.94, 1.0)
        if str_in is not None:
            str_in.default_value = 0.38

    sun_data = bpy.data.lights.new("FullCampus_Clay_Sun", type="SUN")
    sun_data.energy = 4.6
    sun_data.color = (1.0, 0.90, 0.75)
    sun_obj = bpy.data.objects.new("FullCampus_Clay_Sun", sun_data)
    sun_obj.rotation_euler = (math.radians(60.0), math.radians(10.0), math.radians(-58.0))
    light_col.objects.link(sun_obj)

    scene = bpy.context.scene
    set_render_engine(scene, "eevee")
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 854
    scene.render.image_settings.file_format = "PNG"

    for cam_id, fname in (
        ("Cam_05_CourtyardOrbit", "04_gate3_zone45_courtyard_clay.png"),
        ("Cam_04_ExteriorFacadeWide", "04_gate3_full_exterior_clay.png"),
        ("Cam_02_WindowToCourtyard", "04_gate3_window_to_trees_clay.png"),
    ):
        scene.camera = cameras[cam_id]
        scene.render.filepath = str(RENDERS_DIR / fname)
        bpy.ops.render.render(write_still=True)

    # 2. Cycles OPTIX GPU smoke test on the full 93-asset campus (verify VRAM + Nishita sky)
    bpy.data.objects.remove(sun_obj, do_unlink=True)
    setup_nishita_sky(
        {"sun_elevation_deg": 18.0, "sun_rotation_deg": 242.0, "strength": 0.9},
        scene=scene,
    )
    gpu_info = configure_cycles_and_compositor(
        scene,
        samples=32,
        enable_gpu=True,
        transparent_max_bounces=24,
    )
    scene.render.resolution_x = 960
    scene.render.resolution_y = 640
    scene.camera = cameras["Cam_01_ClassroomHero"]
    scene.render.filepath = str(RENDERS_DIR / "04_gate3_cycles_gpu_smoke.png")
    bpy.ops.render.render(write_still=True)

    return {"loaded_assets": loaded_count, "gpu": gpu_info}


def main() -> None:
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    z45_ids = _build_zone45_assets(manifest)
    summary = _render_full_campus_clay_and_cycles_smoke(manifest)
    print(f"[OK] Built {len(z45_ids)} Zone 4-5 assets; full campus QA summary: {summary}")


if __name__ == "__main__":
    main()
