"""(Runs inside Blender) Per-camera visibility probe + quick render for the replication loop.

Casts a grid of camera rays and records, for every manifest asset, which share of the frame
it actually covers and where (normalised bbox, top-left origin). ``tools/replicate.py score``
turns this into element checks ("is the porch in the upper-centre of frame?").

Usage::

    # Assemble from built asset.blend files (missing ones become *_MISSING_PROXY boxes):
    blender -b --factory-startup --python tools/blender_shot_probe.py -- \\
        --manifest scenes/<scene>/scene_manifest.json --camera Cam_01_ClassroomHero \\
        --out qa/probe.json --assemble [--render qa/clay.png --mode clay --res 768]

    # Lookdev stages without a scene file: same assembly + light, dressed
    # with lookdev.json: materials, textures, assign rules, bevel, hooks (EEVEE preview)
    #   ... --assemble --render qa/preview.png --mode preview

    # Or probe an already lookdev'd scene file as-is:
    blender -b scenes/<scene>/scene_master.blend --python tools/blender_shot_probe.py -- \\
        --manifest ... --camera ... --out ... --render out.png --mode asis

Works with Blender 4.2+ and 5.x.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402

PROXY_SUFFIX = "_MISSING_PROXY"
INSTLIB_PREFIX = "_InstLib_"


def _args() -> argparse.Namespace:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    p = argparse.ArgumentParser(prog="blender_shot_probe")
    p.add_argument("--manifest", required=True, type=Path)
    p.add_argument("--camera", required=True)
    p.add_argument("--out", required=True, type=Path)
    p.add_argument("--assemble", action="store_true", help="assemble scene from asset.blend files")
    p.add_argument(
        "--rebuild-stale",
        action="store_true",
        help="with --assemble: first rebuild assets whose asset.blend does not match its sources",
    )
    p.add_argument("--grid", type=int, default=192, help="rays along the long edge")
    p.add_argument("--render", type=Path, default=None, help="also render this frame to PNG")
    p.add_argument(
        "--mode",
        choices=("clay", "preview", "asis"),
        default="clay",
        help="clay: clay material + probe light; preview: real materials + probe light (EEVEE"
        " lookdev preview of an assembled scene); asis: render the opened .blend unchanged",
    )
    p.add_argument("--res", type=int, default=768, help="render long edge in px")
    p.add_argument("--samples", type=int, default=16)
    p.add_argument(
        "--hide",
        action="append",
        default=[],
        metavar="ID",
        help="diagnostic A/B: drop this instance (or override instance) after assembly; repeatable."
        " The manifest is not changed.",
    )
    return p.parse_args(argv)


def _hide_instances(ids: list[str]) -> dict[str, list[str]]:
    """Remove assembled instances by manifest id: the override root `<id>_root` with its children,
    or the collection-instance empty `<id>`. Returns which ids were found and which were not."""
    hidden: list[str] = []
    missing: list[str] = []
    for iid in ids:
        root = bpy.data.objects.get(f"{iid}_root") or bpy.data.objects.get(iid)
        if root is None:
            missing.append(iid)
            continue
        for obj in [root, *root.children_recursive]:
            bpy.data.objects.remove(obj, do_unlink=True)
        hidden.append(iid)
    return {"hidden": hidden, "hide_missing": missing}


def _repo_rel(path: str) -> str:
    """Ledger-safe path: repo-relative POSIX, else the bare file name (never absolute)."""
    try:
        return Path(path).resolve().relative_to(ROOT).as_posix()
    except (ValueError, OSError):
        return Path(path).name


# --------------------------------------------------------------------------- asset mapping


def _asset_of(obj: Any, asset_ids: set[str]) -> tuple[str | None, bool]:
    """Resolve a scene object to (asset_id, is_proxy)."""
    o = obj
    while o is not None:
        name = o.name
        if name.endswith(PROXY_SUFFIX) and name[: -len(PROXY_SUFFIX)] in asset_ids:
            return name[: -len(PROXY_SUFFIX)], True
        for suf in ("_root", "_ROOT"):
            if name.endswith(suf) and name[: -len(suf)] in asset_ids:
                return name[: -len(suf)], False
        if name in asset_ids:
            return name, False
        o = o.parent
    for col in obj.users_collection:
        if col.name.startswith(INSTLIB_PREFIX):
            aid = col.name[len(INSTLIB_PREFIX) :]
            if aid in asset_ids:
                return aid, False
    return None, False


def _instance_asset(inst: Any, asset_ids: set[str]) -> tuple[str | None, bool]:
    if inst.is_instance and inst.parent is not None:
        parent = inst.parent.original
        coll = getattr(parent, "instance_collection", None)
        if coll is not None and coll.name.startswith(INSTLIB_PREFIX):
            return coll.name[len(INSTLIB_PREFIX) :], False
    return _asset_of(inst.object.original, asset_ids)


def _instance_key(obj: Any, hit_matrix: Any) -> tuple[Any, ...]:
    """Identify which copy of an asset a ray hit (same key for every sub-object of one copy).

    Real objects (assembled under ``<id>_root``) are keyed by their top-level parent.
    Collection-instance geometry is keyed by its placement: ``hit_matrix`` is
    placement @ object-in-asset-space, so removing the object's own matrix leaves it.
    """
    top = obj
    while top.parent is not None:
        top = top.parent
    own = obj.matrix_world
    is_instance = any(abs(hit_matrix[i][j] - own[i][j]) > 1e-4 for i in range(3) for j in range(4))
    if not is_instance:
        return ("obj", top.name)
    t = (hit_matrix @ own.inverted()).translation
    return ("inst", round(t.x, 1), round(t.y, 1), round(t.z, 1))


# --------------------------------------------------------------------------- probe


def probe_camera(scene: Any, cam: Any, asset_ids: set[str], grid: int) -> dict[str, Any]:
    from bpy_extras.object_utils import world_to_camera_view

    depsgraph = bpy.context.evaluated_depsgraph_get()
    rx, ry = scene.render.resolution_x, scene.render.resolution_y
    cols = grid if rx >= ry else max(8, int(grid * rx / ry))
    rows = max(8, int(round(cols * ry / rx)))

    mw = cam.matrix_world
    frame = [mw @ v for v in cam.data.view_frame(scene=scene)]
    # view_frame order: top-right, bottom-right, bottom-left, top-left
    tr, br, bl, tl = frame
    origin = mw.translation
    clip_end = cam.data.clip_end

    stats: dict[str, dict[str, Any]] = {}
    sky = 0
    t0 = time.time()
    for r in range(rows):
        v = (r + 0.5) / rows
        left = tl.lerp(bl, v)
        right = tr.lerp(br, v)
        for c in range(cols):
            u = (c + 0.5) / cols
            target = left.lerp(right, u)
            if cam.data.type == "ORTHO":
                d = (mw.to_3x3() @ Vector((0, 0, -1))).normalized()
                o = target
            else:
                d = (target - origin).normalized()
                o = origin
            hit, _loc, _n, _i, obj, hit_m = scene.ray_cast(depsgraph, o, d, distance=clip_end)
            if not hit or obj is None:
                sky += 1
                continue
            aid, proxy = _asset_of(obj.original, asset_ids)
            if aid is None:
                aid = "__unmapped__"
            s = stats.setdefault(
                aid,
                {
                    "n": 0,
                    "x0": u,
                    "y0": v,
                    "x1": u,
                    "y1": v,
                    "proxy": proxy,
                    "objects": {},
                    "instances": set(),
                },
            )
            s["instances"].add(_instance_key(obj.original, hit_m))
            s["n"] += 1
            s["x0"], s["y0"] = min(s["x0"], u), min(s["y0"], v)
            s["x1"], s["y1"] = max(s["x1"], u), max(s["y1"], v)
            s["proxy"] = s["proxy"] and proxy
            oname = obj.original.name
            s["objects"][oname] = s["objects"].get(oname, 0) + 1
    total = rows * cols

    in_frustum: set[str] = set()
    for inst in depsgraph.object_instances:
        ob = inst.object
        if ob.type != "MESH":
            continue
        aid, _p = _instance_asset(inst, asset_ids)
        if aid is None or aid in in_frustum:
            continue
        mat = inst.matrix_world
        for corner in ob.bound_box:
            co = world_to_camera_view(scene, cam, mat @ Vector(corner))
            if co.z > 0 and 0.0 <= co.x <= 1.0 and 0.0 <= co.y <= 1.0:
                in_frustum.add(aid)
                break

    half_u, half_v = 0.5 / cols, 0.5 / rows
    assets = {}
    for aid, s in stats.items():
        top_objs = sorted(s["objects"].items(), key=lambda kv: -kv[1])[:5]
        assets[aid] = {
            "visible_fraction": round(s["n"] / total, 6),
            "bbox": [
                round(max(0.0, s["x0"] - half_u), 4),
                round(max(0.0, s["y0"] - half_v), 4),
                round(min(1.0, s["x1"] + half_u), 4),
                round(min(1.0, s["y1"] + half_v), 4),
            ],
            "proxy": bool(s["proxy"]),
            "in_frustum": True,
            "top_objects": [k for k, _ in top_objs],
            "instances_visible": len(s["instances"]),
        }
    for aid in in_frustum - set(assets):
        assets[aid] = {"visible_fraction": 0.0, "bbox": None, "in_frustum": True}
    return {
        "camera": cam.name,
        "grid": [cols, rows],
        "resolution": [rx, ry],
        "sky_fraction": round(sky / total, 4),
        "assets": assets,
        "seconds": round(time.time() - t0, 2),
    }


# --------------------------------------------------------------------------- render


def _clay_material() -> Any:
    mat = bpy.data.materials.get("_ReplicationClay") or bpy.data.materials.new("_ReplicationClay")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf is not None:
        bsdf.inputs["Base Color"].default_value = (0.42, 0.42, 0.42, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.65
    return mat


_KEEP_MAT_HINTS = ("glass", "window_pane", "glazing", "玻璃", "leaf", "foliage", "decal")


def _keep_material(mat: Any) -> bool:
    """Glass, alpha cut-outs and decals keep their own shader in clay mode.

    Replacing window glass with opaque clay would shut the sun out of every interior shot and
    turn leaf cards into solid planes, which is a lighting/silhouette error, not "clay".
    """
    if mat is None:
        return False
    name = mat.name.lower()
    if any(h in name for h in _KEEP_MAT_HINTS):
        return True
    # Blender 4.2+ reports blend_method "HASHED" for ordinary opaque materials; only the
    # explicit "BLENDED" render method (4.2+) or legacy "BLEND" means real transparency.
    if getattr(mat, "surface_render_method", "") == "BLENDED":
        return True
    if bpy.app.version < (4, 2, 0) and getattr(mat, "blend_method", "OPAQUE") == "BLEND":
        return True
    if mat.use_nodes and mat.node_tree is not None:
        for node in mat.node_tree.nodes:
            if node.type != "BSDF_PRINCIPLED":
                continue
            for key in ("Transmission Weight", "Transmission"):
                sock = node.inputs.get(key)
                if sock is not None and not sock.is_linked and sock.default_value > 0.5:
                    return True
            alpha = node.inputs.get("Alpha")
            if alpha is not None and (alpha.is_linked or alpha.default_value < 0.99):
                return True
    return False


def _apply_clay(clay: Any) -> int:
    """Swap every opaque material slot (incl. instance-library objects) to clay; return count.

    ``view_layer.material_override`` is not used: it also hits glass, and on Blender 4.5 EEVEE
    collection-instance members kept their own materials in testing (renders came out coloured).
    """
    swapped = 0
    for obj in bpy.data.objects:
        if obj.type not in {"MESH", "CURVE", "SURFACE", "META", "FONT"}:
            continue
        if not obj.material_slots:
            if obj.type == "MESH" and obj.data is not None and not obj.data.materials:
                obj.data.materials.append(clay)
                swapped += 1
            continue
        for slot in obj.material_slots:
            if _keep_material(slot.material):
                continue
            slot.link = "OBJECT"
            slot.material = clay
            swapped += 1
    return swapped


def render_frame(
    scene: Any, manifest: dict[str, Any], args: argparse.Namespace, cam_cfg: dict[str, Any]
) -> dict[str, Any]:
    from blender_lib._compat import set_render_engine

    info: dict[str, Any] = {"mode": args.mode}
    rx, ry = scene.render.resolution_x, scene.render.resolution_y
    scale = args.res / max(rx, ry)
    scene.render.resolution_x = max(64, int(rx * scale))
    scene.render.resolution_y = max(64, int(ry * scale))
    scene.render.resolution_percentage = 100
    if args.mode in ("clay", "preview"):
        set_render_engine(scene, "eevee")
        with _suppress():
            scene.eevee.taa_render_samples = args.samples
        if args.mode == "clay":
            info["clay_slots"] = _apply_clay(_clay_material())
        # An assembled scene is always lit by the shot rig: lamps that lookdev.json or a hook
        # added are extras, not the key light. Only an opened .blend may bring its own.
        has_light = any(o.type == "LIGHT" for o in scene.objects)
        if args.assemble or not has_light:
            info.update(_light_and_expose(scene, manifest, args, cam_cfg))
    elif args.mode == "asis":
        regions = ((cam_cfg.get("shot_spec") or {}).get("lighting_targets") or {}).get(
            "sun_regions"
        )
        if regions:
            from blender_lib.lighting_rig import measure_existing_sun

            info["sun_reach"] = measure_existing_sun(scene, scene.camera, regions)
    scene.render.image_settings.file_format = "PNG"
    args.render.parent.mkdir(parents=True, exist_ok=True)
    scene.render.filepath = str(args.render.resolve())
    bpy.ops.render.render(write_still=True)
    return info


def _light_and_expose(
    scene: Any, manifest: dict[str, Any], args: argparse.Namespace, cam_cfg: dict[str, Any]
) -> dict[str, Any]:
    """Same light plan as lookdev, keyed for EEVEE clay: rig -> shot plan -> tone solve.

    `lighting_rig.setup_clay_lighting` swaps the world for a directional skylight (+clouds)
    and keys it with a calibrated SUN lamp; fills stay off unless the shot_spec names them,
    practicals are off in daylight and there is no haze unless aerial perspective is asked
    for. ``sun_search_deg`` in the shot_spec lets the probe move a fully blocked sun.
    """
    try:
        from blender_lib.lighting_rig import (
            SUN_BLOCKED_SHARE,
            auto_expose_camera,
            build_lighting_rig,
            search_shot_sun,
            setup_clay_lighting,
        )

        rig = build_lighting_rig(manifest, scene, mood="day")
        info = setup_clay_lighting(scene, rig, cam_cfg)
        reach = search_shot_sun(scene, scene.camera, rig, cam_cfg)
        if reach is not None:
            info["sun_reach"] = reach
            chosen = reach["chosen"]
            info["sun_rotation_deg"] = chosen["rotation_deg"]
            info["sun_elevation_deg"] = chosen["elevation_deg"]
            rig["sun_blocked"] = chosen["lit_share"] < SUN_BLOCKED_SHARE
            if rig["sun_blocked"]:
                print(
                    f"[probe] WARNING SUN_BLOCKED: only {chosen['lit_share']:.1%} of visible"
                    " surfaces see the sun; set lighting_targets.sun_search_deg or fix the cheat"
                )
        scene.view_settings.exposure = 0.0
        ref = cam_cfg.get("reference_image")
        ref_path = args.manifest.resolve().parent / ref if ref else None
        exp = auto_expose_camera(
            scene,
            scene.camera,
            reference_image=ref_path if ref_path and ref_path.is_file() else None,
            start_ev=0.0,
            exposure_cfg=rig["exposure"],
            rig_info=rig,
        )
        src = exp.get("target_source")
        if src and src != "target_p50":
            exp["target_source"] = _repo_rel(str(src))
        print(
            f"[probe] rig ok: sun={info['sun_rotation_deg']:.1f}/{info['sun_elevation_deg']:.1f}"
            f" ev={exp.get('ev')} ({exp.get('mode')})"
        )
        info["exposure"] = exp
        return info
    except Exception as exc:  # keep the probe useful even if the rig fails
        import traceback

        traceback.print_exc()
        print(f"[probe] lighting rig failed ({exc!r}); using a plain sun")
        sun = bpy.data.objects.new("_ProbeSun", bpy.data.lights.new("_ProbeSun", "SUN"))
        sun.data.energy = 5.5
        sun.rotation_euler = (0.9, 0.0, -1.1)
        scene.collection.objects.link(sun)
        return {"lighting": "fallback_sun", "error": repr(exc)}


class _suppress:
    def __enter__(self) -> None:
        return None

    def __exit__(self, *exc: Any) -> bool:
        return True


def main() -> int:
    args = _args()
    manifest_path = args.manifest.resolve()
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    asset_ids = {a["id"] for a in manifest.get("assets", [])}
    scene = bpy.context.scene

    assembly: dict[str, Any] = {}
    if args.assemble:
        from blender_lib.scene_assembler import assemble_scene, setup_all_cameras

        res = assemble_scene(manifest_path, auto_rebuild_stale=args.rebuild_stale)
        setup_all_cameras(manifest)
        assembly = {
            "rebuilt": list(res.get("rebuilt_assets", [])),
            "assembled": len(res.get("assembled_assets", [])),
            "missing_proxies": [n[: -len(PROXY_SUFFIX)] for n in res.get("missing_assets", [])],
        }
        if args.mode == "preview" and args.render is not None:
            from blender_lib.lookdev_runtime import dress_for_preview

            assembly["lookdev"] = dress_for_preview(manifest_path, res, args.camera)
            print(f"[probe] lookdev applied: {assembly['lookdev']}")
    if args.hide:
        assembly.update(_hide_instances(args.hide))
        print(f"[probe] hidden for A/B: {assembly['hidden']} missing: {assembly['hide_missing']}")

    cam = bpy.data.objects.get(args.camera)
    if cam is None or cam.type != "CAMERA":
        print(f"[probe] camera {args.camera!r} not found", file=sys.stderr)
        return 2
    cam_cfg = next((c for c in manifest.get("cameras", []) if c.get("id") == args.camera), {})
    if cam_cfg.get("resolution"):
        scene.render.resolution_x, scene.render.resolution_y = cam_cfg["resolution"]
    scene.camera = cam

    result = probe_camera(scene, cam, asset_ids, args.grid)
    result["assembly"] = assembly
    result["blender_version"] = bpy.app.version_string
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    vis = sorted(result["assets"].items(), key=lambda kv: -kv[1]["visible_fraction"])[:8]
    print(
        f"[probe] {args.camera}: {len(result['assets'])} assets hit, sky={result['sky_fraction']}"
        f" top={[(k, v['visible_fraction']) for k, v in vis]} ({result['seconds']}s)"
    )

    if args.render is not None:
        result["render"] = render_frame(scene, manifest, args, cam_cfg)
        args.out.write_text(
            json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
        print(f"[probe] rendered {args.render} {result['render']}")
    return 0


if __name__ == "__main__":
    code = main()
    if code:
        sys.exit(code)
