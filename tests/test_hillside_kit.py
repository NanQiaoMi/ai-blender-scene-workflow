"""P6b: the hillside kit (stone stairs, retaining wall, paifang, lanterns, approach walk), the
terrain ``raise`` terraces it asks for, and the hillside_approach scene built from kits."""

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
from blender_lib.kits.facade import facade_footprints, plan_facade
from blender_lib.kits.hillside import hillside_layout, hillside_raise, plan_hillside
from blender_lib.kits.measure import measure_piece
from blender_lib.kits.model import resolve_slots, rot_z
from blender_lib.kits.nature import _base_height, terrain_height
from blender_lib.lookdev_plan import plan_from_manifest_path
from blender_lib.screen_budget import effective_tier, screen_budget_report
from tests.detail_debt import check_debt
from tools.manifest_tool import validate_manifest

REPO = Path(__file__).resolve().parents[1]
SCENE = REPO / "scenes" / "hillside_approach" / "scene_manifest.json"
SCHOOLYARD = REPO / "scenes" / "kit_demo_schoolyard" / "scene_manifest.json"


def _scene() -> dict:
    return json.loads(SCENE.read_text(encoding="utf-8"))


def _hill(params: dict | None = None, **env) -> dict:
    return {
        "id": "hill",
        "kit": "hillside",
        "origin_m": [0.0, 0.0, 0.0],
        "params": params or {},
        **env,
    }


def _codes(plan) -> set[str]:
    return {i.code for i in plan.issues}


def _slots(roles) -> list[str]:
    return [f"S{i}" for i in range(len(roles))]


# ---------------------------------------------------------------- pieces


@pytest.mark.parametrize(
    ("part", "tier"),
    [
        ("stairs", "hero"),
        ("wall", "hero"),
        ("paifang", "hero"),
        ("walk", "hero"),
        ("lantern", "mid"),
    ],
)
def test_hillside_pieces_match_the_plan_and_meet_their_budget(part: str, tier: str) -> None:
    plan = plan_hillside(_hill())
    assert not plan.issues
    p = next(q for q in plan.parts if q.part == part)
    m = measure_piece(p.piece, p.params, p.roles, _slots(p.roles))
    cx, cy, z0 = m["bottom_center"]
    assert abs(cx) <= 0.05 and abs(cy) <= 0.05, part
    assert z0 == pytest.approx(0.0, abs=1e-6), part
    assert m["size"] == pytest.approx(p.size, abs=0.02), part
    assert m["metrics"]["subparts"] >= 3, part
    issues = evaluate_detail_budget(m["metrics"], DEFAULT_TIER_BUDGETS[tier], label=part)
    assert issues == [], issues


def test_wall_top_meets_the_last_tread_and_opening_fits_the_stair() -> None:
    lay = hillside_layout(_hill())
    wp = lay["wall_params"]
    assert lay["face0"] + wp["batter"] * lay["H"] == pytest.approx(lay["Ls"], abs=1e-3)
    assert wp["opening"]["width"] == pytest.approx(lay["stair_w"], abs=1e-6)
    assert wp["length"] == pytest.approx(lay["stair_w"] + 20.0, abs=1e-3)
    # the terrace begins just behind the wall top and sits at the stair top
    (raise_,) = hillside_raise(_hill())
    assert raise_["z"] == pytest.approx(lay["H"])
    assert raise_["rect"][1] >= lay["Ls"]


@pytest.mark.parametrize(
    ("params", "code"),
    [
        ({"stairs": {"rise": 0.24}}, "KIT_STEP_RISE"),
        ({"stairs": {"run": 0.2}}, "KIT_PARAM"),
        ({"stairs": {"steps": 1}}, "KIT_PARAM"),
        ({"stairs": {"width": 0.5}}, "KIT_PARAM"),
        ({"walls": {"thickness": 0.3}}, "KIT_PARAM"),
        ({"walls": {"batter": 0.3}}, "KIT_PARAM"),
        ({"foot_planters": {"height": 2.0}}, "KIT_PARAM"),
        ({"foot_planters": {"shrubs": 9}}, "KIT_PARAM"),
        ({"foot_planters": {"set": 7.0, "depth": 2.0}}, "KIT_PARAM"),
    ],
)
def test_hillside_validation_codes(params: dict, code: str) -> None:
    assert code in _codes(plan_hillside(_hill(params)))


def test_hillside_rotation_must_be_a_right_angle() -> None:
    assert "KIT_PARAM" in _codes(plan_hillside(_hill(rotation_deg_z=45.0)))
    assert not plan_hillside(_hill(rotation_deg_z=90.0)).issues


