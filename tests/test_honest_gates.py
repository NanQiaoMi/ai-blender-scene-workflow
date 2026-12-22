"""F1: a stage only passes when the elements look like the reference and materials are real."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from test_replication_loop import _synthetic_scene

from blender_lib.element_compare import compare_elements, element_score, match_score
from blender_lib.shot_fidelity import score_shot
from tools import replicate as rp

ROOT = Path(__file__).resolve().parents[1]
REGION = [0.0, 0.333, 1.0, 0.667]
SPEC = {"elements": [{"id": "facade", "priority": "P0", "assets": ["f"], "region": REGION}]}
PROBE = {
    "assets": {
        "f": {
            "visible_fraction": 0.3,
            "bbox": REGION,
            "in_frustum": True,
            "instances_visible": 1,
        }
    }
}


def _slab(ref: np.ndarray) -> np.ndarray:
    out = ref.copy()
    h = ref.shape[0]
    out[h // 3 : 2 * h // 3] = (0.78, 0.66, 0.52)
    return out


def _card(ref: np.ndarray, render: np.ndarray, stage: str, spec: dict = SPEC) -> dict:
    # Whole-frame lines off: only the element gate decides.
    spec = {**spec, "acceptance": {stage: {"structure": 0.0, "detail": 0.0, "overall": 0.0}}}
    kw = dict(mode="clay", probe=PROBE, manifest_asset_ids={"f"}, stage=stage)
    return score_shot(ref, render, spec, **kw)


def test_right_place_wrong_thing_no_longer_passes_primary() -> None:
    ref = _synthetic_scene()
    card = _card(ref, _slab(ref), "primary")
    assert card["elements"][0]["status"] == "ok"  # in its place ...
    assert not card["passed"]  # ... but a plain slab
    assert any("matching the reference 0%" in f for f in card["failures"])
    assert any(f["kind"].startswith("element_") for f in card["fixes"])  # and it says what to do
    good = _card(ref, ref, "primary")
    assert good["passed"], good["failures"]
    assert good["scores"]["match"] == 1.0 and good["overall"] > card["overall"]
    # The blockout is about placement only.
    assert _card(ref, _slab(ref), "blockout")["passed"]


def test_late_stages_need_every_p0_to_match() -> None:
    ref = _synthetic_scene()
    spec = {**SPEC, "acceptance": {}}
    card = _card(ref, _slab(ref), "tertiary", spec)
    assert "P0 elements do not match the reference: facade" in card["failures"]


def test_hidden_elements_count_as_unmatched() -> None:
    rows = [{"id": "a", "priority": "P0", "failing": [], "match": 1.0}]
    absent = [{"id": "b", "priority": "P0", "status": "occluded"}]
    assert element_score(rows) == 1.0
    assert element_score(rows, absent) == match_score(rows, absent) == 0.5
    assert element_score([], []) is None


def test_partly_hidden_element_is_compared_in_place() -> None:
    """Its bbox covers only the visible half; the same region still lines up."""
    ref = _synthetic_scene()
    el = {"id": "facade", "status": "ok", "bbox": [0.0, 0.333, 0.55, 0.667], "assets": ["f"]}
    row = compare_elements(ref, ref, SPEC, [el])[0]
    assert row["align"] == "region" and row["failing"] == []


def test_organic_elements_skip_the_outline_check() -> None:
    rng = np.random.default_rng(3)
    a, b = (rng.random((96, 128, 3)).astype(np.float32) for _ in range(2))
    el = {"id": "wood", "priority": "P1", "assets": ["t"], "region": [0.0, 0.0, 1.0, 1.0]}
    res = [{"id": "wood", "status": "ok", "bbox": el["region"], "assets": ["t"]}]
    assert "edges" in compare_elements(a, b, {"elements": [el]}, res)[0]["failing"]
    manifest = {"assets": [{"id": "t", "collection": "04_Foliage"}]}
    spec = rp.spec_with_shapes({"elements": [el]}, manifest)
    assert spec["elements"][0]["shape"] == "organic" and "shape" not in el
    assert "edges" not in compare_elements(a, b, spec, res)[0]["failing"]
    pinned = rp.spec_with_shapes({"elements": [{**el, "shape": "rigid"}]}, manifest)
    assert pinned["elements"][0]["shape"] == "rigid"


def test_undressed_preview_is_refused() -> None:
    bare = {"render": {"mode": "preview"}, "assembly": {"assembled": 5}}
    assert "lookdev.json" in rp.preview_problem(bare, "lookdev")
    dressed = {**bare, "assembly": {"lookdev": {"slots_bound": 40}}}
    assert rp.preview_problem(dressed, "lookdev") is None
    assert rp.preview_problem({"render": {"mode": "asis"}}, "lookdev") is None
    assert rp.preview_problem(bare, "clay") is None
    assert rp.preview_problem(None, "lookdev") is None


def test_passes_from_the_old_gate_are_rechecked() -> None:
    old = [
        {"iter": 1, "stage": "blockout", "passed": True},
        {"iter": 2, "stage": "primary", "passed": True},
        {"iter": 3, "stage": "secondary", "passed": False},
    ]
    assert rp.current_stage(old) == "primary"
    assert rp.locked_stages(old, "secondary") == ["blockout"]  # the camera lock stays
    new = [*old, {"iter": 4, "stage": "primary", "passed": True, "gate_version": rp.GATE_VERSION}]
    assert rp.current_stage(new) == "secondary"


def test_hillside_cam01_is_back_at_primary() -> None:
    ledger = ROOT / "scenes/hillside_approach/replication/Cam_01_StairsUp.ledger.jsonl"
    history = [json.loads(x) for x in ledger.read_text(encoding="utf-8").splitlines() if x]
    assert rp.current_stage(history[:20]) == "primary"
