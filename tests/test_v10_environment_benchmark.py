"""Tests for v10 PR-2: layered hillside env integration, v10 showcase JPGs & gitignore."""

from __future__ import annotations

from pathlib import Path

from PIL import Image

from tools.manifest_tool import load_manifest, validate_manifest
from tools.scene_qa import analyze_render_exposure, analyze_roi_sharpness

ROOT = Path(__file__).resolve().parent.parent
V4_DIR = ROOT / "scenes" / "demo_cozy_corner_v4"
SHOWCASE_V10_DIR = ROOT / "docs" / "showcase" / "v10"


def test_v10_manifest_and_assembler_tokens() -> None:
    manifest_path = V4_DIR / "scene_manifest.json"
    assert validate_manifest(manifest_path) == []
    manifest = load_manifest(manifest_path)
    assert manifest["scene_id"] == "demo_cozy_corner_v4"

    asm_src = (V4_DIR / "assemble_and_render.py").read_text(encoding="utf-8")
    for token in (
        "plan_layered_hillside_biome",
        "build_hillside_road_terminus",
        "populate_courtyard_dressing",
        "audit_v10_environment_craft",
    ):
        assert token in asm_src


def test_v10_compressed_showcase_jpgs_and_gitignore() -> None:
    expected_jpgs = (
        "01_compare_corridor_v9_vs_v10.jpg",
        "02_compare_aerial_v9_vs_v10.jpg",
        "03_final_hero_v10.jpg",
        "04_street_corridor_v10.jpg",
        "05_midfar_telephoto_v10.jpg",
        "06_arch_craft_closeup_v10.jpg",
        "07_aerial_overview_v10.jpg",
        "08_micro_detail_v10.jpg",
        "09_vfx_lookdev_calibration_v10.jpg",
        "10_multi_angle_grid_v10.jpg",
    )
    for name in expected_jpgs:
        jpg_path = SHOWCASE_V10_DIR / name
        assert jpg_path.is_file(), f"Missing v10 showcase JPG: {jpg_path}"
        assert jpg_path.stat().st_size < 1_500_000, f"Showcase JPG bloated: {name}"
        with Image.open(jpg_path) as im:
            assert im.format == "JPEG"
            assert im.width >= 640

    # Local RTX renders (present locally after render, gitignored in CI)
    renders_dir = V4_DIR / "renders"
    for fname in (
        "04_final_cycles_v10.png",
        "09_v10_cam2_street_corridor.png",
        "10_v10_cam3_midfar_telephoto.png",
        "11_v10_cam4_aerial_overview.png",
        "12_v10_cam5_micro_detail.png",
        "13_v10_cam6_arch_craft_closeup.png",
    ):
        png_path = renders_dir / fname
        if png_path.is_file():
            assert analyze_render_exposure(png_path)["passed"] is True, fname
            assert analyze_roi_sharpness(png_path, min_laplacian_var=18.0)["passed"] is True, fname

    gitignore_text = (ROOT / ".gitignore").read_text(encoding="utf-8")
    assert "scenes/**/renders/*_v10.png" in gitignore_text
    assert "scenes/**/renders/*_v10_*.png" in gitignore_text
