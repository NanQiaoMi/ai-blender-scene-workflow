"""Generic, config-driven lookdev and final render for any scene.

Check the plan anywhere (pure Python, seconds)::

    uv run python -m tools.lookdev plan scenes/<scene>/scene_manifest.json \
        [--json out.json] [--strict]

Render on the render machine (Blender 4.x / 5.1)::

    blender -b --factory-startup --python-exit-code 1 --python tools/lookdev.py -- \
        scenes/<scene>/scene_manifest.json [--cams Cam_01,Cam_04] [--moods day] [--no-render]

What a scene renders is decided by ``scenes/<scene>/lookdev.json`` (schemas/lookdev.schema.json):
materials per SLOT and accents, decals, assign rules, bevel, atmosphere, extra lights, shots.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from blender_lib.lookdev_plan import plan_from_manifest_path  # noqa: E402


def format_plan(plan: dict[str, Any]) -> str:
    s = plan["summary"]
    lines = [
        f"[lookdev] {plan['scene_dir']} config={plan.get('config_path') or '(none: defaults)'}",
        f"  materials={s['materials']} (slots={s['slots']}, textured={s['textured']}, "
        f"flat fallback={s['flat_fallback']}) assign rules={s['assign_rules']} "
        f"bevel assets={s['bevel_assets']} shots={s['shots']} moods={','.join(plan['moods'])}",
        "  " + f"{'slot':<24} | {'family (source)':<32} | {'kind':<8} | texture",
    ]
    for name, rec in plan["materials"].items():
        if not rec["is_slot"]:
            continue
        fam = f"{rec['family']} ({rec['family_source']})"
        lines.append(f"  {name:<24} | {fam:<32} | {rec['kind']:<8} | {rec['texture'] or '-'}")
    for issue in plan["issues"]:
        lines.append(f"  {issue['level'].upper():<7} {issue['code']}: {issue['message']}")
    lines.append(f"  errors={s['errors']} warnings={s['warnings']}")
    return "\n".join(lines)


def _cmd_plan(args: argparse.Namespace) -> int:
    plan = plan_from_manifest_path(Path(args.manifest))
    print(format_plan(plan))
    if args.json:
        out = Path(args.json)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(plan, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    if plan["summary"]["errors"]:
        return 1
    if args.strict and plan["summary"]["warnings"]:
        return 1
    return 0


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="tools.lookdev", description=__doc__.split("\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("plan", help="Resolve lookdev.json against the manifest and list issues")
    p.add_argument("manifest")
    p.add_argument("--json", help="Write the full plan as JSON")
    p.add_argument("--strict", action="store_true", help="Exit 1 on warnings too")
    p.set_defaults(func=_cmd_plan)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    return int(args.func(args))


def _blender_main() -> int:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(prog="tools/lookdev.py (Blender)")
    parser.add_argument("manifest")
    parser.add_argument("--cams", default="", help="Comma-separated camera ids to render")
    parser.add_argument("--moods", default="", help="Comma-separated moods (day,dusk)")
    parser.add_argument("--no-render", action="store_true", help="Build the scene, skip renders")
    args = parser.parse_args(argv)

    from blender_lib.lookdev_runtime import run_lookdev

    report = run_lookdev(
        Path(args.manifest).resolve(),
        cams={c.strip() for c in args.cams.split(",") if c.strip()} or None,
        moods={m.strip() for m in args.moods.split(",") if m.strip()} or None,
        render=not args.no_render,
    )
    return 1 if report.get("errors") else 0


if __name__ == "__main__":
    try:
        import bpy  # noqa: F401
    except ImportError:
        sys.exit(main())
    sys.exit(_blender_main())
