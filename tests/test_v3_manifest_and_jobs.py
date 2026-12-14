"""Offline unit tests for PR 1: Craft Guide, Schema 3.0, Prompts, Job Gen, Coverage & Retries."""

from __future__ import annotations

import json
from copy import deepcopy
from pathlib import Path

import pytest
from PIL import Image

from tools.batch_image_gen import load_batch_jobs, resolve_safe_workers
from tools.image_gen import ImageGenConfig, _run_with_retries, load_config
from tools.manifest_tool import (
    check_reference_coverage,
    generate_image_jobs,
    main,
    summarize_manifest,
    validate_manifest,
)

ROOT = Path(__file__).resolve().parent.parent


def _build_v3_manifest() -> dict:
    small_bulk = [
        {
            "id": f"scatter_pebble_{i}",
            "name": f"碎石_{i}",
            "zone": "zone_courtyard",
            "layer_ring": "L1_transition",
            "shape_scale": "tertiary",
            "tier": "small",
            "collection": "03_Props",
            "source": "bpy_script",
            "closeup_visible": False,
            "prop_sheet_group": "ground_debris",
            "views_required": ["prop_sheet"],
            "dimensions_m": {"width_x": 0.08, "depth_y": 0.08, "height_z": 0.04},
            "transform": {
                "location_m": [0.1 * i, 0.0, 0.0],
                "rotation_deg": [0.0, 0.0, 0.0],
                "scale": [1.0, 1.0, 1.0],
            },
            "material_slots": ["SLOT_CONCRETE_AGED"],
        }
        for i in range(1, 8)  # 7 items -> chunks into 6 + 1 sheets
    ]

    return {
        "schema_version": "3.0",
        "scene_id": "v3_craft_test",
        "title": "v3 专业工艺测试场景",
        "master_concept": "refs/00_master_concept.png",
        "world_rings": [
            {"id": "ring_l0", "ring": "L0_core", "name": "核心室内", "sightline_sealed": True},
            {
                "id": "ring_l1",
                "ring": "L1_transition",
                "name": "庭院过渡",
                "sightline_sealed": True,
            },
        ],
        "zones": [
            {"id": "zone_hero", "name": "核心教学区"},
            {"id": "zone_courtyard", "name": "庭院区"},
        ],
        "visual_bible": [
            {
                "id": "01_courtyard_angle",
                "category": "zone_angle",
                "path": "refs/01_courtyard_angle.png",
                "description": "Courtyard looking back at hero facade",
            },
            {
                "id": "02_material_board",
                "category": "material_board",
                "path": "refs/02_material_board.png",
                "description": "2x3 weathered brick, wood, plaster and ceramic swatch board",
            },
        ],
        "vignettes": [
            {
                "id": "vig_lectern_tea",
                "name": "讲台茶具故事组",
                "zone": "zone_hero",
                "ring": "L0_core",
                "anchor_location_m": [0.0, 3.0, 0.0],
                "hero_asset_id": "hero_window_bay",
                "prop_asset_ids": ["prop_enamel_mug"],
                "story_note": "老师批改作业留下的半杯热茶",
            }
        ],
        "style": {
            "art_direction": "Semi-realistic physical 3D animated cinema",
            "palette": ["#A84A32", "#3D6B59", "#E6D5BE"],
            "texture_strategy": "handpainted_ai_first",
        },
        "camera": {
            "resolution": [1280, 720],
            "lens_mm": 35.0,
            "location_m": [2.0, -5.0, 1.5],
            "target_m": [0.0, 1.0, 1.3],
            "exposure_ev": 0.15,
            "lighting_preset": "golden_hour",
            "is_interior": True,
        },
        "lighting": {
            "world_mood": "golden afternoon multiple scattering",
            "sky_type": "multiple_scattering",
            "preset": "golden_hour",
            "nishita_sky": {
                "sun_elevation_deg": 18.0,
                "sun_rotation_deg": 225.0,
                "aerosol_density": 2.0,
                "sun_intensity": 1.0,
                "sun_size_deg": 1.1,
                "strength": 1.0,
            },
            "key_light": {
                "type": "SUN",
                "color_hex": "#FFD6A0",
                "energy": 3.5,
                "rotation_deg": [72.0, 0.0, 225.0],
            },
            "practical_lights": [
                {
                    "name": "ClassroomPendant_L",
                    "type": "SPOT",
                    "location_m": [-1.5, 2.0, 2.4],
                    "color_hex": "#FFA95C",
                    "energy": 120.0,
                    "kelvin": 2700,
                    "spot_size_deg": 110.0,
                    "spot_blend": 0.45,
                    "shadow_pocket": True,
                }
            ],
            "light_portals": [
                {
                    "name": "WestWindowPortal_01",
                    "location_m": [-3.6, 0.0, 1.75],
                    "rotation_deg": [0.0, -90.0, 0.0],
                    "size_xy_m": [1.8, 1.8],
                }
            ],
            "atmosphere": {"volume_fog_density": 0.004},
        },
        "textures": [
            {
                "id": "brick_red",
                "slot_name": "SLOT_BRICK_RED",
                "mapping": "uv_pbr",
                "material_preset": "brick_masonry",
                "real_world_tile_m": 1.2,
                "roughness_range": [0.68, 0.92],
                "bevel_radius_m": 0.015,
                "weathering": {
                    "top_dust_strength": 0.25,
                    "rising_damp_strength": 0.35,
                    "rain_streaks_strength": 0.30,
                },
                "albedo_path": "refs/textures/brick_red_albedo.png",
                "description": "Weathered 1980s red clay brick with lime mortar",
            },
            {
                "id": "concrete_aged",
                "slot_name": "SLOT_CONCRETE_AGED",
                "mapping": "box_seamless",
                "tile_size_m": 1.5,
                "albedo_path": "refs/textures/concrete_aged_albedo.png",
                "description": "Aged poured courtyard concrete",
            },
            {
                "id": "sycamore_sprig",
                "slot_name": "SLOT_FOLIAGE_LEAF",
                "mapping": "alpha_foliage",
                "albedo_path": "refs/textures/sycamore_sprig_albedo.png",
                "description": "Chinese sycamore green-gold leaf twig",
            },
        ],
        "assets": [
            {
                "id": "hero_window_bay",
                "name": "深窗洞砖墙单元",
                "zone": "zone_hero",
                "layer_ring": "L0_core",
                "shape_scale": "primary",
                "tier": "hero",
                "collection": "01_Architecture",
                "source": "bpy_script",
                "views_required": ["isolated_color", "clay_turnaround_4view", "subpart_exploded"],
                "detail_regions": ["window_reveal_and_sill", "brass_latch_hinge"],
                "subparts": [
                    {"name": "brick_wall_shell", "material_slot": "SLOT_BRICK_RED"},
                    {"name": "sloped_sill_and_drip", "material_slot": "SLOT_CONCRETE_AGED"},
                ],
                "dimensions_m": {"width_x": 2.4, "depth_y": 0.24, "height_z": 3.6},
                "transform": {
                    "location_m": [0.0, 0.0, 0.0],
                    "rotation_deg": [0.0, 0.0, 0.0],
                    "scale": [1.0, 1.0, 1.0],
                },
                "materials": ["brick_red", "concrete_aged"],
                "material_slots": ["SLOT_BRICK_RED", "SLOT_CONCRETE_AGED"],
                "expected_forward_axis": "-Y",
                "min_poly_count": 48,
            },
            {
                "id": "mid_wooden_bench",
                "name": "庭院木条长椅",
                "zone": "zone_courtyard",
                "layer_ring": "L1_transition",
                "shape_scale": "secondary",
                "tier": "mid",
                "collection": "02_Hero",
                "source": "bpy_script",
                "views_required": ["isolated_color", "clay_ortho"],
                "dimensions_m": {"width_x": 1.6, "depth_y": 0.6, "height_z": 0.85},
                "transform": {
                    "location_m": [1.0, -2.0, 0.0],
                    "rotation_deg": [0.0, 0.0, 0.0],
                    "scale": [1.0, 1.0, 1.0],
                },
                "material_slots": ["SLOT_CONCRETE_AGED"],
            },
            {
                "id": "prop_enamel_mug",
                "name": "复古搪瓷茶缸",
                "zone": "zone_hero",
                "layer_ring": "L0_core",
                "shape_scale": "tertiary",
                "closeup_visible": True,
                "tier": "small",
                "collection": "03_Props",
                "source": "bpy_script",
                "views_required": ["isolated_color", "clay_ortho"],
                "dimensions_m": {"width_x": 0.11, "depth_y": 0.09, "height_z": 0.10},
                "transform": {
                    "location_m": [0.1, 3.0, 1.0],
                    "rotation_deg": [0.0, 0.0, 15.0],
                    "scale": [1.0, 1.0, 1.0],
                },
                "material_slots": ["SLOT_CONCRETE_AGED"],
            },
            *small_bulk,
        ],
    }


