"""Generic lookdev plan: manifest + ``lookdev.json`` → everything the render needs (pure Python).

The plan is resolved before Blender starts, so a broken config (unknown material, a decal whose
image is missing, a shot for a camera that does not exist, an assign rule that matches no asset)
is reported on any machine in seconds instead of after a long render. ``blender_lib/
lookdev_runtime.py`` executes the plan inside Blender and does no resolving of its own.

Resolution order for each ``SLOT_*`` material:

- family: lookdev.json ``family`` → manifest ``textures[].material_preset`` → slot-name keyword
  → ``custom``;
- texture: lookdev.json ``texture`` → manifest texture whose ``slot_name`` is the slot → the
  texture paired with the slot in assets' ``materials`` / ``material_slots`` lists;
- parameters: family defaults < lookdev.json overrides.
"""

from __future__ import annotations

import json
import math
from collections import Counter
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from blender_lib.material_families import family_defaults, family_from_slot_name
from blender_lib.material_standards import check_materials

REPO_ROOT = Path(__file__).resolve().parent.parent
LOOKDEV_SCHEMA_PATH = REPO_ROOT / "schemas" / "lookdev.schema.json"
DEFAULT_TEXTURE_DIR = "refs/textures"
DEFAULT_OUTPUT_DIR = "renders"
DEFAULT_SAMPLES = 96
MOOD_ORDER = ("day", "dusk")
BEVEL_DEFAULTS: dict[str, Any] = {
    "enabled": False,
    "include_prefixes": [],
    "include_collections": [],
    "exclude_contains": [],
    "exclude_suffixes": [],
    "width_m": "auto",
    "min_width_m": 0.004,
    "max_width_m": 0.03,
    "segments": 2,
    "angle_deg": 32.0,
}
_TEXTURE_KEYS = ("albedo", "normal", "bump", "roughness", "alpha")
_MATERIAL_PASSTHROUGH = (
    "base_color",
    "tint",
    "translucency_tint",
    "transparency_tint",
    "emission",
    "image",
    "axis",
    "flip_x",
    "glass_tint",
    "min_refl",
    "max_refl",
    "waviness",
    "builder",
    "projection",
    "variation",
)
#: Edge of a generated texture: what a planned map will have once its image exists.
GENERATED_TEXTURE_PX = 1024


def _issue(level: str, code: str, message: str, **extra: Any) -> dict[str, Any]:
    return {"level": level, "code": code, "message": message, **extra}


def lookdev_config_path(manifest: Mapping[str, Any], scene_dir: Path) -> Path | None:
    """The scene's lookdev config path, or None when the scene has none."""
    raw = manifest.get("lookdev_config")
    if raw:
        return scene_dir / str(raw)
    default = scene_dir / "lookdev.json"
    return default if default.is_file() else None


def load_lookdev_config(
    manifest: Mapping[str, Any], scene_dir: Path, *, validate: bool = True
) -> tuple[dict[str, Any], Path | None]:
    """Read (and, when jsonschema is available, validate) the scene's lookdev config."""
    path = lookdev_config_path(manifest, scene_dir)
    if path is None:
        return {}, None
    if not path.is_file():
        raise FileNotFoundError(f"lookdev_config points to a missing file: {path}")
    config = json.loads(path.read_text(encoding="utf-8"))
    if validate:
        try:
            import jsonschema
        except ImportError:  # Blender's bundled Python; `tools.lookdev plan` validates first.
            pass
        else:
            schema = json.loads(LOOKDEV_SCHEMA_PATH.read_text(encoding="utf-8"))
            jsonschema.validate(config, schema)
    return config, path


def _asset_slots(manifest: Mapping[str, Any]) -> dict[str, list[str]]:
    """SLOT name → ids of the assets that use it."""
    out: dict[str, list[str]] = {}
    for asset in manifest.get("assets") or []:
        for slot in asset.get("material_slots") or []:
            out.setdefault(str(slot), []).append(str(asset["id"]))
    return out


def _slot_texture_votes(manifest: Mapping[str, Any]) -> dict[str, Counter[str]]:
    """Texture ids paired with each slot through assets' parallel materials / material_slots."""
    votes: dict[str, Counter[str]] = {}
    for asset in manifest.get("assets") or []:
        mats = asset.get("materials") or []
        slots = asset.get("material_slots") or []
        if len(mats) != len(slots):
            continue
        for tex_id, slot in zip(mats, slots, strict=True):
            votes.setdefault(str(slot), Counter())[str(tex_id)] += 1
    return votes


