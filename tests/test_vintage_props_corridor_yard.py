"""P6c-3: the vintage corridor / facade / yard props rebuilt on ``craft_kit`` + the gate sign.

Each prop's ``build.py`` declares ``PARTS`` whose step functions only call ``craft_kit``, so the
same geometry is recorded offline here (``RecordingBMesh``) and checked against the manifest:
size = ``dimensions_m``, origin at the bottom centre, the camera-derived detail budget met at the
effective tier, slot order / child names / pivots still what ``lookdev.json`` and the animation
hooks expect. The yard kit gate grows an overhead ``sign`` arch whose two plaque boards are child
objects again, so the ``site_main_iron_gate_Sign`` / ``_SignBack`` decals have a face to land on.
"""

from __future__ import annotations

import ast
import importlib.util
import json
from functools import cache
from pathlib import Path

import pytest

from blender_lib.detail_metrics import evaluate_detail_budget, resolve_detail_budget
from blender_lib.kits import plan_environments
from blender_lib.kits.expand import expand_manifest, kit_stale_issues
from blender_lib.kits.measure import RecordingBMesh, measure_piece
from blender_lib.kits.pieces import piece_children
from blender_lib.screen_budget import effective_tier, screen_budget_report
from tests.detail_debt import check_debt

REPO = Path(__file__).resolve().parents[1]
SCENE = REPO / "scenes" / "vintage_old_school"
VINTAGE = SCENE / "scene_manifest.json"

CORRIDOR = (
    "arch_staircase_flight",
    "arch_stair_wood_handrail",
    "arch_corridor_exit_double_door",
    "prop_ceramic_wash_trough",
    "prop_trophy_notice_cabinet",
    "prop_vintage_school_bell",
    "prop_corridor_coat_hooks",
    "prop_fire_extinguisher_box",
    "prop_corridor_cage_lamp",
    "prop_corridor_bench_wait",
)
FACADE = ("ext_school_nameplate_sign", "ext_wall_lantern_vintage", "ext_balcony_railing_l2")
YARD = (
    "yard_flagpole_and_flag",
    "yard_bicycle_shed",
    "yard_vintage_bicycle",
    "yard_wooden_bench",
    "yard_notice_kiosk",
    "yard_vintage_lamppost",
    "yard_basketball_hoop",
    "yard_playground_swing",
    "yard_outdoor_faucet_post",
    "yard_trash_bin_vintage",
    "yard_pingpong_table_concrete",
    "yard_guard_booth_small",
)
PROPS = CORRIDOR + FACADE + YARD
PIVOTS = {
    "arch_corridor_exit_double_door": {"PIVOT_DOOR_HINGE"},
    "yard_vintage_bicycle": {"PIVOT_BIKE_HANDLE"},
    "yard_playground_swing": {"PIVOT_SWING_SEAT_L", "PIVOT_SWING_SEAT_R"},
}
CHILDREN = {
    "prop_fire_extinguisher_box": {"Sign", "Glass"},
    "ext_school_nameplate_sign": {"Face"},
    "yard_flagpole_and_flag": {"Flag"},
    "yard_notice_kiosk": {"Board", "BoardBack"},
    "yard_playground_swing": {"PIVOT_SWING_SEAT_L", "PIVOT_SWING_SEAT_R"},
}
GATE_SIGN = {"width": 3.38, "height": 0.67, "rise": 0.45}


@cache
def _manifest() -> dict:
    return json.loads(VINTAGE.read_text(encoding="utf-8"))


@cache
def _lookdev() -> dict:
    return json.loads((SCENE / "lookdev.json").read_text(encoding="utf-8"))