def _write_manifest(path: Path, data: dict) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def test_craft_guide_and_v3_prompt_suite_present() -> None:
    craft = (ROOT / "docs" / "MODELING_CRAFT_GUIDE.md").read_text(encoding="utf-8")
    for keyword in (
        "Big–Medium–Small",
        "Window Reveals",
        "Shadow Gaps",
        "WeightedNormal",
        "Leonardo",
        "sRGB",
        "Rising Damp",
        "Light Portals",
        "Light Linking",
        "Squint Test",
        "GHOSTS",
    ):
        assert keyword in craft

    expected_prompts = (
        "00_master_concept.md",
        "00b_visual_bible_pack.md",
        "01_isolate_and_clay_ortho.md",
        "01b_subpart_and_small_prop.md",
        "02_detail_closeup.md",
        "03_handpainted_texture.md",
        "03b_physical_pbr_and_decals.md",
    )
    for name in expected_prompts:
        p = ROOT / "prompts" / name
        assert p.is_file(), f"Missing prompt file: {p}"
        assert len(p.read_text(encoding="utf-8").strip()) > 200


def test_v3_manifest_validation_enforces_subparts_slots_and_views(tmp_path: Path) -> None:
    m = _build_v3_manifest()
    valid_path = _write_manifest(tmp_path / "valid" / "scene_manifest.json", m)
    assert validate_manifest(valid_path) == []

    summary = summarize_manifest(valid_path)
    assert "World Rings**: 2" in summary
    assert "Visual Bible Plates**: 2" in summary
    assert "Storytelling Vignettes**: 1" in summary
    assert "Closeup-Visible Small Props**: 1" in summary
    assert "Articulated Subparts**: 2" in summary

    # Hero with < 2 subparts fails in v3
    bad_sub = deepcopy(m)
    bad_sub["assets"][0]["subparts"] = [{"name": "only_one"}]
    assert any(
        "at least 2 articulated `subparts`" in err
        for err in validate_manifest(
            _write_manifest(tmp_path / "sub" / "scene_manifest.json", bad_sub)
        )
    )

    # Missing material_slots fails in v3
    bad_slots = deepcopy(m)
    del bad_slots["assets"][1]["material_slots"]
    assert any(
        "non-empty `material_slots`" in err
        for err in validate_manifest(
            _write_manifest(tmp_path / "slots" / "scene_manifest.json", bad_slots)
        )
    )

    # closeup_visible small prop missing isolated_color fails in v3
    bad_small = deepcopy(m)
    bad_small["assets"][2]["views_required"] = ["prop_sheet"]
    assert any(
        "closeup_visible small asset" in err
        for err in validate_manifest(
            _write_manifest(tmp_path / "small" / "scene_manifest.json", bad_small)
        )
    )

    # Broken vignette prop ref
    bad_vig = deepcopy(m)
    bad_vig["vignettes"][0]["prop_asset_ids"] = ["nonexistent_cup"]
    assert any(
        "unknown prop asset_id" in err
        for err in validate_manifest(
            _write_manifest(tmp_path / "vig" / "scene_manifest.json", bad_vig)
        )
    )

    # Duplicate slot_name across textures
    bad_dup_slot = deepcopy(m)
    bad_dup_slot["textures"][1]["slot_name"] = "SLOT_BRICK_RED"
    assert any(
        "Duplicate texture slot_name" in err
        for err in validate_manifest(
            _write_manifest(tmp_path / "dupslot" / "scene_manifest.json", bad_dup_slot)
        )
    )


