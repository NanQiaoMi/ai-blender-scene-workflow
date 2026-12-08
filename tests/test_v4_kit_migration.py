"""P6a: demo_cozy_corner_v4 on the generic pipeline — planting kit, ``asset_ids`` adoption,
``scatter.exclude``, the procedural tea jar, and the scene's manifest / lookdev / shot_spec."""

from __future__ import annotations

import copy
import importlib.util
import json
from pathlib import Path

import pytest

from blender_lib.detail_metrics import evaluate_detail_budget, resolve_detail_budget
from blender_lib.kits import plan_environments
from blender_lib.kits.expand import expand_manifest, kit_stale_issues, plan_entries
from blender_lib.kits.measure import RecordingBMesh, measure
from blender_lib.kits.nature import grown_placement
from blender_lib.kits.planting import plan_planting
from blender_lib.lookdev_plan import plan_from_manifest_path
from blender_lib.screen_budget import effective_tier, screen_budget_report
from tests.detail_debt import check_debt
from tools.manifest_tool import validate_manifest
from tools.replicate import check_shot_specs

REPO = Path(__file__).resolve().parents[1]
V4 = REPO / "scenes" / "demo_cozy_corner_v4" / "scene_manifest.json"
SCHOOLYARD = REPO / "scenes" / "kit_demo_schoolyard" / "scene_manifest.json"


def _v4() -> dict:
    return json.loads(V4.read_text(encoding="utf-8"))


def _codes(plan) -> set[str]:
    return {i.code for i in plan.issues}


def _env(manifest: dict, env_id: str) -> dict:
    return next(e for e in manifest["environments"] if e["id"] == env_id)


# ---------------------------------------------------------------- planting kit


def _planting(items: list[dict]) -> dict:
    return {"id": "pl", "kit": "planting", "params": {"items": items}}


def test_planting_groups_identical_plants_into_one_asset_with_instances() -> None:
    plan = plan_planting(
        _planting(
            [
                {"piece": "shrub", "at": [0, 0], "size": 1.2, "seed": 3},
                {"piece": "shrub", "at": [2, 0], "size": 1.2, "seed": 3, "scale": 0.8},
                {"piece": "boulder", "at": [4, 1], "size": 0.9, "id": "rock"},
            ]
        )
    )
    assert not plan.issues
    assert [p.part for p in plan.parts] == ["shrub_1", "rock"]
    shrub = plan.parts[0]
    assert len(shrub.extra) == 1 and shrub.extra[0][2] == 0.8
    assert shrub.location == pytest.approx(
        grown_placement("shrub", shrub.params, 0.0, 0.0, 0.0, 0.0, 1.0, 0.05)
    )
    assert plan.parts[1].collection == "03_Props"


@pytest.mark.parametrize(
    "item",
    [
        {"piece": "palm", "at": [0, 0]},
        {"piece": "tree_broadleaf", "at": [0, 0], "height": 40},
        {"piece": "shrub", "at": [0, 0], "scale": 5},
        {"piece": "shrub", "at": [0, 0], "scale": 0.8},  # first of its kind is the asset
        {"piece": "boulder", "at": [0, 0], "id": "Bad-Id"},
    ],
)
def test_planting_rejects_bad_items(item: dict) -> None:
    assert "KIT_PARAM" in _codes(plan_planting(_planting([item])))


def test_planting_needs_items() -> None:
    assert "KIT_PARAM" in _codes(plan_planting({"id": "pl", "kit": "planting", "params": {}}))


# ---------------------------------------------------------------- asset_ids adoption


def test_asset_ids_maps_parts_onto_existing_ids() -> None:
    manifest = _v4()
    assets, _inst, texts, issues = plan_entries(manifest)
    assert not [i for i in issues if i.code == "KIT_ID_INVALID"]
    ids = {a["id"] for a in assets}
    assert "courtyard_tree_v4" in ids and "yardtree_tree" not in ids
    assert "courtyard_tree_v4" in texts


