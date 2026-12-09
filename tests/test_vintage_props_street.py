"""P6c-4: the vintage street / town props rebuilt on ``craft_kit`` + the utility-pole split.

Same contract as the P6c-3 corridor / yard props: each ``build.py`` declares ``PARTS`` whose
steps only call ``craft_kit``, so the geometry is recorded offline (``RecordingBMesh``) and
checked against the manifest — size = ``dimensions_m``, bottom-centre origin, the camera-derived
detail budget met at the effective tier, slot order / child names / pivots still what
``lookdev.json`` expects.

The old ``env_street_utility_poles`` was one 36 m mesh of four poles with the wires baked in;
it is now a single pole placed by manifest ``instances`` plus a separate
``env_street_power_lines_span`` (one 11 m span of catenaries) at every gap of a pole row.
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

POLE, SPAN = "env_street_utility_poles", "env_street_power_lines_span"
PROPS = (
    "env_corner_tuck_shop",
    POLE,
    SPAN,
    "env_street_newspaper_kiosk",
    "prop_vintage_standing_fan",
    "prop_street_vendor_pushcart",
    "prop_vintage_cargo_tricycle",
    "env_vintage_payphone_booth",
    "env_street_repair_stall",
    "prop_street_bulletin_signpost",
    "prop_street_coal_stove_set",
    "prop_cleaning_corner_set",
    "prop_town_bus_stop_kiosk",
)
PIVOTS = {"prop_vintage_standing_fan": {"PIVOT_FAN_BLADES_STAND"}}
CHILDREN = {
    "env_corner_tuck_shop": {"Sign", "Menu"},
    "env_street_newspaper_kiosk": {"Sign"},
    "prop_vintage_standing_fan": {"Rotor"},
    "prop_street_vendor_pushcart": {"Sign"},
    "env_vintage_payphone_booth": {"Sign"},
    "env_street_repair_stall": {"Sign"},
    "prop_street_bulletin_signpost": {"Board", "Sign"},
    "prop_town_bus_stop_kiosk": {"Sign"},
}


@cache
def _manifest() -> dict:
    return json.loads(VINTAGE.read_text(encoding="utf-8"))


@cache
def _lookdev() -> dict:
    return json.loads((SCENE / "lookdev.json").read_text(encoding="utf-8"))


@cache
def _module(aid: str):
    spec = importlib.util.spec_from_file_location(
        f"p6c4_{aid}", SCENE / "assets" / aid / "build.py"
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


# ------------------------------------------------------------------ the rebuilt props


@pytest.mark.parametrize("aid", PROPS)
def test_prop_build_is_pure_craft_kit(aid: str) -> None:
    src = (SCENE / "assets" / aid / "build.py").read_text(encoding="utf-8")
    imported = set()
    for node in ast.walk(ast.parse(src)):
        if isinstance(node, ast.Import):
            imported |= {a.name for a in node.names}
        elif isinstance(node, ast.ImportFrom):
            imported.add(node.module or "")
    banned = {"bpy", "bmesh", "mathutils", "blender_lib.geo_primitives"}
    assert not imported & banned, imported
    assert not any(m.endswith("_geo_utils") for m in imported), imported
    mod = _module(aid)
    assert aid == mod.ASSET_ID
    assert mod.PARTS[0].suffix == "" and mod.PARTS[0].slots == mod.SLOTS


@pytest.mark.parametrize("aid", PROPS)
def test_prop_size_and_origin_match_the_manifest(aid: str) -> None:
    m = _measured(aid)
    dims = _asset(aid)["dimensions_m"]
    want = (dims["width_x"], dims["depth_y"], dims["height_z"])
    assert m["size"] == pytest.approx(want, abs=0.006), (m["size"], want)
    bx, by, bz = m["bottom_center"]
    assert bz == pytest.approx(0.0, abs=0.002)  # sits on its origin, nothing below the floor
    assert abs(bx) < m["size"][0] / 2 and abs(by) < m["size"][1] / 2


@pytest.mark.parametrize("aid", PROPS)
def test_prop_meets_its_camera_derived_budget(aid: str) -> None:
    manifest = _manifest()
    asset = _asset(aid)
    assert asset["tier"] == "auto"
    assert aid not in set(screen_budget_report(manifest)["under"])
    tier = effective_tier(asset, manifest)
    budget = resolve_detail_budget({**asset, "tier": tier}, manifest)
    issues = evaluate_detail_budget(_measured(aid)["metrics"], budget, label=aid)
    failures: list[str] = []
    check_debt("test_vintage_props_street", aid, issues, failures, tier)
    assert not failures, "\n".join(failures)


@pytest.mark.parametrize("aid", PROPS)
def test_prop_keeps_its_children_pivots_and_slot_order(aid: str) -> None:
    mod = _module(aid)
    assert {p.suffix for p in mod.PARTS if p.suffix} == CHILDREN.get(aid, set())
    assert {pv.name for pv in getattr(mod, "PIVOTS", ())} == PIVOTS.get(aid, set())
    for p in mod.PARTS:
        assert not p.pivot or p.pivot in PIVOTS[aid]
    used: list[str] = []
    for p in mod.PARTS:
        for slot in p.slots:
            if slot not in used:
                used.append(slot)
    assert _asset(aid)["material_slots"] == used


def _excluded(name: str, rule: dict) -> bool:
    return any(name.startswith(e) for e in rule.get("exclude", ()))


@pytest.mark.parametrize("aid", PROPS)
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
            if "slot" in rule:  # slot rules must name a slot the part really has
                assert any(rule["slot"] == s for _, ss in hits for s in ss), (n, rule)
            elif len(slots) >= rule.get("min_slots", 0):
                assert rule["index"] < len(slots), (n, rule)
        assert any(len(s) >= rule.get("min_slots", 0) for _, s in hits), rule
    for decal in _lookdev()["decals"]:
        if decal["match"].startswith(aid + "_"):
            assert any(n == decal["match"] for n, _ in names), decal["match"]


def test_span_is_rebuilt_with_the_other_upgraded_assets() -> None:
    assert SPAN in _lookdev()["rebuild_assets"]
    src = (SCENE / "lookdev_and_render.py").read_text(encoding="utf-8")
    assert f'"{SPAN}",' in src
    # the pole's bulb rule (slot 3) must not also catch the span (one iron slot)
    assert not SPAN.startswith(POLE)


# ------------------------------------------------------------------ pole / span placement


def _placements(aid: str) -> list[tuple[float, float, float, float]]:
    manifest = _manifest()
    tfs = [_asset(aid)["transform"]]
    tfs += [i["transform"] for i in manifest["instances"] if i["asset_id"] == aid]
    return [(*t["location_m"], t["rotation_deg"][2]) for t in tfs]


def test_one_pole_asset_and_its_instances_replace_the_old_four_pole_mesh() -> None:
    assert _asset(POLE)["dimensions_m"]["width_x"] < 1.0  # a single pole, not a 36 m row
    poles = _placements(POLE)
    assert len(poles) == 28  # 7 rows x 4 poles (the asset itself + 27 instances)
    assert len({(round(x, 3), round(y, 3)) for x, y, _, _ in poles}) == len(poles)
    ids = [i["id"] for i in _manifest()["instances"] if i["asset_id"] in (POLE, SPAN)]
    assert len(ids) == len(set(ids))


def test_every_span_hangs_between_two_poles_at_the_insulators() -> None:
    mod = _module(SPAN)
    half = mod.SPAN / 2.0
    poles = _placements(POLE)
    spans = _placements(SPAN)
    assert len(spans) == 21  # 7 rows x 3 gaps
    used = set()
    for sx, sy, sz, rz in spans:
        c, s = math.cos(math.radians(rz)), math.sin(math.radians(rz))
        for e in (-1.0, 1.0):
            want = (sx + e * half * c, sy + e * half * s, sz - mod.MOUNT_Z)
            hit = [
                k
                for k, (px, py, pz, prz) in enumerate(poles)
                if math.dist((px, py, pz), want) < 1e-3 and (prz - rz) % 360.0 < 1e-6
            ]
            assert len(hit) == 1, ((sx, sy, sz, rz), e)
            used.add(hit[0])
    assert used == set(range(len(poles)))  # no pole stands alone without a wire
