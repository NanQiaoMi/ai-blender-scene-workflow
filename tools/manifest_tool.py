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
- Headless-safe `bmesh` construction with UV layer and `SLOT_*` placeholder material.
"""

from __future__ import annotations

from pathlib import Path

ASSET_ID = "{asset_id}"
DIMENSIONS_M = ({width_x}, {depth_y}, {height_z})  # (width_x, depth_y, height_z)
PRIMARY_SLOT = "{primary_slot}"


def build_asset() -> object:
    """Build `{asset_id}` in Blender using headless-safe `bmesh` and return its root object."""
    import bmesh
    import bpy

    wx, dy, hz = DIMENSIONS_M
    mesh = bpy.data.meshes.new(f"{{ASSET_ID}}_mesh")
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for vert in bm.verts:
        vert.co.x *= wx
        vert.co.y *= dy
        vert.co.z = (vert.co.z + 0.5) * hz

    bm.normal_update()
    uv_layer = bm.loops.layers.uv.verify()
    for face in bm.faces:
        normal = face.normal
        for loop in face.loops:
            co = loop.vert.co
            if abs(normal.z) >= max(abs(normal.x), abs(normal.y)):
                u, v = (co.x / max(wx, 1e-5)) + 0.5, (co.y / max(dy, 1e-5)) + 0.5
            elif abs(normal.x) >= abs(normal.y):
                u, v = (co.y / max(dy, 1e-5)) + 0.5, co.z / max(hz, 1e-5)
            else:
                u, v = (co.x / max(wx, 1e-5)) + 0.5, co.z / max(hz, 1e-5)
            loop[uv_layer].uv = (u, v)

    bm.to_mesh(mesh)
    bm.free()
    mesh.update()

    slot_mat = bpy.data.materials.get(PRIMARY_SLOT) or bpy.data.materials.new(name=PRIMARY_SLOT)
    mesh.materials.append(slot_mat)

    obj = bpy.data.objects.new(ASSET_ID, mesh)
    bpy.context.scene.collection.objects.link(obj)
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
    seen_zones: set[str] = set()
    for zone in manifest.get("zones", []):
        zid = zone["id"]
        if zid in seen_zones:
            errors.append(f"Duplicate zone id: `{zid}`")
        seen_zones.add(zid)

    seen_cameras: set[str] = set()
    for cam in manifest.get("cameras", []):
        cid = cam["id"]
        if cid in seen_cameras:
            errors.append(f"Duplicate camera id: `{cid}`")
        seen_cameras.add(cid)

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

        if seen_zones and "zone" in asset and asset["zone"] not in seen_zones:
            errors.append(f"Asset `{aid}` references unknown zone id `{asset['zone']}`")

        seen_pivots: set[str] = set()
        for pivot in asset.get("rig_pivots", []):
            pname = pivot["name"]
            if pname in seen_pivots:
                errors.append(f"Asset `{aid}` has duplicate rig pivot `{pname}`")
            seen_pivots.add(pname)

    seen_instances: set[str] = set()
    for group_name in ("instances", "override_instances"):
        for inst in manifest.get(group_name, []):
            iid = inst["id"]
            if iid in seen_instances:
                errors.append(f"Duplicate instance id: `{iid}`")
            seen_instances.add(iid)
            if inst["asset_id"] not in seen_assets:
                errors.append(
                    f"Instance `{iid}` in `{group_name}` references unknown "
                    f"asset_id `{inst['asset_id']}`"
                )
            if seen_zones and "zone" in inst and inst["zone"] not in seen_zones:
                errors.append(
                    f"Instance `{iid}` in `{group_name}` references unknown "
                    f"zone id `{inst['zone']}`"
                )

    seen_scatters: set[str] = set()
    for scatter in manifest.get("scatter_systems", []):
        sid = scatter["id"]
        if sid in seen_scatters:
            errors.append(f"Duplicate scatter system id: `{sid}`")
        seen_scatters.add(sid)
        for ref_aid in scatter.get("asset_ids", []):
            if ref_aid not in seen_assets:
                errors.append(f"Scatter system `{sid}` references unknown asset_id `{ref_aid}`")
        if seen_zones and "zone" in scatter and scatter["zone"] not in seen_zones:
            errors.append(f"Scatter system `{sid}` references unknown zone id `{scatter['zone']}`")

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
            slots = asset.get("material_slots") or []
            primary_slot = slots[0] if slots else "SLOT_PRIMARY"
            build_path.write_text(
                _BUILD_SCRIPT_TEMPLATE.format(
                    asset_id=aid,
                    asset_name=asset["name"],
                    width_x=dims["width_x"],
                    depth_y=dims["depth_y"],
                    height_z=dims["height_z"],
                    primary_slot=primary_slot,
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
        1
        for tex in textures
        if tex.get("mapping") in {"box_seamless", "ortho_project", "uv_pbr", "alpha_foliage"}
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

    zones = manifest.get("zones", [])
    cameras = manifest.get("cameras", [])
    instances = manifest.get("instances", [])
    override_instances = manifest.get("override_instances", [])
    scatters = manifest.get("scatter_systems", [])
    if zones:
        lines.append(f"- **Zones**: {len(zones)} ({', '.join(z['id'] for z in zones)})")
    if cameras:
        lines.append(f"- **Named Cameras**: {len(cameras)}")
    if instances or override_instances:
        lines.append(
            f"- **Instances**: {len(instances)} collection instances, "
            f"{len(override_instances)} override instances"
        )
    if scatters:
        total_scattered = sum(int(s.get("count", 0)) for s in scatters)
        lines.append(f"- **Scatter Systems**: {len(scatters)} (total count={total_scattered})")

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