def test_asset_ids_with_an_unknown_part_is_reported() -> None:
    manifest = _v4()
    _env(manifest, "yardtree")["asset_ids"] = {"tree": "courtyard_tree_v4", "bush": "x_bush"}
    _a, _i, _t, issues = plan_entries(manifest)
    assert any(i.code == "KIT_ID_INVALID" and "bush" in i.message for i in issues)


def test_asset_ids_colliding_with_another_part_is_reported() -> None:
    manifest = _v4()
    _env(manifest, "yardtree")["asset_ids"] = {"tree": "ave_lamp"}
    res = expand_manifest(manifest, V4.parent)
    assert any(i.code == "KIT_ID_INVALID" and "planned twice" in i.message for i in res.issues)


def test_adopted_hand_made_asset_keeps_its_user_fields() -> None:
    manifest = _v4()
    tree = next(a for a in manifest["assets"] if a["id"] == "courtyard_tree_v4")
    # Turn the adopted entry back into a hand-made one: the kit takes it over again.
    tree.pop("generated_by", None)
    tree["tier"] = "hero"
    tree["description"] = "hand note"
    res = expand_manifest(manifest, V4.parent)
    assert not res.errors()
    out = next(a for a in res.manifest["assets"] if a["id"] == "courtyard_tree_v4")
    assert out["generated_by"]["environment"] == "yardtree"
    assert out["tier"] == "hero" and out["description"] == "hand note"
    assert any("asset_ids" in w for w in res.warnings)


def test_unmapped_hand_made_id_is_still_a_conflict() -> None:
    manifest = _v4()
    _env(manifest, "yardtree").pop("asset_ids")
    manifest["assets"].append(
        {**copy.deepcopy(manifest["assets"][0]), "id": "yardtree_tree", "generated_by": None}
    )
    res = expand_manifest(manifest, V4.parent)
    assert "yardtree_tree" in res.conflicts


# ---------------------------------------------------------------- scatter.exclude


def test_forest_keeps_out_of_scatter_exclude_rects() -> None:
    plans = {p.environment: p for p in plan_environments(_v4())}
    land = plans["land"]
    assert not land.issues
    rects = _env(_v4(), "land")["params"]["scatter"]["exclude"]
    trees = [p for p in land.parts if p.piece != "terrain"]
    assert trees
    for part in trees:
        locs = [part.location] + [e[0] for e in part.extra]
        for x, y, _z in locs:
            for x0, y0, x1, y1 in rects:
                assert not (x0 < x < x1 and y0 < y < y1), (part.part, x, y)


@pytest.mark.parametrize("rect", [[1, 2, 3], [5, 0, 1, 4], ["a", 0, 1, 1]])
def test_bad_scatter_exclude_is_reported(rect: list) -> None:
    manifest = _v4()
    _env(manifest, "land")["params"]["scatter"]["exclude"] = [rect]
    plans = {p.environment: p for p in plan_environments(manifest)}
    assert "KIT_PARAM" in _codes(plans["land"])


# ---------------------------------------------------------------- procedural tea jar


def _load_jar():
    path = V4.parent / "assets" / "ceramic_tea_jar_hero" / "build.py"
    spec = importlib.util.spec_from_file_location("v4_jar_build", path)
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


