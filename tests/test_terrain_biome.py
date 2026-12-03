"""Offline pure-Python unit tests for `blender_lib.terrain_biome`."""

from __future__ import annotations

import math

from blender_lib import terrain_biome as tb


def test_sample_terrain_height_flat_to_hill_continuity() -> None:
    # Urban core remains strictly flat inside flat_radius_m
    for x, y in ((0.0, 0.0), (5.0, -8.0), (-15.0, 10.0), (0.0, 21.9)):
        assert tb.sample_terrain_height(x, y, flat_radius_m=22.0, transition_m=18.0) == 0.0

    # Far hills rise smoothly above 0
    z_far = tb.sample_terrain_height(55.0, 65.0, flat_radius_m=22.0, transition_m=18.0)
    assert z_far > 2.0

    # Pure natural mountain mode (`flat_radius_m == 0.0`) starts rolling immediately
    z_nat = tb.sample_terrain_height(12.0, 14.0, flat_radius_m=0.0, hill_amp_m=16.0)
    assert z_nat > 0.0


def test_slope_and_foundation_skirt_prevent_floating_on_hills() -> None:
    def slope_fn(x: float, y: float) -> float:
        return 0.25 * x + 0.1 * y

    slope = tb.sample_terrain_slope_deg(10.0, 4.0, height_fn=slope_fn)
    expected = math.degrees(math.atan(math.hypot(0.25, 0.1)))
    assert abs(slope - expected) < 0.05

    corners = [(-2.0, -2.0), (2.0, -2.0), (2.0, 2.0), (-2.0, 2.0)]
    skirt = tb.compute_foundation_skirt_depth(
        corners, slope_fn, target_floor_z=1.0, min_embed_m=0.35
    )
    # Min terrain at (-2, -2) is -0.7 -> skirt >= 1.0 - (-0.7) + 0.35 = 2.05
    assert skirt >= 2.05


def test_generate_biome_scatter_respects_exclusions_spacing_and_slope() -> None:
    exclude = [(-24.0, 24.0, -24.0, 24.0)]
    pts = tb.generate_biome_scatter_points(
        (-85.0, 85.0, -85.0, 85.0),
        exclude_rects=exclude,
        count=90,
        min_spacing_m=3.0,
        min_altitude_m=0.25,
        max_slope_deg=35.0,
        seed=88,
    )
    assert len(pts) >= 45
    valid_kinds = {"canopy_tree", "pine_tree", "shrub", "boulder", "grass_tuft"}
    for i, p in enumerate(pts):
        assert p["kind"] in valid_kinds
        assert p["z"] >= 0.25
        assert p["slope_deg"] <= 35.0
        assert not (-24.0 <= p["x"] <= 24.0 and -24.0 <= p["y"] <= 24.0)
        for j in range(i + 1, len(pts)):
            d = math.hypot(p["x"] - pts[j]["x"], p["y"] - pts[j]["y"])
            assert d >= 3.0 - 1e-3
