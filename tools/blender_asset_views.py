"""(Run inside Blender) Build one asset and render its D4 asset-loop views + measurements.

    blender -b --factory-startup --python tools/blender_asset_views.py -- \
        scenes/<scene>/scene_manifest.json <asset_id> <out_dir>

Writes into ``out_dir``:

* ``clay_front.png`` / ``clay_side.png`` / ``clay_back.png`` / ``clay_three_quarter.png`` -
  EEVEE clay views laid out like the reference pack's 4-view clay turnaround (prompt 01 B:
  front -Y, right side, back, 3/4), on a transparent background so the silhouette is exact;
* ``measure.json`` - detail metrics + findings against the asset's budget, the connected part
  bounding boxes (for the ``breakdown`` part check), the built bbox and the E1 feature rows
  (``breakdown.features`` measured on the full mesh, `blender_lib.feature_check`).

`tools/asset_loop.py run` calls this and scores the result; it can also be run by hand.
"""

from __future__ import annotations

import json
import runpy
import sys
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import bpy  # noqa: E402

from blender_lib.asset_parts import bevel_hotspots, part_bboxes  # noqa: E402
from blender_lib.asset_qa import collect_detail_mesh_data  # noqa: E402
from blender_lib.clay_turntable import render_asset_clay_views  # noqa: E402
from blender_lib.detail_metrics import (  # noqa: E402
    compute_mesh_detail_metrics,
    evaluate_detail_budget,
    resolve_detail_budget,
)
from blender_lib.feature_check import check_features, features_hash  # noqa: E402
from blender_lib.lookdev_plan import slot_families  # noqa: E402

VIEWS = ("front", "side", "back", "three_quarter")


def main(argv: list[str]) -> int:
    manifest_path, aid, out_dir = Path(argv[0]), argv[1], Path(argv[2])
    out_dir.mkdir(parents=True, exist_ok=True)
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    scene_dir = manifest_path.resolve().parent
    asset = next(a for a in manifest["assets"] if a["id"] == aid)
    result: dict = {"asset": aid, "blender": bpy.app.version_string}
    bpy.ops.wm.read_factory_settings(use_empty=True)
    try:
        ns = runpy.run_path(str(scene_dir / "assets" / aid / "build.py"), run_name=f"loop_{aid}")
        ns["build"]()
    except Exception as exc:  # noqa: BLE001
        result.update(status="build_error", error=f"{type(exc).__name__}: {exc}")
        result["trace"] = traceback.format_exc(limit=4)
        (out_dir / "measure.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
        print(f"[ASSET-LOOP] {aid}: build error {exc}", flush=True)
        return 2
    objects = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    data = collect_detail_mesh_data(objects)
    family_map = slot_families(manifest, scene_dir)
    metrics = compute_mesh_detail_metrics(
        data["verts"], data["faces"], face_materials=data["face_materials"], family_map=family_map
    )
    budget = resolve_detail_budget(asset, manifest, family_map=family_map)
    issues = evaluate_detail_budget(
        metrics, budget, has_displacement=data["has_displacement"], label=aid
    )
    parts = part_bboxes(data["verts"], data["faces"])
    hotspots = []
    if any(i.startswith("DETAIL_THIN_BEVEL") for i in issues) and budget.get("min_bevel_m"):
        hotspots = bevel_hotspots(
            data["verts"], data["faces"], data["face_materials"], float(budget["min_bevel_m"])
        )
    feats = (asset.get("breakdown") or {}).get("features") or []
    feature_rows = check_features(
        feats, data["verts"], data["faces"], data["face_materials"], family_map
    )
    lo = [min(p["min"][i] for p in parts) for i in range(3)] if parts else [0.0] * 3
    hi = [max(p["max"][i] for p in parts) for i in range(3)] if parts else [0.0] * 3
    result.update(
        status="ok",
        tier=budget.get("tier"),
        metrics=metrics,
        issues=issues,
        parts=parts,
        bevel_hotspots=hotspots,
        features=feature_rows,
        features_hash=features_hash(feats),
        bbox={"min": lo, "max": hi, "dims": [round(hi[i] - lo[i], 4) for i in range(3)]},
    )
    scene = bpy.context.scene
    scene.render.film_transparent = True
    render_asset_clay_views(objects, out_dir, views=VIEWS, create_contact_grid=False)
    (out_dir / "measure.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(f"[ASSET-LOOP] {aid}: rendered {len(VIEWS)} views, {len(issues)} finding(s)", flush=True)
    return 0


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    if len(args) != 3:
        print(__doc__)
        sys.exit(2)
    sys.exit(main(args))
