"""Pure-Python unit tests for v8 continuous crossroad, parcel grid, 4 styles, and QA guards."""

from __future__ import annotations

from blender_lib import asset_qa, env_worldbuilding, modular_arch_kit, terrain_biome


def test_v8_crossroad_layout_has_zero_road_blockage() -> None:
    """Both south and west avenues must stay 100% unobstructed across the full intersection."""
    layout = env_worldbuilding.compute_street_corner_layout(
        hero_sidewalk_xy=(-2.8, 2.8, -2.4, 2.4),
        road_width_m=7.8,
        extent_m=34.0,
    )
    assert len(layout["outer_blocks"]) == 5

    sy0, sy1 = layout["south_road_y"]
    wx0, wx1 = layout["west_road_x"]
    rb_x0, rb_x1, rb_y0, rb_y1 = layout["road_bounds"]
    road_corridors = [
        (rb_x0, rb_x1, sy0, sy1),
        (wx0, wx1, rb_y0, rb_y1),
    ]
    sidewalk_blockers = [
        (
            blk["id"],
            (
                float(blk["x_min"]),
                float(blk["x_max"]),
                float(blk["y_min"]),
                float(blk["y_max"]),
            ),
        )
        for blk in layout["outer_blocks"]
    ]
    errs = asset_qa.check_road_corridor_unobstructed(
        road_corridors, sidewalk_blockers, margin_m=0.05
    )
    assert errs == [], f"Sidewalk slabs still block road corridors: {errs}"


def test_v8_parcel_street_grid_aligned_and_diverse() -> None:
    """Street-front parcel grid must avoid roads/overlaps and cycle across all 4 styles."""
    grid = modular_arch_kit.plan_parcel_street_grid(
        hero_clear_rect=(-10.8, 10.8, -3.5, 9.2),
        south_road_y=(-10.2, -2.4),
        west_road_x=(-10.6, -2.8),
        district_extent_m=34.0,
        alley_gap_m=1.1,
        seed=42,
    )
    plots = grid["plots"]
    parcel_rects = grid["parcel_rects"]
    corridors = grid["road_corridors"]
    wall_segments = grid["courtyard_wall_segments"]

    assert len(plots) >= 24
    assert len(plots) == len(parcel_rects)
    assert len(wall_segments) >= 6

    # Verify zero inter-parcel overlap
    for i in range(len(parcel_rects)):
        ax0, ax1, ay0, ay1 = parcel_rects[i]
        for j in range(i + 1, len(parcel_rects)):
            bx0, bx1, by0, by1 = parcel_rects[j]
            overlaps = not (ax1 <= bx0 or bx1 <= ax0 or ay1 <= by0 or by1 <= ay0)
            assert not overlaps, (
                f"Parcels {i} and {j} overlap: {parcel_rects[i]} vs {parcel_rects[j]}"
            )

    # Verify zero parcel encroachment and zero courtyard wall encroachment onto roads
    building_blockers = [(p["id"], r) for p, r in zip(plots, parcel_rects, strict=True)]
    assert (
        asset_qa.check_road_corridor_unobstructed(corridors, building_blockers, margin_m=0.1) == []
    )

    wall_blockers = [
        (
            f"Wall_{idx}",
            (min(x0, x1), max(x0, x1), min(y0, y1), max(y0, y1)),
        )
        for idx, (x0, y0, x1, y1) in enumerate(wall_segments)
    ]
    assert asset_qa.check_road_corridor_unobstructed(corridors, wall_blockers, margin_m=0.01) == []

    # Verify all 4 styles represented and >= 3 unique primary wall materials
    styles_used = {p["style"] for p in plots}
    assert styles_used == set(modular_arch_kit.BUILDING_STYLE_PRESETS)

    primary_mats = [modular_arch_kit.BUILDING_STYLE_PRESETS[p["style"]]["slots"][0] for p in plots]
    assert asset_qa.check_district_material_diversity(primary_mats, min_unique_materials=3) == []


