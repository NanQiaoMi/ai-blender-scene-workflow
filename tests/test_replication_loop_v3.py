"""D6 shot loop v3: element crop comparison, structured fixes, the ``replicate auto`` driver."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import numpy as np

from blender_lib.element_compare import compare_crops, compare_elements, element_score
from blender_lib.shot_fidelity import framing_search, score_shot, structured_fix
from tests.test_replication_loop import _synthetic_scene
from tools import replicate as rp

REPO_ROOT = Path(__file__).resolve().parent.parent

# Facade element covers the window grid of `_synthetic_scene` (rows h/3..2h/3).
FACADE = {
    "id": "facade",
    "priority": "P0",
    "assets": ["facade_a"],
    "region": [0.05, 0.36, 0.95, 0.64],
}
SPEC = {"elements": [FACADE]}
PROBE = {
    "assets": {
        "facade_a": {"visible_fraction": 0.25, "bbox": FACADE["region"], "in_frustum": True},
    }
}


def _stripes(vertical: bool, n: int = 64) -> np.ndarray:
    img = np.full((n, n, 3), 0.7, dtype=np.float32)
    for k in range(4, n, 8):
        if vertical:
            img[:, k : k + 3] = 0.2
        else:
            img[k : k + 3, :] = 0.2
    return img


# ------------------------------------------------------------------ crop metrics


def test_identical_crops_score_one_and_textured_vs_clay_keeps_edges() -> None:
    a = _stripes(True)
    m = compare_crops(a, a.copy(), mode="lookdev")
    assert m["edges"] > 0.99 and m["orient"] > 0.99 and abs(m["detail"] - 1) < 1e-3
    washed = 0.5 + 0.2 * a  # a hazy render: every crop loses edge energy alike
    raw = compare_crops(a, washed)["detail_abs"]
    hazy = compare_crops(a, washed, frame_ratio=raw)  # ... and so does the whole frame
    assert raw < 0.5 and abs(hazy["detail"] - 1) < 1e-3
    assert m["color"] > 0.99
    clay = 0.4 + 0.5 * a  # same geometry, lower contrast, no colour: edges still line up
    assert compare_crops(a, clay)["edges"] > 0.9


def test_flat_crop_fails_detail_and_turned_lines_fail_orientation() -> None:
    a = _stripes(True)
    flat = np.full_like(a, 0.6)
    assert compare_crops(a, flat)["detail"] < 0.1
    turned = compare_crops(a, _stripes(False))
    assert turned["orient"] < 0.5 and turned["edges"] < 0.35


def test_compare_elements_skips_off_screen_misplaced_and_tiny() -> None:
    ref = _synthetic_scene()
    spec = {
        "elements": [
            FACADE,
            {"id": "gone", "priority": "P1", "assets": ["g"], "region": [0.1, 0.1, 0.3, 0.3]},
            {"id": "moved", "priority": "P1", "assets": ["m"], "region": [0.1, 0.1, 0.3, 0.3]},
            {"id": "speck", "priority": "P2", "assets": ["s"], "region": [0.5, 0.5, 0.52, 0.52]},
        ]
    }
    results = [
        {"id": "facade", "status": "ok", "bbox": FACADE["region"], "assets": ["facade_a"]},
        {"id": "gone", "status": "missing", "bbox": None, "assets": ["g"]},
        {"id": "moved", "status": "misplaced", "bbox": [0.6, 0.6, 0.8, 0.8], "assets": ["m"]},
        {"id": "speck", "status": "ok", "bbox": [0.5, 0.5, 0.52, 0.52], "assets": ["s"]},
    ]
    rows = compare_elements(ref, ref, spec, results)
    assert [r["id"] for r in rows] == ["facade"]
    assert rows[0]["failing"] == [] and element_score(rows) == 1.0


# ------------------------------------------------------------------ scorecard integration


def test_flat_facade_becomes_a_structured_element_detail_fix() -> None:
    ref = _synthetic_scene()
    h = ref.shape[0]
    flat = ref.copy()
    flat[h // 3 : 2 * h // 3] = (0.78, 0.66, 0.52)  # windows gone: one plain slab
    card = score_shot(ref, flat, SPEC, mode="clay", probe=PROBE, manifest_asset_ids={"facade_a"})
    row = card["element_match"][0]
    assert row["id"] == "facade" and "detail" in row["failing"]
    assert card["element_match_score"] == 0.0
    fix = next(f for f in card["fixes"] if f["kind"] in ("element_detail", "element_shape"))
    assert fix["fix_target"] == {"type": "asset", "ids": ["facade_a"]}
    assert fix["param"] == "build.py geometry" and fix["auto"] is None
    assert fix["handoff"] == "uv run python -m tools.asset_loop run <manifest> --asset facade_a"
    assert fix["amount"]["detail"] < 0.45
    # identical render: the element matches and adds no fix
    same = score_shot(ref, ref, SPEC, mode="clay", probe=PROBE, manifest_asset_ids={"facade_a"})
    assert not same["element_match"][0]["failing"]
    assert not any(f["kind"].startswith("element_") for f in same["fixes"])


def test_shape_fixes_wait_until_framing_passes() -> None:
    ref = _synthetic_scene()
    turned = ref.copy()
    h = ref.shape[0]
    band = turned[h // 3 : 2 * h // 3]
    turned[h // 3 : 2 * h // 3] = np.swapaxes(band[:, : band.shape[0]], 0, 1)[
        : band.shape[0]
    ].repeat(band.shape[1] // band.shape[0] + 1, axis=1)[:, : band.shape[1]]
    kw = dict(mode="clay", probe=PROBE, manifest_asset_ids={"facade_a"}, stage="tertiary")
    card = score_shot(ref, turned, SPEC, **kw)
    assert "edges" in card["element_match"][0]["failing"]
    shape = [f for f in card["fixes"] if f["kind"] == "element_shape"]
    framing = any(f["kind"] == "framing" for f in card["fixes"])
    assert bool(shape) != framing  # held back exactly when the camera is off
    loose = dict(SPEC, acceptance={"tertiary": {"structure": 0.0}})
    card = score_shot(ref, turned, loose, **kw)
    assert not any(f["kind"] == "framing" for f in card["fixes"])
    assert any(f["kind"] == "element_shape" for f in card["fixes"])


def test_blockout_stage_drops_element_shape_and_detail_fixes() -> None:
    ref = _synthetic_scene()
    flat = ref.copy()
    flat[ref.shape[0] // 3 : 2 * ref.shape[0] // 3] = 0.6
    card = score_shot(
        ref, flat, SPEC, mode="clay", probe=PROBE, manifest_asset_ids={"facade_a"}, stage="blockout"
    )
    kinds = {f["kind"] for f in card["fixes"]}
    assert not kinds & {"element_shape", "element_detail"}


def test_structured_fix_misplaced_and_framing() -> None:
    spec = {"elements": [{"id": "porch", "region": [0.4, 0.4, 0.6, 0.8]}]}
    rec = {"id": "porch", "bbox": [0.0, 0.6, 0.2, 1.0]}
    fix = {"kind": "element_misplaced", "target": ["porch_a"], "element": "porch"}
    out = structured_fix(fix, rec, spec)
    assert out["direction"] == "shift on screen right/up"
    assert out["amount"] == {"dx": 0.4, "dy": -0.2, "scale": 1.0}
    framing = {"kind": "framing", "target": ["camera"]}
    assert structured_fix(framing, None, spec)["auto"] is None
    spec["camera_match"] = {"points": [{"label": "a"}]}
    assert structured_fix(framing, None, spec)["auto"] == "camera"


# ------------------------------------------------------------------ auto driver


def _res(tmp: Path, *, passed=False, verdict="flat", stalled=False, fixes=(), **entry) -> dict:
    judgement = {"verdict": verdict, "stalled": stalled, "best_iter": 1, "delta_vs_best": -0.05}
    e = {"iter": 2, "stage": "primary", "judgement": judgement, **entry}
    card = {
        "passed": passed,
        "fixes": list(fixes),
        "scores": {},
        "overall": 0.5,
        "mode": "clay",
        "failures": [],
    }
    return {"entry": e, "card": card, "advice": [], "iter_dir": tmp}


def _args(tmp: Path, **kw) -> SimpleNamespace:
    base = dict(
        manifest=tmp / "scene_manifest.json",
        camera="Cam_01",
        max_iter=4,
        stage=None,
        force=False,
        blend=None,
        rollback=False,
        stop_before_lookdev=False,
        res=256,
        blender=None,
        timeout=60,
        note="",
    )
    base.update(kw)
    return SimpleNamespace(**base)


GEOM_FIX = {
    "kind": "element_detail",
    "priority": "P0",
    "target": ["facade_a"],
    "fix_target": {"type": "asset", "ids": ["facade_a"]},
    "direction": "add structure parts",
    "amount": {"detail": 0.2},
    "auto": None,
    "handoff": "uv run python -m tools.asset_loop run <manifest> --asset facade_a",
}
CAM_FIX = {"kind": "framing", "priority": "P0", "target": ["camera"], "auto": "camera"}


def _drive(monkeypatch, tmp_path, results, **kw) -> tuple[int, list]:
    calls = []
    seq = iter(results)

    def fake_run(*a, **k):
        calls.append(k)
        return next(seq)

    monkeypatch.setattr(rp, "run_iteration", fake_run)
    monkeypatch.setattr(rp, "_print_result", lambda *a: None)
    return rp.cmd_auto(_args(tmp_path, **kw)), calls


def test_auto_stops_with_an_edit_sheet_when_geometry_must_change(
    monkeypatch, tmp_path, capsys
) -> None:
    code, calls = _drive(monkeypatch, tmp_path, [_res(tmp_path, fixes=[GEOM_FIX])])
    assert code == rp.AUTO_EXIT["needs_edits"] and len(calls) == 1
    out = capsys.readouterr().out
    assert "asset:facade_a" in out and "--asset facade_a" in out


def test_auto_applies_the_camera_solve_once_then_continues(monkeypatch, tmp_path) -> None:
    solves = []
    monkeypatch.setattr(
        rp, "solve_camera_fix", lambda m, c: solves.append(c) or {"rms_px": 3, "fields": ["lens"]}
    )
    results = [
        _res(tmp_path, fixes=[CAM_FIX]),
        _res(tmp_path, fixes=[CAM_FIX, GEOM_FIX]),
    ]
    code, calls = _drive(monkeypatch, tmp_path, results)
    assert solves == ["Cam_01"] and len(calls) == 2
    assert code == rp.AUTO_EXIT["needs_edits"]


def test_auto_lists_framing_for_a_person_when_the_camera_solve_is_rejected(
    monkeypatch, tmp_path, capsys
) -> None:
    monkeypatch.setattr(rp, "solve_camera_fix", lambda m, c: None)
    cam = dict(CAM_FIX, fix_target={"type": "camera", "ids": ["camera"]}, direction="re-solve")
    code, _ = _drive(monkeypatch, tmp_path, [_res(tmp_path, fixes=[cam, GEOM_FIX])])
    out = capsys.readouterr().out
    assert code == rp.AUTO_EXIT["needs_edits"]
    assert "camera:camera" in out and "match-camera --overlay" in out


def test_auto_walks_stages_and_stops_when_ready(monkeypatch, tmp_path) -> None:
    results = [
        _res(tmp_path, passed=True, advance_to="secondary"),
        _res(tmp_path, passed=True, status="ready_for_human_review"),
    ]
    code, calls = _drive(monkeypatch, tmp_path, results)
    assert code == rp.AUTO_EXIT["ready"] and len(calls) == 2
    code, _ = _drive(
        monkeypatch,
        tmp_path,
        [_res(tmp_path, passed=True, advance_to="material")],
        stop_before_lookdev=True,
    )
    assert code == rp.AUTO_EXIT["ready"]


def test_auto_stall_and_max_iter(monkeypatch, tmp_path, capsys) -> None:
    code, _ = _drive(monkeypatch, tmp_path, [_res(tmp_path, stalled=True, fixes=[GEOM_FIX])])
    assert code == rp.AUTO_EXIT["stalled"] and "close-up reference" in capsys.readouterr().out
    monkeypatch.setattr(rp, "solve_camera_fix", lambda m, c: {"rms_px": 1, "fields": ["lens"]})
    results = [_res(tmp_path, passed=True, advance_to="secondary")] * 2
    code, _ = _drive(monkeypatch, tmp_path, results, max_iter=2)
    assert code == rp.AUTO_EXIT["max_iter"]


def test_auto_regression_saves_the_diff_and_only_restores_clean_rounds(
    monkeypatch, tmp_path, capsys
) -> None:
    scene_dir = tmp_path
    best = {"iter": 1, "git_head": "abc123", "changed_files": []}
    monkeypatch.setattr(rp, "read_ledger", lambda p: [best])
    monkeypatch.setattr(rp, "rollback_files", lambda d, b: (["scenes/s/assets/a/build.py"], None))
    monkeypatch.setattr(rp, "_git", lambda *a: "diff --git a b")
    restored = []
    monkeypatch.setattr(rp.subprocess, "run", lambda cmd, **k: restored.append(cmd))
    code, _ = _drive(monkeypatch, scene_dir, [_res(tmp_path, verdict="regressed")])
    assert code == rp.AUTO_EXIT["regressed"] and not restored
    assert (tmp_path / "regressed.patch").read_text().startswith("diff --git")
    assert "pass --rollback" in capsys.readouterr().out
    code, _ = _drive(monkeypatch, scene_dir, [_res(tmp_path, verdict="regressed")], rollback=True)
    assert restored == [
        ["git", "restore", "--source", "abc123", "--", "scenes/s/assets/a/build.py"]
    ]


def test_rollback_refuses_rounds_measured_on_uncommitted_edits(monkeypatch) -> None:
    scene = REPO_ROOT / "scenes" / "vintage_old_school"
    monkeypatch.setattr(rp, "_git", lambda *a: "scenes/vintage_old_school/assets/x/build.py\n")
    dirty = {"iter": 3, "git_head": "abc", "changed_files": ["scenes/vintage_old_school/a.py"]}
    files, why = rp.rollback_files(scene, dirty)
    assert files == ["scenes/vintage_old_school/assets/x/build.py"] and "uncommitted" in why
    clean = {"iter": 3, "git_head": "abc", "changed_files": ["tools/replicate.py"]}
    assert rp.rollback_files(scene, clean)[1] is None


def test_probe_offers_a_material_preview_mode() -> None:
    src = (REPO_ROOT / "tools" / "blender_shot_probe.py").read_text(encoding="utf-8")
    assert 'choices=("clay", "preview", "asis")' in src
    assert 'if args.mode == "clay":\n            info["clay_slots"]' in src


# ------------------------------------------------------------------ framing verdict


def _kinds(card: dict) -> list[str]:
    return [f["kind"] for f in card["fixes"]]


def test_reframed_render_blames_the_camera_and_wrong_geometry_does_not() -> None:
    ref = _synthetic_scene()
    h = ref.shape[0]
    panned = np.roll(ref, -int(0.06 * h), axis=0)  # same scene, camera tilted up
    s = framing_search(ref, panned)  # the scene is already at the analysis width
    assert s["identity"] < 0.3 and s["best"] > 0.9
    assert s["dy"] == 0.06 and s["dx"] == 0.0 and s["zoom"] == 1.0
    kw = dict(mode="clay", probe=PROBE, manifest_asset_ids={"facade_a"}, stage="blockout")
    card = score_shot(ref, panned, SPEC, **kw)
    assert card["framing"]["off"]
    assert "framing" in _kinds(card) and "structure_mismatch" not in _kinds(card)
    framing = next(f for f in card["fixes"] if f["kind"] == "framing")
    assert framing["metrics"]["dy"] > 0 and "re-framing" in framing["evidence"]

    # The annotated points say the camera is right: the lines differ because the scene does.
    ok_cam = score_shot(ref, panned, SPEC, camera_check={"current_rms_px": 3.0}, **kw)
    assert "framing" not in _kinds(ok_cam)
    mismatch = next(f for f in ok_cam["fixes"] if f["kind"] == "structure_mismatch")
    assert mismatch["priority"] == "P0" and mismatch["cells"]
    # the worst cells are the sky band, which no element covers: register it, not an asset
    assert mismatch["target"] == ["shot_spec"] and mismatch["elements"] == []
    assert mismatch["auto"] is None and mismatch["fix_target"]["type"] == "asset"
    # ... and when they say it is off, the camera comes first again.
    off_cam = score_shot(ref, panned, SPEC, camera_check={"current_rms_px": 40.0}, **kw)
    assert _kinds(off_cam)[0] == "framing"


def test_new_geometry_in_the_frame_is_a_structure_mismatch_not_framing() -> None:
    ref = _synthetic_scene()
    h, w = ref.shape[:2]
    rebuilt = ref.copy()
    rebuilt[: h // 3] = (0.70, 0.80, 0.92)  # the roof is gone
    rebuilt[h // 3 : 2 * h // 3] = (0.78, 0.66, 0.52)  # ... and timber posts replace windows
    for c in range(10, w, 26):
        rebuilt[h // 3 : 2 * h // 3, c : c + 5] = 0.2
    card = score_shot(ref, rebuilt, SPEC, mode="clay", probe=PROBE, stage="blockout")
    assert card["scores"]["structure"] < 0.30
    assert not card["framing"]["off"]
    assert "structure_mismatch" in _kinds(card) and "framing" not in _kinds(card)
    mismatch = next(f for f in card["fixes"] if f["kind"] == "structure_mismatch")
    assert mismatch["target"] == ["facade_a"] and mismatch["elements"] == ["facade"]
    assert mismatch["handoff"].endswith("--asset facade_a")


def test_structure_above_the_line_adds_neither_fix() -> None:
    ref = _synthetic_scene()
    card = score_shot(ref, ref, SPEC, mode="clay", probe=PROBE, stage="blockout")
    assert card["framing"]["search"]["gain"] < 0.01
    assert not {"framing", "structure_mismatch"} & set(_kinds(card))


def test_structure_mismatch_names_the_smallest_element_in_each_bad_cell() -> None:
    ref = _synthetic_scene()
    h, w = ref.shape[:2]
    rebuilt = ref.copy()
    rebuilt[: h // 3] = (0.70, 0.80, 0.92)
    rebuilt[h // 3 : 2 * h // 3] = (0.78, 0.66, 0.52)
    for c in range(10, w, 26):
        rebuilt[h // 3 : 2 * h // 3, c : c + 5] = 0.2
    ground = {"id": "ground", "priority": "P2", "assets": ["land"], "region": [0, 0, 1, 1]}
    spec = {"elements": [FACADE, ground]}
    probe = {
        "assets": {
            **PROBE["assets"],
            "land": {"visible_fraction": 0.9, "bbox": [0, 0, 1, 1], "in_frustum": True},
        }
    }
    kw = dict(mode="clay", probe=probe, stage="blockout", camera_check={"current_rms_px": 2.0})
    card = score_shot(ref, rebuilt, spec, **kw)
    mismatch = next(f for f in card["fixes"] if f["kind"] == "structure_mismatch")
    # the frame-filling ground covers every cell but only owns the ones nothing else covers
    assert mismatch["elements"][0] == "facade" and mismatch["target"][0] == "facade_a"
    assert len(mismatch["elements"]) <= 3
