"""Zone style plates + per-asset reference packs from the `prompts/` templates (pure Python).

D3 of the anti box-world plan. Every image job here is compiled from the real templates in
``prompts/`` (not a one-line prompt in code) and filled from the manifest: names, real-world
size, material slots, sub-parts, split part kind, zone and scene style.

* **Zone style plates** (``refs/zones/<zone>/``) per zone: a mood view (00b template A), a
  material & weathering board (00b D) and close-ups of the zone's typical components (02).
* **Asset packs** (``refs/assets/<id>/``) for every asset that is hero / mid tier (declared or
  derived from the cameras) or covers at least ``min_share`` of a frame in any camera
  (:mod:`blender_lib.screen_budget`): isolated front colour on a plain background (01 A / 01b
  A1), a 4-view clay turnaround (01 B, or 01 C with pivots), 2–4 detail close-ups (02) and a
  material board (00b D).

Naming follows the Q0 target convention: a job's ``out`` is the *picked* file
``<kind>__t<v>.png``; ``batch_image_gen`` writes ``variants`` candidates ``<kind>__t<v>__v<i>.png``.
A picked file is never overwritten: its job is left out of the jobs file (``--new-version``
drafts ``t<v+1>``).

After the batch run, :func:`prescreen_packs` scores the candidates, **auto-picks** the best
unflagged one per job (user decision 2026-12-08: auto-pick + one contact sheet per zone instead
of hand-picking every image), and writes one contact sheet per zone to ``refs/_review/packs/``.
:func:`pick_pack` overrides an auto-pick; a user pick needs ``--force`` to be replaced.

Nothing here calls the image API; jobs run on the render machine
(docs/RENDER_MACHINE_TESTING.md R23).
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import shutil
import sys
from collections import Counter
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

from blender_lib.screen_budget import TIER_RANK, screen_budget_report

ROOT = Path(__file__).resolve().parent.parent
PROMPTS_DIR = ROOT / "prompts"
DEFAULT_VARIANTS = 4
HERO_PRIMARY_KINDS = frozenset({"isolated_color", "clay_turnaround", "subpart_exploded"})
ZONE_PRIMARY_KINDS = frozenset({"mood", "material_board"})
DEFAULT_MIN_SHARE = 0.05


def resolve_variants(
    kind: str,
    *,
    tier: str | None = None,
    is_zone: bool = False,
    override: int | None = None,
) -> int:
    """Tiered candidate count: zone/hero primary views get 2, all others get 1."""
    if override is not None:
        return int(override)
    if is_zone:
        return 2 if kind in ZONE_PRIMARY_KINDS else 1
    if tier == "hero" and kind in HERO_PRIMARY_KINDS:
        return 2
    return 1


ZONE_JOBS = "zone_plate_jobs.json"
ASSET_JOBS = "asset_pack_jobs.json"
REVIEW_DIR = "refs/_review/packs"
PICKS_FILE = "picks.json"
JOB_DEFAULTS = {"quality": "high", "input_fidelity": "high", "candidate_suffix": True}
SCENE_ZONE = "scene"  # pseudo zone for scenes without `zones` / assets without a zone

# prescreen thresholds
BLUR_MIN_LAPLACIAN = 18.0
GREY_SPREAD = 0.04  # colour image that came back grey
CLAY_MAX_SPREAD = 0.10  # clay sheet that came back coloured
BUSY_BORDER_STD = 0.12  # isolated object not on a plain background


# --------------------------------------------------------------------------- templates


class MissingField(KeyError):
    pass


class _Strict(dict):
    def __missing__(self, key: str) -> str:
        raise MissingField(key)


_HEAD = re.compile(r"^#{2,3}\s+(?:模板\s*([A-Z][0-9]?)|([A-Z][0-9])\.)")


def load_templates(prompts_dir: Path = PROMPTS_DIR) -> dict[str, str]:
    """``{"<file prefix>.<label>": text}`` for every ```` ```text ```` block in ``prompts/*.md``.

    The prefix is the file name up to the first ``_`` (``00b``, ``01``...); the label is the
    ``模板 X`` / ``### A1.`` heading the block sits under, or ``main`` when there is none.
    """
    out: dict[str, str] = {}
    for md in sorted(prompts_dir.glob("*.md")):
        prefix = md.stem.split("_", 1)[0]
        label = "main"
        block: list[str] | None = None
        for line in md.read_text(encoding="utf-8").splitlines():
            if block is not None:
                if line.strip() == "```":
                    out[f"{prefix}.{label}"] = "\n".join(block).strip()
                    block = None
                else:
                    block.append(line)
                continue
            m = _HEAD.match(line)
            if m:
                label = m.group(1) or m.group(2)
            elif line.strip() == "```text":
                block = []
    return out


_TEMPLATES: dict[str, str] | None = None


def template(key: str) -> str:
    global _TEMPLATES
    if _TEMPLATES is None:
        _TEMPLATES = load_templates()
    if key not in _TEMPLATES:
        raise KeyError(f"prompt template {key!r} not found in {PROMPTS_DIR}")
    return _TEMPLATES[key]


