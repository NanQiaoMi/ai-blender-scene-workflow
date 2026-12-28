"""D4 asset loop: iterate one asset against its own reference pack before it goes into a shot.

One round (tens of seconds, EEVEE preview)::

    edit build.py  ->  run (Blender: build + 4 clay views + measure)  ->  score  ->  ledger
                   ->  structured fix list (part / metric / direction / amount)

Scoring compares the asset with its D3 reference pack ``refs/assets/<id>/``:

* **silhouette** per view - the picked ``clay_turnaround__t<v>.png`` is split into its four
  panels (prompt 01 B: front | right side | back | 3/4, as a 2x2 grid or a 1x4 strip) and each
  panel's silhouette is compared with the matching clay render by IoU after cropping both to
  their bbox (`tools.fidelity.silhouette_iou`). Where the reference has mass the model lacks
  (and vice versa) is located by side (top / bottom / left / right / middle) so the fix says
  *where* to add or remove;
* **proportions** - each orthographic view's w/h against the manifest ``dimensions_m``;
* **parts** - every ``breakdown.parts[]`` entry with ``dims_m`` needs ``count`` connected mesh
  parts of about that size (`blender_lib.asset_parts.dims_match`); ``must_have`` features are
  listed for the reviewer (they are prose and cannot be checked automatically);
* **features** (E1) - every ``breakdown.features[]`` entry (pier count, hip roof, step count,
  facade relief depth...) measured on the built mesh inside Blender
  (`blender_lib.feature_check`); read from the shot reference when no pack exists yet;
* **detail** - the Gate 3 v3 matrix findings of the build (`blender_lib.detail_metrics`).

Pass line (plan D4 + E1): the asset needs a *target* - a reference pack and/or a feature
list; without one it never passes. With a pack: IoU >= 0.80 on each orthographic view (front,
side, back). Always: every checkable breakdown part present, every feature measured in range,
no detail findings. The 3/4 panel is scored but advisory: its perspective angle in a
generated sheet is not known exactly.

Renders go to ``scenes/<scene>/qa/asset_loop/<id>/iter_NNN/`` (gitignored); the ledger
``scenes/<scene>/asset_loop/<id>.ledger.jsonl`` is committed (repo-relative paths only).
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

from blender_lib.asset_parts import dims_match
from blender_lib.feature_check import features_hash
from tools.fidelity import extract_silhouette, silhouette_iou, silhouette_stats
from tools.replicate import find_blender

ROOT = Path(__file__).resolve().parent.parent
VIEWS = ("front", "side", "back", "three_quarter")
ORTHO_VIEWS = ("front", "side", "back")
IOU_PASS = 0.80
ASPECT_TOL = 0.12
REGRESS_DROP = 0.02
#: view -> (horizontal manifest axis, vertical manifest axis)
VIEW_AXES = {
    "front": ("width_x", "height_z"),
    "back": ("width_x", "height_z"),
    "side": ("depth_y", "height_z"),
}


# --------------------------------------------------------------------------- reference pack


def picked_turnaround(scene_dir: Path, aid: str) -> Path | None:
    """Latest picked clay turnaround of the asset's reference pack (``__t<v>.png``)."""
    folder = scene_dir / "refs" / "assets" / aid
    best: tuple[int, Path] | None = None
    for p in folder.glob("clay_turnaround__t*.png"):
        tail = p.stem.split("__t", 1)[1]
        if tail.isdigit() and (best is None or int(tail) > best[0]):
            best = (int(tail), p)
    return best[1] if best else None


def split_turnaround(sheet: Image.Image) -> dict[str, Image.Image]:
    """Split a 4-view sheet into ``front / side / back / three_quarter`` panels.

    Wide sheets (w/h >= 2.2) are a 1x4 strip, the rest a 2x2 grid (row-major), matching
    prompt 01 B's panel order.
    """
    w, h = sheet.size
    if w / h >= 2.2:
        boxes = [(round(i * w / 4), 0, round((i + 1) * w / 4), h) for i in range(4)]
    else:
        hw, hh = w // 2, h // 2
        boxes = [(0, 0, hw, hh), (hw, 0, w, hh), (0, hh, hw, h), (hw, hh, w, h)]
    inset = round(0.01 * min(w, h))  # drop panel separator lines
    return {
        view: sheet.crop((b[0] + inset, b[1] + inset, b[2] - inset, b[3] - inset))
        for view, b in zip(VIEWS, boxes, strict=True)
    }