def test_v8_blueprint_corner_safe_bays_and_balcony_doors() -> None:
    """Narrow walls drop to 1 bay, balcony walls carry a balcony_door, and styles vary slots."""
    narrow_bp = modular_arch_kit.generate_building_blueprint(
        seed=7,
        style="machiya_townhouse",
        width_x=4.2,
        depth_y=3.5,
        floors=2,
    )
    assert narrow_bp["facades"]["front"]["bays"] == 1
    assert narrow_bp["facades"]["left"]["bays"] == 1
    assert narrow_bp["slots"][0] == "SLOT_YAKISUGI_CHARRED"

    wide_bp = modular_arch_kit.generate_building_blueprint(
        seed=11,
        style="timber_inn",
        width_x=6.8,
        depth_y=5.0,
        floors=3,
    )
    assert wide_bp["facades"]["front"]["bays"] == 3
    assert wide_bp["facades"]["left"]["bays"] == 2
    assert wide_bp["slots"][0] == "SLOT_DISTRICT_PLASTER"

    # Across deterministic seeds, every floor-2 wall with a balcony must include a balcony_door
    balcony_checked = 0
    for s in range(1, 30):
        for style in modular_arch_kit.BUILDING_STYLE_PRESETS:
            bp = modular_arch_kit.generate_building_blueprint(seed=s, style=style)
            for facade in bp["facades"].values():
                if facade["has_balcony"]:
                    balcony_checked += 1
                    assert "balcony_door" in facade["floors"][1]
    assert balcony_checked >= 15

    # Terrain ridge check: flat city center stays exact zero, outer hill varies
    assert terrain_biome.sample_terrain_height(4.0, -5.0, flat_radius_m=36.0) == 0.0
    h_vals = {
        round(terrain_biome.sample_terrain_height(x, 68.0, flat_radius_m=36.0), 3)
        for x in (-40.0, -25.0, 0.0, 25.0, 40.0)
    }
    assert len(h_vals) >= 4


def test_v8_qa_guards_positive_and_negative() -> None:
    """Positive & negative regression tests for v8 road, tree-clearance, and material QA."""
    corridors = [(-40.0, 40.0, -10.2, -2.4), (-10.6, -2.8, -40.0, 40.0)]

    # Road obstruction: clean vs encroaching sidewalk slab
    assert (
        asset_qa.check_road_corridor_unobstructed(
            corridors, [("SafeBlock", (2.0, 12.0, 2.0, 12.0))], margin_m=0.05
        )
        == []
    )
    bad_road = asset_qa.check_road_corridor_unobstructed(
        corridors, [("WestOpp_Bad", (-30.0, 2.0, -2.4, 30.0))], margin_m=0.05
    )
    assert len(bad_road) == 1
    assert "ROAD_CORRIDOR_BLOCKED" in bad_road[0]

    # Vegetation vs building clearance: clean vs tree inside house footprint
    houses = [("House_A", (10.0, 16.0, 10.0, 15.0))]
    assert (
        asset_qa.check_vegetation_building_clearance(
            [("Tree_Safe", 20.0, 20.0, 1.2)], houses, min_clearance_m=0.25
        )
        == []
    )
    bad_tree = asset_qa.check_vegetation_building_clearance(
        [("Tree_Clip", 13.0, 12.5, 1.1)], houses, min_clearance_m=0.25
    )
    assert len(bad_tree) == 1
    assert "VEGETATION_PIERCING_BUILDING" in bad_tree[0]

    # Material diversity: 3 distinct vs all identical plaster
    assert (
        asset_qa.check_district_material_diversity(
            ["MatA", "MatB", "MatC"] * 4, min_unique_materials=3, min_buildings=8
        )
        == []
    )
    bad_mats = asset_qa.check_district_material_diversity(
        ["SLOT_DISTRICT_PLASTER"] * 12, min_unique_materials=3, min_buildings=8
    )
    assert len(bad_mats) == 1
    assert "MONOTONE_DISTRICT_MATERIALS" in bad_mats[0]
