"""Tests for Gate 1 Visual Bible, Schema 2.0 manifest, and Gate 2 blockout of vintage_old_school."""

from __future__ import annotations

import json
from pathlib import Path

from PIL import Image

from tools.manifest_tool import load_manifest, validate_manifest

ROOT = Path(__file__).resolve().parents[1]
SCENE_DIR = ROOT / "scenes" / "vintage_old_school"
MANIFEST_PATH = SCENE_DIR / "scene_manifest.json"
REFS_DIR = SCENE_DIR / "refs"
RENDERS_DIR = SCENE_DIR / "renders"

VISUAL_BIBLE_FILES = [
    "01_classroom_golden_hour.png",
    "02_window_to_courtyard.png",
    "03_corridor_stairwell.png",
    "04_exterior_facade_wide.png",
    "05_courtyard_main_gate.png",
    "06_campus_aerial_siteplan.png",
    "07_dusk_color_script.png",
    "08_material_weathering_board.png",
]

GATE2_RENDER_FILES = [
    "00_gate1_visual_bible_grid.png",
    "blockout_cam_01.png",
    "blockout_cam_02.png",
    "blockout_cam_03.png",
    "blockout_cam_04.png",
    "blockout_cam_05.png",
    "01_gate2_5cam_blockout_grid.png",
    "01_gate2_hero_overlay.png",
]


def test_vintage_school_manifest_valid_v2() -> None:
    errors = validate_manifest(MANIFEST_PATH)
    assert errors == [], f"Manifest validation errors: {errors}"

    manifest = load_manifest(MANIFEST_PATH)
    assert manifest["schema_version"] == "2.0"
    assert manifest["scene_id"] == "vintage_old_school"

    arch_grid = manifest["arch_grid"]
    assert arch_grid["bay_width_m"] == 2.4
    assert arch_grid["floor_height_m"] == 3.6
    assert arch_grid["clear_ceiling_m"] == 3.3
    assert arch_grid["wall_thickness_m"] == 0.24
    assert arch_grid["corridor_width_m"] == 2.4

    assert len(manifest["zones"]) == 6
    assert len(manifest["cameras"]) >= 5
    assert len(manifest["assets"]) >= 90
    assert len(manifest["textures"]) >= 25
    assert len(manifest["instances"]) >= 15
    assert len(manifest["scatter_systems"]) >= 2


def test_visual_bible_concepts_and_jobs_exist() -> None:
    jobs_path = REFS_DIR / "visual_bible_jobs.json"
    assert jobs_path.is_file()
    jobs_doc = json.loads(jobs_path.read_text(encoding="utf-8"))
    assert isinstance(jobs_doc, dict)
    assert isinstance(jobs_doc.get("jobs"), list) and len(jobs_doc["jobs"]) == 7

    for filename in VISUAL_BIBLE_FILES:
        img_path = REFS_DIR / filename
        assert img_path.is_file(), f"Missing Visual Bible concept: {img_path}"
        with Image.open(img_path) as img:
            w, h = img.size
            assert w >= 1024 and h >= 768, f"Unexpected resolution for {filename}: {w}x{h}"


def test_gate2_blockout_renders_exist() -> None:
    assert (SCENE_DIR / "run_blockout.py").is_file()
    for filename in GATE2_RENDER_FILES:
        img_path = RENDERS_DIR / filename
        assert img_path.is_file(), f"Missing Gate 1/2 render artifact: {img_path}"
        with Image.open(img_path) as img:
            w, h = img.size
            assert w >= 640 and h >= 400, f"Unexpected resolution for {filename}: {w}x{h}"