# --------------------------------------------------------------------------- scoring


def _norm_mask(img: Path | Image.Image, size: int = 256) -> np.ndarray | None:
    mask = extract_silhouette(img)
    stats = silhouette_stats(mask)
    if stats["empty"]:
        return None
    x0, y0, x1, y1 = stats["bbox"]
    crop = Image.fromarray(mask[y0 : y1 + 1, x0 : x1 + 1].astype(np.uint8) * 255, mode="L")
    return np.asarray(crop.resize((size, size), Image.Resampling.BILINEAR)) > 127


def _anchored_mask(
    img: Path | Image.Image, width: int = 256, height: int = 512
) -> np.ndarray | None:
    """Silhouette scaled to a common *width*, aspect kept, bottom-centre aligned on a tall
    canvas: a missing roof or chimney then shows up as missing mass at the top (stretching both
    silhouettes to one square, as the shape IoU does, would hide it)."""
    mask = extract_silhouette(img)
    stats = silhouette_stats(mask)
    if stats["empty"]:
        return None
    x0, y0, x1, y1 = stats["bbox"]
    crop = Image.fromarray(mask[y0 : y1 + 1, x0 : x1 + 1].astype(np.uint8) * 255, mode="L")
    h = max(1, min(height, round(width * crop.height / crop.width)))
    fitted = np.asarray(crop.resize((width, h), Image.Resampling.BILINEAR)) > 127
    canvas = np.zeros((height, width), dtype=bool)
    canvas[height - h :] = fitted
    return canvas


def locate(diff: np.ndarray) -> dict[str, float]:
    """Share of the differing pixels in each band of the normalised silhouette box."""
    total = float(diff.sum())
    if total == 0:
        return {}
    h, w = diff.shape
    t, m = h // 3, w // 3
    bands = {
        "top": diff[:t].sum(),
        "bottom": diff[h - t :].sum(),
        "left": diff[t : h - t, :m].sum(),
        "right": diff[t : h - t, w - m :].sum(),
        "middle": diff[t : h - t, m : w - m].sum(),
    }
    return {k: round(float(v) / total, 3) for k, v in bands.items() if v}


def score_view(ref: Path | Image.Image, render: Path | Image.Image) -> dict[str, Any]:
    """Shape IoU (both silhouettes stretched to one box) plus where the reference has mass the
    model lacks (``missing``) or the model has mass the reference does not (``extra``), located
    on width-normalised, base-aligned silhouettes, each as a share of their union."""
    res = silhouette_iou(ref, render)
    out: dict[str, Any] = {
        "iou": res.get("iou", 0.0),
        "ref_aspect": (res.get("ref_stats") or {}).get("aspect"),
        "model_aspect": (res.get("render_stats") or {}).get("aspect"),
    }
    a, b = _anchored_mask(ref), _anchored_mask(render)
    if a is not None and b is not None:
        rows = np.nonzero((a | b).any(axis=1))[0]
        a, b = a[rows[0] :], b[rows[0] :]  # crop the empty sky above both
        n = float((a | b).sum())
        out["missing_share"] = round(float((a & ~b).sum()) / n, 4)
        out["extra_share"] = round(float((b & ~a).sum()) / n, 4)
        out["missing_at"] = locate(a & ~b)
        out["extra_at"] = locate(b & ~a)
    return out


def proportion_checks(views: dict[str, dict[str, Any]], dims: dict[str, float]) -> list[dict]:
    """Each orthographic view's w/h, reference vs model vs manifest."""
    out = []
    for view, (ax_u, ax_v) in VIEW_AXES.items():
        v = views.get(view) or {}
        du, dv = float(dims.get(ax_u) or 0), float(dims.get(ax_v) or 0)
        if not v or du <= 0 or dv <= 0:
            continue
        expected = du / dv
        row = {"view": view, "manifest": round(expected, 4)}
        for key in ("ref_aspect", "model_aspect"):
            if v.get(key):
                row[key.split("_")[0]] = v[key]
                row[f"{key.split('_')[0]}_off"] = round(float(v[key]) / expected - 1.0, 4)
        out.append(row)
    return out


