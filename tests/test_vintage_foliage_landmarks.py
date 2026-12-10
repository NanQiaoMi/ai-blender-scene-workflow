"""P6c-5: the last vintage assets under budget rebuilt on ``craft_kit`` + the landmark split.

Same contract as the P6c-3 / P6c-4 props: each ``build.py`` declares ``PARTS`` whose steps only
call ``craft_kit``, so the geometry is recorded offline (``RecordingBMesh``) and checked against
the manifest — size = ``dimensions_m``, bottom-centre origin, the camera-derived detail budget
met at the effective tier, slot order still what ``lookdev.json`` expects. After this PR the
screen budget reports no asset under its camera-derived tier.

The old ``env_county_landmarks_tower`` was one 48 m mesh of three skyline landmarks; it is now
the water tower alone, plus ``env_county_smokestack_boiler`` and ``env_county_tv_relay_tower``,
each placed where its part of the old mesh stood.
"""

from __future__ import annotations

import ast
import importlib.util
import json
import math
from functools import cache
from pathlib import Path

import pytest

from blender_lib.detail_metrics import evaluate_detail_budget, resolve_detail_budget
from blender_lib.screen_budget import effective_tier, screen_budget_report
from tests.detail_debt import check_debt

REPO = Path(__file__).resolve().parents[1]
SCENE = REPO / "scenes" / "vintage_old_school"
VINTAGE = SCENE / "scene_manifest.json"

TOWER, STACK, RELAY = (
    "env_county_landmarks_tower",
    "env_county_smokestack_boiler",
    "env_county_tv_relay_tower",
)
ASSETS = (
    "tree_cypress_perimeter",
    "foliage_courtyard_hedge",
    "foliage_climbing_wall_ivy",
    "foliage_flowerbed_shrubs",
    "foliage_grass_tuft_cluster",
    TOWER,
    RELAY,
)
# env_alley_courtyard_house and env_county_smokestack_boiler were later split into a wall shell
# plus kit sub-assets (D4/D7 PR3); tests/test_town_buildings.py checks them as split buildings.
# Where each landmark stood inside the old group mesh (its local frame), which was placed at
# (-78, -24, -0.35) and turned 90 deg about Z.
OLD_ORIGIN, OLD_ROT = (-78.0, -24.0, -0.35), 90.0
OLD_LOCAL = {TOWER: (-16.0, 0.0), STACK: (4.5, 2.5), RELAY: (-4.0, -8.5)}


@cache
def _manifest() -> dict:
    return json.loads(VINTAGE.read_text(encoding="utf-8"))


@cache
def _lookdev() -> dict:
    return json.loads((SCENE / "lookdev.json").read_text(encoding="utf-8"))