@cache
def _module(aid: str):
    spec = importlib.util.spec_from_file_location(
        f"p6c3_{aid}", SCENE / "assets" / aid / "build.py"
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
    tree = ast.parse(src)
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported |= {a.name for a in node.names}
        elif isinstance(node, ast.ImportFrom):
            imported.add(node.module or "")
    assert not imported & {"bpy", "bmesh", "mathutils", "blender_lib.geo_primitives"}, imported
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
    # origin within the footprint (lamp arms / flags hang off-centre on purpose)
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
    check_debt("test_vintage_props_corridor_yard", aid, issues, failures, tier)
    assert not failures, "\n".join(failures)


@pytest.mark.parametrize("aid", PROPS)
def test_prop_keeps_its_children_pivots_and_slot_order(aid: str) -> None:
    mod = _module(aid)
    suffixes = {p.suffix for p in mod.PARTS if p.suffix}
    assert suffixes == CHILDREN.get(aid, set())
    assert {pv.name for pv in getattr(mod, "PIVOTS", ())} == PIVOTS.get(aid, set())
    for p in mod.PARTS:
        assert not p.pivot or p.pivot in PIVOTS[aid]
    used: list[str] = []
    for p in mod.PARTS:
        for slot in p.slots:
            if slot not in used:
                used.append(slot)
    assert _asset(aid)["material_slots"] == used  # the manifest lists every slot the build uses


def _excluded(name: str, rule: dict) -> bool:
    return any(name.startswith(e) for e in rule.get("exclude", ()))


@pytest.mark.parametrize("aid", PROPS)
def test_lookdev_rules_still_land_on_the_rebuilt_parts(aid: str) -> None:
    names = _names(aid)
    rules = [
        r for r in _lookdev()["assign"] if r["match"].startswith(aid) or aid.startswith(r["match"])
    ]
    for rule in rules:
        hits = [(n, s) for n, s in names if n.startswith(rule["match"]) and not _excluded(n, rule)]
        assert hits, rule
        for n, slots in hits:
            if len(slots) >= rule.get("min_slots", 0):
                assert rule["index"] < len(slots), (n, rule)
        # the rule was written for the root (or a named child): it must still apply there
        assert any(len(s) >= rule.get("min_slots", 0) for _, s in hits), rule
    for decal in _lookdev()["decals"]:
        if decal["match"].startswith(aid + "_"):
            assert any(n == decal["match"] for n, _ in names), decal["match"]


def test_coat_hooks_moved_onto_its_rail_height() -> None:
    loc = _asset("prop_corridor_coat_hooks")["transform"]["location_m"]
    assert loc[2] == pytest.approx(1.09)


# ------------------------------------------------------------------ gate sign


def _yard_env(sign) -> dict:
    gate = {"side": "south", "at": 0.0, "width": 5.4}
    if sign is not None:
        gate["sign"] = sign
    return {
        "id": "y",
        "kit": "yard",
        "origin_m": [0.0, 0.0, 0.0],
        "params": {"width": 20.0, "depth": 12.0, "wall": {"height": 2.35, "gate": gate}},
    }


def _gate(sign):
    (plan,) = plan_environments({"environments": [_yard_env(sign)]})
    return plan, next(p for p in plan.parts if p.part == "gate")


def test_gate_without_sign_is_unchanged() -> None:
    plan, gate = _gate(None)
    assert set(gate.params) == {"width", "height"}
    assert piece_children("gate", gate.params) == []
    assert not plan.issues


def test_gate_sign_builds_an_arch_and_two_plaque_children() -> None:
    plan, gate = _gate(GATE_SIGN)
    assert not plan.issues
    assert gate.params["sign"] == GATE_SIGN
    plain = measure_piece("gate", {"width": 5.36, "height": 2.55}, ["iron"], ["SLOT_METAL_IRON"])
    signed = measure_piece("gate", gate.params, ["iron"], ["SLOT_METAL_IRON"])
    assert signed["size"][2] > plain["size"][2] + 1.2  # the arch stands well above the leaves
    assert signed["size"][0] <= gate.params["width"] + 0.2  # bites into the piers, no further
    assert signed["metrics"]["polys"] > plain["metrics"]["polys"]
    kids = dict(piece_children("gate", gate.params))
    assert set(kids) == {"Sign", "SignBack"}
    lo_a, hi_a = signed["lo"], signed["hi"]
    ys = {}
    for suffix, step in kids.items():
        bm = RecordingBMesh()
        step(bm)
        lo, hi = bm.bounds()
        assert hi[0] - lo[0] == pytest.approx(GATE_SIGN["width"], abs=0.002)
        assert hi[2] - lo[2] == pytest.approx(GATE_SIGN["height"], abs=0.002)
        assert lo[2] > gate.params["height"]  # above the gate leaves
        assert all(lo_a[i] <= lo[i] and hi[i] <= hi_a[i] for i in range(3))  # inside the arch
        ys[suffix] = (lo[1] + hi[1]) / 2
    assert ys["Sign"] > 0 > ys["SignBack"]  # Sign on local +Y = outward (the street)


@pytest.mark.parametrize(
    "sign", [{"width": 5.2}, {"height": 0.1}, {"rise": 2.0}], ids=["wide", "low", "rise"]
)
def test_gate_sign_is_range_checked(sign: dict) -> None:
    plan, _ = _gate(sign)
    assert "KIT_PARAM" in {i.code for i in plan.issues}


def test_vintage_gate_carries_the_school_sign() -> None:
    manifest = _manifest()
    env = next(e for e in manifest["environments"] if e["id"] == "yd")
    assert env["params"]["wall"]["gate"]["sign"] == GATE_SIGN
    gate = _asset("site_main_iron_gate")
    assert any(s["name"] == "sign_arch" for s in gate["subparts"])
    build = (SCENE / "assets" / "site_main_iron_gate" / "build.py").read_text(encoding="utf-8")
    assert '"sign"' in build
    decals = {d["match"]: d for d in _lookdev()["decals"]}
    # the kit gate is rotated 180 deg with its wall: the street board reads through flip_x
    assert decals["site_main_iron_gate_Sign"].get("flip_x") is True
    assert not decals["site_main_iron_gate_SignBack"].get("flip_x", False)
    assert kit_stale_issues(manifest, SCENE) == []
    assert not expand_manifest(manifest, SCENE).changed
