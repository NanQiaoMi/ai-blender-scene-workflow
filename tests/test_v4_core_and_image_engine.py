"""Offline unit tests for v4 PR-A: bugfixes, luminance Albedo, cross-mask, normal & image engine."""

from __future__ import annotations

import ast
import base64
import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
from PIL import Image

from blender_lib import asset_qa
from tools.batch_image_gen import load_batch_jobs, run_batch_jobs
from tools.image_gen import ImageGenConfig, compute_cache_key, edit_image
from tools.manifest_tool import generate_image_jobs, scaffold_scene, validate_manifest
from tools.texture_maps import (
    DeepBumpOnnxNormalEstimator,
    calibrate_pbr_albedo,
    derive_normal_map,
    generate_cross_seamless_mask,
    get_normal_estimator,
    roll_tile_half,
    unroll_tile_half,
)

TINY_PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
)


def test_luminance_preserving_albedo_keeps_brick_chroma() -> None:
    arr = np.zeros((32, 32, 3), dtype=np.uint8)
    arr[:8, :, :] = (140, 50, 15)  # Saturated red brick (lum ~ 72.9, B=15 must NOT wash to 30!)
    arr[8:16, :, :] = (0, 0, 0)  # Crushed black -> lifts to (30, 30, 30)
    arr[16:24, :, :] = (16, 4, 2)  # Dark tinted red (lum ~ 7.36 -> scaled preserving hue)
    arr[24:, :, :] = (255, 255, 255)  # Blown white -> scaled down to 240
    img = Image.fromarray(arr, mode="RGB")

    cal, stats = calibrate_pbr_albedo(img, min_srgb=30, max_srgb=240, deshadow_strength=0.0)
    cal_arr = np.asarray(cal)

    # Brick pixel preserved untouched with saturated low blue channel
    assert tuple(int(v) for v in cal_arr[2, 2]) == (140, 50, 15)
    # Crushed black raised to 30
    assert tuple(int(v) for v in cal_arr[10, 2]) == (30, 30, 30)
    # Dark red boosted smoothly while keeping R > G > B
    dr, dg, db = (int(v) for v in cal_arr[18, 2])
    assert dr > dg > db
    assert stats["calibrated_lum_min"] >= 29.5
    assert stats["calibrated_lum_max"] <= 240.5
    assert int(np.max(cal_arr[26, 2])) <= 240


def test_cross_seamless_roll_and_mask_roundtrip() -> None:
    rng = np.random.default_rng(7)
    arr = rng.integers(35, 220, size=(33, 47, 3), dtype=np.uint8)
    img = Image.fromarray(arr, mode="RGB")
    restored = unroll_tile_half(roll_tile_half(img))
    assert np.array_equal(np.asarray(restored), arr)

    mask = generate_cross_seamless_mask(64, 64, band_ratio=0.2, feather_px=0)
    assert mask.mode == "RGBA"
    alpha = np.asarray(mask)[..., 3]
    assert int(alpha[32, 32]) == 0  # Editable center cross seam
    assert int(alpha[2, 2]) == 255  # Preserved outer quadrant


def test_normal_estimator_registry_and_deepbump_fallback(tmp_path: Path) -> None:
    yy, xx = np.mgrid[0:32, 0:32]
    bump_mask = (((xx - 16) ** 2 + (yy - 16) ** 2) <= 36).astype(np.uint8) * 200 + 30
    bump_img = Image.fromarray(np.repeat(bump_mask[..., None], 3, axis=-1), mode="RGB")

    n_multi = np.asarray(derive_normal_map(bump_img, estimator="multiscale", blur_radius=1.0))
    assert int(n_multi[16, 10, 0]) < 128
    assert int(n_multi[16, 22, 0]) > 128
    assert int(n_multi[10, 16, 1]) > 128
    assert int(n_multi[22, 16, 1]) < 128

    strict_db = DeepBumpOnnxNormalEstimator(model_path=tmp_path / "missing.onnx", fallback=False)
    with pytest.raises(RuntimeError, match="DeepBump ONNX backend unavailable"):
        strict_db.estimate(bump_img)

    graceful_db = get_normal_estimator(
        "deepbump", model_path=tmp_path / "missing.onnx", fallback=True
    )
    n_fallback = np.asarray(graceful_db.estimate(bump_img, blur_radius=1.0))
    assert np.array_equal(n_fallback, n_multi)


