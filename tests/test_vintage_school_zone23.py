"""Tests for Gate 3 Batch 2 (Zone 2 Corridor & Zone 3 Exterior): 30 scripts, refs & QA."""

from __future__ import annotations

import ast
import json
from pathlib import Path

from PIL import Image

from tools.manifest_tool import load_manifest, validate_manifest

ROOT = Path(__file__).resolve().parents[1]
SCENE_DIR = ROOT / "scenes" / "vintage_old_school"
MANIFEST_PATH = SCENE_DIR / "scene_manifest.json"
ASSETS_DIR = SCENE_DIR / "assets"
RENDERS_DIR = SCENE_DIR / "renders"

TARGET_ZONES = ("zone_02_corridor", "zone_03_exterior_building")

GATE3_ZONE23_RENDERS = [
    "03_gate3_zone2_corridor_clay.png",
    "03_gate3_zone3_exterior_clay.png",
    "03_gate3_zone23_hero_clay_grid.png",
    "03_gate3_zone2_compare.png",
    "03_gate3_zone3_compare.png",
    "03_gate3_zone23_clay_refs_grid.png",
]


def test_zone23_all_58_standalone_build_scripts_parse_and_define_build() -> None:
    assert validate_manifest(MANIFEST_PATH) == []
    manifest = load_manifest(MANIFEST_PATH)
    z23_assets = [a for a in manifest["assets"] if a.get("zone") in TARGET_ZONES]
    # P6c-1: 31 plus the classroom door leaf and transom sash (now in the corridor kit's inner
    # wall) and the corridor kit's new south end wall and outer casement = 35. P6c-2: minus the 3
    # retired exterior ids, plus 26 new facade-kit parts (main 5, wing 10, annex 11) = 58.
    assert len(z23_assets) == 58

    runner = SCENE_DIR / "build_zone23.py"
    assert runner.is_file()
    ast.parse(runner.read_text(encoding="utf-8"), filename=str(runner))

    for asset in z23_assets:
        aid = asset["id"]
        build_py = ASSETS_DIR / aid / "build.py"
        assert build_py.is_file(), f"Missing Zone 2-3 standalone build script: {build_py}"
        tree = ast.parse(build_py.read_text(encoding="utf-8"), filename=str(build_py))
        fn_names = {node.name for node in ast.walk(tree) if isinstance(node, ast.FunctionDef)}
        assert "build" in fn_names, f"`build()` not defined in {build_py}"


def test_zone23_clay_ortho_refs_and_jobs_exist() -> None:
    jobs_path = SCENE_DIR / "refs" / "zone23_clay_jobs.json"
    assert jobs_path.is_file()
    jobs_doc = json.loads(jobs_path.read_text(encoding="utf-8"))
    jobs = jobs_doc.get("jobs", [])
    assert len(jobs) == 8

    for job in jobs:
        out_path = SCENE_DIR / "refs" / job["out"]
        assert out_path.is_file(), f"Missing Zone 2-3 clay reference: {out_path}"
        with Image.open(out_path) as img:
            w, h = img.size
            assert w >= 1024 and h >= 768


def test_zone23_gate3_qa_renders_exist() -> None:
    for filename in GATE3_ZONE23_RENDERS:
        img_path = RENDERS_DIR / filename
        assert img_path.is_file(), f"Missing Gate 3 Zone 2-3 QA render: {img_path}"
        with Image.open(img_path) as img:
            w, h = img.size
            assert w >= 800 and h >= 500
