"""Scene manifest validation, directory scaffolding, job compilation, and coverage tools."""

from __future__ import annotations

import argparse
import json
import os
import sys
from collections import Counter
from pathlib import Path
from typing import Any

import jsonschema

from blender_lib.screen_budget import effective_tier

DEFAULT_SCHEMA_PATH = (
    Path(__file__).resolve().parent.parent / "schemas" / "scene_manifest.schema.json"
)
TEXTURE_GEN_MAPPINGS = {
    "box_seamless",
    "ortho_project",
    "uv_pbr",
    "alpha_foliage",
    "sheer_fabric",
    "decal_double_sided",
}
_CLAY_VIEW_TYPES = {"clay_ortho", "clay_turnaround_4view"}
_MAX_PROP_SHEET_ITEMS = 6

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
    # Enforce canonical 1 UV = 1m metric mapping (material Mapping controls tile_size_m).
    for face in bm.faces:
        normal = face.normal
        for loop in face.loops:
            co = loop.vert.co
            if abs(normal.z) >= max(abs(normal.x), abs(normal.y)):
                u, v = co.x, co.y
            elif abs(normal.x) >= abs(normal.y):
                u, v = co.y, co.z
            else:
                u, v = co.x, co.z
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
    bpy.ops.wm.save_as_mainfile(filepath=str(out_blend), copy=True)


if __name__ == "__main__":
    main()
'''

_ASSEMBLE_SCRIPT_TEMPLATE = '''"""Master scene assembly and lighting runner for `{scene_id}`."""

from __future__ import annotations

import json
import sys
from pathlib import Path

SCENE_DIR = Path(__file__).resolve().parent
MANIFEST_PATH = SCENE_DIR / "scene_manifest.json"
ROOT_DIR = SCENE_DIR.parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))


def main() -> None:
    """Assemble all assets, configure physical lighting & Cycles, and run Gate 4 QA."""
    import bpy

    from blender_lib import asset_qa, lighting_env, scene_assembler

    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    scene_assembler.assemble_scene(MANIFEST_PATH)
    lighting_env.setup_four_layer_lighting(manifest)
    lighting_env.setup_atmosphere(manifest)
    lighting_env.configure_cycles_and_compositor()
    qa_report = asset_qa.audit_assembled_scene(manifest=manifest)
    if not qa_report["passed"]:
        joined = "\\n - ".join(qa_report["errors"])
        raise RuntimeError(f"Gate 4 scene QA failed:\\n - {{joined}}")
    out_blend = SCENE_DIR / "scene_assembled.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(out_blend), copy=True)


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

    seen_rings: set[str] = set()
    for ring_entry in manifest.get("world_rings", []):
        rid = ring_entry["id"]
        if rid in seen_rings:
            errors.append(f"Duplicate world_ring id: `{rid}`")
        seen_rings.add(rid)

    seen_bible: set[str] = set()
    for plate in manifest.get("visual_bible", []):
        bid = plate["id"]
        if bid in seen_bible:
            errors.append(f"Duplicate visual_bible id: `{bid}`")
        seen_bible.add(bid)

    seen_cameras: set[str] = set()
    for cam in manifest.get("cameras", []):
        cid = cam["id"]
        if cid in seen_cameras:
            errors.append(f"Duplicate camera id: `{cid}`")
        seen_cameras.add(cid)

    seen_textures: set[str] = set()
    seen_slots: set[str] = set()
    for tex in manifest.get("textures", []):
        tid = tex["id"]
        if tid in seen_textures:
            errors.append(f"Duplicate texture id: `{tid}`")
        seen_textures.add(tid)
        slot_name = tex.get("slot_name")
        if slot_name:
            if slot_name in seen_slots:
                errors.append(f"Duplicate texture slot_name: `{slot_name}`")
            seen_slots.add(slot_name)

    is_v3 = manifest.get("schema_version") == "3.0"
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

        if seen_rings and "layer_ring" in asset and asset["layer_ring"] not in seen_rings:
            # Allow matching either ring enum name or world_rings[].id
            ring_enums = {r["ring"] for r in manifest.get("world_rings", [])}
            if asset["layer_ring"] not in ring_enums:
                errors.append(
                    f"Asset `{aid}` references unknown layer_ring `{asset['layer_ring']}`"
                )

        seen_pivots: set[str] = set()
        for pivot in asset.get("rig_pivots", []):
            pname = pivot["name"]
            if pname in seen_pivots:
                errors.append(f"Asset `{aid}` has duplicate rig pivot `{pname}`")
            seen_pivots.add(pname)

        if is_v3 and asset.get("source") == "bpy_script":
            tier = effective_tier(asset, manifest)
            views = set(asset.get("views_required") or [])
            if not asset.get("material_slots"):
                errors.append(
                    f"v3 Asset `{aid}` uses `bpy_script` and must declare "
                    "non-empty `material_slots`"
                )
            # Kit-generated pieces (docs/ENV_KITS.md) are reference-free procedural parts: their
            # fidelity is judged by the detail budget + the replication loop, not by per-asset
            # concept views, so they keep views_required ["none"] and never trigger image jobs.
            kit_owned = isinstance(asset.get("generated_by"), dict)
            if tier in {"hero", "mid"} and not kit_owned:
                if not views or views == {"none"}:
                    errors.append(
                        f"v3 {tier} asset `{aid}` must declare non-empty `views_required` "
                        "(cannot omit or set ['none'])"
                    )
                else:
                    if "isolated_color" not in views:
                        errors.append(
                            f"v3 {tier} asset `{aid}` must include `isolated_color` "
                            "in `views_required`"
                        )
                    if not (views & _CLAY_VIEW_TYPES):
                        errors.append(
                            f"v3 {tier} asset `{aid}` must include `clay_ortho` or "
                            "`clay_turnaround_4view` in `views_required`"
                        )
            if tier == "hero" and len(asset.get("subparts") or []) < 2:
                errors.append(
                    f"v3 hero asset `{aid}` must declare at least 2 articulated `subparts`"
                )
            if tier == "small" and views != {"none"}:
                if asset.get("closeup_visible"):
                    if "isolated_color" not in views or not (views & _CLAY_VIEW_TYPES):
                        errors.append(
                            f"v3 closeup_visible small asset `{aid}` must include `isolated_color` "
                            "and `clay_ortho`/`clay_turnaround_4view` in `views_required`"
                        )
                elif not asset.get("prop_sheet_group") and not (
                    "isolated_color" in views and (views & _CLAY_VIEW_TYPES)
                ):
                    errors.append(
                        f"v3 small asset `{aid}` must set `prop_sheet_group` or standalone views"
                    )

    seen_vignettes: set[str] = set()
    for vig in manifest.get("vignettes", []):
        vid = vig["id"]
        if vid in seen_vignettes:
            errors.append(f"Duplicate vignette id: `{vid}`")
        seen_vignettes.add(vid)
        hero_aid = vig.get("hero_asset_id")
        if hero_aid and hero_aid not in seen_assets:
            errors.append(f"Vignette `{vid}` references unknown hero_asset_id `{hero_aid}`")
        for pid in vig.get("prop_asset_ids", []):
            if pid not in seen_assets:
                errors.append(f"Vignette `{vid}` references unknown prop asset_id `{pid}`")
        if seen_zones and "zone" in vig and vig["zone"] not in seen_zones:
            errors.append(f"Vignette `{vid}` references unknown zone id `{vig['zone']}`")
        if seen_rings and "ring" in vig:
            ring_enums = {r["ring"] for r in manifest.get("world_rings", [])}
            if vig["ring"] not in seen_rings and vig["ring"] not in ring_enums:
                errors.append(f"Vignette `{vid}` references unknown ring `{vig['ring']}`")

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

    errors.extend(_inventory_reference_errors(manifest, seen_assets, seen_zones, seen_textures))
    return errors