def test_front_drums_cheek_posts_and_buttresses_are_opt_in_and_fit_their_boxes() -> None:
    plain = {p.part: p for p in plan_hillside(_hill({"masonry_v2": True})).parts}
    assert not {"drum", "cheek_posts"} & set(plain["stairs"].params)
    assert "buttress" not in plain["wall"].params
    params = {
        "masonry_v2": True,
        "stairs": {"cheek_posts": 1, "drum": True},
        "walls": {"buttress": {"inset": 1.5}},
    }
    plan = plan_hillside(_hill(params))
    assert not plan.issues
    parts = {p.part: p for p in plan.parts}
    for name in ("stairs", "wall"):
        part = parts[name]
        got = measure_piece(part.piece, part.params, part.roles, _slots(part.roles))
        assert got["size"] == pytest.approx(part.size, abs=0.06)
    lay = hillside_layout(_hill(params))
    # the wall's coping closes up to the cheeks; only the drum plinths stand wider
    body = lay["stair_body_rect"]
    assert lay["wall_params"]["opening"]["width"] == pytest.approx(body[2] - body[0])
    assert lay["stair_w"] > body[2] - body[0]


@pytest.mark.parametrize(
    "params",
    [
        {"stairs": {"drum": True}},  # needs masonry_v2
        {"masonry_v2": True, "stairs": {"drum": {"radius": 2.0}}},
        {"masonry_v2": True, "stairs": {"cheek_posts": 9}},
        {"walls": {"buttress": {"proud": "far"}}},
        {"walls": {"left": 2.0, "right": 2.0, "buttress": True}},
    ],
)
def test_drum_post_and_buttress_ranges(params: dict) -> None:
    assert "KIT_PARAM" in _codes(plan_hillside(_hill(params)))


def test_foot_planters_flank_the_stair_foot_clear_of_the_cheeks() -> None:
    assert not any(q.part.startswith("foot_") for q in plan_hillside(_hill()).parts)
    params = {"foot_planters": {"length": 3.0, "depth": 1.2, "gap": 0.4, "set": 0.5, "shrubs": 3}}
    plan = plan_hillside(_hill(params))
    assert not plan.issues
    lay = hillside_layout(_hill(params))
    right, left = lay["foot_planter_rects"]
    half = lay["stair_w"] / 2
    assert right == pytest.approx((half + 0.4, 0.5, half + 3.4, 1.7))
    assert left == pytest.approx((-half - 3.4, 0.5, -half - 0.4, 1.7))
    bed = next(q for q in plan.parts if q.part == "foot_planter")
    assert bed.piece == "flowerbed" and bed.params["ashlar"] is True
    assert [bed.location[:2], *[e[0][:2] for e in bed.extra]] == [
        pytest.approx((half + 1.9, 1.1)),
        pytest.approx((-half - 1.9, 1.1)),
    ]
    shrubs = next(q for q in plan.parts if q.part == "foot_shrub")
    assert 1 + len(shrubs.extra) == 6
    # both beds are solid ground for KIT_ENV_OVERLAP
    from blender_lib.kits.hillside import hillside_footprints

    assert len(hillside_footprints(_hill(params))) == len(hillside_footprints(_hill())) + 2


def test_ashlar_planter_is_coursed_blocks_and_keeps_its_size() -> None:
    base = {"width": 3.4, "depth": 1.4, "height": 0.95, "seed": 4}
    roles = ["kerb", "soil"]
    swept = measure_piece("flowerbed", base, roles, _slots(roles))
    ashlar = measure_piece("flowerbed", {**base, "ashlar": True}, roles, _slots(roles))
    assert ashlar["size"][2] == pytest.approx(swept["size"][2], abs=0.02)
    assert ashlar["size"][0] == pytest.approx(3.4 + 0.07, abs=0.02)  # coping overhang both ends
    assert ashlar["metrics"]["subparts"] > swept["metrics"]["subparts"] + 10


def test_foot_shrubs_follow_the_longer_side_of_the_bed() -> None:
    plan = plan_hillside(_hill({"foot_planters": {"length": 1.0, "depth": 5.0, "shrubs": 4}}))
    assert not plan.issues
    sh = next(q for q in plan.parts if q.part == "foot_shrub")
    ys = [p[1] for p in [sh.location, *[e[0] for e in sh.extra]]][:4]
    assert max(ys) - min(ys) == pytest.approx(3.75, abs=0.4)


# ---------------------------------------------------------------- shop entrances