@cache
def _module(aid: str):
    spec = importlib.util.spec_from_file_location(
        f"p6c5_{aid}", SCENE / "assets" / aid / "build.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@cache
def _measured(aid: str) -> dict:
    from scenes.vintage_old_school.assets._craft_prop import measure_parts

    return measure_parts(_module(aid).PARTS)


def _asset(aid: str) -> dict:
    return next(a for a in _manifest()["assets"] if a["id"] == aid)


def _names(aid: str) -> list[tuple[str, list[str]]]:
    return [(f"{aid}_{p.suffix}" if p.suffix else aid, list(p.slots)) for p in _module(aid).PARTS]


# ------------------------------------------------------------------ the rebuilt assets


@pytest.mark.parametrize("aid", ASSETS)
def test_build_is_pure_craft_kit(aid: str) -> None:
    src = (SCENE / "assets" / aid / "build.py").read_text(encoding="utf-8")
    imported = set()
    for node in ast.walk(ast.parse(src)):
        if isinstance(node, ast.Import):
            imported |= {a.name for a in node.names}
        elif isinstance(node, ast.ImportFrom):
            imported.add(node.module or "")
    banned = {"bpy", "bmesh", "mathutils", "blender_lib.geo_primitives"}
    assert not imported & banned, imported
    assert not any(m.endswith("_geo_utils") or m.endswith("_detail_utils") for m in imported)
    mod = _module(aid)
    assert aid == mod.ASSET_ID
    assert mod.PARTS[0].suffix == "" and mod.PARTS[0].slots == mod.SLOTS


@pytest.mark.parametrize("aid", ASSETS)
def test_size_and_origin_match_the_manifest(aid: str) -> None:
    m = _measured(aid)
    dims = _asset(aid)["dimensions_m"]
    want = (dims["width_x"], dims["depth_y"], dims["height_z"])
    assert m["size"] == pytest.approx(want, abs=0.006), (m["size"], want)
    bx, by, bz = m["bottom_center"]
    assert bz == pytest.approx(0.0, abs=0.002)  # sits on its origin, nothing below the floor
    assert abs(bx) < m["size"][0] / 2 and abs(by) < m["size"][1] / 2


@pytest.mark.parametrize("aid", ASSETS)
def test_meets_its_camera_derived_budget(aid: str) -> None:
    manifest = _manifest()
    asset = _asset(aid)
    assert asset["tier"] == "auto"
    tier = effective_tier(asset, manifest)
    budget = resolve_detail_budget({**asset, "tier": tier}, manifest)
    issues = evaluate_detail_budget(_measured(aid)["metrics"], budget, label=aid)
    failures: list[str] = []
    check_debt("test_vintage_foliage_landmarks", aid, issues, failures, tier)
    assert not failures, "\n".join(failures)


def test_no_vintage_asset_is_under_its_camera_derived_tier() -> None:
    assert screen_budget_report(_manifest())["under"] == []


@pytest.mark.parametrize("aid", ASSETS)
def test_slot_order_matches_the_manifest(aid: str) -> None:
    mod = _module(aid)
    assert all(not p.suffix for p in mod.PARTS)  # no child objects on these assets
    used: list[str] = []
    for p in mod.PARTS:
        for slot in p.slots:
            if slot not in used:
                used.append(slot)
    assert _asset(aid)["material_slots"] == used


def _excluded(name: str, rule: dict) -> bool:
    return any(name.startswith(e) for e in rule.get("exclude", ()))


@pytest.mark.parametrize("aid", ASSETS)
def test_lookdev_rules_still_land_on_the_rebuilt_parts(aid: str) -> None:
    names = _names(aid)
    rules = [
        r
        for r in _lookdev()["assign"]
        if r["match"].startswith(aid) or (aid.startswith(r["match"]) and r["match"] != "env_")
    ]
    for rule in rules:
        hits = [(n, s) for n, s in names if n.startswith(rule["match"]) and not _excluded(n, rule)]
        assert hits, rule
        for n, slots in hits:
            if len(slots) >= rule.get("min_slots", 0):
                assert rule["index"] < len(slots), (n, rule)
        assert any(len(s) >= rule.get("min_slots", 0) for _, s in hits), rule
    for decal in _lookdev()["decals"]:
        if decal["match"].startswith(aid + "_"):
            assert any(n == decal["match"] for n, _ in names), decal["match"]


# ------------------------------------------------------------------ landmark split


@pytest.mark.parametrize("aid", (STACK, RELAY))
def test_split_landmarks_are_rebuilt_and_bevel_excluded(aid: str) -> None:
    look = _lookdev()
    assert aid in look["rebuild_assets"]
    src = (SCENE / "lookdev_and_render.py").read_text(encoding="utf-8")
    assert f'"{aid}",' in src
    excl = look["bevel"]["exclude_contains"]
    assert any(e in aid for e in excl), excl


@pytest.mark.parametrize("aid", (TOWER, STACK, RELAY))
def test_split_landmarks_stand_where_the_old_group_placed_them(aid: str) -> None:
    from blender_lib.kits.town_buildings import SPECS, shell_offset_of

    tf = _asset(aid)["transform"]
    lx, ly = OLD_LOCAL[aid]
    c, s = math.cos(math.radians(OLD_ROT)), math.sin(math.radians(OLD_ROT))
    want = (OLD_ORIGIN[0] + c * lx - s * ly, OLD_ORIGIN[1] + s * lx + c * ly, OLD_ORIGIN[2])
    loc = list(tf["location_m"])
    if aid in SPECS:  # a split building: its building frame (stack axis), not the shell centre
        ox, oy, _ = shell_offset_of(aid)
        rz = math.radians(tf["rotation_deg"][2])
        loc[0] += math.cos(rz) * ox - math.sin(rz) * oy
        loc[1] += math.sin(rz) * ox + math.cos(rz) * oy
    assert tuple(loc) == pytest.approx(want, abs=1e-3)
    assert tf["rotation_deg"][2] == pytest.approx(OLD_ROT)


def test_smoke_rises_from_the_new_smokestack_top() -> None:
    from blender_lib.kits.building_parts import smokestack_top
    from blender_lib.kits.town_buildings import STACK_BASE, part_spec

    src = (SCENE / "render_demo_clips.py").read_text(encoding="utf-8")
    assert f'"{STACK}_smokestack"' in src
    # the fallback smoke source is the crown rim where the stack stands in the scene
    lx, ly = OLD_LOCAL[STACK]
    c, s = math.cos(math.radians(OLD_ROT)), math.sin(math.radians(OLD_ROT))
    top = OLD_ORIGIN[2] + STACK_BASE[2] + smokestack_top(part_spec(f"{STACK}_smokestack")["params"])
    want = (OLD_ORIGIN[0] + c * lx - s * ly, OLD_ORIGIN[1] + s * lx + c * ly, round(top, 2))
    assert f"Vector(({want[0]}, {want[1]}, {want[2]}))" in src
