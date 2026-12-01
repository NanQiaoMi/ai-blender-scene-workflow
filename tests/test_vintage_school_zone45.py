"""Tests for Gate 3 Batch 3 (Zones 4-5 Courtyard & Foliage): 30 scripts, full 93 assets & QA."""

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

TARGET_ZONES = ("zone_04_courtyard", "zone_05_foliage_context")

GATE3_ZONE45_RENDERS = [
    "04_gate3_zone45_courtyard_clay.png",
    "04_gate3_full_exterior_clay.png",
    "04_gate3_window_to_trees_clay.png",
    "04_gate3_zone45_hero_clay_grid.png",
    "04_gate3_zone45_courtyard_compare.png",
    "04_gate3_zone45_clay_refs_grid.png",
    "04_gate3_cycles_gpu_smoke.png",
]


def test_all_93_campus_standalone_build_scripts_exist_and_define_build() -> None:
    assert validate_manifest(MANIFEST_PATH) == []
    manifest = load_manifest(MANIFEST_PATH)
    assert len(manifest["assets"]) >= 93

    z45_assets = [a for a in manifest["assets"] if a.get("zone") in TARGET_ZONES]
    assert len(z45_assets) >= 30

    runner = SCENE_DIR / "build_zone45.py"
    assert runner.is_file()
    ast.parse(runner.read_text(encoding="utf-8"), filename=str(runner))

    # Every single asset across all zones (93/93) now has its standalone build.py!
    for asset in manifest["assets"]:
        aid = asset["id"]
        build_py = ASSETS_DIR / aid / "build.py"
        assert build_py.is_file(), f"Missing standalone build script: {build_py}"
        tree = ast.parse(build_py.read_text(encoding="utf-8"), filename=str(build_py))
        fn_names = {node.name for node in ast.walk(tree) if isinstance(node, ast.FunctionDef)}
        assert "build" in fn_names, f"`build()` not defined in {build_py}"


def test_zone45_clay_ortho_refs_and_jobs_exist() -> None:
    jobs_path = SCENE_DIR / "refs" / "zone45_clay_jobs.json"
    assert jobs_path.is_file()
    jobs_doc = json.loads(jobs_path.read_text(encoding="utf-8"))
    jobs = jobs_doc.get("jobs", [])
    assert len(jobs) == 8

    for job in jobs:
        out_path = SCENE_DIR / "refs" / job["out"]
        assert out_path.is_file(), f"Missing Zone 4-5 clay reference: {out_path}"
        with Image.open(out_path) as img:
            w, h = img.size
            assert w >= 1024 and h >= 768


def test_zone45_gate3_qa_and_cycles_smoke_renders_exist() -> None:
    for filename in GATE3_ZONE45_RENDERS:
        img_path = RENDERS_DIR / filename
        assert img_path.is_file(), f"Missing Gate 3 Zone 4-5 QA render: {img_path}"
        with Image.open(img_path) as img:
            w, h = img.size
            assert w >= 800 and h >= 500
