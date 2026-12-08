"""`manifest_tool new-scene`: start a scene on the full D1-D7 pipeline from day one.

A new scene is never a blank file. It starts from an environment-kit *preset* (a scene whose
assets are 100% kit-generated), so every asset already has a build.py made from craft_kit /
kits pieces that pass the v3 detail matrix, and every camera already has a shot_spec draft:

1. copy the preset's ``environments`` / ``zones`` / ``lighting`` / ``style`` / cameras
   (references, shot_specs and solved camera fields are dropped: they belong to the preset);
2. ``kit-expand`` regenerates every asset + build.py for the new scene;
3. ``replicate init`` drafts a shot_spec per camera (``replication/<cam>.shot_spec.draft.json``);
4. ``NEXT_STEPS.md`` lists the remaining order: concept + zone style images and
   clay-conditioned camera targets on the render machine, breakdowns, asset loop, shot loop.

Edit the environments (sizes, bays, roofs, streets) before step 2 matters: re-run
``manifest_tool kit-expand --write`` after any change.
"""

from __future__ import annotations

import copy
import json
import re
import shutil
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SCENES = ROOT / "scenes"

# preset -> (source scene, one-line description)
PRESETS: dict[str, tuple[str, str]] = {
    "schoolyard": ("kit_demo_schoolyard", "two-storey facade + walled front yard + gate"),
    "classroom": ("kit_demo_classroom", "one furnished room with windows and a door"),
    "hillside_street": (
        "hillside_approach",
        "street + shop facades + hillside stair with retaining walls + forest terrain",
    ),
}
COPY_KEYS = ("style", "lighting", "zones", "environments", "camera")
# Camera fields that describe the preset's references / solves, not the layout.
DROP_CAMERA_KEYS = ("reference_image", "shot_spec", "sun_rotation_override_deg", "target_ref")
SCENE_ID_RE = re.compile(r"^[a-z][a-z0-9_]{2,47}$")


def new_manifest(
    source: dict[str, Any],
    scene_id: str,
    title: str,
    *,
    art_direction: str | None = None,
    time_of_day: str | None = None,
) -> dict[str, Any]:
    """The new scene's manifest before kit expansion (no assets / instances yet)."""
    out: dict[str, Any] = {"schema_version": "3.0", "scene_id": scene_id, "title": title}
    for key in COPY_KEYS:
        if key in source:
            out[key] = copy.deepcopy(source[key])
    if art_direction:
        out["style"]["art_direction"] = art_direction
    if time_of_day:
        out["style"]["time_of_day"] = time_of_day
    cams = []
    for cam in source.get("cameras", []):
        cams.append({k: copy.deepcopy(v) for k, v in cam.items() if k not in DROP_CAMERA_KEYS})
    out["cameras"] = cams
    out["assets"] = []
    out["instances"] = []
    return out


