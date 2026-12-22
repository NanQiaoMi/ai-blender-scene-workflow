"""F2: metric texture projection, camera-driven sharpness check and texture job options."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from PIL import Image

from blender_lib.lookdev_plan import material_assets, plan_from_manifest_path, resolve_lookdev_plan
from tools.manifest_tool import generate_image_jobs

ROOT = Path(__file__).resolve().parents[1]
HILLSIDE = ROOT / "scenes/hillside_approach/scene_manifest.json"


def _manifest(tile_m: float) -> dict:
    return {
        "cameras": [
            {
                "id": "cam",
                "location_m": [0.0, -4.0, 1.0],
                "target_m": [0.0, 0.0, 1.0],
                "lens_mm": 35.0,
                "resolution": [1536, 1024],
            }
        ],
        "textures": [{"id": "stone", "mapping": "box_seamless", "real_world_tile_m": tile_m}],
        "assets": [
            {
                "id": "near_wall",
                "dimensions_m": {"width_x": 2.0, "depth_y": 0.4, "height_z": 2.0},
                "transform": {"location_m": [0.0, 0.0, 0.0], "rotation_deg": [0.0, 0.0, 0.0]},
                "material_slots": ["SLOT_STONE_DRESSED"],
            }
        ],
    }


def _plan(tmp_path: Path, tile_m: float, **spec: object) -> dict:
    mat = {"family": "concrete_aged", "texture": "stone", **spec}
    return resolve_lookdev_plan(
        _manifest(tile_m), tmp_path, {"materials": {"SLOT_STONE_DRESSED": mat}}
    )


def _soft(plan: dict) -> list[str]:
    return [i["message"] for i in plan["issues"] if i["code"] == "texture_soft"]


def test_texture_sharpness_follows_the_nearest_camera(tmp_path: Path) -> None:
    fine = _plan(tmp_path, 1.0, projection="box")
    density = fine["materials"]["SLOT_STONE_DRESSED"]["density"]
    assert density["nearest_asset"] == "near_wall" and density["px_per_m"] == 1024.0
    assert 100.0 < density["need_px_per_m"] < 1024.0 and not _soft(fine)
    # Same picture stretched over 20 m is mush at this distance.
    assert "use a tile of" in _soft(_plan(tmp_path, 20.0, projection="box"))[0]
    # Plain UV materials stay with Gate 3.
    assert not _soft(_plan(tmp_path, 20.0))


def test_sharpness_uses_the_real_image_size(tmp_path: Path) -> None:
    tex = tmp_path / "refs/textures"
    tex.mkdir(parents=True)
    Image.new("RGB", (64, 128), (150, 140, 120)).save(tex / "stone_albedo.png")
    plan = _plan(tmp_path, 1.0, projection="box")
    assert plan["materials"]["SLOT_STONE_DRESSED"]["density"]["px_per_m"] == 64.0
    assert _soft(plan)


def test_material_assets_follow_assign_rules() -> None:
    manifest = {
        "assets": [
            {"id": "wall_a", "material_slots": ["SLOT_STONE"]},
            {"id": "gate", "material_slots": ["SLOT_STONE", "SLOT_WOOD"]},
        ]
    }
    rules = [{"match": "gate", "slot": "SLOT_STONE", "material": "Carved"}]
    assert material_assets("SLOT_STONE", manifest, rules) == ["wall_a"]
    assert material_assets("Carved", manifest, rules) == ["gate"]
    assert material_assets("SLOT_WOOD", manifest, rules) == ["gate"]


def test_hillside_surfaces_are_textured_metric_and_sharp() -> None:
    plan = plan_from_manifest_path(HILLSIDE)
    assert not [i for i in plan["issues"] if i["level"] == "error"]
    assert not _soft(plan)
    mats = plan["materials"]
    for name in ("SLOT_STONE_STEP", "SLOT_STONE_PAVING", "SLOT_ROAD_ASPHALT", "SLOT_EXT_RENDER"):
        assert mats[name]["texture"] and mats[name]["projection"] in ("box", "world")
    # Wall, gateway and shop stone are different materials, not one grey.
    stones = {mats[n]["texture"] for n in ("Stone_Wall", "Stone_Carved", "SLOT_STONE_DRESSED")}
    assert len(stones) == 3


def test_texture_jobs_carry_variants_and_style_ref() -> None:
    res = generate_image_jobs(HILLSIDE)
    jobs = {j["id"]: j for j in res["texture_jobs"]}
    declared = {t["id"] for t in json.loads(HILLSIDE.read_text(encoding="utf-8"))["textures"]}
    if not jobs:
        pytest.skip("every hillside texture is already on disk")
    assert set(jobs) <= {f"tex__{t}" for t in declared}
    for job in jobs.values():
        assert job["variants"] == 3 and job["refs"][0].endswith("01_stairs_up.png")
        assert "ONLY if the material description asks" in job["prompt"]
