"""P6c-2: the vintage exterior (main facade, wing, annex, yard, street, ground) moved onto kits.

Covers the facade additions it needed (``inner_sash`` and ``pilasters.width``) and the migrated
manifest: old ids kept through ``asset_ids``, hand copies and retired parts gone, the facade
glazing lined up with the classroom / corridor windows behind it, budgets met."""

from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from blender_lib.detail_metrics import evaluate_detail_budget, resolve_detail_budget
from blender_lib.kits import plan_environments
from blender_lib.kits.expand import expand_manifest, kit_stale_issues
from blender_lib.kits.measure import measure_piece
from blender_lib.kits.model import resolve_slots, rot_z
from blender_lib.lookdev_plan import plan_from_manifest_path
from blender_lib.screen_budget import effective_tier, screen_budget_report
from tests.detail_debt import check_debt
from tools.manifest_tool import validate_manifest

REPO = Path(__file__).resolve().parents[1]
VINTAGE = REPO / "scenes" / "vintage_old_school" / "scene_manifest.json"
OTHER_KIT_SCENES = ("kit_demo_classroom", "kit_demo_schoolyard", "hillside_approach")
EXTERIOR = ("ext", "wing", "annex", "yd", "st", "land")
RETIRED = ("ext_facade_wall_bay_l2", "ext_brick_foundation_plinth", "ext_roof_ridge_and_eaves")


def _facade(north: dict | None = None, **params) -> dict:
    return {
        "id": "f",
        "kit": "facade",
        "origin_m": [0.0, 0.0, 0.0],
        "params": {
            "length": 20.08,  # 8 bays of 2.4 m between the corner piers (centres at ±1.2, ±3.6, …)
            "depth": 9.6,
            "floors": 2,
            "sides": {"north": {"bays": 8, **(north or {})}, "south": "blank"},
            **params,
        },
    }


def _plan(env: dict):
    (plan,) = plan_environments({"environments": [env]})
    return plan


def _codes(plan) -> set[str]:
    return {i.code for i in plan.issues}


def _sash_count(plan) -> int:
    return sum(1 + len(p.extra) for p in plan.parts if p.piece == "sash")


# ---------------------------------------------------------------- inner_sash / pilasters


def test_inner_sash_leaves_those_bays_to_the_interior_wall() -> None:
    full = _plan(_facade())
    assert not full.issues
    inner = _plan(_facade({"inner_sash": [{"floor": 1, "at": [-1.2, 1.2, 3.6]}]}))
    assert not inner.issues, inner.issues
    assert _sash_count(full) - _sash_count(inner) == 3
    # the openings stay in the wall: only the sash part is dropped
    walls = {p.part: p for p in inner.parts if p.part.startswith("wall")}
    assert walls["wall_north"].size == next(p.size for p in full.parts if p.part == "wall_north")


@pytest.mark.parametrize(
    "inner_sash",
    [
        [{"floor": 1, "at": [0.0]}],  # between two bays
        [{"floor": 3, "at": [1.2]}],  # no such floor
    ],
)
def test_inner_sash_must_land_on_a_window_bay(inner_sash: list) -> None:
    assert "KIT_PARAM" in _codes(_plan(_facade({"inner_sash": inner_sash})))


def test_pilaster_width_is_used_and_range_checked() -> None:
    wide = _plan(_facade(pilasters={"width": 0.40}))
    assert not wide.issues
    (pil,) = [p for p in wide.parts if p.part == "pilaster"]
    assert pil.size[0] == pytest.approx(0.40, abs=0.01)
    assert not [p for p in _plan(_facade(pilasters=False)).parts if p.part == "pilaster"]
    for bad in (0.1, 0.9):
        assert "KIT_PARAM" in _codes(_plan(_facade(pilasters={"width": bad})))


def test_portico_ceiling_option() -> None:
    env = _facade(entrance={"side": "north", "at": 3.6, "portico": {"ceiling": "stone"}})
    plan = _plan(env)
    assert not plan.issues
    (por,) = [p for p in plan.parts if p.piece == "portico"]
    assert por.params["ceiling"] == "stone"
    plain = _plan(_facade(entrance={"side": "north", "at": 3.6}))
    assert "ceiling" not in next(p for p in plain.parts if p.piece == "portico").params
    env["params"]["entrance"]["portico"]["ceiling"] = "glass"
    assert "KIT_PARAM" in _codes(_plan(env))