def test_generate_image_jobs_and_coverage_gates(tmp_path: Path) -> None:
    scene_dir = tmp_path / "test_scene"
    manifest_path = _write_manifest(scene_dir / "scene_manifest.json", _build_v3_manifest())
    refs_dir = scene_dir / "refs"

    # The master concept is the anchor of every pack job; once on disk it is a chosen image.
    refs_dir.mkdir(parents=True)
    Image.new("RGB", (512, 512), (140, 120, 100)).save(refs_dir / "00_master_concept.png")
    plan = generate_image_jobs(manifest_path, out_dir=refs_dir)
    # master exists -> not redrawn; 2 visual bible plates compiled from prompts/00b
    assert [j["id"] for j in plan["visual_bible_jobs"]] == [
        p["id"] for p in _build_v3_manifest()["visual_bible"]
    ]
    # D3 packs (tools/ref_packs.py): hero / mid / closeup_visible small each get a pack
    packed = {j["asset"] for j in plan["asset_pack_jobs"]}
    assert packed == {"hero_window_bay", "mid_wooden_bench", "prop_enamel_mug"}
    hero = [j["kind"] for j in plan["asset_pack_jobs"] if j["asset"] == "hero_window_bay"]
    assert hero[:2] == ["isolated_color", "clay_turnaround"] and "subpart_exploded" in hero
    assert sum(k.startswith("detail_") for k in hero) == 4
    assert all(j["out"].split("/")[-1].count("__t1") == 1 for j in plan["asset_pack_jobs"])
    assert plan["zone_plate_jobs"]
    # 7 bulk small without a pack -> chunked prop sheets (prompts/01b B, max 6 items)
    assert [j["id"] for j in plan["asset_refs_jobs"]] == [
        "prop_sheet__ground_debris_01",
        "prop_sheet__ground_debris_02",
    ]
    assert len(plan["texture_jobs"]) == 3
    for j in plan["visual_bible_jobs"] + plan["asset_refs_jobs"] + plan["texture_jobs"]:
        assert j["variants"] == 2
    for j in plan["asset_pack_jobs"]:
        # mid_wooden_bench is promoted to derived hero tier by screen_budget
        expected_v = (
            2
            if j["asset"] in {"hero_window_bay", "mid_wooden_bench"}
            and j["kind"] in {"isolated_color", "clay_turnaround", "subpart_exploded"}
            else 1
        )
        assert j["variants"] == expected_v
    n_expected = len(plan["expected_outputs"])
    assert n_expected == 1 + 2 + len(plan["pack_rows"]) + 2 + 3

    # Every generated JSON round-trips cleanly through batch_image_gen.load_batch_jobs
    for fname in (
        "visual_bible_jobs.json",
        "asset_refs_jobs.json",
        "texture_jobs.json",
        "zone_plate_jobs.json",
        "asset_pack_jobs.json",
    ):
        jobs = load_batch_jobs(refs_dir / fname)
        assert len(jobs) > 0
        assert all(j.quality == "high" for j in jobs)

    # Coverage initially fails: only the master concept exists
    cov0 = check_reference_coverage(manifest_path, min_resolution=512)
    assert cov0["passed"] is False
    assert cov0["present"] == 1
    assert len(cov0["missing"]) == n_expected - 1
    assert main(["coverage", str(manifest_path)]) == 1

    # Write every other output as a valid 512x512 PNG except one undersized 256x256 PNG
    others = [p for p in plan["expected_outputs"] if p.name != "00_master_concept.png"]
    for idx, out_path in enumerate(others):
        out_path.parent.mkdir(parents=True, exist_ok=True)
        dim = 256 if idx == 0 else 512
        Image.new("RGB", (dim, dim), (140, 120, 100)).save(out_path, format="PNG")

    cov1 = check_reference_coverage(manifest_path, min_resolution=512)
    assert cov1["passed"] is False
    assert cov1["present"] == n_expected - 1
    assert len(cov1["undersized"]) == 1
    assert main(["coverage", str(manifest_path)]) == 1

    # Fix the undersized image -> 100% pass
    Image.new("RGB", (512, 512), (140, 120, 100)).save(others[0], format="PNG")
    assert main(["gen-jobs", str(manifest_path)]) == 0
    # every chosen image is on disk now: nothing left to draw
    again = generate_image_jobs(manifest_path)
    assert not again["asset_pack_jobs"] and not again["texture_jobs"]
    assert main(["coverage", str(manifest_path), "--min-res", "512"]) == 0


