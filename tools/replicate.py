"""Per-shot replication loop: score a render vs its reference, log the iteration, say what next.

The loop for one camera is::

    edit assets / lighting  ->  run (probe + render)  ->  score  ->  ledger  ->  top fixes
          ^                                                                        |
          +------------------------------------------------------------------------+

Subcommands::

    # Static checks on camera.shot_spec (asset ids exist, regions valid, refs on disk)
    python -m tools.replicate spec-check scenes/<scene>/scene_manifest.json

    # Draft a shot_spec for any camera from the manifest (then edit it, then --write)
    python -m tools.replicate init scenes/<scene>/scene_manifest.json --camera Cam_01 [--write]

    # Static checks for the camera's current (or a given) build stage; run does this first
    python -m tools.replicate preflight scenes/<scene>/scene_manifest.json --camera Cam_01

    # One full iteration at the camera's current stage (blockout -> primary -> secondary ->
    # tertiary -> material -> light; a pass moves the camera on to the next stage)
    python -m tools.replicate run scenes/<scene>/scene_manifest.json --camera Cam_01 \\
        --note "desk: added stretchers + book box" [--stage primary] [--force]

    # Drive it: run -> score -> apply auto fixes (camera solve) -> run ... until a person must
    # edit geometry (prints a per-asset edit sheet), a stall, a regression or a pass
    python -m tools.replicate auto scenes/<scene>/scene_manifest.json --camera Cam_01 \\
        --max-iter 6 [--rollback] [--stop-before-lookdev]
    # Every camera at a glance / auto for all runnable cameras (D7)
    python -m tools.replicate board scenes/a/scene_manifest.json scenes/b/scene_manifest.json
    python -m tools.replicate auto-all scenes/a/scene_manifest.json --max-iter 6
    # Score an existing render (e.g. a Cycles final from another machine)
    python -m tools.replicate score scenes/<scene>/scene_manifest.json --camera Cam_01 \\
        --render path.png [--probe probe.json] --stage light --note "..."

    # Solve location/aim/lens from shot_spec.camera_match point pairs (dry run, then --write)
    python -m tools.replicate match-camera scenes/<scene>/scene_manifest.json --camera Cam_01 \\
        [--overlay match.png] [--fix-lens] [--write]

    # Ledger overview / human final review
    python -m tools.replicate status scenes/<scene>/scene_manifest.json
    python -m tools.replicate review scenes/<scene>/scene_manifest.json --camera Cam_01 \\
        --iter 7 --verdict approve|reject --note "..."

Artifacts (images, probe, scorecard) go to ``scenes/<scene>/qa/replication/<cam>/iter_NNN/``
(gitignored). The ledger ``scenes/<scene>/replication/<cam>.ledger.jsonl`` is committed: it is
the memory of what was tried, what helped and what regressed.
"""

from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw

from blender_lib.camera_match import MIN_POINTS as MIN_MATCH_POINTS
from blender_lib.camera_match import (
    MatchResult,
    apply_to_config,
    camera_check,
    params_from_config,
    project,
    solve_camera,
    solved_world,
)
from blender_lib.shot_fidelity import (
    DEFAULT_ACCEPTANCE,
    STAGE_MODE,
    STAGES,
    next_stage,
    score_shot,
)
from tools.replicate_stages import draft_shot_spec, find_camera, preflight

ROOT = Path(__file__).resolve().parents[1]
REGRESSION_TOLERANCE = 0.02
METRIC_REGRESSION_TOLERANCE = 0.05
STALL_WINDOW = 3
STALL_DELTA = 0.01
STAGE_LOCKS: dict[str, dict[str, Any]] = {
    "blockout": {
        "locks": "camera",
        "message": "camera pose & lens locked (blockout passed)",
    },
    "primary": {
        "locks": "elements",
        "message": "P0/P1 layout & positions locked (primary passed)",
    },
    "tertiary": {
        "locks": "geometry",
        "max_structure_drop": 0.06,
        "message": "asset geometry & silhouette locked (tertiary passed)",
    },
}
# Files whose content defines "the measuring instrument". Scores are only comparable between
# iterations measured with the same instrument: fixing the probe's clay pass or a metric changes
# every score, and must not be judged as a model regression or improvement.
INSTRUMENT_FILES = (
    "blender_lib/shot_fidelity.py",
    "blender_lib/element_compare.py",
    "tools/blender_shot_probe.py",
    "blender_lib/lighting_rig.py",
    "blender_lib/detail_metrics.py",
    "blender_lib/material_standards.py",
    "blender_lib/screen_budget.py",
    "tools/replicate_stages.py",
    "tools/replicate.py",
)
# Bumped when a stage pass starts to mean more. 2 = elements must match their reference crops
# and lookdev previews carry the scene's real materials; earlier passes of the stages those
# rules cover are re-checked instead of trusted.
# 3 = measured kit detail, critical texture channels and direct light by region.
GATE_VERSION = 3
MIN_GATE_VERSION = {"primary": 2, "secondary": 2, "tertiary": 3, "material": 3, "light": 3}
ORGANIC_COLLECTIONS = {"04_Foliage", "07_Horizon"}
DEFAULT_BLENDER_CANDIDATES = (
    "/Applications/Blender.app/Contents/MacOS/Blender",
    r"D:\Blender 5.1\blender.exe",
    "blender",
)

STATUS_COLORS = {
    "ok": (60, 200, 90),
    "misplaced": (240, 190, 40),
    "occluded": (240, 120, 40),
    "missing": (230, 50, 50),
    "blockout_proxy": (200, 60, 200),
}


# --------------------------------------------------------------------------- manifest helpers


def load_manifest(path: Path) -> dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def camera_cfg(manifest: dict[str, Any], cam_id: str) -> dict[str, Any]:
    """``cameras[id]``, or the single ``camera`` (id ``"camera"``); edits write back."""
    return find_camera(manifest, cam_id)


def all_cameras(manifest: dict[str, Any]) -> list[dict[str, Any]]:
    """Every camera with an id: the ``cameras`` list, else the single ``camera`` as "camera"."""
    cams = list(manifest.get("cameras") or [])
    if not cams and manifest.get("camera"):
        cams = [{"id": "camera", **manifest["camera"]}]
    return [c for c in cams if c.get("id")]


def spec_cameras(manifest: dict[str, Any]) -> list[dict[str, Any]]:
    return [c for c in all_cameras(manifest) if c.get("shot_spec")]


def check_shot_specs(manifest: dict[str, Any], scene_dir: Path) -> list[dict[str, Any]]:
    """Return a list of findings ``{camera, level, code, message}`` for every shot_spec."""
    asset_ids = {a["id"] for a in manifest.get("assets", [])}
    findings: list[dict[str, Any]] = []

    def add(cam: str, level: str, code: str, msg: str) -> None:
        findings.append({"camera": cam, "level": level, "code": code, "message": msg})

    for cam in spec_cameras(manifest):
        cid = cam["id"]
        spec = cam["shot_spec"]
        ref = cam.get("reference_image")
        if not ref:
            add(cid, "error", "NO_REFERENCE", "shot_spec needs camera.reference_image")
        elif not (scene_dir / ref).is_file():
            add(cid, "error", "REFERENCE_NOT_FOUND", f"{ref} missing on disk")
        seen: set[str] = set()
        prios = {"P0": 0, "P1": 0, "P2": 0}
        for el in spec.get("elements", []):
            eid = el.get("id", "?")
            if eid in seen:
                add(cid, "error", "DUPLICATE_ELEMENT", eid)
            seen.add(eid)
            prios[el.get("priority", "P1")] = prios.get(el.get("priority", "P1"), 0) + 1
            unknown = [a for a in el.get("assets", []) if a not in asset_ids]
            if not el.get("assets"):
                add(cid, "warn", "DESIGN_GAP", f"{eid}: no asset listed yet ({el.get('label')})")
            elif unknown:
                add(cid, "warn", "DESIGN_GAP", f"{eid}: assets not in manifest: {unknown}")
            reg = el.get("region")
            if reg is not None and not (
                len(reg) == 4 and 0 <= reg[0] < reg[2] <= 1 and 0 <= reg[1] < reg[3] <= 1
            ):
                add(cid, "error", "BAD_REGION", f"{eid}: region must be [x0,y0,x1,y1] in 0..1")
            if (
                el.get("priority") in ("P0", "P1")
                and not el.get("craft")
                and el.get("kind") != "feature"
            ):
                add(cid, "warn", "NO_CRAFT", f"{eid}: P0/P1 element without craft checklist")
        cm_points = (spec.get("camera_match") or {}).get("points") or []
        if cm_points and len(cm_points) < MIN_MATCH_POINTS:
            add(
                cid,
                "error",
                "CAMERA_MATCH_POINTS",
                f"camera_match needs >= {MIN_MATCH_POINTS} points, has {len(cm_points)}",
            )
        elif not cm_points:
            add(cid, "warn", "NO_CAMERA_MATCH", "no camera_match points: framing is hand-tuned")
        if prios["P0"] == 0:
            add(cid, "warn", "NO_P0", "no P0 element: composition anchors are undefined")
        if cam.get("reference_pick") and spec.get("regions_reviewed_for") != ref:
            add(
                cid,
                "warn",
                "REGIONS_UNREVIEWED",
                f"reference changed to {ref}: re-check element regions, then set "
                "shot_spec.regions_reviewed_for to it",
            )
    return findings


# --------------------------------------------------------------------------- ledger


def ledger_path(scene_dir: Path, cam_id: str) -> Path:
    return scene_dir / "replication" / f"{cam_id}.ledger.jsonl"