def _yard_with_bed(**bed) -> dict:
    return {
        "id": "y",
        "kit": "yard",
        "origin_m": [0.0, 0.0, 0.0],
        "params": {
            "width": 20.0,
            "depth": 16.0,
            "beds": [{"at": [3.0, 2.0], "size": [2.4, 3.8], **bed}],
        },
    }


def test_bed_plant_spacing_plants_more_clumps_and_is_range_checked() -> None:
    def polys(plan) -> int:
        (bed,) = [p for p in plan.parts if p.piece == "flowerbed"]
        return measure_piece(bed.piece, bed.params, bed.roles, ["S0", "S1"])["metrics"]["polys"]

    default, dense = _plan(_yard_with_bed()), _plan(_yard_with_bed(plant_spacing=0.35))
    assert not default.issues and not dense.issues
    assert polys(dense) > polys(default)
    assert "KIT_PARAM" in _codes(_plan(_yard_with_bed(plant_spacing=0.1)))


# ---------------------------------------------------------------- the vintage scene


def _vintage() -> dict:
    return json.loads(VINTAGE.read_text(encoding="utf-8"))


def _world(env: dict, loc) -> tuple[float, float, float]:
    o = env["origin_m"]
    p = rot_z(tuple(loc), float(env.get("rotation_deg_z", 0.0)))
    return (o[0] + p[0], o[1] + p[1], o[2] + p[2])


def _sash_spots(env: dict, plan) -> list[tuple[float, float, float]]:
    return [
        _world(env, spot)
        for p in plan.parts
        if p.piece == "sash"
        for spot in (p.location, *(e[0] for e in p.extra))
    ]


def test_vintage_exterior_is_kit_built_and_current() -> None:
    assert validate_manifest(VINTAGE) == []
    manifest = _vintage()
    assert [e["id"] for e in manifest["environments"]] == ["cls", "cor", *EXTERIOR]
    assert kit_stale_issues(manifest, VINTAGE.parent) == []
    assert not expand_manifest(copy.deepcopy(manifest), VINTAGE.parent).changed
    for plan in plan_environments(manifest):
        assert not plan.issues, (plan.environment, plan.issues)


def test_vintage_exterior_keeps_its_old_ids_and_drops_the_hand_copies() -> None:
    manifest = _vintage()
    assets = {a["id"]: a for a in manifest["assets"]}
    envs = {e["id"]: e for e in manifest["environments"]}
    adopted = {v for k in EXTERIOR for v in envs[k].get("asset_ids", {}).values()}
    assert {
        "ext_facade_wall_bay_l1",
        "ext_window_green_casement",
        "ext_pitched_roof_main",
        "ext_entrance_portico_canopy",
        "ext_adjacent_school_wing",
        "site_courtyard_terrain",
        "site_perimeter_brick_wall",
        "site_main_iron_gate",
    } <= adopted
    for aid in adopted:
        assert assets[aid]["generated_by"]["kit"] in ("facade", "yard"), aid
        assert assets[aid]["tier"] == "auto", aid
    placed = [
        i["asset_id"]
        for g in ("instances", "override_instances")
        for i in manifest.get(g) or []
        if not i.get("generated_by")
    ]
    assert not adopted & set(placed)
    for aid in RETIRED:
        assert aid not in assets, aid
        assert not (VINTAGE.parent / "assets" / aid).exists(), aid
    # the nameplate, lantern and balcony railing stay hand-built props (P6c-3..5)
    for prop in ("ext_school_nameplate_sign", "ext_wall_lantern_vintage", "ext_balcony_railing_l2"):
        assert not assets[prop].get("generated_by"), prop


