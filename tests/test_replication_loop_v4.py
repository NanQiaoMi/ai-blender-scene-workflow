"""E6 shot loop v4: staged locks, per-metric regression, multi-pattern stalls, rollback plan."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
from PIL import Image

from tests.test_replication_loop import _synthetic_scene
from tools import replicate as rp


def _h(
    it: int,
    stage: str,
    overall: float,
    *,
    passed: bool = False,
    scores: dict | None = None,
    top_fixes: list[dict] | None = None,
    instrument: str = "inst",
    camera_snapshot: dict | None = None,
) -> dict:
    entry: dict = {
        "iter": it,
        "stage": stage,
        "mode": rp.STAGE_MODE[stage],
        "overall": overall,
        "passed": passed,
        "scores": scores or {"layout": overall, "structure": overall},
        "instrument": instrument,
        "gate_version": rp.GATE_VERSION,
    }
    if top_fixes is not None:
        entry["top_fixes"] = top_fixes
    if camera_snapshot is not None:
        entry["camera_snapshot"] = camera_snapshot
    return entry


def test_staged_locks_activation_and_camera_lock() -> None:
    assert rp.locked_stages([], "blockout") == []
    hist = [_h(1, "blockout", 0.7, passed=True)]
    assert rp.locked_stages(hist, "blockout") == []
    assert rp.locked_stages(hist, "primary") == ["blockout"]
    assert rp.is_camera_locked(hist, "primary")
    assert not rp.is_camera_locked(hist, "primary", unlock=True)

    hist_all = [
        _h(1, "blockout", 0.7, passed=True),
        _h(2, "primary", 0.75, passed=True),
        _h(3, "secondary", 0.80, passed=True),
        _h(4, "tertiary", 0.82, passed=True),
    ]
    assert rp.locked_stages(hist_all, "material") == ["blockout", "primary", "tertiary"]
    assert rp.locked_stages(hist_all, None) == []


def test_lock_camera_drift_blocks_stage_pass_unless_unlocked(tmp_path: Path) -> None:
    scene = tmp_path / "scene"
    (scene / "refs").mkdir(parents=True)
    ref = (_synthetic_scene() * 255).astype(np.uint8)
    ref_path = scene / "refs" / "ref.png"
    render_path = scene / "render.png"
    Image.fromarray(ref).save(ref_path)
    Image.fromarray(ref).save(render_path)

    spec = {
        "elements": [
            {
                "id": "facade",
                "priority": "P0",
                "assets": ["facade_a"],
                "region": [0.05, 0.36, 0.95, 0.64],
            }
        ]
    }
    manifest = {
        "assets": [{"id": "facade_a"}],
        "cameras": [
            {
                "id": "Cam_01",
                "location": [0.0, -10.0, 2.0],
                "target": [0.0, 0.0, 1.5],
                "lens_mm": 35.0,
                "reference_image": "refs/ref.png",
                "shot_spec": spec,
            }
        ],
    }
    mpath = scene / "scene_manifest.json"
    mpath.write_text(json.dumps(manifest), encoding="utf-8")
    probe = tmp_path / "probe.json"
    probe.write_text(
        json.dumps(
            {
                "assets": {
                    "facade_a": {
                        "visible_fraction": 0.25,
                        "bbox": [0.05, 0.36, 0.95, 0.64],
                        "in_frustum": True,
                    }
                }
            }
        ),
        encoding="utf-8",
    )

    r1 = rp.score_and_record(mpath, "Cam_01", render_path, probe_path=probe)
    assert r1["entry"]["stage"] == "blockout" and r1["entry"]["passed"]

    # Mutate camera after blockout passed: primary must fail with LOCK_CAMERA_DRIFT.
    manifest["cameras"][0]["lens_mm"] = 50.0
    mpath.write_text(json.dumps(manifest), encoding="utf-8")

    r2 = rp.score_and_record(mpath, "Cam_01", render_path, probe_path=probe)
    assert r2["entry"]["stage"] == "primary"
    assert r2["entry"]["locks_active"] == ["blockout"]
    assert not r2["card"]["passed"]
    assert any(v["code"] == "LOCK_CAMERA_DRIFT" for v in r2["entry"]["lock_violations"])

    # --unlock overrides the lock for this round.
    r3 = rp.score_and_record(mpath, "Cam_01", render_path, probe_path=probe, unlock=True)
    assert r3["card"]["passed"] and r3["entry"].get("unlocked") is True


def test_lock_elements_and_geometry_violations() -> None:
    manifest = {
        "cameras": [{"id": "Cam_01", "location": [0, -8, 2], "target": [0, 0, 1], "lens_mm": 35}]
    }
    hist = [
        _h(
            1,
            "blockout",
            0.70,
            passed=True,
            camera_snapshot={"location": [0, -8, 2], "target": [0, 0, 1], "lens_mm": 35.0},
        ),
        _h(2, "primary", 0.75, passed=True),
        _h(3, "tertiary", 0.80, passed=True, scores={"layout": 0.85, "structure": 0.78}),
    ]
    bad_card = {
        "scores": {"layout": 0.85, "structure": 0.66},
        "elements": [{"id": "facade", "priority": "P0", "status": "missing"}],
    }
    violations = rp.check_stage_locks(manifest, "Cam_01", hist, bad_card, "material")
    codes = {v["code"] for v in violations}
    assert codes == {"LOCK_ELEMENTS_BROKEN", "LOCK_STRUCTURE_REGRESSED"}
    assert rp.check_stage_locks(manifest, "Cam_01", hist, bad_card, "material", unlock=True) == []


def test_cmd_auto_respects_camera_lock_unless_unlocked(monkeypatch, tmp_path: Path, capsys) -> None:
    solves = []
    monkeypatch.setattr(
        rp,
        "solve_camera_fix",
        lambda m, c: solves.append(c) or {"rms_px": 2.0, "fields": ["lens_mm"]},
    )
    monkeypatch.setattr(rp, "_print_result", lambda *a: None)
    locked_res = {
        "entry": {
            "iter": 1,
            "stage": "primary",
            "passed": False,
            "locks_active": ["blockout"],
            "judgement": {"verdict": "baseline", "best_iter": None, "delta_vs_best": None},
        },
        "card": {
            "passed": False,
            "fixes": [
                {"kind": "framing", "priority": "P0", "target": ["camera"], "auto": "camera"}
            ],
        },
        "advice": [],
        "iter_dir": tmp_path,
    }
    calls = 0

    def fake_run(*a, **k):
        nonlocal calls
        calls += 1
        return locked_res

    monkeypatch.setattr(rp, "run_iteration", fake_run)
    args = SimpleNamespace(
        manifest=tmp_path / "scene_manifest.json",
        camera="Cam_01",
        max_iter=2,
        stage=None,
        force=False,
        blend=None,
        rollback=False,
        stop_before_lookdev=False,
        res=256,
        blender=None,
        timeout=60,
        note="",
        unlock=False,
    )
    code = rp.cmd_auto(args)
    assert code == rp.AUTO_EXIT["needs_edits"]
    assert solves == []
    assert "--unlock" in capsys.readouterr().out

    # Now allow camera re-solve via --unlock
    args.unlock = True
    calls = 0

    def fake_run_2(*a, **k):
        nonlocal calls
        calls += 1
        if calls == 1:
            return locked_res
        return {
            **locked_res,
            "card": {
                "passed": False,
                "fixes": [
                    {
                        "kind": "element_detail",
                        "priority": "P0",
                        "target": ["roof"],
                        "fix_target": {"type": "asset", "ids": ["roof"]},
                        "direction": "add tiles",
                    }
                ],
            },
        }

    monkeypatch.setattr(rp, "run_iteration", fake_run_2)
    code2 = rp.cmd_auto(args)
    assert code2 == rp.AUTO_EXIT["needs_edits"]
    assert solves == ["Cam_01"]


def test_judge_detects_per_metric_regression_when_overall_rises() -> None:
    hist = [_h(1, "tertiary", 0.70, scores={"layout": 0.80, "structure": 0.72, "detail": 0.58})]
    cur = _h(2, "tertiary", 0.71, scores={"layout": 0.82, "structure": 0.64, "detail": 0.68})
    j = rp.judge_iteration(hist, cur)
    assert j["verdict"] == "regressed"
    assert j["regressed_metrics"] == {"structure": -0.08}
    adv = rp.advice_for(j, hist)
    assert any("structure=-0.080" in line for line in adv)


def test_judge_detects_three_stall_patterns_and_ignores_steady_progress() -> None:
    # 1. flat_score
    flat_hist = [_h(1, "primary", 0.400), _h(2, "primary", 0.404)]
    j_flat = rp.judge_iteration(flat_hist, _h(3, "primary", 0.402))
    assert j_flat["stalled"] and j_flat["stall_reason"] == "flat_score"

    # 2. oscillating (range > STALL_DELTA, signs flip, no net gain)
    osc_hist = [_h(1, "primary", 0.450), _h(2, "primary", 0.432)]
    j_osc = rp.judge_iteration(osc_hist, _h(3, "primary", 0.449))
    assert j_osc["stalled"] and j_osc["stall_reason"] == "oscillating"

    # 3. same_top_fix (overall creeps slightly upward, #1 blocker untouched)
    fix = [{"kind": "element_shape", "target": ["porch"], "priority": "P0"}]
    fix_hist = [
        _h(1, "primary", 0.40, top_fixes=fix),
        _h(2, "primary", 0.42, top_fixes=fix),
    ]
    j_fix = rp.judge_iteration(fix_hist, _h(3, "primary", 0.44, top_fixes=fix))
    assert j_fix["stalled"] and j_fix["stall_reason"] == "same_top_fix"

    # 4. steady improvement with changing top fixes does NOT stall
    prog_hist = [
        _h(1, "primary", 0.40, top_fixes=[{"kind": "element_shape", "target": ["porch"]}]),
        _h(2, "primary", 0.43, top_fixes=[{"kind": "element_misplaced", "target": ["sign"]}]),
    ]
    j_ok = rp.judge_iteration(
        prog_hist,
        _h(3, "primary", 0.46, top_fixes=[{"kind": "element_detail", "target": ["roof"]}]),
    )
    assert not j_ok["stalled"] and j_ok["stall_reason"] is None


def test_build_rollback_plan_clean_vs_dirty(monkeypatch) -> None:
    scene = rp.ROOT / "scenes" / "vintage_old_school"
    monkeypatch.setattr(rp, "_git", lambda *a: "scenes/vintage_old_school/assets/x/build.py\n")

    clean_plan = rp.build_rollback_plan(
        scene, {"iter": 2, "git_head": "deadbeef12", "changed_files": []}
    )
    assert clean_plan["safe"] is True
    assert clean_plan["restore_cmd"] == [
        "git",
        "restore",
        "--source",
        "deadbeef12",
        "--",
        "scenes/vintage_old_school/assets/x/build.py",
    ]

    dirty_plan = rp.build_rollback_plan(
        scene,
        {
            "iter": 2,
            "git_head": "deadbeef12",
            "changed_files": ["scenes/vintage_old_school/scene_manifest.json"],
        },
    )
    assert dirty_plan["safe"] is False
    assert dirty_plan["restore_cmd"] is None
    assert "uncommitted" in dirty_plan["reason"]
