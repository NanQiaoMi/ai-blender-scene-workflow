"""Offline unit tests for PR 3: 3D QA math, Squint sheets, Exposure/Albedo QA & Doc sync."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from PIL import Image

from blender_lib import asset_qa
from tools.compare_sheet import create_squint_value_sheet
from tools.compare_sheet import main as compare_main
from tools.scene_qa import (
    analyze_render_exposure,
    audit_pbr_albedo_textures,
    run_gate25_audit,
)
from tools.scene_qa import (
    main as qa_main,
)

ROOT = Path(__file__).resolve().parent.parent


def test_asset_qa_pure_math_collision_bbox_and_roof_normals() -> None:
    # AABB overlap: separated or touching -> 0.0; overlapping by 0.5x0.5x0.5 -> >0
    assert (
        asset_qa.aabb_overlap_volume((0, 0, 0), (1, 1, 1), (1, 0, 0), (2, 1, 1), margin=0.02) == 0.0
    )
    vol = asset_qa.aabb_overlap_volume(
        (0, 0, 0), (1, 1, 1), (0.4, 0.4, 0.4), (1.4, 1.4, 1.4), margin=0.05
    )
    assert vol > 0.1

    # BBox check: good bottom-center vs floating & wrong dimension
    good_errs = asset_qa.check_bbox_against_manifest(
        (-0.6, -0.4, 0.0), (0.6, 0.4, 1.0), {"width_x": 1.2, "depth_y": 0.8, "height_z": 1.0}
    )
    assert good_errs == []

    bad_errs = asset_qa.check_bbox_against_manifest(
        (-0.2, -0.4, 0.25), (1.0, 0.4, 0.75), {"width_x": 1.2, "depth_y": 0.8, "height_z": 1.0}
    )
    assert any("ORIGIN_OFF_BOTTOM_CENTER" in e for e in bad_errs)
    assert any("DIMENSION_MISMATCH(height_z)" in e for e in bad_errs)

    # Roof slope normals: good /\ roof vs inverted V-roof
    good_roof = [
        ((-0.44, 0.0, 0.90), (-1.2, 0.0, 3.5)),
        ((0.44, 0.0, 0.90), (1.2, 0.0, 3.5)),
    ]
    assert asset_qa.check_pitched_roof_normals(good_roof, ridge_x=0.0) == []

    bad_v_roof = [
        ((0.44, 0.0, 0.90), (-1.2, 0.0, 3.5)),  # left slope tilting inward!
        ((-0.44, 0.0, 0.90), (1.2, 0.0, 3.5)),  # right slope tilting inward!
    ]
    roof_errs = asset_qa.check_pitched_roof_normals(bad_v_roof, ridge_x=0.0)
    assert any("INVERTED_V_ROOF" in e for e in roof_errs)

    # Area-weighted bevel immunity: large valid slopes ignore tiny inward chamfer faces
    beveled_good_roof = [
        ((-0.44, 0.0, 0.90), (-1.2, 0.0, 3.5), 18.0),
        ((0.44, 0.0, 0.90), (1.2, 0.0, 3.5), 18.0),
        ((0.70, 0.0, 0.70), (-2.4, 0.0, 2.5), 0.02),
    ]
    assert asset_qa.check_pitched_roof_normals(beveled_good_roof, ridge_x=0.0) == []


def test_compare_sheet_squint_value_sheet_and_cli(tmp_path: Path) -> None:
    arr = np.zeros((64, 96, 3), dtype=np.uint8)
    arr[:, :32] = (40, 50, 70)
    arr[:, 32:64] = (140, 120, 95)
    arr[:, 64:] = (225, 200, 160)
    src = tmp_path / "render.png"
    Image.fromarray(arr, mode="RGB").save(src)

    out1 = create_squint_value_sheet(src, tmp_path / "squint.png", blur_radius=4.0)
    assert out1.is_file()
    with Image.open(out1) as im:
        assert im.width == 96 * 3 + 12 * 2
        assert im.height == 64 + 32

    out2 = tmp_path / "squint_cli.png"
    assert compare_main(["squint", str(src), str(out2), "--blur", "5.0"]) == 0
    assert out2.is_file()


def test_scene_qa_render_exposure_and_cli(tmp_path: Path) -> None:
    # 1. Balanced multi-tone render passes
    grad = np.tile(np.linspace(35, 215, 64, dtype=np.uint8)[None, :, None], (64, 1, 3))
    good_png = tmp_path / "good.png"
    Image.fromarray(grad, mode="RGB").save(good_png)
    res_good = analyze_render_exposure(good_png)
    assert res_good["passed"] is True
    assert qa_main(["check-render", str(good_png), "--squint-out", str(tmp_path / "sq.png")]) == 0
    assert (tmp_path / "sq.png").is_file()

    # 2. Pitch-black blocked camera frame fails
    black_png = tmp_path / "black.png"
    Image.new("RGB", (64, 64), (1, 1, 1)).save(black_png)
    res_black = analyze_render_exposure(black_png)
    assert res_black["passed"] is False
    assert any("CRUSHED_BLACKS" in i for i in res_black["issues"])
    assert any("TOO_DARK_OR_BLOCKED_FRAME" in i for i in res_black["issues"])
    assert qa_main(["check-render", str(black_png)]) == 1

    # 3. Overexposed blown frame fails
    white_png = tmp_path / "white.png"
    Image.new("RGB", (64, 64), (255, 255, 255)).save(white_png)
    res_white = analyze_render_exposure(white_png)
    assert res_white["passed"] is False
    assert any("BLOWN_HIGHLIGHTS" in i for i in res_white["issues"])

    # 4. Controlled backlit sun-disc (~6% bright core) fails strict check but passes --backlit
    backlit_arr = grad.copy()
    backlit_arr[:16, :16] = (255, 255, 255)  # 6.25% bright sun disc
    backlit_png = tmp_path / "backlit.png"
    Image.fromarray(backlit_arr, mode="RGB").save(backlit_png)
    assert analyze_render_exposure(backlit_png, allow_backlit_sun=False)["passed"] is False
    assert analyze_render_exposure(backlit_png, allow_backlit_sun=True)["passed"] is True
    assert qa_main(["check-render", str(backlit_png), "--backlit"]) == 0


def test_scene_qa_pbr_albedo_and_gate25(tmp_path: Path) -> None:
    scene_dir = tmp_path / "gate25_scene"
    refs_dir = scene_dir / "refs"
    tex_dir = refs_dir / "textures"
    tex_dir.mkdir(parents=True)

    master = refs_dir / "00_master_concept.png"
    Image.new("RGB", (512, 512), (120, 100, 80)).save(master)

    # White-background leaf cutout (must NOT be flagged by PBR albedo check!)
    leaf_arr = np.full((512, 512, 3), 255, dtype=np.uint8)
    leaf_arr[128:384, 128:384] = (75, 135, 55)
    Image.fromarray(leaf_arr, mode="RGB").save(tex_dir / "leaf_albedo.png")

    # Uncalibrated brick albedo with >10% pure 255 white highlights
    brick_arr = np.full((512, 512, 3), 140, dtype=np.uint8)
    brick_arr[:100, :, :] = 255
    Image.fromarray(brick_arr, mode="RGB").save(tex_dir / "brick_albedo.png")

    manifest = {
        "schema_version": "2.0",
        "scene_id": "gate25_test",
        "title": "Gate 2.5 Test",
        "master_concept": "refs/00_master_concept.png",
        "style": {
            "art_direction": "Stylized physical",
            "palette": ["#A04030", "#406040"],
            "texture_strategy": "handpainted_ai_first",
        },
        "camera": {
            "resolution": [1280, 720],
            "lens_mm": 35.0,
            "location_m": [0.0, -5.0, 1.5],
            "target_m": [0.0, 0.0, 1.0],
        },
        "lighting": {
            "world_mood": "golden",
            "key_light": {
                "type": "SUN",
                "color_hex": "#FFD6A0",
                "energy": 3.0,
                "rotation_deg": [60.0, 0.0, 45.0],
            },
            "atmosphere": {"volume_fog_density": 0.0},
        },
        "textures": [
            {
                "id": "brick",
                "mapping": "uv_pbr",
                "albedo_path": "refs/textures/brick_albedo.png",
                "description": "Brick",
            },
            {
                "id": "leaf",
                "mapping": "alpha_foliage",
                "albedo_path": "refs/textures/leaf_albedo.png",
                "description": "Leaf cutout",
            },
        ],
        "assets": [
            {
                "id": "kiosk",
                "name": "Kiosk",
                "tier": "hero",
                "collection": "01_Architecture",
                "source": "bpy_script",
                "views_required": ["none"],
                "dimensions_m": {"width_x": 2.0, "depth_y": 2.0, "height_z": 2.5},
                "transform": {
                    "location_m": [0.0, 0.0, 0.0],
                    "rotation_deg": [0.0, 0.0, 0.0],
                    "scale": [1.0, 1.0, 1.0],
                },
            }
        ],
    }
    mpath = scene_dir / "scene_manifest.json"
    mpath.write_text(json.dumps(manifest), encoding="utf-8")

    # Fails because brick_albedo has blown white pixels
    alb_fail = audit_pbr_albedo_textures(mpath)
    assert alb_fail["passed"] is False
    assert alb_fail["checked"] == 1
    assert any("brick" in v for v in alb_fail["violations"])
    assert qa_main(["gate25", str(mpath)]) == 1

    # D3: the hero kiosk needs its zone plates + reference pack before coverage can pass
    from tools.manifest_tool import generate_image_jobs

    for out in generate_image_jobs(mpath)["expected_outputs"]:
        if not out.is_file():
            out.parent.mkdir(parents=True, exist_ok=True)
            Image.new("RGB", (512, 512), (120, 100, 80)).save(out)

    # Calibrated sidecar file fixes violation -> Gate 2.5 passes!
    Image.new("RGB", (512, 512), (140, 75, 55)).save(tex_dir / "brick_albedo_calibrated.png")
    g25_pass = run_gate25_audit(mpath, min_resolution=512)
    assert g25_pass["passed"] is True
    assert qa_main(["check-albedo", str(mpath)]) == 0
    assert qa_main(["gate25", str(mpath)]) == 0


def test_v3_docs_and_agents_sync() -> None:
    for rel in (
        "AGENTS.md",
        "README.md",
        "docs/ARCHITECTURE.md",
        "docs/WORKFLOW_SOP.md",
        "docs/DECISIONS.md",
    ):
        text = (ROOT / rel).read_text(encoding="utf-8")
        assert "MODELING_CRAFT_GUIDE.md" in text, f"{rel} missing MODELING_CRAFT_GUIDE.md"
        assert "asset_qa" in text, f"{rel} missing asset_qa reference"
        assert "scene_qa" in text, f"{rel} missing scene_qa reference"
