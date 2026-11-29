"""Offline unit tests for `tools.manifest_tool`."""

from __future__ import annotations

import json
from copy import deepcopy
from pathlib import Path

import pytest

from tools.manifest_tool import (
    main,
    scaffold_scene,
    summarize_manifest,
    validate_manifest,
)

BASE_MANIFEST = {
    "schema_version": "1.0",
    "scene_id": "test_corner",
    "title": "测试小茶亭",
    "master_concept": "refs/00_master_concept.png",
    "style": {
        "art_direction": "Stylized hand-painted 3D",
        "palette": ["#2C3E50", "#F39C12"],
        "texture_strategy": "handpainted_ai_first",
    },
    "camera": {
        "resolution": [1280, 720],
        "lens_mm": 40.0,
        "location_m": [4.0, -5.0, 2.0],
        "target_m": [0.0, 0.0, 1.0],
    },
    "lighting": {
        "world_mood": "twilight blue",
        "key_light": {
            "type": "SUN",
            "color_hex": "#FFB870",
            "energy": 2.5,
            "rotation_deg": [55.0, 0.0, 35.0],
        },
        "atmosphere": {"volume_fog_density": 0.01},
    },
    "textures": [
        {
            "id": "aged_wood",
            "mapping": "box_seamless",
            "tile_size_m": 1.2,
            "description": "Warm hand-painted cedar wood",
        }
    ],
    "assets": [
        {
            "id": "tea_kiosk",
            "name": "木质茶亭",
            "tier": "hero",
            "collection": "01_Architecture",
            "source": "bpy_script",
            "views_required": ["isolated_color", "clay_ortho"],
            "dimensions_m": {"width_x": 2.4, "depth_y": 1.8, "height_z": 2.8},
            "transform": {
                "location_m": [0.0, 0.0, 0.0],
                "rotation_deg": [0.0, 0.0, 0.0],
                "scale": [1.0, 1.0, 1.0],
            },
            "materials": ["aged_wood"],
            "status": "planned",
        },
        {
            "id": "potted_fern",
            "name": "蕨类盆栽",
            "tier": "foliage",
            "collection": "04_Foliage",
            "source": "polyhaven",
            "polyhaven_query": "potted fern",
            "views_required": ["none"],
            "dimensions_m": {"width_x": 0.4, "depth_y": 0.4, "height_z": 0.5},
            "transform": {
                "location_m": [1.2, -0.5, 0.0],
                "rotation_deg": [0.0, 0.0, 15.0],
                "scale": [1.0, 1.0, 1.0],
            },
        },
    ],
}


def _write_manifest(path: Path, data: dict) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def test_validate_manifest_passes_valid_and_catches_semantic_errors(tmp_path: Path) -> None:
    valid_path = _write_manifest(tmp_path / "valid" / "scene_manifest.json", BASE_MANIFEST)
    assert validate_manifest(valid_path) == []

    # Duplicate asset id
    dup_asset = deepcopy(BASE_MANIFEST)
    dup_asset["assets"].append(deepcopy(dup_asset["assets"][0]))
    dup_path = _write_manifest(tmp_path / "dup" / "scene_manifest.json", dup_asset)
    assert any("Duplicate asset id" in err for err in validate_manifest(dup_path))

    # Missing polyhaven_query
    no_query = deepcopy(BASE_MANIFEST)
    del no_query["assets"][1]["polyhaven_query"]
    nq_path = _write_manifest(tmp_path / "nq" / "scene_manifest.json", no_query)
    assert any("polyhaven_query" in err for err in validate_manifest(nq_path))

    # Unknown texture reference
    bad_mat = deepcopy(BASE_MANIFEST)
    bad_mat["assets"][0]["materials"] = ["nonexistent_tex"]
    bm_path = _write_manifest(tmp_path / "bm" / "scene_manifest.json", bad_mat)
    assert any("unknown texture/material id" in err for err in validate_manifest(bm_path))


def test_scaffold_scene_creates_assets_and_respects_idempotency(tmp_path: Path) -> None:
    manifest_path = _write_manifest(tmp_path / "scene" / "scene_manifest.json", BASE_MANIFEST)
    report1 = scaffold_scene(manifest_path)

    build_py = tmp_path / "scene" / "assets" / "tea_kiosk" / "build.py"
    assemble_py = tmp_path / "scene" / "assemble.py"
    assert build_py.is_file()
    assert assemble_py.is_file()
    assert (tmp_path / "scene" / "refs" / "assets" / "tea_kiosk").is_dir()
    assert not (tmp_path / "scene" / "assets" / "potted_fern").exists()
    assert len(report1["created_files"]) == 2

    # Idempotency: custom edit preserved when overwrite=False
    build_py.write_text("# custom geometry\n", encoding="utf-8")
    report2 = scaffold_scene(manifest_path, overwrite=False)
    assert build_py in report2["skipped_files"]
    assert build_py.read_text(encoding="utf-8") == "# custom geometry\n"

    # overwrite=True regenerates starter file
    report3 = scaffold_scene(manifest_path, overwrite=True)
    assert build_py in report3["created_files"]
    assert 'ASSET_ID = "tea_kiosk"' in build_py.read_text(encoding="utf-8")


def test_summarize_manifest_and_cli_exit_codes(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    manifest_path = _write_manifest(tmp_path / "scene" / "scene_manifest.json", BASE_MANIFEST)
    summary = summarize_manifest(manifest_path)
    assert "Total Assets**: 2" in summary
    assert "hero=1" in summary
    assert "foliage=1" in summary
    # 1 concept + 2 views (tea_kiosk) + 1 texture = 4
    assert "4 (concept=1, asset_views=2, textures=1)" in summary

    assert main(["validate", str(manifest_path)]) == 0
    assert main(["scaffold", str(manifest_path)]) == 0
    assert main(["summary", str(manifest_path)]) == 0
    captured = capsys.readouterr()
    assert "[OK] Valid scene manifest" in captured.out

    bad_path = _write_manifest(tmp_path / "bad" / "scene_manifest.json", {"schema_version": "1.0"})
    assert main(["validate", str(bad_path)]) == 1