def _inventory_reference_errors(
    manifest: dict[str, Any],
    asset_ids: set[str],
    zone_ids: set[str],
    texture_ids: set[str],
) -> list[str]:
    """Referential integrity of the optional `inventory` block (broken refs are errors)."""
    inv = manifest.get("inventory") or {}
    errors: list[str] = []
    seen: set[str] = set()
    for kind, key in (("props", "asset_id"), ("surfaces", "material")):
        for item in inv.get(kind, []):
            iid = item["id"]
            if iid in seen:
                errors.append(f"Duplicate inventory id: `{iid}`")
            seen.add(iid)
            if zone_ids and "zone" in item and item["zone"] not in zone_ids:
                errors.append(f"Inventory `{iid}` references unknown zone id `{item['zone']}`")
            ref = item[key]
            if key == "asset_id" and ref not in asset_ids:
                errors.append(f"Inventory `{iid}` references unknown asset_id `{ref}`")
            if key == "material" and ref not in texture_ids and not _material_in_use(manifest, ref):
                errors.append(
                    f"Inventory `{iid}` references material `{ref}` that is neither a texture id "
                    "nor listed in any asset `materials`"
                )
    return errors


def _material_in_use(manifest: dict[str, Any], material: str) -> bool:
    return any(material in (a.get("materials") or []) for a in manifest.get("assets", []))


