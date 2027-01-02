"""Street and terrain / forest kits (P4b-2): planners, validation codes, cross-environment
context (carve, pad, forest exclusion), instance scale, offline geometry."""

from __future__ import annotations

import copy
import json
import math
from pathlib import Path

import pytest

from blender_lib.kits import plan_environments
from blender_lib.kits.expand import plan_entries
from blender_lib.kits.measure import measure_piece
from blender_lib.kits.model import from_world, rot_z, to_world
from blender_lib.kits.nature import (
    CARVE_Z,
    PAD_Z,
    grown_placement,
    terrain_height,
    trunk_offset,
)
from blender_lib.kits.street import (
    BOLLARD_GAP,
    CLEAR_PAD,
    LAMP_TREE_GAP,
    _bay_spans,
    plan_street,
    street_rect,
)
from blender_lib.kits.terrain import COVER_PAD, HARD_MAX_INSTANCES, plan_terrain
from blender_lib.material_families import family_from_slot_name

REPO = Path(__file__).resolve().parents[1]
DEMO = REPO / "scenes" / "kit_demo_schoolyard" / "scene_manifest.json"


def _manifest() -> dict:
    return json.loads(DEMO.read_text(encoding="utf-8"))


def _env(manifest: dict, env_id: str) -> dict:
    return next(e for e in manifest["environments"] if e["id"] == env_id)


def _codes(plan) -> set[str]:
    return {i.code for i in plan.issues}


def _plans(manifest: dict) -> dict:
    return {p.environment: p for p in plan_environments(manifest)}


def _placements(part):
    yield part.location, part.rot_z, 1.0
    for pl in part.extra:
        yield pl[0], pl[1], (pl[2] if len(pl) > 2 else 1.0)


# ---------------------------------------------------------------- street


def test_bay_spans_tile_the_street_and_give_crossings_their_own_bay() -> None:
    for L, crossings in [(60.0, [(-6.5, -2.5)]), (60.0, []), (20.0, [(-10, -6), (5, 9.5)])]:
        spans = _bay_spans(L, crossings)
        assert spans[0][0] == pytest.approx(-L / 2) and spans[-1][1] == pytest.approx(L / 2)
        for (_, b), (c, _) in zip(spans, spans[1:], strict=False):
            assert b == pytest.approx(c)
        assert all(
            b - a <= 12.0 + 1e-6
            for a, b in spans
            if not any(a <= x0 and x1 <= b for x0, x1 in crossings)
        )
        for x0, x1 in crossings:  # never split by a bay seam
            assert any(a <= x0 and x1 <= b for a, b in spans)


def test_street_bays_cover_the_length_and_share_identical_assets() -> None:
    env = _env(_manifest(), "street")
    plan = plan_street(env)
    assert plan.issues == []
    bays = [p for p in plan.parts if p.piece == "street_bay"]
    total = sum(p.params["length"] * (1 + len(p.extra)) for p in bays)
    assert total == pytest.approx(env["params"]["length"], abs=0.01)
    assert sum(1 for p in bays if p.params.get("crossings")) == 1
    assert any(p.extra for p in bays)  # plain bays are deduped


def test_street_furniture_keeps_clear_of_crossings_and_clear_zones() -> None:
    env = _env(_manifest(), "street")
    plan = plan_street(env)
    zones = [
        (c["at"] - c["width"] / 2, c["at"] + c["width"] / 2)
        for c in env["params"]["markings"]["crossings"] + env["params"]["clear"]
    ]
    parts = {p.part: p for p in plan.parts}
    lamps = [loc for loc, _d, _s in _placements(parts["lamp"])]
    grates = [loc for loc, _d, _s in _placements(parts["tree_grate"])]
    for x, _y, _z in lamps + grates:
        assert all(not (a - CLEAR_PAD <= x <= b + CLEAR_PAD) for a, b in zones), x
    for gx, gy, _ in grates:
        assert all(math.hypot(gx - lx, gy - ly) >= LAMP_TREE_GAP for lx, ly, _ in lamps)
    # Bollards flank the crossing on both footways.
    xs = sorted({round(loc[0], 3) for loc, _d, _s in _placements(parts["bollard"])})
    c = env["params"]["markings"]["crossings"][0]
    assert xs == [
        round(c["at"] - c["width"] / 2 - BOLLARD_GAP, 3),
        round(c["at"] + c["width"] / 2 + BOLLARD_GAP, 3),
    ]
    assert len(list(_placements(parts["bollard"]))) == 4


