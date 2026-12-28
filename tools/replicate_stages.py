"""Staged replication helpers (P5): per-stage preflight and shot_spec drafting.

Pure Python (no bpy), so both run on any machine in seconds, before a Blender run is spent:

* :func:`preflight` – what must already be true before a stage is worth rendering. Checks are
  cumulative: a ``material`` run also gets the blockout / primary / secondary checks.
* :func:`draft_shot_spec` – a first ``shot_spec`` for any camera of any scene, from the
  manifest alone (projected asset boxes → element regions, priorities and counts). It ignores
  occlusion and has no craft lists, so it is a draft for a human to edit, never final.

The stage order and pass lines live in :mod:`blender_lib.shot_fidelity` (``STAGES``).
"""

from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Any

from blender_lib.lighting_plan import plan_scene_lighting
from blender_lib.screen_budget import (
    NO_MISMATCH_COLLECTIONS,
    _dims,
    asset_placements,
    box_surface_samples,
    manifest_cameras,
    measure_points,
    screen_budget_report,
    to_world,
)
from blender_lib.shot_fidelity import STAGES

# Screen share (sqrt of on-frame box area / frame height) → element priority for drafts.
DRAFT_P0_SHARE = 0.15
DRAFT_P1_SHARE = 0.03
DRAFT_MIN_SHARE = 0.02
# A shot has a handful of anchors, not dozens: rank by share and cap each priority.
DRAFT_MAX_P0 = 5
DRAFT_MAX_P1 = 12
DRAFT_MAX_ELEMENTS = 30
# Backdrops (horizon collection, or a box covering most of the frame) never become anchors.
DRAFT_BACKDROP_AREA = 0.9


def find_camera(manifest: dict[str, Any], cam_id: str) -> dict[str, Any]:
    """The camera dict *inside* ``manifest`` (so edits write back), ``cameras`` or ``camera``."""
    for cam in manifest.get("cameras") or []:
        if cam.get("id") == cam_id:
            return cam
    if cam_id == "camera" and manifest.get("camera"):
        return manifest["camera"]
    known = [c["id"] for c in manifest_cameras(manifest)]
    raise SystemExit(f"camera {cam_id!r} not in manifest (known: {known})")


def _stage_at_least(stage: str, gate: str) -> bool:
    return STAGES.index(stage) >= STAGES.index(gate)


def _spec_assets(spec: dict[str, Any], priorities: tuple[str, ...]) -> list[str]:
    out: list[str] = []
    for el in spec.get("elements", []):
        if el.get("priority", "P1") in priorities:
            out.extend(a for a in el.get("assets", []) if a not in out)
    return out


# --------------------------------------------------------------------------- preflight


@lru_cache(maxsize=256)
def _piece_metrics(piece, params, roles, slots, families):
    """Only cache numbers for equivalent geometry and material assignments within a run."""
    from blender_lib.kits.measure import measure_piece

    return measure_piece(piece, json.loads(params), list(roles), list(slots), dict(families))[
        "metrics"
    ]


def kit_detail_findings(manifest, scene_dir, asset_ids):
    """Measure current kit geometry for the requested assets. Never grade a hand-edit by
    the generator it replaced. Those assets still need the standalone Blender audit."""
    from blender_lib.detail_metrics import evaluate_detail_budget, resolve_detail_budget
    from blender_lib.kits import plan_environments
    from blender_lib.kits.expand import build_py_state, render_build_py
    from blender_lib.kits.model import resolve_slots
    from blender_lib.lookdev_plan import slot_families

    assets = {
        a["id"]: a
        for a in manifest.get("assets", [])
        if a["id"] in asset_ids and a.get("generated_by")
    }
    if not assets:
        return {}
    envs = {env["id"]: env for env in manifest.get("environments", [])}
    families = slot_families(manifest, scene_dir)
    findings = {}
    for plan in plan_environments(manifest):
        env = envs.get(plan.environment)
        if not env:
            continue
        for part in plan.parts:
            aid = (env.get("asset_ids") or {}).get(part.part) or f"{plan.environment}_{part.part}"
            if aid not in assets:
                continue
            path = scene_dir / "assets" / aid / "build.py"
            slots = resolve_slots(env, part.roles)
            text = render_build_py(aid, plan.environment, plan.kit, part, slots)
            state = (
                build_py_state(path.read_text(encoding="utf-8"), text)
                if path.is_file()
                else "missing"
            )
            if state in ("missing", "stale"):
                findings[aid] = [f"KIT_STALE[{aid}]: {state} build.py, run kit-expand --write"]
                continue
            if state != "current":
                continue
            metrics = _piece_metrics(
                part.piece,
                json.dumps(part.params, sort_keys=True),
                tuple(part.roles),
                tuple(slots),
                tuple(sorted((slot, families[slot]) for slot in slots if slot in families)),
            )
            budget = resolve_detail_budget(assets[aid], manifest, family_map=families)
            issues = evaluate_detail_budget(metrics, budget, label=aid)
            if issues:
                findings[aid] = issues
    return findings