def test_image_gen_cache_key_compat_and_400_fallback(tmp_path: Path) -> None:
    ref = tmp_path / "ref.png"
    mask = tmp_path / "mask.png"
    ref.write_bytes(TINY_PNG)
    mask.write_bytes(TINY_PNG)

    k_base = compute_cache_key(
        mode="edit",
        prompt="Test prompt",
        model="gpt-image-2.6",
        size="1024x1024",
        quality="high",
        ref_images=(ref,),
    )
    k_same = compute_cache_key(
        mode="edit",
        prompt="Test prompt",
        model="gpt-image-2.6",
        size="1024x1024",
        quality="high",
        ref_images=(ref,),
        background=None,
        output_format=None,
        mask_path=None,
        input_fidelity=None,
    )
    assert k_base == k_same

    k_bg = compute_cache_key(
        mode="edit",
        prompt="Test prompt",
        model="gpt-image-2.6",
        size="1024x1024",
        quality="high",
        ref_images=(ref,),
        background="transparent",
        mask_path=mask,
    )
    assert k_bg != k_base

    attempts: list[set[str]] = []

    class _FallbackImages:
        def edit(self, **kwargs):
            attempts.append(set(kwargs.keys()))
            if "input_fidelity" in kwargs:
                raise RuntimeError("Error code: 400 - Unknown parameter: 'input_fidelity'")
            return SimpleNamespace(
                data=[SimpleNamespace(b64_json=base64.b64encode(TINY_PNG).decode())]
            )

    fake_client = SimpleNamespace(images=_FallbackImages())
    cfg = ImageGenConfig(api_key="sk-live-test", model="gpt-image-2.6", max_retries=1)
    out = tmp_path / "decal.png"
    res = edit_image(
        "Decal cutout",
        [ref],
        out,
        background="transparent",
        output_format="png",
        mask_path=mask,
        input_fidelity="high",
        client=fake_client,
        config=cfg,
    )
    assert res.output_path.is_file()
    assert len(attempts) == 2
    assert "input_fidelity" in attempts[0]
    assert "input_fidelity" not in attempts[1]
    assert "background" in attempts[1]
    assert "mask" in attempts[1]


