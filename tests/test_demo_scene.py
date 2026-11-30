"""Offline verification tests for the `demo_cozy_corner` end-to-end sample scene."""

from __future__ import annotations

import ast
from pathlib import Path

from PIL import Image

from blender_lib.scene_assembler import plan_assembly
from tools.manifest_tool import validate_manifest

ROOT = Path(__file__).resolve().parent.parent
DEMO_DIR = ROOT / "scenes" / "demo_cozy_corner"
MANIFEST_PATH = DEMO_DIR / "scene_manifest.json"
REFS_DIR = DEMO_DIR / "refs"
TEX_DIR = REFS_DIR / "textures"


def test_demo_manifest_is_valid_and_assembly_plan_has_all_assets() -> None:
    assert validate_manifest(MANIFEST_PATH) == []

    plan = plan_assembly(MANIFEST_PATH)
    ids = [item["id"] for item in plan]
    assert ids == [
        "cobble_base",
        "tea_kiosk_main",
        "wooden_bench",
        "hanging_lantern_post",
        "wooden_planter_shrub",
    ]


def test_demo_asset_build_scripts_and_assemble_parse_and_define_contract() -> None:
    asset_ids = (
        "cobble_base",
        "tea_kiosk_main",
        "wooden_bench",
        "hanging_lantern_post",
        "wooden_planter_shrub",
    )
    for aid in asset_ids:
        script_path = DEMO_DIR / "assets" / aid / "build.py"
        assert script_path.is_file()
        tree = ast.parse(script_path.read_text(encoding="utf-8"), filename=str(script_path))

        assigned_names = {
            target.id
            for node in tree.body
            if isinstance(node, ast.Assign)
            for target in node.targets
            if isinstance(target, ast.Name)
        }
        func_names = {node.name for node in tree.body if isinstance(node, ast.FunctionDef)}
        assert "ASSET_ID" in assigned_names
        assert "DIMENSIONS_M" in assigned_names
        assert "build_asset" in func_names
        assert "main" in func_names

    assemble_path = DEMO_DIR / "assemble.py"
    assert assemble_path.is_file()
    assemble_tree = ast.parse(
        assemble_path.read_text(encoding="utf-8"), filename=str(assemble_path)
    )
    assemble_funcs = {node.name for node in assemble_tree.body if isinstance(node, ast.FunctionDef)}
    assert {
        "build_all_assets",
        "apply_demo_materials",
        "run_full_assembly",
        "main",
    } <= assemble_funcs


def test_demo_generated_references_and_derived_texture_maps_exist() -> None:
    expected_images = [
        REFS_DIR / "00_master_concept.png",
        REFS_DIR / "assets" / "tea_kiosk_main" / "clay_ortho.png",
        REFS_DIR / "assets" / "wooden_bench" / "clay_ortho.png",
        REFS_DIR / "assets" / "hanging_lantern_post" / "clay_ortho.png",
        TEX_DIR / "aged_cedar_wood_albedo.png",
        TEX_DIR / "aged_cedar_wood_albedo_seamless.png",
        TEX_DIR / "aged_cedar_wood_bump.png",
        TEX_DIR / "aged_cedar_wood_roughness.png",
        TEX_DIR / "cream_plaster_wall_albedo.png",
        TEX_DIR / "cream_plaster_wall_albedo_seamless.png",
        TEX_DIR / "cream_plaster_wall_bump.png",
        TEX_DIR / "cream_plaster_wall_roughness.png",
        TEX_DIR / "mossy_cobblestone_albedo.png",
        TEX_DIR / "mossy_cobblestone_albedo_seamless.png",
        TEX_DIR / "mossy_cobblestone_bump.png",
        TEX_DIR / "mossy_cobblestone_roughness.png",
        TEX_DIR / "tea_kiosk_signboard_albedo.png",
        TEX_DIR / "tea_kiosk_signboard_bump.png",
        TEX_DIR / "tea_kiosk_signboard_roughness.png",
    ]
    for img_path in expected_images:
        assert img_path.is_file(), f"Missing generated/derived asset: {img_path}"
        with Image.open(img_path) as img:
            assert img.width >= 256 and img.height >= 256
