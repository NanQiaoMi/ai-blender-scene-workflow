"""Offline pure-Python tests for v10 hillside biome, road terminus, streetscape & env QA."""

from __future__ import annotations

import math
from pathlib import Path

from blender_lib import (
    asset_qa,
    env_details,
    lighting_env,
    modular_arch_kit,
    street_dressing,
    stylized_shader,
    terrain_biome,
)

ROOT = Path(__file__).resolve().parent.parent


def test_v10_layered_hillside_biome_covers_fringe_and_steep_slopes() -> None:
    """Three-band hillside planner must populate flat town-fringe AND 45-60 deg slopes."""

    def h_fn(x: float, y: float) -> float:
        return terrain_biome.sample_terrain_height(
            x, y, flat_radius_m=47.0, transition_m=22.0, hill_amp_m=21.0, ridge_freq=0.024
        )

    pts = terrain_biome.plan_layered_hillside_biome(
        (-95.0, 95.0, -55.0, 105.0),
        height_fn=h_fn,
        exclude_rects=[(-35.0, 35.0, -35.0, 35.0), (-12.0, -1.0, -12.0, 48.0)],
        town_radius_m=35.0,
        hill_start_radius_m=47.0,
        fringe_count=120,
        mid_slope_count=260,
        ridge_count=160,
        max_slope_deg=68.0,
        min_spacing_m=2.0,
        seed=108,
    )
    bands = {p["band"] for p in pts}
    assert bands == {"fringe", "mid_slope", "ridge"}
    steep_pts = [p for p in pts if float(p["slope_deg"]) > 42.0]
    assert len(steep_pts) >= 20, "Steep mid-slope hillside should receive lush vegetation/boulders"

    veg_xy = [(p["x"], p["y"]) for p in pts]
    errs = asset_qa.check_hillside_vegetation_coverage(
        veg_xy,
        fringe_radii=(35.0, 47.0),
        north_slope_bounds=(-55.0, 55.0, 47.0, 76.0),
        min_fringe_count=20,
        min_north_slope_count=35,
    )
    assert errs == [], f"Layered biome failed coverage check: {errs}"


def test_v10_hillside_road_terminus_geometry_contract() -> None:
    """North road terminus must generate left/right walls, stairs, gate, 4 lanterns & mirror."""
    plan = terrain_biome.plan_hillside_road_terminus(
        road_center_x=-6.7,
        terminus_y=44.5,
        road_width_m=7.8,
        stair_steps=18,
    )
    assert len(plan["left_retaining_wall"]) == 2
    assert len(plan["right_retaining_wall"]) == 2
    assert plan["left_retaining_wall"][1][0] < plan["right_retaining_wall"][0][0]
    assert len(plan["stair_steps"]) == 18
    for idx in range(1, len(plan["stair_steps"])):
        assert plan["stair_steps"][idx]["cy"] > plan["stair_steps"][idx - 1]["cy"]
        assert plan["stair_steps"][idx]["z_top"] > plan["stair_steps"][idx - 1]["z_top"]
    assert len(plan["lantern_positions_xyz"]) == 4
    assert len(plan["guardrail_segments"]) == 2
    assert "x" in plan["convex_mirror"] and "pole_h" in plan["convex_mirror"]
    assert len(plan["embankment_boulders"]) >= 8


def test_v10_open_streetscape_courtyard_walls_clearance_and_dressing() -> None:
    """Setback walls leave clear sidewalks, expose shopfronts, and allow courtyard props."""
    grid = modular_arch_kit.plan_parcel_street_grid(
        hero_clear_rect=(-10.8, 10.8, -3.5, 9.2),
        south_road_y=(-10.2, -2.4),
        west_road_x=(-10.6, -2.8),
        district_extent_m=34.0,
        wall_setback_m=1.65,
        open_shopfront_gaps=True,
        seed=42,
    )
    walls = grid["courtyard_wall_segments"]
    assert len(walls) >= 6
    assert "courtyard_wall_specs" in grid
    assert any(spec["gate_t"] is not None for spec in grid["courtyard_wall_specs"])

    # Sidewalk dressing at 0.95m offset clears walls set back at 1.65m (`>= 0.50m`)
    curbs = [
        (3.4, -2.4, 32.0, -2.4, 0.0, 1.0),
        (-32.0, -2.4, -10.8, -2.4, 0.0, 1.0),
        (-2.8, 3.2, -2.8, 35.5, 1.0, 0.0),
        (-10.6, -10.4, -10.6, 35.5, -1.0, 0.0),
        (-32.0, -10.2, 32.0, -10.2, 0.0, -1.0),
    ]
    st_plan = street_dressing.plan_street_furniture_along_curbs(
        curbs, lamp_spacing_m=12.0, tree_spacing_m=11.0, prop_spacing_m=9.5, seed=42
    )
    # Check streetlamp overhangs toward road (`(cos(yaw), sin(yaw))` matches `-nx, -ny`)
    assert st_plan["lamps"]
    south_northside_lamps = [lamp for lamp in st_plan["lamps"] if abs(lamp["y"] - (-1.92)) < 0.05]
    assert south_northside_lamps
    for lamp in south_northside_lamps:
        assert math.sin(math.radians(lamp["yaw_deg"])) < -0.9

    furn_pts = [
        (f"{cat}_{idx}", item["x"], item["y"])
        for cat in ("lamps", "tree_grates", "vending_kiosks", "bicycles")
        for idx, item in enumerate(st_plan[cat])
    ]
    wall_errs = asset_qa.check_street_furniture_wall_clearance(
        furn_pts, walls, min_clearance_m=0.35
    )
    assert wall_errs == [], f"Furniture clips wall after setback: {wall_errs}"

    # Courtyard micro-dressing items avoid buildings, roads, and walls
    cy_items = street_dressing.plan_courtyard_micro_dressing(
        (-30.0, 30.0, -30.0, 30.0),
        building_rects=grid["parcel_rects"],
        road_corridors=grid["road_corridors"],
        wall_segments=walls,
        count=24,
        seed=314,
    )
    assert len(cy_items) >= 12
    assert {it["kind"] for it in cy_items} >= {"planter_shrub", "stepping_stones"}


