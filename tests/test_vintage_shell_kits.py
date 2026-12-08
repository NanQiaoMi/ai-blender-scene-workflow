"""P6c-1: the vintage classroom + corridor shell moved onto the room / corridor kits.

Covers the kit additions it needed (open casements, cast-iron radiators, ``min_pier``) and the
migrated manifest (old ids kept through ``asset_ids``, per-bay copies deleted, budgets met)."""

from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from blender_lib.detail_metrics import (
    DEFAULT_TIER_BUDGETS,
    evaluate_detail_budget,
    resolve_detail_budget,
)
from blender_lib.kits import plan_environments
from blender_lib.kits.expand import expand_manifest, kit_stale_issues
from blender_lib.kits.measure import measure_piece
from blender_lib.kits.model import resolve_slots
from blender_lib.kits.pieces import radiator_size
from blender_lib.screen_budget import effective_tier, screen_budget_report
from tests.detail_debt import check_debt
from tools.manifest_tool import validate_manifest

REPO = Path(__file__).resolve().parents[1]
VINTAGE = REPO / "scenes" / "vintage_old_school" / "scene_manifest.json"
KIT_DEMO = REPO / "scenes" / "kit_demo_classroom" / "scene_manifest.json"
SHELL = ("cls", "cor")


def _room(west: dict | None = None, **params) -> dict:
    return {
        "id": "r",
        "kit": "room",
        "origin_m": [0.0, 0.0, 0.0],
        "params": {
            "width": 7.2,
            "depth": 9.6,
            "height": 3.6,
            "walls": {"east": {"none": True}, "west": west or {}},
            **params,
        },
    }


def _west(**extra) -> dict:
    return {"openings": [{"kind": "window", "at": y} for y in (-3.6, -1.2, 1.2, 3.6)], **extra}


def plan_enclosure(env: dict):
    (plan,) = plan_environments({"environments": [env]})
    return plan


def _codes(plan) -> set[str]:
    return {i.code for i in plan.issues}


def _slots(roles) -> list[str]:
    return [f"S{i}" for i in range(len(roles))]


# ---------------------------------------------------------------- min_pier


def test_tight_end_piers_need_a_lower_min_pier() -> None:
    assert "KIT_PIER" in _codes(plan_enclosure(_room(_west())))
    assert not plan_enclosure(_room(_west(), min_pier=0.15)).issues


@pytest.mark.parametrize("value", [0.05, 1.5])
def test_min_pier_is_range_checked(value: float) -> None:
    assert "KIT_PARAM" in _codes(plan_enclosure(_room(_west(), min_pier=value)))


# ---------------------------------------------------------------- open casement


def test_open_casement_is_its_own_part_and_keeps_the_closed_one() -> None:
    west = _west()
    west["openings"][2]["open_deg"] = 36.0
    plan = plan_enclosure(_room(west, min_pier=0.15))
    assert not plan.issues
    parts = {p.part: p for p in plan.parts}
    closed, opened = parts["sash_1740x1740"], parts["sash_1740x1740_o36"]
    assert len(closed.extra) == 2  # the other three windows share the closed sash
    assert "open_deg" not in closed.params and opened.params["open_deg"] == 36.0
    m = measure_piece(opened.piece, opened.params, opened.roles, _slots(opened.roles))
    assert m["size"] == pytest.approx(opened.size, abs=0.01)
    assert m["size"][1] > 0.5  # the leaves swing out of the wall plane
    issues = evaluate_detail_budget(m["metrics"], DEFAULT_TIER_BUDGETS["hero"], label="open")
    assert issues == [], issues


@pytest.mark.parametrize("deg", [-5.0, 130.0])
def test_open_deg_is_range_checked(deg: float) -> None:
    west = _west()
    west["openings"][0]["open_deg"] = deg
    assert "KIT_PARAM" in _codes(plan_enclosure(_room(west, min_pier=0.15)))