def compile_prompt(key: str, fields: dict[str, Any], facts: list[str] | None = None) -> str:
    """Fill template ``key`` (every placeholder must be given) and append a scene-facts block."""
    try:
        text = template(key).format_map(_Strict({k: str(v) for k, v in fields.items()}))
    except MissingField as exc:
        raise KeyError(f"template {key} needs field {exc.args[0]!r}") from None
    lines = [f"- {f}" for f in (facts or []) if f]
    if lines:
        text += "\n\nScene facts (from scene_manifest.json, keep consistent):\n" + "\n".join(lines)
    return text


# --------------------------------------------------------------------------- manifest facts

_SLOT_WORDS = (
    ("BRICK", "weathered red brick with recessed lime mortar joints"),
    ("ROOF", "fired clay roof tiles with lichen and soot streaks"),
    ("TILE", "fired clay roof tiles with lichen and soot streaks"),
    ("PLASTER", "aged lime plaster with hairline cracks and damp stains"),
    ("STUCCO", "warm painted stucco with flaking edges"),
    ("CONCRETE", "aged cast concrete with formwork marks and rain streaks"),
    ("DADO", "green enamel paint on steel/timber with chipped edges"),
    ("CHALK", "dark slate / unlit glass surface"),
    ("GLASS", "clear glass with dust film and putty beads"),
    ("WOOD", "weathered painted timber with grain and worn edges"),
    ("IRON", "painted iron with rust bloom at joints"),
    ("METAL", "galvanised sheet metal with white rust"),
    ("FABRIC", "sun-faded cotton canvas with soft folds"),
    ("CURTAIN", "sun-faded cotton canvas with soft folds"),
    ("FOLIAGE", "leafy green foliage"),
    ("LEAF", "leafy green foliage"),
    ("STONE", "rough granite / bluestone with chipped arrises"),
)

KIND_REGIONS: dict[str, tuple[str, ...]] = {
    "window": ("sill_drip_edge_and_reveal_depth", "frame_mullion_joints", "lintel_wall_junction"),
    "door": ("hinge_latch_and_leaf_panels", "threshold_step_and_jamb_reveal"),
    "shopfront": ("shutter_or_glazing_frame_joints", "counter_riser_and_sill"),
    "roof": ("eaves_rafter_tails_and_tile_overhang", "ridge_roll_and_verge_trim", "tile_rib_rows"),
    "gutter": ("gutter_bracket_and_joint", "downpipe_shoe_and_wall_clip"),
    "sign": ("board_edge_frame_and_fixings", "weathered_paint_surface"),
    "balcony": ("corbel_brackets_under_slab", "rail_balusters_and_parapet_coping"),
    "awning": ("strut_brackets_and_wall_fixing", "sheet_edge_and_ribs"),
    "showcase": ("frame_corner_joints_and_glass_beads", "poster_panel_and_lamp"),
    "fixture": ("supports_and_base_fixings", "body_seams_and_rim"),
}
COLLECTION_REGIONS: dict[str, tuple[str, ...]] = {
    "01_Architecture": (
        "window_reveal_and_sill",
        "roof_eaves_and_gutter",
        "plinth_grounding_and_steps",
        "door_frame_and_threshold",
    ),
    "02_Hero": ("primary_joints_and_fasteners", "edge_wear_and_surface_finish", "base_and_feet"),
    "03_Props": ("primary_joints_and_fasteners", "edge_wear_and_surface_finish", "base_and_feet"),
    "04_Foliage": ("bark_and_branch_fork", "leaf_cluster_silhouette", "root_flare_and_ground"),
    "07_Horizon": ("roofline_silhouette", "facade_rhythm_and_openings"),
}
CLOSEUPS_BY_TIER = {"hero": 4, "mid": 3}


def slot_words(slot: str) -> str:
    for key, words in _SLOT_WORDS:
        if key in slot:
            return words
    return slot.removeprefix("SLOT_").replace("_", " ").lower()