def test_v10_signboard_right_hand_uv_all_four_orientations() -> None:
    """Every exterior normal `(nx, ny)` must yield positive determinant `(nx*ty - ny*tx) > 0`."""
    normals = ((0.0, -1.0), (1.0, 0.0), (0.0, 1.0), (-1.0, 0.0), (0.6, -0.8))
    samples = []
    for idx, nrm in enumerate(normals):
        tx, ty = modular_arch_kit.compute_vertical_face_uv_right(nrm)
        samples.append({"name": f"Sign_{idx}", "normal_xy": nrm, "u_tangent_xy": (tx, ty)})
    assert asset_qa.check_signboard_uv_orientation(samples) == []

    mirrored = [{"name": "BadBackFace", "normal_xy": (0.0, 1.0), "u_tangent_xy": (1.0, 0.0)}]
    bad_errs = asset_qa.check_signboard_uv_orientation(mirrored)
    assert len(bad_errs) == 1 and "MIRRORED_SIGNBOARD_UV" in bad_errs[0]


def test_v10_qa_guards_positive_and_negative_and_api_sync() -> None:
    """Negative & positive checks for all v10 guards + symbol & ADR-019 sync check."""
    # 1. Empty fringe & bald slope failure
    sparse_errs = asset_qa.check_hillside_vegetation_coverage([(10.0, 85.0), (20.0, 90.0)])
    assert any("EMPTY_TOWN_FRINGE_RING" in e for e in sparse_errs)
    assert any("BALD_HILLSIDE_SLOPE" in e for e in sparse_errs)

    # 2. Furniture clipping wall failure vs clean pass
    clip_errs = asset_qa.check_street_furniture_wall_clearance(
        [("Vending_00", 12.0, -1.45)], [(10.0, -1.5, 25.0, -1.5)], min_clearance_m=0.35
    )
    assert len(clip_errs) == 1 and "FURNITURE_CLIPPING_WALL" in clip_errs[0]

    # 3. Studio rig cleanliness positive & negative
    clean_rigs = [
        {
            "name": "CinemaNegativeFill_Left",
            "kind": "negative_fill",
            "visible_glossy": False,
            "visible_shadow": False,
        },
        {"name": "RimFillLight", "kind": "area_fill", "visible_glossy": False},
    ]
    assert asset_qa.check_helper_light_rig_cleanliness(clean_rigs) == []

    leaky_rigs = [
        {
            "name": "CinemaNegativeFill_Left",
            "kind": "negative_fill",
            "visible_glossy": True,
            "visible_shadow": True,
        },
        {"name": "RimFillLight", "kind": "area_fill", "visible_glossy": True},
    ]
    rig_errs = asset_qa.check_helper_light_rig_cleanliness(leaky_rigs)
    assert sum("STUDIO_RIG_REFLECTION_LEAK" in e for e in rig_errs) == 2
    assert sum("NEGATIVE_FILL_SHADOW_LEAK" in e for e in rig_errs) == 1

    # 4. API & ADR-019 documentation presence
    assert hasattr(terrain_biome, "build_hillside_road_terminus")
    assert hasattr(street_dressing, "populate_courtyard_dressing")
    assert hasattr(asset_qa, "audit_v10_environment_craft")
    assert hasattr(stylized_shader, "build_biome_terrain_material")
    assert hasattr(lighting_env, "add_negative_fill_flag")

    decisions_text = (ROOT / "docs" / "DECISIONS.md").read_text(encoding="utf-8")
    assert "ADR-019" in decisions_text

    # 5. Hero tree trunk tapers cleanly above fork_z (no flat stump cap) & side window hoods use Rx
    skel = env_details.generate_tree_skeleton(seed=1988, trunk_height=2.25, trunk_radius=0.14)
    trunk = skel[0]
    assert trunk["radii"][-1] < trunk["radii"][-2] * 0.45
    assert trunk["points"][-1][2] > trunk["points"][-2][2]
    mak_src = (ROOT / "blender_lib" / "modular_arch_kit.py").read_text(encoding="utf-8")
    assert "rot_deg=(18.0, 0.0, yaw)" in mak_src
    assert "tilt_y" not in mak_src
