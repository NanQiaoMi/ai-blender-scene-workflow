"""Scene manifest validation, directory scaffolding, and cost-estimation summary tool."""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any

import jsonschema

DEFAULT_SCHEMA_PATH = (
    Path(__file__).resolve().parent.parent / "schemas" / "scene_manifest.schema.json"
)

_BUILD_SCRIPT_TEMPLATE = '''"""Standalone Blender build script for `{asset_id}` ({asset_name}).

Conventions:
- Units: real-world meters.
- Origin: bottom-center of bounding box at (0, 0, 0).
- Forward direction: -Y.
"""

from __future__ import annotations

from pathlib import Path

ASSET_ID = "{asset_id}"
DIMENSIONS_M = ({width_x}, {depth_y}, {height_z})  # (width_x, depth_y, height_z)


def build_asset() -> "object":
    """Build `{asset_id}` geometry in the active Blender scene and return its root object."""
    import bpy

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 0.0, DIMENSIONS_M[2] * 0.5))
    obj = bpy.context.active_object
    obj.name = ASSET_ID
    obj.scale = (DIMENSIONS_M[0], DIMENSIONS_M[1], DIMENSIONS_M[2])
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return obj


def main() -> None:
    """Build the asset and save standalone `asset.blend` next to this script."""
    import bpy

    bpy.ops.wm.read_factory_settings(use_empty=True)
    build_asset()
    out_blend = Path(__file__).resolve().parent / "asset.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(out_blend))


if __name__ == "__main__":
    main()
'''

_ASSEMBLE_SCRIPT_TEMPLATE = '''"""Master scene assembly and lighting runner for `{scene_id}`."""

from __future__ import annotations

from pathlib import Path

SCENE_DIR = Path(__file__).resolve().parent
MANIFEST_PATH = SCENE_DIR / "scene_manifest.json"


def main() -> None:
    """Assemble all assets and configure lighting from `scene_manifest.json`."""
    raise NotImplementedError(
        "Stage 5 assembly is wired in PR 3/PR 4 using blender_lib.scene_assembler."
    )


if __name__ == "__main__":
    main()
'''


def load_manifest(manifest_path: Path) -> dict[str, Any]:
    """Load a scene manifest JSON file into a dictionary."""
    raw = manifest_path.read_text(encoding="utf-8")
    data = json.loads(raw)
    if not isinstance(data, dict):
        raise ValueError(f"Manifest root must be a JSON object: {manifest_path}")
    return data


def validate_manifest(
    manifest_path: Path,
    schema_path: Path | None = None,
) -> list[str]:
    """Validate `manifest_path` against JSON Schema and semantic rules.

    Returns a list of human-readable error strings (empty list means valid).
    """
    resolved_schema = schema_path or DEFAULT_SCHEMA_PATH
    schema = json.loads(resolved_schema.read_text(encoding="utf-8"))
    validator = jsonschema.Draft202012Validator(schema)

    try:
        manifest = load_manifest(manifest_path)
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        return [f"Failed to load manifest: {exc}"]

    errors: list[str] = []
    for err in sorted(validator.iter_errors(manifest), key=lambda e: list(e.path)):
        loc = ".".join(str(part) for part in err.path) or "<root>"
        errors.append(f"Schema error at `{loc}`: {err.message}")

    if errors:
        return errors

    # Semantic checks beyond JSON Schema
    seen_textures: set[str] = set()
    for tex in manifest.get("textures", []):
        tid = tex["id"]
        if tid in seen_textures:
            errors.append(f"Duplicate texture id: `{tid}`")
        seen_textures.add(tid)

    seen_assets: set[str] = set()
    for asset in manifest.get("assets", []):
        aid = asset["id"]
        if aid in seen_assets:
            errors.append(f"Duplicate asset id: `{aid}`")
        seen_assets.add(aid)

        if asset.get("source") == "polyhaven" and not str(asset.get("polyhaven_query", "")).strip():
            errors.append(f"Asset `{aid}` uses source `polyhaven` but lacks `polyhaven_query`")

        if seen_textures:
            for mat_id in asset.get("materials", []):
                if mat_id not in seen_textures:
                    errors.append(
                        f"Asset `{aid}` references unknown texture/material id `{mat_id}`"
                    )

    return errors