def _texture_files(
    tex: Mapping[str, Any] | None, stem: str | None, scene_dir: Path, texture_dir: Path
) -> dict[str, str | None]:
    """Paths (relative to the scene) of albedo / normal / bump / roughness / alpha, or None."""
    files: dict[str, str | None] = dict.fromkeys(_TEXTURE_KEYS)
    for key in _TEXTURE_KEYS:
        explicit = (tex or {}).get(f"{key}_path")
        if explicit and (scene_dir / explicit).is_file():
            files[key] = str(explicit)
            seamless = str(explicit).replace("_albedo.png", "_albedo_seamless.png")
            if key == "albedo" and seamless != explicit and (scene_dir / seamless).is_file():
                files[key] = seamless  # tiling copy wins, as texture_maps derive writes it
    if stem:
        candidates = {
            "albedo": (f"{stem}_albedo_seamless.png", f"{stem}_albedo.png"),
            "normal": (f"{stem}_normal.png",),
            "bump": (f"{stem}_bump.png", f"{stem}_height.png"),
            "roughness": (f"{stem}_roughness.png",),
            "alpha": (f"{stem}_alpha.png",),
        }
        for key, names in candidates.items():
            if files[key]:
                continue
            for name in names:
                if (texture_dir / name).is_file():
                    files[key] = (texture_dir / name).relative_to(scene_dir).as_posix()
                    break
    return files


def _tile_m(tex: Mapping[str, Any] | None) -> float | None:
    if not tex:
        return None
    tile = tex.get("real_world_tile_m") or tex.get("tile_size_m")
    return float(tile) if tile else None


