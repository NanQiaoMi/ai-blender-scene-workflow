"""Offline pure-Python unit tests for `blender_lib.street_dressing`."""

from __future__ import annotations

import math

from blender_lib import street_dressing as sd


def test_plan_street_furniture_avoids_clear_zones_and_overlaps() -> None:
    curbs = [
        (-36.0, -2.4, 36.0, -2.4, 0.0, 1.0),
        (-2.8, -36.0, -2.8, 36.0, 1.0, 0.0),
    ]
    clear_zones = [(-4.2, 4.2, -3.8, 3.8)]
    plan = sd.plan_street_furniture_along_curbs(
        curbs,
        lamp_spacing_m=10.5,
        tree_spacing_m=9.0,
        prop_spacing_m=7.5,
        min_clearance_m=1.35,
        clear_zones=clear_zones,
        seed=42,
    )
    assert len(plan["lamps"]) >= 4
    assert len(plan["tree_grates"]) >= 4
    assert len(plan["vending_kiosks"]) >= 1
    assert len(plan["bicycles"]) >= 1
    assert len(plan["storm_drains"]) >= 4

    sidewalk_items = [
        p
        for key in ("lamps", "tree_grates", "vending_kiosks", "bicycles", "guardrails", "bollards")
        for p in plan[key]
    ]
    for p in sidewalk_items:
        assert not (-4.2 <= p["x"] <= 4.2 and -3.8 <= p["y"] <= 3.8)
    for i, a in enumerate(sidewalk_items):
        for b in sidewalk_items[i + 1 :]:
            d = math.hypot(a["x"] - b["x"], a["y"] - b["y"])
            assert d >= 1.35 - 1e-2


def test_plan_road_markings_skips_central_intersection_box() -> None:
    south_y = (-10.2, -2.4)
    west_x = (-10.6, -2.8)
    markings = sd.plan_road_markings(south_y, west_x, extent_m=42.0)
    assert len(markings) >= 16

    for m in markings:
        # Must not drop dashed centerlines directly inside intersection core
        in_x_core = west_x[0] - 1.5 <= m["cx"] <= west_x[1] + 1.5
        in_y_core = south_y[0] - 1.5 <= m["cy"] <= south_y[1] + 1.5
        assert not (in_x_core and in_y_core)
