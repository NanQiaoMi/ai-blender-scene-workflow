"""Tests for v6 PR-2: 360-deg street-corner rebuild, v6 showcase JPGs & gitignore."""

from __future__ import annotations

from pathlib import Path

from PIL import Image

from tools.manifest_tool import load_manifest, validate_manifest
from tools.scene_qa import analyze_render_exposure, analyze_roi_sharpness

ROOT = Path(__file__).resolve().parent.parent
V4_DIR = ROOT / "scenes" / "demo_cozy_corner_v4"
SHOWCASE_V6_DIR = ROOT / "docs" / "showcase" / "v6"


def test_v6_manifest_slots_textures_and_backdrop_bounds() -> None:
    manifest_path = V4_DIR / "scene_manifest.json"
    assert validate_manifest(manifest_path) == []
    manifest = load_manifest(manifest_path)

    slot_names = {t["slot_name"] for t in manifest["textures"]}
    assert {"SLOT_WET_ASPHALT", "SLOT_FALLEN_LEAF", "SLOT_ROAD_PAINT"}.issubset(slot_names)

    by_id = {a["id"]: a for a in manifest["assets"]}
    backdrop = by_id["twilight_backdrop_v4"]
    assert backdrop["dimensions_m"] == {"width_x": 64.0, "depth_y": 64.0, "height_z": 12.0}
    assert backdrop["transform"]["location_m"] == [0.0, 0.0, 0.0]
    assert "SLOT_WET_ASPHALT" in backdrop["material_slots"]

    tex_dir = V4_DIR / "refs" / "textures"
    for fname in (
        "wet_asphalt_v6_albedo.png",
        "wet_asphalt_v6_normal.png",
        "fallen_leaves_v6_albedo.png",
        "fallen_leaves_v6_alpha.png",
    ):
        assert (tex_dir / fname).is_file(), f"Missing v6 texture file: {fname}"


def test_v6_compressed_showcase_jpgs_and_gitignore() -> None:
    expected_jpgs = (
        "01_evolution_v4_v5_v6.jpg",
        "02_final_v6.jpg",
        "03_multi_angle_zero_void_v6.jpg",
        "04_roi_2x_v5_vs_v6.jpg",
        "05_vfx_calib_v6.jpg",
        "06_squint_v6.jpg",
    )
    for name in expected_jpgs:
        jpg_path = SHOWCASE_V6_DIR / name
        assert jpg_path.is_file(), f"Missing v6 showcase JPG: {jpg_path}"
        assert jpg_path.stat().st_size < 1_500_000, f"Showcase JPG bloated: {name}"
        with Image.open(jpg_path) as im:
            assert im.format == "JPEG"
            assert im.width >= 640

    # Local RTX render QA (present locally, gitignored in CI)
    local_v6_png = V4_DIR / "renders" / "04_final_cycles_v6.png"
    if local_v6_png.is_file():
        assert analyze_render_exposure(local_v6_png)["passed"] is True
        assert analyze_roi_sharpness(local_v6_png, min_laplacian_var=18.0)["passed"] is True

    gitignore_text = (ROOT / ".gitignore").read_text(encoding="utf-8")
    assert "scenes/**/renders/*_v6.png" in gitignore_text
    assert "scenes/**/renders/*_v6_*.png" in gitignore_text