def parts_check(breakdown: dict[str, Any] | None, parts: list[dict]) -> dict[str, Any]:
    """Match ``breakdown.parts`` (with ``dims_m``) against the connected parts actually built."""
    rows, checkable, ok = [], 0, 0
    for p in (breakdown or {}).get("parts") or []:
        want = p.get("dims_m")
        need = int(p.get("count", 1))
        if p.get("asset_id"):  # split out into its own asset: checked there
            rows.append({"name": p["name"], "status": "own_asset", "asset_id": p["asset_id"]})
            continue
        if not want:
            rows.append({"name": p["name"], "status": "unverified"})
            continue
        have = sum(1 for q in parts if dims_match(want, q["dims"]))
        checkable += 1
        status = "ok" if have >= need else "missing"
        ok += status == "ok"
        rows.append(
            {"name": p["name"], "status": status, "need": need, "found": have, "dims_m": want}
        )
    return {
        "rows": rows,
        "checkable": checkable,
        "ok": ok,
        "ratio": round(ok / checkable, 4) if checkable else None,
        "must_have": list((breakdown or {}).get("must_have") or []),
    }


def features_check(asset: dict[str, Any], measure: dict[str, Any]) -> dict[str, Any]:
    """The E1 feature rows Blender measured, checked against the manifest's current list.

    ``stale`` = the feature list changed after the measure (re-run the asset to re-measure).
    """
    feats = (asset.get("breakdown") or {}).get("features") or []
    rows = list(measure.get("features") or [])
    stale = bool(feats) and measure.get("features_hash") != features_hash(feats)
    ok = sum(1 for r in rows if r.get("ok"))
    return {
        "defined": len(feats),
        "rows": rows,
        "ok": ok,
        "stale": stale,
        "ratio": round(ok / len(feats), 4) if feats and not stale else (0.0 if feats else None),
    }


_SIDE_WORDS = {
    "top": "at the top (roof line, eaves, cornice, crown)",
    "bottom": "at the base (plinth, feet, steps, skirt)",
    "left": "on the left side",
    "right": "on the right side",
    "middle": "in the middle (openings, recesses, panels, projecting bays)",
}


