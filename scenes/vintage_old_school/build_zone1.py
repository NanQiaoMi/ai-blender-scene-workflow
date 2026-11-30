"""Headless Blender 5.1+ batch builder & Gate 3 clay QA runner for Zone 1 Classroom.

Builds all 33 standalone Zone 1 `assets/<id>/asset.blend` files, renders clay 4-view
turntables for signature hero assets, and renders an assembled Zone 1 Classroom clay preview
from `Cam_01_ClassroomHero` and `Cam_02_WindowToCourtyard`.

Usage:
    blender --background --factory-startup --python-exit-code 1 \
        --python scenes/vintage_old_school/build_zone1.py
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

# 8 signature Zone 1 hero assets to render 3/4 clay QA cards for Gate 3 Batch 1 contact sheet.
HERO_QA_ASSETS = [
    "furn_student_desk_double",
    "furn_student_chair_vintage",
    "furn_teacher_lectern",
    "furn_ceiling_fan_vintage",
    "furn_pendant_enamel_lamp",
    "arch_casement_window_sash",
    "arch_cast_iron_radiator",
    "prop_vintage_globe",
]


def _make_clay_material() -> bpy.types.Material:
    mat = bpy.data.materials.new("Gate3_Clay_Matte")
    nt = ensure_node_tree(mat)
    bsdf = find_node_by_type(nt, "BSDF_PRINCIPLED")
    if bsdf is not None:
        base_in = get_socket(bsdf.inputs, "Base Color")
        rough_in = get_socket(bsdf.inputs, "Roughness")
        if base_in is not None:
            base_in.default_value = (0.64, 0.63, 0.61, 1.0)
        if rough_in is not None:
            rough_in.default_value = 0.80
    return mat


def _build_all_zone1_assets(manifest: dict) -> list[str]:
    z1_ids = [a["id"] for a in manifest["assets"] if a.get("zone") == "zone_01_classroom"]
    for aid in z1_ids:
        mod_name = f"scenes.vintage_old_school.assets.{aid}.build"
        mod = importlib.import_module(mod_name)
        reset_empty_scene()
        mod.build()
        out_blend = SCENE_DIR / "assets" / aid / "asset.blend"
        out_blend.parent.mkdir(parents=True, exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=str(out_blend), copy=True)

        # Render 3/4 clay QA card for selected hero assets (gitignored clay_renders/)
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
    return z1_ids


def _render_zone1_assembled_clay(manifest: dict, z1_ids: set[str]) -> None:
    """Assemble all 33 Zone 1 assets + Zone 1 instances and render clay Cam_01 & Cam_02."""
    reset_empty_scene()
    RENDERS_DIR.mkdir(parents=True, exist_ok=True)

    items = plan_assembly(MANIFEST_PATH)
    inst_plan = plan_instances(MANIFEST_PATH)

    # Import all 33 Zone 1 standalone assets at their manifest transforms
    for item in items:
        if item["id"] not in z1_ids:
            continue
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

    # Spawn Zone 1 instances & override_instances (desk rows, chairs, window bays, fans, lamps)
    for group_key in ("instances", "override_instances"):
        for rec in inst_plan[group_key]:
            if rec["asset_id"] not in z1_ids or not rec["blend_path"].is_file():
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

    # Apply uniform AO-enhanced matte clay material (keeping SLOT_GLASS_CLEAR translucent)
    clay_mat = create_clay_material("Gate3_Clay_Matte")
    for obj in list(bpy.data.objects):
        if obj.type != "MESH" or obj.data is None:
            continue
        for idx, existing in enumerate(obj.data.materials):
            if existing is not None and "GLASS" in existing.name.upper():
                continue
            obj.data.materials[idx] = clay_mat

    # Set up cameras & warm golden-hour raking sun through the left (-X) classroom windows
    cameras = setup_all_cameras(manifest)
    light_col = ensure_collection("05_Lights_Cam")

    world = bpy.data.worlds.new("Zone1_Clay_World")
    bpy.context.scene.world = world
    nt = ensure_node_tree(world)
    bg = find_node_by_type(nt, "BACKGROUND")
    if bg is not None:
        col_in = get_socket(bg.inputs, "Color")
        str_in = get_socket(bg.inputs, "Strength")
        if col_in is not None:
            col_in.default_value = (0.72, 0.80, 0.92, 1.0)
        if str_in is not None:
            str_in.default_value = 0.22

    sun_data = bpy.data.lights.new("Zone1_Clay_Sun", type="SUN")
    sun_data.energy = 5.5
    sun_data.color = (1.0, 0.89, 0.72)
    sun_obj = bpy.data.objects.new("Zone1_Clay_Sun", sun_data)
    # Raking golden-hour sun streaming from -X / -Y through the left windows across the desks
    sun_obj.rotation_euler = (math.radians(66.0), math.radians(12.0), math.radians(-68.0))
    light_col.objects.link(sun_obj)

    fill_data = bpy.data.lights.new("Zone1_Interior_Bounce", type="AREA")
    fill_data.energy = 45.0
    fill_data.size = 4.5
    fill_data.color = (0.94, 0.96, 1.0)
    fill_obj = bpy.data.objects.new("Zone1_Interior_Bounce", fill_data)
    fill_obj.location = (0.5, 0.0, 2.95)
    light_col.objects.link(fill_obj)

    scene = bpy.context.scene
    set_render_engine(scene, "eevee")
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 854
    scene.render.image_settings.file_format = "PNG"

    scene.camera = cameras["Cam_01_ClassroomHero"]
    scene.render.filepath = str(RENDERS_DIR / "02_gate3_zone1_classroom_clay.png")
    bpy.ops.render.render(write_still=True)

    scene.camera = cameras["Cam_02_WindowToCourtyard"]
    scene.render.filepath = str(RENDERS_DIR / "02_gate3_zone1_window_clay.png")
    bpy.ops.render.render(write_still=True)


def main() -> None:
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    z1_ids = _build_all_zone1_assets(manifest)
    _render_zone1_assembled_clay(manifest, set(z1_ids))
    print(f"[OK] Built {len(z1_ids)} Zone 1 assets and rendered Gate 3 classroom clay QA.")


if __name__ == "__main__":
    main()
