"""F4a: hillside suns, the shops kept from shading the hero shot, and how that light is measured."""

import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from blender_lib import lighting_rig as rig
from blender_lib.lighting_plan import evaluate_shot
from blender_lib.lighting_rig import shadow_cheat_targets, tree_asset_for

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = json.loads(
    (ROOT / "scenes/hillside_approach/scene_manifest.json").read_text(encoding="utf-8")
)
CAMERAS = {c["id"]: c for c in MANIFEST["cameras"]}
IDS = [i["id"] for i in MANIFEST["assets"] + MANIFEST["instances"]]


@pytest.mark.parametrize("cam_id", ["Cam_02_LandingDown", "Cam_03_Overview"])
def test_shot_sun_is_the_one_solved_from_its_reference(cam_id: str) -> None:
    cam = CAMERAS[cam_id]
    targets = cam["shot_spec"]["lighting_targets"]
    solved = targets["sun_from_ref"]
    assert targets["sun_cues"]
    assert cam["sun_rotation_override_deg"] == solved["rotation_deg"]
    assert targets["sun_elevation_deg"] == solved["elevation_deg"]


def test_stairs_shot_keeps_the_sun_the_user_picked() -> None:
    """Picked from side-by-side renders on 2026-12-28 (sun D): the solved 85.6 deg sun leaves the
    gate and stairs dark. Changing it changes the approved picture."""
    cam = CAMERAS["Cam_01_StairsUp"]
    targets = cam["shot_spec"]["lighting_targets"]
    assert cam["sun_rotation_override_deg"] == 113.0
    assert targets["sun_elevation_deg"] == 25.0
    assert set(targets["sun_regions"]) == {"left_shop", "right_shop", "stairs", "gate", "road"}
    checked = evaluate_shot(cam, rotation_deg=113.0, elevation_deg=25.0)
    assert not checked["issues"]


@pytest.mark.parametrize("cam_id", ["Cam_01_StairsUp", "Cam_03_Overview"])
def test_shadow_cheat_names_real_shops_and_pins_the_sun(cam_id: str) -> None:
    cam = CAMERAS[cam_id]
    for prefix in cam["shadow_cheat_no_cast"]:
        assert shadow_cheat_targets(IDS, [prefix]), prefix
    assert cam["shot_spec"]["lighting_targets"]["sun_search_deg"] == 0.0


def test_road_dapple_uses_an_existing_tree() -> None:
    gobos = MANIFEST["lighting"]["rig"]["gobos"]
    assert gobos
    assert len({g["name"] for g in gobos}) == len(gobos)
    assert {tree_asset_for(g, MANIFEST) for g in gobos} <= set(IDS)


# ------------------------------------------------------------------ sun rays vs the shadow cheat


def _obj(name: str, visible_shadow: bool = True) -> SimpleNamespace:
    o = SimpleNamespace(name=name, visible_shadow=visible_shadow)
    o.original = o
    return o


def _at(x: float) -> np.ndarray:
    m = np.eye(4)
    m[0, 3] = x
    return m


def _visible(monkeypatch, blockers, no_shadow=frozenset()) -> bool:
    """Fire one ray along +X through ``blockers`` = [(x, object, matrix)]; none is glass."""
    monkeypatch.setattr(rig, "_hit_is_see_through", lambda obj, idx: obj.name == "glass")

    def ray_cast(_dg, start, _direction):
        for x, obj, matrix in blockers:
            if x > start[0]:
                return True, np.array([x, 0.0, 0.0]), None, 0, obj, matrix
        return False, None, None, -1, None, None

    x_axis = np.array([1.0, 0.0, 0.0])
    scene = SimpleNamespace(ray_cast=ray_cast)
    return rig._sun_visible(scene, None, np.zeros(3), x_axis, x_axis, no_shadow)


def test_sun_rays_pass_only_the_copies_that_cast_no_shadow(monkeypatch) -> None:
    wall = _obj("wall")
    shop, other = _obj("shop4", visible_shadow=False), _obj("shop2")
    dg = SimpleNamespace(
        object_instances=[
            SimpleNamespace(object=wall, is_instance=True, parent=shop, matrix_world=_at(5.0)),
            SimpleNamespace(object=wall, is_instance=True, parent=other, matrix_world=_at(9.0)),
        ]
    )
    no_shadow = rig._placements_without(dg, "visible_shadow")
    assert len(no_shadow) == 1
    assert not rig._placements_without(dg, "visible_camera")  # unset means visible
    # Many faces of the same shadowless building, more than the glass limit.
    faces = [(5.0 + i * 0.1, wall, _at(5.0)) for i in range(20)]
    assert _visible(monkeypatch, faces, no_shadow)
    assert not _visible(monkeypatch, faces)
    # The same mesh placed by a shop that does cast still blocks.
    assert not _visible(monkeypatch, [*faces, (9.0, wall, _at(9.0))], no_shadow)


def test_sun_rays_still_stop_after_four_panes(monkeypatch) -> None:
    pane = _obj("glass")
    assert _visible(monkeypatch, [(float(i), pane, _at(0)) for i in range(1, 5)])
    assert not _visible(monkeypatch, [(float(i), pane, _at(0)) for i in range(1, 6)])