def test_inward_casement_swings_into_the_room() -> None:
    west = _west()
    west["openings"][2] |= {"open_deg": 85.0, "swing": "in"}
    plan = plan_enclosure(_room(west, min_pier=0.15))
    assert not plan.issues
    parts = {p.part: p for p in plan.parts}
    opened = parts["sash_1740x1740_i85"]
    assert opened.params["swing"] == "in" and opened.params["open_deg"] == 85.0
    m = measure_piece(opened.piece, opened.params, opened.roles, _slots(opened.roles))
    out = _west()
    out["openings"][2]["open_deg"] = 85.0
    out_parts = plan_enclosure(_room(out, min_pier=0.15)).parts
    (outward,) = [p for p in out_parts if p.part == "sash_1740x1740_o85"]
    mo = measure_piece(outward.piece, outward.params, outward.roles, _slots(outward.roles))
    # Same leaves, mirrored about the wall plane: inward reaches -Y (room), outward +Y.
    assert m["size"] == pytest.approx(opened.size, abs=0.01)
    assert m["lo"][1] < -0.75 and m["hi"][1] < 0.1
    assert mo["hi"][1] > 0.75 and mo["lo"][1] > -0.1
    issues = evaluate_detail_budget(m["metrics"], DEFAULT_TIER_BUDGETS["hero"], label="in")
    assert issues == [], issues


@pytest.mark.parametrize(("swing", "deg"), [("in", 95.0), ("sideways", 30.0)])
def test_inward_swing_is_checked(swing: str, deg: float) -> None:
    west = _west()
    west["openings"][0] |= {"open_deg": deg, "swing": swing}
    assert "KIT_PARAM" in _codes(plan_enclosure(_room(west, min_pier=0.15)))


# ---------------------------------------------------------------- radiators


def test_radiators_sit_under_their_windows_and_meet_the_hero_budget() -> None:
    plan = plan_enclosure(_room(_west(radiators={"at": [-1.2, 1.2]}), min_pier=0.15))
    assert not plan.issues
    (rad,) = [p for p in plan.parts if p.piece == "radiator"]
    assert rad.size == pytest.approx(radiator_size(1.35, 0.80))
    spots = [rad.location, *(e[0] for e in rad.extra)]
    assert sorted(round(s[1], 3) for s in spots) == [-1.2, 1.2]
    assert all(s[0] > -3.6 + 0.12 and s[2] == 0.0 for s in spots)  # room side of the west wall
    m = measure_piece(rad.piece, rad.params, rad.roles, _slots(rad.roles))
    cx, cy, z0 = m["bottom_center"]
    assert abs(cx) <= 0.01 and z0 == pytest.approx(0.0, abs=1e-6)
    assert m["size"] == pytest.approx(rad.size, abs=0.01)
    assert m["metrics"]["polys"] <= 25000
    issues = evaluate_detail_budget(m["metrics"], DEFAULT_TIER_BUDGETS["hero"], label="rad")
    assert issues == [], issues


def test_radiators_default_to_every_window() -> None:
    plan = plan_enclosure(_room(_west(radiators=True), min_pier=0.15))
    (rad,) = [p for p in plan.parts if p.piece == "radiator"]
    assert 1 + len(rad.extra) == 4


@pytest.mark.parametrize(
    ("radiators", "code"),
    [
        ({"at": [0.0], "length": 0.2}, "KIT_PARAM"),
        ({"at": [0.0], "height": 1.5}, "KIT_PARAM"),
        ({"at": [-1.2], "height": 0.84}, "KIT_OPENING_OVERLAP"),  # top clashes with the sill
    ],
)
def test_radiator_validation_codes(radiators: dict, code: str) -> None:
    plan = plan_enclosure(_room(_west(radiators=radiators), min_pier=0.15))
    assert code in _codes(plan)


# ---------------------------------------------------------------- the vintage scene


def _vintage() -> dict:
    return json.loads(VINTAGE.read_text(encoding="utf-8"))


def test_vintage_shell_is_kit_built_and_current() -> None:
    assert validate_manifest(VINTAGE) == []
    manifest = _vintage()
    assert [e["id"] for e in manifest["environments"]][:2] == list(SHELL)
    assert kit_stale_issues(manifest, VINTAGE.parent) == []
    assert not expand_manifest(copy.deepcopy(manifest), VINTAGE.parent).changed