def test_image_gen_high_quality_default_and_rate_limit_backoff(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("IMAGE_GEN_IGNORE_DOTENV", "1")
    monkeypatch.delenv("OPENAI_IMAGE_QUALITY", raising=False)
    cfg = load_config()
    assert cfg.default_quality == "high"
    assert ImageGenConfig(api_key="sk-test").default_quality == "high"

    # Rate limit 429/503 uses extended backoff >= 3s * attempt
    sleeps: list[float] = []
    attempts = {"n": 0}

    def _flaky_429() -> str:
        attempts["n"] += 1
        if attempts["n"] < 3:
            raise RuntimeError("HTTP 429 Too Many Requests")
        return "ok"

    assert _run_with_retries(_flaky_429, max_retries=3, sleep_fn=sleeps.append) == "ok"
    assert sleeps == [3.0, 6.0]


def test_batch_resolve_safe_workers() -> None:
    local_cfg = ImageGenConfig(api_key="sk-test", base_url="http://127.0.0.1:18080/v1")
    remote_cfg = ImageGenConfig(api_key="sk-test", base_url="https://api.openai.com/v1")
    assert resolve_safe_workers(None, config=local_cfg) == 1
    assert resolve_safe_workers(None, config=remote_cfg) == 2
    assert resolve_safe_workers(4, config=local_cfg) == 4
    with pytest.raises(ValueError):
        resolve_safe_workers(0, config=local_cfg)