def test_single_arm_lamps_face_the_road_and_stand_back_by_set() -> None:
    env = copy.deepcopy(_env(_manifest(), "street"))
    env["params"]["lamps"] = {"spacing": 12.0, "side": "both", "arms": 1, "set": 1.1}
    plan = plan_street(env)
    assert plan.issues == []
    lamp = next(p for p in plan.parts if p.part == "lamp")
    assert lamp.params["arms"] == 1 and lamp.size[1] < 1.5
    kerb_back = env["params"]["carriageway"] / 2 + 0.15
    for (_x, y, _z), deg, _s in _placements(lamp):
        assert abs(y) == pytest.approx(kerb_back + 1.1, abs=1e-6)
        # the arm reaches local +Y, so the lamp is turned to face the carriageway
        assert deg == (180.0 if y > 0 else 0.0)
    twin = plan_street(_env(_manifest(), "street"))
    lamp2 = next(p for p in twin.parts if p.part == "lamp")
    assert "arms" not in lamp2.params
    assert all(deg == 0.0 for _loc, deg, _s in _placements(lamp2))


def test_verges_widen_the_paving_but_not_the_street() -> None:
    env = {"id": "st", "kit": "street", "params": {"sidewalks": {"north": 2.0, "south": 2.4}}}
    wide = copy.deepcopy(env)
    wide["params"]["verges"] = {"north": 0.5}
    plain, paved = (next(p for p in plan_street(e).parts if p.part == "bay") for e in (env, wide))
    assert paved.size[1] == pytest.approx(plain.size[1] + 0.5)
    assert paved.params["south"] == plain.params["south"]
    # The kerbs stay put, and other kits may still stand on the verge.
    assert paved.location[1] == pytest.approx(plain.location[1] + 0.25)
    assert street_rect(wide) == street_rect(env)


def test_street_trees_stand_in_their_grates() -> None:
    plan = plan_street(_env(_manifest(), "street"))
    parts = {p.part: p for p in plan.parts}
    tree = parts["tree"]
    off = trunk_offset(tree.piece, tree.params)
    grates = [loc for loc, _d, _s in _placements(parts["tree_grate"])]
    for (loc, deg, sc), g in zip(_placements(tree), grates, strict=True):
        ox, oy, _ = rot_z((off[0] * sc, off[1] * sc, 0.0), deg)
        assert loc[0] + ox == pytest.approx(g[0], abs=1e-3)
        assert loc[1] + oy == pytest.approx(g[1], abs=1e-3)
        assert loc[2] + off[2] * sc == pytest.approx(0.0, abs=1e-3)


@pytest.mark.parametrize(
    ("patch", "code"),
    [
        ({"length": 4.0}, "KIT_PARAM"),
        ({"carriageway": 20.0}, "KIT_PARAM"),
        ({"sidewalks": {"north": 0.8, "south": 2.4}}, "KIT_PARAM"),
        ({"verges": {"north": 2.0}}, "KIT_PARAM"),
        ({"sidewalks": {"north": 1.5, "south": 2.4}, "trees": {"side": "north"}}, "KIT_PARAM"),
        ({"sidewalks": {"north": False, "south": 2.4}, "lamps": {"side": "north"}}, "KIT_PARAM"),
        ({"lamps": {"arms": 3}}, "KIT_PARAM"),
        ({"lamps": {"set": 0.2}}, "KIT_PARAM"),
        ({"sidewalks": {"north": 2.0, "south": 2.4}, "lamps": {"set": 1.9}}, "KIT_PARAM"),
        ({"markings": {"crossings": [{"at": 0.0, "width": 1.0}]}}, "KIT_PARAM"),
        ({"markings": {"crossings": [{"at": 29.0, "width": 4.0}]}}, "KIT_STREET_CLEAR"),
        ({"clear": [{"at": -31.0, "width": 3.0}]}, "KIT_STREET_CLEAR"),
    ],
)
def test_street_validation_codes(patch: dict, code: str) -> None:
    env = copy.deepcopy(_env(_manifest(), "street"))
    env["params"].update(patch)
    assert code in _codes(plan_street(env))


