"""bpy build entry for kit-generated assets (runs inside Blender only).

Every ``scenes/<scene>/assets/<id>/build.py`` written by ``manifest_tool kit-expand`` is a thin
shim: its ``build()`` calls :func:`build_kit_asset` (create the mesh in the current scene — what
``tools/blender_detail_audit.py`` needs), and its ``__main__`` calls :func:`run_kit_build`
(clean scene → build → save ``asset.blend`` → print the ``[detail]`` verdict).
"""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any


def build_kit_asset(
    asset_id: str,
    piece: str,
    params: Mapping[str, Any],
    roles: Sequence[str],
    slots: Sequence[str],
) -> Any:
    """Build one kit piece as a mesh object named ``asset_id`` in the current scene."""
    import bmesh

    from blender_lib.geo_primitives import build_mesh_object
    from blender_lib.kits.pieces import UV_SCALE, build_piece, piece_children

    bm = bmesh.new()
    build_piece(bm, piece, dict(params), list(roles))
    root = build_mesh_object(
        asset_id,
        bm,
        list(slots),
        uv_scale=UV_SCALE.get(piece, 1.0),
        smooth_shading=True,
        add_weighted_normals=True,
        auto_sharp_angle_deg=50.0,
    )
    for suffix, step in piece_children(piece, dict(params)):
        cbm = bmesh.new()
        step(cbm)
        child = build_mesh_object(
            f"{asset_id}_{suffix}", cbm, list(slots)[:1], uv_scale=1.0, smooth_shading=False
        )
        child.parent = root
    return root


def report_detail_budget(asset_id: str, manifest_path: Path) -> list[str]:
    """Print the Gate 3 detail-budget verdict for the meshes now in the scene."""
    import bpy

    from blender_lib.asset_qa import audit_asset_detail_budget
    from blender_lib.detail_metrics import detail_audit_strict, resolve_detail_budget

    try:
        manifest = json.loads(Path(manifest_path).read_text(encoding="utf-8"))
        asset = next((a for a in manifest.get("assets", []) if a.get("id") == asset_id), None)
        if asset is None:
            print(f"[detail] {asset_id}: not in manifest, budget not checked")
            return []
        budget = resolve_detail_budget(asset, manifest, scene_dir=Path(manifest_path).parent)
        meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
        result = audit_asset_detail_budget(meshes, budget, label=asset_id)
    except Exception as exc:  # advisory: never lose a saved build to a metrics failure
        print(f"[detail] {asset_id}: audit skipped ({type(exc).__name__}: {exc})")
        return []
    m = result["metrics"]
    print(
        f"[detail] {asset_id} tier={budget.get('tier')} polys={m['polys']} "
        f"parts={m['subparts']} raw_box_area={m['box_area_ratio']:.2f} "
        f"cuboid_share={m['cuboid_part_ratio']:.2f} sharp={m['sharp_edge_ratio']:.2f} "
        f"cuboid_area={m.get('cuboid_area_ratio', 0.0):.2f} "
        f"plain={m.get('plain_area_ratio', 0.0):.2f} "
        f"outline={max((m.get('silhouette') or {'-': 0.0}).values()):.2f} "
        f"-> {'PASS' if result['passed'] else 'FAIL'}"
    )
    for issue in result["issues"]:
        print(f"[detail]   {issue}")
    if result["issues"] and detail_audit_strict():
        raise SystemExit(f"{asset_id}: detail budget not met ({len(result['issues'])} findings)")
    return list(result["issues"])


def run_kit_build(
    asset_id: str,
    piece: str,
    params: Mapping[str, Any],
    roles: Sequence[str],
    slots: Sequence[str],
    out_path: Path,
    manifest_path: Path,
) -> Path:
    """Standalone build: clean scene → build → save ``asset.blend`` → detail verdict."""
    from blender_lib.geo_primitives import begin_clean_asset_scene, save_asset_blend

    begin_clean_asset_scene()
    build_kit_asset(asset_id, piece, params, roles, slots)
    saved = save_asset_blend(Path(out_path))
    print(f"[kit] {asset_id} ({piece}) -> {saved}")
    report_detail_budget(asset_id, Path(manifest_path))
    return saved