def fix_list(report: dict[str, Any]) -> list[dict[str, Any]]:
    """Structured fixes, most important first: ``{target, metric, view, direction, amount,
    hint, severity}``. Geometry fixes go to the asset's build.py; nothing here is free text
    only."""
    aid = report["asset"]
    fixes: list[dict[str, Any]] = []
    for view, v in (report.get("views") or {}).items():
        iou = v.get("iou", 0.0)
        if view not in ORTHO_VIEWS or iou >= IOU_PASS:
            continue
        gap = IOU_PASS - iou
        for key, verb in (("missing_at", "add mass"), ("extra_at", "remove mass")):
            share = v.get(key.replace("_at", "_share"), 0.0)
            if share < 0.01:
                continue
            side, frac = max((v.get(key) or {"middle": 1.0}).items(), key=lambda kv: kv[1])
            fixes.append(
                {
                    "target": aid,
                    "metric": "silhouette_iou",
                    "view": view,
                    "direction": f"{verb} {_SIDE_WORDS[side]}",
                    "amount": f"{share * 100:.0f}% of the silhouette box ({frac * 100:.0f}% of "
                    f"the difference is {side})",
                    "hint": f"IoU {iou:.2f} < {IOU_PASS:.2f}; overlay iter_NNN/overlay_{view}.png",
                    "severity": round(
                        gap
                        * 10
                        * share
                        / max(1e-6, v.get("missing_share", 0) + v.get("extra_share", 0)),
                        3,
                    ),
                }
            )
    for row in report.get("proportions") or []:
        off = row.get("ref_off")
        moff = row.get("model_off")
        if off is not None and abs(off) > ASPECT_TOL:
            fixes.append(
                {
                    "target": aid,
                    "metric": "reference_aspect",
                    "view": row["view"],
                    "direction": "check the reference or the manifest size",
                    "amount": f"reference w/h is {off * 100:+.0f}% off the manifest",
                    "hint": "the generated sheet disagrees with dimensions_m; trust the manifest "
                    "unless the concept says otherwise",
                    "severity": round(abs(off), 3),
                }
            )
        if moff is not None and abs(moff) > ASPECT_TOL:
            axis = VIEW_AXES[row["view"]]
            fixes.append(
                {
                    "target": aid,
                    "metric": "model_aspect",
                    "view": row["view"],
                    "direction": f"{'widen' if moff < 0 else 'narrow'} along {axis[0]} or "
                    f"{'lower' if moff < 0 else 'raise'} {axis[1]}",
                    "amount": f"model w/h {moff * 100:+.0f}% off the manifest",
                    "hint": "the build does not fill its manifest bbox",
                    "severity": round(abs(moff) * 2, 3),
                }
            )
    for row in (report.get("parts") or {}).get("rows") or []:
        if row["status"] == "missing":
            fixes.append(
                {
                    "target": f"{aid}:{row['name']}",
                    "metric": "breakdown_part",
                    "view": None,
                    "direction": "model this part",
                    "amount": f"{row['found']}/{row['need']} found at ~{row['dims_m']} m",
                    "hint": "a connected part of about this size (any orientation, +-25%)",
                    "severity": 1.0,
                }
            )
    feats = report.get("features") or {}
    if feats.get("stale"):
        fixes.append(
            {
                "target": aid,
                "metric": "feature_stale",
                "view": None,
                "direction": "re-run the asset: breakdown.features changed after this measure",
                "amount": None,
                "hint": "asset_loop run",
                "severity": 1.5,
            }
        )
    else:
        for row in feats.get("rows") or []:
            if row.get("ok"):
                continue
            pri = str(row.get("priority", "P1"))
            fixes.append(
                {
                    "target": f"{aid}:{row['name']}",
                    "metric": f"feature_{row['kind']}",
                    "view": None,
                    "direction": row.get("fix") or "out of range",
                    "amount": f"measured {_short(row.get('measured'))}, expect {row.get('expect')}",
                    "hint": "breakdown.features (E1): read from the reference, measured on mesh",
                    "severity": {"P0": 1.6, "P1": 1.2}.get(pri, 0.8),
                }
            )
    for issue in report.get("issues") or []:
        code = issue.split("[", 1)[0]
        hint = "Gate 3 v3 matrix (docs/DETAIL_BUDGET.md)"
        target = aid
        if code == "DETAIL_THIN_BEVEL" and report.get("bevel_hotspots"):
            worst = [h for h in report["bevel_hotspots"] if float(h["crisp"]) > 0.3][:3]
            if worst:
                hint = "round over first: " + "; ".join(
                    f"part {h['dims']} m at {h['center']} ({h['slot']}, "
                    f"{float(h['crisp']) * 100:.0f}% crisp, {float(h['area_share']) * 100:.0f}% "
                    "of area)"
                    for h in worst
                )
        fixes.append(
            {
                "target": target,
                "metric": code,
                "view": None,
                "direction": issue.split("]: ", 1)[-1],
                "amount": None,
                "hint": hint,
                "severity": 0.5,
            }
        )
    fixes.sort(key=lambda f: -f["severity"])
    return fixes


def _short(measured: Any) -> str:
    if not isinstance(measured, dict):
        return str(measured)
    keep = ("value", "directions", "depth_m", "off_plane", "dims", "right_size_wrong_shape")
    keep += ("nearest",) if not measured.get("value") else ()
    return json.dumps({k: measured[k] for k in keep if k in measured}, ensure_ascii=False)[:160]