def test_tea_jar_builds_offline_within_size_and_meets_its_budget() -> None:
    jar = _load_jar()
    bm = RecordingBMesh()
    for step in (jar._body, jar._glaze_stop, jar._drips, jar._lugs, jar._lid):
        step(bm)
    lo, hi = bm.bounds()
    size = [hi[i] - lo[i] for i in range(3)]
    assert lo[2] == pytest.approx(0.0, abs=1e-6)
    assert abs((hi[0] + lo[0]) / 2) < 0.01 and abs((hi[1] + lo[1]) / 2) < 0.01
    assert size[0] <= 0.25 + 0.01 and size[1] <= 0.25 + 0.01 and size[2] <= 0.30 + 0.01
    assert len(bm.faces) >= 2000

    manifest = _v4()
    asset = next(a for a in manifest["assets"] if a["id"] == "ceramic_tea_jar_hero")
    assert asset.get("tier") == "auto"
    tier = effective_tier(asset, manifest)
    budget = resolve_detail_budget({**asset, "tier": tier}, manifest, scene_dir=V4.parent)
    issues = evaluate_detail_budget(measure(bm, jar.SLOTS), budget, label=asset["id"])
    failures: list[str] = []
    check_debt("test_v4_kit_migration.jar", asset["id"], issues, failures)
    assert not failures, "\n".join(failures)


# ---------------------------------------------------------------- the v4 scene


def test_v4_manifest_is_valid_current_and_within_screen_budget() -> None:
    assert validate_manifest(V4) == []
    manifest = _v4()
    assert kit_stale_issues(manifest, V4.parent) == []
    assert not expand_manifest(manifest, V4.parent).changed
    assert screen_budget_report(manifest)["under"] == []
    for a in manifest["assets"]:
        if a.get("generated_by"):
            assert (V4.parent / "assets" / a["id"] / "build.py").is_file(), a["id"]


def test_v4_lookdev_plan_has_no_errors_and_every_slot_is_built() -> None:
    plan = plan_from_manifest_path(V4)
    assert plan["summary"]["errors"] == 0
    assert plan["summary"]["warnings"] == 0
    lookdev = json.loads((V4.parent / "lookdev.json").read_text(encoding="utf-8"))
    assert (V4.parent / lookdev["hooks"]).is_file()
    used = {s for a in _v4()["assets"] for s in a.get("material_slots") or []}
    assert used <= set(lookdev["materials"])


def test_v4_hooks_define_every_builder_lookdev_names() -> None:
    src = (V4.parent / "lookdev_hooks.py").read_text(encoding="utf-8")
    lookdev = json.loads((V4.parent / "lookdev.json").read_text(encoding="utf-8"))
    builders = {m["builder"] for m in lookdev["materials"].values() if m["kind"] == "hook"}
    for name in builders:
        assert f"def build_{name}(" in src, name
    for hook in ("after_assembly", "after_lookdev", "before_mood"):
        assert f"def {hook}(" in src, hook


def test_v4_shot_spec_is_clean_and_targets_real_assets() -> None:
    manifest = _v4()
    findings = check_shot_specs(manifest, V4.parent)
    assert not [f for f in findings if f["level"] == "error"], findings
    cam = next(c for c in manifest["cameras"] if c["id"] == "Cam_01_Kiosk")
    ids = {a["id"] for a in manifest["assets"]}
    elements = cam["shot_spec"]["elements"]
    assert sum(e["priority"] == "P0" for e in elements) >= 4
    for e in elements:
        assert set(e["assets"]) <= ids, e["id"]
        if e["priority"] in ("P0", "P1"):
            assert e["craft"], e["id"]


def test_v4_kit_assets_meet_their_camera_derived_budget() -> None:
    from blender_lib.kits.measure import measure_piece
    from blender_lib.kits.model import resolve_slots

    manifest = _v4()
    assets = {a["id"]: a for a in manifest["assets"]}
    failures = []
    for env, plan in zip(manifest["environments"], plan_environments(manifest), strict=True):
        for part in plan.parts:
            aid = (env.get("asset_ids") or {}).get(part.part) or f"{env['id']}_{part.part}"
            asset = assets[aid]
            tier = effective_tier(asset, manifest)
            m = measure_piece(part.piece, part.params, part.roles, resolve_slots(env, part.roles))
            budget = resolve_detail_budget({**asset, "tier": tier}, manifest)
            issues = evaluate_detail_budget(m["metrics"], budget, label=aid)
            check_debt("test_v4_kit_migration", aid, issues, failures, tier)
    assert not failures, "\n".join(failures)
