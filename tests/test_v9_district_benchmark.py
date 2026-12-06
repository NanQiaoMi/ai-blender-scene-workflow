"""Tests for v9 PR-2: atlases, refined district craft, v9 showcase JPGs & gitignore."""

from __future__ import annotations

from pathlib import Path

from PIL import Image

from tools.manifest_tool import load_manifest, validate_manifest
from tools.scene_qa import analyze_render_exposure, analyze_roi_sharpness

ROOT = Path(__file__).resolve().parent.parent
V4_DIR = ROOT / "scenes" / "demo_cozy_corner_v4"
SHOWCASE_V9_DIR = ROOT / "docs" / "showcase" / "v9"


def test_v9_atlases_manifest_and_assembler_tokens() -> None:
    manifest_path = V4_DIR / "scene_manifest.json"
    assert validate_manifest(manifest_path) == []
    manifest = load_manifest(manifest_path)
    assert manifest["scene_id"] == "demo_cozy_corner_v4"

    rooms_atlas = V4_DIR / "refs" / "interiors" / "district_rooms_atlas_v9.png"
    signs_atlas = V4_DIR / "refs" / "textures" / "district_signboards_v9.png"
    assert rooms_atlas.is_file()
    assert signs_atlas.is_file()
    with Image.open(rooms_atlas) as rim:
        assert rim.size == (1536, 1024)
    with Image.open(signs_atlas) as sim:
        assert sim.size == (1024, 1024)

    asm_src = (V4_DIR / "assemble_and_render.py").read_text(encoding="utf-8")
    for token in (
        "district_rooms_atlas_v9.png",
        "district_signboards_v9.png",
        "build_atlas_signbox_material",
        "audit_v9_arch_detail_fidelity",
    ):
        assert token in asm_src


def test_v9_compressed_showcase_jpgs_and_gitignore() -> None:
    expected_jpgs = (
        "00_full_evolution_v1_to_v9.jpg",
        "01_evolution_v7_v8_v9.jpg",
        "02_telephoto_compare_v8_vs_v9.jpg",
        "03_final_hero_v9.jpg",
        "04_street_corridor_v9.jpg",
        "05_midfar_telephoto_v9.jpg",
        "06_arch_craft_closeup_v9.jpg",
        "07_multi_angle_grid_v9.jpg",
        "08_aerial_overview_v9.jpg",
        "09_micro_detail_v9.jpg",
        "10_vfx_lookdev_calibration_v9.jpg",
    )
    for name in expected_jpgs:
        jpg_path = SHOWCASE_V9_DIR / name
        assert jpg_path.is_file(), f"Missing v9 showcase JPG: {jpg_path}"
        assert jpg_path.stat().st_size < 1_500_000, f"Showcase JPG bloated: {name}"
        with Image.open(jpg_path) as im:
            assert im.format == "JPEG"
            assert im.width >= 640

    # Local RTX renders (present locally after render, gitignored in CI)
    renders_dir = V4_DIR / "renders"
    for fname in (
        "04_final_cycles_v9.png",
        "09_v9_cam2_street_corridor.png",
        "10_v9_cam3_midfar_telephoto.png",
        "11_v9_cam4_aerial_overview.png",
        "12_v9_cam5_micro_detail.png",
        "13_v9_cam6_arch_craft_closeup.png",
    ):
        png_path = renders_dir / fname
        if png_path.is_file():
            assert analyze_render_exposure(png_path)["passed"] is True, fname
            assert analyze_roi_sharpness(png_path, min_laplacian_var=18.0)["passed"] is True, fname

    gitignore_text = (ROOT / ".gitignore").read_text(encoding="utf-8")
    assert "scenes/**/renders/*_v9.png" in gitignore_text
    assert "scenes/**/renders/*_v9_*.png" in gitignore_text
