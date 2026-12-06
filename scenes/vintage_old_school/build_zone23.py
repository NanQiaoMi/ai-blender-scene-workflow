"""Headless Blender 5.1+ batch builder & Gate 3 Batch 2 clay QA runner (Zone 2 & Zone 3).

Builds all 31 standalone Zone 2 (Corridor & Stairwell) and Zone 3 (Exterior Building & Wing)
`assets/<id>/asset.blend` files, renders 11 hero clay turntables, and renders assembled clay
previews for `Cam_03_CorridorTracking` and `Cam_04_ExteriorFacadeWide`.

Usage:
    blender --background --factory-startup --python-exit-code 1 \
        --python scenes/vintage_old_school/build_zone23.py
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

TARGET_ZONES = ("zone_02_corridor", "zone_03_exterior_building")

HERO_QA_ASSETS = [
    "prop_ceramic_wash_trough",
    "prop_trophy_notice_cabinet",
    "prop_vintage_school_bell",
    "arch_staircase_flight",
    "ext_entrance_portico_canopy",
    "ext_pitched_roof_main",
    "ext_wall_lantern_vintage",
    "ext_adjacent_school_wing",
    "ext_entrance_door",
    "ext_window_green_casement",
    "ext_facade_wall_bay_l2",
]


def _build_zone23_assets(manifest: dict) -> list[str]:
    z23_ids = [a["id"] for a in manifest["assets"] if a.get("zone") in TARGET_ZONES]
    for aid in z23_ids:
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
    return z23_ids


def _render_zone23_assembled_clay(manifest: dict) -> None:
    """Assemble Zones 1+2+3 (all built assets so far) and render Cam_03 & Cam_04 clay previews."""
    reset_empty_scene()
    RENDERS_DIR.mkdir(parents=True, exist_ok=True)

    items = plan_assembly(MANIFEST_PATH)
    inst_plan = plan_instances(MANIFEST_PATH)

    # Import every Zone 1, 2, 3 standalone asset whose asset.blend exists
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

    # Uniform AO-enhanced clay material (keep glass translucent for sunlight & interior visibility)
    clay_mat = create_clay_material("Gate3_Zone23_Clay")
    for obj in list(bpy.data.objects):
        if obj.type != "MESH" or obj.data is None:
            continue
        for idx, existing in enumerate(obj.data.materials):
            if existing is not None and "GLASS" in existing.name.upper():
                continue
            obj.data.materials[idx] = clay_mat

    cameras = setup_all_cameras(manifest)
    light_col = ensure_collection("05_Lights_Cam")

    world = bpy.data.worlds.new("Zone23_Clay_World")
    bpy.context.scene.world = world
    nt = ensure_node_tree(world)
    bg = find_node_by_type(nt, "BACKGROUND")
    if bg is not None:
        col_in = get_socket(bg.inputs, "Color")
        str_in = get_socket(bg.inputs, "Strength")
        if col_in is not None:
            col_in.default_value = (0.76, 0.84, 0.94, 1.0)
        if str_in is not None:
            str_in.default_value = 0.35

    sun_data = bpy.data.lights.new("Zone23_Clay_Sun", type="SUN")
    sun_data.energy = 4.8
    sun_data.color = (1.0, 0.90, 0.75)
    sun_obj = bpy.data.objects.new("Zone23_Clay_Sun", sun_data)
    sun_obj.rotation_euler = (math.radians(58.0), math.radians(10.0), math.radians(-52.0))
    light_col.objects.link(sun_obj)

    # Soft corridor fill light so hallway props & terrazzo floor stay readable in clay
    corr_data = bpy.data.lights.new("Zone2_Corridor_Fill", type="AREA")
    corr_data.energy = 85.0
    corr_data.size = 3.2
    corr_obj = bpy.data.objects.new("Zone2_Corridor_Fill", corr_data)
    corr_obj.location = (4.8, 0.5, 3.05)
    light_col.objects.link(corr_obj)

    scene = bpy.context.scene
    set_render_engine(scene, "eevee")
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 854
    scene.render.image_settings.file_format = "PNG"

    scene.camera = cameras["Cam_03_CorridorTracking"]
    scene.render.filepath = str(RENDERS_DIR / "03_gate3_zone2_corridor_clay.png")
    bpy.ops.render.render(write_still=True)

    scene.camera = cameras["Cam_04_ExteriorFacadeWide"]
    scene.render.filepath = str(RENDERS_DIR / "03_gate3_zone3_exterior_clay.png")
    bpy.ops.render.render(write_still=True)


def main() -> None:
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    z23_ids = _build_zone23_assets(manifest)
    _render_zone23_assembled_clay(manifest)
    print(f"[OK] Built {len(z23_ids)} Zone 2-3 assets and rendered Gate 3 Batch 2 clay QA.")


if __name__ == "__main__":
    main()