def test_street_overlapping_the_yard_wall_is_reported() -> None:
    manifest = _manifest()
    _env(manifest, "street")["origin_m"][1] += 1.0
    assert "KIT_ENV_OVERLAP" in _codes(_plans(manifest)["yard"])


def test_road_paint_slot_is_not_guessed_as_asphalt() -> None:
    assert family_from_slot_name("SLOT_ROAD_PAINT") == "aged_plaster"
    assert family_from_slot_name("SLOT_ROAD_ASPHALT") == "wet_asphalt"


# ---------------------------------------------------------------- terrain / forest


def test_from_world_inverts_to_world() -> None:
    env = {"origin_m": [3.0, -7.0, 0.5], "rotation_deg_z": 37.0}
    p = (1.25, -4.5, 2.0)
    q = from_world(env, to_world(env, p, 0.0)[0])
    assert q == pytest.approx(p, abs=1e-3)


def test_terrain_is_flat_on_the_pad_and_carved_under_every_cover() -> None:
    plan = _plans(_manifest())["land"]
    tp = plan.parts[0].params
    assert len(tp["carve"]) >= 3  # building, yard, street (+ steps)
    for c in tp["carve"]:
        cx, cy = (c[0] + c[2]) / 2, (c[1] + c[3]) / 2
        assert terrain_height(cx, cy, tp) == CARVE_Z
    pad = tp["pad"]
    assert terrain_height(pad[0] + 0.5, pad[1] + 0.5, tp) == PAD_Z
    # The hills rise on the north and east sides only.
    D = tp["depth"]
    north = max(terrain_height(x, D / 2 - 3, tp) for x in range(-30, 31, 5))
    south = max(terrain_height(x, -D / 2 + 3, tp) for x in range(-30, 31, 5))
    assert north > 6.0 and north > 2 * south
    assert plan.parts[0].location[2] < CARVE_Z  # skirt bottom under the carve


def test_forest_keeps_off_other_environments_and_sits_on_the_ground() -> None:
    plan = _plans(_manifest())["land"]
    tp = plan.parts[0].params
    covers = [tuple(c) for c in tp["carve"]]
    n = 0
    for part in plan.parts[1:]:
        off = trunk_offset(part.piece, part.params)
        for loc, deg, sc in _placements(part):
            ox, oy, _ = rot_z((off[0] * sc, off[1] * sc, 0.0), deg)
            x, y = loc[0] + ox, loc[1] + oy
            for c in covers:
                inside = (
                    c[0] - COVER_PAD < x < c[2] + COVER_PAD
                    and c[1] - COVER_PAD < y < c[3] + COVER_PAD
                )
                assert not inside, (part.part, x, y, c)
            ground = terrain_height(x, y, tp)
            assert ground > 0.3 - 1e-6
            assert loc[2] + off[2] * sc == pytest.approx(ground, abs=0.12 * sc + 1e-3)
            n += 1
    assert 0 < n <= 80


def test_scatter_limit_codes_and_cap() -> None:
    manifest = _manifest()
    env = copy.deepcopy(_env(manifest, "land"))
    env["params"]["scatter"] = {"count": 120, "max_instances": 60}
    plan = plan_terrain(env)
    assert "KIT_SCATTER_LIMIT" in _codes(plan)
    assert sum(1 + len(p.extra) for p in plan.parts[1:]) <= 60
    env["params"]["scatter"] = {"max_instances": HARD_MAX_INSTANCES + 1}
    assert "KIT_SCATTER_LIMIT" in _codes(plan_terrain(env))
    env["params"]["scatter"] = False
    plan = plan_terrain(env)
    assert [p.piece for p in plan.parts] == ["terrain"]


def _forest_points(plan) -> list[tuple[float, float, str]]:
    return [
        (loc[0], loc[1], part.piece) for part in plan.parts[1:] for loc, _d, _s in _placements(part)
    ]