def test_facade_glazing_lines_up_with_the_rooms_behind_it() -> None:
    manifest = _vintage()
    plans = {p.environment: p for p in plan_environments(manifest)}
    envs = {e["id"]: e for e in manifest["environments"]}
    ext = _sash_spots(envs["ext"], plans["ext"])
    inside = _sash_spots(envs["cls"], plans["cls"]) + _sash_spots(envs["cor"], plans["cor"])
    ground = [s for s in inside if s[2] < 1.5]
    assert len(ground) == 10  # 4 classroom + 6 corridor ground-floor windows (R20: +4.8 m)
    for x, y, z in ground:
        # the interior sash sits right behind a facade opening ...
        upper = [s for s in ext if abs(s[1] - y) < 0.05 and abs(s[0] - x) < 0.4 and s[2] > 3.0]
        assert upper, (x, y)  # the bay exists (its first-floor sash is the facade's)
        assert abs(upper[0][2] - 3.6 - z) < 0.05, (x, y)
        # ... and the facade does not glaze that bay a second time
        assert not [s for s in ext if abs(s[1] - y) < 0.05 and abs(s[0] - x) < 0.4 and s[2] < 3.0]


def test_ground_is_lowered_under_the_floor_line() -> None:
    manifest = _vintage()
    envs = {e["id"]: e for e in manifest["environments"]}
    for k in ("ext", "wing", "annex", "yd", "st", "land"):
        assert envs[k]["origin_m"][2] == pytest.approx(-0.30), k
    assert envs["ext"]["params"]["floor_z"] == pytest.approx(0.30)  # classroom floor at 0
    hooks = (VINTAGE.parent / "lookdev_hooks.py").read_text(encoding="utf-8")
    assert "GROUND_Z = -0.30" in hooks


def test_vintage_exterior_assets_meet_their_camera_derived_budget() -> None:
    manifest = _vintage()
    assets = {a["id"]: a for a in manifest["assets"]}
    under = set(screen_budget_report(manifest)["under"])
    cache: dict = {}
    failures = []
    for env, plan in zip(manifest["environments"], plan_environments(manifest), strict=True):
        if env["id"] not in EXTERIOR:
            continue
        for part in plan.parts:
            aid = env.get("asset_ids", {}).get(part.part, f"{env['id']}_{part.part}")
            assert aid not in under, aid
            tier = effective_tier(assets[aid], manifest)
            slots = resolve_slots(env, part.roles)
            key = (part.piece, json.dumps(part.params, sort_keys=True), tuple(slots))
            if key not in cache:
                cache[key] = measure_piece(part.piece, part.params, part.roles, slots)
            budget = resolve_detail_budget({**assets[aid], "tier": tier}, manifest)
            issues = evaluate_detail_budget(cache[key]["metrics"], budget, label=aid)
            check_debt("test_vintage_exterior_kits", aid, issues, failures, tier)
    assert not failures, "\n".join(failures)


def test_vintage_lookdev_and_shot_specs_follow_the_migration() -> None:
    plan = plan_from_manifest_path(VINTAGE)
    assert plan["summary"]["errors"] == 0
    assert plan["summary"]["warnings"] == 0
    lookdev = json.loads((VINTAGE.parent / "lookdev.json").read_text(encoding="utf-8"))
    assert not set(RETIRED) & set(lookdev["rebuild_assets"])
    assert not [r for r in lookdev["assign"] if r["match"] in RETIRED]
    # the ground meadow keeps the old grass look instead of the courtyard concrete
    assert lookdev["materials"]["SLOT_GRASS_MEADOW"]["tex_stem"] == "foliage_sycamore_leaf"
    manifest = _vintage()
    ids = {a["id"] for a in manifest["assets"]}
    for cam in manifest["cameras"]:
        for el in (cam.get("shot_spec") or {}).get("elements", []):
            assert set(el.get("assets", [])) <= ids, (cam["id"], el["id"])


@pytest.mark.parametrize("scene", OTHER_KIT_SCENES)
def test_other_kit_scenes_did_not_change(scene: str) -> None:
    path = REPO / "scenes" / scene / "scene_manifest.json"
    manifest = json.loads(path.read_text(encoding="utf-8"))
    assert kit_stale_issues(manifest, path.parent) == []
    assert not expand_manifest(manifest, path.parent).changed
