"""Tests for Stage 4 Lookdev, PBR texture maps, animation pipeline & Gate 4 final film renders."""

from __future__ import annotations

import ast
import json
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
SCENE_DIR = ROOT / "scenes" / "vintage_old_school"
TEX_DIR = SCENE_DIR / "refs" / "textures"
RENDERS_DIR = SCENE_DIR / "renders"

FINAL_FILM_RENDERS = [
    "05_final_cam01_classroom_golden.png",
    "05_final_cam02_window_courtyard.png",
    "05_final_cam03_corridor_golden.png",
    "05_final_cam04_exterior_facade.png",
    "05_final_cam05_courtyard_orbit.png",
    "05_final_cam06_neighborhood_street.png",
    "05_final_cam01_dusk_mood.png",
    "05_gate4_final_hero_compare.png",
    "05_gate4_final_film_grid.png",
    "05_final_anim_strip.png",
]


def test_stage4_scripts_parse_and_texture_library_complete() -> None:
    for script in (SCENE_DIR / "derive_pbr_maps.py", SCENE_DIR / "lookdev_and_render.py"):
        assert script.is_file(), f"Missing Stage 4 script: {script}"
        ast.parse(script.read_text(encoding="utf-8"), filename=str(script))

    jobs_path = SCENE_DIR / "refs" / "textures_jobs.json"
    assert jobs_path.is_file()
    jobs_doc = json.loads(jobs_path.read_text(encoding="utf-8"))
    jobs = jobs_doc.get("jobs", [])
    assert len(jobs) == 16

    for job in jobs:
        out_path = SCENE_DIR / "refs" / job["out"]
        assert out_path.is_file(), f"Missing generated PBR texture/decal: {out_path}"
        with Image.open(out_path) as img:
            w, h = img.size
            assert w >= 1024 and h >= 768

    # Verify derived Normal / Bump / Roughness PBR maps exist for core surface families
    for stem in (
        "wood_desk_aged",
        "wood_floor_planks",
        "wall_plaster_aged",
        "wall_dado_green",
        "brick_red_weathered",
        "terrazzo_corridor",
        "foliage_sycamore_leaf",
    ):
        for suffix in ("_normal.png", "_bump.png", "_roughness.png"):
            derived = TEX_DIR / f"{stem}{suffix}"
            assert derived.is_file(), f"Missing derived PBR map: {derived}"


def test_gate4_final_film_renders_and_anim_strip_exist() -> None:
    for filename in FINAL_FILM_RENDERS:
        img_path = RENDERS_DIR / filename
        assert img_path.is_file(), f"Missing Gate 4 final render: {img_path}"
        with Image.open(img_path) as img:
            w, h = img.size
            assert w >= 960 and h >= 400