def preflight(
    manifest: dict[str, Any],
    scene_dir: Path,
    cam_id: str,
    stage: str,
    *,
    lookdev_plan: dict[str, Any] | None = None,
    texel: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Static checks for ``stage`` of ``cam_id``. ``passed`` is False on any ``error``.

    ``lookdev_plan`` / ``texel`` may be passed in (tests, or to reuse a computed plan); by
    default they are computed from the files on disk when the stage needs them.
    """
    if stage not in STAGES:
        raise ValueError(f"stage must be one of {list(STAGES)}, got {stage!r}")
    cam = find_camera(manifest, cam_id)
    spec = cam.get("shot_spec") or {}
    assets = {a["id"]: a for a in manifest.get("assets", [])}
    findings: list[dict[str, Any]] = []

    def add(level: str, code: str, msg: str, gate: str) -> None:
        findings.append({"level": level, "code": code, "gate": gate, "message": msg})

    # -- blockout: there is something to compare against, and the anchors exist.
    if not spec.get("elements"):
        add(
            "error",
            "NO_SHOT_SPEC",
            "camera has no shot_spec.elements: run `replicate init` and edit the draft",
            "blockout",
        )
    ref = cam.get("reference_image")
    if not ref:
        add("error", "NO_REFERENCE", "camera.reference_image is not set", "blockout")
    elif not (scene_dir / ref).is_file():
        add("error", "REFERENCE_NOT_FOUND", f"{ref} missing on disk", "blockout")
    for el in spec.get("elements", []):
        prio = el.get("priority", "P1")
        listed = el.get("assets", [])
        known = [a for a in listed if a in assets]
        if known:
            continue
        gate = "blockout" if prio == "P0" else "primary"
        level = "error" if _stage_at_least(stage, gate) else "warn"
        if prio == "P2":
            level = "warn"
        add(
            level,
            "ELEMENT_NO_ASSET",
            f"{prio} element {el.get('id')!r} has no manifest asset ({listed or 'none listed'})",
            gate,
        )
    reg_issue = [
        el.get("id")
        for el in spec.get("elements", [])
        if el.get("region") is not None
        and not (
            len(el["region"]) == 4
            and 0 <= el["region"][0] < el["region"][2] <= 1
            and 0 <= el["region"][1] < el["region"][3] <= 1
        )
    ]
    if reg_issue:
        msg = f"regions must be [x0,y0,x1,y1] in 0..1: {reg_issue}"
        add("error", "BAD_REGION", msg, "blockout")

    targets = (spec.get("lighting_targets") or {}).get("sun_regions") or {}
    if targets:
        from blender_lib.lighting_rig import sun_region_stats

        try:
            sun_region_stats([], targets)
        except (TypeError, KeyError, ValueError) as exc:
            add("error", "BAD_SUN_REGION", str(exc), "blockout")

    # -- blockout: environment kits are expanded and current (docs/ENV_KITS.md); otherwise the
    # probe would assemble walls / floors that no longer match environments[].
    if manifest.get("environments"):
        from blender_lib.kits.expand import kit_stale_issues

        for issue in kit_stale_issues(manifest, scene_dir):
            add(
                "error", issue.code, f"{issue} (run `manifest_tool kit-expand --write`)", "blockout"
            )

    # -- primary: P0/P1 assets are real models, not proxy boxes.
    if _stage_at_least(stage, "primary"):
        for aid in _spec_assets(spec, ("P0", "P1")):
            if aid not in assets:
                continue
            asset_dir = scene_dir / "assets" / aid
            if not ((asset_dir / "build.py").is_file() or (asset_dir / "asset.blend").is_file()):
                add(
                    "error",
                    "NOT_BUILT",
                    f"{aid}: no build.py / asset.blend, the probe would render a proxy box",
                    "primary",
                )

    # -- secondary: the declared tier is enough for this camera; textures are dense enough.
    if _stage_at_least(stage, "secondary"):
        spec_ids = set(_spec_assets(spec, ("P0", "P1", "P2")))
        report = screen_budget_report(manifest)
        for row in report["assets"]:
            if row["id"] in spec_ids and row.get("mismatch") == "under":
                add(
                    "error",
                    "TIER_UNDER",
                    f"{row['id']}: declared tier {row['declared_tier']!r} < screen-derived "
                    f"{row['derived_tier']!r} (share {row.get('max_share')}): raise the tier or "
                    "use tier 'auto' so the detail budget matches the camera",
                    "secondary",
                )
        if texel is None:
            from tools.detail_budget import audit_texel_density

            texel = audit_texel_density(manifest, scene_dir)
        level = "error" if _stage_at_least(stage, "material") else "warn"
        users = {r["texture"]: set(r["users"]) for r in texel.get("rows", [])}
        for msg in texel.get("findings", []):
            m = re.match(r"TEXEL_DENSITY_LOW\[([^\]]+)\]", msg)
            if m and users.get(m.group(1), set()) & spec_ids:
                add(level, "TEXEL_DENSITY_LOW", msg, "secondary")

    # -- material: the lookdev plan resolves without errors.
    if _stage_at_least(stage, "material"):
        if lookdev_plan is None:
            from blender_lib.lookdev_plan import load_lookdev_config, resolve_lookdev_plan

            try:
                config, _ = load_lookdev_config(manifest, scene_dir)
                lookdev_plan = resolve_lookdev_plan(manifest, scene_dir, config)
            except Exception as exc:  # schema / file errors are preflight errors, not crashes
                add("error", "LOOKDEV_PLAN", f"lookdev plan failed: {exc}", "material")
                lookdev_plan = {"issues": []}
        critical = set(_spec_assets(spec, ("P0", "P1")))
        for issue in lookdev_plan.get("issues", []):
            lvl = "error" if issue.get("level") == "error" else "warn"
            if issue.get("code") == "texture_soft" and critical.intersection(
                issue.get("assets", [])
            ):
                lvl = "error"
            msg = issue.get("message", "")
            if issue.get("excepted"):
                msg += f" [excepted: {issue['excepted']}]"
            add(lvl, f"LOOKDEV_{issue.get('code', 'issue')}", msg, "material")

        from blender_lib.lookdev_plan import material_assets

        for name, mat in lookdev_plan.get("materials", {}).items():
            if mat.get("flat_fallback") and mat.get("texture"):
                affected = critical.intersection(
                    material_assets(name, manifest, lookdev_plan.get("assign", []))
                )
                if affected:
                    add(
                        "error",
                        "FLAT_FALLBACK",
                        f"{name}: missing {mat['texture']} on {sorted(affected)}",
                        "material",
                    )

    # -- light: the sun / camera relation passes plan-lighting for this camera.
    if _stage_at_least(stage, "light"):
        shots = plan_scene_lighting(manifest).get("shots", [])
        for shot in shots:
            if shot.get("camera") != cam_id:
                continue
            for issue in shot.get("issues", []):
                hint = ""
                if shot.get("suggested_sun_rotation_deg") is not None:
                    hint = f" (suggested sun rotation {shot['suggested_sun_rotation_deg']}°)"
                add("error", "LIGHTING_PLAN", issue + hint, "light")

    errors = [f for f in findings if f["level"] == "error"]
    return {
        "camera": cam_id,
        "stage": stage,
        "passed": not errors,
        "errors": len(errors),
        "warnings": len(findings) - len(errors),
        "findings": findings,
    }


# --------------------------------------------------------------------------- init (draft)


def _element_id(aid: str) -> str:
    eid = re.sub(r"[^a-z0-9_]", "_", aid.lower()).strip("_")
    if not eid or not eid[0].isalpha():
        eid = f"el_{eid}"
    return eid[:64] if len(eid) > 1 else f"{eid}_el"


def draft_shot_spec(
    manifest: dict[str, Any],
    cam_id: str,
    *,
    min_share: float = DRAFT_MIN_SHARE,
    max_elements: int = DRAFT_MAX_ELEMENTS,
) -> dict[str, Any]:
    """Project every asset placement into ``cam_id`` and turn the visible ones into elements.

    Returns ``{"camera", "notes", "shot_spec"}``; only ``shot_spec`` goes into the manifest.
    """
    cams = {c["id"]: c for c in manifest_cameras(manifest)}
    if cam_id not in cams:
        raise SystemExit(f"camera {cam_id!r} not in manifest (known: {sorted(cams)})")
    cam = cams[cam_id]
    placements = asset_placements(manifest)
    elements: list[dict[str, Any]] = []
    skipped_small: list[str] = []
    for asset in manifest.get("assets", []):
        aid = asset["id"]
        local = box_surface_samples(_dims(asset))
        boxes, shares = [], []
        for pl in placements.get(aid, []):
            m = measure_points(
                to_world(local, pl["location_m"], pl["rotation_deg"], pl["scale"]), cam
            )
            if m:
                boxes.append(m["box_norm"])
                shares.append(m["share"])
        if not boxes:
            continue
        share = max(shares)
        if share < min_share:
            skipped_small.append(aid)
            continue
        region = [
            min(b[0] for b in boxes),
            min(b[1] for b in boxes),
            max(b[2] for b in boxes),
            max(b[3] for b in boxes),
        ]
        el: dict[str, Any] = {
            "id": _element_id(aid),
            "label": asset.get("name") or aid,
            "priority": "P2",
            "kind": "cluster" if len(boxes) > 1 else "object",
            "assets": [aid],
            "region": [round(v, 3) for v in region],
            "craft": [],
        }
        if len(boxes) > 1:
            el["min_count"] = len(boxes)
        area = (region[2] - region[0]) * (region[3] - region[1])
        el["_backdrop"] = (
            asset.get("collection") in NO_MISMATCH_COLLECTIONS or area >= DRAFT_BACKDROP_AREA
        )
        if el["_backdrop"]:
            el["kind"] = "surface"
        el["_share"] = share
        elements.append(el)
    elements.sort(key=lambda e: -e["_share"])
    dropped = [e["assets"][0] for e in elements[max_elements:]]
    elements = elements[:max_elements]
    n_p0 = n_p1 = 0
    for el in elements:
        share, backdrop = el.pop("_share"), el.pop("_backdrop")
        if backdrop:
            continue
        if share > DRAFT_P0_SHARE and n_p0 < DRAFT_MAX_P0:
            el["priority"], n_p0 = "P0", n_p0 + 1
        elif share > DRAFT_P1_SHARE and n_p1 < DRAFT_MAX_P1:
            el["priority"], n_p1 = "P1", n_p1 + 1
    elements.sort(key=lambda e: e["priority"])  # stable: by share within each priority
    spec: dict[str, Any] = {
        "summary": f"DRAFT for {cam_id}: generated from manifest placements, edit before use",
        "design_notes": [],
        "elements": elements,
    }
    notes = [
        "Regions come from projected bounding boxes and ignore occlusion: check each one on "
        "the reference image and tighten it to what is actually visible.",
        f"Priorities follow screen share (P0 > {DRAFT_P0_SHARE:.0%}, at most {DRAFT_MAX_P0}; "
        f"P1 > {DRAFT_P1_SHARE:.0%}, at most {DRAFT_MAX_P1}; else P2): re-rank by what the "
        "reference is about, not by size alone. Backdrops (horizon collection or covering "
        f"≥ {DRAFT_BACKDROP_AREA:.0%} of the frame) stay P2.",
        "craft lists are empty: fill them for every P0/P1 element (spec-check warns NO_CRAFT).",
        "Scatter systems (grass, leaves, weeds) are not listed: add them as P2 clusters if the "
        "reference shows them.",
        f"{len(skipped_small)} visible asset(s) under {min_share:.0%} screen share were left "
        "out" + (f": {', '.join(skipped_small[:12])}" if skipped_small else ""),
    ]
    if dropped:
        notes.append(
            f"{len(dropped)} more visible asset(s) beyond the first {max_elements} were left "
            f"out: {', '.join(dropped[:12])}{' …' if len(dropped) > 12 else ''}"
        )
    if not cam.get("reference_image"):
        notes.insert(0, "camera has no reference_image: set it before scoring")
    return {"camera": cam_id, "notes": notes, "shot_spec": spec}
