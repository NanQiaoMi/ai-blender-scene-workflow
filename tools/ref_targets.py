"""Clay-conditioned shot targets: draft jobs, prescreen candidates, pick one (pure Python).

Quality-first flow (docs/REPLICATION_LOOP.md §target candidates):

1. The render machine renders the clay frame of each camera (``refs/_layout/<Cam>_clay.png``,
   ``blender_shot_probe.py --mode clay``).
2. ``draft_target_jobs`` writes ``refs/target_jobs.json``: one gpt-image *edit* job per camera with
   the clay frame (composition) + the style reference (palette / light), expanded into N variants
   by ``batch_image_gen`` (``refs/targets/<Cam>__t<v>__v<i>.png``).
3. ``prescreen_candidates`` scores every variant against the clay frame (structure, greyness,
   blur, tone vs. the style ref), drops obvious failures and writes a contact sheet.
4. The user picks one; ``pick_reference`` copies it to ``refs/targets/<Cam>__t<v>.png`` (never
   overwriting a picked target) and makes it the camera's ``reference_image``. The previous
   reference stays as ``style_reference_image``.

Nothing here calls the image API; the jobs file runs on the render machine.
"""

from __future__ import annotations

import json
import math
import os
import shutil
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

from blender_lib.shot_fidelity import prepare_pair, structure_similarity
from blender_lib.tone_stats import compare_lighting_stats, tone_stats
from tools.compare_sheet import create_grid
from tools.scene_qa import analyze_roi_sharpness, load_srgb_array

JOBS_NAME = "target_jobs.json"
DEFAULT_VARIANTS = 6
DEFAULT_KEEP = 0.5
WEAK_CELL = 0.25
GREY_SPREAD = 0.04
BLUR_MIN_LAPLACIAN = 18.0
# Sheet + prescreen JSON travel back to the dev machine with the kept candidates (committed).
REVIEW_DIR = "refs/targets/_review"
JOB_DEFAULTS = {"quality": "high", "input_fidelity": "high"}


# --------------------------------------------------------------------------- naming


def clay_path(cam_id: str) -> str:
    """Scene-relative clay frame written by ``blender_shot_probe.py --render``."""
    return f"refs/_layout/{cam_id}_clay.png"


def target_path(cam_id: str, version: int) -> str:
    """Scene-relative picked target of ``version``."""
    return f"refs/targets/{cam_id}__t{version}.png"


def candidate_path(cam_id: str, version: int, index: int) -> str:
    """Scene-relative candidate ``index`` (1-based), matching ``batch_image_gen.variant_path``."""
    return f"refs/targets/{cam_id}__t{version}__v{index}.png"


def job_id(cam_id: str, version: int) -> str:
    return f"{cam_id}__t{version}"


def is_target(path: str | None) -> bool:
    return bool(path) and Path(str(path)).as_posix().startswith("refs/targets/")


def _refs_rel(scene_rel: str) -> str:
    """Scene-relative path -> path relative to ``refs/`` (where the jobs file lives)."""
    return Path(os.path.relpath(scene_rel, "refs")).as_posix()


# --------------------------------------------------------------------------- drafting


def picked_version(cam: dict[str, Any]) -> int | None:
    pick = cam.get("reference_pick") or {}
    v = pick.get("target_version")
    return int(v) if isinstance(v, int) else None


def latest_candidate_version(scene_dir: Path, cam_id: str) -> int | None:
    """Highest ``t<v>`` that has candidate files on disk (what the user is reviewing now)."""
    versions = set()
    for p in (scene_dir / "refs" / "targets").glob(f"{cam_id}__t*__v*.png"):
        mid = p.stem[len(cam_id) + 3 :].split("__v")[0]
        if mid.isdigit():
            versions.add(int(mid))
    return max(versions) if versions else None


