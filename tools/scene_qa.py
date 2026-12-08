"""Automated render exposure histogram, PBR albedo compliance, and Gate 2.5 audits."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

from blender_lib.lighting_plan import plan_scene_lighting
from blender_lib.tone_stats import compare_lighting_stats, tone_stats
from tools.compare_sheet import create_squint_value_sheet
from tools.fidelity import audit_reference_image_content, compare_fidelity
from tools.manifest_tool import (
    check_inventory,
    check_reference_coverage,
    generate_image_jobs,
    load_manifest,
)


def analyze_render_exposure(
    image_path: Path,
    *,
    max_blown_pct: float = 3.5,
    max_crushed_pct: float = 6.0,
    min_contrast_std: float = 18.0,
    min_mean_luma: float = 18.0,
    max_mean_luma: float = 235.0,
    allow_backlit_sun: bool = False,
) -> dict[str, Any]:
    """Audit rendered image exposure, crushed blacks, blown whites, and tonal dynamic range."""
    with Image.open(image_path) as img:
        rgb = np.asarray(img.convert("RGB"), dtype=np.float32)

    luma = 0.299 * rgb[..., 0] + 0.587 * rgb[..., 1] + 0.114 * rgb[..., 2]
    pct_blown = float(np.mean(luma >= 252.0) * 100.0)
    pct_crushed = float(np.mean(luma <= 4.0) * 100.0)
    mean_luma = float(np.mean(luma))
    std_luma = float(np.std(luma))
    p05, p50, p95 = (float(v) for v in np.percentile(luma, (5.0, 50.0, 95.0)))
    dyn_range = p95 - p05

    eff_max_blown = max(float(max_blown_pct), 8.0) if allow_backlit_sun else float(max_blown_pct)
    issues: list[str] = []
    if pct_blown > eff_max_blown:
        issues.append(
            f"BLOWN_HIGHLIGHTS: {pct_blown:.2f}% pixels >= 252 (limit {eff_max_blown:.2f}%)"
        )
    if pct_crushed > max_crushed_pct:
        issues.append(
            f"CRUSHED_BLACKS: {pct_crushed:.2f}% pixels <= 4 (limit {max_crushed_pct:.2f}%)"
        )
    if mean_luma < min_mean_luma:
        issues.append(f"TOO_DARK_OR_BLOCKED_FRAME: mean_luma={mean_luma:.1f} < {min_mean_luma:.1f}")
    if mean_luma > max_mean_luma:
        issues.append(f"OVEREXPOSED_FRAME: mean_luma={mean_luma:.1f} > {max_mean_luma:.1f}")
    if std_luma < min_contrast_std:
        issues.append(f"LOW_CONTRAST_FLAT: std_luma={std_luma:.1f} < {min_contrast_std:.1f}")

    return {
        "passed": len(issues) == 0,
        "issues": issues,
        "metrics": {
            "pct_blown_white": round(pct_blown, 3),
            "pct_crushed_black": round(pct_crushed, 3),
            "mean_luma": round(mean_luma, 2),
            "std_luma": round(std_luma, 2),
            "p05": round(p05, 1),
            "p50": round(p50, 1),
            "p95": round(p95, 1),
            "dynamic_range": round(dyn_range, 1),
        },
    }


def load_srgb_array(image_path: Path) -> np.ndarray:
    """Load an image as display-referred sRGB floats in [0, 1], shape (H, W, 3)."""
    with Image.open(image_path) as img:
        return np.asarray(img.convert("RGB"), dtype=np.float32) / 255.0


def analyze_lighting_match(
    reference_path: Path,
    render_path: Path,
    *,
    tolerances: dict[str, float] | None = None,
) -> dict[str, Any]:
    """Q4 lighting gate: compare a render's tonal fingerprint against its reference image.

    Catches the "boxy world" look: midtones too dark, shadows crushed (bevels and mouldings
    vanish), sun patches missing or harsh, wrong colour temperature.
    """
    ref = tone_stats(load_srgb_array(reference_path))
    ren = tone_stats(load_srgb_array(render_path))
    result = compare_lighting_stats(ref, ren, tolerances)
    result["reference"] = {"path": str(reference_path), **ref}
    result["render"] = {"path": str(render_path), **ren}
    return result


def analyze_roi_sharpness(
    image_path: Path,
    *,
    focus_roi: tuple[float, float, float, float] = (0.20, 0.20, 0.80, 0.80),
    min_laplacian_var: float = 18.0,
) -> dict[str, Any]:
    """Compute discrete 4-neighbor Laplacian variance inside focus ROI to catch blurred DOF."""
    with Image.open(image_path) as img:
        gray = np.asarray(img.convert("L"), dtype=np.float32)

    h, w = gray.shape
    x0 = max(0, min(w - 3, round(float(focus_roi[0]) * w)))
    y0 = max(0, min(h - 3, round(float(focus_roi[1]) * h)))
    x1 = max(x0 + 3, min(w, round(float(focus_roi[2]) * w)))
    y1 = max(y0 + 3, min(h, round(float(focus_roi[3]) * h)))

    crop = gray[y0:y1, x0:x1]
    lap = (
        -4.0 * crop[1:-1, 1:-1]
        + crop[:-2, 1:-1]
        + crop[2:, 1:-1]
        + crop[1:-1, :-2]
        + crop[1:-1, 2:]
    )
    lap_var = float(np.var(lap))
    issues: list[str] = []
    if lap_var < float(min_laplacian_var):
        issues.append(
            f"OUT_OF_FOCUS_BLURRY_ROI: laplacian_var={lap_var:.2f} < min={min_laplacian_var:.2f}"
        )

    return {
        "passed": len(issues) == 0,
        "laplacian_var": round(lap_var, 2),
        "min_laplacian_var": float(min_laplacian_var),
        "issues": issues,
    }


def _resolve_albedo_candidate(scene_dir: Path, tex: dict[str, Any]) -> Path | None:
    tid = tex["id"]
    raw_alb = tex.get("albedo_path") or f"refs/textures/{tid}_albedo.png"
    base_p = Path(raw_alb)
    abs_base = base_p if base_p.is_absolute() else (scene_dir / base_p)
    cal_candidate = abs_base.with_name(f"{abs_base.stem}_calibrated.png")
    if cal_candidate.is_file():
        return cal_candidate
    if abs_base.is_file():
        return abs_base
    return None


def audit_pbr_albedo_textures(
    manifest_path: Path,
    *,
    min_srgb: int = 24,
    max_srgb: int = 245,
    max_violation_pct: float = 5.0,
) -> dict[str, Any]:
    """Check non-cutout Albedo textures stay within physically plausible sRGB luminance bounds."""
    manifest = load_manifest(manifest_path)
    scene_dir = manifest_path.parent.resolve()

    checked = 0
    skipped_missing = 0
    violations: list[str] = []

    for tex in manifest.get("textures", []):
        mapping = tex.get("mapping")
        if mapping in {"thin_glass", "fresnel_glass", "solid_pbr", "procedural", "alpha_foliage"}:
            continue
        alb_path = _resolve_albedo_candidate(scene_dir, tex)
        if alb_path is None:
            skipped_missing += 1
            continue

        checked += 1
        with Image.open(alb_path) as img:
            rgb = np.asarray(img.convert("RGB"), dtype=np.float32)
        luma = 0.299 * rgb[..., 0] + 0.587 * rgb[..., 1] + 0.114 * rgb[..., 2]
        pct_dark = float(np.mean(luma < float(min_srgb)) * 100.0)
        pct_bright = float(np.mean(luma > float(max_srgb)) * 100.0)
        if pct_dark > max_violation_pct:
            violations.append(
                f"{tex['id']}: {pct_dark:.2f}% pixels < sRGB {min_srgb} ({alb_path.name})"
            )
        if pct_bright > max_violation_pct:
            violations.append(
                f"{tex['id']}: {pct_bright:.2f}% pixels > sRGB {max_srgb} ({alb_path.name})"
            )

    return {
        "passed": len(violations) == 0,
        "checked": checked,
        "skipped_missing": skipped_missing,
        "violations": violations,
    }


_SINGLE_SUBJECT_REFS = {"isolated_color"}
_MULTI_PANEL_REFS = {"clay_ortho", "clay_turnaround", "subpart_exploded"}


def audit_reference_content(manifest_path: Path) -> dict[str, Any]:
    """Gate 2.5 content check for generated per-asset reference images.

    Existence/resolution (coverage) says nothing about whether gpt-image actually returned a
    clean isolated object: a painted scene background, a cropped subject, or an ortho view
    whose proportions disagree with `dimensions_m` all silently poison modelling. Only
    `refs/assets/<asset_id>/` isolated, clay, exploded, and `views/view_*` images are
    audited; missing files are coverage's job and are skipped here.
    """
    manifest = load_manifest(manifest_path)
    assets = {a["id"]: a for a in manifest.get("assets", [])}
    scene_dir = manifest_path.parent.resolve()
    assets_root = (scene_dir / "refs" / "assets").resolve()
    plan = generate_image_jobs(manifest_path, out_dir=None)
    checked = 0
    findings: dict[str, list[str]] = {}
    for path in plan["expected_outputs"]:
        try:
            rel = path.resolve().relative_to(assets_root)
        except ValueError:
            continue
        if not path.is_file():
            continue
        aid = rel.parts[0]
        stem = re.sub(r"__t\d+$", "", path.stem)  # D3 packs: `<kind>__t<v>.png` (Q0 naming)
        view: str | None = None
        if len(rel.parts) >= 3 and rel.parts[1] == "views" and stem.startswith("view_"):
            view = stem[len("view_") :]
        elif stem not in _SINGLE_SUBJECT_REFS | _MULTI_PANEL_REFS:
            continue  # close-ups etc. are intentionally multi-panel scene crops
        checked += 1
        warns = audit_reference_image_content(
            path,
            view=view,
            dims=(assets.get(aid) or {}).get("dimensions_m"),
            multi_panel=stem in _MULTI_PANEL_REFS,
        )
        if warns:
            findings[str(path.relative_to(scene_dir))] = warns
    return {"checked": checked, "findings": findings, "passed": not findings}


def run_gate25_audit(
    manifest_path: Path,
    *,
    min_resolution: int = 512,
    strict_content: bool = False,
) -> dict[str, Any]:
    """Run full Gate 2.5: coverage + PBR albedo (hard) and ref content + inventory (advisory).

    Content and inventory findings only fail the gate when ``strict_content`` is set, so
    existing scenes keep passing while the new likeness checks are being calibrated.
    """
    cov = check_reference_coverage(manifest_path, min_resolution=min_resolution)
    albedo = audit_pbr_albedo_textures(manifest_path)
    content = audit_reference_content(manifest_path)
    inventory = check_inventory(manifest_path)
    passed = bool(cov["passed"] and albedo["passed"])
    if strict_content:
        passed = passed and content["passed"] and inventory["passed"]
    return {
        "passed": passed,
        "strict_content": strict_content,
        "coverage": cov,
        "albedo": albedo,
        "content": content,
        "inventory": inventory,
    }


VISUAL_REVIEW_DIMENSIONS: tuple[dict[str, str], ...] = (
    {
        "id": "composition_silhouette",
        "title": "构图引导与层次剪影",
        "prompt": "Check L0/L1/L2 silhouette separation and Squint value hierarchy.",
    },
    {
        "id": "scale_grounding",
        "title": "人机尺度与贴地接触",
        "prompt": "Verify zero floating props, contact shadows, and plausible scale.",
    },
    {
        "id": "lighting_contrast",
        "title": "主辅光对比与曝光动态",
        "prompt": "Check key/fill ratio, Kelvin separation, and zero blown/crushed clipping.",
    },
    {
        "id": "materials_pbr",
        "title": "PBR 材质区分度与风化",
        "prompt": "Inspect stone/wood/cloth/ceramic roughness contrast and raycast weathering.",
    },
    {
        "id": "hero_craft_projection",
        "title": "主角工艺与多视角投影烘焙",
        "prompt": "Inspect roof tiles, typography legibility, and AI-3D BakeUV projection seams.",
    },
    {
        "id": "atmosphere_sky",
        "title": "天光渐变与体积空间感",
        "prompt": "Check dusk sky vertical gradient, subtle fog depth, and clean glass.",
    },
    {
        "id": "artifacts_defects",
        "title": "穿模瑕疵与噪点伪影",
        "prompt": "Scan ROI 2x zoom crops for fireflies, UV stretch, edge halos, or overlaps.",
    },
)


def build_visual_review_checklist(
    scene_id: str,
    render_path: Path,
    *,
    exposure_qa: dict[str, Any] | None = None,
    sharpness_qa: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build a 7-dimension structured visual review report template for `render_path`."""
    resolved = Path(render_path)
    exp = exposure_qa
    sharp = sharpness_qa
    if exp is None and resolved.is_file():
        exp = analyze_render_exposure(resolved)
    if sharp is None and resolved.is_file():
        sharp = analyze_roi_sharpness(resolved)

    dimensions = [
        {
            "id": dim["id"],
            "title": dim["title"],
            "prompt": dim["prompt"],
            "status": "pending_visual_inspection",
            "findings": "",
        }
        for dim in VISUAL_REVIEW_DIMENSIONS
    ]
    return {
        "scene_id": str(scene_id),
        "render_path": str(render_path),
        "dimensions": dimensions,
        "automated_gates": {
            "exposure_passed": None if exp is None else bool(exp.get("passed")),
            "sharpness_passed": None if sharp is None else bool(sharp.get("passed")),
            "exposure_metrics": None if exp is None else exp.get("metrics"),
            "laplacian_var": None if sharp is None else sharp.get("laplacian_var"),
        },
    }


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m tools.scene_qa",
        description="Automated Gate 2.5 (coverage/albedo) and Gate 4 (exposure/squint) QA checks.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_ren = sub.add_parser("check-render", help="Audit rendered frame exposure & tonal contrast.")
    p_ren.add_argument("image", type=Path, help="Rendered PNG/JPEG path.")
    p_ren.add_argument(
        "--backlit", action="store_true", help="Allow higher highlight %% for sundisc."
    )
    p_ren.add_argument("--squint-out", type=Path, default=None, help="Optional Squint sheet path.")
    p_ren.add_argument("--blur", type=float, default=6.0, help="Squint blur radius (default: 6.0).")
    p_ren.add_argument(
        "--check-sharpness",
        action="store_true",
        help="Also verify focus-plane ROI Laplacian sharpness.",
    )
    p_ren.add_argument(
        "--ref",
        type=Path,
        default=None,
        help="Reference/concept image: also report quantitative likeness (tools.fidelity).",
    )
    p_ren.add_argument(
        "--strict-fidelity",
        action="store_true",
        help="With --ref, fail the check when any likeness issue is found.",
    )
    p_ren.add_argument(
        "--min-laplacian",
        type=float,
        default=18.0,
        help="Minimum Laplacian variance when --check-sharpness is enabled (default: 18.0).",
    )

    p_cmp = sub.add_parser(
        "compare-lighting",
        help="Q4 gate: compare render lighting (exposure/shadows/sun patches/colour) to refs.",
    )
    p_cmp.add_argument(
        "pairs",
        type=Path,
        nargs="+",
        help="REF RENDER [REF RENDER ...] image pairs.",
    )
    p_cmp.add_argument("--json", type=Path, default=None, help="Optional JSON report path.")

    p_plan = sub.add_parser(
        "plan-lighting",
        help="Q4 gate: check every camera against the sun (front light, sun on subject).",
    )
    p_plan.add_argument("manifest", type=Path, help="Path to scene_manifest.json.")

    p_alb = sub.add_parser("check-albedo", help="Audit PBR Albedo luminance energy conservation.")
    p_alb.add_argument("manifest", type=Path, help="Path to scene_manifest.json.")

    p_g25 = sub.add_parser("gate25", help="Run Gate 2.5 reference coverage + PBR albedo audit.")
    p_g25.add_argument("manifest", type=Path, help="Path to scene_manifest.json.")
    p_g25.add_argument("--min-res", type=int, default=512)
    p_g25.add_argument(
        "--strict-content",
        action="store_true",
        help="Also fail on reference-content and inventory findings (default: warn only).",
    )

    p_rev = sub.add_parser(
        "review-template",
        help="Emit a 7-dimension structured visual review JSON template for a render.",
    )
    p_rev.add_argument("scene_id", type=str, help="Scene identifier (e.g. demo_cozy_corner_v4).")
    p_rev.add_argument("image", type=Path, help="Rendered PNG/JPEG path.")
    p_rev.add_argument("--out", type=Path, default=None, help="Optional JSON output path.")
    return parser


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint for `tools.scene_qa`."""
    parser = _build_parser()
    args = parser.parse_args(argv)

    if args.command == "check-render":
        report = analyze_render_exposure(args.image, allow_backlit_sun=args.backlit)
        issues = list(report["issues"])
        passed = bool(report["passed"])
        sharp_msg = ""
        if args.check_sharpness:
            sharp = analyze_roi_sharpness(args.image, min_laplacian_var=args.min_laplacian)
            sharp_msg = f" lap_var={sharp['laplacian_var']}"
            passed = passed and bool(sharp["passed"])
            issues.extend(sharp["issues"])
        fid_msg = ""
        fid_issues: list[str] = []
        if args.ref is not None:
            fid = compare_fidelity(args.ref, args.image, strict=args.strict_fidelity)
            fm = fid["metrics"]
            fid_msg = (
                f" | likeness={fid['score']} edgeF1={fm['edge']['f1']:.2f} "
                f"gradeDE={fm['global_shift_delta_e']:.1f} squint_r="
                f"{fm['value']['correlation']:.2f}"
            )
            fid_issues = fid["issues"]
            passed = passed and bool(fid["passed"])
        if args.squint_out is not None:
            create_squint_value_sheet(args.image, args.squint_out, blur_radius=args.blur)
        m = report["metrics"]
        print(
            f"[RENDER QA] {'PASS' if passed else 'FAIL'} | "
            f"mean={m['mean_luma']} std={m['std_luma']} "
            f"blown={m['pct_blown_white']}% crushed={m['pct_crushed_black']}%{sharp_msg}"
            f"{fid_msg}"
        )
        for iss in issues:
            print(f"  [ISSUE] {iss}", file=sys.stderr)
        tag = "FAIL" if args.strict_fidelity else "WARN"
        for iss in fid_issues:
            print(f"  [{tag}] {iss}", file=sys.stderr)
        return 0 if passed else 1

    if args.command == "compare-lighting":
        if len(args.pairs) % 2:
            parser.error("compare-lighting expects REF RENDER pairs (even number of paths)")
        reports = []
        for ref_p, ren_p in zip(args.pairs[0::2], args.pairs[1::2], strict=True):
            rep = analyze_lighting_match(ref_p, ren_p)
            reports.append(rep)
            d = rep["deltas"]
            print(
                f"[LIGHTING QA] {'PASS' if rep['passed'] else 'FAIL'} | {ren_p.name} vs "
                f"{ref_p.name} | exposure={d['exposure_stops']:+.2f}st "
                f"shadows={d['shadow_stops']:+.2f}st lit={d['lit_share']:+.2f} "
                f"warm={d['warmth']:+.2f} localC×{d['local_contrast_ratio']:.2f}"
            )
            for iss in rep["issues"]:
                print(f"  [ISSUE] {iss}", file=sys.stderr)
            for hint in rep["hints"]:
                print(f"  [HINT] {hint}", file=sys.stderr)
        if args.json is not None:
            args.json.parent.mkdir(parents=True, exist_ok=True)
            args.json.write_text(
                json.dumps(reports, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
            )
        return 0 if all(r["passed"] for r in reports) else 1

    if args.command == "plan-lighting":
        plan = plan_scene_lighting(load_manifest(args.manifest))
        sun = plan["sun"]
        print(
            f"[LIGHTING PLAN] {'PASS' if plan['passed'] else 'FAIL'} | sun elevation="
            f"{sun['elevation_deg']:.1f}° rotation={sun['rotation_deg']:.1f}°"
        )
        for shot in plan["shots"]:
            sug = shot["suggested_sun_rotation_deg"]
            print(
                f"  {shot['camera']}: {shot['class']} ({shot['sun_angle_deg']:.0f}°, "
                f"rot {shot['sun_rotation_deg']:.0f}°)"
                + (f" -> 建议 sun_rotation_override_deg={sug}" if sug is not None else "")
            )
            for iss in shot["issues"]:
                print(f"    [ISSUE] {iss}", file=sys.stderr)
        return 0 if plan["passed"] else 1

    if args.command == "check-albedo":
        res = audit_pbr_albedo_textures(args.manifest)
        print(
            f"[ALBEDO QA] {'PASS' if res['passed'] else 'FAIL'} | "
            f"checked={res['checked']}, skipped_missing={res['skipped_missing']}"
        )
        for v in res["violations"]:
            print(f"  [VIOLATION] {v}", file=sys.stderr)
        return 0 if res["passed"] else 1

    if args.command == "gate25":
        res = run_gate25_audit(
            args.manifest, min_resolution=args.min_res, strict_content=args.strict_content
        )
        cov = res["coverage"]
        alb = res["albedo"]
        con = res["content"]
        inv = res["inventory"]
        print(
            f"[GATE 2.5] {'PASS' if res['passed'] else 'FAIL'} | "
            f"coverage={cov['present']}/{cov['total_expected']} ({cov['coverage_pct']:.1f}%), "
            f"albedo_checked={alb['checked']}, albedo_violations={len(alb['violations'])}, "
            f"ref_content_checked={con['checked']}, ref_content_flagged={len(con['findings'])}, "
            f"inventory_gaps={0 if inv['passed'] else len(inv['warnings'])}"
        )
        for msg in cov["missing"] + cov["undersized"] + cov["corrupt"] + alb["violations"]:
            print(f"  [FAIL] {msg}", file=sys.stderr)
        soft = "FAIL" if args.strict_content else "WARN"
        for rel, warns in con["findings"].items():
            for w in warns:
                print(f"  [{soft}] {rel}: {w}", file=sys.stderr)
        for w in inv["warnings"]:
            tag = "INFO" if w.startswith("NO_INVENTORY") else soft
            print(f"  [{tag}] {w}", file=sys.stderr)
        return 0 if res["passed"] else 1

    if args.command == "review-template":
        payload = build_visual_review_checklist(args.scene_id, args.image)
        rendered_json = json.dumps(payload, indent=2, ensure_ascii=False)
        if args.out is not None:
            args.out.parent.mkdir(parents=True, exist_ok=True)
            args.out.write_text(rendered_json + "\n", encoding="utf-8")
        print(rendered_json)
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
