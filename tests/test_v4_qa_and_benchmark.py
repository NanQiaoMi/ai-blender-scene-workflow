"""Tests for PR-D v4 QA gates, 6-panel ROI zoom sheets, sharpness check, and benchmark sync."""

from __future__ import annotations

import ast
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

from blender_lib import asset_qa
from tools.compare_sheet import create_roi_zoom_sheet
from tools.compare_sheet import main as compare_main
from tools.manifest_tool import load_manifest, validate_manifest
from tools.scene_qa import analyze_render_exposure, analyze_roi_sharpness
from tools.scene_qa import main as qa_main

ROOT = Path(__file__).resolve().parent.parent
V4_DIR = ROOT / "scenes" / "demo_cozy_corner_v4"
V1_DIR = ROOT / "scenes" / "demo_cozy_corner"


def test_asset_qa_v4_frustum_focus_uv_density_and_grounding_math() -> None:
    # 1. Focus inside frustum passes
    assert (
        asset_qa.check_camera_focus_in_frustum(
            (4.2, -5.0, 2.05),
            (0.0, 0.1, 1.25),
            (0.0, -0.35, 1.35),
            lens_mm=40.0,
        )
        == []
    )

    # 2. Focus behind camera fails pre-render DOF check
    behind_errs = asset_qa.check_camera_focus_in_frustum(
        (4.2, -5.0, 2.05),
        (0.0, 0.1, 1.25),
        (6.0, -7.0, 2.5),
        lens_mm=40.0,
    )
    assert any("FOCUS_BEHIND_CAMERA" in e for e in behind_errs)

    # 3. Focus outside view frustum fails pre-render DOF check
    off_errs = asset_qa.check_camera_focus_in_frustum(
        (4.2, -5.0, 2.05),
        (0.0, 0.1, 1.25),
        (4.5, 1.0, 1.25),
        lens_mm=40.0,
    )
    assert any("FOCUS_OUT_OF_FRUSTUM" in e for e in off_errs)

    # 4. Metric UV ratio (`1 UV = 1m` -> 1.0)
    assert asset_qa.compute_metric_texel_density_ratio(4.0, 4.0) == 1.0
    assert asset_qa.compute_metric_texel_density_ratio(16.0, 4.0) == 2.0

    # 5. Grounding clearance classifier
    assert asset_qa.classify_grounding_clearance(0.0) == "GROUNDED"
    assert asset_qa.classify_grounding_clearance(0.025) == "FLOATING"
    assert asset_qa.classify_grounding_clearance(-0.04) == "SUNK"


def test_compare_sheet_roi_zoom_and_cli(tmp_path: Path) -> None:
    left = Image.new("RGB", (320, 180), (40, 50, 70))
    right = Image.new("RGB", (320, 180), (200, 140, 80))
    lp = tmp_path / "left.png"
    rp = tmp_path / "right.png"
    left.save(lp)
    right.save(rp)

    out1 = create_roi_zoom_sheet(lp, rp, tmp_path / "roi.png", zoom_factor=2.0)
    assert out1.is_file()
    with Image.open(out1) as im:
        assert im.width > 400
        assert im.height > 200

    out2 = tmp_path / "roi_cli.png"
    assert (
        compare_main(
            ["roi-zoom", str(lp), str(rp), str(out2), "--zoom", "2.0", "--right-label", "v4"]
        )
        == 0
    )
    assert out2.is_file()