def job_style(scene_dir: Path, cam_id: str, version: int) -> str | None:
    """Style ref (scene-relative) the target job of ``version`` was generated with, if known."""
    jf = scene_dir / "refs" / JOBS_NAME
    if not jf.is_file():
        return None
    try:
        doc = json.loads(jf.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    for job in doc.get("jobs", []):
        refs = job.get("refs") or []
        if job.get("id") == job_id(cam_id, version) and len(refs) > 1:
            return Path("refs", refs[1]).as_posix()
    return None


def style_reference(manifest: dict[str, Any], cam: dict[str, Any]) -> str | None:
    """Style anchor: explicit style ref -> current ref if it is not a target -> master concept."""
    if cam.get("style_reference_image"):
        return cam["style_reference_image"]
    ref = cam.get("reference_image")
    if ref and not is_target(ref):
        return ref
    return manifest.get("master_concept")


def size_for(cam: dict[str, Any]) -> str:
    """Closest gpt-image size to the camera aspect (candidates get centre-cropped later)."""
    w, h = (cam.get("resolution") or [1536, 1024])[:2]
    aspect = w / h
    if aspect > 1.15:
        return "1536x1024"
    if aspect < 1 / 1.15:
        return "1024x1536"
    return "1024x1024"


def find_existing_prompt(refs_dir: Path, cam_id: str) -> tuple[str, str, str | None] | None:
    """Reuse a hand-written prompt from another jobs file whose first ref is this clay frame.

    Returns ``(prompt, source, style)``: ``style`` is that job's second ref (scene-relative), the
    anchor the prompt was written against, or None.
    """
    want = _refs_rel(clay_path(cam_id))
    for jf in sorted(refs_dir.glob("*_jobs.json")):
        if jf.name == JOBS_NAME:
            continue
        try:
            doc = json.loads(jf.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        for job in doc.get("jobs", []) if isinstance(doc, dict) else []:
            refs = job.get("refs") or []
            first = Path(refs[0]).as_posix() if refs else None
            if job.get("mode") == "edit" and first == want and job.get("prompt"):
                style = Path("refs", refs[1]).as_posix() if len(refs) > 1 else None
                return job["prompt"], f"{jf.name}:{job.get('id')}", style
    return None


def generic_prompt(manifest: dict[str, Any], cam: dict[str, Any], has_style: bool) -> str:
    """Template prompt built from the manifest when no hand-written prompt exists."""
    style = manifest.get("style") or {}
    spec = cam.get("shot_spec") or {}
    parts = [
        "The first attached image is a grey clay render of our 3D scene from the exact film "
        "camera: keep its camera position, horizon line, perspective and the position, size and "
        "silhouette of every object exactly where they are; do not add, remove or move objects.",
    ]
    if has_style:
        parts.append(
            "The second attached image is the strict style, palette and lighting anchor; match "
            "its materials, colour grading and light quality, not its composition."
        )
    parts.append(
        "Turn the clay render into a finished cinematic, physically lit 3D film frame with "
        "rich real-world material detail and wear."
    )
    if style.get("art_direction"):
        parts.append(f"Art direction: {style['art_direction']}.")
    if style.get("time_of_day") or style.get("weather"):
        tod = ", ".join(str(style[k]) for k in ("time_of_day", "weather") if style.get(k))
        parts.append(f"Time and weather: {tod}.")
    if spec.get("summary"):
        parts.append(f"Shot: {spec['summary']}.")
    labels = [
        str(el.get("label"))
        for el in spec.get("elements", [])
        if el.get("priority") in ("P0", "P1") and el.get("label")
    ]
    if labels:
        parts.append("Must read clearly: " + "; ".join(labels) + ".")
    lt = spec.get("lighting_targets") or {}
    light = [str(lt[k]) for k in ("key_direction", "key_color", "mood") if lt.get(k)]
    if light:
        parts.append("Lighting: " + "; ".join(light) + ".")
    parts.append("Zero people, no readable modern text, no logos, no watermarks.")
    return " ".join(parts)


def draft_target_jobs(
    manifest: dict[str, Any],
    scene_dir: Path,
    *,
    cameras: list[str] | None = None,
    new_version: bool = False,
    variants: int = DEFAULT_VARIANTS,
    existing: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Return ``{"doc": jobs_file_dict, "cameras": [...summary rows...]}``.

    Existing jobs with the same id keep their (possibly hand-edited) prompt and variants. Cameras
    without a clay frame on disk are reported (``status: no_clay``) and left out of the doc.
    """
    refs_dir = scene_dir / "refs"
    old_jobs = {j.get("id"): j for j in (existing or {}).get("jobs", [])}
    keep_ids = set(old_jobs)
    jobs: list[dict[str, Any]] = []
    rows: list[dict[str, Any]] = []
    for cam in manifest.get("cameras", []):
        cid = cam["id"]
        if cameras and cid not in cameras:
            continue
        picked = picked_version(cam)
        version = (picked or 0) + 1 if new_version or picked is None else picked
        jid = job_id(cid, version)
        row: dict[str, Any] = {"camera": cid, "job": jid, "version": version}
        clay = clay_path(cid)
        if not (scene_dir / clay).is_file():
            rows.append({**row, "status": "no_clay", "clay": clay})
            continue
        if picked is not None and version == picked and not new_version:
            rows.append({**row, "status": "picked"})
            continue
        old = old_jobs.get(jid)
        reuse = None if old and old.get("prompt") else find_existing_prompt(refs_dir, cid)
        style = cam.get("style_reference_image") or (reuse[2] if reuse else None)
        style = style or style_reference(manifest, cam)
        if style and not (scene_dir / style).is_file():
            style = None
        refs = [_refs_rel(clay)] + ([_refs_rel(style)] if style else [])
        if old and old.get("prompt"):
            prompt, source = old["prompt"], "kept"
            refs = list(old.get("refs") or refs)
            style = Path("refs", refs[1]).as_posix() if len(refs) > 1 else None
        elif reuse:
            prompt, source = reuse[0], reuse[1]
        else:
            prompt, source = generic_prompt(manifest, cam, bool(style)), "template"
        job = {
            "id": jid,
            "mode": "edit",
            "refs": refs,
            "out": _refs_rel(target_path(cid, version)),
            "size": size_for(cam),
            "variants": int(old.get("variants", variants)) if old else variants,
            "prompt": prompt,
        }
        jobs.append(job)
        keep_ids.discard(jid)
        have = sum(
            1
            for i in range(1, job["variants"] + 1)
            if (scene_dir / candidate_path(cid, version, i)).is_file()
        )
        rows.append(
            {
                **row,
                "status": "ready",
                "style": style,
                "prompt_source": source,
                "variants": job["variants"],
                "on_disk": have,
            }
        )
    # Jobs for cameras not drafted this time (other --camera selection) are preserved verbatim.
    preserved = [
        old_jobs[i] for i in old_jobs if i in keep_ids and i not in {j["id"] for j in jobs}
    ]
    doc = {"defaults": dict(JOB_DEFAULTS), "jobs": preserved + jobs}
    return {"doc": doc, "cameras": rows}


def summarize(rows: list[dict[str, Any]]) -> list[str]:
    """Human batch summary: what will be called, what is missing."""
    lines: list[str] = []
    to_call = 0
    for r in rows:
        st = r["status"]
        if st == "ready":
            n = r["variants"] - r["on_disk"]
            to_call += max(0, n)
            lines.append(
                f"  {r['job']:<40} variants={r['variants']} on_disk={r['on_disk']} "
                f"prompt={r['prompt_source']} style={r['style'] or '-'}"
            )
        elif st == "no_clay":
            lines.append(f"  {r['job']:<40} [skip] clay frame missing: {r['clay']}")
        else:
            lines.append(f"  {r['job']:<40} [skip] already picked (use --new-version)")
    lines.append(f"  image calls <= {to_call}")
    return lines


# --------------------------------------------------------------------------- prescreen


def crop_to_aspect(img: Image.Image, aspect: float) -> Image.Image:
    """Centre-crop ``img`` to width/height ``aspect`` (no-op within 0.5 %)."""
    w, h = img.size
    cur = w / h
    if abs(cur - aspect) / aspect < 0.005:
        return img
    if cur > aspect:
        nw = int(round(h * aspect))
        x0 = (w - nw) // 2
        return img.crop((x0, 0, x0 + nw, h))
    nh = int(round(w / aspect))
    y0 = (h - nh) // 2
    return img.crop((0, y0, w, y0 + nh))


def _load_cropped(path: Path, aspect: float) -> np.ndarray:
    with Image.open(path) as im:
        return np.asarray(crop_to_aspect(im.convert("RGB"), aspect), dtype=np.float32) / 255.0


def score_candidate(clay: np.ndarray, cand: np.ndarray, style_stats: dict | None) -> dict:
    """Structure vs. the clay frame + reject flags. ``cand`` must already match the clay aspect."""
    a, b, info = prepare_pair(clay, cand)
    st = structure_similarity(a, b)
    cells = np.asarray(st["cells"], dtype=np.float32)
    weak = float((cells < WEAK_CELL).mean()) if cells.size else 1.0
    spread = float((cand.max(axis=2) - cand.min(axis=2)).mean())
    flags: list[str] = []
    if info["aspect_mismatch"]:
        flags.append("ASPECT")
    if spread < GREY_SPREAD:
        flags.append("GREY")
    tone_issues: list[str] = []
    if style_stats is not None:
        tone_issues = compare_lighting_stats(style_stats, tone_stats(cand)).get("issues", [])
    rank = st["score"] - 0.25 * weak - 0.05 * len(tone_issues)
    return {
        "structure": st["score"],
        "weak_cells": round(weak, 3),
        "colour_spread": round(spread, 4),
        "tone_issues": tone_issues,
        "flags": flags,
        "rank_score": round(rank, 4),
    }


def prescreen_candidates(
    scene_dir: Path,
    cam: dict[str, Any],
    manifest: dict[str, Any],
    *,
    version: int,
    keep: float = DEFAULT_KEEP,
    out_dir: Path | None = None,
) -> dict[str, Any]:
    """Score every on-disk candidate, keep the best ``ceil(n * keep)`` and write a contact sheet."""
    cid = cam["id"]
    clay_file = scene_dir / clay_path(cid)
    if not clay_file.is_file():
        raise FileNotFoundError(f"clay frame missing: {clay_file}")
    with Image.open(clay_file) as im:
        aspect = im.width / im.height
    clay = load_srgb_array(clay_file)
    style = job_style(scene_dir, cid, version) or style_reference(manifest, cam)
    style_file = scene_dir / style if style else None
    style_stats = None
    if style_file is not None and style_file.is_file():
        style_stats = tone_stats(_load_cropped(style_file, aspect))
    else:
        style_file = None

    target_dir = scene_dir / "refs" / "targets"
    prefix = f"{cid}__t{version}__v"
    files = sorted(
        target_dir.glob(f"{prefix}*.png"),
        key=lambda p: int(p.stem[len(prefix) :]) if p.stem[len(prefix) :].isdigit() else 10**6,
    )
    files = [p for p in files if p.stem[len(prefix) :].isdigit()]
    if not files:
        raise FileNotFoundError(f"no candidates {prefix}*.png in {target_dir}")

    rows: list[dict[str, Any]] = []
    for p in files:
        cand = _load_cropped(p, aspect)
        row = {"variant": int(p.stem[len(prefix) :]), "path": p.relative_to(scene_dir).as_posix()}
        row.update(score_candidate(clay, cand, style_stats))
        sharp = analyze_roi_sharpness(p, min_laplacian_var=BLUR_MIN_LAPLACIAN)
        if not sharp["passed"]:
            row["flags"].append("BLURRY")
        rows.append(row)

    ok = sorted((r for r in rows if not r["flags"]), key=lambda r: -r["rank_score"])
    n_keep = min(len(ok), max(1, math.ceil(len(rows) * keep))) if ok else 0
    kept = ok[:n_keep]
    for i, r in enumerate(kept, 1):
        r["rank"] = i

    out = out_dir or (scene_dir / REVIEW_DIR)
    out.mkdir(parents=True, exist_ok=True)
    sheet_paths = [clay_file] + ([style_file] if style_file else [])
    labels = ["clay (composition)"] + (["style ref"] if style_file else [])
    for r in kept:
        sheet_paths.append(scene_dir / r["path"])
        labels.append(f"v{r['variant']} #{r['rank']} struct {r['structure']:.3f}")
    sheet = create_grid(
        sheet_paths,
        out / f"{cid}__t{version}_candidates.png",
        cols=3,
        labels=labels,
        cell_size=(768, int(round(768 / aspect))),
    )
    result = {
        "camera": cid,
        "version": version,
        "clay": clay_path(cid),
        "style": style,
        "keep": keep,
        "candidates": rows,
        "kept": [r["variant"] for r in kept],
        "rejected": {str(r["variant"]): r["flags"] for r in rows if r["flags"]},
        "sheet": sheet.relative_to(scene_dir).as_posix()
        if sheet.is_relative_to(scene_dir)
        else str(sheet),
    }
    (out / f"{cid}__t{version}_prescreen.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return result


# --------------------------------------------------------------------------- pick


def pick_reference(
    manifest: dict[str, Any],
    scene_dir: Path,
    cam_id: str,
    *,
    variant: int,
    version: int,
    force: bool = False,
    prescreen: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Make candidate ``variant`` the camera's scoring target. Mutates ``manifest`` in place.

    Refuses to overwrite an existing picked target file unless ``force``. The candidate is
    centre-cropped to the camera aspect so the scorecard never sees an aspect mismatch.
    """
    cam = next((c for c in manifest.get("cameras", []) if c.get("id") == cam_id), None)
    if cam is None:
        raise KeyError(f"camera {cam_id} not in manifest")
    src = scene_dir / candidate_path(cam_id, version, variant)
    if not src.is_file():
        raise FileNotFoundError(f"candidate missing: {src}")
    dst_rel = target_path(cam_id, version)
    dst = scene_dir / dst_rel
    if dst.exists() and not force:
        raise FileExistsError(f"{dst_rel} already picked; use a new version or --force")

    w, h = (cam.get("resolution") or [1536, 1024])[:2]
    with Image.open(src) as im:
        img = crop_to_aspect(im.convert("RGB"), w / h)
        cropped = img.size != im.size
        dst.parent.mkdir(parents=True, exist_ok=True)
        if cropped:
            img.save(dst)
        else:
            shutil.copyfile(src, dst)

    previous = cam.get("reference_image")
    if not cam.get("style_reference_image") and previous and not is_target(previous):
        cam["style_reference_image"] = previous
    cam["reference_image"] = dst_rel
    pick: dict[str, Any] = {
        "target_version": version,
        "variant": variant,
        "previous_reference": previous,
        "cropped": cropped,
    }
    if prescreen:
        row = next((r for r in prescreen.get("candidates", []) if r["variant"] == variant), None)
        pick["candidates"] = len(prescreen.get("candidates", []))
        if row:
            pick["structure"] = row["structure"]
    cam["reference_pick"] = pick

    notes: list[str] = []
    spec = cam.get("shot_spec")
    if isinstance(spec, dict):
        if spec.get("camera_match"):
            spec["camera_match_previous"] = spec.pop("camera_match")
            notes.append(
                "shot_spec.camera_match moved to camera_match_previous (its pixel coordinates "
                "belong to the old reference): re-annotate on the new target if needed"
            )
        notes.append(
            "re-check shot_spec element regions on the new target, then set "
            f'shot_spec.regions_reviewed_for = "{dst_rel}"'
        )
    return {"camera": cam_id, "target": dst_rel, "pick": pick, "notes": notes}
