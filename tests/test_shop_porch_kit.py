"""F3a: tiled entrance porch, open rafter eaves, barrel tiles and the shop-front options."""

from __future__ import annotations

import copy

import pytest

from blender_lib.kits.exterior import build_roof
from blender_lib.kits.facade import facade_footprints, plan_facade
from blender_lib.kits.grounds import BED_SINK
from blender_lib.kits.measure import RecordingBMesh, measure_piece

PORCH = {"width": 4.1, "depth": 1.7, "roof": "tile", "column_d": 0.46}
PLANTERS = {"length": 4.3, "height": 0.95, "gap": 0.02, "shrubs": 3, "flush": True}


def _shop(entrance: dict | None = None, **params) -> dict:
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
            "pilasters": False,
            "window": {"width": 1.5, "sill": 1.45, "head": 3.4},
            "entrance": {
                "side": "north",
                "width": 2.3,
                "head": 3.6,
                "landing": 1.8,
                "risers": 3,
                "flight_width": 2.8,
                "portico": dict(PORCH),
                **(entrance or {}),
            },
            **params,
        },
    }


def _part(plan, name: str):
    return next(p for p in plan.parts if p.part == name)


def _measure(part) -> dict:
    slots = [f"SLOT_{r.upper()}" for r in part.roles]
    return measure_piece(part.piece, part.params, part.roles, slots)


def _codes(plan) -> set[str]:
    return {i.code for i in plan.issues}


def test_tiled_porch_measures_as_planned_and_touches_the_wall() -> None:
    plan = plan_facade(_shop())
    assert not plan.issues
    porch = _part(plan, "portico")
    assert porch.roles == ["stone", "roof_tile", "trim"]
    m = _measure(porch)
    assert m["size"] == pytest.approx(porch.size, abs=0.08)
    assert m["bottom_center"] == pytest.approx((0.0, 0.0, 0.0), abs=0.04)
    # back of the porch on the wall face (y = 5), front past the 1.7 m column line
    assert porch.location[1] - porch.size[1] / 2 == pytest.approx(5.0)
    assert porch.location[1] + porch.size[1] / 2 == pytest.approx(5.0 + 1.7 + 0.45)


def test_flat_portico_is_still_the_default() -> None:
    plan = plan_facade(_shop({"portico": {"width": 4.2, "depth": 2.8}, "landing": 2.9}))
    portico = _part(plan, "portico")
    assert portico.roles == ["stone", "render"]
    assert portico.params == {"width": 4.2, "depth": 2.8, "height": 4.0}


@pytest.mark.parametrize(
    "bad",
    [
        {"roof": "thatch"},
        {"column_d": 2.0},
        {"pitch_deg": 60.0},
        {"pier_style": "square"},
    ],
)
def test_porch_validation(bad: dict) -> None:
    assert "KIT_PARAM" in _codes(plan_facade(_shop({"portico": {**PORCH, **bad}})))


@pytest.mark.parametrize("kind", ["hip", "gable"])
def test_open_eaves_keep_the_roof_envelope(kind: str) -> None:
    plain = _part(plan_facade(_shop(roof={"kind": kind, "pitch_deg": 30})), "roof")
    style = {"eaves": "rafters", "tiles": "barrel"}
    rich = _part(plan_facade(_shop(roof={"kind": kind, "pitch_deg": 30, **style})), "roof")
    assert not style.keys() & plain.params.keys()
    a, b = _measure(plain), _measure(rich)
    assert b["size"] == pytest.approx(a["size"], abs=0.05)
    assert b["lo"][2] == pytest.approx(0.0, abs=0.02)
    assert b["metrics"]["polys"] > a["metrics"]["polys"]


def test_roof_style_validation() -> None:
    assert "KIT_PARAM" in _codes(plan_facade(_shop(roof={"eaves": "open"})))
    assert "KIT_PARAM" in _codes(plan_facade(_shop(roof={"tiles": "slate"})))


def test_barrel_tiles_stay_inside_the_hips() -> None:
    params = {"eaves_x": 9.2, "eaves_y": 7.2, "wall_x": 8.0, "wall_y": 6.0, "kind": "hip"}
    bm = RecordingBMesh()
    build_roof(bm, {**params, "tiles": "barrel"}, {"roof_tile": 0, "trim": 1, "render": 2})
    lo, hi = bm.bounds()
    assert hi[0] == pytest.approx(4.6, abs=0.2) and lo[0] == pytest.approx(-4.6, abs=0.2)
    assert hi[1] == pytest.approx(3.6, abs=0.2) and lo[1] == pytest.approx(-3.6, abs=0.2)


def test_explicit_window_positions_are_seen_from_outside() -> None:
    plan = plan_facade(_shop({"at": -1.9}, sides={"north": {"at": [-5.0, 2.7, 5.4]}}))
    assert not plan.issues
    ops = _part(plan, "wall_north").params["openings"]
    upper = sorted(o["at"] for o in ops if o["kind"] == "window" and o["sill"] > 4.0)
    assert upper == pytest.approx([-5.4, -2.7, 5.0])
    crowded = plan_facade(_shop(sides={"north": {"at": [0.0, 0.6]}}))
    assert "KIT_PIER" in _codes(crowded)


def test_footing_sinks_the_steps_without_moving_the_landing() -> None:
    plain, sunk = (_part(plan_facade(_shop(e)), "steps") for e in ({}, {"footing": True}))
    assert "footing" not in plain.params
    assert sunk.location[2] == pytest.approx(-BED_SINK)
    top = [s.location[2] + _measure(s)["hi"][2] for s in (plain, sunk)]
    assert top[0] == pytest.approx(top[1], abs=1e-3)


def test_projecting_planter_only_moves_the_named_side() -> None:
    env = _shop({"planters": {**PLANTERS, "project": {"left": 0.5}}})
    plan = plan_facade(env)
    assert not plan.issues
    beds = [p for p in plan.parts if p.piece == "flowerbed"]
    front = {
        round(b.location[0], 1) > 0: b.location[1] + b.params["depth"] / 2 for b in beds
    }  # facing the shop, left is +X
    assert front[True] == pytest.approx(front[False] + 0.5)
    base = plan_facade(_shop({"planters": dict(PLANTERS)}))
    assert len([p for p in base.parts if p.piece == "flowerbed"]) == 1
    reach = max(y for r in facade_footprints(env) for _, y in r)
    assert reach >= front[True] - 1e-6


@pytest.mark.parametrize("project", [{"front": 0.5}, {"left": 9.0}, 0.5])
def test_planter_projection_validation(project) -> None:
    env = _shop({"planters": {**PLANTERS, "project": project}})
    assert "KIT_PARAM" in _codes(plan_facade(copy.deepcopy(env)))


def test_plain_corner_piers() -> None:
    plain = _part(plan_facade(_shop(pier_course_h=2.4)), "corner_pier")
    assert plain.params["course_h"] == 2.4
    assert "course_h" not in _part(plan_facade(_shop()), "corner_pier").params
    assert "KIT_PARAM" in _codes(plan_facade(_shop(pier_course_h=9.0)))
