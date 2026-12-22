"""Replication loop: fidelity scorecard, element checks, ledger judgement and shot_spec lint."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

from blender_lib.shot_fidelity import (
    DEFAULT_ACCEPTANCE,
    evaluate_elements,
    score_shot,
)
from tools.manifest_tool import validate_manifest
from tools.replicate import check_shot_specs, judge_iteration, ledger_path, reserve_iteration

REPO_ROOT = Path(__file__).resolve().parent.parent
SCHOOL = REPO_ROOT / "scenes" / "vintage_old_school" / "scene_manifest.json"


def _synthetic_scene(h: int = 192, w: int = 256, seed: int = 0) -> np.ndarray:
    """A 'building': sky band, dark roof wedge, a facade with a window grid and textured ground."""
    rng = np.random.default_rng(seed)
    img = np.zeros((h, w, 3), dtype=np.float32)
    img[: h // 3] = (0.70, 0.80, 0.92)
    img[h // 3 : 2 * h // 3] = (0.78, 0.66, 0.52)
    for r in range(h // 3 + 8, 2 * h // 3 - 12, 18):
        for c in range(16, w - 16, 22):
            img[r : r + 10, c : c + 12] = (0.15, 0.18, 0.22)
    yy, xx = np.mgrid[0:h, 0:w]
    roof = (yy > h // 3 - 22) & (yy < h // 3) & (np.abs(xx - w / 2) < (yy - (h // 3 - 22)) * 5 + 40)
    img[roof] = (0.30, 0.20, 0.18)
    ground = img[2 * h // 3 :]
    ground[:] = (0.45, 0.42, 0.38)
    ground += rng.normal(0, 0.06, ground.shape).astype(np.float32)
    return np.clip(img, 0, 1)


def test_identical_image_passes_clay_thresholds() -> None:
    ref = _synthetic_scene()
    card = score_shot(ref, ref.copy(), mode="clay")
    assert "layout" not in card["scores"]  # albedo-confounded in clay: info only
    assert card["info"]["layout"] > 0.99
    assert card["scores"]["structure"] > 0.95
    assert card["scores"]["detail"] > 0.95
    assert card["overall"] >= DEFAULT_ACCEPTANCE["clay"]["overall"]
    assert card["passed"], card["failures"]


def test_block_world_render_fails_on_detail_and_lists_fix() -> None:
    ref = _synthetic_scene()
    flat = ref.copy()
    h = flat.shape[0]
    # Same masses, but the facade and ground lose all their detail: the "block world" symptom.
    flat[h // 3 : 2 * h // 3] = (0.78, 0.66, 0.52)
    flat[2 * h // 3 :] = (0.45, 0.42, 0.38)
    card = score_shot(ref, flat, mode="clay")
    assert card["scores"]["detail"] < DEFAULT_ACCEPTANCE["clay"]["detail"]
    assert not card["passed"]
    assert any(f["kind"].startswith("detail_deficit") for f in card["fixes"])


def test_shifted_framing_scores_lower_than_identity() -> None:
    ref = _synthetic_scene()
    shifted = np.roll(ref, ref.shape[1] // 3, axis=1)
    same = score_shot(ref, ref, mode="clay")
    moved = score_shot(ref, shifted, mode="clay")
    assert moved["scores"]["structure"] < same["scores"]["structure"] - 0.3
    assert moved["overall"] < same["overall"]


def test_mode_validation() -> None:
    ref = _synthetic_scene()
    with pytest.raises(ValueError):
        score_shot(ref, ref, mode="final")


def test_lookdev_adds_tone_and_color() -> None:
    ref = _synthetic_scene()
    card = score_shot(ref, ref, mode="lookdev")
    assert "tone" in card["scores"] and "color" in card["scores"]
    assert card["scores"]["color"] > 0.95


SPEC = {
    "environment": "exterior_facade",
    "elements": [
        {"id": "roof", "priority": "P0", "assets": ["roof_a"], "region": [0.1, 0.1, 0.9, 0.4]},
        {"id": "porch", "priority": "P0", "assets": ["porch_a"], "region": [0.4, 0.4, 0.6, 0.8]},
        {"id": "desks", "priority": "P1", "assets": ["desk"], "min_count": 10},
        {"id": "proxy_thing", "priority": "P1", "assets": ["blob"]},
        {"id": "door", "priority": "P1", "assets": []},
        {"id": "lamp", "priority": "P2", "assets": ["lamp_a"]},
    ],
}
PROBE = {
    "assets": {
        "roof_a": {"visible_fraction": 0.2, "bbox": [0.12, 0.1, 0.88, 0.42], "in_frustum": True},
        "porch_a": {"visible_fraction": 0.05, "bbox": [0.0, 0.6, 0.15, 0.95], "in_frustum": True},
        "desk": {
            "visible_fraction": 0.05,
            "bbox": [0.2, 0.5, 0.8, 0.9],
            "in_frustum": True,
            "instances_visible": 4,
        },
        "blob": {"visible_fraction": 0.02, "bbox": [0.3, 0.3, 0.4, 0.4], "proxy": True},
        "lamp_a": {"visible_fraction": 0.0, "bbox": None, "in_frustum": True},
    }
}
IDS = {"roof_a", "porch_a", "desk", "blob", "lamp_a"}


def _status(result: dict, eid: str) -> str:
    return next(r["status"] for r in result["elements"] if r["id"] == eid)


def test_element_statuses() -> None:
    res = evaluate_elements(SPEC, PROBE, IDS)
    assert _status(res, "roof") == "ok"
    assert _status(res, "porch") == "misplaced"
    assert _status(res, "desks") == "too_few"
    assert _status(res, "proxy_thing") == "blockout_proxy"
    assert _status(res, "door") == "asset_missing"
    assert _status(res, "lamp") == "occluded"
    assert set(res["blocking"]) == {"porch", "desks", "proxy_thing", "door"}
    assert 0.0 < res["score"] < 1.0


def test_elements_unverified_without_probe() -> None:
    res = evaluate_elements(SPEC, None, IDS)
    assert res["score"] is None
    assert _status(res, "roof") == "unverified"
    assert _status(res, "door") == "asset_missing"


def test_p2_ok_rate_is_reported_and_enforced() -> None:
    res = evaluate_elements(SPEC, PROBE, IDS)
    assert res["p2_ok_rate"] == 0.0 and res["p2_not_ok"] == ["lamp"]
    assert evaluate_elements(SPEC, None, IDS)["p2_ok_rate"] is None
    spec = {
        "elements": [
            {"id": "roof", "priority": "P0", "assets": ["roof_a"]},
            *[{"id": f"p2_{i}", "priority": "P2", "assets": ["roof_a"]} for i in range(4)],
            {"id": "lamp", "priority": "P2", "assets": ["lamp_a"]},
        ]
    }
    ref = _synthetic_scene()
    card = score_shot(ref, ref, spec, mode="clay", probe=PROBE, manifest_asset_ids=IDS)
    assert card["p2_ok_rate"] == 0.8  # 4 of 5: exactly on the line, passes
    assert card["passed"], card["failures"]
    spec["elements"].append({"id": "lamp2", "priority": "P2", "assets": ["lamp_a"]})
    card = score_shot(ref, ref, spec, mode="clay", probe=PROBE, manifest_asset_ids=IDS)
    assert not card["passed"]
    assert any(f.startswith("P2 elements ok") and "lamp2" in f for f in card["failures"])


def test_raised_pass_lines() -> None:
    assert DEFAULT_ACCEPTANCE["clay"] == {
        "structure": 0.50,
        "detail": 0.70,
        "overall": 0.75,
        "p2_ok_rate": 0.80,
        "element_match": 0.75,
    }
    lk = DEFAULT_ACCEPTANCE["lookdev"]
    assert (lk["layout"], lk["structure"], lk["detail"], lk["color"], lk["overall"]) == (
        0.80,
        0.60,
        0.80,
        0.70,
        0.82,
    )
    assert lk["element_match"] == 0.80


def test_fix_list_orders_by_priority_then_severity() -> None:
    ref = _synthetic_scene()
    card = score_shot(ref, ref, SPEC, mode="clay", probe=PROBE, manifest_asset_ids=IDS)
    kinds = [f["kind"] for f in card["fixes"]]
    assert kinds, "expected fixes for blocking elements"
    # P0 first (the misplaced porch), then within P1: missing asset > proxy > too few.
    assert kinds[0] == "element_misplaced"
    p1 = [k for k in kinds[1:] if k.startswith("element_")]
    assert p1[:3] == ["element_asset_missing", "element_blockout_proxy", "element_too_few"], kinds
    assert not card["passed"]
    assert any("P0/P1" in f for f in card["failures"])


def _entry(i: int, overall: float, mode: str = "clay") -> dict:
    return {"iter": i, "mode": mode, "overall": overall}


def test_judge_baseline_improved_regressed() -> None:
    assert judge_iteration([], _entry(1, 0.3))["verdict"] == "baseline"
    hist = [_entry(1, 0.30)]
    assert judge_iteration(hist, _entry(2, 0.40))["verdict"] == "improved"
    hist = [_entry(1, 0.30), _entry(2, 0.50)]
    j = judge_iteration(hist, _entry(3, 0.45))
    assert j["verdict"] == "regressed" and j["best_iter"] == 2
    # Other modes never count as history.
    assert judge_iteration([_entry(1, 0.9, "lookdev")], _entry(2, 0.3))["verdict"] == "baseline"


def test_judge_detects_stall() -> None:
    hist = [_entry(1, 0.400), _entry(2, 0.404)]
    j = judge_iteration(hist, _entry(3, 0.402))
    assert j["stalled"]
    assert j["verdict"] == "flat"


def test_school_shot_specs_lint_clean_and_schema_valid() -> None:
    assert not validate_manifest(SCHOOL)
    manifest = json.loads(SCHOOL.read_text(encoding="utf-8"))
    findings = check_shot_specs(manifest, SCHOOL.parent)
    errors = [f for f in findings if f["level"] == "error" and f["code"] != "REFERENCE_NOT_FOUND"]
    assert not errors, errors
    specs = [c for c in manifest["cameras"] if c.get("shot_spec")]
    assert {c["id"] for c in specs} >= {"Cam_01_ClassroomHero", "Cam_04_ExteriorFacadeWide"}
    for cam in specs:
        assert any(e["priority"] == "P0" for e in cam["shot_spec"]["elements"])


def test_shot_spec_lint_catches_bad_region_and_duplicates(tmp_path: Path) -> None:
    manifest = {
        "assets": [{"id": "a"}],
        "cameras": [
            {
                "id": "Cam_X",
                "shot_spec": {
                    "elements": [
                        {
                            "id": "e1",
                            "priority": "P2",
                            "assets": ["a"],
                            "region": [0.5, 0.1, 0.2, 0.9],
                        },
                        {"id": "e1", "priority": "P2", "assets": ["ghost"]},
                    ]
                },
            }
        ],
    }
    codes = {f["code"] for f in check_shot_specs(manifest, tmp_path)}
    assert {"NO_REFERENCE", "BAD_REGION", "DUPLICATE_ELEMENT", "DESIGN_GAP", "NO_P0"} <= codes


def test_reserve_iteration_skips_dirs_claimed_by_a_running_iteration(tmp_path: Path) -> None:
    lp = ledger_path(tmp_path, "Cam_X")
    lp.parent.mkdir(parents=True)
    lp.write_text(json.dumps({"iter": 1, "mode": "clay", "overall": 0.3}) + "\n")
    n1, d1 = reserve_iteration(tmp_path, "Cam_X")  # e.g. a `run` still rendering
    n2, d2 = reserve_iteration(tmp_path, "Cam_X")  # a `score` started meanwhile
    assert (n1, n2) == (2, 3)
    assert d1.name == "iter_002" and d2.name == "iter_003"


def test_judge_ignores_history_from_another_instrument() -> None:
    old = {**_entry(1, 0.60), "instrument": "aaa"}
    new = {**_entry(2, 0.35), "instrument": "bbb"}
    j = judge_iteration([old], new)
    assert j["verdict"] == "baseline" and j["instrument_changed"]
    again = {**_entry(3, 0.30), "instrument": "bbb"}
    assert judge_iteration([old, new], again)["verdict"] == "regressed"


def test_portable_path_never_leaks_absolute_paths() -> None:
    from tools.replicate import ROOT, portable_path

    inside = ROOT / "scenes" / "x" / "render.png"
    assert portable_path(inside) == "scenes/x/render.png"
    assert portable_path("/somewhere/else/render.png") == "<external>/render.png"
    assert portable_path("scenes/x/render.png") == "scenes/x/render.png"