def resolve_material(
    name: str,
    spec: Mapping[str, Any] | None,
    manifest: Mapping[str, Any],
    scene_dir: Path,
    texture_dir: Path,
    *,
    texture_votes: Mapping[str, Counter[str]] | None = None,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Resolve one material (a SLOT_ or an accent) to a full parameter set."""
    spec = dict(spec or {})
    issues: list[dict[str, Any]] = []
    textures = {str(t.get("id")): t for t in manifest.get("textures") or []}
    is_slot = name.startswith("SLOT_")

    # Texture id.
    tex_id = spec.get("texture")
    tex_source = "config" if tex_id else None
    if not tex_id and is_slot:
        for t in manifest.get("textures") or []:
            if t.get("slot_name") == name:
                tex_id, tex_source = str(t["id"]), "slot_name"
                break
    if not tex_id and is_slot and texture_votes and texture_votes.get(name):
        tex_id, tex_source = texture_votes[name].most_common(1)[0][0], "asset_materials"
    tex = textures.get(str(tex_id)) if tex_id else None
    if tex_id and tex is None:
        issues.append(
            _issue("error", "unknown_texture", f"{name}: texture {tex_id!r} not in manifest")
        )

    # Family.
    if spec.get("family"):
        family, family_source = str(spec["family"]), "config"
    elif tex and tex.get("material_preset"):
        family, family_source = str(tex["material_preset"]), "material_preset"
    elif spec.get("kind") in ("decal", "glass", "foliage"):
        family, family_source = str(spec["kind"]), "kind"
    else:
        guess = family_from_slot_name(name) if is_slot else None
        family, family_source = (guess, "slot_keyword") if guess else ("custom", "default")
        if is_slot and not spec:
            issues.append(
                _issue(
                    "info",
                    "guessed_family",
                    f"{name}: no config or texture preset, family {family!r} from its name",
                )
            )

    params = family_defaults(family)
    for key, value in spec.items():
        if key in params:
            params[key] = value
    kind = str(spec.get("kind") or params["kind"])

    stem = spec.get("tex_stem") or tex_id
    missing_maps: list[str] = []
    if spec.get("files"):
        # Explicit file names (relative to texture_dir) replace stem/manifest resolution.
        files = dict.fromkeys(_TEXTURE_KEYS)
        for key, fname in dict(spec["files"]).items():
            if not (texture_dir / str(fname)).is_file():
                missing_maps.append(str(key))
            path = texture_dir / str(fname)
            if path.is_file():
                files[key] = (
                    path.relative_to(scene_dir).as_posix()
                    if path.is_relative_to(scene_dir)
                    else str(path)
                )
            else:
                issues.append(
                    _issue(
                        "warning",
                        "texture_missing",
                        f"{name}: files.{key} {fname!r} not found under {texture_dir.name}",
                    )
                )
        stem = stem or next(iter(dict(spec["files"]).values()), None)
    else:
        files = _texture_files(tex, str(stem) if stem else None, scene_dir, texture_dir)
    tile = _tile_m(tex)
    if tile:
        uv_scale = 1.0 / tile
    elif spec.get("uv_scale"):
        uv_scale = float(spec["uv_scale"])
    else:
        uv_scale = 1.0

    flat_fallback = False
    if kind == "textured" and not files["albedo"]:
        if stem:
            issues.append(
                _issue(
                    "warning",
                    "texture_missing",
                    f"{name}: no albedo for stem {stem!r} under {texture_dir.name}; "
                    "renders as a flat colour",
                )
            )
        kind = "solid"
        flat_fallback = True
    if kind in ("decal", "image_sphere"):
        image = spec.get("image")
        if not image:
            issues.append(_issue("error", "image_missing", f"{name}: {kind} needs `image`"))
        elif not (texture_dir / str(image)).is_file():
            issues.append(
                _issue(
                    "warning",
                    "image_missing",
                    f"{name}: image {image!r} not found under {texture_dir.name}",
                )
            )

    record: dict[str, Any] = {
        "name": name,
        "is_slot": is_slot,
        "family": family,
        "family_source": family_source,
        "kind": kind,
        "texture": tex_id,
        "texture_source": tex_source,
        "files": files,
        "uv_scale": uv_scale,
        **params,
    }
    # Maps the config expects but this machine lacks: the standards check skips what they drive.
    record["missing_maps"] = sorted(set(missing_maps))
    record["flat_fallback"] = flat_fallback
    record["kind"] = kind
    for key in _MATERIAL_PASSTHROUGH:
        if key in spec:
            record[key] = spec[key]
    return record, issues


def _png_edge_px(path: Path) -> int | None:
    """Shorter edge of a PNG from its header (Blender's Python has no Pillow)."""
    with path.open("rb") as fh:
        head = fh.read(24)
    if head[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    return min(int.from_bytes(head[16:20], "big"), int.from_bytes(head[20:24], "big"))


def material_assets(
    name: str, manifest: Mapping[str, Any], assign: Sequence[Mapping[str, Any]]
) -> list[str]:
    """Assets that end up wearing material ``name`` once the assign rules have run."""
    out = []
    for asset in manifest.get("assets") or []:
        aid = str(asset["id"])
        for slot in asset.get("material_slots") or []:
            worn = str(slot)
            for rule in assign:
                if aid.startswith(rule["match"]) and rule.get("slot", slot) == slot:
                    if "index" in rule or any(tok in aid for tok in rule.get("exclude") or []):
                        continue
                    worn = str(rule["material"])
            if worn == name:
                out.append(aid)
                break
    return out


def check_texture_density(
    materials: Mapping[str, dict[str, Any]],
    manifest: Mapping[str, Any],
    assign: Sequence[Mapping[str, Any]],
    scene_dir: Path,
) -> list[dict[str, Any]]:
    """Is each metric-tiled texture sharp enough for the closest camera that sees it?

    Writes ``density`` (``px_per_m`` / ``need_px_per_m`` / ``nearest_asset``) on every material
    that picks a ``projection``; a texture softer than one texel per screen pixel is a warning.
    Materials on plain UVs are left to Gate 3 (``tools/detail_budget.py``).
    """
    from blender_lib.screen_budget import asset_placements, asset_screen_budget

    placements = asset_placements(manifest)
    issues: list[dict[str, Any]] = []
    assets = {str(a["id"]): a for a in manifest.get("assets") or []}
    cache = {}
    for name, rec in materials.items():
        if not rec.get("projection") or not (rec.get("texture") or rec["files"].get("albedo")):
            continue
        users = material_assets(name, manifest, assign)
        for aid in users:
            if aid not in cache:
                cache[aid] = asset_screen_budget(assets[aid], manifest, placements=placements)
        visible = [cache[aid] for aid in users if cache[aid].get("texel_px_per_m")]
        if not visible:
            continue
        nearest = max(visible, key=lambda row: row["texel_px_per_m"])
        need = nearest["texel_px_per_m"]
        # A sharp base colour does not compensate for a blurred height/roughness map.
        edges = {}
        for channel, path in rec["files"].items():
            if not path or (channel == "normal" and rec["projection"] == "world"):
                continue
            px = _png_edge_px(scene_dir / path)
            if px:
                edges[channel] = px
        if not edges:
            edges["estimated"] = GENERATED_TEXTURE_PX
        limiting = min(edges, key=edges.get)
        densities = {k: v * float(rec["uv_scale"]) for k, v in edges.items()}
        have = densities[limiting]
        rec["density"] = {
            "px_per_m": round(have, 1),
            "need_px_per_m": need,
            "nearest_asset": nearest["id"],
            "camera": nearest["nearest_camera"],
            "placement": nearest["nearest_placement"],
            "channels_px_per_m": {k: round(v, 1) for k, v in densities.items()},
            "limiting_channel": limiting,
        }
        if have < need:
            issue = _issue(
                "warning",
                "texture_soft",
                f"{name}.{limiting}: {have:.0f} px/m but {nearest['id']} needs {need} px/m "
                f"at {nearest['nearest_camera']} ({nearest['nearest_placement']}); "
                f"preserve scale with >= {math.ceil(need / float(rec['uv_scale']))} px "
                f"or use a tile of {edges[limiting] / need:.2f} m or less",
            )
            issue["assets"] = [v["id"] for v in visible if v["texel_px_per_m"] > have]
            issues.append(issue)
    return issues


def _assign_hits_assets(match: str, asset_ids: list[str]) -> bool:
    return any(aid.startswith(match) or match.startswith(aid) for aid in asset_ids)


def _resolve_bevel(
    cfg: Mapping[str, Any], manifest: Mapping[str, Any]
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    bevel = {**BEVEL_DEFAULTS, **dict(cfg)}
    widths: dict[str, float] = {}
    issues: list[dict[str, Any]] = []
    if not bevel["enabled"]:
        return {**bevel, "assets": widths}, issues
    prefixes = tuple(bevel["include_prefixes"])
    cols = set(bevel["include_collections"])
    lo, hi = float(bevel["min_width_m"]), float(bevel["max_width_m"])
    auto = bevel["width_m"] == "auto"
    if auto:
        from blender_lib.screen_budget import asset_screen_budget
    for asset in manifest.get("assets") or []:
        aid = str(asset["id"])
        if (
            not (aid.startswith(prefixes) if prefixes else False)
            and asset.get("collection") not in cols
        ):
            continue
        if any(tok in aid for tok in bevel["exclude_contains"]):
            continue
        if auto:
            rec = asset_screen_budget(asset, manifest)
            raw = rec.get("min_bevel_m") or lo
            widths[aid] = round(min(hi, max(lo, float(raw))), 4)
        else:
            widths[aid] = float(bevel["width_m"])
    if not widths:
        issues.append(
            _issue("warning", "bevel_matches_nothing", "bevel is enabled but no asset matches")
        )
    return {**bevel, "assets": widths}, issues


def _camera_ids(manifest: Mapping[str, Any]) -> list[str]:
    ids = [str(c.get("id") or c.get("name")) for c in manifest.get("cameras") or []]
    if not ids and manifest.get("camera"):
        ids = ["camera"]
    return ids


def _camera_resolution(manifest: Mapping[str, Any], cam_id: str) -> list[int] | None:
    for cam in manifest.get("cameras") or []:
        if str(cam.get("id") or cam.get("name")) == cam_id and cam.get("resolution"):
            return [int(v) for v in cam["resolution"][:2]]
    if cam_id == "camera" and (manifest.get("camera") or {}).get("resolution"):
        return [int(v) for v in manifest["camera"]["resolution"][:2]]
    return None


def _resolve_shots(
    render: Mapping[str, Any], manifest: Mapping[str, Any]
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    issues: list[dict[str, Any]] = []
    cam_ids = _camera_ids(manifest)
    raw = render.get("shots") or [{"camera": cid} for cid in cam_ids]
    samples = int(render.get("default_samples", DEFAULT_SAMPLES))
    shots: list[dict[str, Any]] = []
    seen_outputs: set[str] = set()
    for shot in raw:
        cam = str(shot["camera"])
        if cam not in cam_ids:
            issues.append(_issue("error", "unknown_camera", f"shot camera {cam!r} not in manifest"))
            continue
        mood = str(shot.get("mood", "day"))
        out = str(shot.get("output") or f"final_{cam}{'' if mood == 'day' else '_' + mood}.png")
        if out in seen_outputs:
            issues.append(_issue("error", "duplicate_output", f"two shots write {out!r}"))
        seen_outputs.add(out)
        shots.append(
            {
                "camera": cam,
                "mood": mood,
                "output": out,
                "resolution": shot.get("resolution") or _camera_resolution(manifest, cam),
                "samples": int(shot.get("samples", samples)),
                "start_ev": shot.get("start_ev"),
                "exposure_ev": shot.get("exposure_ev"),
                "apply_sun": bool(shot.get("apply_sun", True)),
            }
        )
    shots.sort(key=lambda s: MOOD_ORDER.index(s["mood"]))
    return shots, issues


def resolve_lookdev_plan(
    manifest: Mapping[str, Any],
    scene_dir: Path,
    config: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Resolve materials, assignments, bevel, atmosphere and shots; collect issues."""
    config = dict(config or {})
    issues: list[dict[str, Any]] = []
    texture_dir = scene_dir / str(config.get("texture_dir", DEFAULT_TEXTURE_DIR))
    slot_users = _asset_slots(manifest)
    votes = _slot_texture_votes(manifest)
    cfg_materials: dict[str, Any] = dict(config.get("materials") or {})
    asset_ids = [str(a["id"]) for a in manifest.get("assets") or []]
    asset_ids += [str(i["id"]) for i in manifest.get("instances") or []]
    asset_ids += [str(i["id"]) for i in manifest.get("override_instances") or []]

    # Decals expand into a material + an assign rule each.
    assign: list[dict[str, Any]] = []
    for decal in config.get("decals") or []:
        mat_name = f"Decal_{decal['match']}"
        cfg_materials[mat_name] = {
            "kind": "decal",
            "image": decal["image"],
            "axis": decal.get("axis", "XZ"),
            "flip_x": bool(decal.get("flip_x", False)),
            "roughness": decal.get("roughness", 0.72),
            "emission_strength": decal.get("emission_strength", 0.0),
            "translucency": decal.get("translucency", 0.0),
            **(
                {"translucency_tint": decal["translucency_tint"]}
                if "translucency_tint" in decal
                else {}
            ),
        }
        rule = {"match": decal["match"], "material": mat_name, "source": "decal"}
        for key in ("exclude", "min_slots"):
            if key in decal:
                rule[key] = decal[key]
        if "slot" in decal:
            rule["slot"] = decal["slot"]
        else:
            rule["index"] = int(decal.get("index", 0))
        assign.append(rule)
    for rule in config.get("assign") or []:
        assign.append({**rule, "source": "assign"})

    materials: dict[str, dict[str, Any]] = {}
    names = sorted(set(slot_users) | set(cfg_materials))
    for name in names:
        rec, mat_issues = resolve_material(
            name, cfg_materials.get(name), manifest, scene_dir, texture_dir, texture_votes=votes
        )
        rec["used_by"] = slot_users.get(name, [])
        materials[name] = rec
        issues.extend(mat_issues)
        if rec["is_slot"] and not rec["used_by"] and name in cfg_materials:
            issues.append(_issue("info", "slot_unused", f"{name}: configured but no asset uses it"))

    for rule in assign:
        if rule["material"] not in materials:
            issues.append(
                _issue(
                    "error",
                    "unknown_material",
                    f"assign {rule['match']!r}: material {rule['material']!r} is not defined",
                )
            )
        if not _assign_hits_assets(rule["match"], asset_ids):
            issues.append(
                _issue(
                    "warning",
                    "match_nothing",
                    f"assign {rule['match']!r} matches no asset or instance id",
                )
            )

    bevel, bevel_issues = _resolve_bevel(config.get("bevel") or {}, manifest)
    issues.extend(bevel_issues)

    atmosphere = dict(config.get("atmosphere") or {})
    atmosphere.setdefault("instance_scatter_systems", True)
    for key in ("volumes", "motes", "lights"):
        atmosphere.setdefault(key, [])
    for entry in atmosphere["volumes"] + atmosphere["motes"]:
        lo, hi = entry["min_m"], entry["max_m"]
        if any(a >= b for a, b in zip(lo, hi, strict=True)):
            issues.append(_issue("error", "bad_box", f"{entry['name']}: min_m must be < max_m"))

    render = dict(config.get("render") or {})
    shots, shot_issues = _resolve_shots(render, manifest)
    issues.extend(shot_issues)

    rebuild = config.get("rebuild_assets", "none")
    if isinstance(rebuild, list):
        script_ids = {
            str(a["id"]) for a in manifest.get("assets") or [] if a.get("source") == "bpy_script"
        }
        for aid in rebuild:
            if aid not in script_ids:
                issues.append(
                    _issue(
                        "error",
                        "unknown_rebuild_asset",
                        f"rebuild_assets: {aid!r} is not an asset with a bpy_script",
                    )
                )

    hooks = config.get("hooks")
    if hooks and not (scene_dir / str(hooks)).is_file():
        issues.append(_issue("error", "hooks_missing", f"hooks module {hooks!r} not found"))
    for name, rec in materials.items():
        if rec["kind"] == "hook" and not hooks:
            issues.append(_issue("error", "hooks_missing", f"{name}: kind=hook needs `hooks`"))

    issues.extend(check_texture_density(materials, manifest, assign, scene_dir))
    std_issues, standards = check_materials(materials, scene_dir, config.get("standards"))
    issues.extend(std_issues)

    counts = Counter(i["level"] for i in issues)
    return {
        "scene_dir": scene_dir.name,
        "texture_dir": texture_dir.relative_to(scene_dir).as_posix()
        if texture_dir.is_relative_to(scene_dir)
        else str(texture_dir),
        "hooks": hooks,
        "rebuild_assets": rebuild,
        "materials": materials,
        "assign": assign,
        "bevel": bevel,
        "atmosphere": atmosphere,
        "render": {
            "cycles": dict(render.get("cycles") or {}),
            "diffuse_bounces": render.get("diffuse_bounces"),
            "save_master_blend": bool(render.get("save_master_blend", False)),
            "output_dir": str(render.get("output_dir", DEFAULT_OUTPUT_DIR)),
        },
        "shots": shots,
        "moods": [m for m in MOOD_ORDER if any(s["mood"] == m for s in shots)],
        "standards": standards,
        "issues": issues,
        "summary": {
            "materials": len(materials),
            "slots": sum(1 for r in materials.values() if r["is_slot"]),
            "textured": sum(1 for r in materials.values() if r["kind"] == "textured"),
            "flat_fallback": sum(1 for i in issues if i["code"] == "texture_missing"),
            "assign_rules": len(assign),
            "bevel_assets": len(bevel["assets"]),
            "shots": len(shots),
            "errors": counts.get("error", 0),
            "warnings": counts.get("warning", 0),
        },
    }


def slot_families(manifest: Mapping[str, Any], scene_dir: Path) -> dict[str, str]:
    """Slot → lookdev family as the plan resolves it (config, texture preset, kind, name).

    Cheap (no image reads): Gate 3 uses it so each slot's geometry rules follow the family the
    scene declares for it. Families without a standard (``custom``) are left out.
    """
    from blender_lib.material_standards import STANDARDS

    config, _ = load_lookdev_config(manifest, scene_dir, validate=False)
    texture_dir = scene_dir / str(config.get("texture_dir", DEFAULT_TEXTURE_DIR))
    cfg_materials = dict(config.get("materials") or {})
    votes = _slot_texture_votes(manifest)
    out: dict[str, str] = {}
    for name in sorted(set(_asset_slots(manifest)) | set(cfg_materials)):
        rec, _ = resolve_material(
            name, cfg_materials.get(name), manifest, scene_dir, texture_dir, texture_votes=votes
        )
        if rec["family"] in STANDARDS:
            out[name] = str(rec["family"])
    return out


def plan_from_manifest_path(manifest_path: Path, *, validate: bool = True) -> dict[str, Any]:
    """Load manifest + lookdev config from disk and resolve the plan."""
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    scene_dir = manifest_path.parent
    config, cfg_path = load_lookdev_config(manifest, scene_dir, validate=validate)
    plan = resolve_lookdev_plan(manifest, scene_dir, config)
    plan["config_path"] = cfg_path.name if cfg_path else None
    return plan


# --- Object-level rules (pure, shared by the Blender runtime and the tests) -----------------


def normalize_slot(name: str | None) -> str:
    """``SLOT_X.001`` → ``SLOT_X`` (Blender appends a counter on name clashes)."""
    if not name:
        return ""
    head, _, tail = name.rpartition(".")
    return head if head and tail.isdigit() else name


def assign_rule_indices(
    rule: Mapping[str, Any],
    obj_name: str,
    original_slots: list[str],
    empty: list[bool],
) -> list[int]:
    """Material-slot indices of one object that ``rule`` replaces (empty list: rule skips it).

    ``original_slots`` are the object's slot names as imported (before SLOT_ binding), so a
    rule can still address ``SLOT_CHALKBOARD`` after that slot already got its library material.
    """
    if not obj_name.startswith(str(rule["match"])):
        return []
    if any(tok in obj_name for tok in rule.get("exclude") or []):
        return []
    if len(original_slots) < int(rule.get("min_slots", 0)):
        return []
    if "slot" in rule:
        idx = [i for i, s in enumerate(original_slots) if normalize_slot(s) == rule["slot"]]
    elif "index" in rule:
        i = int(rule["index"])
        idx = [i] if i < len(original_slots) else []
    else:
        idx = list(range(len(original_slots)))
    if rule.get("only_if_empty"):
        idx = [i for i in idx if empty[i]]
    return idx


def bevel_width_for(obj_name: str, root_ids: list[str], bevel: Mapping[str, Any]) -> float | None:
    """Bevel width for a mesh object, or None when it is excluded / not in a bevelled asset.

    The asset is the longest bevelled asset id that prefixes the object name, else the first
    ``<id>_root`` ancestor in ``root_ids`` (nearest first).
    """
    if not bevel.get("enabled"):
        return None
    if any(tok in obj_name for tok in bevel.get("exclude_contains") or []):
        return None
    if obj_name.endswith(tuple(bevel.get("exclude_suffixes") or [])):
        return None
    widths: Mapping[str, float] = bevel.get("assets") or {}
    hits = [aid for aid in widths if obj_name.startswith(aid)]
    if hits:
        return float(widths[max(hits, key=len)])
    for aid in root_ids:
        if aid in widths:
            return float(widths[aid])
    return None


def scatter_points(system: Mapping[str, Any]) -> list[dict[str, Any]]:
    """Deterministic placements of a manifest ``scatter_systems`` entry (seeded uniform box)."""
    import random

    rng = random.Random(int(system["seed"]))
    lo = system.get("bounds_min_m") or [-1.0, -1.0, 0.0]
    hi = system.get("bounds_max_m") or [1.0, 1.0, 0.0]
    s_lo, s_hi = (system.get("scale_range") or [1.0, 1.0])[:2]
    assets = list(system["asset_ids"])
    out = []
    for i in range(int(system["count"])):
        loc = [rng.uniform(float(a), float(b)) for a, b in zip(lo, hi, strict=True)]
        out.append(
            {
                "asset_id": assets[i % len(assets)],
                "location_m": loc,
                "rotation_z_rad": rng.uniform(0.0, math.tau),
                "scale": rng.uniform(float(s_lo), float(s_hi)),
            }
        )
    return out


def mote_points(entry: Mapping[str, Any]) -> list[tuple[float, float, float, float]]:
    """(x, y, z, radius) of each dust mote in an ``atmosphere.motes`` box."""
    import random

    rng = random.Random(int(entry.get("seed", 1988)))
    r_lo, r_hi = entry.get("radius_m") or [0.0012, 0.0022]
    lo, hi = entry["min_m"], entry["max_m"]
    return [
        (
            rng.uniform(lo[0], hi[0]),
            rng.uniform(lo[1], hi[1]),
            rng.uniform(lo[2], hi[2]),
            rng.uniform(float(r_lo), float(r_hi)),
        )
        for _ in range(int(entry["count"]))
    ]


def resolve_rebuild_ids(rebuild: Any, stale_ids: Sequence[str]) -> list[str] | None:
    """Return asset ids to rebuild for ``lookdev.json``'s ``rebuild_assets`` setting.

    When ``rebuild`` is an explicit id list, merge any missing/stale assets (``build_stamp``:
    the model no longer matches its sources) so stale assemblies from earlier branches cannot
    silently leak in.
    """
    if isinstance(rebuild, list):
        return list(dict.fromkeys([*rebuild, *stale_ids]))
    return None