def test_dense_patch_adds_trees_inside_its_rect_and_keeps_the_sparse_forest() -> None:
    env = copy.deepcopy(_env(_manifest(), "land"))
    env["params"]["scatter"] = {"count": 30, "max_instances": 120}
    sparse = _forest_points(plan_terrain(env))
    tp = plan_terrain(env).parts[0].params
    hill = [(x, y) for x in range(-60, 61, 4) for y in range(-60, 61, 4)]
    hill = [(x, y) for x, y in hill if terrain_height(x, y, tp) > 2.0]
    assert hill, "the demo terrain needs a hill to put the patch on"
    xs, ys = [x for x, _ in hill], [y for _, y in hill]
    rect = [min(xs), min(ys), max(xs), max(ys)]
    env["params"]["scatter"]["dense"] = [
        {"rect": rect, "count": 60, "min_spacing": 2.5, "mix": {"conifer": 1.0}}
    ]
    plan = plan_terrain(env)
    dense = _forest_points(plan)
    assert "KIT_SCATTER_LIMIT" not in _codes(plan)
    # the sparse forest keeps every tree where it was; the patch only adds trees
    for x, y, _piece in sparse:
        assert any(abs(x - a) < 1e-6 and abs(y - b) < 1e-6 for a, b, _p in dense)
    added = [pt for pt in dense if not any(pt[:2] == q[:2] for q in sparse)]
    assert 20 <= len(added) <= 60
    for x, y, piece in added:
        assert rect[0] <= x <= rect[2] and rect[1] <= y <= rect[3]
        assert piece in ("tree_conifer", "boulder")
    assert len(dense) <= 120


def test_hill_peak_raises_a_knoll_and_keeps_the_pad_flat() -> None:
    env = copy.deepcopy(_env(_manifest(), "land"))
    tp = plan_terrain(env).parts[0].params
    pad = tp["pad"]
    cx, cy = (pad[0] + pad[2]) / 2, pad[3] + 30.0
    base = terrain_height(cx, cy, tp)
    env["params"].setdefault("hills", {})["peaks"] = [
        {"at": [cx, cy], "height": 20.0, "radius": 15.0},
        {"at": [cx, cy], "height": 5.0, "radius": 0.0},  # ignored
    ]
    tp2 = plan_terrain(env).parts[0].params
    assert terrain_height(cx, cy, tp2) == pytest.approx(base + 20.0, abs=1e-6)
    assert terrain_height(cx, cy + 16.0, tp2) == pytest.approx(terrain_height(cx, cy + 16.0, tp))
    mid = ((pad[0] + pad[2]) / 2, (pad[1] + pad[3]) / 2)
    assert terrain_height(*mid, tp2) == pytest.approx(terrain_height(*mid, tp))


def test_dense_patch_is_trimmed_to_the_cap_and_validated() -> None:
    env = copy.deepcopy(_env(_manifest(), "land"))
    env["params"]["scatter"] = {
        "count": 30,
        "max_instances": 40,
        "dense": [{"rect": [-60, -60, 60, 60], "count": 80, "min_spacing": 2.0}],
    }
    plan = plan_terrain(env)
    assert "KIT_SCATTER_LIMIT" in _codes(plan)
    assert len(_forest_points(plan)) <= 40
    env["params"]["scatter"]["dense"] = [{"rect": [5, 5, 1, 1], "count": 10}]
    assert "KIT_PARAM" in _codes(plan_terrain(env))
    env["params"]["scatter"]["dense"] = [{"rect": "nope", "count": 10}]
    assert "KIT_PARAM" in _codes(plan_terrain(env))


def test_dense_patch_scale_sizes_only_its_own_trees() -> None:
    env = copy.deepcopy(_env(_manifest(), "land"))
    zone = {"rect": [-60, -60, 60, 60], "count": 60, "min_spacing": 2.5, "boulder_slope": 60.0}
    env["params"]["scatter"] = {"count": 10, "max_instances": 80, "dense": [zone]}

    def scales() -> dict[tuple[float, float], float]:
        return {
            (loc[0], loc[1]): s for part in plan_terrain(env).parts[1:] for loc, _d, s in part.extra
        }

    default = scales()
    assert all(0.85 <= s <= 1.2 for s in default.values())
    zone["scale"] = [0.4, 0.6]
    small = [s for s in scales().values() if s <= 0.6]
    assert len(small) >= 20
    assert all(0.4 <= s <= 0.6 or 0.85 <= s <= 1.2 for s in scales().values())
    for bad in ([0.6, 0.4], [0.1, 0.5], "big", [1.0]):
        zone["scale"] = bad
        assert "KIT_PARAM" in _codes(plan_terrain(env))


