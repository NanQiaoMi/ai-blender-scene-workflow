"""P4b-1 outdoor kits (facade + yard): planners, offline budgets, demo scene (no Blender)."""

from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from blender_lib.detail_metrics import evaluate_detail_budget, resolve_detail_budget
from blender_lib.kits import plan_environment, plan_environments
from blender_lib.kits.expand import kit_stale_issues
from blender_lib.kits.measure import measure_piece
from blender_lib.kits.model import capped_tier, resolve_slots
from blender_lib.screen_budget import effective_tier, screen_budget_report
from tests.detail_debt import check_debt
from tools.manifest_tool import validate_manifest

REPO = Path(__file__).resolve().parents[1]
DEMO = REPO / "scenes" / "kit_demo_schoolyard" / "scene_manifest.json"


def _manifest() -> dict:
    return json.loads(DEMO.read_text(encoding="utf-8"))


def _env(manifest: dict, env_id: str) -> dict:
    return next(e for e in manifest["environments"] if e["id"] == env_id)


def _codes(plan) -> set[str]:
    return {i.code for i in plan.issues}


# ---------------------------------------------------------------- planners


def test_demo_plans_are_clean() -> None:
    for plan in plan_environments(_manifest()):
        assert plan.issues == [], plan.environment


def test_tier_cap_never_overrides_auto() -> None:
    assert capped_tier("hero", "mid") == "mid"
    assert capped_tier("mid", "small") == "small"
    assert capped_tier("small", "mid") == "small"
    assert capped_tier("hero", None) == "hero"
    # "auto" is decided by the cameras, so caps do not apply to it.
    assert capped_tier("auto", "mid") == "auto"


def test_yard_walls_of_the_same_run_are_deduped() -> None:
    yard = plan_environment(_env(_manifest(), "yard"))
    walls = [p for p in yard.parts if p.piece == "yard_wall"]
    # The gated south wall is its own part; east and west share one asset.
    assert sorted(p.part for p in walls) == ["wall_east", "wall_south"]
    east = next(p for p in walls if p.part == "wall_east")
    assert len(east.extra) == 1
    gate = next(p for p in yard.parts if p.piece == "gate")
    assert gate.size[0] == pytest.approx(2.4 - 2 * 0.02, abs=1e-6)


@pytest.mark.parametrize(
    ("patch", "code"),
    [
        ({"paths": [{"from": [-4.5, -6.0], "to": [-2.0, 3.0], "width": 1.8}]}, "KIT_PATH"),
        ({"paths": [{"from": [-4.5, -6.0], "to": [-4.5, -5.5], "width": 1.8}]}, "KIT_PATH"),
        ({"paths": [{"from": [-4.5, -6.0], "to": [-4.5, 9.0], "width": 1.8}]}, "KIT_PATH"),
        ({"paths": [{"from": [-10.0, -3.0], "to": [-10.0, 3.0], "width": 1.2}]}, "KIT_PATH"),
        ({"paths": [{"from": [6.0, -6.0], "to": [6.0, 0.0], "width": 1.2}]}, "KIT_PATH"),
        ({"wall": {"height": 4.0}}, "KIT_PARAM"),
        ({"wall": {"height": 1.6, "sides": ["east"], "gate": {"side": "south"}}}, "KIT_PARAM"),
        (
            {"wall": {"height": 1.6, "gate": {"side": "south", "at": 12.5, "width": 2.4}}},
            "KIT_PARAM",
        ),
        ({"beds": [{"at": [0.0, 0.0], "size": [0.4, 1.2]}]}, "KIT_PARAM"),
        ({"beds": [{"at": [12.5, 0.0], "size": [3.0, 1.2]}]}, "KIT_PARAM"),
    ],
)
def test_yard_validation_codes(patch: dict, code: str) -> None:
    env = copy.deepcopy(_env(_manifest(), "yard"))
    env["params"].update(patch)
    assert code in _codes(plan_environment(env))


def test_facade_step_rise_and_pier_codes() -> None:
    sch = copy.deepcopy(_env(_manifest(), "sch"))
    sch["params"]["entrance"]["risers"] = 1
    assert "KIT_STEP_RISE" in _codes(plan_environment(sch))
    sch = copy.deepcopy(_env(_manifest(), "sch"))
    sch["params"]["sides"]["east"] = {"bays": 3, "window": {"width": 2.8}}
    assert "KIT_PIER" in _codes(plan_environment(sch))


def test_environments_overlapping_on_the_ground_are_reported() -> None:
    manifest = _manifest()
    _env(manifest, "yard")["origin_m"] = [0.0, -9.0, 0.0]
    plans = {p.environment: p for p in plan_environments(manifest)}
    assert "KIT_ENV_OVERLAP" in _codes(plans["sch"])
    # Rotating the yard about its own origin still collides with the building.
    manifest = _manifest()
    _env(manifest, "yard")["rotation_deg_z"] = 90
    plans = {p.environment: p for p in plan_environments(manifest)}
    assert "KIT_ENV_OVERLAP" in _codes(plans["sch"])


# ---------------------------------------------------------------- offline geometry


@pytest.fixture(scope="module")
def measured() -> dict[str, tuple]:
    manifest = _manifest()
    assets = {a["id"]: a for a in manifest["assets"]}
    out = {}
    for env, plan in zip(manifest["environments"], plan_environments(manifest), strict=True):
        for p in plan.parts:
            aid = f"{env['id']}_{p.part}"
            slots = resolve_slots(env, p.roles)
            out[aid] = (p, assets[aid], measure_piece(p.piece, p.params, p.roles, slots))
    return out


def test_outdoor_pieces_are_bottom_centred(measured) -> None:
    for aid, (_p, _a, m) in measured.items():
        cx, cy, z0 = m["bottom_center"]
        assert abs(cx) <= 0.05 and abs(cy) <= 0.05, aid
        assert z0 == pytest.approx(0.0, abs=1e-6), aid


def test_outdoor_piece_sizes_match_the_plan(measured) -> None:
    for aid, (p, _a, m) in measured.items():
        if p.piece in ("yard_wall", "lawn", "path", "flowerbed", "drain", "gate", "facade_wall"):
            assert m["size"][0] == pytest.approx(p.size[0], abs=0.02), aid
            assert m["size"][2] == pytest.approx(p.size[2], abs=0.02), aid


def test_demo_assets_meet_their_camera_derived_budget(measured) -> None:
    manifest = _manifest()
    failures = []
    for aid, (_p, asset, m) in measured.items():
        tier = effective_tier(asset, manifest)
        budget = resolve_detail_budget({**asset, "tier": tier}, manifest)
        issues = evaluate_detail_budget(m["metrics"], budget, label=aid)
        check_debt("test_env_kits_outdoor", aid, issues, failures, tier)
    assert not failures, "\n".join(failures)


# ---------------------------------------------------------------- demo scene


def test_schoolyard_demo_is_valid_current_and_within_screen_budget() -> None:
    assert validate_manifest(DEMO) == []
    manifest = _manifest()
    assert kit_stale_issues(manifest, DEMO.parent) == []
    gen = [a for a in manifest["assets"] if a.get("generated_by")]
    assert len(gen) == len(manifest["assets"])
    assert all((DEMO.parent / "assets" / a["id"] / "build.py").is_file() for a in gen)
    rep = screen_budget_report(manifest)
    assert rep["under"] == []