def verdict(report: dict[str, Any]) -> dict[str, Any]:
    views = report.get("views") or {}
    have_refs = bool(views)
    feats = report.get("features") or {}
    have_features = bool(feats.get("defined"))
    iou_ok = have_refs and all(
        (views.get(v) or {}).get("iou", 0.0) >= IOU_PASS for v in ORTHO_VIEWS if v in views
    )
    parts = report.get("parts") or {}
    parts_ok = parts.get("ratio") in (None, 1.0)
    features_ok = feats.get("ratio") in (None, 1.0)
    detail_ok = not report.get("issues")
    ortho = [views[v]["iou"] for v in ORTHO_VIEWS if v in views]
    target = (
        "refs+features"
        if have_refs and have_features
        else ("refs" if have_refs else ("features" if have_features else "none"))
    )
    silhouette_ok = iou_ok if have_refs else have_features
    return {
        "passed": bool(silhouette_ok and parts_ok and features_ok and detail_ok),
        "target": target,
        "has_refs": have_refs,
        "iou_ok": iou_ok,
        "parts_ok": parts_ok,
        "features_ok": features_ok,
        "detail_ok": detail_ok,
        "mean_ortho_iou": round(sum(ortho) / len(ortho), 4) if ortho else None,
        "features": f"{feats.get('ok', 0)}/{feats['defined']}" if have_features else None,
    }


def score_iteration(asset: dict[str, Any], iter_dir: Path, sheet: Path | None) -> dict[str, Any]:
    """Score one iteration directory (renders + ``measure.json``) against the reference."""
    measure = json.loads((iter_dir / "measure.json").read_text(encoding="utf-8"))
    report: dict[str, Any] = {
        "asset": asset["id"],
        "status": measure.get("status"),
        "issues": measure.get("issues") or [],
        "bbox_dims": (measure.get("bbox") or {}).get("dims"),
        "bevel_hotspots": measure.get("bevel_hotspots") or [],
        "reference": None,
        "views": {},
    }
    if sheet is not None:
        report["reference"] = sheet
        with Image.open(sheet) as im:
            panels = split_turnaround(im.convert("RGB"))
        for view in VIEWS:
            render = iter_dir / f"clay_{view}.png"
            if render.is_file():
                report["views"][view] = score_view(panels[view], render)
                _overlay(panels[view], render, iter_dir / f"overlay_{view}.png")
    report["proportions"] = proportion_checks(report["views"], asset.get("dimensions_m") or {})
    report["parts"] = parts_check(asset.get("breakdown"), measure.get("parts") or [])
    report["features"] = features_check(asset, measure)
    report["verdict"] = verdict(report)
    report["fixes"] = fix_list(report)
    return report


def _overlay(ref: Image.Image, render: Path, out: Path) -> None:
    """Reference silhouette red, model blue, overlap white (both normalised to their bbox)."""
    a, b = _norm_mask(ref, 384), _norm_mask(render, 384)
    if a is None or b is None:
        return
    img = np.zeros((*a.shape, 3), dtype=np.uint8)
    img[a & ~b] = (220, 60, 60)
    img[b & ~a] = (60, 110, 230)
    img[a & b] = (235, 235, 235)
    Image.fromarray(img).save(out)


# --------------------------------------------------------------------------- ledger


def ledger_path(scene_dir: Path, aid: str) -> Path:
    return scene_dir / "asset_loop" / f"{aid}.ledger.jsonl"


def read_ledger(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


def _rel(path: Path | str | None) -> str | None:
    if path is None:
        return None
    p = Path(path).resolve()
    try:
        return p.relative_to(ROOT).as_posix()
    except ValueError:
        return p.name


def _git_state(path: Path) -> dict[str, Any]:
    try:
        head = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True
        ).stdout.strip()
        dirty = bool(
            subprocess.run(
                ["git", "status", "--porcelain", "--", str(path)],
                cwd=ROOT,
                capture_output=True,
                text=True,
            ).stdout.strip()
        )
    except OSError:
        return {}
    return {"commit": head, "build_py_dirty": dirty}