def test_cover_off_the_pad_is_reported() -> None:
    manifest = _manifest()
    _env(manifest, "land")["params"]["pad"] = [-20.0, -10.0, 20.0, 10.0]
    assert "KIT_TERRAIN_PAD" in _codes(_plans(manifest)["land"])
    env = copy.deepcopy(_env(_manifest(), "land"))
    env["params"]["pad"] = [-70.0, -10.0, 20.0, 10.0]
    assert "KIT_TERRAIN_PAD" in _codes(plan_terrain(env))


def test_default_pad_wraps_the_covers() -> None:
    manifest = _manifest()
    rect = street_rect(_env(manifest, "street"))
    plan = _plans(manifest)["land"]
    pad = plan.parts[0].params["pad"]
    land = _env(manifest, "land")
    street = _env(manifest, "street")
    lo = from_world(land, to_world(street, (rect[0], rect[1], 0.0), 0.0)[0])
    assert pad[0] < lo[0] and pad[1] < lo[1]


def test_forest_instances_carry_their_scale() -> None:
    manifest = _manifest()
    _assets, instances, _texts, issues = plan_entries(manifest, measure_cache={})
    assert issues == []
    forest = [i for i in instances if i["generated_by"]["environment"] == "land"]
    scales = {i["transform"]["scale"][0] for i in forest}
    assert len(scales) > 5 and all(0.85 <= s <= 1.2 for s in scales)
    assert all(len(set(i["transform"]["scale"])) == 1 for i in forest)


# ---------------------------------------------------------------- offline geometry


def test_grown_placement_puts_the_trunk_on_the_point() -> None:
    prm = {"height": 7.0, "seed": 5}
    off = trunk_offset("tree_broadleaf", prm)
    loc = grown_placement("tree_broadleaf", prm, 4.0, -2.0, 1.5, 60.0, 1.1, 0.05)
    ox, oy, _ = rot_z((off[0] * 1.1, off[1] * 1.1, 0.0), 60.0)
    assert (loc[0] + ox, loc[1] + oy) == pytest.approx((4.0, -2.0), abs=1e-3)
    assert loc[2] + off[2] * 1.1 == pytest.approx(1.45, abs=1e-3)


@pytest.mark.parametrize(
    ("piece", "params", "roles"),
    [
        ("tree_broadleaf", {"height": 8.0, "seed": 9}, ["bark", "leaf"]),
        ("tree_conifer", {"height": 10.0, "seed": 9}, ["bark", "needle"]),
        ("shrub", {"size": 1.5, "seed": 9}, ["leaf", "bark"]),
        ("boulder", {"size": 1.3, "seed": 9}, ["rock"]),
        (
            "street_bay",
            {
                "length": 9.0,
                "carriageway": 6.0,
                "north": 2.0,
                "south": False,
                "crossings": [[-1.5, 1.5]],
            },
            ["asphalt", "kerb", "paving", "paint"],
        ),
    ],
)
def test_nature_and_street_pieces_are_bottom_centred(piece, params, roles) -> None:
    m = measure_piece(piece, params, roles, [f"S{i}" for i in range(len(roles))])
    cx, cy, z0 = m["bottom_center"]
    assert abs(cx) <= 0.05 and abs(cy) <= 0.05
    assert z0 == pytest.approx(0.0, abs=1e-6)
    assert m["metrics"]["subparts"] >= 3


def test_street_and_terrain_sizes_match_the_plan() -> None:
    manifest = _manifest()
    for plan in plan_environments(manifest):
        if plan.kit not in ("street", "terrain"):
            continue
        for p in plan.parts:
            m = measure_piece(p.piece, p.params, p.roles, [f"S{i}" for i in range(len(p.roles))])
            assert m["size"] == pytest.approx(p.size, abs=0.02), p.part


def test_street_trees_stay_inside_their_range() -> None:
    env = copy.deepcopy(_env(_manifest(), "street"))
    L = env["params"]["length"]
    env["params"]["trees"] = {"spacing": 6.0, "side": "both", "range": [0.0, L / 2]}
    plan = plan_street(env)
    assert plan.issues == []
    xs = [loc[0] for loc, _d, _s in _placements(next(p for p in plan.parts if p.part == "tree"))]
    assert xs and all(x <= 0.0 + 1.0 for x in xs)  # trunk offset aside, the west half only
    env["params"]["trees"]["range"] = [5.0, 2.0]
    assert any(i.code == "KIT_PARAM" for i in plan_street(env).issues)
