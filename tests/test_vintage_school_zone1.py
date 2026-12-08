"""Tests for Gate 3 Batch 1 (Zone 1 Classroom): 34 build scripts, clay refs & QA renders."""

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
REFS_DIR = SCENE_DIR / "refs" / "zone1_clay"
RENDERS_DIR = SCENE_DIR / "renders"

GATE3_ZONE1_RENDERS = [
    "02_gate3_zone1_classroom_clay.png",
    "02_gate3_zone1_window_clay.png",
    "02_gate3_zone1_hero_clay_grid.png",
    "02_gate3_zone1_compare.png",
    "02_gate3_zone1_clay_refs_grid.png",
]


def test_zone1_all_32_standalone_build_scripts_parse_and_define_build() -> None:
    assert validate_manifest(MANIFEST_PATH) == []
    manifest = load_manifest(MANIFEST_PATH)
    z1_assets = [a for a in manifest["assets"] if a.get("zone") == "zone_01_classroom"]
    # P6c-1: 34 minus the retired door frame, minus the door leaf and transom sash that moved to
    # the corridor kit (they sit in its inner wall), plus the room kit's open casement.
    assert len(z1_assets) == 32

    # Shared helper & batch runner must parse cleanly
    for py_path in (ASSETS_DIR / "_geo_utils.py", SCENE_DIR / "build_zone1.py"):
        assert py_path.is_file(), f"Missing script: {py_path}"
        ast.parse(py_path.read_text(encoding="utf-8"), filename=str(py_path))

    for asset in z1_assets:
        aid = asset["id"]
        build_py = ASSETS_DIR / aid / "build.py"
        assert build_py.is_file(), f"Missing Zone 1 standalone build script: {build_py}"
        tree = ast.parse(build_py.read_text(encoding="utf-8"), filename=str(build_py))
        fn_names = {node.name for node in ast.walk(tree) if isinstance(node, ast.FunctionDef)}
        assert "build" in fn_names, f"`build()` not defined in {build_py}"


def test_zone1_clay_ortho_refs_and_jobs_exist() -> None:
    jobs_path = SCENE_DIR / "refs" / "zone1_clay_jobs.json"
    assert jobs_path.is_file()
    jobs_doc = json.loads(jobs_path.read_text(encoding="utf-8"))
    jobs = jobs_doc.get("jobs", [])
    assert len(jobs) == 10

    for job in jobs:
        out_path = SCENE_DIR / "refs" / job["out"]
        assert out_path.is_file(), f"Missing Zone 1 clay reference: {out_path}"
        with Image.open(out_path) as img:
            w, h = img.size
            assert w >= 1024 and h >= 768


def test_zone1_gate3_qa_renders_exist() -> None:
    for filename in GATE3_ZONE1_RENDERS:
        img_path = RENDERS_DIR / filename
        assert img_path.is_file(), f"Missing Gate 3 Zone 1 QA render: {img_path}"
        with Image.open(img_path) as img:
            w, h = img.size
            assert w >= 800 and h >= 500
