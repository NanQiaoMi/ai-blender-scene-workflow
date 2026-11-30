"""Offline verification tests for `scenes/dreamy_vintage_classroom`."""

from __future__ import annotations

import ast
from pathlib import Path

from PIL import Image

from blender_lib.scene_assembler import plan_assembly
from tools.manifest_tool import validate_manifest

ROOT = Path(__file__).resolve().parent.parent
SCENE_DIR = ROOT / "scenes" / "dreamy_vintage_classroom"
MANIFEST_PATH = SCENE_DIR / "scene_manifest.json"
REFS_DIR = SCENE_DIR / "refs"
TEX_DIR = REFS_DIR / "textures"


def test_classroom_manifest_valid_and_all_assets_planned() -> None:
    assert validate_manifest(MANIFEST_PATH) == []
    plan = plan_assembly(MANIFEST_PATH)
    assert len(plan) == 9
    ids = {item["id"] for item in plan}
    assert {
        "classroom_shell",
        "billowing_curtains",
        "chalkboard_and_clock",
        "teacher_lectern_and_globe",
        "student_desk_chair_set",
        "vintage_bookshelf",
        "ceiling_fan_vintage",
        "pendant_lamp_vintage",
        "window_corner_plant",
    } == ids


def test_classroom_build_scripts_and_assemble_parse_cleanly() -> None:
    for item in plan_assembly(MANIFEST_PATH):
        script = SCENE_DIR / "assets" / item["id"] / "build.py"
        assert script.is_file()
        tree = ast.parse(script.read_text(encoding="utf-8"), filename=str(script))
        funcs = {n.name for n in tree.body if isinstance(n, ast.FunctionDef)}
        assert {"build_asset", "main"} <= funcs

    assemble_py = SCENE_DIR / "assemble.py"
    tree = ast.parse(assemble_py.read_text(encoding="utf-8"), filename=str(assemble_py))
    funcs = {n.name for n in tree.body if isinstance(n, ast.FunctionDef)}
    assert {"build_all_assets", "apply_classroom_materials", "run_full_assembly", "main"} <= funcs


def test_classroom_refs_and_derived_textures_exist() -> None:
    expected = [
        REFS_DIR / "00_master_concept.png",
        REFS_DIR / "assets" / "chalkboard_and_clock" / "clay_ortho.png",
        REFS_DIR / "assets" / "teacher_lectern_and_globe" / "clay_ortho.png",
        REFS_DIR / "assets" / "student_desk_chair_set" / "clay_ortho.png",
        REFS_DIR / "assets" / "ceiling_fan_vintage" / "clay_ortho.png",
        TEX_DIR / "vintage_wood_desk_albedo_seamless.png",
        TEX_DIR / "vintage_wood_desk_bump.png",
        TEX_DIR / "worn_wood_floor_albedo_seamless.png",
        TEX_DIR / "vintage_plaster_wall_albedo_seamless.png",
        TEX_DIR / "sage_dado_wood_albedo_seamless.png",
        TEX_DIR / "chalkboard_surface_albedo.png",
        TEX_DIR / "vintage_wall_clock_face_albedo.png",
        TEX_DIR / "wall_poster_mountain_albedo.png",
    ]
    for path in expected:
        assert path.is_file(), f"Missing classroom reference/texture: {path}"
        with Image.open(path) as img:
            assert img.width >= 256 and img.height >= 256