def test_scene_qa_roi_sharpness_and_cli(tmp_path: Path) -> None:
    # Crisp high-frequency checkerboard passes sharpness gate
    yy, xx = np.mgrid[0:128, 0:128]
    sharp_arr = (((xx // 4 + yy // 4) % 2) * 180 + 35).astype(np.uint8)
    sharp_img = Image.fromarray(np.repeat(sharp_arr[:, :, None], 3, axis=2), mode="RGB")
    sharp_path = tmp_path / "sharp.png"
    sharp_img.save(sharp_path)

    res_sharp = analyze_roi_sharpness(sharp_path, min_laplacian_var=18.0)
    assert res_sharp["passed"] is True
    assert res_sharp["laplacian_var"] > 100.0
    assert qa_main(["check-render", str(sharp_path), "--check-sharpness"]) == 0

    # Heavily blurred image triggers OUT_OF_FOCUS_BLURRY_ROI
    blur_img = sharp_img.filter(ImageFilter.GaussianBlur(radius=8.0))
    blur_path = tmp_path / "blur.png"
    blur_img.save(blur_path)
    res_blur = analyze_roi_sharpness(blur_path, min_laplacian_var=18.0)
    assert res_blur["passed"] is False
    assert any("OUT_OF_FOCUS_BLURRY_ROI" in e for e in res_blur["issues"])
    assert qa_main(["check-render", str(blur_path), "--check-sharpness"]) == 1


def test_demo_cozy_corner_v4_manifest_scripts_and_rendered_deliverables() -> None:
    v4_manifest = V4_DIR / "scene_manifest.json"
    v1_manifest = V1_DIR / "scene_manifest.json"
    assert validate_manifest(v4_manifest) == []

    m4 = load_manifest(v4_manifest)
    m1 = load_manifest(v1_manifest)
    assert m4["schema_version"] == "3.0"
    assert m4["cg_profile"] == "game_cg"
    assert m4["camera"]["location_m"] == m1["camera"]["location_m"]
    assert m4["camera"]["target_m"] == m1["camera"]["target_m"]
    assert m4["camera"]["lens_mm"] == m1["camera"]["lens_mm"]
    assert m4["camera"]["resolution"] == m1["camera"]["resolution"]

    # Every Python build/prep/render script under demo_cozy_corner_v4 must parse cleanly
    py_files = sorted(V4_DIR.rglob("*.py"))
    assert len(py_files) >= 10
    for py_path in py_files:
        ast.parse(py_path.read_text(encoding="utf-8"), filename=str(py_path))

    # All 5 benchmark & calibration renders must exist and pass exposure + sharpness QA
    renders_dir = V4_DIR / "renders"
    expected_renders = (
        "04_final_cycles_v4.png",
        "05_vfx_lookdev_calibration.png",
        "06_compare_v1_vs_v4.png",
        "07_roi_2x_compare_v1_vs_v4.png",
        "08_squint_v4.png",
    )
    for fname in expected_renders:
        assert (renders_dir / fname).is_file(), f"Missing render: {fname}"

    main_png = renders_dir / "04_final_cycles_v4.png"
    exp_qa = analyze_render_exposure(main_png)
    sharp_qa = analyze_roi_sharpness(main_png, min_laplacian_var=18.0)
    assert exp_qa["passed"] is True, f"v4 render exposure failed: {exp_qa}"
    assert sharp_qa["passed"] is True, f"v4 render sharpness failed: {sharp_qa}"


def test_v4_docs_and_agents_sync() -> None:
    doc_expectations = {
        "AGENTS.md": ("hero_projection", "geonodes_craft", "roi-zoom", "MODELING_CRAFT_GUIDE.md"),
        "README.md": ("demo_cozy_corner_v4", "06_compare_v1_vs_v4.png", "asset_qa", "scene_qa"),
        "docs/MODELING_CRAFT_GUIDE.md": ("ShaderNodeRaycast", "HeightLerp", "create_vfx_lookdev"),
        "docs/ARCHITECTURE.md": ("hero_projection", "physics_bake", "mesh_3d_adapter"),
        "docs/WORKFLOW_SOP.md": ("--unlimited-cg", "roi-zoom", "--check-sharpness"),
        "docs/DECISIONS.md": ("ADR-010", "ADR-011", "ADR-012", "ADR-013"),
    }
    for rel, tokens in doc_expectations.items():
        text = (ROOT / rel).read_text(encoding="utf-8")
        for tok in tokens:
            assert tok in text, f"{rel} missing v4 token `{tok}`"
