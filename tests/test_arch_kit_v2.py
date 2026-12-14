"""Tests for E4 Architecture Kit v2 opt-in features (facade v2 + tall raised flowerbeds)."""

from __future__ import annotations

import pytest

from blender_lib.detail_metrics import (
    compute_mesh_detail_metrics,
    evaluate_detail_budget,
    resolve_detail_budget,
)
from blender_lib.feature_check import MEASURES, MeshFaces, _judge
from blender_lib.kits import plan_environments
from blender_lib.kits.measure import RecordingBMesh
from blender_lib.kits.pieces import build_piece


def _facade_env(north: dict | None = None, **params) -> dict:
    return {
        "id": "f",
        "kit": "facade",
        "origin_m": [0.0, 0.0, 0.0],
        "params": {
            "length": 20.08,  # 8 bays of 2.4 m
            "depth": 9.6,
            "floors": 2,
            "floor_z": 0.30,
            "floor_h": 3.60,
            "sides": {"north": {"bays": 8, **(north or {})}, "south": "blank"},
            **params,
        },
    }


def _build_mesh_faces(piece: str, params: dict, roles: list[str], slots: list[str]):
    bm = RecordingBMesh()
    build_piece(bm, piece, params, roles)
    verts = [v.co for v in bm.verts]
    faces = [[v.index for v in f.verts] for f in bm.faces]
    fmats = [slots[min(f.material_index, len(slots) - 1)] for f in bm.faces]
    metrics = compute_mesh_detail_metrics(verts, faces, face_materials=fmats)
    mf = MeshFaces(verts, faces, fmats)
    return metrics, mf


def _plan(env: dict):
    (plan,) = plan_environments({"environments": [env]})
    return plan


def test_facade_defaults_omit_v2_keys() -> None:
    plan = _plan(_facade_env(entrance={"side": "north", "at": 1.2}))
    assert not plan.issues
    wall = next(p for p in plan.parts if p.part == "wall_north")
    portico = next(p for p in plan.parts if p.piece == "portico")
    steps = next(p for p in plan.parts if p.piece == "steps")
    assert "plinth_h" not in wall.params
    assert "masonry_relief" not in wall.params
    assert "bay_piers" not in wall.params
    assert "pier_style" not in portico.params
    assert "sculpted" not in steps.params


def test_facade_v2_range_checks() -> None:
    assert "KIT_PARAM" in {i.code for i in _plan(_facade_env(plinth_h=0.05)).issues}
    assert "KIT_PARAM" in {i.code for i in _plan(_facade_env(bay_piers="bad")).issues}
    assert "KIT_PARAM" in {
        i.code for i in _plan(_facade_env(bay_piers={"width": 0.1, "depth": 0.3})).issues
    }
    bad_portico = _facade_env(
        entrance={"side": "north", "at": 1.2, "portico": {"pier_style": "doric"}}
    )
    assert "KIT_PARAM" in {i.code for i in _plan(bad_portico).issues}
    bad_steps = _facade_env(entrance={"side": "north", "at": 1.2, "risers": 12})
    assert "KIT_STEP_RISE" in {i.code for i in _plan(bad_steps).issues}


def test_facade_wall_v2_passes_e1_features_and_e3_hero_budget() -> None:
    env = _facade_env(
        plinth_h=0.90,
        bay_piers={"width": 0.50, "depth": 0.34, "project": 0.22},
        masonry_relief=True,
    )
    plan = _plan(env)
    assert not plan.issues, plan.issues
    wall = next(p for p in plan.parts if p.part == "wall_north")
    assert len(wall.params["bay_piers"]["positions"]) == 9
    slots = ["SLOT_BRICK_RED", "SLOT_STUCCO_EXTERIOR", "SLOT_DADO_GREEN"]
    metrics, mf = _build_mesh_faces(wall.piece, wall.params, wall.roles, slots)
    budget = resolve_detail_budget(
        {
            "id": "wall",
            "tier": "hero",
            "collection": "01_Architecture",
            "dimensions_m": list(wall.size),
        }
    )
    assert evaluate_detail_budget(metrics, budget, label="wall") == []
    assert metrics["plain_area_ratio"] <= 0.10
    assert metrics["families"]["masonry"]["parts_per_m2"] >= 4.0

    piers_m = MEASURES["count"](
        mf,
        {
            "kind": "count",
            "dims_m": {"x": [0.45, 1.0], "y": [0.2, 0.6], "z": [6.5, 8.0]},
        },
    )
    assert piers_m["value"] == 9
    plinth_m = MEASURES["count"](
        mf,
        {
            "kind": "count",
            "where": {"z_m": [0.0, 1.4]},
            "dims_m": {"x": [8.0, 22.0], "y": [0.25, 0.7], "z": [0.6, 1.4]},
        },
    )
    assert plinth_m["value"] >= 1
    relief_m = MEASURES["relief"](mf, {"kind": "relief", "side": "+y"})
    assert relief_m["depth_m"] >= 0.20
    assert relief_m["off_plane"] >= 0.15


