"""F3c: opt-in natural tree forms (dense conifer spire, padded broadleaf crown)."""

from __future__ import annotations

import math
from collections import defaultdict
from functools import lru_cache

import pytest

from blender_lib.kits.measure import RecordingBMesh
from blender_lib.kits.nature import _GROWERS, grown_size
from blender_lib.kits.street import plan_street
from blender_lib.kits.terrain import plan_terrain
from blender_lib.kits.tree_forms import crown_pads


@lru_cache(maxsize=8)
def _grown(piece: str, form: str) -> tuple:
    bm = RecordingBMesh()
    mi = {"bark": 0, "leaf": 1, "needle": 1}
    _GROWERS[piece](bm, {"height": 9.0, "seed": 28, "form": form}, mi)
    return bm.arrays()


def _foliage(piece: str, form: str) -> list[tuple[float, float, float]]:
    verts, faces, mats = _grown(piece, form)
    return [tuple(verts[f[0]]) for f, m in zip(faces, mats, strict=True) if m == 1]


@pytest.mark.parametrize("piece", ["tree_conifer", "tree_broadleaf"])
def test_natural_tree_is_deterministic_and_keeps_its_height(piece: str) -> None:
    prm = {"height": 9.0, "seed": 28, "form": "natural"}
    size = grown_size(piece, prm)
    assert size == grown_size(piece, prm)
    assert 8.3 < size[2] < 10.3


def test_conifer_is_a_tapering_spire_without_bare_gaps() -> None:
    reach: dict[int, float] = defaultdict(float)
    for x, y, z in _foliage("tree_conifer", "natural"):
        reach[int(z / 0.45)] = max(reach[int(z / 0.45)], math.hypot(x, y))
    bands = [k for k in range(3, 19) if k not in reach]
    assert not bands, f"bare trunk bands: {bands}"
    assert reach[4] > 2.0 * reach[13] > 2.0 * reach[18]


def test_broadleaf_crown_hangs_below_the_old_umbrella() -> None:
    low = {f: min(z for *_, z in _foliage("tree_broadleaf", f)) for f in ("plain", "natural")}
    assert low["natural"] < low["plain"]
    zs = sorted(z for *_, z in _foliage("tree_broadleaf", "natural"))
    assert zs[int(0.9 * len(zs))] - zs[int(0.1 * len(zs))] > 0.35 * 9.0


def test_crown_pads_surround_the_trunk() -> None:
    pads = crown_pads(9.0, 61, pads=46, spread=0.34)
    quadrants = {(c[0] > 0, c[1] > 0) for c, _ in pads}
    assert len(quadrants) == 4 and all(r > 0.3 for _, r in pads)


def _terrain(form: dict) -> dict:
    scatter = {"count": 24, "mix": {"conifer": 0.5, "broadleaf": 0.5}, **form}
    params = {"width": 70.0, "depth": 70.0, "pad": [-8.0, -8.0, 8.0, 8.0], "scatter": scatter}
    return {"id": "land", "kit": "terrain", "origin": [0.0, 0.0, 0.0], "params": params}


def test_terrain_form_is_opt_in_and_validated() -> None:
    def forms(env: dict) -> set:
        return {p.params.get("form") for p in plan_terrain(env).parts if "tree_" in p.piece}

    assert forms(_terrain({})) == {None}
    assert forms(_terrain({"tree_form": "natural"})) == {"natural"}
    assert "KIT_PARAM" in [i.code for i in plan_terrain(_terrain({"tree_form": "x"})).issues]


def test_street_form_is_opt_in_and_validated() -> None:
    def plan(trees: dict):
        params = {"length": 40.0, "trees": {"spacing": 8.0, "side": "both", **trees}}
        return plan_street(
            {"id": "st", "kit": "street", "origin": [0.0, 0.0, 0.0], "params": params}
        )

    def form(p):
        return next(q.params.get("form") for q in p.parts if q.part == "tree")

    assert form(plan({})) is None
    assert form(plan({"form": "natural"})) == "natural"
    assert "KIT_PARAM" in [i.code for i in plan({"form": "x"}).issues]