def next_steps(scene_id: str, cameras: list[str], preset: str) -> str:
    m = f"scenes/{scene_id}/scene_manifest.json"
    cam_lines = "\n".join(
        f"   - `{c}`: edit `replication/{c}.shot_spec.draft.json`, then "
        f"`uv run python -m tools.replicate init {m} --camera {c} --write`"
        for c in cameras
    )
    return f"""# {scene_id}: next steps

Started from preset `{preset}` by `manifest_tool new-scene`. Assets and build.py files come
from the environment kits; nothing here is final until each loop below passes.

1. **Layout (Mac)**: edit `environments[]` in the manifest (sizes, bays, roofs, streets, seeds),
   then `uv run python -m tools.manifest_tool kit-expand --write {m}` and
   `uv run python -m tools.manifest_tool validate {m}`.
2. **Concept + zone style images (render machine R-task, never from the Mac)**: write the
   master concept / visual bible / zone style jobs with
   `uv run python -m tools.manifest_tool gen-jobs {m} --unlimited-cg`, pick on contact sheets.
3. **Camera targets (render machine)**: render each camera's clay layout frame
   (`tools.replicate run ... --stage blockout`), then `tools.replicate target-jobs` →
   candidates → `pick-ref`; this sets `camera.reference_image`.
4. **Shot specs**: tighten each draft against its picked reference (regions where the element
   *is in the reference*, `min_count` = what is really visible, `craft` per element):
{cam_lines}
5. **Asset reference packs + breakdowns (D3)**: per hero/mid asset, isolated colour, clay
   turnaround, detail close-ups and material board; write `breakdown` from them.
6. **Asset loop (D4)**: `uv run python -m tools.asset_loop status {m}`, then per asset
   `tools.asset_loop run {m} --asset <id>` until it passes (ortho IoU >= 0.80, parts 100%,
   no detail findings).
7. **Shot loop (D6)**: `uv run python -m tools.replicate auto {m} --camera <Cam> --max-iter 6`;
   geometry fixes go back to step 6; repeat until `ready_for_human_review`.
8. **Final**: Cycles review on the render machine, then the user's final review
   (`tools.replicate review`). `uv run python -m tools.replicate board {m}` shows where every
   camera stands.
"""


def create_scene(
    scene_id: str,
    title: str,
    preset: str,
    *,
    scenes_root: Path = SCENES,
    art_direction: str | None = None,
    time_of_day: str | None = None,
) -> dict[str, Any]:
    """Create ``scenes_root/<scene_id>/`` from ``preset``; return a summary dict.

    Refuses an existing folder and invalid ids; raises ``SystemExit`` on kit errors (and then
    removes the half-made folder).
    """
    from blender_lib.kits.expand import expand_manifest, write_expansion
    from tools.replicate_stages import draft_shot_spec

    if not SCENE_ID_RE.match(scene_id):
        raise SystemExit(f"scene id {scene_id!r}: use 3-48 chars of a-z, 0-9, _ (start a-z)")
    if preset not in PRESETS:
        raise SystemExit(f"unknown preset {preset!r}; choose from {sorted(PRESETS)}")
    scene_dir = scenes_root / scene_id
    if scene_dir.exists():
        raise SystemExit(f"{scene_dir} already exists: pick another id")
    src_dir = SCENES / PRESETS[preset][0]
    source = json.loads((src_dir / "scene_manifest.json").read_text(encoding="utf-8"))
    manifest = new_manifest(
        source, scene_id, title, art_direction=art_direction, time_of_day=time_of_day
    )
    scene_dir.mkdir(parents=True)
    try:
        manifest_path = scene_dir / "scene_manifest.json"
        manifest_path.write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        res = expand_manifest(manifest, scene_dir)
        errors = res.errors()
        if errors:
            raise SystemExit("kit-expand failed:\n  " + "\n  ".join(errors))
        write_expansion(res, manifest_path)
        if (src_dir / "lookdev.json").is_file():
            shutil.copyfile(src_dir / "lookdev.json", scene_dir / "lookdev.json")
        expanded = json.loads(manifest_path.read_text(encoding="utf-8"))
        rep_dir = scene_dir / "replication"
        rep_dir.mkdir()
        cams = [c["id"] for c in expanded.get("cameras", [])]
        drafts = {}
        for cam in cams:
            draft = draft_shot_spec(expanded, cam)
            path = rep_dir / f"{cam}.shot_spec.draft.json"
            path.write_text(
                json.dumps(draft, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
            )
            drafts[cam] = len(draft["shot_spec"]["elements"])
        (scene_dir / "NEXT_STEPS.md").write_text(
            next_steps(scene_id, cams, preset), encoding="utf-8"
        )
    except BaseException:
        shutil.rmtree(scene_dir, ignore_errors=True)
        raise
    return {
        "scene_dir": scene_dir,
        "assets": len(expanded.get("assets", [])),
        "build_files": sum(1 for a in res.files.values() if a == "write"),
        "cameras": drafts,
    }