def read_ledger(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


def _git(*args: str) -> str:
    try:
        out = subprocess.run(
            ["git", *args], cwd=ROOT, capture_output=True, text=True, check=False, timeout=20
        )
        return out.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ""


def _changed_files() -> list[str]:
    files = []
    for line in _git("status", "--porcelain", "--untracked-files=no").splitlines():
        # _git() strips the output, which eats the first line's leading status space, so split
        # on whitespace instead of slicing a fixed "XY " prefix (".gitignore" became "gitignore").
        parts = line.split(maxsplit=1)
        path = parts[1].split(" -> ")[-1].strip() if len(parts) == 2 else ""
        if path and not path.endswith(".ledger.jsonl"):
            files.append(path)
    return files


def portable_path(path: Path | str) -> str:
    """Path for the committed ledger: repo-relative, never a machine-specific absolute path.

    The ledger is committed (and the repo may be public), so absolute paths would leak the local
    user name and are meaningless on the render machine anyway.
    """
    p = Path(path)
    posix = p.as_posix()
    if not p.is_absolute():
        return f"<external>/{p.name}" if posix.startswith("/") else posix
    try:
        return p.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return f"<external>/{p.name}"


def reserve_iteration(scene_dir: Path, cam_id: str) -> tuple[int, Path]:
    """Claim the next iteration number and its artifact dir.

    Takes the max of the ledger and the existing ``iter_NNN`` dirs and claims the dir with an
    exclusive mkdir, so a ``score`` started while a ``run`` is still rendering cannot reuse
    (and overwrite) the running iteration's number.
    """
    base = scene_dir / "qa" / "replication" / cam_id
    base.mkdir(parents=True, exist_ok=True)
    used = [h["iter"] for h in read_ledger(ledger_path(scene_dir, cam_id))]
    used += [int(p.name[5:]) for p in base.glob("iter_[0-9][0-9][0-9]") if p.name[5:].isdigit()]
    n = max(used, default=0) + 1
    while True:
        iter_dir = base / f"iter_{n:03d}"
        try:
            iter_dir.mkdir()
            return n, iter_dir
        except FileExistsError:
            n += 1


def instrument_version() -> str:
    """Short content hash of the scorer + probe (see ``INSTRUMENT_FILES``)."""
    h = hashlib.sha1()
    for rel in INSTRUMENT_FILES:
        path = ROOT / rel
        h.update(rel.encode())
        h.update(path.read_bytes() if path.is_file() else b"<missing>")
    return h.hexdigest()[:10]


def _top_fix_key(entry: dict[str, Any]) -> tuple[str, tuple[str, ...]] | None:
    fixes = entry.get("top_fixes") or []
    if not fixes:
        return None
    top = fixes[0]
    return (str(top.get("kind", "")), tuple(str(t) for t in (top.get("target") or ())))


def judge_iteration(history: list[dict[str, Any]], entry: dict[str, Any]) -> dict[str, Any]:
    """Compare ``entry`` with the best earlier iteration of the same stage, mode and instrument.

    Stages have different pass lines and fix lists, so a ``primary`` score is never judged
    against a ``tertiary`` one. When the instrument changed, the entry becomes a new baseline
    (``instrument_changed``).
    """

    def comparable(h: dict[str, Any]) -> bool:
        return (
            h.get("mode") == entry["mode"]
            and h.get("stage") == entry.get("stage")
            and bool(h.get("stage_forced")) == bool(entry.get("stage_forced"))
        )

    same = [h for h in history if comparable(h) and h.get("instrument") == entry.get("instrument")]
    if not same:
        changed = any(comparable(h) for h in history)
        return {
            "verdict": "baseline",
            "best_iter": None,
            "delta_vs_best": None,
            "regressed_metrics": {},
            "stalled": False,
            "stall_reason": None,
            "instrument_changed": changed,
        }
    best = max(same, key=lambda h: h["overall"])
    prev = same[-1]
    delta_best = entry["overall"] - best["overall"]
    delta_prev = entry["overall"] - prev["overall"]

    best_scores = best.get("scores") or {}
    cur_scores = entry.get("scores") or {}
    regressed_metrics: dict[str, float] = {}
    for k, cur_v in cur_scores.items():
        best_v = best_scores.get(k)
        if (
            isinstance(cur_v, (int, float))
            and not isinstance(cur_v, bool)
            and isinstance(best_v, (int, float))
            and not isinstance(best_v, bool)
        ):
            diff = float(cur_v) - float(best_v)
            if diff < -METRIC_REGRESSION_TOLERANCE:
                regressed_metrics[k] = round(diff, 4)

    if delta_best < -REGRESSION_TOLERANCE or regressed_metrics:
        verdict = "regressed"
    elif delta_prev > STALL_DELTA:
        verdict = "improved"
    else:
        verdict = "flat"

    recent = [*same[-(STALL_WINDOW - 1) :], entry]
    stall_reason: str | None = None
    if len(recent) >= STALL_WINDOW:
        overalls = [float(r["overall"]) for r in recent]
        deltas = [overalls[i + 1] - overalls[i] for i in range(len(overalls) - 1)]
        top_keys = [_top_fix_key(r) for r in recent]
        if max(overalls) - min(overalls) < STALL_DELTA:
            stall_reason = "flat_score"
        elif (
            len(deltas) >= 2
            and all(deltas[i] * deltas[i + 1] < 0 for i in range(len(deltas) - 1))
            and abs(overalls[-1] - overalls[0]) < REGRESSION_TOLERANCE
            and min(abs(d) for d in deltas) >= STALL_DELTA * 0.5
        ):
            stall_reason = "oscillating"
        elif (
            not entry.get("passed")
            and all(k is not None for k in top_keys)
            and len(set(top_keys)) == 1
        ):
            stall_reason = "same_top_fix"
    stalled = stall_reason is not None

    return {
        "verdict": verdict,
        "best_iter": best["iter"],
        "best_overall": best["overall"],
        "delta_vs_best": round(delta_best, 4),
        "delta_vs_prev": round(delta_prev, 4),
        "regressed_metrics": regressed_metrics,
        "stalled": stalled,
        "stall_reason": stall_reason,
    }


def camera_snapshot(cam: dict[str, Any]) -> dict[str, Any]:
    """Canonical snapshot of camera pose and lens for staged lock comparison."""
    snap: dict[str, Any] = {}
    for key in ("location", "target"):
        val = cam.get(key)
        if isinstance(val, (list, tuple)) and len(val) == 3:
            snap[key] = [round(float(x), 4) for x in val]
    for key in ("lens_mm", "sensor_width"):
        val = cam.get(key)
        if isinstance(val, (int, float)) and not isinstance(val, bool):
            snap[key] = round(float(val), 4)
    return snap


def _snapshot_drifted(prev: dict[str, Any], cur: dict[str, Any], tol: float = 1e-3) -> list[str]:
    drifted: list[str] = []
    for key in ("location", "target", "lens_mm", "sensor_width"):
        if key not in prev:
            continue
        pv = prev[key]
        cv = cur.get(key)
        if cv is None:
            drifted.append(key)
            continue
        if isinstance(pv, list) and isinstance(cv, list) and len(pv) == len(cv):
            if any(abs(float(a) - float(b)) > tol for a, b in zip(pv, cv, strict=True)):
                drifted.append(key)
        elif isinstance(pv, (int, float)) and isinstance(cv, (int, float)):
            if abs(float(pv) - float(cv)) > tol:
                drifted.append(key)
        elif pv != cv:
            drifted.append(key)
    return drifted


def stage_passed(entry: dict[str, Any], stage: str) -> bool:
    """``entry`` passed ``stage`` under today's gate (see ``GATE_VERSION``)."""
    if entry.get("stage") != stage or not entry.get("passed") or entry.get("stage_forced"):
        return False
    return int(entry.get("gate_version") or 1) >= MIN_GATE_VERSION.get(stage, 1)


def locked_stages(history: list[dict[str, Any]], stage: str | None) -> list[str]:
    """Passed lock-owning stages strictly preceding ``stage`` in the progression."""
    if stage is None or stage not in STAGES:
        return []
    idx = STAGES.index(stage)
    return [
        s for s in STAGES[:idx] if s in STAGE_LOCKS and any(stage_passed(h, s) for h in history)
    ]


def is_camera_locked(
    history: list[dict[str, Any]], stage: str | None, *, unlock: bool = False
) -> bool:
    """True when ``blockout`` has passed and camera edits are frozen unless ``--unlock``."""
    return not unlock and "blockout" in locked_stages(history, stage)


def check_stage_locks(
    manifest: dict[str, Any],
    cam_id: str,
    history: list[dict[str, Any]],
    card: dict[str, Any],
    stage: str | None,
    *,
    unlock: bool = False,
) -> list[dict[str, Any]]:
    """Verify earlier passed stages' contracts have not been broken in ``stage``."""
    if unlock or stage is None:
        return []
    active = locked_stages(history, stage)
    violations: list[dict[str, Any]] = []
    if "blockout" in active:
        b_ref = next(
            (h for h in reversed(history) if h.get("stage") == "blockout" and h.get("passed")),
            None,
        )
        if b_ref and b_ref.get("camera_snapshot"):
            cam = camera_cfg(manifest, cam_id)
            drifted = _snapshot_drifted(b_ref["camera_snapshot"], camera_snapshot(cam))
            if drifted:
                violations.append(
                    {
                        "stage": "blockout",
                        "lock": "camera",
                        "code": "LOCK_CAMERA_DRIFT",
                        "drifted": drifted,
                        "message": (
                            f"LOCK_CAMERA_DRIFT: blockout passed camera lock violated "
                            f"({', '.join(drifted)} changed; pass --unlock to re-solve)"
                        ),
                    }
                )
    if "primary" in active and card.get("elements"):
        broken = [
            e["id"]
            for e in card["elements"]
            if e.get("priority") in ("P0", "P1") and e.get("status") != "ok"
        ]
        if broken:
            violations.append(
                {
                    "stage": "primary",
                    "lock": "elements",
                    "code": "LOCK_ELEMENTS_BROKEN",
                    "elements": broken,
                    "message": (
                        f"LOCK_ELEMENTS_BROKEN: primary P0/P1 layout lock violated "
                        f"({', '.join(broken[:6])} no longer ok; pass --unlock to revise)"
                    ),
                }
            )
    if "tertiary" in active:
        t_passed = [
            h
            for h in history
            if stage_passed(h, "tertiary")
            and isinstance((h.get("scores") or {}).get("structure"), (int, float))
        ]
        if t_passed:
            t_ref = max(t_passed, key=lambda h: float(h.get("overall", 0.0)))
            ref_s = float(t_ref["scores"]["structure"])
            cur_s = (card.get("scores") or {}).get("structure")
            max_drop = float(STAGE_LOCKS["tertiary"]["max_structure_drop"])
            if isinstance(cur_s, (int, float)) and not isinstance(cur_s, bool):
                drop = ref_s - float(cur_s)
                if drop > max_drop:
                    violations.append(
                        {
                            "stage": "tertiary",
                            "lock": "geometry",
                            "code": "LOCK_STRUCTURE_REGRESSED",
                            "delta": round(-drop, 4),
                            "message": (
                                f"LOCK_STRUCTURE_REGRESSED: tertiary geometry lock violated "
                                f"(structure {float(cur_s):.3f} vs {ref_s:.3f}, drop {drop:.3f} "
                                f"> {max_drop:.2f}; pass --unlock to bypass)"
                            ),
                        }
                    )
    return violations


def current_stage(history: list[dict[str, Any]]) -> str:
    """Stage the camera is at: the last staged entry's stage, or the next one if it passed.

    Entries without ``stage`` (ledgers from before staging) are ignored, so such cameras
    start at ``blockout``. A passed ``light`` stays at ``light`` (ready for human review).
    A stage whose only passes predate the current gate is run again before anything after it.
    """
    staged = [h for h in history if h.get("stage") in STAGES and not h.get("stage_forced")]
    if not staged:
        return STAGES[0]
    last = staged[-1]
    for s in STAGES[: STAGES.index(last["stage"]) + 1]:
        runs = [h for h in staged if h["stage"] == s]
        if any(h.get("passed") for h in runs) and not any(stage_passed(h, s) for h in runs):
            return s
    if last.get("passed"):
        return next_stage(last["stage"]) or last["stage"]
    return last["stage"]


def spec_with_shapes(spec: dict[str, Any], manifest: dict[str, Any]) -> dict[str, Any]:
    """``spec`` with ``shape: "organic"`` on elements made only of foliage / terrain assets
    (an explicit ``shape`` in the shot_spec wins)."""
    col = {a["id"]: a.get("collection") for a in manifest.get("assets", [])}
    elements = []
    for el in spec.get("elements", []):
        cols = {col.get(a) for a in el.get("assets", [])}
        if "shape" not in el and cols and cols <= ORGANIC_COLLECTIONS:
            el = {**el, "shape": "organic"}
        elements.append(el)
    return {**spec, "elements": elements} if "elements" in spec else spec


def preview_problem(probe: dict[str, Any] | None, mode: str | None) -> str | None:
    """Why a lookdev score of this render would be meaningless (``None`` = fine).

    A preview that never got lookdev.json shows the assets' placeholder greys; scoring it as
    ``material`` / ``light`` sends the loop after colours and lights that are not in the picture.
    """
    if mode != "lookdev" or (probe or {}).get("render", {}).get("mode") != "preview":
        return None
    look = (probe or {}).get("assembly", {}).get("lookdev")
    if not look or not look.get("slots_bound"):
        return "preview was rendered without the scene's lookdev.json materials: re-run the probe"
    return None


def resolve_stage(
    history: list[dict[str, Any]], requested: str | None, *, force: bool = False
) -> tuple[str, bool]:
    """``(stage, forced)``. Going back is always allowed; skipping ahead needs ``force``."""
    auto = current_stage(history)
    if requested is None or requested == auto:
        return auto, False
    if STAGES.index(requested) < STAGES.index(auto):
        return requested, False
    if not force:
        raise SystemExit(
            f"camera is at stage {auto!r}; skipping ahead to {requested!r} needs --force "
            "(the skipped stages' checks are then never run)"
        )
    return requested, True


def resolve_mode(stage: str, mode: str | None) -> str:
    want = STAGE_MODE[stage]
    if mode is not None and mode != want:
        raise SystemExit(f"stage {stage!r} is scored in {want!r} mode, not {mode!r}")
    return want


def advice_for(judgement: dict[str, Any], history: list[dict[str, Any]]) -> list[str]:
    out = []
    if judgement.get("instrument_changed"):
        out.append("评分/探针工具已更新：本轮作为新基线，不与旧工具测出的分数比较。")
    if judgement["verdict"] == "regressed":
        best = next((h for h in history if h["iter"] == judgement["best_iter"]), None)
        rm = judgement.get("regressed_metrics") or {}
        rm_text = (
            f"，单项退步 {', '.join(f'{k}={v:+.3f}' for k, v in sorted(rm.items()))}" if rm else ""
        )
        out.append(
            f"比第 {judgement['best_iter']} 轮（最佳 {judgement['best_overall']:.3f}）退步 "
            f"{-judgement['delta_vs_best']:.3f}{rm_text}：这轮改动不要保留。"
        )
        if best and best.get("git_head"):
            out.append(
                f"对比最佳轮的改动：git diff {best['git_head'][:10]} -- <文件>；"
                "确认后逐个文件 git restore --source <sha> -- <文件> 回退（或用 auto --rollback）"
            )
    if judgement.get("stalled"):
        reason = judgement.get("stall_reason") or "flat_score"
        if reason == "oscillating":
            out.append(
                f"连续 {STALL_WINDOW} 轮分数来回震荡（oscillating）：停下微调，"
                "检查是否两项修法互相打架，或锁定已过关阶段。"
            )
        elif reason == "same_top_fix":
            out.append(
                f"连续 {STALL_WINDOW} 轮卡在同一个首要修复（same_top_fix）："
                "补单视角特写参考（gpt-image）或用 D3 split_of 拆小资产重做。"
            )
        else:
            out.append(
                f"连续 {STALL_WINDOW} 轮分数几乎不动（flat_score）：换策略——看诊断图重排 fix 顺序；"
                "或给停滞元素补一张单视角特写参考（gpt-image，需先列清单给用户确认）；"
                "或检查分数是否被机位偏差锁死（framing 修好前其他分数不可信）"
            )
    return out


# --------------------------------------------------------------------------- outputs


def _load_rgb(path: Path) -> np.ndarray:
    return np.asarray(Image.open(path).convert("RGB"), dtype=np.float32) / 255.0


def diagnostic_sheet(
    ref_path: Path, render_path: Path, card: dict[str, Any], spec: dict[str, Any], out: Path
) -> None:
    """ref | render with element boxes | detail-deficit heatmap, at a common height."""
    h = 512
    ref = Image.open(ref_path).convert("RGB")
    ref = ref.resize((int(ref.width * h / ref.height), h))
    ren = Image.open(render_path).convert("RGB").resize(ref.size)
    w = ref.width

    boxes = ren.copy()
    d = ImageDraw.Draw(boxes)
    spec_regions = {e["id"]: e.get("region") for e in spec.get("elements", [])}
    for el in card.get("elements", []):
        reg = spec_regions.get(el["id"])
        if reg:
            d.rectangle([reg[0] * w, reg[1] * h, reg[2] * w, reg[3] * h], outline=(255, 255, 255))
        bb = el.get("bbox")
        if bb:
            col = STATUS_COLORS.get(el["status"], (200, 200, 200))
            d.rectangle([bb[0] * w, bb[1] * h, bb[2] * w, bb[3] * h], outline=col, width=2)
            d.text((bb[0] * w + 3, bb[1] * h + 2), el["id"], fill=col)

    heat = ren.convert("L").convert("RGB")
    overlay = Image.new("RGBA", heat.size, (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    rows, cols = card["detail"]["grid"]
    for r, row in enumerate(card["detail"]["ratio_cells"]):
        for c, ratio in enumerate(row):
            x0, y0 = c * w / cols, r * h / rows
            x1, y1 = (c + 1) * w / cols, (r + 1) * h / rows
            if ratio < 1.0:
                a = int(170 * (1.0 - max(0.0, ratio)))
                od.rectangle([x0, y0, x1, y1], fill=(230, 40, 40, a))
            od.text((x0 + 3, y0 + 2), f"{ratio:.2f}", fill=(255, 255, 255, 255))
    heat = Image.alpha_composite(heat.convert("RGBA"), overlay).convert("RGB")

    sheet = Image.new("RGB", (w * 3 + 16, h + 28), (24, 26, 30))
    sd = ImageDraw.Draw(sheet)
    for i, (img, label) in enumerate(
        ((ref, "reference"), (boxes, "render + elements"), (heat, "detail ratio (red = flat)"))
    ):
        sheet.paste(img, (i * (w + 8), 28))
        sd.text((i * (w + 8) + 6, 8), label, fill=(230, 230, 230))
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out)


def element_crop_sheet(
    ref_path: Path, render_path: Path, card: dict[str, Any], out: Path, *, limit: int = 8
) -> Path | None:
    """Per compared element: reference crop | render crop, failing elements first."""
    rows = sorted(card.get("element_match") or [], key=lambda r: (not r["failing"], r["id"]))
    rows = rows[:limit]
    if not rows:
        return None
    ref, ren = Image.open(ref_path).convert("RGB"), Image.open(render_path).convert("RGB")
    ren = ren.resize(ref.size)
    cell, pad, head = 256, 8, 22
    thumbs = []
    for r in rows:
        pair = []
        for img, box in ((ref, r["ref_box"]), (ren, r["render_box"])):
            w, h = img.size
            crop = img.crop((int(box[0] * w), int(box[1] * h), int(box[2] * w), int(box[3] * h)))
            crop.thumbnail((cell, cell))
            pair.append(crop)
        thumbs.append(pair)
    heights = [max(t.height for t in pair) + head + pad for pair in thumbs]
    sheet = Image.new("RGB", (2 * cell + 3 * pad, sum(heights)), (24, 26, 30))
    d = ImageDraw.Draw(sheet)
    y = 0
    for r, pair, rh in zip(rows, thumbs, heights, strict=True):
        col = (230, 80, 70) if r["failing"] else (90, 200, 110)
        metrics = " ".join(f"{k}={v:.2f}" for k, v in r["metrics"].items())
        d.text((pad, y + 4), f"{r['id']} [{r['priority']}] {metrics}", fill=col)
        for j, crop in enumerate(pair):
            sheet.paste(crop, (pad + j * (cell + pad), y + head))
        y += rh
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out)
    return out


def _fix_struct_line(f: dict[str, Any]) -> str:
    tgt = f.get("fix_target") or {}
    bits = [f"{tgt.get('type', '?')}:{','.join(tgt.get('ids', []))}", str(f.get("param", ""))]
    bits.append(str(f.get("direction", "")))
    if f.get("amount") is not None:
        bits.append(f"amount={json.dumps(f['amount'], ensure_ascii=False)}")
    if f.get("auto"):
        bits.append(f"auto={f['auto']}")
    line = "   ↳ " + " · ".join(b for b in bits if b)
    if f.get("handoff"):
        line += f"  \n   ↳ verify alone: `{f['handoff']}`"
    return line


def report_markdown(
    cam_id: str, entry: dict[str, Any], card: dict[str, Any], advice: list[str]
) -> str:
    stage = f"{entry['stage']} · " if entry.get("stage") else ""
    lines = [f"# {cam_id} — iteration {entry['iter']} ({stage}{card['mode']})", ""]
    lines.append(f"- overall **{card['overall']:.3f}** · passed: **{card['passed']}**")
    if entry.get("advance_to"):
        lines.append(f"- stage passed → next run is **{entry['advance_to']}**")
    if entry.get("stage_forced"):
        lines.append("- stage was forced (earlier stages skipped)")
    j = entry["judgement"]
    if entry.get("locks_active"):
        lock_note = " (unlocked)" if entry.get("unlocked") else ""
        lines.append(f"- active locks: {', '.join(entry['locks_active'])}{lock_note}")
    if j["verdict"] != "baseline":
        rm = j.get("regressed_metrics") or {}
        rm_note = f", regressed metrics={rm}" if rm else ""
        stall_note = f", stalled={j.get('stall_reason')}" if j.get("stalled") else ""
        lines.append(
            f"- verdict: **{j['verdict']}** "
            f"(Δ vs best #{j['best_iter']}: {j['delta_vs_best']:+.3f}{rm_note}{stall_note})"
        )
    if entry.get("note"):
        lines.append(f"- change note: {entry['note']}")
    lines += ["", "| score | value | threshold |", "|---|---|---|"]
    for k, v in card["scores"].items():
        thr = card["acceptance"].get(k)
        lines.append(f"| {k} | {'—' if v is None else f'{v:.3f}'} | {'' if thr is None else thr} |")
    if card.get("p2_ok_rate") is not None:
        p2_min = card["acceptance"].get("p2_ok_rate", "")
        lines.append(f"| P2 ok rate | {card['p2_ok_rate']:.3f} | {p2_min} |")
    if card["failures"]:
        lines += ["", "## Failures", *[f"- {f}" for f in card["failures"]]]
    if advice:
        lines += ["", "## Loop advice", *[f"- {a}" for a in advice]]
    lines += ["", "## Fix list (do these in order)"]
    for f in card["fixes"][:15]:
        lines.append(
            f"{f['rank']}. **[{f['priority']}] {f['kind']}** → `{', '.join(f['target'])}` — "
            f"{f['evidence']}  \n   {f['action']}"
        )
        if f.get("fix_target"):
            lines.append(_fix_struct_line(f))
        for item in f.get("craft", []):
            lines.append(f"   - [ ] {item}")
    if card.get("craft_targets"):
        lines += [
            "",
            "## Geometry and material checks",
            "",
            "For generated parts edit the environment, then run `kit-expand --write`.",
        ]
        for aid, target in card["craft_targets"].items():
            screen = target["screen"]
            lines.append(f"- `{aid}` → `{target['owner']}`")
            if screen.get("nearest_camera"):
                lines.append(
                    f"  - {screen['nearest_camera']} / {screen['nearest_placement']} · "
                    f"{screen['texel_px_per_m']} px/m · model relief from "
                    f"{1000 * screen['relief_geometry_min_m']:.1f} mm"
                )
            for slot, rec in target["materials"].items():
                if rec["requirement"]:
                    method = {True: "geometry", False: "normal map sufficient", None: "check"}[
                        rec["model_relief"]
                    ]
                    lines.append(f"  - {slot} ({method}) — {rec['requirement']}")
    lines += ["", "## Elements", "| id | prio | status | visible | iou |", "|---|---|---|---|---|"]
    for e in card["elements"]:
        lines.append(
            f"| {e['id']} | {e['priority']} | {e['status']} | {e.get('visible_fraction', '')} "
            f"| {e.get('region_iou', '')} |"
        )
    if card.get("element_match"):
        lines += [
            "",
            f"## Element crops (score {card.get('element_match_score')}, see element_crops.png)",
            "| id | prio | edges | orient | detail | color | failing |",
            "|---|---|---|---|---|---|---|",
        ]
        for r in card["element_match"]:
            m = r["metrics"]
            lines.append(
                f"| {r['id']} | {r['priority']} | {m['edges']} | {m['orient']} | {m['detail']} "
                f"| {m.get('color', '')} | {', '.join(r['failing'])} |"
            )
    return "\n".join(lines) + "\n"


# --------------------------------------------------------------------------- commands


def check_kit_geometry(card, manifest, scene_dir, spec, probe, stage):
    """A matching RGB crop cannot substitute for actual construction at Gate 3."""
    if stage not in ("tertiary", "material", "light") or not manifest.get("environments"):
        return
    from tools.replicate_stages import kit_detail_findings

    visible = (probe or {}).get("assets")
    priorities = {}
    for element in spec.get("elements", []):
        priority = element.get("priority", "P1")
        if priority == "P2":
            continue
        for aid in element.get("assets", []):
            if visible and not visible.get(aid, {}).get("visible_fraction"):
                continue
            priorities[aid] = min(priority, priorities.get(aid, "P1"))
    findings = kit_detail_findings(manifest, scene_dir, priorities)
    if not findings:
        return
    card["passed"] = False
    fixes = []
    for aid in sorted(findings, key=lambda a: priorities[a]):
        issues = findings[aid]
        card["failures"].extend(issues)
        fixes.append(
            {
                "priority": priorities[aid],
                "kind": "kit_detail",
                "target": [aid],
                "fix_target": {"type": "asset", "ids": [aid]},
                "param": "environments[].params",
                "direction": issues[0],
                "evidence": " / ".join(issues),
                "action": "Revise the kit part and re-expand the environment",
                "handoff": f"uv run python -m tools.asset_loop run <manifest> --asset {aid}",
            }
        )
    card["fixes"][:0] = fixes
    for rank, fix in enumerate(card["fixes"], 1):
        fix["rank"] = rank


def check_sun_regions(card, spec, probe, stage, camera=None):
    """The selected sunlight pattern must be measured before a light-stage pass."""
    if stage != "light":
        return
    render = (probe or {}).get("render") or {}
    chosen = (render.get("sun_reach") or {}).get("chosen") or {}
    targets = spec.get("lighting_targets") or {}
    failures = []
    if render.get("lighting") == "fallback_sun":
        failures.append("lighting rig failed; inspect the probe error before adjusting exposure")
    regions = targets.get("sun_regions") or {}
    if regions and camera and "rotation_deg" in chosen and "elevation_deg" in chosen:
        from blender_lib.lighting_plan import evaluate_shot

        if "location_m" in camera and "target_m" in camera:
            checked = evaluate_shot(
                {**camera, "sun_rotation_override_deg": chosen["rotation_deg"]},
                rotation_deg=chosen["rotation_deg"],
                elevation_deg=chosen["elevation_deg"],
            )
            failures.extend(checked["issues"])
    if regions and (chosen.get("lit_share") or 0) < targets.get("min_sun_lit_share", 0):
        failures.append("direct sunlight below the shot minimum")
    for name, target in regions.items():
        measured = (chosen.get("regions") or {}).get(name) or {}
        lo, hi = target["lit_range"]
        share = measured.get("lit_share")
        if measured.get("region") != target["region"]:
            failures.append(f"{name}: sunlight probe missing or stale for this region")
        elif share is None or measured.get("samples", 0) < 4:
            failures.append(f"{name}: insufficient sunlight samples; check the frame region")
        elif not lo <= share <= hi:
            failures.append(f"{name}: direct light {share:.1%} outside {lo:.1%}..{hi:.1%}")
    if failures:
        card["passed"] = False
        card["failures"].extend(failures)
        card["fixes"].insert(
            0,
            {
                "priority": "P0",
                "kind": "sun_regions",
                "target": ["lighting"],
                "evidence": ", ".join(failures),
                "action": "Inspect sun direction and occluders",
                "direction": "Check the blockers and signed sun direction in the named regions",
                "param": "lighting_targets",
                "fix_target": {"type": "light", "ids": ["lighting"]},
            },
        )
        for rank, fix in enumerate(card["fixes"], 1):
            fix["rank"] = rank


def craft_targets(manifest, scene_dir, card):
    """Route geometry fixes to the owning kit and quantify the finest required detail."""
    from blender_lib.detail_metrics import resolve_detail_budget
    from blender_lib.lookdev_plan import slot_families
    from blender_lib.material_standards import geometry_group
    from blender_lib.screen_budget import asset_placements, asset_screen_budget

    ids = {
        aid
        for f in card["fixes"]
        if f.get("fix_target", {}).get("type") == "asset"
        for aid in f["target"]
    }
    if not ids:
        return {}
    families = slot_families(manifest, scene_dir)
    placements = asset_placements(manifest)
    rows = {}
    for asset in manifest.get("assets", []):
        aid = asset["id"]
        if aid not in ids:
            continue
        generated = asset.get("generated_by") or {}
        screen = asset_screen_budget(asset, manifest, placements=placements)
        budget = resolve_detail_budget(asset, manifest, family_map=families)
        rules = budget["material_rules"]
        materials = {}
        for slot in asset.get("material_slots", []):
            group = geometry_group(slot, families)
            rule = rules.get(group, {})
            relief = rule.get("relief_m")
            threshold = budget.get("relief_geometry_min_m")
            materials[slot] = {
                "group": group,
                "requirement": rule.get("requirement"),
                "relief_m": relief,
                "model_relief": relief >= threshold if relief and threshold is not None else None,
            }
        rows[aid] = {
            "tier": budget["tier"],
            "owner": (
                f"environments[{generated['environment']}].params ({generated['piece']})"
                if generated
                else f"assets/{aid}/build.py"
            ),
            "screen": screen,
            "materials": materials,
        }
    return rows


def score_and_record(
    manifest_path: Path,
    cam_id: str,
    render: Path,
    *,
    mode: str | None = None,
    stage: str | None = None,
    force: bool = False,
    probe_path: Path | None = None,
    note: str = "",
    iter_dir: Path | None = None,
    record: bool = True,
    unlock: bool = False,
) -> dict[str, Any]:
    """Score ``render`` at ``stage`` (default: the camera's current stage) and log it."""
    manifest = load_manifest(manifest_path)
    scene_dir = manifest_path.parent
    cam = camera_cfg(manifest, cam_id)
    spec = cam.get("shot_spec") or {}
    ref_rel = cam.get("reference_image")
    if not ref_rel:
        raise SystemExit(f"{cam_id} has no reference_image")
    ref_path = scene_dir / ref_rel
    probe = json.loads(probe_path.read_text(encoding="utf-8")) if probe_path else None
    asset_ids = {a["id"] for a in manifest.get("assets", [])}
    lpath = ledger_path(scene_dir, cam_id)
    history = read_ledger(lpath)
    if (
        not record
        and stage is None
        and mode is not None
        and (STAGE_MODE[current_stage(history)] != mode)
    ):
        # One-off check (e.g. comparing two renders): score at the mode's final lines.
        forced = False
    else:
        stage, forced = resolve_stage(history, stage, force=force)
        mode = resolve_mode(stage, mode)

    card = score_shot(
        _load_rgb(ref_path),
        _load_rgb(render),
        spec_with_shapes(spec, manifest),
        mode=mode,
        probe=probe,
        manifest_asset_ids=asset_ids,
        stage=stage,
        camera_check=camera_check(cam),
    )
    check_kit_geometry(card, manifest, scene_dir, spec, probe, stage)
    check_sun_regions(card, spec, probe, stage, cam)
    card["craft_targets"] = craft_targets(manifest, scene_dir, card)
    for fix in card["fixes"]:
        if (fix.get("fix_target") or {}).get("type") != "asset":
            continue
        owners = list(
            dict.fromkeys(
                card["craft_targets"][aid]["owner"]
                for aid in fix["target"]
                if aid in card["craft_targets"]
            )
        )
        if any(owner.startswith("environments[") for owner in owners):
            fix["param"] = ", ".join(owners)
            fix["direction"] = (
                fix.get("direction", "") + " · edit kit parameters and run kit-expand --write"
            )
    undressed = preview_problem(probe, mode)
    if undressed:
        card["failures"].append(undressed)
        card["passed"] = False
    locks_active = locked_stages(history, stage)
    lock_violations = check_stage_locks(manifest, cam_id, history, card, stage, unlock=unlock)
    if lock_violations:
        for v in lock_violations:
            if v["message"] not in card["failures"]:
                card["failures"].append(v["message"])
        card["passed"] = False

    if iter_dir is not None:
        n = int(iter_dir.name[5:]) if iter_dir.name[5:].isdigit() else 0
    elif record:
        n, iter_dir = reserve_iteration(scene_dir, cam_id)
    else:
        n, iter_dir = 0, scene_dir / "qa" / "replication" / cam_id / "scratch"
    iter_dir.mkdir(parents=True, exist_ok=True)
    if render.resolve() != (iter_dir / "render.png").resolve():
        shutil.copyfile(render, iter_dir / "render.png")
    if probe_path and probe_path.resolve() != (iter_dir / "probe.json").resolve():
        shutil.copyfile(probe_path, iter_dir / "probe.json")

    entry: dict[str, Any] = {
        "iter": n,
        "time": _dt.datetime.now().isoformat(timespec="seconds"),
        "mode": mode,
        "stage": stage,
        "instrument": instrument_version(),
        "gate_version": GATE_VERSION,
        "overall": card["overall"],
        "scores": card["scores"],
        "passed": card["passed"],
        "failures": card["failures"],
        "top_fixes": [
            {
                "kind": f["kind"],
                "target": f["target"],
                "priority": f["priority"],
                **{k: f[k] for k in ("param", "direction", "auto") if f.get(k)},
            }
            for f in card["fixes"][:6]
        ],
        "element_match": card.get("element_match_score"),
        "camera_snapshot": camera_snapshot(cam),
        "locks_active": locks_active,
        "note": note,
        "git_head": _git("rev-parse", "HEAD"),
        "changed_files": _changed_files(),
        "render": portable_path(iter_dir / "render.png"),
        "artifacts": iter_dir.relative_to(scene_dir).as_posix()
        if iter_dir.is_relative_to(scene_dir)
        else portable_path(iter_dir),
    }
    if unlock:
        entry["unlocked"] = True
    if lock_violations:
        entry["lock_violations"] = lock_violations
    if forced:
        entry["stage_forced"] = True
    entry["judgement"] = judge_iteration(history, entry)
    if card["passed"] and stage is not None and not forced:
        nxt = next_stage(stage)
        if nxt is None:
            entry["status"] = "ready_for_human_review"
        else:
            entry["advance_to"] = nxt
    advice = advice_for(entry["judgement"], history)

    (iter_dir / "scorecard.json").write_text(
        json.dumps(card, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    (iter_dir / "report.md").write_text(
        report_markdown(cam_id, entry, card, advice), encoding="utf-8"
    )
    diagnostic_sheet(ref_path, render, card, spec, iter_dir / "diagnostic.png")
    element_crop_sheet(ref_path, render, card, iter_dir / "element_crops.png")
    (iter_dir / "fixes.json").write_text(
        json.dumps(card["fixes"], indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    if record:
        lpath.parent.mkdir(parents=True, exist_ok=True)
        with lpath.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
    return {"entry": entry, "card": card, "advice": advice, "iter_dir": iter_dir}


def find_blender(explicit: str | None) -> str:
    for cand in (explicit, os.environ.get("BLENDER_BIN"), *DEFAULT_BLENDER_CANDIDATES):
        if not cand:
            continue
        if Path(cand).is_file() or shutil.which(cand):
            return cand
    raise SystemExit("Blender not found: pass --blender or set BLENDER_BIN")


def run_probe(
    blender: str,
    manifest_path: Path,
    cam_id: str,
    out_dir: Path,
    *,
    blend: Path | None,
    render_mode: str,
    res: int,
    timeout: int,
    rebuild_stale: bool = True,
) -> tuple[Path, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    probe = out_dir / "probe.json"
    render = out_dir / "render.png"
    cmd = [blender, "-b"]
    if blend is not None:
        cmd.append(str(blend))
    else:
        cmd.append("--factory-startup")
    cmd += [
        "--python-exit-code",
        "1",
        "--python",
        str(ROOT / "tools" / "blender_shot_probe.py"),
        "--",
        "--manifest",
        str(manifest_path),
        "--camera",
        cam_id,
        "--out",
        str(probe),
        "--render",
        str(render),
        "--mode",
        render_mode,
        "--res",
        str(res),
    ]
    if blend is None:
        cmd.append("--assemble")
        if rebuild_stale:
            cmd.append("--rebuild-stale")
    log = out_dir / "blender.log"
    with log.open("w", encoding="utf-8") as fh:
        proc = subprocess.run(
            cmd, stdout=fh, stderr=subprocess.STDOUT, timeout=timeout, check=False
        )
    if proc.returncode != 0 or not probe.is_file() or not render.is_file():
        tail = log.read_text(encoding="utf-8", errors="replace").splitlines()[-25:]
        raise SystemExit(
            f"Blender probe failed (exit {proc.returncode}); see {log}\n" + "\n".join(tail)
        )
    return probe, render


def _print_result(cam_id: str, res: dict[str, Any]) -> None:
    card, entry = res["card"], res["entry"]
    scores = " ".join(f"{k}={v:.3f}" for k, v in card["scores"].items() if v is not None)
    print(
        f"[{cam_id}] iter {entry['iter']} {entry.get('stage')}/{card['mode']} "
        f"overall={card['overall']:.3f} {scores}"
    )
    j = entry["judgement"]
    rm = j.get("regressed_metrics") or {}
    rm_s = f" metrics={rm}" if rm else ""
    st_s = f" stall={j.get('stall_reason')}" if j.get("stalled") else ""
    print(f"  verdict: {j['verdict']}{rm_s}{st_s}  passed={card['passed']}")
    if entry.get("locks_active"):
        tag = " (unlocked)" if entry.get("unlocked") else ""
        print(f"  locks: {', '.join(entry['locks_active'])}{tag}")
    if entry.get("advance_to"):
        print(f"  stage passed -> next run: {entry['advance_to']}")
    elif entry.get("status") == "ready_for_human_review":
        print("  all stages passed -> ready for human review (replicate review ...)")
    for f in card["failures"]:
        print(f"  ✗ {f}")
    for a in res["advice"]:
        print(f"  ! {a}")
    for f in card["fixes"][:8]:
        print(f"  {f['rank']:>2}. [{f['priority']}] {f['kind']:<24} {', '.join(f['target'])}")
    print(f"  report: {res['iter_dir'] / 'report.md'}")
    print(f"  sheet:  {res['iter_dir'] / 'diagnostic.png'}")


def cmd_spec_check(args: argparse.Namespace) -> int:
    manifest = load_manifest(args.manifest)
    findings = check_shot_specs(manifest, args.manifest.parent)
    cams = spec_cameras(manifest)
    print(f"{len(cams)} camera(s) with shot_spec: {[c['id'] for c in cams]}")
    for f in findings:
        print(f"  [{f['level']}] {f['camera']} {f['code']}: {f['message']}")
    errors = [f for f in findings if f["level"] == "error"]
    gaps = [f for f in findings if f["code"] == "DESIGN_GAP"]
    print(f"errors={len(errors)} design_gaps={len(gaps)} warnings={len(findings) - len(errors)}")
    return 1 if errors or (args.strict and findings) else 0


def _write_manifest(path: Path, manifest: dict[str, Any]) -> None:
    path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def cmd_target_jobs(args: argparse.Namespace) -> int:
    """Draft refs/target_jobs.json (clay + style edit jobs, N variants each) and summarise it."""
    from tools import ref_targets as rt

    manifest = load_manifest(args.manifest)
    scene_dir = args.manifest.parent
    out = scene_dir / "refs" / rt.JOBS_NAME
    existing = json.loads(out.read_text(encoding="utf-8")) if out.is_file() else None
    res = rt.draft_target_jobs(
        manifest,
        scene_dir,
        cameras=args.camera or None,
        new_version=args.new_version,
        variants=args.variants,
        existing=existing,
    )
    print(f"{manifest.get('scene_id', scene_dir.name)}: target jobs")
    for line in rt.summarize(res["cameras"]):
        print(line)
    if not args.write:
        print(f"  (dry run: --write to save {portable_path(out)})")
        return 0
    out.write_text(json.dumps(res["doc"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"  written {portable_path(out)} ({len(res['doc']['jobs'])} job(s))")
    return 0


def cmd_candidates(args: argparse.Namespace) -> int:
    """Prescreen the candidates of one camera's target and write the contact sheet."""
    from tools import ref_targets as rt

    manifest = load_manifest(args.manifest)
    scene_dir = args.manifest.parent
    cam = camera_cfg(manifest, args.camera)
    version = args.version or rt.latest_candidate_version(scene_dir, args.camera) or 1
    res = rt.prescreen_candidates(scene_dir, cam, manifest, version=version, keep=args.keep)
    print(f"{args.camera} t{version}: {len(res['candidates'])} candidate(s), kept {res['kept']}")
    for r in sorted(res["candidates"], key=lambda r: r.get("rank", 99)):
        tag = (
            f"#{r['rank']}"
            if "rank" in r
            else ("reject " + ",".join(r["flags"]) if r["flags"] else "drop")
        )
        print(
            f"  v{r['variant']:<3} {tag:<16} struct={r['structure']:.3f} "
            f"weak={r['weak_cells']:.2f} tone_issues={len(r['tone_issues'])}"
        )
    print(f"  sheet: {res['sheet']}")
    return 0 if res["kept"] else 1


def cmd_pick_ref(args: argparse.Namespace) -> int:
    """Make the chosen candidate the camera's reference_image (old ref -> style_reference_image)."""
    from tools import ref_targets as rt

    manifest = load_manifest(args.manifest)
    scene_dir = args.manifest.parent
    camera_cfg(manifest, args.camera)  # fail early on an unknown camera
    version = args.version or rt.latest_candidate_version(scene_dir, args.camera)
    if version is None:
        print(f"  not picked: no candidates for {args.camera} in refs/targets/")
        return 1
    pre_file = scene_dir / rt.REVIEW_DIR / f"{args.camera}__t{version}_prescreen.json"
    pre = json.loads(pre_file.read_text(encoding="utf-8")) if pre_file.is_file() else None
    try:
        res = rt.pick_reference(
            manifest,
            scene_dir,
            args.camera,
            variant=args.variant,
            version=version,
            force=args.force,
            prescreen=pre,
        )
    except (FileExistsError, FileNotFoundError) as exc:
        print(f"  not picked: {exc}")
        return 1
    _write_manifest(args.manifest, manifest)
    print(f"{args.camera}: reference_image -> {res['target']} (v{args.variant}, t{version})")
    for n in res["notes"]:
        print(f"  - {n}")
    return 0


def cmd_score(args: argparse.Namespace) -> int:
    res = score_and_record(
        args.manifest,
        args.camera,
        args.render,
        mode=args.mode,
        stage=args.stage,
        force=args.force,
        probe_path=args.probe,
        note=args.note,
        record=not args.no_record,
        unlock=getattr(args, "unlock", False),
    )
    _print_result(args.camera, res)
    return 0 if res["card"]["passed"] else 3


def _print_preflight(res: dict[str, Any]) -> None:
    print(
        f"[{res['camera']}] preflight {res['stage']}: errors={res['errors']} "
        f"warnings={res['warnings']}"
    )
    for f in res["findings"]:
        print(f"  [{f['level']}] ({f['gate']}) {f['code']}: {f['message']}")


def cmd_preflight(args: argparse.Namespace) -> int:
    manifest = load_manifest(args.manifest)
    scene_dir = args.manifest.parent
    camera_cfg(manifest, args.camera)
    stage = args.stage or current_stage(read_ledger(ledger_path(scene_dir, args.camera)))
    res = preflight(manifest, scene_dir, args.camera, stage)
    _print_preflight(res)
    return 0 if res["passed"] else 1


def draft_path(scene_dir: Path, cam_id: str) -> Path:
    return scene_dir / "replication" / f"{cam_id}.shot_spec.draft.json"


def cmd_init(args: argparse.Namespace) -> int:
    """Write a draft (never over an existing one unless --regen); --write applies the draft.

    The draft is meant to be edited by hand, so ``--write`` reads the file on disk and only
    generates one first when none exists yet.
    """
    manifest = load_manifest(args.manifest)
    scene_dir = args.manifest.parent
    cam = camera_cfg(manifest, args.camera)
    out = draft_path(scene_dir, args.camera)
    if out.is_file() and not args.regen:
        print(f"{args.camera}: using existing draft {portable_path(out)} (--regen to redo)")
    else:
        draft = draft_shot_spec(
            manifest, args.camera, min_share=args.min_share, max_elements=args.max_elements
        )
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(draft, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        els = draft["shot_spec"]["elements"]
        counts = {p: sum(1 for e in els if e["priority"] == p) for p in ("P0", "P1", "P2")}
        print(f"{args.camera}: {len(els)} element(s) {counts} -> {portable_path(out)}")
        for n in draft["notes"]:
            print(f"  - {n}")
    if not args.write:
        return 0
    if cam.get("shot_spec") and not args.force:
        print("  not written: camera already has a shot_spec (use --force to replace it)")
        return 1
    cam["shot_spec"] = json.loads(out.read_text(encoding="utf-8"))["shot_spec"]
    args.manifest.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"  shot_spec written to {args.manifest.name} (from {out.name})")
    return 0


def run_iteration(
    manifest_path: Path,
    cam_id: str,
    *,
    stage: str | None = None,
    force: bool = False,
    mode: str | None = None,
    blend: Path | None = None,
    skip_preflight: bool = False,
    blender: str | None = None,
    res: int = 768,
    timeout: int = 1800,
    note: str = "",
    rebuild: bool = True,
    unlock: bool = False,
    reuse: Path | None = None,
) -> dict[str, Any] | None:
    """One loop round: preflight -> Blender probe + render -> score -> ledger. ``None`` when
    preflight fails. Clay stages render clay; lookdev stages render ``blend`` as-is, or an
    EEVEE *preview* of the assembled scene with its real materials when no ``blend`` is given."""
    manifest_path = manifest_path.resolve()
    scene_dir = manifest_path.parent
    history = read_ledger(ledger_path(scene_dir, cam_id))
    stage, _ = resolve_stage(history, stage, force=force)
    mode = resolve_mode(stage, mode)
    if mode == "clay" and blend:
        raise SystemExit(f"stage {stage!r} scores a clay render: drop --blend")
    if not skip_preflight:
        pf = preflight(load_manifest(manifest_path), scene_dir, cam_id, stage)
        _print_preflight(pf)
        if not pf["passed"]:
            print("  preflight failed: fix the errors above (or --skip-preflight) before Blender")
            return None
    if reuse is not None:
        # Same camera and render mode, consecutive gates of one uninterrupted auto call.
        # Each stage still has its own preflight, score, locks, artifacts and ledger entry.
        return score_and_record(
            manifest_path,
            cam_id,
            reuse / "render.png",
            mode=mode,
            stage=stage,
            probe_path=reuse / "probe.json",
            note=f"{note} (reused {reuse.name})",
            unlock=unlock,
        )
    exe = find_blender(blender)
    _, iter_dir = reserve_iteration(scene_dir, cam_id)
    render_mode = "asis" if blend else ("clay" if mode == "clay" else "preview")
    print(f"[{cam_id}] EEVEE {render_mode} render ({stage}) in Blender ...", flush=True)
    probe, render = run_probe(
        exe,
        manifest_path,
        cam_id,
        iter_dir,
        blend=blend,
        render_mode=render_mode,
        res=res,
        timeout=timeout,
        rebuild_stale=rebuild,
    )
    return score_and_record(
        manifest_path,
        cam_id,
        render,
        mode=mode,
        stage=stage,
        force=force,
        probe_path=probe,
        note=note,
        iter_dir=iter_dir,
        unlock=unlock,
    )


def cmd_run(args: argparse.Namespace) -> int:
    res = run_iteration(
        args.manifest,
        args.camera,
        stage=args.stage,
        force=args.force,
        mode=args.mode,
        blend=args.blend,
        skip_preflight=args.skip_preflight,
        blender=args.blender,
        res=args.res,
        timeout=args.timeout,
        note=args.note,
        rebuild=not args.no_rebuild,
        unlock=getattr(args, "unlock", False),
    )
    if res is None:
        return 1
    _print_result(args.camera, res)
    return 0 if res["card"]["passed"] else 3


# --------------------------------------------------------------------------- auto driver (D6)

AUTO_EXIT = {
    "ready": 0,
    "preflight": 1,
    "max_iter": 3,
    "needs_edits": 4,
    "stalled": 5,
    "regressed": 6,
}


def solve_camera_fix(manifest_path: Path, cam_id: str) -> dict[str, Any] | None:
    """Apply a ``framing`` fix: re-solve the camera from ``shot_spec.camera_match`` and write it
    to the manifest when the fit is good (rms <= MATCH_WARN_RMS_PX, nothing behind the camera).
    Returns what changed, or ``None`` when there is nothing (good) to apply."""
    manifest = load_manifest(manifest_path)
    cam = camera_cfg(manifest, cam_id)
    pts = (cam.get("shot_spec") or {}).get("camera_match", {}).get("points") or []
    if len(pts) < MIN_MATCH_POINTS:
        return None
    result = solve_camera(cam)
    if result.behind_camera or result.rms_px > MATCH_WARN_RMS_PX:
        print(f"  camera solve rejected: rms={result.rms_px:.1f}px behind={result.behind_camera}")
        return None
    fields = apply_to_config(cam, result)
    changed = {k: v for k, v in fields.items() if cam.get(k) != v}
    if not changed:
        return None
    cam.update(fields)
    _write_manifest(manifest_path, manifest)
    return {"rms_px": round(result.rms_px, 2), "fields": sorted(changed)}


def auto_actions(card: dict[str, Any]) -> list[str]:
    """The solver kinds a driver can apply for this card's fixes (``camera`` only for now:
    lighting is re-solved inside every probe render, so a lighting fix that survives a render
    needs ``lookdev.json`` / ``lighting_targets`` edits)."""
    return sorted({f["auto"] for f in card["fixes"] if f.get("auto") == "camera"})


def edit_sheet(card: dict[str, Any], unsolved: frozenset[str] = frozenset()) -> list[str]:
    """Fixes a person must make, grouped per target, each with its standalone check.
    ``unsolved``: auto kinds whose solver did not apply (e.g. a rejected camera solve) -
    those fixes are listed too, since nobody else will make them."""
    groups: dict[str, list[dict[str, Any]]] = {}
    for f in card["fixes"]:
        if f.get("auto") == "camera" and "camera" not in unsolved:
            continue
        tgt = f.get("fix_target") or {}
        key = f"{tgt.get('type', '?')}:{','.join(tgt.get('ids', [])) or '-'}"
        groups.setdefault(key, []).append(f)
    lines = []
    for key, fs in groups.items():
        lines.append(f"  - {key}")
        for f in fs[:4]:
            amt = f" ({json.dumps(f['amount'], ensure_ascii=False)})" if f.get("amount") else ""
            lines.append(f"      [{f['priority']}] {f['kind']}: {f.get('direction', '')}{amt}")
        hand = next((f["handoff"] for f in fs if f.get("handoff")), None)
        if hand:
            lines.append(f"      verify alone: {hand}")
    return lines


def rollback_files(scene_dir: Path, best: dict[str, Any]) -> tuple[list[str], str | None]:
    """Scene files that differ from the best iteration's commit, and why a rollback is not
    safe (``None`` when it is): only when the best round was measured on a clean commit can
    ``git restore --source <sha>`` reproduce it exactly."""
    sha = best.get("git_head")
    if not sha:
        return [], "the best iteration has no git_head"
    scene_rel = portable_path(scene_dir)
    dirty = [f for f in best.get("changed_files", []) if f.startswith(scene_rel)]
    files = [
        f
        for f in _git("diff", "--name-only", sha, "--", scene_rel).splitlines()
        if f and "/qa/" not in f and "/replication/" not in f and "/asset_loop/" not in f
    ]
    if dirty:
        return files, f"iteration {best['iter']} had uncommitted scene edits ({dirty[:3]})"
    return files, None


def build_rollback_plan(scene_dir: Path, best: dict[str, Any]) -> dict[str, Any]:
    """Structured rollback plan based on ``rollback_files(scene_dir, best)``.

    Safe to run ``restore_cmd`` only when ``best`` was measured on a clean commit and at least
    one tracked scene file changed since then.
    """
    files, unsafe = rollback_files(scene_dir, best)
    sha = best.get("git_head")
    safe = unsafe is None and bool(files) and bool(sha)
    reason = unsafe
    if reason is None and not files:
        reason = "no scene files changed since the best iteration"
    return {
        "safe": safe,
        "files": files,
        "reason": reason,
        "target_iter": best.get("iter"),
        "target_git_head": sha,
        "restore_cmd": ["git", "restore", "--source", sha, "--", *files] if safe else None,
    }


def cmd_auto(args: argparse.Namespace) -> int:
    """Drive the loop: render -> score -> apply auto fixes -> repeat; stop when a person must
    edit geometry (prints the edit sheet), on a stall, on a regression, or when ready."""
    manifest_path = args.manifest.resolve()
    scene_dir = manifest_path.parent
    unlock = bool(getattr(args, "unlock", False))
    solved_camera = False
    reuse = None
    for i in range(1, args.max_iter + 1):
        note = f"auto {i}/{args.max_iter}" + (f": {args.note}" if args.note and i == 1 else "")
        res = run_iteration(
            manifest_path,
            args.camera,
            stage=args.stage if i == 1 else None,
            force=args.force and i == 1,
            blend=args.blend,
            blender=args.blender,
            res=args.res,
            timeout=args.timeout,
            note=note,
            unlock=unlock,
            reuse=reuse,
        )
        reuse = None
        if res is None:
            return AUTO_EXIT["preflight"]
        _print_result(args.camera, res)
        entry, card = res["entry"], res["card"]
        if entry.get("stage_forced"):
            print("[auto] diagnostic only; resume at the last unforced gate")
            return AUTO_EXIT["needs_edits"]
        if entry.get("status") == "ready_for_human_review":
            print("[auto] every stage passed: hand the shot to the user for final review")
            return AUTO_EXIT["ready"]
        if card["passed"]:
            nxt = entry.get("advance_to")
            if nxt and STAGE_MODE[nxt] == "lookdev" and args.stop_before_lookdev:
                print(f"[auto] clay stages done; next stage {nxt!r} needs materials/lighting")
                return AUTO_EXIT["ready"]
            if nxt and STAGE_MODE[nxt] == entry.get("mode"):
                reuse = res["iter_dir"]
            print(f"[auto] stage passed -> {nxt}")
            continue
        verdict = entry["judgement"]
        if verdict["verdict"] == "regressed":
            history = read_ledger(ledger_path(scene_dir, args.camera))
            best = next(h for h in history if h["iter"] == verdict["best_iter"])
            plan = build_rollback_plan(scene_dir, best)
            files = plan["files"]
            rm = verdict.get("regressed_metrics") or {}
            rm_note = f" · metrics={rm}" if rm else ""
            delta_s = f"{verdict['delta_vs_best']:+.3f}"
            print(f"[auto] REGRESSED vs iter {best['iter']} ({delta_s}{rm_note})")
            patch = res["iter_dir"] / "regressed.patch"
            if files:
                patch.write_text(
                    _git("diff", best["git_head"], "--", *files) + "\n", encoding="utf-8"
                )
                print(f"  changed since then: {files}  (diff saved to {patch})")
            if args.rollback and plan["safe"] and plan["restore_cmd"]:
                subprocess.run(plan["restore_cmd"], cwd=ROOT, check=True)
                print(f"  restored {len(files)} file(s) from {best['git_head'][:10]}")
            elif files:
                why = plan["reason"] or "pass --rollback to restore them"
                print(f"  not restored: {why}")
            return AUTO_EXIT["regressed"]
        if verdict.get("stalled"):
            reason = verdict.get("stall_reason") or "flat_score"
            stuck = [f"{f['kind']}:{','.join(f['target'])}" for f in card["fixes"][:5]]
            print(f"[auto] STALLED ({reason}) for {STALL_WINDOW} rounds. Stuck on: {stuck}")
            if reason == "oscillating":
                print(
                    "  oscillating scores: freeze the best pass or change only one axis at a time"
                )
            elif reason == "same_top_fix":
                print("  repeated top fix: geometry/layout edit did not clear the #1 blocker")
            print(
                "  escalate: (1) a close-up reference for the stuck element (gpt-image, R-task),"
                " (2) split the asset into sub-assets (D3 split_of), (3) report to the user"
            )
            return AUTO_EXIT["stalled"]
        applied, unsolved = [], set()
        if "camera" in auto_actions(card):
            cam_locked = not unlock and "blockout" in (entry.get("locks_active") or ())
            if cam_locked:
                unsolved.add("camera")
                print("[auto] camera is locked after blockout (pass --unlock to allow re-solving)")
            else:
                change = None
                if not solved_camera and i < args.max_iter:
                    solved_camera = True
                    change = solve_camera_fix(manifest_path, args.camera)
                if change:
                    applied.append(f"camera re-solved ({change})")
                else:
                    unsolved.add("camera")
        if applied:
            print(f"[auto] applied: {applied}")
            continue
        print("[auto] needs edits a solver cannot make. Do these, then rerun `replicate auto`:")
        if "camera" in unsolved:
            print(
                "  camera: check points, prior attempts and iteration budget."
                " check shot_spec.camera_match annotations (`replicate match-camera --overlay`)"
            )
        for line in edit_sheet(card, frozenset(unsolved)):
            print(line)
        print(f"  full list: {res['iter_dir'] / 'fixes.json'}")
        return AUTO_EXIT["needs_edits"]
    print(f"[auto] stopped after {args.max_iter} iteration(s)")
    return AUTO_EXIT["max_iter"]


def cmd_status(args: argparse.Namespace) -> int:
    manifest = load_manifest(args.manifest)
    scene_dir = args.manifest.parent
    for cam in all_cameras(manifest):
        hist = read_ledger(ledger_path(scene_dir, cam["id"]))
        if not hist and not cam.get("shot_spec"):
            continue
        cur_stg = current_stage(hist)
        locks = locked_stages(hist, cur_stg)
        lock_txt = f", locked={','.join(STAGE_LOCKS[s]['locks'] for s in locks)}" if locks else ""
        print(f"{cam['id']}: {len(hist)} iteration(s), current stage: {cur_stg}{lock_txt}")
        for h in hist[-args.last :]:
            j = h.get("judgement", {})
            rv = h.get("review", {})
            print(
                f"  #{h['iter']:>3} {h['time']} {h.get('stage') or '-':<9} {h['mode']:<7} "
                f"overall={h['overall']:.3f} "
                f"{j.get('verdict', ''):<9} passed={h['passed']} "
                f"{('review=' + rv.get('verdict', '')) if rv else ''} {h.get('note', '')[:60]}"
            )
        current = instrument_version()
        for stage in STAGES:
            comparable = [
                h for h in hist if h.get("stage") == stage and h.get("instrument") == current
            ]
            if comparable:
                best = max(comparable, key=lambda h: h["overall"])
                print(
                    f"  best {stage} (current instrument {current}): "
                    f"#{best['iter']} overall={best['overall']:.3f} passed={best['passed']}"
                )
    return 0


def cmd_review(args: argparse.Namespace) -> int:
    scene_dir = args.manifest.parent
    lpath = ledger_path(scene_dir, args.camera)
    hist = read_ledger(lpath)
    hit = [h for h in hist if h["iter"] == args.iter]
    if not hit:
        raise SystemExit(f"iteration {args.iter} not in {lpath}")
    hit[0]["review"] = {
        "verdict": args.verdict,
        "note": args.note,
        "time": _dt.datetime.now().isoformat(timespec="seconds"),
    }
    lpath.write_text(
        "".join(json.dumps(h, ensure_ascii=False) + "\n" for h in hist), encoding="utf-8"
    )
    print(f"{args.camera} #{args.iter}: review={args.verdict}")
    return 0


MATCH_WARN_RMS_PX = 12.0


def match_overlay(ref_path: Path, cam_cfg: dict[str, Any], result: MatchResult, out: Path) -> Path:
    """Reference with annotated points (green) and where the solved camera puts them (red)."""
    pts = cam_cfg["shot_spec"]["camera_match"]["points"]
    w, h = (int(v) for v in cam_cfg.get("resolution", (1920, 1080)))
    img = Image.open(ref_path).convert("RGB").resize((w, h))
    draw = ImageDraw.Draw(img)
    world = solved_world(pts, result)
    before, _ = project(world, params_from_config(cam_cfg), (w, h))
    after, _ = project(world, result.params, (w, h))
    for p, b, a in zip(pts, before, after, strict=True):
        u, v = p["image"][0] * w, p["image"][1] * h
        draw.line([(u, v), (a[0], a[1])], fill=(230, 50, 50), width=2)
        draw.ellipse([b[0] - 4, b[1] - 4, b[0] + 4, b[1] + 4], outline=(60, 140, 240), width=2)
        draw.ellipse([a[0] - 5, a[1] - 5, a[0] + 5, a[1] + 5], outline=(230, 50, 50), width=2)
        draw.ellipse([u - 6, v - 6, u + 6, v + 6], outline=(60, 220, 90), width=3)
        draw.text((u + 8, v - 8), str(p.get("label", ""))[:28], fill=(255, 255, 255))
    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out)
    return out


def cmd_match_camera(args: argparse.Namespace) -> int:
    manifest = load_manifest(args.manifest)
    cam = camera_cfg(manifest, args.camera)
    if not (cam.get("shot_spec") or {}).get("camera_match", {}).get("points"):
        raise SystemExit(f"{args.camera}: shot_spec.camera_match.points is empty")
    result = solve_camera(cam, fit_lens=False if args.fix_lens else None)
    fields = apply_to_config(cam, result)
    print(f"{args.camera}: {len(result.labels)} points, {result.iterations} iterations")
    print(f"  rms={result.rms_px:.1f}px max={result.max_px:.1f}px lens_fixed={result.lens_fixed}")
    for lab, e in sorted(zip(result.labels, result.residuals_px, strict=True), key=lambda t: -t[1]):
        print(f"    {e:7.1f}px  {lab}")
    for name, val in sorted(result.unknowns.items()):
        print(f"  solved {name} = {val:.3f}")
    if result.behind_camera:
        print(f"  [error] points behind the solved camera: {result.behind_camera}")
    for key, val in fields.items():
        print(f"  {key}: {cam.get(key)} -> {val}")
    if args.overlay:
        ref = args.manifest.parent / cam["reference_image"]
        print(f"  overlay: {match_overlay(ref, cam, result, args.overlay)}")
    if result.behind_camera:
        return 2
    if result.rms_px > MATCH_WARN_RMS_PX:
        print(f"  [warn] rms > {MATCH_WARN_RMS_PX}px: check annotations before --write")
        if args.write and not args.force:
            print("  not written (use --force to write anyway)")
            return 1
    if args.write:
        cam.update(fields)
        args.manifest.write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        print(f"  written to {args.manifest}")
    return 0


# --------------------------------------------------------------------------- sun (E2)


def sun_from_ref_update(
    manifest: dict[str, Any], cam: dict[str, Any], result: dict[str, Any]
) -> dict[str, Any]:
    """Fields `sun-from-ref --write` puts on the camera (pure): the solved sun becomes the
    shot's planned sun and the search window shrinks to the solve's spread."""
    from blender_lib.sun_from_ref import search_window_deg

    lt = dict((cam.get("shot_spec") or {}).get("lighting_targets") or {})
    cur = lt.get("sun_search_deg")
    lt["sun_elevation_deg"] = float(result["elevation_deg"])
    lt["sun_search_deg"] = search_window_deg(result["spread_deg"], cur)
    lt["sun_from_ref"] = {
        k: result[k] for k in ("rotation_deg", "elevation_deg", "spread_deg", "source")
    }
    return {"sun_rotation_override_deg": float(result["rotation_deg"]), "lighting_targets": lt}


def cmd_sun_from_ref(args: argparse.Namespace) -> int:
    from blender_lib.lighting_plan import (
        classify_sun_angle,
        resolve_sun,
        shot_sun_angle,
        sun_vector,
    )
    from blender_lib.sun_from_ref import estimate_sun

    manifest = load_manifest(args.manifest)
    cam = camera_cfg(manifest, args.camera)
    lt = (cam.get("shot_spec") or {}).get("lighting_targets") or {}
    cues = lt.get("sun_cues") or []
    if not cues:
        raise SystemExit(f"{args.camera}: shot_spec.lighting_targets.sun_cues is empty")
    rgb = None
    if any(c.get("kind") in ("shading", "dapple") for c in cues):
        with Image.open(args.manifest.parent / cam["reference_image"]) as im:
            rgb = np.asarray(im.convert("RGB"), dtype=np.float32) / 255.0
    base = resolve_sun(dict(manifest.get("lighting") or {}))
    cur_rot = float(cam.get("sun_rotation_override_deg", base["rotation_deg"]))
    cur_elev = float(lt.get("sun_elevation_deg", base["elevation_deg"]))
    res = estimate_sun(cam, cues, rgb, prior=sun_vector(cur_elev, cur_rot))
    off = float(
        np.degrees(
            np.arccos(
                np.clip(
                    np.dot(
                        sun_vector(cur_elev, cur_rot),
                        sun_vector(res["elevation_deg"], res["rotation_deg"]),
                    ),
                    -1.0,
                    1.0,
                )
            )
        )
    )
    cls = classify_sun_angle(
        shot_sun_angle(cam["location_m"], cam["target_m"], res["rotation_deg"])
    )
    print(
        f"{args.camera}: sun rotation {res['rotation_deg']:.1f} deg, elevation "
        f"{res['elevation_deg']:.1f} deg, spread {res['spread_deg']:.1f} deg "
        f"(from {res['source']}; cues: {res['cues']}); shot class: {cls}"
    )
    if res.get("dapple"):
        d = res["dapple"]
        print(
            f"  dapple: {d['spots']} sun spots, elevation {d['elevation_deg']:.1f} deg, "
            f"elongation spread {d['elongation_spread_deg']:.1f} deg, side from {d['side_from']}"
        )
    for key, what in (("dapple_agrees_deg", "dapple"), ("shading_agrees_deg", "shading")):
        if key in res:
            print(f"  {what} cues point {res[key]:.1f} deg away from the chosen direction")
    for note in res.get("notes") or []:
        print(f"  [warn] {note}")
    print(
        f"  planned sun now: rotation {cur_rot:.1f}, elevation {cur_elev:.1f} -> {off:.1f} deg off"
    )
    fields = sun_from_ref_update(manifest, cam, res)
    print(
        f"  sun_search_deg: {lt.get('sun_search_deg')} -> "
        f"{fields['lighting_targets']['sun_search_deg']:.0f}"
    )
    if args.write:
        cam["sun_rotation_override_deg"] = fields["sun_rotation_override_deg"]
        cam.setdefault("shot_spec", {})["lighting_targets"] = fields["lighting_targets"]
        _write_manifest(args.manifest, manifest)
        print(f"  written to {args.manifest}")
    return 0


# --------------------------------------------------------------------------- board (D7)


def camera_board(manifest_path: Path) -> list[dict[str, Any]]:
    """Where every camera of a scene stands, and the one thing that blocks it next."""
    manifest = load_manifest(manifest_path)
    scene_dir = manifest_path.parent
    rows = []
    for cam in all_cameras(manifest):
        cid = cam["id"]
        spec = cam.get("shot_spec") or {}
        ref = cam.get("reference_image")
        ref_ok = bool(ref) and (scene_dir / ref).is_file()
        hist = read_ledger(ledger_path(scene_dir, cid))
        staged = [h for h in hist if h.get("stage") in STAGES and not h.get("stage_forced")]
        stage = current_stage(hist) if staged else None
        last = staged[-1] if staged else {}
        same = [h for h in staged if h.get("stage") == stage]
        best = max((h["overall"] for h in same), default=None)
        if not spec.get("elements"):
            has_draft = draft_path(scene_dir, cid).is_file()
            nxt = "write the shot_spec" + (
                " (draft ready: replicate init --write)" if has_draft else ""
            )
            if not ref_ok:
                nxt += "; no reference image yet (render machine)"
        elif not ref_ok:
            nxt = "no reference image: clay layout -> target-jobs -> pick-ref (render machine)"
        elif not staged:
            nxt = "not run yet: replicate auto"
        elif last.get("status") == "ready_for_human_review":
            nxt = "ready for the user's final review"
        elif last.get("top_fixes"):
            f = last["top_fixes"][0]
            nxt = f"{f['kind']} -> {', '.join(f['target'][:2])}"
        else:
            nxt = "rerun: replicate auto"
        rows.append(
            {
                "scene": manifest.get("scene_id", scene_dir.name),
                "camera": cid,
                "spec": len(spec.get("elements", [])),
                "ref": ref_ok,
                "match": len((spec.get("camera_match") or {}).get("points", [])),
                "stage": stage,
                "iters": len(hist),
                "best": best,
                "last": last.get("overall"),
                "verdict": (last.get("judgement") or {}).get("verdict"),
                "passed": bool(last.get("passed")),
                "next": nxt,
            }
        )
    return rows


def board_markdown(rows: list[dict[str, Any]]) -> str:
    def fmt(v: Any) -> str:
        return "—" if v is None else (f"{v:.3f}" if isinstance(v, float) else str(v))

    lines = [
        "| scene | camera | elements | ref | match pts | stage | iters | best | last | next |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for r in rows:
        lines.append(
            f"| {r['scene']} | {r['camera']} | {r['spec']} | {'yes' if r['ref'] else 'no'} "
            f"| {r['match']} | {fmt(r['stage'])} | {r['iters']} | {fmt(r['best'])} "
            f"| {fmt(r['last'])} | {r['next']} |"
        )
    ready = sum(1 for r in rows if r["next"].startswith("ready"))
    runnable = sum(1 for r in rows if r["spec"] and r["ref"])
    lines += ["", f"{len(rows)} camera(s): {runnable} runnable, {ready} ready for final review."]
    return "\n".join(lines) + "\n"


def cmd_board(args: argparse.Namespace) -> int:
    rows = [r for m in args.manifests for r in camera_board(m.resolve())]
    text = board_markdown(rows)
    print(text, end="")
    if args.md:
        args.md.parent.mkdir(parents=True, exist_ok=True)
        args.md.write_text(text, encoding="utf-8")
        print(f"written: {args.md}")
    return 0


def cmd_auto_all(args: argparse.Namespace) -> int:
    """``auto`` for every runnable camera (shot_spec + reference) of the given scenes, one at a
    time; prints why each stopped. Cameras that need edits do not stop the batch."""
    names = {v: k for k, v in AUTO_EXIT.items()}
    results = []
    for m in args.manifests:
        for row in camera_board(m.resolve()):
            if not (row["spec"] and row["ref"]):
                results.append((row["camera"], "skipped", row["next"]))
                continue
            if args.cameras and row["camera"] not in args.cameras:
                continue
            ns = argparse.Namespace(
                manifest=m,
                camera=row["camera"],
                max_iter=args.max_iter,
                stage=None,
                force=False,
                blend=None,
                rollback=False,
                stop_before_lookdev=args.stop_before_lookdev,
                res=args.res,
                blender=args.blender,
                timeout=args.timeout,
                note=args.note,
                unlock=False,
            )
            code = cmd_auto(ns)
            results.append((row["camera"], names.get(code, str(code)), ""))
    print("\n[auto-all]")
    for cam, why, note in results:
        print(f"  {cam:32} {why}{'  ' + note if note else ''}")
    return 0


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="replicate", description=__doc__.split("\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)

    sc = sub.add_parser("spec-check", help="Validate camera.shot_spec entries.")
    sc.add_argument("manifest", type=Path)
    sc.add_argument("--strict", action="store_true", help="warnings also fail")
    sc.set_defaults(func=cmd_spec_check)

    s = sub.add_parser("score", help="Score an existing render and append to the ledger.")
    s.add_argument("manifest", type=Path)
    s.add_argument("--camera", required=True)
    s.add_argument("--render", required=True, type=Path)
    s.add_argument("--probe", type=Path, default=None)
    s.add_argument(
        "--mode",
        choices=sorted(DEFAULT_ACCEPTANCE),
        default=None,
        help="optional check: must match the stage's mode",
    )
    s.add_argument("--stage", choices=STAGES, default=None, help="default: current stage")
    s.add_argument("--force", action="store_true", help="allow skipping ahead of the stage")
    s.add_argument("--note", default="", help="what changed since the last iteration")
    s.add_argument("--no-record", action="store_true", help="do not append to the ledger")
    s.add_argument(
        "--unlock",
        action="store_true",
        help="bypass earlier stage locks (camera/elements/geometry) for this run",
    )
    s.set_defaults(func=cmd_score)

    r = sub.add_parser("run", help="Blender probe + quick render, then score + ledger.")
    r.add_argument("manifest", type=Path)
    r.add_argument("--camera", required=True)
    r.add_argument("--blend", type=Path, default=None, help="lookdev'd .blend to render as-is")
    r.add_argument("--mode", choices=sorted(DEFAULT_ACCEPTANCE), default=None)
    r.add_argument("--stage", choices=STAGES, default=None, help="default: current stage")
    r.add_argument("--force", action="store_true", help="allow skipping ahead of the stage")
    r.add_argument(
        "--skip-preflight", action="store_true", help="render even if preflight has errors"
    )
    r.add_argument("--res", type=int, default=768)
    r.add_argument("--blender", default=None)
    r.add_argument("--timeout", type=int, default=1800)
    r.add_argument("--note", default="")
    r.add_argument(
        "--no-rebuild", action="store_true", help="skip rebuilding stale asset.blend files"
    )
    r.add_argument(
        "--unlock",
        action="store_true",
        help="bypass earlier stage locks (camera/elements/geometry) for this run",
    )
    r.set_defaults(func=cmd_run)

    au = sub.add_parser(
        "auto", help="Loop run -> score -> auto fixes until edits are needed, a stall or a pass."
    )
    au.add_argument("manifest", type=Path)
    au.add_argument("--camera", required=True)
    au.add_argument("--max-iter", type=int, default=6)
    au.add_argument("--stage", choices=STAGES, default=None)
    au.add_argument("--force", action="store_true")
    au.add_argument("--blend", type=Path, default=None, help="lookdev'd .blend to render as-is")
    au.add_argument(
        "--rollback",
        action="store_true",
        help="on a regression, git-restore the scene files of the best (clean) iteration",
    )
    au.add_argument(
        "--unlock",
        action="store_true",
        help="allow overriding earlier stage locks (camera/elements/geometry)",
    )
    au.add_argument(
        "--stop-before-lookdev", action="store_true", help="stop once the clay stages pass"
    )
    au.add_argument("--res", type=int, default=768)
    au.add_argument("--blender", default=None)
    au.add_argument("--timeout", type=int, default=1800)
    au.add_argument("--note", default="")
    au.set_defaults(func=cmd_auto)

    bd = sub.add_parser("board", help="Where every camera of the given scenes stands, and why.")
    bd.add_argument("manifests", type=Path, nargs="+")
    bd.add_argument("--md", type=Path, default=None, help="also write the table to this file")
    bd.set_defaults(func=cmd_board)

    aa = sub.add_parser("auto-all", help="`auto` for every runnable camera, one after another.")
    aa.add_argument("manifests", type=Path, nargs="+")
    aa.add_argument("--cameras", nargs="*", default=None, help="only these camera ids")
    aa.add_argument("--max-iter", type=int, default=6)
    aa.add_argument("--stop-before-lookdev", action="store_true")
    aa.add_argument("--res", type=int, default=768)
    aa.add_argument("--blender", default=None)
    aa.add_argument("--timeout", type=int, default=1800)
    aa.add_argument("--note", default="")
    aa.set_defaults(func=cmd_auto_all)

    pf = sub.add_parser("preflight", help="Static checks for a camera's build stage.")
    pf.add_argument("manifest", type=Path)
    pf.add_argument("--camera", required=True)
    pf.add_argument("--stage", choices=STAGES, default=None, help="default: current stage")
    pf.set_defaults(func=cmd_preflight)

    it = sub.add_parser("init", help="Draft a shot_spec for a camera from the manifest.")
    it.add_argument("manifest", type=Path)
    it.add_argument("--camera", required=True)
    it.add_argument("--min-share", type=float, default=0.02, help="drop smaller assets")
    it.add_argument("--max-elements", type=int, default=30, help="keep the largest N")
    it.add_argument("--regen", action="store_true", help="overwrite an existing draft")
    it.add_argument("--write", action="store_true", help="put the draft into the manifest")
    it.add_argument("--force", action="store_true", help="replace an existing shot_spec")
    it.set_defaults(func=cmd_init)

    mc = sub.add_parser("match-camera", help="Solve the camera from camera_match points.")
    mc.add_argument("manifest", type=Path)
    mc.add_argument("--camera", required=True)
    mc.add_argument("--fix-lens", action="store_true", help="keep lens_mm, fit pose only")
    mc.add_argument("--overlay", type=Path, default=None, help="write a check image here")
    mc.add_argument("--write", action="store_true", help="write location/target/lens back")
    mc.add_argument("--force", action="store_true", help="write even if rms is high")
    mc.set_defaults(func=cmd_match_camera)

    sf = sub.add_parser("sun-from-ref", help="E2: solve the reference's sun from sun_cues.")
    sf.add_argument("manifest", type=Path)
    sf.add_argument("--camera", required=True)
    sf.add_argument("--write", action="store_true", help="make it the shot's planned sun")
    sf.set_defaults(func=cmd_sun_from_ref)

    st = sub.add_parser("status", help="Show ledger history per camera.")
    st.add_argument("manifest", type=Path)
    st.add_argument("--last", type=int, default=8)
    st.set_defaults(func=cmd_status)

    rv = sub.add_parser("review", help="Record the human final-review verdict for an iteration.")
    rv.add_argument("manifest", type=Path)
    rv.add_argument("--camera", required=True)
    rv.add_argument("--iter", required=True, type=int)
    rv.add_argument("--verdict", required=True, choices=("approve", "reject"))
    rv.add_argument("--note", default="")
    rv.set_defaults(func=cmd_review)

    tj = sub.add_parser("target-jobs", help="Draft clay-conditioned target jobs (N variants).")
    tj.add_argument("manifest", type=Path)
    tj.add_argument("--camera", action="append", default=[], help="repeatable; default all")
    tj.add_argument("--variants", type=int, default=6, help="candidates per target")
    tj.add_argument("--new-version", action="store_true", help="draft t<picked+1>")
    tj.add_argument("--write", action="store_true", help="save refs/target_jobs.json")
    tj.set_defaults(func=cmd_target_jobs)

    cd = sub.add_parser("candidates", help="Prescreen target candidates + contact sheet.")
    cd.add_argument("manifest", type=Path)
    cd.add_argument("--camera", required=True)
    cd.add_argument("--version", type=int, default=None, help="default: newest on disk")
    cd.add_argument("--keep", type=float, default=0.5, help="share of candidates on the sheet")
    cd.set_defaults(func=cmd_candidates)

    pk = sub.add_parser("pick-ref", help="Make a chosen candidate the camera's reference.")
    pk.add_argument("manifest", type=Path)
    pk.add_argument("--camera", required=True)
    pk.add_argument("--variant", required=True, type=int)
    pk.add_argument("--version", type=int, default=None, help="default: newest on disk")
    pk.add_argument("--force", action="store_true", help="overwrite an existing picked target")
    pk.set_defaults(func=cmd_pick_ref)
    return p


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    sys.exit(main())
