"""Tests for v8 PR-2: twilight crossroad district rebuild, v8 showcase JPGs & gitignore."""

from __future__ import annotations

from pathlib import Path

from PIL import Image

from tools.manifest_tool import load_manifest, validate_manifest
from tools.scene_qa import analyze_render_exposure, analyze_roi_sharpness

ROOT = Path(__file__).resolve().parent.parent
V4_DIR = ROOT / "scenes" / "demo_cozy_corner_v4"
SHOWCASE_V8_DIR = ROOT / "docs" / "showcase" / "v8"


def test_v8_manifest_backdrop_and_assembler_tokens() -> None:
    manifest_path = V4_DIR / "scene_manifest.json"
    assert validate_manifest(manifest_path) == []
    manifest = load_manifest(manifest_path)
    assert manifest["scene_id"] == "demo_cozy_corner_v4"

    backdrop_src = (V4_DIR / "assets" / "twilight_backdrop_v4" / "build.py").read_text(
        encoding="utf-8"
    )
    assert "modular_arch_kit" in backdrop_src
    assert "MachiyaHouse_LeftRear_V7" in backdrop_src
    assert "slots=None" in backdrop_src

    asm_src = (V4_DIR / "assemble_and_render.py").read_text(encoding="utf-8")
    for token in (
        "plan_parcel_street_grid",
        "SLOT_YAKISUGI_CHARRED",
        "SLOT_LIT_SIGNBOX",
        "audit_v8_urban_integrity",
        "audit_large_scene_fidelity",
    ):
        assert token in asm_src


def test_v8_compressed_showcase_jpgs_and_gitignore() -> None:
    expected_jpgs = (
        "01_evolution_v6_v7_v8.jpg",
        "02_final_hero_v8.jpg",
        "03_street_corridor_v8.jpg",
        "04_midfar_telephoto_v8.jpg",
        "05_aerial_district_hills_v8.jpg",
        "06_multi_angle_devil_grid_v8.jpg",
    )
    for name in expected_jpgs:
        jpg_path = SHOWCASE_V8_DIR / name
        assert jpg_path.is_file(), f"Missing v8 showcase JPG: {jpg_path}"
        assert jpg_path.stat().st_size < 1_500_000, f"Showcase JPG bloated: {name}"
        with Image.open(jpg_path) as im:
            assert im.format == "JPEG"
            assert im.width >= 640

    # Local RTX renders (present locally after render, gitignored in CI)
    renders_dir = V4_DIR / "renders"
    for fname in (
        "04_final_cycles_v8.png",
        "09_v8_cam2_street_corridor.png",
        "10_v8_cam3_midfar_telephoto.png",
        "11_v8_cam4_aerial_overview.png",
        "12_v8_cam5_micro_detail.png",
    ):
        png_path = renders_dir / fname
        if png_path.is_file():
            assert analyze_render_exposure(png_path)["passed"] is True, fname
            assert analyze_roi_sharpness(png_path, min_laplacian_var=18.0)["passed"] is True, fname

    gitignore_text = (ROOT / ".gitignore").read_text(encoding="utf-8")
    assert "scenes/**/renders/*_v8.png" in gitignore_text
    assert "scenes/**/renders/*_v8_*.png" in gitignore_text