def scaffold_scene(manifest_path: Path, *, overwrite: bool = False) -> dict[str, list[Path]]:
    """Create directories and starter Blender scripts for a validated manifest."""
    errors = validate_manifest(manifest_path)
    if errors:
        joined = "\n  - ".join(errors)
        raise ValueError(f"Invalid manifest `{manifest_path}`:\n  - {joined}")

    manifest = load_manifest(manifest_path)
    scene_dir = manifest_path.parent

    created_dirs: list[Path] = []
    created_files: list[Path] = []
    skipped_files: list[Path] = []

    for rel_dir in ("refs", "refs/textures", "refs/assets", "assets", "renders"):
        target_dir = scene_dir / rel_dir
        if not target_dir.exists():
            target_dir.mkdir(parents=True, exist_ok=True)
            created_dirs.append(target_dir)

    assemble_path = scene_dir / "assemble.py"
    if overwrite or not assemble_path.exists():
        assemble_path.write_text(
            _ASSEMBLE_SCRIPT_TEMPLATE.format(scene_id=manifest["scene_id"]),
            encoding="utf-8",
        )
        created_files.append(assemble_path)
    else:
        skipped_files.append(assemble_path)

    for asset in manifest["assets"]:
        aid = asset["id"]
        if asset["source"] != "bpy_script":
            continue

        ref_dir = scene_dir / "refs" / "assets" / aid
        if not ref_dir.exists():
            ref_dir.mkdir(parents=True, exist_ok=True)
            created_dirs.append(ref_dir)

        asset_dir = scene_dir / "assets" / aid
        if not asset_dir.exists():
            asset_dir.mkdir(parents=True, exist_ok=True)
            created_dirs.append(asset_dir)

        build_path = asset_dir / "build.py"
        if overwrite or not build_path.exists():
            dims = asset["dimensions_m"]
            build_path.write_text(
                _BUILD_SCRIPT_TEMPLATE.format(
                    asset_id=aid,
                    asset_name=asset["name"],
                    width_x=dims["width_x"],
                    depth_y=dims["depth_y"],
                    height_z=dims["height_z"],
                ),
                encoding="utf-8",
            )
            created_files.append(build_path)
        else:
            skipped_files.append(build_path)

    return {
        "created_dirs": created_dirs,
        "created_files": created_files,
        "skipped_files": skipped_files,
    }


def summarize_manifest(manifest_path: Path) -> str:
    """Return a concise Markdown breakdown and estimated `gpt-image` call count."""
    manifest = load_manifest(manifest_path)
    assets = manifest.get("assets", [])
    textures = manifest.get("textures", [])

    tier_counts = Counter(asset["tier"] for asset in assets)
    source_counts = Counter(asset["source"] for asset in assets)

    asset_image_calls = sum(
        1 for asset in assets for view in asset.get("views_required", []) if view != "none"
    )
    texture_image_calls = sum(
        1 for tex in textures if tex.get("mapping") in {"box_seamless", "ortho_project"}
    )
    concept_call = 1 if manifest.get("master_concept") else 0
    total_calls = concept_call + asset_image_calls + texture_image_calls

    lines = [
        f"# Scene Summary: {manifest['title']} (`{manifest['scene_id']}`)",
        "",
        f"- **Style**: {manifest['style']['art_direction']}",
        f"- **Texture Strategy**: `{manifest['style']['texture_strategy']}`",
        f"- **Total Assets**: {len(assets)}",
        (
            "  - By tier: "
            f"hero={tier_counts['hero']}, mid={tier_counts['mid']}, "
            f"small={tier_counts['small']}, foliage={tier_counts['foliage']}"
        ),
        (
            "  - By source: "
            f"bpy_script={source_counts['bpy_script']}, "
            f"polyhaven={source_counts['polyhaven']}, "
            f"ai_3d_mesh={source_counts['ai_3d_mesh']}"
        ),
        f"- **Shared Textures**: {len(textures)}",
        (
            "- **Estimated `gpt-image` API Calls**: "
            f"{total_calls} (concept={concept_call}, "
            f"asset_views={asset_image_calls}, textures={texture_image_calls})"
        ),
    ]
    return "\n".join(lines)


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m tools.manifest_tool",
        description="Validate, scaffold, and summarize scene_manifest.json files.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_val = sub.add_parser(
        "validate", help="Validate scene_manifest.json against schema and rules."
    )
    p_val.add_argument("manifest", type=Path, help="Path to scene_manifest.json")
    p_val.add_argument("--schema", type=Path, default=None, help="Optional custom JSON schema path")

    p_scaf = sub.add_parser("scaffold", help="Generate scene directories and starter build.py.")
    p_scaf.add_argument("manifest", type=Path, help="Path to scene_manifest.json")
    p_scaf.add_argument(
        "--overwrite",
        action="store_true",
        help="Overwrite existing build.py and assemble.py scripts.",
    )

    p_sum = sub.add_parser("summary", help="Print asset counts and API call estimate.")
    p_sum.add_argument("manifest", type=Path, help="Path to scene_manifest.json")
    return parser


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint for manifest validation and scaffolding."""
    parser = _build_parser()
    args = parser.parse_args(argv)

    if args.command == "validate":
        errors = validate_manifest(args.manifest, schema_path=args.schema)
        if errors:
            for err in errors:
                print(f"[ERROR] {err}", file=sys.stderr)
            return 1
        print(f"[OK] Valid scene manifest: {args.manifest}")
        return 0

    if args.command == "scaffold":
        try:
            report = scaffold_scene(args.manifest, overwrite=args.overwrite)
        except ValueError as exc:
            print(f"[ERROR] {exc}", file=sys.stderr)
            return 1
        print(
            f"[OK] Scaffolded `{args.manifest.parent}`: "
            f"{len(report['created_dirs'])} dirs, "
            f"{len(report['created_files'])} files created, "
            f"{len(report['skipped_files'])} skipped."
        )
        return 0

    if args.command == "summary":
        errors = validate_manifest(args.manifest)
        if errors:
            for err in errors:
                print(f"[ERROR] {err}", file=sys.stderr)
            return 1
        print(summarize_manifest(args.manifest))
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