def _slug(text: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")
    return s[:40] or "region"


def _dims_text(asset: dict[str, Any]) -> str:
    d = asset.get("dimensions_m") or {}
    w, dp, h = (d.get(k, 0) for k in ("width_x", "depth_y", "height_z"))
    return f"{w:g} m wide x {dp:g} m deep x {h:g} m tall"


def asset_facts(asset: dict[str, Any], manifest: dict[str, Any]) -> list[str]:
    """Manifest-derived craft notes appended to every asset prompt."""
    style = manifest.get("style") or {}
    facts = [f"Real-world size: {_dims_text(asset)}; front faces the viewer (-Y)."]
    slots = list(dict.fromkeys(asset.get("material_slots") or []))
    if slots:
        facts.append("Materials: " + "; ".join(slot_words(s) for s in slots[:6]) + ".")
    subs = [sp["name"] for sp in asset.get("subparts") or [] if sp.get("name")]
    if subs:
        facts.append("Construction parts: " + ", ".join(subs) + ".")
    bd = asset.get("breakdown") or {}
    if bd.get("must_have"):
        facts.append("Must show: " + "; ".join(bd["must_have"]) + ".")
    if asset.get("split_of"):
        facts.append(
            f"This is ONE {asset.get('split_kind', 'part')} unit split out of a larger building; "
            "show only this unit, not the whole facade."
        )
    if style.get("art_direction"):
        facts.append(f"Era and style: {style['art_direction']}.")
    if style.get("palette"):
        facts.append("Palette anchors: " + ", ".join(style["palette"][:6]) + ".")
    facts.append("Avoid flat unweathered blocks: real reveals, bevels, overlaps, fixings and wear.")
    return facts


def detail_regions(asset: dict[str, Any], tier: str) -> list[str]:
    n = CLOSEUPS_BY_TIER.get(tier, 2)
    regions = list(asset.get("detail_regions") or [])
    regions += list(KIND_REGIONS.get(str(asset.get("split_kind")), ()))
    regions += list(COLLECTION_REGIONS.get(str(asset.get("collection")), ()))
    regions += [
        "primary_joints_and_fasteners",
        "edge_wear_and_surface_finish",
        "material_transitions_and_seams",
        "base_and_ground_contact",
    ]
    return list(dict.fromkeys(regions))[:n]


def swatches(slots: list[str], extra: list[str] | None = None) -> list[str]:
    """Six swatch descriptions: the slots' materials, padded with weathering variants."""
    words = list(dict.fromkeys(slot_words(s) for s in slots)) + list(extra or [])
    words = list(dict.fromkeys(words))[:6]
    if not words:
        words = ["aged painted surface"]
    base = words[0]
    pads = (
        f"{base}, heavily rain-streaked and grimy near the ground",
        f"{base}, chipped edges and worn corners",
        f"{base}, sun-bleached upper surface",
        "damp moss and algae at the wall base",
        "soot and dust settled in recesses",
    )
    for pad in pads:
        if len(words) >= 6:
            break
        words.append(pad)
    return words[:6]


# --------------------------------------------------------------------------- naming / paths


def picked_path(folder: str, kind: str, version: int) -> str:
    """Scene-relative picked file of ``kind`` version ``version`` inside ``folder``."""
    return f"{folder}/{kind}__t{version}.png"


def candidate_path(out: str, index: int) -> str:
    p = Path(out)
    return (p.parent / f"{p.stem}__v{index}{p.suffix}").as_posix()


def latest_version(scene_dir: Path, folder: str, kind: str) -> int:
    """Highest picked ``t<v>`` of ``kind`` on disk (0 = none)."""
    best = 0
    for p in (scene_dir / folder).glob(f"{kind}__t*.png"):
        tail = p.stem[len(kind) + 3 :]
        if tail.isdigit():
            best = max(best, int(tail))
    return best


def _rel_to_refs(scene_rel: str) -> str:
    return Path(os.path.relpath(scene_rel, "refs")).as_posix()


# --------------------------------------------------------------------------- anchors


def _exists(scene_dir: Path, rel: str | None) -> bool:
    return bool(rel) and (scene_dir / str(rel)).is_file()


def camera_refs(manifest: dict[str, Any]) -> dict[str, str]:
    return {
        c["id"]: c["reference_image"]
        for c in manifest.get("cameras") or []
        if c.get("reference_image")
    }


def zone_anchors(
    manifest: dict[str, Any], scene_dir: Path, budget: dict[str, Any]
) -> dict[str, dict[str, Any]]:
    """Per zone: the existing camera reference that sees the zone most (sum of shares)."""
    refs = {c: r for c, r in camera_refs(manifest).items() if _exists(scene_dir, r)}
    master = manifest.get("master_concept")
    fallback = master if _exists(scene_dir, master) else (next(iter(refs.values()), None))
    rows = {r["id"]: r for r in budget["assets"]}
    zone_of = {a["id"]: a.get("zone") or SCENE_ZONE for a in manifest["assets"]}
    totals: dict[str, Counter] = {}
    for aid, rec in rows.items():
        for cam, share in (rec.get("shares") or {}).items():
            totals.setdefault(zone_of[aid], Counter())[cam] += share
            totals.setdefault(SCENE_ZONE, Counter())[cam] += share
    out: dict[str, dict[str, Any]] = {}
    for zid in [z["id"] for z in manifest.get("zones") or []] + [SCENE_ZONE]:
        ranked = [c for c, _ in (totals.get(zid) or Counter()).most_common() if c in refs]
        cam = ranked[0] if ranked else None
        out[zid] = {"camera": cam, "anchor": refs[cam] if cam else fallback}
    return out


def asset_anchor(
    rec: dict[str, Any], refs: dict[str, str], zone_anchor: str | None, scene_dir: Path
) -> str | None:
    """Reference of the camera where the asset is biggest, else the zone anchor."""
    shares = rec.get("shares") or {}
    for cam in sorted(shares, key=lambda c: -shares[c]):
        if _exists(scene_dir, refs.get(cam)):
            return refs[cam]
    return zone_anchor


# --------------------------------------------------------------------------- selection


def select_pack_assets(
    manifest: dict[str, Any], budget: dict[str, Any], *, min_share: float = DEFAULT_MIN_SHARE
) -> list[dict[str, Any]]:
    """Assets that get a pack: hero/mid (declared or derived) or >= ``min_share`` in a camera."""
    rows = {r["id"]: r for r in budget["assets"]}
    out: list[dict[str, Any]] = []
    for asset in manifest["assets"]:
        if asset.get("source") != "bpy_script":
            continue
        rec = rows.get(asset["id"], {})
        declared = str(asset.get("tier", "mid"))
        derived = rec.get("derived_tier")
        share = rec.get("max_share") or 0.0
        tiers = [t for t in (declared, derived) if t in TIER_RANK]
        tier = max(tiers, key=TIER_RANK.get) if tiers else declared
        reason = None
        if rec.get("sprawl") and declared not in ("hero", "mid"):
            continue  # >20 m footprint (terrain, street, wall runs): bbox share overstates it
        if asset.get("split_of"):
            reason = f"split part of {asset['split_of']}"
        elif asset.get("closeup_visible"):
            reason = "closeup_visible"
        elif tier in ("hero", "mid"):
            reason = f"tier {tier}" + (" (derived)" if tier == derived != declared else "")
        elif share >= min_share:
            reason = f"share {share:.3f}"
        if reason:
            out.append({"asset": asset, "tier": tier, "reason": reason, "budget": rec})
    return out


# --------------------------------------------------------------------------- job drafting


def _job(
    *,
    jid: str,
    out: str,
    refs: list[str],
    size: str,
    prompt: str,
    variants: int,
    zone: str,
    kind: str,
    asset: str | None = None,
) -> dict[str, Any]:
    job: dict[str, Any] = {
        "id": jid,
        "mode": "edit",
        "refs": [_rel_to_refs(r) for r in refs],
        "out": _rel_to_refs(out),
        "size": size,
        "variants": variants,
        "zone": zone,
        "kind": kind,
        "prompt": prompt,
    }
    if asset:
        job["asset"] = asset
    return job


class _Drafter:
    def __init__(self, scene_dir: Path, variants: int | None, new_version: bool) -> None:
        self.scene_dir = scene_dir
        self.variants = variants
        self.new_version = new_version
        self.jobs: list[dict[str, Any]] = []
        self.rows: list[dict[str, Any]] = []

    def add(
        self,
        *,
        folder: str,
        kind: str,
        anchor: str | None,
        variants: int | None = None,
        **kw: Any,
    ) -> None:
        v = (
            variants
            if variants is not None
            else (self.variants if self.variants is not None else 1)
        )
        latest = latest_version(self.scene_dir, folder, kind)
        version = latest + 1 if (self.new_version or latest == 0) else latest
        out = picked_path(folder, kind, version)
        row = {"job": kw["jid"], "out": out, "zone": kw["zone"], "kind": kind}
        if not anchor:
            self.rows.append({**row, "status": "no_anchor"})
            return
        if (self.scene_dir / out).is_file():
            self.rows.append({**row, "status": "picked"})
            return
        on_disk = sum(
            1 for i in range(1, v + 1) if (self.scene_dir / candidate_path(out, i)).is_file()
        )
        self.jobs.append(_job(out=out, refs=[anchor], variants=v, kind=kind, **kw))
        self.rows.append(
            {
                **row,
                "status": "ready",
                "anchor": anchor,
                "variants": v,
                "on_disk": on_disk,
            }
        )


def zone_plate_specs(manifest: dict[str, Any], budget: dict[str, Any]) -> list[dict[str, Any]]:
    """Zones to plate: manifest zones, or one scene-wide pseudo zone."""
    zones = list(manifest.get("zones") or [])
    if not zones:
        zones = [{"id": SCENE_ZONE, "name": manifest.get("title", SCENE_ZONE)}]
    rows = {r["id"]: r for r in budget["assets"]}
    out = []
    for z in zones:
        members = [
            a
            for a in manifest["assets"]
            if (a.get("zone") or SCENE_ZONE) == z["id"]
            or z["id"] == SCENE_ZONE
            and not manifest.get("zones")
        ]
        members.sort(key=lambda a: -(rows.get(a["id"], {}).get("max_share") or 0.0))
        out.append({"zone": z, "members": members})
    return out


def draft_zone_jobs(
    manifest: dict[str, Any],
    scene_dir: Path,
    budget: dict[str, Any],
    anchors: dict[str, dict[str, Any]],
    d: _Drafter,
    packed: set[str] | None = None,
) -> None:
    """Mood + material board per zone, close-ups of up to 3 packed typical components.

    A scene where no asset gets a pack gets no zone plates either (they serve the packs).
    """
    if packed is not None and not packed:
        return
    style = manifest.get("style") or {}
    cams = {c["id"]: c for c in manifest.get("cameras") or []}
    for spec in zone_plate_specs(manifest, budget):
        z, members = spec["zone"], spec["members"]
        zid = z["id"]
        folder = f"refs/zones/{zid}"
        anc = anchors.get(zid) or anchors[SCENE_ZONE]
        lens = (cams.get(anc["camera"] or "") or {}).get("lens_mm") or 35
        names = [a["name"] for a in members[:8]]
        subject = (z.get("description") or z["name"]) + (": " + "; ".join(names) if names else "")
        facts = [
            f"Era and style: {style.get('art_direction', '')}.",
            f"Time and weather: {style.get('time_of_day', '')}, {style.get('weather', '')}.",
        ]
        d.add(
            folder=folder,
            kind="mood",
            anchor=anc["anchor"],
            variants=resolve_variants("mood", is_zone=True, override=d.variants),
            jid=f"zone__{zid}__mood",
            size="1536x1024",
            zone=zid,
            prompt=compile_prompt(
                "00b.A",
                {"zone_ring_label": z["name"], "zone_camera_subject": subject, "lens_mm": lens},
                facts,
            ),
        )
        slot_use: Counter = Counter()
        for a in members:
            slot_use.update(set(a.get("material_slots") or []))
        sw = swatches([s for s, _ in slot_use.most_common(8)])
        d.add(
            folder=folder,
            kind="material_board",
            anchor=anc["anchor"],
            variants=resolve_variants("material_board", is_zone=True, override=d.variants),
            jid=f"zone__{zid}__material_board",
            size="1536x1024",
            zone=zid,
            prompt=compile_prompt("00b.D", {f"swatch_{i}": s for i, s in enumerate(sw, 1)}, facts),
        )
        typical = [
            a
            for a in members
            if a.get("collection") in ("01_Architecture", "02_Hero", "03_Props")
            and (packed is None or a["id"] in packed)
        ][:3]
        for i, a in enumerate(typical, 1):
            region = detail_regions(a, "mid")[0]
            comp_kind = f"component_{i:02d}_{_slug(region)}"
            d.add(
                folder=folder,
                kind=comp_kind,
                anchor=anc["anchor"],
                variants=resolve_variants(comp_kind, is_zone=True, override=d.variants),
                jid=f"zone__{zid}__component_{i:02d}",
                size="1536x1024",
                zone=zid,
                prompt=compile_prompt(
                    "02.main",
                    {
                        "detail_region": region.replace("_", " "),
                        "asset_name": a["name"],
                        "detail_description": a.get("description") or _dims_text(a),
                    },
                    asset_facts(a, manifest),
                ),
            )


def draft_asset_jobs(
    manifest: dict[str, Any],
    scene_dir: Path,
    budget: dict[str, Any],
    anchors: dict[str, dict[str, Any]],
    d: _Drafter,
    *,
    min_share: float,
) -> list[dict[str, Any]]:
    refs = camera_refs(manifest)
    selected = select_pack_assets(manifest, budget, min_share=min_share)
    for sel in selected:
        a, tier, rec = sel["asset"], sel["tier"], sel["budget"]
        aid = a["id"]
        zid = a.get("zone") if manifest.get("zones") else SCENE_ZONE
        zid = zid or SCENE_ZONE
        zanchor = (anchors.get(zid) or anchors[SCENE_ZONE])["anchor"]
        anchor = asset_anchor(rec, refs, zanchor, scene_dir)
        folder = f"refs/assets/{aid}"
        facts = asset_facts(a, manifest)
        desc = a.get("description") or (
            f"{a.get('split_kind') or a.get('collection', 'asset')}, {_dims_text(a)}"
        )
        base = {"asset_name": a["name"], "asset_description": desc}
        small = tier not in ("hero", "mid")
        common = {"folder": folder, "anchor": anchor, "zone": zid, "asset": aid}
        d.add(
            kind="isolated_color",
            variants=resolve_variants("isolated_color", tier=tier, override=d.variants),
            jid=f"{aid}__isolated_color",
            size="1024x1024",
            prompt=compile_prompt("01b.A1" if small else "01.A", base, facts),
            **common,
        )
        pivots = [p["name"] for p in a.get("rig_pivots") or []]
        if pivots:
            clay = compile_prompt("01.C", {**base, "pivot_parts_summary": ", ".join(pivots)}, facts)
        elif small:
            clay = compile_prompt("01b.A2", base, facts)
        else:
            clay = compile_prompt("01.B", {**base, "third_view": "BACK"}, facts)
        d.add(
            kind="clay_turnaround",
            variants=resolve_variants("clay_turnaround", tier=tier, override=d.variants),
            jid=f"{aid}__clay_turnaround",
            size="1536x1024",
            prompt=clay,
            **common,
        )
        for i, region in enumerate(detail_regions(a, tier), 1):
            detail_kind = f"detail_{i:02d}_{_slug(region)}"
            d.add(
                kind=detail_kind,
                variants=resolve_variants(detail_kind, tier=tier, override=d.variants),
                jid=f"{aid}__detail_{i:02d}",
                size="1536x1024",
                prompt=compile_prompt(
                    "02.main",
                    {
                        "detail_region": region.replace("_", " "),
                        "asset_name": a["name"],
                        "detail_description": desc,
                    },
                    facts,
                ),
                **common,
            )
        subs = [sp["name"] for sp in a.get("subparts") or [] if sp.get("name")]
        if "subpart_exploded" in (a.get("views_required") or []) and subs:
            d.add(
                kind="subpart_exploded",
                variants=resolve_variants("subpart_exploded", tier=tier, override=d.variants),
                jid=f"{aid}__subpart_exploded",
                size="1536x1024",
                prompt=compile_prompt(
                    "01b.C",
                    {
                        "asset_name": a["name"],
                        "subparts_bullet_list": "\n".join(f"- {s}" for s in subs),
                    },
                    facts,
                ),
                **common,
            )
        sw = swatches(list(a.get("material_slots") or []))
        d.add(
            kind="material_board",
            variants=resolve_variants("material_board", tier=tier, override=d.variants),
            jid=f"{aid}__material_board",
            size="1536x1024",
            prompt=compile_prompt("00b.D", {f"swatch_{i}": s for i, s in enumerate(sw, 1)}, facts),
            **common,
        )
    return selected


def draft_pack_jobs(
    manifest: dict[str, Any],
    scene_dir: Path,
    *,
    variants: int | None = None,
    min_share: float = DEFAULT_MIN_SHARE,
    new_version: bool = False,
    budget: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Return ``{"zone_doc", "asset_doc", "rows", "selected", "calls"}`` (jobs files + summary)."""
    budget = budget or screen_budget_report(manifest)
    anchors = zone_anchors(manifest, scene_dir, budget)
    packed = {s["asset"]["id"] for s in select_pack_assets(manifest, budget, min_share=min_share)}
    dz = _Drafter(scene_dir, variants, new_version)
    draft_zone_jobs(manifest, scene_dir, budget, anchors, dz, packed)
    da = _Drafter(scene_dir, variants, new_version)
    selected = draft_asset_jobs(manifest, scene_dir, budget, anchors, da, min_share=min_share)
    rows = dz.rows + da.rows
    calls = sum(r["variants"] - r["on_disk"] for r in rows if r["status"] == "ready")
    return {
        "zone_doc": {"defaults": dict(JOB_DEFAULTS), "jobs": dz.jobs},
        "asset_doc": {"defaults": dict(JOB_DEFAULTS), "jobs": da.jobs},
        "rows": rows,
        "selected": [
            {"id": s["asset"]["id"], "tier": s["tier"], "reason": s["reason"]} for s in selected
        ],
        "calls": calls,
    }


def write_docs(scene_dir: Path, res: dict[str, Any]) -> list[Path]:
    out = []
    for name, doc in ((ZONE_JOBS, res["zone_doc"]), (ASSET_JOBS, res["asset_doc"])):
        p = scene_dir / "refs" / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        out.append(p)
    return out


# --------------------------------------------------------------------------- prescreen


def _load(path: Path) -> np.ndarray:
    with Image.open(path) as im:
        return np.asarray(im.convert("RGB"), dtype=np.float32) / 255.0


def laplacian_var(img: np.ndarray) -> float:
    g = img.mean(axis=2) * 255.0
    lap = -4 * g[1:-1, 1:-1] + g[:-2, 1:-1] + g[2:, 1:-1] + g[1:-1, :-2] + g[1:-1, 2:]
    return float(lap.var())


def score_pack_candidate(img: np.ndarray, kind: str) -> dict[str, Any]:
    """Kind-aware quality score + reject flags for one candidate (no reference needed)."""
    spread = float((img.max(axis=2) - img.min(axis=2)).mean())
    lap = laplacian_var(img)
    h, w = img.shape[:2]
    b = max(2, min(h, w) // 40)
    border = np.concatenate(
        [
            img[:b].reshape(-1, 3),
            img[-b:].reshape(-1, 3),
            img[:, :b].reshape(-1, 3),
            img[:, -b:].reshape(-1, 3),
        ]
    )
    border_std = float(border.std(axis=0).mean())
    flags: list[str] = []
    if lap < BLUR_MIN_LAPLACIAN:
        flags.append("BLURRY")
    clay = kind in ("clay_turnaround", "subpart_exploded")
    if clay and spread > CLAY_MAX_SPREAD:
        flags.append("COLOURED_CLAY")
    if not clay and spread < GREY_SPREAD:
        flags.append("GREY")
    if kind == "isolated_color" and border_std > BUSY_BORDER_STD:
        flags.append("BUSY_BACKGROUND")
    sharp = min(1.0, math.log10(max(lap, 1.0)) / 3.0)  # 1000 -> 1.0
    score = sharp
    if kind == "isolated_color":
        score += 0.5 * max(0.0, 1.0 - border_std / BUSY_BORDER_STD)
    if clay:
        score += 0.5 * max(0.0, 1.0 - spread / CLAY_MAX_SPREAD)
    elif kind in ("material_board",) or kind.startswith(("mood", "detail", "component")):
        score += 0.25 * min(1.0, spread / 0.2)
    return {
        "laplacian_var": round(lap, 1),
        "colour_spread": round(spread, 4),
        "border_std": round(border_std, 4),
        "flags": flags,
        "score": round(score, 4),
    }


def _picks_path(scene_dir: Path) -> Path:
    return scene_dir / REVIEW_DIR / PICKS_FILE


def load_picks(scene_dir: Path) -> dict[str, Any]:
    p = _picks_path(scene_dir)
    return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else {}


def save_picks(scene_dir: Path, picks: dict[str, Any]) -> None:
    p = _picks_path(scene_dir)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(picks, ensure_ascii=False, indent=2, sort_keys=True) + "\n", "utf-8")


def load_jobs(scene_dir: Path) -> list[dict[str, Any]]:
    jobs: list[dict[str, Any]] = []
    for name in (ZONE_JOBS, ASSET_JOBS):
        p = scene_dir / "refs" / name
        if p.is_file():
            jobs += json.loads(p.read_text(encoding="utf-8")).get("jobs", [])
    return jobs


def _scene_out(job: dict[str, Any]) -> str:
    return Path(os.path.normpath(Path("refs") / job["out"])).as_posix()


def prescreen_packs(
    scene_dir: Path, *, zone: str | None = None, auto_pick: bool = True
) -> dict[str, Any]:
    """Score every candidate, auto-pick the best unflagged one per job, one sheet per zone."""
    from tools.compare_sheet import create_grid

    picks = load_picks(scene_dir)
    review = scene_dir / REVIEW_DIR
    review.mkdir(parents=True, exist_ok=True)
    by_zone: dict[str, list[dict[str, Any]]] = {}
    for job in load_jobs(scene_dir):
        if zone and job.get("zone") != zone:
            continue
        out = _scene_out(job)
        out_path = scene_dir / out
        indices = set(range(1, int(job.get("variants", 1)) + 1))
        if out_path.parent.is_dir():
            pat = re.compile(rf"^{re.escape(out_path.stem)}__v(\d+){re.escape(out_path.suffix)}$")
            for p in out_path.parent.iterdir():
                m = pat.match(p.name)
                if m:
                    indices.add(int(m.group(1)))
        cands = []
        for i in sorted(indices):
            cp = scene_dir / candidate_path(out, i)
            if cp.is_file():
                cands.append(
                    {
                        "variant": i,
                        "path": candidate_path(out, i),
                        **score_pack_candidate(_load(cp), job["kind"]),
                    }
                )
        row: dict[str, Any] = {
            "job": job["id"],
            "out": out,
            "kind": job["kind"],
            "asset": job.get("asset"),
            "candidates": cands,
        }
        ok = sorted((c for c in cands if not c["flags"]), key=lambda c: -c["score"])
        if not cands:
            row["status"] = "no_candidates"
        elif (scene_dir / out).is_file():
            row["status"] = f"picked_{(picks.get(out) or {}).get('by', 'unknown')}"
        elif not ok:
            row["status"] = "needs_review"  # every candidate flagged: nothing auto-picked
        elif auto_pick:
            best = ok[0]
            shutil.copyfile(scene_dir / best["path"], scene_dir / out)
            picks[out] = {"variant": best["variant"], "by": "auto", "score": best["score"]}
            row["status"] = "picked_auto"
        else:
            row["status"] = "ready"
        row["pick"] = (picks.get(out) or {}).get("variant")
        by_zone.setdefault(job.get("zone") or SCENE_ZONE, []).append(row)
    save_picks(scene_dir, picks)

    sheets: dict[str, str] = {}
    for zid, rows in sorted(by_zone.items()):
        paths, labels = [], []
        for r in rows:
            if (scene_dir / r["out"]).is_file():
                paths.append(scene_dir / r["out"])
                labels.append(f"{r['job']} v{r['pick']} [{r['status'].split('_')[-1]}]")
            elif r["candidates"]:  # needs review: show its best-scoring candidate, flagged
                c = max(r["candidates"], key=lambda c: c["score"])
                paths.append(scene_dir / c["path"])
                labels.append(f"{r['job']} REVIEW v{c['variant']} {','.join(c['flags'])}")
        if paths:
            sheet = create_grid(
                paths, review / f"{zid}_sheet.png", cols=6, labels=labels, cell_size=(384, 256)
            )
            sheets[zid] = sheet.relative_to(scene_dir).as_posix()
    result = {
        "zones": {z: rows for z, rows in sorted(by_zone.items())},
        "sheets": sheets,
        "summary": dict(Counter(r["status"] for rows in by_zone.values() for r in rows)),
    }
    name = f"prescreen_{zone}.json" if zone else "prescreen.json"
    (review / name).write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return result


def pick_pack(scene_dir: Path, job_id: str, *, variant: int, force: bool = False) -> dict[str, Any]:
    """User pick: replace an auto-pick (or nothing) with candidate ``variant``.

    A previous *user* pick is the user's chosen ref and is only replaced with ``force``.
    """
    job = next((j for j in load_jobs(scene_dir) if j["id"] == job_id), None)
    if job is None:
        raise KeyError(f"job {job_id} not in {ZONE_JOBS} / {ASSET_JOBS}")
    out = _scene_out(job)
    src = scene_dir / candidate_path(out, variant)
    if not src.is_file():
        raise FileNotFoundError(f"candidate missing: {src}")
    picks = load_picks(scene_dir)
    prev = picks.get(out) or {}
    if (scene_dir / out).is_file() and prev.get("by") != "auto" and not force:
        raise FileExistsError(f"{out} was picked by the user; use --new-version or --force")
    shutil.copyfile(src, scene_dir / out)
    picks[out] = {"variant": variant, "by": "user", "previous": prev or None}
    save_picks(scene_dir, picks)
    return {"job": job_id, "out": out, "variant": variant, "replaced": prev or None}


# --------------------------------------------------------------------------- CLI


def _summary_lines(res: dict[str, Any]) -> list[str]:
    st = Counter(r["status"] for r in res["rows"])
    lines = [
        f"  packs: {len(res['selected'])} assets, zone jobs {len(res['zone_doc']['jobs'])}, "
        f"asset jobs {len(res['asset_doc']['jobs'])}",
        "  status: " + ", ".join(f"{k}={v}" for k, v in sorted(st.items())),
    ]
    missing = sorted({r["job"].split("__")[0] for r in res["rows"] if r["status"] == "no_anchor"})
    if missing:
        lines.append(
            f"  no anchor image on disk (skipped): {', '.join(missing[:12])}"
            + (" ..." if len(missing) > 12 else "")
        )
    lines.append(f"  image calls <= {res['calls']}")
    return lines


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        prog="python -m tools.ref_packs", description=__doc__.split("\n")[0]
    )
    sub = p.add_subparsers(dest="cmd", required=True)
    pj = sub.add_parser("jobs", help="Draft zone plate + asset pack jobs (dry summary by default).")
    pj.add_argument("manifest", type=Path)
    pj.add_argument(
        "--variants",
        type=int,
        default=None,
        help="Override candidate count (default: tiered 2 for zone/hero primaries, 1 for others).",
    )
    pj.add_argument("--min-share", type=float, default=DEFAULT_MIN_SHARE)
    pj.add_argument("--new-version", action="store_true", help="draft t<v+1> for picked files")
    pj.add_argument("--write", action="store_true", help=f"write refs/{ZONE_JOBS} + {ASSET_JOBS}")
    pj.add_argument("--list", action="store_true", help="list selected assets and reasons")
    ps = sub.add_parser("prescreen", help="Score candidates, auto-pick, one sheet per zone.")
    ps.add_argument("manifest", type=Path)
    ps.add_argument("--zone", default=None)
    ps.add_argument("--no-auto-pick", action="store_true")
    pk = sub.add_parser("pick", help="Override a pick with candidate N.")
    pk.add_argument("manifest", type=Path)
    pk.add_argument("--job", required=True)
    pk.add_argument("--variant", type=int, required=True)
    pk.add_argument("--force", action="store_true", help="replace a previous user pick")
    args = p.parse_args(argv)
    scene_dir = args.manifest.resolve().parent

    if args.cmd == "jobs":
        manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
        res = draft_pack_jobs(
            manifest,
            scene_dir,
            variants=args.variants,
            min_share=args.min_share,
            new_version=args.new_version,
        )
        print(f"[PACKS] {manifest.get('scene_id')}")
        if args.list:
            for s in res["selected"]:
                print(f"  {s['id']:<50} {s['tier']:<10} {s['reason']}")
        print("\n".join(_summary_lines(res)))
        if args.write:
            for path in write_docs(scene_dir, res):
                print(f"[OK] wrote {path.relative_to(scene_dir)}")
        return 0
    if args.cmd == "prescreen":
        res = prescreen_packs(scene_dir, zone=args.zone, auto_pick=not args.no_auto_pick)
        print("[PRESCREEN] " + ", ".join(f"{k}={v}" for k, v in sorted(res["summary"].items())))
        for zid, sheet in res["sheets"].items():
            print(f"  {zid}: {sheet}")
        return 0
    try:
        res = pick_pack(scene_dir, args.job, variant=args.variant, force=args.force)
    except (KeyError, FileNotFoundError, FileExistsError) as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 1
    print(f"[OK] {res['job']} -> {res['out']} (v{res['variant']})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
