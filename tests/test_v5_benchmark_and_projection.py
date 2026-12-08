"""Tests for v5 PR-2: 7-dim review checklist, AI-3D projection bake, v5 benchmark & repo lean."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from PIL import Image

from tools.manifest_tool import load_manifest, validate_manifest
from tools.scene_qa import (
    VISUAL_REVIEW_DIMENSIONS,
    analyze_render_exposure,
    analyze_roi_sharpness,
    build_visual_review_checklist,
)
from tools.scene_qa import main as qa_main

ROOT = Path(__file__).resolve().parent.parent
V4_DIR = ROOT / "scenes" / "demo_cozy_corner_v4"
SHOWCASE_V5_DIR = ROOT / "docs" / "showcase" / "v5"


def test_visual_review_checklist_seven_dimensions_and_cli(tmp_path: Path) -> None:
    assert len(VISUAL_REVIEW_DIMENSIONS) == 7
    dim_ids = [d["id"] for d in VISUAL_REVIEW_DIMENSIONS]
    assert len(set(dim_ids)) == 7

    yy, xx = np.mgrid[0:96, 0:96]
    arr = (((xx // 4 + yy // 4) % 2) * 160 + 45).astype(np.uint8)
    img_path = tmp_path / "sample.png"
    Image.fromarray(np.repeat(arr[:, :, None], 3, axis=2), mode="RGB").save(img_path)

    report = build_visual_review_checklist("demo_cozy_corner_v4", img_path)
    assert report["scene_id"] == "demo_cozy_corner_v4"
    assert len(report["dimensions"]) == 7
    assert report["automated_gates"]["exposure_passed"] is True
    assert report["automated_gates"]["sharpness_passed"] is True

    out_json = tmp_path / "review.json"
    rc = qa_main(["review-template", "demo_cozy_corner_v4", str(img_path), "--out", str(out_json)])
    assert rc == 0
    assert out_json.is_file()
    parsed = json.loads(out_json.read_text(encoding="utf-8"))
    assert len(parsed["dimensions"]) == 7


def test_v5_manifest_slots_and_hero_projection_bake() -> None:
    manifest_path = V4_DIR / "scene_manifest.json"
    assert validate_manifest(manifest_path) == []
    manifest = load_manifest(manifest_path)

    slot_names = {t["slot_name"] for t in manifest["textures"]}
    assert {
        "SLOT_STONE_PLINTH",
        "SLOT_NOREN_CENTER",
        "SLOT_CHALKBOARD_MENU",
        "SLOT_CERAMIC_JAR_HERO",
    }.issubset(slot_names)

    by_id = {a["id"]: a for a in manifest["assets"]}
    assert "ceramic_tea_jar_hero" in by_id
    jar = by_id["ceramic_tea_jar_hero"]
    # P6a: the jar is pure procedural now; the projection bake stays as the reference.
    assert jar["source"] == "bpy_script"
    assert (V4_DIR / "assets" / "ceramic_tea_jar_hero" / "build.py").is_file()
    assert "SLOT_CERAMIC_JAR_HERO" in jar["material_slots"]

    baked_albedo = V4_DIR / "refs" / "assets" / "ceramic_tea_jar_hero" / "projected_albedo.png"
    assert baked_albedo.is_file(), f"Missing projected bake: {baked_albedo}"
    with Image.open(baked_albedo) as im:
        arr = np.asarray(im.convert("RGB"), dtype=np.float32)
    assert float(np.std(arr)) > 15.0, "Projected bake must not be blank or uniform."
    assert float(np.mean(arr)) > 12.0, "Projected bake must not be pitch-black."


def test_v5_compressed_showcase_jpgs_and_gitignore() -> None:
    expected_jpgs = (
        "01_evolution_v1_v4_v5.jpg",
        "02_roi_2x_v4_vs_v5.jpg",
        "03_compare_v1_vs_v5.jpg",
        "04_final_v5.jpg",
        "05_vfx_calib_v5.jpg",
        "06_squint_v5.jpg",
    )
    for name in expected_jpgs:
        jpg_path = SHOWCASE_V5_DIR / name
        assert jpg_path.is_file(), f"Missing v5 showcase JPG: {jpg_path}"
        assert jpg_path.stat().st_size < 1_500_000, f"Showcase JPG bloated: {name}"
        with Image.open(jpg_path) as im:
            assert im.format == "JPEG"
            assert im.width >= 640

    # Local RTX render QA (present locally, gitignored in CI)
    local_v5_png = V4_DIR / "renders" / "04_final_cycles_v5.png"
    if local_v5_png.is_file():
        assert analyze_render_exposure(local_v5_png)["passed"] is True
        assert analyze_roi_sharpness(local_v5_png, min_laplacian_var=18.0)["passed"] is True

    gitignore_text = (ROOT / ".gitignore").read_text(encoding="utf-8")
    assert "scenes/**/source_3d/*.glb" in gitignore_text
    assert "scenes/**/renders/*_v5.png" in gitignore_text
