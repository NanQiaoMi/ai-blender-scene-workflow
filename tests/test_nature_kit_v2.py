"""Tests for E5 Nature Kit v2 (4-level hero broadleaf + stratified boulders) & Hillside Kit v2."""

from __future__ import annotations

from blender_lib.detail_metrics import (
    compute_mesh_detail_metrics,
    evaluate_detail_budget,
    resolve_detail_budget,
)
from blender_lib.feature_check import MEASURES, MeshFaces
from blender_lib.kits import plan_environments
from blender_lib.kits.measure import RecordingBMesh
from blender_lib.kits.nature import build_hero_broadleaf_data
from blender_lib.kits.pieces import build_piece


def test_nature_kit_defaults_omit_v2_keys() -> None:
    m = {
        "environments": [
            {
                "id": "land",
                "kit": "terrain",
                "origin_m": [0.0, 0.0, 0.0],
                "params": {"width": 60.0, "depth": 60.0, "scatter": {"max_instances": 12}},
            }
        ]
    }
    (plan,) = plan_environments(m)
    assert not plan.issues
    for p in plan.parts:
        if p.piece == "tree_broadleaf":
            assert "levels" not in p.params
        if p.piece == "boulder":
            assert "strata" not in p.params


def test_hero_broadleaf_v2_meets_e1_leaf_count_and_e3_v4_budget() -> None:
    slots = ["SLOT_BARK_TREE", "SLOT_FOLIAGE_LEAF"]
    data = build_hero_broadleaf_data(
        {"height": 8.0, "seed": 17, "levels": 4, "leaf_count": 6800, "leaf_size": 0.22},
        {"bark": 0, "leaf": 1},
    )
    fmats = [slots[i] for i in data["face_materials"]]
    metrics = compute_mesh_detail_metrics(data["verts"], data["faces"], face_materials=fmats)
    budget = resolve_detail_budget({"id": "tree", "tier": "hero", "collection": "04_Foliage"})
    assert evaluate_detail_budget(metrics, budget, label="tree") == []
    assert metrics["families"]["foliage"]["max_part_area_m2"] <= 0.25

    mf = MeshFaces(data["verts"], data["faces"], fmats)
    leaf_count = MEASURES["count"](
        mf, {"kind": "count", "where": {"slot": "FOLIAGE"}, "size_m": [0.06, 0.4]}
    )
    assert leaf_count["value"] >= 6000
    assert len(data["face_uvs"]) == len(data["faces"])
    # Leaf faces have valid explicit [0..1] UVs
    leaf_uvs = [uvs for uvs, m in zip(data["face_uvs"], fmats, strict=True) if "FOLIAGE" in m]
    assert all(0.0 <= u <= 1.0 and 0.0 <= v <= 1.0 for tri in leaf_uvs for u, v in tri)


def test_boulder_strata_v2_builds_valid_geometry() -> None:
    bm_default = RecordingBMesh()
    build_piece(bm_default, "boulder", {"size": 1.4, "seed": 5}, ["rock"])
    bm_strata = RecordingBMesh()
    build_piece(bm_strata, "boulder", {"size": 1.4, "seed": 5, "strata": True}, ["rock"])
    # Stratified rock adds extra cleavage ring resolution while staying clean of plain panels
    assert len(bm_strata.faces) > len(bm_default.faces)
    metrics = compute_mesh_detail_metrics(
        [v.co for v in bm_strata.verts],
        [[v.index for v in f.verts] for f in bm_strata.faces],
        face_materials=["SLOT_STONE_GRANITE"] * len(bm_strata.faces),
    )
    assert metrics["plain_area_ratio"] == 0.0


def test_hillside_v2_defaults_unchanged_and_masonry_v2_clears_debt() -> None:
    base_env = {"id": "hill", "kit": "hillside", "origin_m": [0.0, 0.0, 0.0], "params": {}}
    (base_plan,) = plan_environments({"environments": [base_env]})
    assert not any("masonry_v2" in p.params for p in base_plan.parts)

    v2_env = {
        "id": "hill",
        "kit": "hillside",
        "origin_m": [0.0, 0.0, 0.0],
        "params": {"masonry_v2": True, "stairs": {"width": 4.6, "steps": 27}},
    }
    (v2_plan,) = plan_environments({"environments": [v2_env]})
    assert not v2_plan.issues

    stairs = next(p for p in v2_plan.parts if p.part == "stairs")
    bm_s = RecordingBMesh()
    build_piece(bm_s, stairs.piece, stairs.params, stairs.roles)
    s_mats = ["SLOT_STONE_GRANITE"] * len(bm_s.faces)
    s_metrics = compute_mesh_detail_metrics(
        [v.co for v in bm_s.verts],
        [[v.index for v in f.verts] for f in bm_s.faces],
        face_materials=s_mats,
    )
    s_budget = resolve_detail_budget(
        {
            "id": "stairs",
            "tier": "hero",
            "collection": "01_Architecture",
            "dimensions_m": list(stairs.size),
        }
    )
    assert evaluate_detail_budget(s_metrics, s_budget, label="hill_stairs") == []
    assert s_metrics["families"]["masonry"]["parts_per_m2"] >= 4.0

    mf_s = MeshFaces([v.co for v in bm_s.verts], [[v.index for v in f.verts] for f in bm_s.faces])
    drums = MEASURES["count"](
        mf_s, {"kind": "count", "dims_m": {"x": [0.15, 0.6], "y": [0.65, 1.2], "z": [0.65, 1.2]}}
    )
    assert drums["value"] >= 2

    wall = next(p for p in v2_plan.parts if p.part == "wall")
    bm_w = RecordingBMesh()
    build_piece(bm_w, wall.piece, wall.params, wall.roles)
    w_metrics = compute_mesh_detail_metrics(
        [v.co for v in bm_w.verts],
        [[v.index for v in f.verts] for f in bm_w.faces],
        face_materials=["SLOT_STONE_GRANITE"] * len(bm_w.faces),
    )
    assert w_metrics["plain_area_ratio"] <= 0.25