def count_asset_placements(manifest: dict[str, Any]) -> dict[str, int]:
    """How many copies of each asset assembly will place in the scene.

    Mirrors `blender_lib.scene_assembler`: every asset is placed once at its own transform,
    plus one per `instances` / `override_instances` entry, plus each scatter system's
    `count` (split evenly across its `asset_ids`, rounded up).
    """
    counts: dict[str, int] = {a["id"]: 1 for a in manifest.get("assets", [])}
    for group in ("instances", "override_instances"):
        for inst in manifest.get(group, []):
            counts[inst["asset_id"]] = counts.get(inst["asset_id"], 0) + 1
    for scatter in manifest.get("scatter_systems", []):
        ids = list(scatter.get("asset_ids") or [])
        if not ids:
            continue
        share = -(-int(scatter["count"]) // len(ids))
        for aid in ids:
            counts[aid] = counts.get(aid, 0) + share
    return counts


def check_inventory(manifest_path: Path) -> dict[str, Any]:
    """Check the manifest actually builds what the reference inventory says the shot shows.

    * props: ``count_min`` copies of ``asset_id`` must be placed (assets + instances +
      scatter); an asset assigned to a different zone than the inventory item is flagged;
    * surfaces: some asset in the item's zone must use ``material``.

    Gaps are *warnings* (the manifest is still buildable); broken references are reported by
    `validate_manifest` as errors. A manifest without an inventory gets one advisory warning.
    """
    manifest = load_manifest(manifest_path)
    inv = manifest.get("inventory") or {}
    assets = {a["id"]: a for a in manifest.get("assets", [])}
    placed = count_asset_placements(manifest)
    warnings: list[str] = []
    props_report: list[dict[str, Any]] = []
    surfaces_report: list[dict[str, Any]] = []

    declared = bool(inv.get("props") or inv.get("surfaces"))
    if not declared:
        warnings.append(
            "NO_INVENTORY: manifest has no `inventory`; prop counts and surface materials read "
            "off the reference are not being checked (see prompts/00c_inventory_extraction.md)"
        )

    for item in inv.get("props", []):
        aid = item["asset_id"]
        n = placed.get(aid, 0)
        need = int(item["count_min"])
        ok = aid in assets and n >= need
        props_report.append(
            {"id": item["id"], "asset_id": aid, "count_min": need, "placed": n, "ok": ok}
        )
        if aid in assets and n < need:
            warnings.append(
                f"INVENTORY_UNDERCOUNT[{item['id']}]: reference shows >= {need} x "
                f"{item['label']} but the manifest places {n} x `{aid}`; add instances"
            )
        zone = item.get("zone")
        if aid in assets and zone and assets[aid].get("zone") not in (None, zone):
            warnings.append(
                f"INVENTORY_ZONE_MISMATCH[{item['id']}]: `{aid}` is assigned to zone "
                f"`{assets[aid].get('zone')}`, inventory expects `{zone}`"
            )

    for item in inv.get("surfaces", []):
        mat = item["material"]
        zone = item.get("zone")
        users = [
            a["id"]
            for a in assets.values()
            if mat in (a.get("materials") or []) and (zone is None or a.get("zone") == zone)
        ]
        surfaces_report.append(
            {"id": item["id"], "surface": item["surface"], "material": mat, "used_by": users}
        )
        if not users:
            where = f" in zone `{zone}`" if zone else ""
            warnings.append(
                f"SURFACE_MATERIAL_UNUSED[{item['id']}]: reference {item['surface']} is "
                f"`{mat}` but no asset{where} lists it in `materials`"
            )

    gaps = [w for w in warnings if not w.startswith("NO_INVENTORY")]
    return {
        "declared": declared,
        "props": props_report,
        "surfaces": surfaces_report,
        "warnings": warnings,
        "passed": not gaps,
    }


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

    world_rings = manifest.get("world_rings", [])
    visual_bible = manifest.get("visual_bible", [])
    vignettes = manifest.get("vignettes", [])
    closeup_small = sum(1 for a in assets if a.get("tier") == "small" and a.get("closeup_visible"))
    total_subparts = sum(len(a.get("subparts") or []) for a in assets)
    if world_rings:
        lines.append(f"- **World Rings**: {len(world_rings)}")
    if visual_bible:
        lines.append(f"- **Visual Bible Plates**: {len(visual_bible)}")
    if vignettes:
        lines.append(f"- **Storytelling Vignettes**: {len(vignettes)}")
    if closeup_small:
        lines.append(f"- **Closeup-Visible Small Props**: {closeup_small}")
    if total_subparts:
        lines.append(f"- **Articulated Subparts**: {total_subparts}")

    return "\n".join(lines)


def _resolve_scene_path(scene_dir: Path, raw: str) -> Path:
    p = Path(raw)
    return p if p.is_absolute() else (scene_dir / p)


def _rel_pos_path(target: Path, base_dir: Path) -> str:
    return Path(os.path.relpath(target.resolve(), base_dir.resolve())).as_posix()


def generate_image_jobs(
    manifest_path: Path,
    out_dir: Path | None = None,
    *,
    default_quality: str = "high",
    unlimited_cg_mode: bool = False,
) -> dict[str, Any]:
    """Compile deterministic `gpt-image` batch job files from a validated `scene_manifest.json`."""
    errors = validate_manifest(manifest_path)
    if errors:
        joined = "\n  - ".join(errors)
        raise ValueError(f"Invalid manifest `{manifest_path}`:\n  - {joined}")

    manifest = load_manifest(manifest_path)
    effective_cg = bool(unlimited_cg_mode or manifest.get("cg_profile") == "game_cg")
    scene_dir = manifest_path.parent.resolve()
    refs_root = (scene_dir / "refs").resolve()
    jobs_dir = out_dir.resolve() if out_dir is not None else refs_root

    master_rel = manifest.get("master_concept") or "refs/00_master_concept.png"
    master_abs = _resolve_scene_path(scene_dir, master_rel).resolve()
    art_dir = manifest["style"]["art_direction"]
    title = manifest["title"]

    bible_by_id: dict[str, Path] = {}
    material_board_abs: Path | None = None
    zone_bible_abs: dict[str, Path] = {}

    visual_bible_jobs: list[dict[str, Any]] = []
    expected_outputs: list[Path] = []
    seen_abs_outputs: set[Path] = set()

    def _register_output(path: Path) -> None:
        resolved = path.resolve()
        if resolved in seen_abs_outputs:
            raise ValueError(f"Duplicate generated job output path: `{resolved}`")
        seen_abs_outputs.add(resolved)
        expected_outputs.append(resolved)

    # 1. Master concept + Visual Bible plates
    _register_output(master_abs)
    visual_bible_jobs.append(
        {
            "id": "00_master_concept",
            "mode": "generate",
            "size": "1536x1024",
            "quality": default_quality,
            "out": _rel_pos_path(master_abs, jobs_dir),
            "prompt": (
                f"Create a highly detailed, physically grounded cinematic 3D film environment "
                f"concept art of {title}. Style: {art_dir}. "
                "Natural 35mm cinema lens, clear foreground/midground/background depth planes, "
                "authentic architectural reveals, overhangs, bevels, and physical lighting "
                "contrast. Zero watermarks, zero text labels."
            ),
        }
    )

    for plate in manifest.get("visual_bible", []):
        pid = plate["id"]
        plate_abs = _resolve_scene_path(scene_dir, plate["path"]).resolve()
        bible_by_id[pid] = plate_abs
        if plate["category"] == "material_board" and material_board_abs is None:
            material_board_abs = plate_abs
        for zone in manifest.get("zones", []):
            zid = zone["id"]
            if zid in pid or zid in plate["path"]:
                zone_bible_abs.setdefault(zid, plate_abs)

        if plate_abs == master_abs:
            continue
        _register_output(plate_abs)
        ref_paths = [bible_by_id.get(rid, master_abs) for rid in (plate.get("ref_ids") or [])] or [
            master_abs
        ]
        prompt_text = (plate.get("prompt") or "").strip() or (
            f"Using the attached master concept art strictly as the style, material patina, "
            f"and lighting anchor, render a clear 3D-modeling-ready {plate['category']} plate "
            f"for {plate.get('description') or pid}. Style: {art_dir}. Zero people, zero text."
        )
        visual_bible_jobs.append(
            {
                "id": pid,
                "mode": "edit",
                "refs": [_rel_pos_path(rp, jobs_dir) for rp in ref_paths],
                "size": plate.get("size") or "1536x1024",
                "quality": default_quality,
                "out": _rel_pos_path(plate_abs, jobs_dir),
                "prompt": prompt_text,
            }
        )

    # 2. Asset reference breakdown jobs (Hero + Mid + closeup-visible Small + chunked prop sheets)
    asset_refs_jobs: list[dict[str, Any]] = []
    sheet_groups: dict[str, list[dict[str, Any]]] = {}

    for asset in manifest.get("assets", []):
        if asset.get("source") != "bpy_script":
            continue
        aid = asset["id"]
        tier = effective_tier(asset, manifest)
        views = list(asset.get("views_required") or [])
        if views == ["none"]:
            continue

        desc = (asset.get("description") or asset["name"]).strip()
        subparts = asset.get("subparts") or []
        subparts_hint = (
            " Construction subparts: " + ", ".join(sp["name"] for sp in subparts) + "."
            if subparts
            else ""
        )
        anchor_abs = zone_bible_abs.get(asset.get("zone", ""), master_abs)
        anchor_rel = _rel_pos_path(anchor_abs, jobs_dir)
        asset_ref_dir = refs_root / "assets" / aid

        def _append_isolated(
            *,
            _aid: str = aid,
            _desc: str = desc,
            _sub: str = subparts_hint,
            _anchor_rel: str = anchor_rel,
            _dir: Path = asset_ref_dir,
            _name: str = asset["name"],
        ) -> None:
            out_p = (_dir / "isolated_color.png").resolve()
            _register_output(out_p)
            asset_refs_jobs.append(
                {
                    "id": f"{_aid}__isolated_color",
                    "mode": "edit",
                    "refs": [_anchor_rel],
                    "size": "1024x1024",
                    "quality": default_quality,
                    "out": _rel_pos_path(out_p, jobs_dir),
                    "prompt": (
                        f"Using the attached scene concept image strictly as the visual anchor, "
                        f"isolate ONLY the single complete object: {_name} ({_desc}).{_sub} "
                        "Reconstruct occluded sides and hardware joints on a clean solid neutral "
                        "gray background (#E4E4E4), 3/4 view, zero other props, zero text."
                    ),
                }
            )

        def _append_clay(
            *,
            _aid: str = aid,
            _desc: str = desc,
            _sub: str = subparts_hint,
            _anchor_rel: str = anchor_rel,
            _dir: Path = asset_ref_dir,
            _name: str = asset["name"],
        ) -> None:
            out_p = (_dir / "clay_ortho.png").resolve()
            _register_output(out_p)
            asset_refs_jobs.append(
                {
                    "id": f"{_aid}__clay_ortho",
                    "mode": "edit",
                    "refs": [_anchor_rel],
                    "size": "1536x1024",
                    "quality": default_quality,
                    "out": _rel_pos_path(out_p, jobs_dir),
                    "prompt": (
                        f"Using the attached reference image, generate a precision 4-view matte "
                        f"light-gray clay turnaround sheet (Front | Right Side | Back | 3/4) on "
                        f"a solid mid-gray background of ONLY {_name} ({_desc}).{_sub} "
                        "Untextured matte clay (#C8C8C8), crisp reveals, bevels, and 2-4mm "
                        "shadow gaps, zero text, zero color."
                    ),
                }
            )

        def _append_closeup(
            region: str,
            idx: int,
            *,
            _aid: str = aid,
            _desc: str = desc,
            _anchor_rel: str = anchor_rel,
            _dir: Path = asset_ref_dir,
            _name: str = asset["name"],
        ) -> None:
            safe_slug = "".join(ch if ch.isalnum() or ch == "_" else "_" for ch in region.lower())
            out_p = (_dir / f"detail_closeup_{idx:02d}_{safe_slug}.png").resolve()
            _register_output(out_p)
            asset_refs_jobs.append(
                {
                    "id": f"{_aid}__closeup_{idx:02d}_{safe_slug}",
                    "mode": "edit",
                    "refs": [_anchor_rel],
                    "size": "1536x1024",
                    "quality": default_quality,
                    "out": _rel_pos_path(out_p, jobs_dir),
                    "prompt": (
                        f"Using the attached reference image, render a two-panel close-up detail "
                        f"study (Left: matte clay geometry; Right: physical PBR wear/color) "
                        f"focused strictly on `{region}` of {_name} ({_desc}). "
                        "Reveal bevels, fasteners, joints, and weather patina; zero text labels."
                    ),
                }
            )

        def _append_standalone_orthos(
            *,
            _aid: str = aid,
            _desc: str = desc,
            _sub: str = subparts_hint,
            _anchor_rel: str = anchor_rel,
            _dir: Path = asset_ref_dir,
            _name: str = asset["name"],
        ) -> None:
            view_specs = (
                ("front", "strict front orthographic elevation (-Y)"),
                ("back", "strict back orthographic elevation (+Y)"),
                ("left", "strict left side orthographic elevation (-X)"),
                ("right", "strict right side orthographic elevation (+X)"),
                ("top", "strict top-down orthographic plan view (+Z)"),
            )
            for v_key, v_desc in view_specs:
                out_v = (_dir / "views" / f"view_{v_key}.png").resolve()
                _register_output(out_v)
                asset_refs_jobs.append(
                    {
                        "id": f"{_aid}__view_{v_key}",
                        "mode": "edit",
                        "refs": [_anchor_rel],
                        "size": "1024x1024",
                        "quality": default_quality,
                        "out": _rel_pos_path(out_v, jobs_dir),
                        "prompt": (
                            f"Using the attached reference as style and proportions anchor, "
                            f"render a high-resolution standalone {v_desc} blueprint of ONLY "
                            f"{_name} ({_desc}).{_sub} Clean neutral background (#E4E4E4), crisp "
                            "silhouette, flat shadowless illumination, zero text labels."
                        ),
                    }
                )

        if tier in {"hero", "mid"}:
            want_iso = not views or "isolated_color" in views
            want_clay = not views or bool(set(views) & _CLAY_VIEW_TYPES)
            if want_iso:
                _append_isolated()
            if want_clay:
                _append_clay()
            if effective_cg and tier == "hero":
                _append_standalone_orthos()
            detail_regions = list(asset.get("detail_regions") or [])
            if detail_regions:
                for idx, region in enumerate(detail_regions, start=1):
                    _append_closeup(region, idx)
            elif "detail_closeup" in views:
                _append_closeup("primary_joints_and_reveals", 1)
            if "subpart_exploded" in views:
                exp_out = (asset_ref_dir / "subpart_exploded.png").resolve()
                _register_output(exp_out)
                asset_refs_jobs.append(
                    {
                        "id": f"{aid}__subpart_exploded",
                        "mode": "edit",
                        "refs": [anchor_rel],
                        "size": "1536x1024",
                        "quality": default_quality,
                        "out": _rel_pos_path(exp_out, jobs_dir),
                        "prompt": (
                            f"Using the attached reference image, render an exploded matte clay "
                            f"structural breakdown of {asset['name']} ({desc}).{subparts_hint} "
                            "Solid light-gray background (#EAEAEA), zero text labels."
                        ),
                    }
                )
        elif tier == "small":
            has_standalone = bool(asset.get("closeup_visible")) or (
                "isolated_color" in views and bool(set(views) & _CLAY_VIEW_TYPES)
            )
            if has_standalone:
                _append_isolated()
                _append_clay()
                if effective_cg:
                    _append_standalone_orthos()
                for idx, region in enumerate(asset.get("detail_regions") or [], start=1):
                    _append_closeup(region, idx)
            else:
                group_name = asset.get("prop_sheet_group") or "misc_small"
                sheet_groups.setdefault(group_name, []).append(asset)
        else:  # foliage with explicit bpy_script views
            if "isolated_color" in views:
                _append_isolated()
            if set(views) & _CLAY_VIEW_TYPES:
                _append_clay()

    for group_name in sorted(sheet_groups):
        group_assets = sheet_groups[group_name]
        for chunk_idx, start in enumerate(
            range(0, len(group_assets), _MAX_PROP_SHEET_ITEMS), start=1
        ):
            chunk = group_assets[start : start + _MAX_PROP_SHEET_ITEMS]
            sheet_out = (refs_root / "props" / f"{group_name}_sheet_{chunk_idx:02d}.png").resolve()
            _register_output(sheet_out)
            item_lines = "; ".join(
                f"{i}) {a['name']} ({a.get('description') or a['id']})"
                for i, a in enumerate(chunk, start=1)
            )
            asset_refs_jobs.append(
                {
                    "id": f"prop_sheet__{group_name}_{chunk_idx:02d}",
                    "mode": "edit",
                    "refs": [_rel_pos_path(master_abs, jobs_dir)],
                    "size": "1536x1024",
                    "quality": default_quality,
                    "out": _rel_pos_path(sheet_out, jobs_dir),
                    "prompt": (
                        f"Using the attached scene concept image strictly as the style anchor, "
                        f"create a clean 2x3 studio reference sheet of ONLY these {len(chunk)} "
                        f"items on a solid gray background (#E5E5E5): {item_lines}. "
                        "Crisp 3/4 views, zero overlap, zero text labels."
                    ),
                }
            )

    # 3. Physical PBR / hand-painted texture jobs
    texture_jobs: list[dict[str, Any]] = []
    tex_anchor_abs = material_board_abs or master_abs
    tex_anchor_rel = _rel_pos_path(tex_anchor_abs, jobs_dir)

    for tex in manifest.get("textures", []):
        mapping = tex.get("mapping")
        if mapping not in TEXTURE_GEN_MAPPINGS:
            continue
        tid = tex["id"]
        raw_alb = tex.get("albedo_path") or f"refs/textures/{tid}_albedo.png"
        alb_abs = _resolve_scene_path(scene_dir, raw_alb).resolve()
        _register_output(alb_abs)
        tile_m = tex.get("real_world_tile_m") or tex.get("tile_size_m") or 1.0

        if mapping == "alpha_foliage":
            texture_jobs.append(
                {
                    "id": f"tex__{tid}",
                    "mode": "generate",
                    "size": "1024x1024",
                    "quality": default_quality,
                    "out": _rel_pos_path(alb_abs, jobs_dir),
                    "prompt": (
                        f"Clean flat top-down orthographic botanical sprite of "
                        f"{tex['description']} centered on a 100% pure uniform solid white "
                        "(#FFFFFF) background with generous clean white margin, crisp leaf "
                        "edges, zero drop shadow, zero text."
                    ),
                }
            )
        elif mapping in {"ortho_project", "decal_double_sided"}:
            texture_jobs.append(
                {
                    "id": f"tex__{tid}",
                    "mode": "edit",
                    "refs": [_rel_pos_path(master_abs, jobs_dir)],
                    "size": "1024x1024",
                    "quality": default_quality,
                    "out": _rel_pos_path(alb_abs, jobs_dir),
                    "prompt": (
                        f"Using the attached scene concept image as the style and era anchor, "
                        f"render a strictly flat FRONT ORTHOGRAPHIC 2D full-bleed graphic texture "
                        f"of: {tex['description']}. Fill 100% of the canvas edge-to-edge with zero "
                        "white margins, flat shadowless diffuse lighting, upright readable text, "
                        "calibrated sRGB 30..235 luminance."
                    ),
                }
            )
        else:
            texture_jobs.append(
                {
                    "id": f"tex__{tid}",
                    "mode": "edit",
                    "refs": [tex_anchor_rel],
                    "size": "1024x1024",
                    "quality": default_quality,
                    "out": _rel_pos_path(alb_abs, jobs_dir),
                    "prompt": (
                        f"Using the attached reference strictly as the palette and patina anchor, "
                        f"generate a seamlessly tileable top-down orthographic PBR albedo texture "
                        f"for {tex['description']} representing {tile_m}m x {tile_m}m. "
                        "Strictly shadowless flat diffuse illumination, calibrated luminance "
                        "(sRGB 30..240), zero baked AO or highlights, rich micro-grain."
                    ),
                }
            )

    # 4. Game-CG unlimited pack: decals, interior mapping atlases, trims & shot paintovers
    decal_jobs: list[dict[str, Any]] = []
    interior_jobs: list[dict[str, Any]] = []
    trim_jobs: list[dict[str, Any]] = []
    shot_paintover_jobs: list[dict[str, Any]] = []

    if effective_cg:
        master_rel_str = _rel_pos_path(master_abs, jobs_dir)
        decal_specs = (
            (
                "rain_streak_drip",
                "vertical dark rainwater runoff streaks with mineral stains below window sill",
            ),
            (
                "plaster_spall_brick",
                "peeling aged lime plaster patch revealing weathered red bricks underneath",
            ),
            (
                "wall_base_moss",
                "organic damp olive-green wall-base moss and creeping algae cluster",
            ),
            (
                "road_oil_grime",
                "subtle pavement oil stain and weathered grit puddle rim scatter",
            ),
            (
                "cast_iron_drain_grate",
                "weathered cast-iron street curb storm drain grate with rust patina",
            ),
            (
                "torn_vintage_poster",
                "faded sun-bleached nostalgic torn street wall poster without legible modern text",
            ),
        )
        for d_id, d_desc in decal_specs:
            d_out = (refs_root / "decals" / f"{d_id}.png").resolve()
            _register_output(d_out)
            decal_jobs.append(
                {
                    "id": f"decal__{d_id}",
                    "mode": "edit",
                    "refs": [tex_anchor_rel],
                    "size": "1024x1024",
                    "quality": default_quality,
                    "background": "transparent",
                    "output_format": "png",
                    "out": _rel_pos_path(d_out, jobs_dir),
                    "prompt": (
                        f"Using the attached material board strictly as color and patina anchor, "
                        f"generate an orthographic game-CG transparent PNG decal of {d_desc}. "
                        "Isolated centered silhouette with clean transparent background, "
                        "zero harsh cast shadows."
                    ),
                }
            )

        interior_themes = (
            (
                "classroom_day",
                "1980s sunlit wooden school classroom interior with desks and chalkboard",
            ),
            (
                "classroom_warm_lit",
                "cozy evening warm tungsten lit classroom interior with wooden rafters",
            ),
            (
                "living_room_day",
                "retro family living room interior with bookshelf, curtain, and cabinet",
            ),
            ("living_room_lit", "warm evening apartment living room with vintage floor lamp glow"),
            (
                "corner_shop_day",
                "nostalgic neighborhood tuck shop interior with stocked wooden shelves",
            ),
            ("corner_shop_lit", "warm amber lit corner shop interior with glass jars and counter"),
            (
                "study_desk_day",
                "quiet study room with wooden bookcase, stacked books, and window drapes",
            ),
            ("study_desk_lit", "warm evening study room with green banker lamp on wooden desk"),
            (
                "stairwell_corridor",
                "aged terrazzo apartment stairwell corridor with painted green dado",
            ),
            ("kitchen_pantry", "retro tiled kitchen interior with enamelware and hanging utensils"),
            (
                "workshop_studio",
                "cluttered artisan carpentry workshop interior with shelves and tools",
            ),
            ("attic_storage", "dim dusty attic storage room with timber beams and stacked crates"),
        )
        for i_id, i_desc in interior_themes:
            i_out = (refs_root / "interiors" / f"interior_{i_id}.png").resolve()
            _register_output(i_out)
            interior_jobs.append(
                {
                    "id": f"interior__{i_id}",
                    "mode": "edit",
                    "refs": [master_rel_str],
                    "size": "1024x1024",
                    "quality": default_quality,
                    "out": _rel_pos_path(i_out, jobs_dir),
                    "prompt": (
                        f"Using the attached scene concept as era and color anchor, render an "
                        f"Interior Mapping cubemap room view of a {i_desc}. "
                        "Deep perspective room interior with back wall, side walls, ceiling, "
                        "floor, and sheer curtains; clean rectangular frame, zero glass glare."
                    ),
                }
            )

        trim_out = (refs_root / "trims" / "arch_trim_albedo.png").resolve()
        _register_output(trim_out)
        trim_jobs.append(
            {
                "id": "trim__arch_trim_sheet",
                "mode": "edit",
                "refs": [tex_anchor_rel],
                "size": "1024x1024",
                "quality": default_quality,
                "out": _rel_pos_path(trim_out, jobs_dir),
                "prompt": (
                    "Using the attached swatch board as material anchor, generate a horizontal "
                    "AAA architectural Trim Sheet PBR albedo with 6 equal horizontal seamless "
                    "strips top to bottom: 1) chamfered stone plinth, 2) cornice timber molding, "
                    "3) galvanized gutter metal, 4) window sill drip strip, 5) worn stair nosing, "
                    "6) wrought iron bracket & bolts. Flat shadowless light, sRGB 30..240."
                ),
            }
        )

        cameras = list(manifest.get("cameras") or [])
        if not cameras and "camera" in manifest:
            cameras = [{"id": "main_hero_cam"}]
        for cam in cameras:
            cid = cam["id"]
            shot_out = (refs_root / "shots" / f"{cid}_target_paintover.png").resolve()
            _register_output(shot_out)
            shot_paintover_jobs.append(
                {
                    "id": f"shot_paintover__{cid}",
                    "mode": "edit",
                    "refs": [master_rel_str],
                    "size": "1536x1024",
                    "quality": default_quality,
                    "out": _rel_pos_path(shot_out, jobs_dir),
                    "prompt": (
                        f"Using the attached concept art as mood anchor, paint a AAA "
                        f"semi-realistic CG target frame for camera `{cid}` ({title}). "
                        "Show layered micro-weathering, damp puddles, backlit foliage, "
                        "interior window depth, negative-fill contrast, and cinematic mist."
                    ),
                }
            )

    written_files: dict[str, Path] = {}
    if out_dir is not None:
        jobs_dir.mkdir(parents=True, exist_ok=True)
        bundles: list[tuple[str, list[dict[str, Any]]]] = [
            ("visual_bible_jobs.json", visual_bible_jobs),
            ("asset_refs_jobs.json", asset_refs_jobs),
            ("texture_jobs.json", texture_jobs),
        ]
        if effective_cg:
            bundles.extend(
                [
                    ("decal_jobs.json", decal_jobs),
                    ("interior_jobs.json", interior_jobs),
                    ("trim_jobs.json", trim_jobs),
                    ("shot_paintover_jobs.json", shot_paintover_jobs),
                ]
            )
        for fname, job_list in bundles:
            target_file = jobs_dir / fname
            payload = {"defaults": {"quality": default_quality}, "jobs": job_list}
            target_file.write_text(
                json.dumps(payload, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            written_files[fname] = target_file

    return {
        "jobs_dir": jobs_dir,
        "visual_bible_jobs": visual_bible_jobs,
        "asset_refs_jobs": asset_refs_jobs,
        "texture_jobs": texture_jobs,
        "decal_jobs": decal_jobs,
        "interior_jobs": interior_jobs,
        "trim_jobs": trim_jobs,
        "shot_paintover_jobs": shot_paintover_jobs,
        "expected_outputs": expected_outputs,
        "written_files": written_files,
    }


def check_reference_coverage(
    manifest_path: Path,
    *,
    min_resolution: int = 512,
) -> dict[str, Any]:
    """Verify every expected generated reference and texture image exists and meets resolution."""
    from PIL import Image

    plan = generate_image_jobs(manifest_path, out_dir=None)
    expected: list[Path] = plan["expected_outputs"]
    scene_dir = manifest_path.parent.resolve()

    missing: list[str] = []
    undersized: list[str] = []
    corrupt: list[str] = []
    present = 0

    for img_path in expected:
        rel = _rel_pos_path(img_path, scene_dir)
        if not img_path.is_file():
            missing.append(rel)
            continue
        try:
            with Image.open(img_path) as im:
                w, h = im.size
        except Exception:  # noqa: BLE001
            corrupt.append(rel)
            continue
        if min(w, h) < min_resolution:
            undersized.append(f"{rel} ({w}x{h} < {min_resolution})")
            continue
        present += 1

    total = len(expected)
    coverage_pct = (100.0 * present / total) if total > 0 else 100.0
    passed = total > 0 and not missing and not undersized and not corrupt
    return {
        "total_expected": total,
        "present": present,
        "missing": missing,
        "undersized": undersized,
        "corrupt": corrupt,
        "coverage_pct": round(coverage_pct, 2),
        "passed": passed,
    }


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

    p_jobs = sub.add_parser(
        "gen-jobs", help="Compile visual bible, asset reference, and texture batch job JSONs."
    )
    p_jobs.add_argument("manifest", type=Path, help="Path to scene_manifest.json")
    p_jobs.add_argument(
        "--out-dir",
        type=Path,
        default=None,
        help="Output directory for job JSONs (defaults to <scene>/refs).",
    )
    p_jobs.add_argument(
        "--quality",
        type=str,
        default="high",
        help="Default image quality for compiled jobs (default: high).",
    )
    p_jobs.add_argument(
        "--unlimited-cg",
        action="store_true",
        help="Enable v4 game-CG unlimited packs (orthos, decals, interiors, trims, shots).",
    )

    p_inv = sub.add_parser(
        "inventory",
        help="Check prop counts / surface materials from `inventory` are placed and assigned.",
    )
    p_inv.add_argument("manifest", type=Path, help="Path to scene_manifest.json")
    p_inv.add_argument(
        "--strict", action="store_true", help="Exit 1 when any inventory gap is found."
    )

    p_cov = sub.add_parser(
        "coverage", help="Verify 100%% of expected reference and texture images exist on disk."
    )
    p_cov.add_argument("manifest", type=Path, help="Path to scene_manifest.json")
    p_cov.add_argument(
        "--min-res",
        type=int,
        default=512,
        help="Minimum allowed shorter edge resolution in pixels (default: 512).",
    )

    p_det = sub.add_parser(
        "detail-budget",
        help="Gate 3: texel density vs tier budgets, plus a summary of a Blender detail audit.",
    )
    p_det.add_argument("manifest", type=Path, help="Path to scene_manifest.json")
    p_det.add_argument(
        "--report",
        type=Path,
        default=None,
        help="blender_detail_audit JSON (default: <scene>/qa/detail_budget.json if present).",
    )
    p_det.add_argument(
        "--strict", action="store_true", help="Exit 1 on any mesh or texel-density finding."
    )
    p_scr = sub.add_parser(
        "screen-budget",
        help="Project every asset through every camera: derived tier, bevel, px/m, tile size.",
    )
    p_scr.add_argument("manifest", type=Path, help="Path to scene_manifest.json")
    p_scr.add_argument("--json", type=Path, default=None, help="Write the full report here.")
    p_scr.add_argument(
        "--all", action="store_true", help="List every asset, not only tier mismatches."
    )
    p_scr.add_argument(
        "--strict",
        action="store_true",
        help="Exit 1 when a declared tier is below the derived one (under-budgeted).",
    )
    p_kit = sub.add_parser(
        "kit-expand",
        help="Expand environments[] (room/corridor kits) into assets + generated build.py.",
    )
    p_kit.add_argument("manifest", type=Path, help="Path to scene_manifest.json")
    p_kit.add_argument(
        "--write",
        action="store_true",
        help="Write the manifest and build.py files (default: dry-run).",
    )
    p_kit.add_argument(
        "--prune", action="store_true", help="Remove generated entries the kits no longer produce."
    )
    p_split = sub.add_parser(
        "split-assets",
        help="Split box buildings (tools/asset_split.py) into planned sub-assets + instances.",
    )
    p_split.add_argument("manifest", type=Path, help="Path to scene_manifest.json")
    p_split.add_argument(
        "--write",
        action="store_true",
        help="Write the manifest and scaffold build.py files (default: dry-run).",
    )
    return parser


def run_split_assets(manifest_path: Path, *, write: bool) -> int:
    """`split-assets`: apply tools/asset_split.SPLITS; dry-run prints the parts."""
    import tempfile

    from tools.asset_split import scaffold_sub_assets, split_manifest

    manifest = load_manifest(manifest_path)
    new, rep = split_manifest(manifest)
    mode = "WRITE" if write else "DRY-RUN"
    print(
        f"[SPLIT {mode}] parents={len(rep['parents'])} sub_assets={len(rep['sub_assets'])} "
        f"instances={rep['instances']}"
    )
    for sub_rec in rep["sub_assets"]:
        print(f"  {sub_rec['id']:<50} {sub_rec['kind']:<9} x{sub_rec['placements']}")
    with tempfile.TemporaryDirectory() as tmp:
        probe = Path(tmp) / "scene_manifest.json"
        probe.write_text(json.dumps(new, ensure_ascii=False), encoding="utf-8")
        bad = validate_manifest(probe)
    for err in bad:
        print(f"[ERROR] {err}", file=sys.stderr)
    if bad:
        print("[FAIL] split manifest does not validate; nothing written", file=sys.stderr)
        return 1
    if not write:
        print("[DRY-RUN] re-run with --write to apply" if new != manifest else "[OK] up to date")
        return 0
    if new != manifest:
        manifest_path.write_text(
            json.dumps(new, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
    created = scaffold_sub_assets(new, manifest_path.resolve().parent)
    print(f"[OK] manifest {'written' if new != manifest else 'unchanged'}, {len(created)} build.py")
    return 0


def run_kit_expand(manifest_path: Path, *, write: bool, prune: bool) -> int:
    """`kit-expand`: print the plan diff; with ``write`` apply it. Exit 1 on KIT_* errors."""
    from blender_lib.kits.expand import expand_manifest, write_expansion

    manifest = load_manifest(manifest_path)
    scene_dir = manifest_path.resolve().parent
    res = expand_manifest(manifest, scene_dir, prune=prune)
    mode = "WRITE" if write else "DRY-RUN"
    n_env = len(manifest.get("environments") or [])
    print(
        f"[KIT-EXPAND {mode}] environments={n_env} added={len(res.added)} "
        f"updated={len(res.updated)} orphans={len(res.orphans)} pruned={len(res.pruned)}"
    )
    for aid in res.added:
        print(f"  + {aid}")
    for aid, fields in res.updated.items():
        print(f"  ~ {aid} ({', '.join(fields)})")
    for aid in res.pruned:
        print(f"  - {aid}")
    for aid, action in sorted(res.files.items()):
        if action != "unchanged":
            print(f"  build.py {aid}: {action}")
    for w in res.warnings:
        print(f"[WARN] {w}")
    errors = res.errors()
    for issue in res.issues:
        print(f"[{'ERROR' if issue in errors else 'WARN'}] {issue}")
    if errors:
        print("[FAIL] fix the KIT_* errors above; nothing written", file=sys.stderr)
        return 1
    if not write:
        if res.changed:
            print("[DRY-RUN] re-run with --write to apply")
        else:
            print("[OK] manifest and build.py files match the kits")
        return 0
    if res.added or res.updated or res.pruned:
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            probe = Path(tmp) / "scene_manifest.json"
            probe.write_text(json.dumps(res.manifest, ensure_ascii=False), encoding="utf-8")
            bad = validate_manifest(probe)
        for err in bad:
            print(f"[ERROR] {err}", file=sys.stderr)
        if bad:
            print("[FAIL] expanded manifest does not validate; nothing written", file=sys.stderr)
            return 1
    written = write_expansion(res, manifest_path)
    print(f"[OK] wrote {len(written)} file(s)")
    return 0


def format_screen_budget(rep: dict[str, Any], show_all: bool = False) -> str:
    """Markdown-ish table of the screen budget (mismatches first)."""
    rows = rep["assets"]
    lines = [
        f"[SCREEN-BUDGET] cameras={len(rep['cameras'])} assets={len(rows)} "
        f"under={len(rep['under'])} over={len(rep['over'])} unseen={len(rep['unseen'])}"
    ]
    if not rep["cameras"]:
        lines.append("  no cameras with location_m/target_m: nothing to project")
        return "\n".join(lines)
    order = {"under": 0, "over": 1, None: 2}
    pick = [r for r in rows if show_all or r["mismatch"]]
    pick.sort(key=lambda r: (order[r["mismatch"]], -(r.get("max_share") or 0)))
    if pick:
        lines.append(
            "  flag  | asset | declared → derived | share | camera | near m | bevel mm "
            "| relief mm | px/m | max tile m"
        )
    for r in pick:
        if r.get("derived_tier") is None:
            lines.append(f"  unseen | {r['id']} | {r['declared_tier']} → – |")
            continue
        flag = {"under": "UNDER", "over": "over"}.get(r["mismatch"], "")
        note = " (sprawl: split into instances)" if r.get("sprawl") else ""
        lines.append(
            f"  {flag:6s}| {r['id']}{note} | {r['declared_tier']} → {r['derived_tier']} "
            f"| {r['max_share']:.3f} | {r['max_share_camera']} | {r['near_m']:.2f} "
            f"| {r['min_bevel_m'] * 1000:.1f} | {r['relief_geometry_min_m'] * 1000:.1f} "
            f"| {r['texel_px_per_m']} | {r['max_tile_m']:.2f} |"
        )
    if rep["unseen"] and not show_all:
        lines.append(f"  unseen by every camera: {', '.join(rep['unseen'])}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint for manifest validation, scaffolding, job compilation, and coverage."""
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

    if args.command == "inventory":
        errors = validate_manifest(args.manifest)
        if errors:
            for err in errors:
                print(f"[ERROR] {err}", file=sys.stderr)
            return 1
        rep = check_inventory(args.manifest)
        n_ok = sum(1 for p in rep["props"] if p["ok"])
        n_surf = sum(1 for x in rep["surfaces"] if x["used_by"])
        tag = "PASS" if rep["passed"] else ("FAIL" if args.strict else "WARN")
        print(
            f"[INVENTORY] {tag} | props {n_ok}/{len(rep['props'])} placed, "
            f"surfaces {n_surf}/{len(rep['surfaces'])} assigned"
        )
        for w in rep["warnings"]:
            print(
                f"  [{'FAIL' if args.strict and rep['declared'] else 'WARN'}] {w}", file=sys.stderr
            )
        return 1 if (args.strict and not rep["passed"]) else 0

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

    if args.command == "screen-budget":
        from blender_lib.screen_budget import screen_budget_report

        rep = screen_budget_report(load_manifest(args.manifest))
        print(format_screen_budget(rep, show_all=args.all))
        if args.json:
            args.json.parent.mkdir(parents=True, exist_ok=True)
            args.json.write_text(json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")
        return 1 if (args.strict and rep["under"]) else 0

    if args.command == "detail-budget":
        from tools.detail_budget import (
            audit_texel_density,
            format_detail_summary,
            summarize_detail_report,
        )

        manifest = load_manifest(args.manifest)
        scene_dir = args.manifest.resolve().parent
        texel = audit_texel_density(manifest, scene_dir)
        report_path = args.report or scene_dir / "qa" / "detail_budget.json"
        report: dict[str, Any] = {}
        if report_path.is_file():
            report = json.loads(report_path.read_text(encoding="utf-8"))
        elif args.report is not None:
            print(f"[ERROR] Detail report not found: {report_path}", file=sys.stderr)
            return 1
        summary = summarize_detail_report(report)
        print(format_detail_summary(summary, texel))
        if not report:
            print(
                "  (no mesh audit yet: run `blender -b --factory-startup --python "
                "tools/blender_detail_audit.py -- <manifest>`)"
            )
        failed = bool(texel["findings"]) or any(summary["codes"].values())
        failed = failed or bool((report.get("summary") or {}).get("build_errors"))
        return 1 if args.strict and failed else 0

    if args.command == "summary":
        errors = validate_manifest(args.manifest)
        if errors:
            for err in errors:
                print(f"[ERROR] {err}", file=sys.stderr)
            return 1
        print(summarize_manifest(args.manifest))
        return 0

    if args.command == "gen-jobs":
        try:
            res = generate_image_jobs(
                args.manifest,
                out_dir=args.out_dir or (args.manifest.parent / "refs"),
                default_quality=args.quality,
                unlimited_cg_mode=args.unlimited_cg,
            )
        except ValueError as exc:
            print(f"[ERROR] {exc}", file=sys.stderr)
            return 1
        print(
            "[OK] Generated batch job files in "
            f"`{res['jobs_dir']}`: "
            f"visual_bible={len(res['visual_bible_jobs'])}, "
            f"asset_refs={len(res['asset_refs_jobs'])}, "
            f"textures={len(res['texture_jobs'])} "
            f"(total={len(res['expected_outputs'])})."
        )
        return 0

    if args.command == "coverage":
        try:
            cov = check_reference_coverage(args.manifest, min_resolution=args.min_res)
        except ValueError as exc:
            print(f"[ERROR] {exc}", file=sys.stderr)
            return 1
        print(
            f"[COVERAGE] {cov['present']}/{cov['total_expected']} present "
            f"({cov['coverage_pct']:.1f}%)"
        )
        for item in cov["missing"]:
            print(f"  [MISSING] {item}", file=sys.stderr)
        for item in cov["undersized"]:
            print(f"  [UNDERSIZED] {item}", file=sys.stderr)
        for item in cov["corrupt"]:
            print(f"  [CORRUPT] {item}", file=sys.stderr)
        return 0 if cov["passed"] else 1

    if args.command == "kit-expand":
        return run_kit_expand(args.manifest, write=args.write, prune=args.prune)

    if args.command == "split-assets":
        return run_split_assets(args.manifest, write=args.write)

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
