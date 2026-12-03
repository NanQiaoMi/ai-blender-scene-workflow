"""Tests for v7 PR-3: multi-block district rebuild, v7 showcase JPGs & gitignore."""

from __future__ import annotations

from pathlib import Path

from PIL import Image

from tools.manifest_tool import load_manifest, validate_manifest
from tools.scene_qa import analyze_render_exposure, analyze_roi_sharpness

ROOT = Path(__file__).resolve().parent.parent
V4_DIR = ROOT / "scenes" / "demo_cozy_corner_v4"
SHOWCASE_V7_DIR = ROOT / "docs" / "showcase" / "v7"


def test_v7_manifest_still_valid_and_backdrop_build_uses_modular_arch_kit() -> None:
    manifest_path = V4_DIR / "scene_manifest.json"
    assert validate_manifest(manifest_path) == []
    manifest = load_manifest(manifest_path)
    assert manifest["scene_id"] == "demo_cozy_corner_v4"

    backdrop_src = (V4_DIR / "assets" / "twilight_backdrop_v4" / "build.py").read_text(
        encoding="utf-8"
    )
    assert "modular_arch_kit" in backdrop_src
    assert "MachiyaHouse_LeftRear_V7" in backdrop_src

    asm_src = (V4_DIR / "assemble_and_render.py").read_text(encoding="utf-8")
    for token in (
        "modular_arch_kit",
        "terrain_biome",
        "street_dressing",
        "audit_large_scene_fidelity",
    ):
        assert token in asm_src


def test_v7_compressed_showcase_jpgs_and_gitignore() -> None:
    expected_jpgs = (
        "01_evolution_v5_v6_v7.jpg",
        "02_final_hero_v7.jpg",
        "03_street_corridor_v7.jpg",
        "04_midfar_telephoto_v7.jpg",
        "05_aerial_district_hills_v7.jpg",
        "06_multi_angle_devil_grid_v7.jpg",
    )
    for name in expected_jpgs:
        jpg_path = SHOWCASE_V7_DIR / name
        assert jpg_path.is_file(), f"Missing v7 showcase JPG: {jpg_path}"
        assert jpg_path.stat().st_size < 1_500_000, f"Showcase JPG bloated: {name}"
        with Image.open(jpg_path) as im:
            assert im.format == "JPEG"
            assert im.width >= 640

    # Local RTX renders (present locally after render, gitignored in CI)
    renders_dir = V4_DIR / "renders"
    for fname in (
        "04_final_cycles_v7.png",
        "09_v7_cam2_street_corridor.png",
        "10_v7_cam3_midfar_telephoto.png",
        "11_v7_cam4_aerial_overview.png",
        "12_v7_cam5_micro_detail.png",
    ):
        png_path = renders_dir / fname
        if png_path.is_file():
            assert analyze_render_exposure(png_path)["passed"] is True, fname
            assert analyze_roi_sharpness(png_path, min_laplacian_var=18.0)["passed"] is True, fname

    gitignore_text = (ROOT / ".gitignore").read_text(encoding="utf-8")
    assert "scenes/**/renders/*_v7.png" in gitignore_text
    assert "scenes/**/renders/*_v7_*.png" in gitignore_text
