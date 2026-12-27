"""F4a: every hillside shot keeps the sun solved from its own reference."""

import json
from pathlib import Path

import pytest

from blender_lib.lighting_rig import shadow_cheat_targets, tree_asset_for

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = json.loads(
    (ROOT / "scenes/hillside_approach/scene_manifest.json").read_text(encoding="utf-8")
)
CAMERAS = {c["id"]: c for c in MANIFEST["cameras"]}
IDS = [i["id"] for i in MANIFEST["assets"] + MANIFEST["instances"]]


@pytest.mark.parametrize("cam_id", sorted(CAMERAS))
def test_shot_sun_is_the_one_solved_from_its_reference(cam_id: str) -> None:
    cam = CAMERAS[cam_id]
    targets = cam["shot_spec"]["lighting_targets"]
    solved = targets["sun_from_ref"]
    assert targets["sun_cues"]
    assert cam["sun_rotation_override_deg"] == solved["rotation_deg"]
    assert targets["sun_elevation_deg"] == solved["elevation_deg"]


@pytest.mark.parametrize("cam_id", ["Cam_01_StairsUp", "Cam_03_Overview"])
def test_shadow_cheat_names_real_shops_and_pins_the_sun(cam_id: str) -> None:
    cam = CAMERAS[cam_id]
    for prefix in cam["shadow_cheat_no_cast"]:
        assert shadow_cheat_targets(IDS, [prefix]), prefix
    # sun_lit_share still counts these shops as blockers, so a search would move the sun.
    assert cam["shot_spec"]["lighting_targets"]["sun_search_deg"] == 0.0


def test_road_dapple_uses_an_existing_tree() -> None:
    gobos = MANIFEST["lighting"]["rig"]["gobos"]
    assert gobos
    assert len({g["name"] for g in gobos}) == len(gobos)
    assert {tree_asset_for(g, MANIFEST) for g in gobos} <= set(IDS)
