"""Gate 2 full-campus 3D spatial blockout and 5-camera EEVEE render runner.

Usage (headless Blender 5.1+):
    blender --background --factory-startup --python-exit-code 1 \
        --python scenes/vintage_old_school/run_blockout.py
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import bmesh  # noqa: E402
import bpy  # noqa: E402

from blender_lib._compat import (  # noqa: E402
    ensure_collection,
    ensure_node_tree,
    find_node_by_type,
    get_socket,
    set_render_engine,
)
from blender_lib.scene_assembler import (  # noqa: E402
    _create_bottom_center_box,
    build_blockout,
    plan_instances,
    setup_all_cameras,
)

SCENE_DIR = Path(__file__).resolve().parent
MANIFEST_PATH = SCENE_DIR / "scene_manifest.json"
RENDERS_DIR = SCENE_DIR / "renders"

# Color coding by collection so Gate 2 blockout clearly separates zones.
COLLECTION_COLORS: dict[str, tuple[float, float, float, float]] = {
    "01_Architecture": (0.72, 0.70, 0.66, 1.0),
    "02_Hero": (0.45, 0.62, 0.78, 1.0),
    "03_Props": (0.80, 0.68, 0.50, 1.0),
    "04_Foliage": (0.36, 0.58, 0.36, 1.0),
    "07_Horizon": (0.50, 0.58, 0.68, 1.0),
}


def _make_blockout_mat(
    name: str,
    rgba: tuple[float, float, float, float],
    *,
    alpha: float = 1.0,
) -> bpy.types.Material:
    mat = bpy.data.materials.new(name)
    nt = ensure_node_tree(mat)
    bsdf = find_node_by_type(nt, "BSDF_PRINCIPLED")
    if bsdf is not None:
        base_in = get_socket(bsdf.inputs, "Base Color")
        rough_in = get_socket(bsdf.inputs, "Roughness")
        alpha_in = get_socket(bsdf.inputs, "Alpha")
        if base_in is not None:
            base_in.default_value = rgba
        if rough_in is not None:
            rough_in.default_value = 0.82
        if alpha_in is not None:
            alpha_in.default_value = alpha
    if alpha < 1.0 and hasattr(mat, "surface_render_method"):
        mat.surface_render_method = "DITHERED"
    return mat


def _replace_with_tree_proxy(obj: bpy.types.Object) -> None:
    """Replace a solid tree bounding cube with a trunk + elevated canopy proxy."""
    dims = obj.dimensions
    wx, dy, hz = max(dims.x, 1.0), max(dims.y, 1.0), max(dims.z, 2.0)
    trunk_r = min(wx, dy) * 0.065
    trunk_h = hz * 0.42
    canopy_r_xy = min(wx, dy) * 0.46
    canopy_r_z = hz * 0.32

    bm = bmesh.new()
    # Trunk cylinder (bottom at z=0)
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=10,
        radius1=trunk_r * 1.25,
        radius2=trunk_r * 0.85,
        depth=trunk_h,
    )
    for v in bm.verts:
        v.co.z += trunk_h * 0.5

    # Elevated canopy icosphere so sightlines under the tree branches stay clear
    res = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0)
    for v in res["verts"]:
        v.co.x *= canopy_r_xy
        v.co.y *= canopy_r_xy
        v.co.z = v.co.z * canopy_r_z + (hz - canopy_r_z)

    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()


def _replace_with_horizon_ring(obj: bpy.types.Object) -> None:
    """Replace enclosing 07_Horizon bounding cubes with a hollow distant perimeter ridge ring."""
    dims = obj.dimensions
    rx = max(dims.x * 0.5, 40.0)
    ry = max(dims.y * 0.5, 40.0)
    hz = max(dims.z, 8.0)
    inner_scale = 0.84
    segs = 32

    bm = bmesh.new()
    ring_inner_bot = []
    ring_outer_bot = []
    ring_top = []
    for i in range(segs):
        ang = (2.0 * math.pi * i) / segs
        ca, sa = math.cos(ang), math.sin(ang)
        undul = 0.72 + 0.28 * math.sin(ang * 5.0 + 0.7)
        ring_inner_bot.append(bm.verts.new((ca * rx * inner_scale, sa * ry * inner_scale, 0.0)))
        ring_outer_bot.append(bm.verts.new((ca * rx, sa * ry, 0.0)))
        ring_top.append(
            bm.verts.new(
                (
                    ca * rx * ((1.0 + inner_scale) * 0.5),
                    sa * ry * ((1.0 + inner_scale) * 0.5),
                    hz * undul,
                )
            )
        )

    for i in range(segs):
        j = (i + 1) % segs
        bm.faces.new((ring_inner_bot[i], ring_inner_bot[j], ring_top[j], ring_top[i]))
        bm.faces.new((ring_top[i], ring_top[j], ring_outer_bot[j], ring_outer_bot[i]))

    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()


def _replace_with_window_frame_proxy(obj: bpy.types.Object) -> None:
    """Cut a clear center aperture into window-wall/frame proxies for Cam_02 sightlines."""
    dims = obj.dimensions
    wx, dy, hz = max(dims.x, 0.08), max(dims.y, 0.08), max(dims.z, 0.5)
    # Build sill (bottom 0.85m) + lintel (top 0.65m) + left/right piers (0.28m each)
    sill_h = min(0.85, hz * 0.26)
    lintel_h = min(0.65, hz * 0.20)
    pier_y = min(0.28, dy * 0.14)

    bm = bmesh.new()

    def _add_subbox(cx: float, cy: float, z0: float, sx: float, sy: float, sz: float) -> None:
        if sx <= 0.001 or sy <= 0.001 or sz <= 0.001:
            return
        res = bmesh.ops.create_cube(bm, size=1.0)
        for v in res["verts"]:
            v.co.x = v.co.x * sx + cx
            v.co.y = v.co.y * sy + cy
            v.co.z = (v.co.z + 0.5) * sz + z0

    _add_subbox(0.0, 0.0, 0.0, wx, dy, sill_h)
    _add_subbox(0.0, 0.0, hz - lintel_h, wx, dy, lintel_h)
    mid_h = hz - sill_h - lintel_h
    _add_subbox(0.0, -dy * 0.5 + pier_y * 0.5, sill_h, wx, pier_y, mid_h)
    _add_subbox(0.0, dy * 0.5 - pier_y * 0.5, sill_h, wx, pier_y, mid_h)

    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()


def _setup_blockout_lighting() -> None:
    """Add neutral sunlit exterior + soft interior bounce so all 5 cameras are evenly legible."""
    scene = bpy.context.scene
    col = ensure_collection("05_Lights_Cam")

    world = bpy.data.worlds.new("Blockout_World")
    scene.world = world
    nt = ensure_node_tree(world)
    bg = find_node_by_type(nt, "BACKGROUND")
    if bg is not None:
        col_in = get_socket(bg.inputs, "Color")
        str_in = get_socket(bg.inputs, "Strength")
        if col_in is not None:
            col_in.default_value = (0.76, 0.84, 0.94, 1.0)
        if str_in is not None:
            str_in.default_value = 0.85

    interior_lights = [
        ("Blockout_Classroom_Fill", (0.0, 0.0, 3.05), 260.0, 4.5),
        ("Blockout_Corridor_Fill", (4.8, 0.0, 3.05), 180.0, 3.5),
    ]
    for name, loc, energy, size in interior_lights:
        ldata = bpy.data.lights.new(name, type="AREA")
        ldata.energy = energy
        ldata.size = size
        ldata.color = (1.0, 0.96, 0.90)
        lobj = bpy.data.objects.new(name, ldata)
        lobj.location = loc
        col.objects.link(lobj)


def main() -> None:
    RENDERS_DIR.mkdir(parents=True, exist_ok=True)
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))

    # 1. Build base asset blockout boxes via shared pipeline.
    build_blockout(MANIFEST_PATH, clear_existing=True, render_path=None)

    # 2. Also spawn proxy boxes for v2 `instances` & `override_instances` (desk rows, trees, etc.).
    inst_plan = plan_instances(MANIFEST_PATH)
    for group_key in ("instances", "override_instances"):
        for rec in inst_plan[group_key]:
            col = ensure_collection(rec["collection"])
            _create_bottom_center_box(
                f"{rec['id']}_INST_BLOCKOUT",
                rec["dimensions_m"],
                rec["location_m"],
                rec["rotation_rad"],
                rec["scale"],
                col,
                material=None,
            )

    # 3. Refine enclosing proxies (horizon, trees, windows) & color-code by collection.
    col_mats = {
        cname: _make_blockout_mat(f"Blockout_{cname}", rgba)
        for cname, rgba in COLLECTION_COLORS.items()
    }
    curtain_mat = _make_blockout_mat("Blockout_Curtain", (0.94, 0.91, 0.82, 1.0), alpha=0.25)
    default_mat = _make_blockout_mat("Blockout_Default", (0.65, 0.65, 0.68, 1.0))

    for obj in list(bpy.data.objects):
        if obj.type != "MESH":
            continue
        lower_name = obj.name.lower()
        col_names = {c.name for c in obj.users_collection}

        if "07_Horizon" in col_names and ("treeline" in lower_name or "hills" in lower_name):
            _replace_with_horizon_ring(obj)
        elif "04_Foliage" in col_names and any(
            tok in lower_name for tok in ("tree_", "sycamore", "locust", "cypress")
        ):
            _replace_with_tree_proxy(obj)
        elif any(
            tok in lower_name
            for tok in (
                "wall_window_bay",
                "facade_wall_bay_l1",
                "casement_window",
                "transom_hopper",
            )
        ):
            _replace_with_window_frame_proxy(obj)

        if "curtain" in lower_name:
            mat = curtain_mat
        else:
            mat = default_mat
            for cname in COLLECTION_COLORS:
                if cname in col_names:
                    mat = col_mats[cname]
                    break
        obj.data.materials.clear()
        obj.data.materials.append(mat)

    # 4. Setup all 5 named cameras & neutral blockout lighting.
    cameras = setup_all_cameras(manifest)
    _setup_blockout_lighting()

    # 5. Render each of the 5 named cameras at 960x640 EEVEE for Gate 2 verification.
    scene = bpy.context.scene
    set_render_engine(scene, "eevee")
    scene.render.resolution_x = 960
    scene.render.resolution_y = 640
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"

    rendered: list[str] = []
    for idx, cam_cfg in enumerate(manifest.get("cameras", []), start=1):
        cam_id = str(cam_cfg["id"])
        cam_obj = cameras[cam_id]
        scene.camera = cam_obj
        out_path = RENDERS_DIR / f"blockout_cam_{idx:02d}.png"
        scene.render.filepath = str(out_path)
        bpy.ops.render.render(write_still=True)
        rendered.append(f"{cam_id} -> {out_path.name}")

    bpy.ops.wm.save_as_mainfile(filepath=str(SCENE_DIR / "scene_master.blend"))
    print("[OK] Gate 2 blockout rendered:", ", ".join(rendered))


if __name__ == "__main__":
    main()