def regression_note(history: list[dict[str, Any]], current: dict[str, Any]) -> str | None:
    """Warn when the mean orthographic IoU dropped more than ``REGRESS_DROP`` below the best
    earlier iteration, naming that iteration so its build.py can be restored."""
    cur = (current.get("verdict") or {}).get("mean_ortho_iou")
    scored = [h for h in history if (h.get("verdict") or {}).get("mean_ortho_iou") is not None]
    if cur is None or not scored:
        return None
    best = max(scored, key=lambda h: h["verdict"]["mean_ortho_iou"])
    if best["verdict"]["mean_ortho_iou"] - cur > REGRESS_DROP:
        where = best.get("git") or {}
        dirty = " (+ uncommitted edits)" if where.get("build_py_dirty") else ""
        return (
            f"REGRESSED: mean ortho IoU {cur:.3f} < iter {best['iter']} "
            f"({best['verdict']['mean_ortho_iou']:.3f}); restore build.py from commit "
            f"{where.get('commit', '?')}{dirty}"
            " or undo this round's change"
        )
    return None


def append_ledger(scene_dir: Path, report: dict[str, Any], note: str, iteration: int) -> dict:
    path = ledger_path(scene_dir, report["asset"])
    history = read_ledger(path)
    entry = {
        "iter": iteration,
        "time": datetime.now(UTC).isoformat(timespec="seconds"),
        "note": note,
        "reference": _rel(report.get("reference")),
        "verdict": report["verdict"],
        "views": {k: {"iou": v.get("iou")} for k, v in report["views"].items()},
        "parts": {k: report["parts"].get(k) for k in ("checkable", "ok", "ratio")},
        "features": {
            "defined": (report.get("features") or {}).get("defined", 0),
            "ok": (report.get("features") or {}).get("ok", 0),
            "failed": [
                r["name"] for r in (report.get("features") or {}).get("rows") or [] if not r["ok"]
            ],
        },
        "findings": sorted({i.split("[", 1)[0] for i in report.get("issues") or []}),
        "top_fixes": [
            {k: f[k] for k in ("target", "metric", "view", "direction", "amount")}
            for f in report["fixes"][:5]
        ],
        "git": _git_state(scene_dir / "assets" / report["asset"] / "build.py"),
    }
    entry["regression"] = regression_note(history, entry)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
    return entry


def next_iter_dir(scene_dir: Path, aid: str) -> tuple[int, Path]:
    base = scene_dir / "qa" / "asset_loop" / aid
    used = [h["iter"] for h in read_ledger(ledger_path(scene_dir, aid))]
    used += [int(p.name[5:]) for p in base.glob("iter_*") if p.name[5:].isdigit()]
    n = max(used, default=0) + 1
    return n, base / f"iter_{n:03d}"


# --------------------------------------------------------------------------- queue


def loop_queue(manifest: dict[str, Any], scene_dir: Path) -> list[dict[str, Any]]:
    """Assets in D4 order: split parts of the box buildings first, then hero, then mid; each
    with whether its reference pack is in and its latest ledger verdict."""
    rank = {"hero": 0, "mid": 1, "auto": 1, "small": 2}
    rows = []
    for a in manifest.get("assets") or []:
        if a.get("source") != "bpy_script":
            continue
        led = read_ledger(ledger_path(scene_dir, a["id"]))
        rows.append(
            {
                "id": a["id"],
                "tier": a.get("tier"),
                "split_of": a.get("split_of"),
                "has_refs": picked_turnaround(scene_dir, a["id"]) is not None,
                "features": len((a.get("breakdown") or {}).get("features") or []),
                "iters": len(led),
                "passed": bool(led and led[-1]["verdict"].get("passed")),
            }
        )
    rows.sort(key=lambda r: (r["split_of"] is None, rank.get(str(r["tier"]), 3), r["id"]))
    return rows


def shot_targets(
    manifest: dict[str, Any], scene_dir: Path, camera: str | None = None
) -> list[dict[str, Any]]:
    """For each shot_spec element (P0/P1 first): its assets and whether each has an asset-loop
    target (reference pack / E1 features), how many features, and the latest verdict."""
    assets = {a["id"]: a for a in manifest.get("assets") or []}
    rows = []
    for cam in manifest.get("cameras") or []:
        if camera and cam.get("id") != camera:
            continue
        for el in (cam.get("shot_spec") or {}).get("elements") or []:
            for aid in el.get("assets") or []:
                a = assets.get(aid)
                if a is None:
                    continue
                led = read_ledger(ledger_path(scene_dir, aid))
                last = led[-1] if led else {}
                rows.append(
                    {
                        "camera": cam["id"],
                        "element": el.get("id"),
                        "priority": el.get("priority", "P2"),
                        "asset": aid,
                        "has_refs": picked_turnaround(scene_dir, aid) is not None,
                        "features": len((a.get("breakdown") or {}).get("features") or []),
                        "iters": len(led),
                        "passed": bool((last.get("verdict") or {}).get("passed")),
                        "failed": list((last.get("features") or {}).get("failed") or []),
                    }
                )
    rows.sort(key=lambda r: (r["camera"], r["priority"], r["element"] or "", r["asset"]))
    return rows


