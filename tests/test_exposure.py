"""Exposed-surface measure behind the unit-density gate (blender_lib/exposure.py)."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

from blender_lib.detail_metrics import (
    compute_mesh_detail_metrics,
    evaluate_detail_budget,
    resolve_detail_budget,
)
from blender_lib.exposure import exposed_face_fraction
from blender_lib.kits import plan_environments
from blender_lib.kits.measure import RecordingBMesh
from blender_lib.kits.pieces import build_piece
from tests.test_detail_budget import _box, _merge

HILLSIDE = Path(__file__).resolve().parents[1] / "scenes/hillside_approach/scene_manifest.json"


def _fraction(*boxes) -> tuple[np.ndarray, np.ndarray]:
    """(exposed share, area) per box."""
    verts, faces = _merge(*boxes)
    v = np.asarray(verts, dtype=float)
    part = np.repeat(np.arange(len(boxes)), [len(b[1]) for b in boxes])
    p0, p1, p2 = (v[[f[i] for f in faces]] for i in (0, 1, 2))
    area = np.linalg.norm(np.cross(p1 - p0, p2 - p0), axis=1)
    fr = exposed_face_fraction(v, faces, part)
    total = np.bincount(part, weights=area)
    return np.bincount(part, weights=area * fr) / total, total


def _density(*boxes) -> dict:
    verts, faces = _merge(*boxes)
    m = compute_mesh_detail_metrics(verts, faces, face_materials=["SLOT_BRICK_RED"] * len(faces))
    return m["families"]["masonry"]


def test_free_box_shows_everything_but_the_side_it_stands_on() -> None:
    share, _ = _fraction(_box((0, 0, 0.5), (1, 1, 1)))
    assert share[0] == pytest.approx(5 / 6, abs=0.01)


def test_buried_unit_is_not_exposed_and_covering_slab_hides_the_core() -> None:
    share, _ = _fraction(_box((0, 0, 0.5), (1, 1, 1)), _box((0, 0, 0.5), (0.3, 0.3, 0.3)))
    assert share[1] == pytest.approx(0.0, abs=1e-6)
    # A slab bedded 2 cm into the front hides that face of the core.
    share, _ = _fraction(_box((0, 0, 0.5), (1, 1, 1)), _box((0, -0.515, 0.5), (1, 0.07, 1)))
    assert share[0] == pytest.approx(4 / 6, abs=0.03)


def test_large_asset_with_a_coarse_pixel_still_hides_what_is_buried() -> None:
    """The first version widened its tolerance with the pixel and let the inside leak out."""
    core = _box((0, 0, 3), (20, 8, 6))
    share, _ = _fraction(core, _box((0, 0, 3), (19.6, 7.6, 5.6)))
    assert share[1] == pytest.approx(0.0, abs=1e-6)


def test_hidden_units_neither_raise_nor_lower_the_density() -> None:
    wall = [
        _box((0.5 * i, -0.06, 0.25 + 0.5 * k), (0.48, 0.14, 0.48))
        for i in range(6)
        for k in range(6)
    ]
    core = _box((1.25, 0.5, 1.5), (3.0, 1.0, 3.0))
    plain = _density(core, *wall)
    stuffed = _density(
        core, *wall, *[_box((0.4 * i, 0.5, 1.5), (0.1, 0.1, 0.1)) for i in range(1, 7)]
    )
    assert stuffed["parts"] == plain["parts"] + 6
    assert stuffed["exposed_parts"] == plain["exposed_parts"]
    assert stuffed["exposed_parts_per_m2"] == pytest.approx(plain["exposed_parts_per_m2"], rel=0.02)
    assert plain["exposed_area_m2"] < 0.75 * plain["area_m2"]


def test_gate_reads_the_exposed_density() -> None:
    m = {
        "polys": 1,
        "subparts": 1,
        "box_area_ratio": 0.0,
        "sharp_edge_ratio": 0.0,
        "families": {
            "masonry": {
                "area_m2": 10.0,
                "faces_per_m2": 99.0,
                "sharp_edge_ratio": 0.0,
                "parts_per_m2": 2.0,
                "exposed_parts_per_m2": 5.0,
            }
        },
    }
    budget = resolve_detail_budget({"id": "w", "tier": "hero"})

    def flagged() -> bool:
        return any("MONOLITHIC" in i for i in evaluate_detail_budget(m, budget))

    assert not flagged()
    m["families"]["masonry"]["exposed_parts_per_m2"] = 3.9
    assert flagged()


def test_hill_stairs_match_the_ray_cast_reference() -> None:
    """Blender BVH ray casts along the same views: 310.5 +- 1.8 m^2 of 708.0 (2026-12-29).

    Pinned to the parameters measured then, so later scene edits do not move the reference.
    """
    params = {
        "width": 5.5,
        "steps": 26,
        "rise": 0.197,
        "run": 0.32,
        "landing_every": 0,
        "landing_depth": 1.4,
        "cheek": 0.55,
        "cheek_h": 0.45,
        "seed": 5,
        "masonry_v2": True,
        "stonework": "rustic",
        "cheek_posts": 1,
        "drum": {"radius": 0.47, "plinth_w": 0.98, "plinth_h": 0.6},
    }
    manifest = json.loads(HILLSIDE.read_text(encoding="utf-8"))
    roles = next(
        p.roles
        for plan in plan_environments(manifest)
        for p in plan.parts
        if p.piece == "stair_flight"
    )
    bm = RecordingBMesh()
    build_piece(bm, "stair_flight", params, roles)
    verts, faces, _ = bm.arrays()
    m = compute_mesh_detail_metrics(
        verts, faces, face_materials=["SLOT_STONE_GRANITE"] * len(faces)
    )["families"]["masonry"]
    assert m["area_m2"] == pytest.approx(708.0, rel=0.01)
    assert m["exposed_area_m2"] == pytest.approx(310.5, rel=0.03)