def test_vintage_keeps_its_old_ids_and_drops_the_per_bay_copies() -> None:
    manifest = _vintage()
    assets = {a["id"]: a for a in manifest["assets"]}
    shell = [e for e in manifest["environments"] if e["id"] in SHELL]
    adopted = {v for e in shell for v in e["asset_ids"].values()}
    assert {
        "arch_wall_window_bay_frame",
        "arch_casement_window_sash",
        "arch_cast_iron_radiator",
        "arch_transom_hopper_window",
        "arch_classroom_door_leaf",
        "arch_corridor_outer_window_wall",
    } <= adopted
    for aid in adopted:
        assert assets[aid]["generated_by"]["kit"] in ("room", "corridor"), aid
        assert assets[aid]["tier"] == "auto", aid
    # only the kit places them now: the hand-placed per-bay copies are gone
    placed = [
        i["asset_id"]
        for g in ("instances", "override_instances")
        for i in manifest.get(g) or []
        if not i.get("generated_by")
    ]
    assert not adopted & set(placed)
    rads = [i for i in manifest["instances"] if i["asset_id"] == "arch_cast_iron_radiator"]
    assert [i["generated_by"]["environment"] for i in rads] == ["cls"]
    assert "arch_classroom_door_frame" not in assets
    assert not (VINTAGE.parent / "assets" / "arch_classroom_door_frame").exists()
    # the blackboard, dais and corridor exit door stay hand-built props
    for prop in ("furn_chalkboard_framed", "arch_teacher_dais_steps"):
        assert not assets[prop].get("generated_by"), prop
    assert not assets["arch_corridor_exit_double_door"].get("generated_by")


def test_vintage_shell_assets_meet_their_camera_derived_budget() -> None:
    manifest = _vintage()
    assets = {a["id"]: a for a in manifest["assets"]}
    under = set(screen_budget_report(manifest)["under"])
    failures = []
    for env, plan in zip(manifest["environments"], plan_environments(manifest), strict=True):
        assert not plan.issues, plan.issues
        if env["id"] not in SHELL:  # the exterior is covered by test_vintage_exterior_kits
            continue
        for part in plan.parts:
            aid = env.get("asset_ids", {}).get(part.part, f"{env['id']}_{part.part}")
            assert aid not in under, aid
            tier = effective_tier(assets[aid], manifest)
            slots = resolve_slots(env, part.roles)
            m = measure_piece(part.piece, part.params, part.roles, slots)
            budget = resolve_detail_budget({**assets[aid], "tier": tier}, manifest)
            issues = evaluate_detail_budget(m["metrics"], budget, label=aid)
            check_debt("test_vintage_shell_kits", aid, issues, failures, tier)
    assert not failures, "\n".join(failures)


def test_vintage_shell_uses_the_vintage_slots() -> None:
    manifest = _vintage()
    used = {
        s
        for env, plan in zip(manifest["environments"], plan_environments(manifest), strict=True)
        if env["id"] in SHELL
        for part in plan.parts
        for s in resolve_slots(env, part.roles)
    }
    assert {"SLOT_DADO_GREEN", "SLOT_WOOD_DESK", "SLOT_METAL_IRON"} <= used
    assert not {"SLOT_DADO_PAINT", "SLOT_WOOD_TRIM", "SLOT_CEILING_PLASTER"} & used
    lookdev = json.loads((VINTAGE.parent / "lookdev.json").read_text(encoding="utf-8"))
    missing = used - set(lookdev["materials"])
    assert missing <= {"SLOT_GLASS_CLEAR"}, missing
    assert lookdev["materials"]["SLOT_METAL_IRON"]["metallic"] == 0.0
    assert "SLOT_METAL_IRON" not in lookdev["standards"]["exceptions"]


def test_kit_demo_classroom_did_not_change() -> None:
    manifest = json.loads(KIT_DEMO.read_text(encoding="utf-8"))
    assert kit_stale_issues(manifest, KIT_DEMO.parent) == []
    assert not expand_manifest(manifest, KIT_DEMO.parent).changed
