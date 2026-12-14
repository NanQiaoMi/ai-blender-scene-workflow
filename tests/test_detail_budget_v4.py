"""Gate 3 v4 (E3): material x screen-tier matrix, Cam_04 flat-wall & hero foliage calibration."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from blender_lib.craft_kit import leaf_cluster_mesh
from blender_lib.detail_metrics import (
    compute_mesh_detail_metrics,
    evaluate_detail_budget,
    resolve_detail_budget,
)
from blender_lib.kits import plan_environments
from blender_lib.kits.measure import measure_piece
from blender_lib.kits.model import resolve_slots
from blender_lib.material_standards import geometry_rules_for_tier
from blender_lib.screen_budget import effective_tier
from tests.test_detail_budget import _grid_wall, _merge

REPO = Path(__file__).resolve().parents[1]
VINTAGE = REPO / "scenes" / "vintage_old_school" / "scene_manifest.json"
HILLSIDE = REPO / "scenes" / "hillside_approach" / "scene_manifest.json"


def _codes(issues: list[str]) -> set[str]:
    return {i.split("[", 1)[0] for i in issues}


def _measure_scene_parts(
    manifest_path: Path, wanted_ids: set[str]
) -> tuple[dict, dict[str, tuple[dict, dict]]]:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assets = {a["id"]: a for a in manifest["assets"]}
    out: dict[str, tuple[dict, dict]] = {}
    for env, plan in zip(manifest["environments"], plan_environments(manifest), strict=True):
        part_names = env.get("asset_ids") or {}
        for part in plan.parts:
            aid = part_names.get(part.part) or f"{env['id']}_{part.part}"
            if aid not in wanted_ids:
                continue
            slots = resolve_slots(env, part.roles)
            measured = measure_piece(part.piece, part.params, part.roles, slots)
            out[aid] = (assets[aid], measured["metrics"])
    return manifest, out


# ------------------------------------------------------------------ material x screen-tier matrix


def test_geometry_rules_for_tier_resolves_thresholds_and_strips_by_tier() -> None:
    hero = geometry_rules_for_tier("hero")
    mid = geometry_rules_for_tier("mid")
    small = geometry_rules_for_tier("small")
    for rules in (hero, mid, small):
        assert all("by_tier" not in r for r in rules.values())

    assert hero["masonry"]["max_plain_area_ratio"] == pytest.approx(0.25)
    assert hero["masonry"]["min_parts_per_m2"] == pytest.approx(4.0)
    assert hero["masonry"]["min_faces_per_m2"] == pytest.approx(6.0)

    assert mid["masonry"]["max_plain_area_ratio"] == pytest.approx(0.40)
    assert mid["masonry"]["min_parts_per_m2"] == pytest.approx(2.0)
    assert mid["masonry"]["min_faces_per_m2"] == pytest.approx(4.0)

    assert small["masonry"]["max_plain_area_ratio"] == pytest.approx(0.60)
    assert small["masonry"]["min_parts_per_m2"] is None
    assert small["masonry"]["min_faces_per_m2"] == pytest.approx(4.0)

    assert hero["plaster"]["max_plain_area_ratio"] == pytest.approx(0.30)
    assert mid["plaster"]["max_plain_area_ratio"] == pytest.approx(0.50)
    assert small["plaster"]["max_plain_area_ratio"] is None

    assert hero["foliage"]["max_part_area_m2"] == pytest.approx(0.25)
    assert mid["foliage"]["max_part_area_m2"] == pytest.approx(0.50)
    assert small["foliage"]["max_part_area_m2"] == pytest.approx(1.5)


def test_architecture_plain_panel_budget_scales_with_tier_and_respects_overrides() -> None:
    hero = resolve_detail_budget({"id": "w", "tier": "hero", "collection": "01_Architecture"})
    mid = resolve_detail_budget({"id": "w", "tier": "mid", "collection": "01_Architecture"})
    small = resolve_detail_budget({"id": "w", "tier": "small", "collection": "01_Architecture"})
    assert hero["max_plain_area_ratio"] == pytest.approx(0.25)
    assert mid["max_plain_area_ratio"] == pytest.approx(0.45)
    assert small["max_plain_area_ratio"] == pytest.approx(0.60)

    over = resolve_detail_budget(
        {
            "id": "w",
            "tier": "hero",
            "collection": "01_Architecture",
            "detail_budget": {"max_plain_area_ratio": 0.55},
        }
    )
    assert over["max_plain_area_ratio"] == pytest.approx(0.55)


# ------------------------------------------------------------------ Cam_04 & hillside flat walls


def test_blank_wall_baseline_fails_v4_plain_panels() -> None:
    """v4 baseline: an unbroken hero facade slab (>25% plain) fails DETAIL_PLAIN_PANELS."""
    v, f = _grid_wall(10.0, 7.5, 4, 3)
    metrics = compute_mesh_detail_metrics(v, f, face_materials=["SLOT_BRICK_RED"] * len(f))
    budget = resolve_detail_budget({"id": "w", "tier": "hero", "collection": "01_Architecture"})
    codes = _codes(evaluate_detail_budget(metrics, budget, label="blank_wall"))
    assert "DETAIL_PLAIN_PANELS" in codes


@pytest.mark.parametrize(
    "aid",
    [
        "ext_facade_wall_bay_l1",
        "ext_facade_north_south_ends",
        "ext_adjacent_school_wing",
        "wing_wall_east",
    ],
)
def test_vintage_cam04_rebuilt_walls_pass_v4_plain_panels(aid: str) -> None:
    """E4 rebuild: Cam_04 facade/wing walls with masonry relief clear v4 <= 25% plain panels."""
    manifest, parts = _measure_scene_parts(VINTAGE, {aid})
    asset, metrics = parts[aid]
    tier = effective_tier(asset, manifest)
    budget = resolve_detail_budget({**asset, "tier": tier}, manifest)
    codes = _codes(evaluate_detail_budget(metrics, budget, label=aid))
    assert "DETAIL_PLAIN_PANELS" not in codes, (aid, metrics["plain_area_ratio"], codes)


def test_hillside_pilot_plain_walls_v4_calibration() -> None:
    """E5 rebuild clears DETAIL_PLAIN_PANELS on hill_wall; shop1_wall_east still fails."""
    manifest, parts = _measure_scene_parts(HILLSIDE, {"hill_wall", "shop1_wall_east"})
    for aid, expect_fail in (("hill_wall", False), ("shop1_wall_east", True)):
        asset, metrics = parts[aid]
        tier = effective_tier(asset, manifest)
        budget = resolve_detail_budget({**asset, "tier": tier}, manifest)
        codes = _codes(evaluate_detail_budget(metrics, budget, label=aid))
        assert ("DETAIL_PLAIN_PANELS" in codes) is expect_fail, (
            aid,
            metrics["plain_area_ratio"],
            codes,
        )


def test_well_articulated_wall_passes_v4_plain_panels() -> None:
    """A hero wall broken by real openings (0.5 m piers) has <= 25% plain panels and passes."""
    nx, nz = 16, 6  # 8 m x 3 m wall in 0.5 m cells
    v, f = _grid_wall(8.0, 3.0, nx, nz)
    windows = [(0.5 + 1.5 * i, 0.5, 1.5 + 1.5 * i, 2.5) for i in range(5)]

    def inside(i: int, k: int) -> bool:
        x, z = (i + 0.5) * 0.5, (k + 0.5) * 0.5
        return any(x0 <= x <= x1 and z0 <= z <= z1 for x0, z0, x1, z1 in windows)

    cut_faces = [face for n, face in enumerate(f) if not inside(n % nx, n // nx)]
    metrics = compute_mesh_detail_metrics(v, cut_faces)
    budget = resolve_detail_budget({"id": "w", "tier": "hero", "collection": "01_Architecture"})
    assert "DETAIL_PLAIN_PANELS" not in _codes(evaluate_detail_budget(metrics, budget))


# ------------------------------------------------------------------ hero foliage calibration


def test_hero_foliage_rejects_oversized_leaf_cards_and_passes_leaf_clusters() -> None:
    """1.1 m^2 leaf cards (Cam_04 sycamore scale) fail at hero/mid; 0.01 m^2 clusters pass."""
    card = _grid_wall(1.05, 1.05, 1, 1)
    card_m = compute_mesh_detail_metrics(*card, face_materials=["SLOT_FOLIAGE_LEAF"])
    for tier in ("hero", "mid"):
        b = resolve_detail_budget({"id": "t", "tier": tier, "collection": "04_Foliage"})
        assert "DETAIL_BLOB_FOLIAGE" in _codes(evaluate_detail_budget(card_m, b)), tier

    cluster = _merge(
        *[leaf_cluster_mesh((s * 1.5, 0.0, 2.0), (0.8, 0.8, 0.6), s, leaves=80) for s in range(3)]
    )
    cluster_m = compute_mesh_detail_metrics(
        *cluster, face_materials=["SLOT_FOLIAGE_LEAF"] * len(cluster[1])
    )
    hero_b = resolve_detail_budget({"id": "t", "tier": "hero", "collection": "04_Foliage"})
    assert "DETAIL_BLOB_FOLIAGE" not in _codes(evaluate_detail_budget(cluster_m, hero_b))