def test_batch_image_gen_v4_fields(tmp_path: Path) -> None:
    ref = tmp_path / "ref.png"
    mask = tmp_path / "mask.png"
    ref.write_bytes(TINY_PNG)
    mask.write_bytes(TINY_PNG)
    jobs_file = tmp_path / "jobs.json"
    jobs_file.write_text(
        json.dumps(
            {
                "defaults": {"quality": "high", "output_format": "png"},
                "jobs": [
                    {
                        "id": "decal_01",
                        "mode": "edit",
                        "refs": ["ref.png"],
                        "mask": "mask.png",
                        "background": "transparent",
                        "input_fidelity": "high",
                        "prompt": "Seamless rain stain decal",
                        "out": "out/decal.png",
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    jobs = load_batch_jobs(jobs_file)
    assert len(jobs) == 1
    assert jobs[0].background == "transparent"
    assert jobs[0].output_format == "png"
    assert jobs[0].mask_path == mask
    assert jobs[0].input_fidelity == "high"

    seen: list[dict] = []

    class _RecorderImages:
        def edit(self, **kwargs):
            seen.append(kwargs)
            return SimpleNamespace(
                data=[SimpleNamespace(b64_json=base64.b64encode(TINY_PNG).decode())]
            )

    summary = run_batch_jobs(
        jobs,
        workers=1,
        client=SimpleNamespace(images=_RecorderImages()),
        config=ImageGenConfig(api_key="sk-live-test", max_retries=1),
    )
    assert summary.generated == 1
    assert seen[0]["background"] == "transparent"
    assert seen[0]["output_format"] == "png"


def test_manifest_tool_v4_templates_and_unlimited_cg(tmp_path: Path) -> None:
    scene_dir = tmp_path / "cg_scene"
    manifest = {
        "schema_version": "3.0",
        "cg_profile": "game_cg",
        "scene_id": "cg_bench",
        "title": "游戏级 CG 样板测试",
        "master_concept": "refs/00_master_concept.png",
        "zones": [{"id": "zone_main", "name": "核心区"}],
        "visual_bible": [
            {
                "id": "01_mat_board",
                "category": "material_board",
                "path": "refs/01_mat_board.png",
                "description": "PBR material swatches",
            }
        ],
        "style": {
            "art_direction": "Next-gen semi-realistic game CG",
            "palette": ["#A84A32", "#3D6B59", "#E6D5BE"],
            "texture_strategy": "handpainted_ai_first",
        },
        "camera": {
            "resolution": [1280, 720],
            "lens_mm": 35.0,
            "location_m": [2.0, -5.0, 1.5],
            "target_m": [0.0, 0.0, 1.2],
        },
        "lighting": {
            "world_mood": "golden hour",
            "key_light": {
                "type": "SUN",
                "color_hex": "#FFD6A0",
                "energy": 3.5,
                "rotation_deg": [65.0, 0.0, 40.0],
            },
            "atmosphere": {"volume_fog_density": 0.004},
        },
        "textures": [
            {
                "id": "red_brick",
                "slot_name": "SLOT_BRICK_RED",
                "mapping": "uv_pbr",
                "real_world_tile_m": 1.2,
                "description": "Weathered red clay brick wall",
            }
        ],
        "assets": [
            {
                "id": "corner_kiosk",
                "name": "街角木亭",
                "zone": "zone_main",
                "layer_ring": "L0_core",
                "shape_scale": "primary",
                "tier": "hero",
                "collection": "01_Architecture",
                "source": "bpy_script",
                "views_required": ["isolated_color", "clay_ortho", "detail_closeup"],
                "subparts": [
                    {"name": "brick_plinth_base", "material_slot": "SLOT_BRICK_RED"},
                    {"name": "timber_roof_frame", "material_slot": "SLOT_BRICK_RED"},
                ],
                "dimensions_m": {"width_x": 2.4, "depth_y": 1.8, "height_z": 2.8},
                "transform": {
                    "location_m": [0.0, 0.0, 0.0],
                    "rotation_deg": [0.0, 0.0, 0.0],
                    "scale": [1.0, 1.0, 1.0],
                },
                "material_slots": ["SLOT_BRICK_RED"],
            }
        ],
    }
    mpath = scene_dir / "scene_manifest.json"
    mpath.parent.mkdir(parents=True, exist_ok=True)
    mpath.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    assert validate_manifest(mpath) == []

    scaffold_scene(mpath)
    build_src = (scene_dir / "assets" / "corner_kiosk" / "build.py").read_text(encoding="utf-8")
    assemble_src = (scene_dir / "assemble.py").read_text(encoding="utf-8")
    ast.parse(build_src)
    ast.parse(assemble_src)
    assert "copy=True" in build_src
    assert "u, v = co.x, co.y" in build_src
    assert "NotImplementedError" not in assemble_src
    assert "scene_assembler.assemble_scene" in assemble_src
    assert "asset_qa.audit_assembled_scene" in assemble_src

    jobs_res = generate_image_jobs(mpath, out_dir=scene_dir / "refs")
    assert any("views/view_front.png" in j["out"] for j in jobs_res["asset_refs_jobs"])
    assert any("views/view_top.png" in j["out"] for j in jobs_res["asset_refs_jobs"])
    assert len(jobs_res["decal_jobs"]) >= 6
    assert all(j["background"] == "transparent" for j in jobs_res["decal_jobs"])
    assert len(jobs_res["interior_jobs"]) == 12
    assert len(jobs_res["trim_jobs"]) == 1
    assert len(jobs_res["shot_paintover_jobs"]) == 1
    assert (scene_dir / "refs" / "decal_jobs.json").is_file()
    assert (scene_dir / "refs" / "interior_jobs.json").is_file()
    assert (scene_dir / "refs" / "trim_jobs.json").is_file()
    assert (scene_dir / "refs" / "shot_paintover_jobs.json").is_file()


def test_asset_qa_inst_lib_collection_name() -> None:
    assert asset_qa.is_inst_lib_collection_name("_InstLib_desk") is True
    assert asset_qa.is_inst_lib_collection_name("02_Hero") is False
