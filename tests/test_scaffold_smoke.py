"""Smoke tests for repository scaffold, manifest schema, prompt library, and env template."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SCHEMA_PATH = ROOT / "schemas" / "scene_manifest.schema.json"
PROMPTS_DIR = ROOT / "prompts"
ENV_EXAMPLE_PATH = ROOT / ".env.example"


def _sample_manifest() -> dict:
    return {
        "schema_version": "1.0",
        "scene_id": "demo_cozy_corner",
        "title": "暮色暖光街角小茶亭",
        "master_concept": "refs/00_master_concept.png",
        "style": {
            "art_direction": "Ghibli-inspired stylized hand-painted 3D",
            "palette": ["#2C3E50", "#F39C12", "#D9C3A3", "#4F6D4F"],
            "texture_strategy": "handpainted_ai_first",
            "time_of_day": "twilight",
            "weather": "calm clear",
        },
        "camera": {
            "resolution": [1280, 720],
            "lens_mm": 40.0,
            "location_m": [4.5, -5.2, 2.1],
            "target_m": [0.0, 0.0, 1.2],
            "dof_fstop": 4.0,
        },
        "lighting": {
            "world_mood": "cool twilight blue ambient sky",
            "world_color_hex": "#2B3F6B",
            "world_strength": 0.6,
            "key_light": {
                "type": "SUN",
                "color_hex": "#FFB870",
                "energy": 2.5,
                "rotation_deg": [55.0, 0.0, 35.0],
                "softness_deg_or_size": 3.5,
            },
            "practical_lights": [
                {
                    "name": "LanternGlow",
                    "type": "POINT",
                    "location_m": [0.6, -1.1, 2.2],
                    "color_hex": "#FF9E42",
                    "energy": 85.0,
                    "radius_m": 0.12,
                }
            ],
            "atmosphere": {
                "volume_fog_density": 0.015,
                "volume_fog_color_hex": "#6E85B7",
                "dust_motes_enabled": True,
                "gobo_tree_shadow": True,
            },
        },
        "textures": [
            {
                "id": "aged_wood_planks",
                "mapping": "box_seamless",
                "tile_size_m": 1.5,
                "description": "Warm hand-painted weathered cedar planks",
            }
        ],
        "assets": [
            {
                "id": "tea_kiosk_main",
                "name": "木质茶亭主体",
                "tier": "hero",
                "collection": "01_Architecture",
                "source": "bpy_script",
                "views_required": ["isolated_color", "clay_ortho", "detail_closeup"],
                "dimensions_m": {"width_x": 2.4, "depth_y": 1.8, "height_z": 2.9},
                "transform": {
                    "location_m": [0.0, 0.0, 0.0],
                    "rotation_deg": [0.0, 0.0, 0.0],
                    "scale": [1.0, 1.0, 1.0],
                },
                "materials": ["aged_wood_planks"],
                "status": "planned",
            }
        ],
    }


def test_required_project_docs_and_prompts_exist() -> None:
    expected_files = [
        ROOT / "AGENTS.md",
        ROOT / "README.md",
        ROOT / "docs" / "PRD.md",
        ROOT / "docs" / "ARCHITECTURE.md",
        ROOT / "docs" / "DECISIONS.md",
        ROOT / "docs" / "WORKFLOW_SOP.md",
        PROMPTS_DIR / "00_master_concept.md",
        PROMPTS_DIR / "01_isolate_and_clay_ortho.md",
        PROMPTS_DIR / "02_detail_closeup.md",
        PROMPTS_DIR / "03_handpainted_texture.md",
        SCHEMA_PATH,
        ENV_EXAMPLE_PATH,
    ]
    missing = [str(p.relative_to(ROOT)) for p in expected_files if not p.is_file()]
    assert not missing, f"Missing required scaffold files: {missing}"


def test_env_example_defines_keys_without_real_secrets() -> None:
    content = ENV_EXAMPLE_PATH.read_text(encoding="utf-8")
    for required_key in ("OPENAI_API_KEY=", "OPENAI_BASE_URL=", "OPENAI_IMAGE_MODEL="):
        assert required_key in content
    assert "sk-proj-" not in content


def test_scene_manifest_schema_validates_sample_and_rejects_invalid() -> None:
    jsonschema = pytest.importorskip("jsonschema")
    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    validator = jsonschema.Draft202012Validator(schema)

    # Valid sample passes
    sample = _sample_manifest()
    validator.validate(sample)

    # Invalid sample missing required assets fails
    bad_sample = _sample_manifest()
    bad_sample["assets"] = []
    with pytest.raises(jsonschema.ValidationError):
        validator.validate(bad_sample)
