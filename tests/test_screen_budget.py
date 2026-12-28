"""Camera-driven detail budget (blender_lib/screen_budget.py)."""

from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pytest

from blender_lib.detail_metrics import resolve_detail_budget
from blender_lib.screen_budget import (
    MAX_TEXTURE_PX,
    asset_screen_budget,
    box_surface_samples,
    derive_tier,
    effective_tier,
    euler_xyz_matrix,
    manifest_cameras,
    measure_points,
    mismatch,
    screen_budget_report,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
CAM = {
    "id": "Cam_A",
    "resolution": [1000, 1000],
    "lens_mm": 36.0,  # focal == sensor: 1 m at 1 m depth spans the whole 1000 px frame
    "location_m": [0.0, -10.0, 1.0],
    "target_m": [0.0, 0.0, 1.0],
}


def _asset(aid: str, dims: tuple[float, float, float], loc=(0.0, 0.0, 0.0), tier="mid") -> dict:
    return {
        "id": aid,
        "tier": tier,
        "collection": "03_Props",
        "dimensions_m": {"width_x": dims[0], "depth_y": dims[1], "height_z": dims[2]},
        "transform": {"location_m": list(loc), "rotation_deg": [0, 0, 0], "scale": [1, 1, 1]},
    }


def _manifest(*assets: dict, **extra) -> dict:
    return {"cameras": [CAM], "assets": list(assets), **extra}


def test_derive_tier_thresholds() -> None:
    assert derive_tier(0.6) == "hero"
    assert derive_tier(0.25) == "hero"
    assert derive_tier(0.1) == "mid"
    assert derive_tier(0.02) == "small"
    assert derive_tier(0.005) == "silhouette"
    assert derive_tier(None) is None


def test_euler_matches_blender_xyz_order() -> None:
    m = euler_xyz_matrix((0, 0, 90))
    assert np.allclose(m @ [1, 0, 0], [0, 1, 0])
    m = euler_xyz_matrix((90, 0, 90))  # X first, then Z
    assert np.allclose(m @ [0, 1, 0], [0, 0, 1])


def test_box_samples_cover_surface() -> None:
    pts = box_surface_samples((2.0, 1.0, 3.0))
    assert np.allclose(pts.min(axis=0), [-1.0, -0.5, 0.0])
    assert np.allclose(pts.max(axis=0), [1.0, 0.5, 3.0])
    assert len(pts) > 50


def test_measure_known_size() -> None:
    # A 2 m tall pole-ish box 10 m away: 2 m / 10 m * 1000 px = 200 px tall, 20 px wide.
    rec = asset_screen_budget(_asset("p", (0.2, 0.2, 2.0)), _manifest(_asset("p", (0.2, 0.2, 2.0))))
    w, h = rec["max_screen_px"], 1000
    assert rec["shares"]["Cam_A"] == pytest.approx(math.sqrt(20 * 200) / h, rel=0.08)
    assert w == pytest.approx(math.sqrt(20 * 200), rel=0.08)
    assert rec["derived_tier"] == "mid"
    # Nearest face is 9.9 m away; 1 px = 9.9 mm there.
    assert rec["near_m"] == pytest.approx(9.9, abs=0.01)
    assert rec["mm_per_px"] == pytest.approx(9.9, rel=0.01)
    assert rec["min_bevel_m"] == pytest.approx(1.5 * 0.0099, rel=0.02)
    assert rec["texel_px_per_m"] == pytest.approx(101, abs=1)
    assert rec["max_tile_m"] == pytest.approx(MAX_TEXTURE_PX / 101, rel=0.02)


def test_offscreen_and_behind_are_unseen() -> None:
    behind = _asset("b", (1, 1, 1), loc=(0, -20, 0))
    aside = _asset("s", (1, 1, 1), loc=(50, 0, 0))
    rep = screen_budget_report(_manifest(behind, aside))
    assert set(rep["unseen"]) == {"b", "s"}
    assert all(r["derived_tier"] is None for r in rep["assets"])


def test_sliver_is_not_a_hero() -> None:
    # A box whose top edge only just peeks into the bottom of the frame spans the full width but
    # covers a few pixels: area-based share keeps it out of hero.
    cam = {**CAM, "location_m": [0.0, -10.0, 20.0], "target_m": [0.0, 0.0, 20.0]}
    pts = box_surface_samples((40.0, 1.0, 15.08))
    m = measure_points(pts, cam)
    assert m is not None
    assert m["box_px"][0] == 1000
    assert m["share"] < 0.25


def test_instances_and_scatter_count() -> None:
    far = _asset("tree", (1.0, 1.0, 1.0), loc=(0, 200, 0), tier="small")
    inst = {
        "id": "tree_near",
        "asset_id": "tree",
        "transform": {"location_m": [0, -6, 0.5], "rotation_deg": [0, 0, 0], "scale": [1, 1, 1]},
    }
    rec = asset_screen_budget(far, _manifest(far, instances=[inst]))
    assert rec["placement"] == "tree_near"
    assert rec["derived_tier"] == "hero"
    tuft = _asset("tuft", (0.2, 0.2, 0.2), loc=(0, 500, 0), tier="small")
    scatter = {
        "id": "grass",
        "asset_ids": ["tuft"],
        "bounds_min_m": [-5, -8, 0],
        "bounds_max_m": [5, 5, 0],
        "count": 10,
        "scale_range": [0.5, 2.0],
    }
    rec = asset_screen_budget(tuft, _manifest(tuft, scatter_systems=[scatter]))
    assert rec["placement"] == "grass (scatter)"
    assert rec["near_m"] < 3.0


def test_mismatch_and_auto_tier() -> None:
    near = _asset("near", (1, 1, 2), loc=(0, -7, 0), tier="small")
    far = _asset("far", (0.3, 0.3, 0.3), loc=(0, 30, 0.5), tier="hero")
    leaf = _asset("leaf", (1, 1, 2), loc=(0, -7, 0), tier="foliage")
    rep = screen_budget_report(_manifest(near, far, leaf))
    assert rep["under"] == ["near"] and rep["over"] == ["far"]
    assert mismatch({"declared_tier": "auto", "derived_tier": "hero"}) is None
    horizon = {"declared_tier": "mid", "derived_tier": "hero", "collection": "07_Horizon"}
    assert mismatch(horizon) is None
    m = _manifest(near, far)
    assert effective_tier({**near, "tier": "auto"}, m) == "hero"
    assert effective_tier({**far, "tier": "auto"}, m) == "small"  # silhouette → small
    assert effective_tier({**near, "tier": "auto"}, {"assets": []}) == "mid"  # no cameras
    assert effective_tier(near, m) == "small"  # declared tiers are left alone


def test_resolve_detail_budget_uses_auto_tier_and_screen_texel() -> None:
    near = _asset("near", (1, 1, 2), loc=(0, -7, 0), tier="auto")
    b = resolve_detail_budget(near, _manifest(near))
    assert b["tier"] == "hero" and b["tier_source"] == "auto"
    expected = asset_screen_budget(near, _manifest(near))["texel_px_per_m"]
    assert b["texel_density_px_per_m"] == expected
    assert b["min_bevel_m"] > 0
    declared = resolve_detail_budget({**near, "tier": "mid"}, _manifest(near))
    assert declared["tier"] == "mid" and "tier_source" not in declared


def test_single_camera_manifests_are_supported() -> None:
    m = json.loads(
        (REPO_ROOT / "scenes/demo_cozy_corner_v4/scene_manifest.json").read_text(encoding="utf-8")
    )
    m.pop("cameras")  # v4 has cameras[] since P6a; the legacy single "camera" must still work
    m["assets"] = [a for a in m["assets"] if not a.get("generated_by")]
    m.pop("instances", None)
    assert [c["id"] for c in manifest_cameras(m)] == ["camera"]
    rep = screen_budget_report(m)
    assert len(rep["cameras"]) == 1
    assert not rep["unseen"]


def test_school_scene_report_is_sane() -> None:
    m = json.loads(
        (REPO_ROOT / "scenes/vintage_old_school/scene_manifest.json").read_text(encoding="utf-8")
    )
    rep = screen_budget_report(m)
    assert len(rep["cameras"]) == 8
    by_id = {r["id"]: r for r in rep["assets"]}
    floor = by_id["arch_floor_plank_bay"]
    assert floor["derived_tier"] == "hero"
    assert floor["near_m"] > 0.5  # nearest on-frame floor, not the patch under the lens
    for r in rep["assets"]:
        if r["derived_tier"]:
            assert 0 < r["max_share"] <= 1.0
            assert r["min_bevel_m"] > 0 and r["max_tile_m"] > 0


def test_cli_lists_mismatches_and_strict_exit(tmp_path: Path, capsys) -> None:
    from tools.manifest_tool import main

    near = _asset("near", (1, 1, 2), loc=(0, -7, 0), tier="small")
    path = tmp_path / "scene_manifest.json"
    path.write_text(json.dumps(_manifest(near)), encoding="utf-8")
    out_json = tmp_path / "qa" / "screen_budget.json"
    assert main(["screen-budget", str(path), "--json", str(out_json)]) == 0
    out = capsys.readouterr().out
    assert "under=1" in out and "UNDER | near | small → hero" in out
    assert json.loads(out_json.read_text())["under"] == ["near"]
    assert main(["screen-budget", str(path), "--strict"]) == 1
