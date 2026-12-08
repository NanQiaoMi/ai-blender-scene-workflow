"""Headless Gate 3 detail-budget audit for every `bpy_script` asset of a scene.

Run with Blender (4.x / 5.x)::

    blender -b --factory-startup --python tools/blender_detail_audit.py -- \
        scenes/<scene>/scene_manifest.json --out scenes/<scene>/qa/detail_budget.json \
        [--assets id1,id2] [--strict]

Each asset's `build.py` is executed in a fresh empty scene (its ``build()`` function), the
evaluated meshes (modifiers applied) are measured with `blender_lib.detail_metrics`, and the
findings are written to a JSON report that `python -m tools.manifest_tool detail-report`
can summarise outside Blender.
"""

from __future__ import annotations

import argparse
import json
import runpy
import sys
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import bpy  # noqa: E402

from blender_lib.asset_qa import collect_detail_mesh_data  # noqa: E402
from blender_lib.detail_metrics import (  # noqa: E402
    compute_mesh_detail_metrics,
    evaluate_detail_budget,
    resolve_detail_budget,
)
from blender_lib.lookdev_plan import slot_families  # noqa: E402


def _parse(argv: list[str]) -> argparse.Namespace:
    p = argparse.ArgumentParser(prog="blender_detail_audit")
    p.add_argument("manifest", type=Path)
    p.add_argument("--out", type=Path, default=None)
    p.add_argument("--assets", default="", help="Comma-separated asset ids (default: all).")
    p.add_argument("--strict", action="store_true", help="Exit 1 when any asset has findings.")
    return p.parse_args(argv)


def audit_scene(manifest_path: Path, only: set[str] | None = None) -> dict:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    scene_dir = manifest_path.resolve().parent
    results: dict[str, dict] = {}
    family_map = slot_families(manifest, scene_dir)
    for asset in manifest.get("assets", []):
        aid = asset["id"]
        if only and aid not in only:
            continue
        if asset.get("source") != "bpy_script":
            continue
        if asset.get("split_of") and asset.get("status") == "planned":
            results[aid] = {"status": "planned_split_part"}  # scaffold only until D4/D7
            continue
        build_py = scene_dir / "assets" / aid / "build.py"
        if not build_py.is_file():
            results[aid] = {"status": "missing_build"}
            continue
        bpy.ops.wm.read_factory_settings(use_empty=True)
        try:
            ns = runpy.run_path(str(build_py), run_name=f"detail_audit_{aid}")
            ns["build"]()
        except Exception as exc:  # noqa: BLE001
            results[aid] = {
                "status": "build_error",
                "error": f"{type(exc).__name__}: {exc}",
                "trace": traceback.format_exc(limit=3),
            }
            continue
        data = collect_detail_mesh_data(list(bpy.context.scene.objects))
        budget = resolve_detail_budget(asset, manifest, family_map=family_map)
        metrics = compute_mesh_detail_metrics(
            data["verts"],
            data["faces"],
            face_materials=data["face_materials"],
            family_map=family_map,
        )
        issues = evaluate_detail_budget(
            metrics, budget, has_displacement=data["has_displacement"], label=aid
        )
        results[aid] = {
            "status": "ok",
            "tier": asset.get("tier"),
            "collection": asset.get("collection"),
            "has_displacement": data["has_displacement"],
            "metrics": metrics,
            "budget": {
                k: v for k, v in budget.items() if k not in ("material_rules", "family_map")
            },
            "issues": issues,
        }
        print(f"[DETAIL] {aid}: {len(issues)} finding(s)", flush=True)
    ok = [r for r in results.values() if r.get("status") == "ok"]
    return {
        "manifest": str(manifest_path),
        "blender": bpy.app.version_string,
        "assets": results,
        "family_map": family_map,
        "summary": {
            "audited": len(ok),
            "with_findings": sum(1 for r in ok if r["issues"]),
            "build_errors": sorted(a for a, r in results.items() if r["status"] == "build_error"),
        },
    }


def main() -> int:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    args = _parse(argv)
    only = {a.strip() for a in args.assets.split(",") if a.strip()} or None
    report = audit_scene(args.manifest, only)
    out = args.out or args.manifest.resolve().parent / "qa" / "detail_budget.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    s = report["summary"]
    print(
        f"[DETAIL] audited={s['audited']} with_findings={s['with_findings']} "
        f"build_errors={len(s['build_errors'])} -> {out}"
    )
    return 1 if args.strict and (s["with_findings"] or s["build_errors"]) else 0


if __name__ == "__main__":
    sys.exit(main())