# --------------------------------------------------------------------------- CLI


def _load(manifest_path: Path) -> tuple[dict[str, Any], Path]:
    return json.loads(manifest_path.read_text(encoding="utf-8")), manifest_path.resolve().parent


def _asset(manifest: dict[str, Any], aid: str) -> dict[str, Any]:
    for a in manifest.get("assets") or []:
        if a["id"] == aid:
            return a
    raise SystemExit(f"asset {aid!r} is not in the manifest")


def _print_report(report: dict[str, Any], entry: dict[str, Any] | None = None) -> None:
    v = report["verdict"]
    print(
        f"[ASSET-LOOP] {report['asset']}: {'PASS' if v['passed'] else 'FAIL'} "
        f"(target={v.get('target', 'refs' if v['has_refs'] else 'none')} "
        f"iou_ok={v['iou_ok']} parts_ok={v['parts_ok']} "
        f"features={v.get('features') or '-'} detail_ok={v['detail_ok']})"
    )
    for row in (report.get("features") or {}).get("rows") or []:
        mark = "ok  " if row["ok"] else "FAIL"
        print(f"  feature {mark} {row['name']:28s} {row['kind']:11s} {_short(row.get('measured'))}")
    for view, s in report["views"].items():
        mark = "" if view in ORTHO_VIEWS else " (advisory)"
        print(f"  {view:14s} IoU {s.get('iou', 0):.3f}{mark}")
    parts = report["parts"]
    if parts["checkable"]:
        print(f"  parts {parts['ok']}/{parts['checkable']} present")
    for item in parts["must_have"]:
        print(f"  [review] must have: {item}")
    if entry and entry.get("regression"):
        print(f"  !! {entry['regression']}")
    for f in report["fixes"][:8]:
        view = f" [{f['view']}]" if f["view"] else ""
        amount = f" - {f['amount']}" if f["amount"] else ""
        print(f"  fix {f['target']}{view}: {f['metric']}: {f['direction']}{amount}")
        if f.get("hint") and f["metric"] == "DETAIL_THIN_BEVEL":
            print(f"      {f['hint']}")


def cmd_run(args: argparse.Namespace) -> int:
    manifest, scene_dir = _load(args.manifest)
    asset = _asset(manifest, args.asset)
    blender = find_blender(args.blender)
    n, iter_dir = next_iter_dir(scene_dir, args.asset)
    iter_dir.mkdir(parents=True, exist_ok=True)
    cmd = [
        blender,
        "-b",
        "--factory-startup",
        "--python",
        str(ROOT / "tools" / "blender_asset_views.py"),
        "--",
        str(args.manifest.resolve()),
        args.asset,
        str(iter_dir),
    ]
    print(f"[ASSET-LOOP] EEVEE preview: {args.asset} iter {n} -> {_rel(iter_dir)}", flush=True)
    # Blender writes UTF-8 whatever the console code page is (cp936 on Chinese Windows).
    proc = subprocess.run(cmd, capture_output=True, encoding="utf-8", errors="replace")
    if not (iter_dir / "measure.json").is_file():
        sys.stderr.write(proc.stdout[-4000:] + proc.stderr[-4000:])
        return 2
    report = score_iteration(asset, iter_dir, picked_turnaround(scene_dir, args.asset))
    (iter_dir / "report.json").write_text(
        json.dumps({**report, "reference": _rel(report["reference"])}, indent=2), encoding="utf-8"
    )
    entry = append_ledger(scene_dir, report, args.note, n)
    _print_report(report, entry)
    return 0 if report["verdict"]["passed"] else 1


