"""Unit tests for v6 world-building engine, twilight cloud sky & enclosure QA."""

from __future__ import annotations

from pathlib import Path

from blender_lib import asset_qa, env_worldbuilding, geo_primitives, lighting_env

ROOT = Path(__file__).resolve().parent.parent


def test_compute_street_corner_layout_and_determinism() -> None:
    layout = env_worldbuilding.compute_street_corner_layout(
        (-2.8, 2.8, -2.4, 2.4), road_width_m=8.0, outer_sidewalk_w=3.2, extent_m=32.0
    )
    assert layout["road_bounds"] == (-32.0, 32.0, -32.0, 32.0)
    assert layout["south_road_y"] == (-10.4, -2.4)
    assert layout["west_road_x"] == (-10.8, -2.8)
    assert len(layout["outer_blocks"]) == 5
    assert len(layout["crosswalks"]) == 10
    assert len(layout["curb_segments"]) == 4


def test_generate_wet_leaf_scatter_points_biases_toward_curb() -> None:
    segs = [(-2.8, -2.4, 2.8, -2.4, 0.0, 1.0)]
    pts_a = env_worldbuilding.generate_wet_leaf_scatter_points(
        segs, count_per_segment=40, band_width_m=0.5, seed=99
    )
    pts_b = env_worldbuilding.generate_wet_leaf_scatter_points(
        segs, count_per_segment=40, band_width_m=0.5, seed=99
    )
    assert pts_a == pts_b
    assert len(pts_a) == 40
    # Average quadratic offset must hug curb (well under half the band width)
    avg_off = sum(p["offset_m"] for p in pts_a) / len(pts_a)
    assert avg_off < 0.25


def test_compute_skyline_silhouette_ring_geometry_bounds() -> None:
    specs = env_worldbuilding.compute_skyline_silhouette_ring(
        (0.0, 0.0), inner_radius_m=18.0, outer_radius_m=30.0, count=16, seed=101
    )
    assert len(specs) == 16
    for sp in specs:
        dist = (sp["cx"] ** 2 + sp["cy"] ** 2) ** 0.5
        assert 17.9 <= dist <= 30.1
        assert sp["height_z"] >= 5.5


def test_check_ground_horizon_coverage_catches_floating_slab_and_passes_full_street() -> None:
    # Old floating 5.6m x 4.8m slab seen from left-3/4 or bird's-eye angle exposes void!
    floating_errs = asset_qa.check_ground_horizon_coverage(
        (-3.85, -4.45, 1.85),
        (0.15, 0.10, 1.35),
        (-2.8, -2.4, 0.0),
        (2.8, 2.4, 0.145),
        lens_mm=38.0,
        max_ground_dist_m=20.0,
    )
    assert any("GROUND_HORIZON_VOID_EXPOSED" in e for e in floating_errs)

    # Seamless 64m x 64m street intersection encloses all lower-frustum rays within 20m
    street_errs = asset_qa.check_ground_horizon_coverage(
        (-3.85, -4.45, 1.85),
        (0.15, 0.10, 1.35),
        (-32.0, -32.0, -0.12),
        (32.0, 32.0, 0.145),
        lens_mm=38.0,
        max_ground_dist_m=20.0,
    )
    assert street_errs == []


def test_v6_exports_and_docs_sync() -> None:
    for mod, attrs in (
        (geo_primitives, ("mark_sharp_edges_by_angle", "build_mesh_object")),
        (
            env_worldbuilding,
            (
                "build_seamless_street_intersection",
                "build_layered_garden_wall_segment",
                "build_detailed_machiya_facade",
                "build_utility_pole_and_wires",
                "build_wet_fallen_leaves_cluster",
                "build_distant_skyline_ring",
            ),
        ),
        (lighting_env, ("setup_twilight_cloud_sky", "add_distant_bokeh_practicals")),
        (asset_qa, ("check_ground_horizon_coverage", "audit_environment_enclosure")),
    ):
        for attr in attrs:
            assert callable(getattr(mod, attr)), f"Missing callable {mod.__name__}.{attr}"

    assert "ADR-015" in (ROOT / "docs" / "DECISIONS.md").read_text(encoding="utf-8")
    assert "env_worldbuilding" in (ROOT / "AGENTS.md").read_text(encoding="utf-8")
    assert "setup_twilight_cloud_sky" in (ROOT / "docs" / "MODELING_CRAFT_GUIDE.md").read_text(
        encoding="utf-8"
    )