def _shop(**entrance) -> dict:
    return {
        "id": "shop",
        "kit": "facade",
        "origin_m": [0.0, 0.0, 0.0],
        "params": {
            "length": 14.0,
            "depth": 10.0,
            "floors": 2,
            "floor_h": 4.5,
            "floor_z": 0.6,
            "entrance": {
                "side": "north",
                "width": 2.3,
                "head": 3.6,
                "landing": 2.9,
                "portico": {"width": 4.2, "depth": 2.8},
                **entrance,
            },
        },
    }


def test_narrow_flight_keeps_the_landing_and_frees_the_paving_beside_it() -> None:
    env = _shop(flight_width=2.8)
    plan = plan_facade(env)
    assert not plan.issues
    steps = next(q for q in plan.parts if q.part == "steps")
    assert steps.size == pytest.approx((4.6, 3.8, 0.6))
    m = measure_piece("steps", steps.params, steps.roles, _slots(steps.roles))
    assert m["size"] == pytest.approx(steps.size, abs=0.04)
    _, landing, flight = facade_footprints(env)
    assert max(x for x, _ in landing) == pytest.approx(2.3)
    assert max(y for _, y in landing) == pytest.approx(7.9)
    assert max(x for x, _ in flight) == pytest.approx(1.4)
    assert (min(y for _, y in flight), max(y for _, y in flight)) == pytest.approx((7.9, 8.8))


def test_flush_planters_line_up_with_the_landing_edge() -> None:
    spec = {"length": 4.3, "height": 0.95, "gap": 0.02, "shrubs": 3, "flush": True, "ashlar": True}
    plan = plan_facade(_shop(flight_width=2.8, planters=spec))
    assert not plan.issues
    bed = next(q for q in plan.parts if q.piece == "flowerbed")
    assert bed.location[1] + bed.params["depth"] / 2 == pytest.approx(7.9, abs=1e-3)
    assert abs(bed.location[0]) - bed.params["width"] / 2 == pytest.approx(2.32, abs=1e-3)
    assert bed.params["ashlar"] is True
    assert 1 + len(next(q for q in plan.parts if q.part == "planter_shrub").extra) == 6


@pytest.mark.parametrize(
    "entrance",
    [{"flight_width": 0.5}, {"flight_width": 6.0}, {"planters": {"shrubs": 0}}],
)
def test_shop_entrance_validation(entrance: dict) -> None:
    assert "KIT_PARAM" in _codes(plan_facade(_shop(**entrance)))


# ---------------------------------------------------------------- terrain raise


def _terrain_with_hill(rot: float = 0.0) -> tuple[dict, dict]:
    m = {
        "environments": [
            {
                "id": "land",
                "kit": "terrain",
                "origin_m": [0.0, 0.0, 0.0],
                "params": {
                    "width": 120.0,
                    "depth": 110.0,
                    "pad": [-30.0, -40.0, 30.0, 14.0],
                    "hills": {"rise": ["north", "east", "west"]},
                    "scatter": {"max_instances": 60},
                },
            },
            _hill(origin_m=[0.0, 6.0, 0.0], rotation_deg_z=rot),
        ]
    }
    plans = {p.environment: p for p in plan_environments(m)}
    assert not plans["land"].issues and not plans["hill"].issues
    return plans["land"].parts[0].params, hillside_layout(m["environments"][1])


def test_terrace_is_flat_at_the_stair_top_and_held_by_the_wall() -> None:
    tp, lay = _terrain_with_hill()
    (r,) = tp["raise"]
    x0, y0, x1, y1 = r["rect"]
    H = lay["H"]
    assert terrain_height(0.0, (y0 + y1) / 2, tp) == pytest.approx(H)
    assert terrain_height(x0 + 0.1, y0 + 0.1, tp) == pytest.approx(H)
    # in front of the wall, across its whole length, the ground stays at pad level
    for x in (-11.0, -6.0, 6.0, 11.0):
        assert terrain_height(x, y0 - 0.6, tp) == pytest.approx(0.0, abs=0.05), x
    # past the wall ends the embankment eases down (until the hills behind take over)
    hs = [terrain_height(x, (y0 + y1) / 2, tp) for x in (x1, x1 + 1.5, x1 + 3)]
    assert hs[0] == pytest.approx(H) and hs[0] > hs[1] > hs[2], hs


def test_terrain_without_raise_is_unchanged() -> None:
    tp, _ = _terrain_with_hill()
    flat = {k: v for k, v in tp.items() if k not in ("raise", "carve")}
    for x in range(-50, 51, 7):
        for y in range(-50, 51, 7):
            assert terrain_height(x, y, flat) == _base_height(x, y, flat)