def cmd_score(args: argparse.Namespace) -> int:
    manifest, scene_dir = _load(args.manifest)
    asset = _asset(manifest, args.asset)
    sheet = args.reference or picked_turnaround(scene_dir, args.asset)
    report = score_iteration(asset, args.iter_dir, sheet)
    _print_report(report)
    if args.json:
        args.json.write_text(
            json.dumps({**report, "reference": _rel(report["reference"])}, indent=2),
            encoding="utf-8",
        )
    return 0 if report["verdict"]["passed"] else 1


def cmd_status(args: argparse.Namespace) -> int:
    manifest, scene_dir = _load(args.manifest)
    rows = loop_queue(manifest, scene_dir)
    if args.asset:
        for h in read_ledger(ledger_path(scene_dir, args.asset)):
            v = h["verdict"]
            print(
                f"iter {h['iter']:3d} {'PASS' if v['passed'] else 'fail'} "
                f"iou={v.get('mean_ortho_iou')} parts={h['parts'].get('ratio')} "
                f"findings={len(h['findings'])} {h['note']}"
                + (f"  !! {h['regression']}" if h.get("regression") else "")
            )
        return 0
    for r in rows[: args.limit]:
        print(
            f"{r['id']:44s} {str(r['tier']):6s} refs={'yes' if r['has_refs'] else 'no ':3s} "
            f"features={r['features']:2d} "
            f"iters={r['iters']:2d} {'PASS' if r['passed'] else ''}"
            + (f"  (split of {r['split_of']})" if r["split_of"] else "")
        )
    done = sum(r["passed"] for r in rows)
    targets = sum(1 for r in rows if r["has_refs"] or r["features"])
    print(
        f"{done}/{len(rows)} assets passed; {sum(r['has_refs'] for r in rows)} have refs, "
        f"{sum(1 for r in rows if r['features'])} have features, "
        f"{len(rows) - targets} have no target"
    )
    return 0


def cmd_targets(args: argparse.Namespace) -> int:
    manifest, scene_dir = _load(args.manifest)
    rows = shot_targets(manifest, scene_dir, args.camera)
    missing = 0
    for r in rows:
        target = "refs" if r["has_refs"] else ""
        target += ("+" if target else "") + f"{r['features']} feat" if r["features"] else ""
        if not target:
            target = "NO TARGET"
            missing += r["priority"] in ("P0", "P1")
        verdict_txt = "PASS" if r["passed"] else (f"iters={r['iters']}" if r["iters"] else "-")
        failed = f"  failing: {', '.join(r['failed'])}" if r["failed"] else ""
        print(
            f"{r['camera']:28s} {r['priority']} {str(r['element']):18s} {r['asset']:40s} "
            f"{target:12s} {verdict_txt}{failed}"
        )
    print(f"{missing} P0/P1 element asset(s) without an asset-loop target")
    return 1 if args.strict and missing else 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="asset_loop", description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("run", help="build + render + measure in Blender, score, append ledger")
    p.add_argument("manifest", type=Path)
    p.add_argument("--asset", required=True)
    p.add_argument("--note", default="")
    p.add_argument("--blender", help="Blender executable (default: BLENDER_BIN, then known paths)")
    p.set_defaults(func=cmd_run)
    p = sub.add_parser("score", help="score an existing iteration directory")
    p.add_argument("manifest", type=Path)
    p.add_argument("--asset", required=True)
    p.add_argument("--iter-dir", type=Path, required=True)
    p.add_argument("--reference", type=Path)
    p.add_argument("--json", type=Path)
    p.set_defaults(func=cmd_score)
    p = sub.add_parser("status", help="queue overview, or one asset's ledger")
    p.add_argument("manifest", type=Path)
    p.add_argument("--asset")
    p.add_argument("--limit", type=int, default=60)
    p.set_defaults(func=cmd_status)
    p = sub.add_parser("targets", help="shot elements -> assets: which have a loop target")
    p.add_argument("manifest", type=Path)
    p.add_argument("--camera")
    p.add_argument("--strict", action="store_true", help="exit 1 if a P0/P1 asset has none")
    p.set_defaults(func=cmd_targets)
    args = ap.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    sys.exit(main())
