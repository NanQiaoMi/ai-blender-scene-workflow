"""Gate 3 detail-budget helpers that run outside Blender.

* `audit_texel_density` — every manifest texture's pixels-per-metre (image width /
  `real_world_tile_m` or `tile_size_m`) against the strictest `texel_density_px_per_m`
  budget of the assets that use it.
* `summarize_detail_report` — per-tier/per-code rollup of the JSON written by
  `tools/blender_detail_audit.py` (the in-Blender mesh audit).

See docs/DETAIL_BUDGET.md for the budget table and calibration data.
"""

from __future__ import annotations

import math
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from PIL import Image

from blender_lib.detail_metrics import DEFAULT_TEXTURE_TILE_M, resolve_detail_budget, texture_tile_m

# Same convention as `generate_image_jobs`: 1 UV unit = 1 m, the material Mapping node
# scales by the tile size, so one texture repeat covers this many metres.
DEFAULT_TILE_M = DEFAULT_TEXTURE_TILE_M


def _albedo_path(scene_dir: Path, tex: dict[str, Any]) -> Path | None:
    raw = tex.get("albedo_path") or f"refs/textures/{tex['id']}_albedo.png"
    base = Path(raw) if Path(raw).is_absolute() else scene_dir / raw
    calibrated = base.with_name(f"{base.stem}_calibrated.png")
    for cand in (calibrated, base):
        if cand.is_file():
            return cand
    return None


def audit_texel_density(manifest: dict[str, Any], scene_dir: Path) -> dict[str, Any]:
    """Compare each texture's px/m against the strictest tier budget of its users.

    Returns ``{"checked", "missing", "rows": [...], "findings": [str]}``. Textures used by no
    asset, or whose image is not on disk yet, are reported in ``missing``/skipped instead of
    failing — Gate 2.5 coverage owns "the file exists".
    """
    users: dict[str, list[tuple[str, float]]] = defaultdict(list)
    for asset in manifest.get("assets", []):
        need = resolve_detail_budget(asset, manifest).get("texel_density_px_per_m")
        if need is None:
            continue
        for tid in asset.get("materials") or []:
            users[tid].append((asset["id"], float(need)))

    rows: list[dict[str, Any]] = []
    findings: list[str] = []
    missing: list[str] = []
    for tex in manifest.get("textures", []):
        tid = tex["id"]
        if tid not in users:
            continue
        path = _albedo_path(scene_dir, tex)
        if path is None:
            missing.append(tid)
            continue
        with Image.open(path) as img:
            width, height = img.size
        tile_m = texture_tile_m(manifest, tid, DEFAULT_TILE_M)
        density = min(width, height) / tile_m
        need_asset, need = max(users[tid], key=lambda u: u[1])
        row = {
            "texture": tid,
            "px": [width, height],
            "tile_m": tile_m,
            "px_per_m": round(density, 1),
            "required_px_per_m": need,
            "strictest_user": need_asset,
            "users": sorted(a for a, _ in users[tid]),
        }
        rows.append(row)
        if density + 1e-6 < need:
            target = 2 ** max(9, (math.ceil(need * tile_m) - 1).bit_length())
            findings.append(
                f"TEXEL_DENSITY_LOW[{tid}]: {density:.0f} px/m ({min(width, height)} px over "
                f"{tile_m:g} m) < {need:g} px/m required by `{need_asset}`; regenerate at "
                f">= {target} px or shrink tile_size_m"
            )
    return {"checked": len(rows), "missing": sorted(missing), "rows": rows, "findings": findings}


def summarize_detail_report(report: dict[str, Any]) -> dict[str, Any]:
    """Roll up a `blender_detail_audit` report into per-tier pass rates and code counts."""
    per_tier: dict[str, Counter] = defaultdict(Counter)
    codes: Counter = Counter()
    worst: list[tuple[int, str]] = []
    for aid, res in (report.get("assets") or {}).items():
        if res.get("status") != "ok":
            per_tier["?"][res.get("status", "unknown")] += 1
            continue
        tier = res.get("tier") or "?"
        issues = res.get("issues") or []
        per_tier[tier]["audited"] += 1
        per_tier[tier]["failed" if issues else "passed"] += 1
        for issue in issues:
            codes[issue.split("[", 1)[0]] += 1
        worst.append((len(issues), aid))
    worst.sort(key=lambda t: (-t[0], t[1]))
    return {
        "per_tier": {t: dict(c) for t, c in sorted(per_tier.items())},
        "codes": dict(codes.most_common()),
        "worst": [{"asset": a, "findings": n} for n, a in worst[:10] if n],
    }


def format_detail_summary(summary: dict[str, Any], texel: dict[str, Any] | None) -> str:
    lines = ["Gate 3 detail budget"]
    for tier, c in summary["per_tier"].items():
        lines.append(
            f"  {tier:<8} audited={c.get('audited', 0):<4} passed={c.get('passed', 0):<4} "
            f"failed={c.get('failed', 0):<4}"
            + "".join(f" {k}={v}" for k, v in c.items() if k not in {"audited", "passed", "failed"})
        )
    if summary["codes"]:
        lines.append("  findings by code:")
        lines.extend(f"    {code:<28} {n}" for code, n in summary["codes"].items())
    if summary["worst"]:
        lines.append(
            "  worst assets: "
            + ", ".join(f"{w['asset']}({w['findings']})" for w in summary["worst"])
        )
    if texel is not None:
        lines.append(
            f"Texel density: checked={texel['checked']} low={len(texel['findings'])} "
            f"missing_image={len(texel['missing'])}"
        )
        lines.extend(f"  {f}" for f in texel["findings"])
    return "\n".join(lines)