def test_rotated_hillside_raises_its_terrace_in_the_terrain_frame() -> None:
    tp, lay = _terrain_with_hill(rot=90.0)
    (r,) = tp["raise"]
    assert r["front"] == "east"
    cx, cy = rot_z((0.0, (lay["terrace_rect"][1] + lay["terrace_rect"][3]) / 2, 0.0), 90.0)[:2]
    assert terrain_height(cx, cy + 6.0, tp) == pytest.approx(lay["H"])


def test_forest_keeps_off_the_terrace_clear_rects() -> None:
    m = {
        "environments": [
            {
                "id": "land",
                "kit": "terrain",
                "origin_m": [0.0, 0.0, 0.0],
                "params": {
                    "width": 120.0,
                    "depth": 110.0,
                    "pad": [-30.0, -40.0, 30.0, 14.0],
                    "scatter": {"max_instances": 80, "min_spacing": 2.5},
                },
            },
            _hill(origin_m=[0.0, 6.0, 0.0]),
        ]
    }
    land = next(p for p in plan_environments(m) if p.environment == "land")
    clear = [
        (c[0], c[1] + 6.0, c[2], c[3] + 6.0)
        for c in hillside_raise(m["environments"][1])[0]["clear"]
    ]
    n = 0
    for part in land.parts[1:]:
        for e in part.extra:
            x, y = e[0][0], e[0][1]
            assert not any(c[0] < x < c[2] and c[1] < y < c[3] for c in clear), (part.part, x, y)
            n += 1
    assert n > 0


# ---------------------------------------------------------------- the scene


def test_hillside_scene_is_valid_current_and_within_screen_budget() -> None:
    assert validate_manifest(SCENE) == []
    manifest = _scene()
    assert kit_stale_issues(manifest, SCENE.parent) == []
    assert not expand_manifest(copy.deepcopy(manifest), SCENE.parent).changed
    assert screen_budget_report(manifest)["under"] == []
    assert {c["id"] for c in manifest["cameras"]} == {
        "Cam_01_StairsUp",
        "Cam_02_LandingDown",
        "Cam_03_Overview",
    }
    for a in manifest["assets"]:
        assert a.get("generated_by"), a["id"]
        assert a["tier"] == "auto", a["id"]
        assert (SCENE.parent / "assets" / a["id"] / "build.py").is_file(), a["id"]


def test_hillside_scene_lookdev_plan_is_clean() -> None:
    plan = plan_from_manifest_path(SCENE)
    assert plan["summary"]["errors"] == 0
    # Only textures still waiting in the image job list may be missing (they render flat).
    jobs = json.loads((SCENE.parent / "refs/texture_jobs.json").read_text(encoding="utf-8"))
    jobs = jobs["jobs"] if isinstance(jobs, dict) else jobs
    waiting = {
        j["id"].removeprefix("tex__")
        for j in jobs
        if not (SCENE.parent / "refs" / j["out"]).is_file()
    }
    warnings = [i for i in plan["issues"] if i["level"] == "warning"]
    unexpected = [
        i
        for i in warnings
        if i["code"] != "texture_missing" or not any(repr(t) in i["message"] for t in waiting)
    ]
    assert not unexpected, unexpected
    lookdev = json.loads((SCENE.parent / "lookdev.json").read_text(encoding="utf-8"))
    assert lookdev["materials"]["SLOT_METAL_IRON"]["metallic"] == 0.0


def test_hillside_scene_assets_meet_their_camera_derived_budget() -> None:
    manifest = _scene()
    assets = {a["id"]: a for a in manifest["assets"]}
    cache: dict = {}
    failures = []
    for env, plan in zip(manifest["environments"], plan_environments(manifest), strict=True):
        for part in plan.parts:
            aid = f"{env['id']}_{part.part}"
            tier = effective_tier(assets[aid], manifest)
            key = (part.piece, json.dumps(part.params, sort_keys=True), tuple(part.roles))
            if key not in cache:
                slots = resolve_slots(env, part.roles)
                cache[key] = measure_piece(part.piece, part.params, part.roles, slots)
            budget = resolve_detail_budget({**assets[aid], "tier": tier}, manifest)
            issues = evaluate_detail_budget(cache[key]["metrics"], budget, label=aid)
            check_debt("test_hillside_kit", aid, issues, failures, tier)
    assert not failures, "\n".join(failures)


def test_other_kit_scenes_did_not_change() -> None:
    manifest = json.loads(SCHOOLYARD.read_text(encoding="utf-8"))
    assert kit_stale_issues(manifest, SCHOOLYARD.parent) == []
    assert not expand_manifest(manifest, SCHOOLYARD.parent).changed