def test_square_pier_portico_and_sculpted_steps_pass_e1_and_e3() -> None:
    env = _facade_env(
        masonry_relief=True,
        entrance={
            "side": "north",
            "at": 1.2,
            "risers": 4,
            "portico": {"width": 5.8, "depth": 2.4, "pier_style": "square", "ceiling": "stone"},
        },
    )
    plan = _plan(env)
    assert not plan.issues, plan.issues

    portico = next(p for p in plan.parts if p.piece == "portico")
    p_metrics, p_mf = _build_mesh_faces(
        portico.piece, portico.params, portico.roles, ["SLOT_STUCCO_EXTERIOR", "SLOT_BRICK_RED"]
    )
    p_budget = resolve_detail_budget(
        {
            "id": "portico",
            "tier": "hero",
            "collection": "01_Architecture",
            "dimensions_m": list(portico.size),
        }
    )
    assert evaluate_detail_budget(p_metrics, p_budget, label="portico") == []
    assert p_metrics["polys"] >= 4000
    assert _judge(
        "count",
        MEASURES["count"](
            p_mf,
            {
                "kind": "count",
                "shape": "square",
                "dims_m": {"x": [0.45, 1.0], "y": [0.45, 1.0], "z": [2.6, 4.0]},
            },
        ),
        {"min": 2, "max": 2},
    )[0]
    assert _judge(
        "count",
        MEASURES["count"](
            p_mf,
            {"kind": "count", "dims_m": {"x": [5.5, 8.5], "y": [2.0, 3.2], "z": [0.3, 0.8]}},
        ),
        {"min": 1},
    )[0]

    steps = next(p for p in plan.parts if p.piece == "steps")
    s_metrics, s_mf = _build_mesh_faces(
        steps.piece, steps.params, steps.roles, ["SLOT_STUCCO_EXTERIOR"]
    )
    s_budget = resolve_detail_budget(
        {
            "id": "steps",
            "tier": "hero",
            "collection": "01_Architecture",
            "dimensions_m": list(steps.size),
        }
    )
    assert evaluate_detail_budget(s_metrics, s_budget, label="steps") == []
    assert s_metrics["cuboid_area_ratio"] < 0.85
    levels_m = MEASURES["levels"](
        s_mf,
        {"kind": "levels", "where": {"x_m": [-1.5, 1.5]}, "min_area_m2": 0.5, "min_span_m": 2.5},
    )
    assert levels_m["value"] == 4


def test_yard_tall_flowerbed_option_and_range_check() -> None:
    def yard_env(height=None):
        bed = {"at": [2.0, 2.0], "size": [2.4, 3.8]}
        if height is not None:
            bed["height"] = height
        return {
            "id": "y",
            "kit": "yard",
            "origin_m": [0.0, 0.0, 0.0],
            "params": {"width": 16.0, "depth": 16.0, "beds": [bed]},
        }

    default_bed = next(p for p in _plan(yard_env()).parts if p.piece == "flowerbed")
    assert "height" not in default_bed.params
    assert "KIT_PARAM" in {i.code for i in _plan(yard_env(0.05)).issues}

    tall = _plan(yard_env(0.72))
    assert not tall.issues, tall.issues
    bed = next(p for p in tall.parts if p.piece == "flowerbed")
    metrics, mf = _build_mesh_faces(
        bed.piece, bed.params, bed.roles, ["SLOT_CONCRETE_AGED", "SLOT_GRASS_MEADOW"]
    )
    budget = resolve_detail_budget(
        {"id": "bed", "tier": "hero", "collection": "03_Props", "dimensions_m": list(bed.size)}
    )
    assert evaluate_detail_budget(metrics, budget, label="bed") == []
    bbox_m = MEASURES["bbox"](mf, {"kind": "bbox"})
    assert 0.5 <= bbox_m["dims"][2] <= 0.95
    assert bbox_m["dims"][2] == pytest.approx(0.868, abs=0.05)
