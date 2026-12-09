"""Render 8 cinematic 24 fps animated slow push-in demo clips from `scene_master.blend`.

Each clip runs 72 frames (3.0 seconds @ 24 fps) at 1024x576 Cycles OPTIX + Denoiser with
motivated dynamic motion across the interior, courtyard, old street, and mountain basin:
- Spinning ceiling & standing fans, gentle window casement breeze, wind-billowing sheer curtains
- Floating sunlit dust motes, subtle golden-hour sun elevation glide, gentle warm bulb breathing
- Rippling Five-Star Red Flag, swinging playground swings, breeze-swaying hero & street trees
- Drifting autumn sycamore leaves, rising smokestack & coal-stove wisps, and gliding valley swallows

Usage (headless Blender 5.1+):
    blender --background --python scenes/vintage_old_school/render_demo_clips.py -- --clips 1,2,3,4
"""

from __future__ import annotations

import argparse
import contextlib
import math
import random
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from blender_lib.lighting_env import configure_cycles_and_compositor  # noqa: E402

SCENE_DIR = Path(__file__).resolve().parent
MASTER_BLEND = SCENE_DIR / "scene_master.blend"
DEFAULT_OUT_DIR = SCENE_DIR / "renders" / "demo_frames"

# 8 slow cinematic push-in shots preserving each camera's verified exposure EV
CLIPS: list[dict[str, Any]] = [
    {
        "index": 1,
        "slug": "01_classroom_golden_pushin",
        "cam_name": "Cam_01_ClassroomHero",
        "is_interior": True,
        "lens_mm": 32.0,
        "exposure": 0.15,
        "start_loc": (2.05, -3.45, 1.42),
        "end_loc": (1.45, -2.00, 1.40),
        "start_tgt": (-0.55, 3.85, 1.42),
        "end_tgt": (-0.35, 3.95, 1.40),
    },
    {
        "index": 2,
        "slug": "02_window_courtyard_pushin",
        "cam_name": "Cam_02_WindowToCourtyard",
        "is_interior": True,
        "lens_mm": 35.0,
        "exposure": -0.95,
        "start_loc": (0.45, -0.85, 1.52),
        "end_loc": (-0.75, -0.68, 1.54),
        "start_tgt": (-11.5, 0.85, 1.75),
        "end_tgt": (-11.5, 0.95, 1.78),
    },
    {
        "index": 3,
        "slug": "03_corridor_tracking_pushin",
        "cam_name": "Cam_03_CorridorTracking",
        "is_interior": True,
        "lens_mm": 28.0,
        "exposure": 0.10,
        "start_loc": (4.80, -4.10, 1.55),
        "end_loc": (4.80, -1.95, 1.52),
        "start_tgt": (4.80, 6.20, 1.45),
        "end_tgt": (4.80, 6.20, 1.48),
    },
    {
        "index": 4,
        "slug": "04_exterior_facade_pushin",
        "cam_name": "Cam_04_ExteriorFacadeWide",
        "is_interior": False,
        "lens_mm": 35.0,
        "exposure": -2.15,
        "start_loc": (-16.8, -14.8, 4.10),
        "end_loc": (-14.0, -11.9, 4.25),
        "start_tgt": (-1.2, 1.2, 3.8),
        "end_tgt": (-1.0, 1.4, 3.9),
    },
    {
        "index": 5,
        "slug": "05_courtyard_overview_pushin",
        "cam_name": "Cam_05_CourtyardOrbit",
        "is_interior": False,
        "lens_mm": 32.0,
        "exposure": -2.15,
        "start_loc": (-18.5, -22.2, 9.20),
        "end_loc": (-15.4, -18.2, 8.15),
        "start_tgt": (-5.8, -4.5, 2.5),
        "end_tgt": (-5.2, -3.8, 2.7),
    },
    {
        "index": 6,
        "slug": "06_old_street_pushin",
        "cam_name": "Cam_06_NeighborhoodStreet",
        "is_interior": False,
        "lens_mm": 26.0,
        "exposure": -2.05,
        "start_loc": (11.8, -28.4, 3.20),
        "end_loc": (6.6, -28.25, 2.92),
        "start_tgt": (-7.5, -27.8, 3.3),
        "end_tgt": (-10.5, -28.0, 3.1),
    },
    {
        "index": 7,
        "slug": "07_county_basin_pushin",
        "cam_name": "Cam_07_CountyBasinOverview",
        "is_interior": False,
        "lens_mm": 24.0,
        "exposure": -2.15,
        "start_loc": (58.0, -64.0, 25.0),
        "end_loc": (45.5, -55.5, 23.0),
        "start_tgt": (-18.0, -14.0, 18.0),
        "end_tgt": (-16.0, -12.0, 17.5),
    },
    {
        "index": 8,
        "slug": "08_street_closeup_pushin",
        "cam_name": "Cam_08_StreetDetailsCloseup",
        "is_interior": False,
        "lens_mm": 30.0,
        "exposure": -2.00,
        "start_loc": (7.0, -28.0, 1.78),
        "end_loc": (3.3, -28.18, 1.70),
        "start_tgt": (-5.2, -28.6, 1.48),
        "end_tgt": (-7.8, -28.7, 1.52),
    },
]


def _parse_args() -> argparse.Namespace:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(description="Render 24fps animated demo clips.")
    parser.add_argument("--clips", default="all", help="Comma-separated 1-based clip IDs or 'all'.")
    parser.add_argument("--frames", type=int, default=72, help="Frames per clip (default 72 = 3s).")
    parser.add_argument("--width", type=int, default=1024, help="Render width.")
    parser.add_argument("--height", type=int, default=576, help="Render height.")
    parser.add_argument("--samples", type=int, default=28, help="Cycles samples per frame.")
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR, help="Output frame dir.")
    return parser.parse_args(argv)


def _iter_action_fcurves(action: Any) -> list[Any]:
    """Yield FCurves across both Blender 4.x and 5.x slotted action APIs."""
    curves: list[Any] = []
    if action is None:
        return curves
    legacy = getattr(action, "fcurves", None)
    if legacy is not None:
        curves.extend(list(legacy))
    layers = getattr(action, "layers", None)
    if layers is not None:
        for layer in layers:
            for strip in getattr(layer, "strips", ()):
                for cbag in getattr(strip, "channelbags", ()):
                    curves.extend(list(getattr(cbag, "fcurves", ())))
    return curves


def _set_action_interpolation(target: Any, interp: str = "LINEAR") -> None:
    anim_data = getattr(target, "animation_data", None)
    action = getattr(anim_data, "action", None)
    for fcu in _iter_action_fcurves(action):
        for kp in fcu.keyframe_points:
            kp.interpolation = interp


def _add_curtain_and_flag_wind() -> None:
    """Attach smooth vertex-weighted Wave modifiers to classroom curtains & the red flag."""
    import bpy

    for obj in bpy.data.objects:
        if obj.type != "MESH" or obj.data is None:
            continue
        if obj.name.startswith("furn_curtain_rod_sheer"):
            vg = obj.vertex_groups.get("CurtainWind") or obj.vertex_groups.new(name="CurtainWind")
            for v in obj.data.vertices:
                weight = max(0.0, min(1.0, (2.16 - v.co.z) / 2.0)) ** 1.4
                vg.add([v.index], weight, "REPLACE")
            if "CurtainBreeze" not in obj.modifiers:
                mod = obj.modifiers.new(name="CurtainBreeze", type="WAVE")
                mod.use_normal = True
                mod.use_normal_x = True
                mod.use_normal_y = True
                mod.use_normal_z = False
                mod.use_x = False
                mod.use_y = True
                mod.vertex_group = "CurtainWind"
                mod.height = 0.055
                mod.width = 1.15
                mod.narrowness = 1.6
                mod.speed = 0.16
                mod.start_position_x = 0.0
                mod.start_position_y = 0.0
        elif obj.name.startswith("yard_flagpole_and_flag_Flag"):
            vg = obj.vertex_groups.get("FlagWind") or obj.vertex_groups.new(name="FlagWind")
            for v in obj.data.vertices:
                weight = max(0.0, min(1.0, (v.co.x - 0.08) / 1.55)) ** 1.1
                vg.add([v.index], weight, "REPLACE")
            if "FlagFlutter" not in obj.modifiers:
                mod = obj.modifiers.new(name="FlagFlutter", type="WAVE")
                mod.use_normal = True
                mod.use_normal_x = False
                mod.use_normal_y = True
                mod.use_normal_z = False
                mod.use_x = True
                mod.use_y = False
                mod.vertex_group = "FlagWind"
                mod.height = 0.065
                mod.width = 0.72
                mod.narrowness = 1.5
                mod.speed = 0.26
                mod.start_position_x = 0.0


def _ensure_collection(name: str) -> Any:
    import bpy

    col = bpy.data.collections.get(name)
    if col is None:
        col = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(col)
    return col


def _add_drifting_leaves(num_frames: int) -> None:
    """Spawn 20 tumbling autumn sycamore leaves gliding down in the courtyard and street."""
    import bpy

    leaf_col = bpy.data.collections.get("foliage_fallen_leaf_geo")
    if leaf_col is None:
        leaf_blend = SCENE_DIR / "assets" / "foliage_fallen_leaf_geo" / "asset.blend"
        if not leaf_blend.is_file():
            return
        leaf_col = bpy.data.collections.new("foliage_fallen_leaf_geo")
        with bpy.data.libraries.load(str(leaf_blend), link=False) as (d_from, d_to):
            d_to.objects = list(d_from.objects)
        for o in d_to.objects:
            if o is not None:
                leaf_col.objects.link(o)

    fx_col = _ensure_collection("07_DemoDynamics")
    rng = random.Random(1992)
    f_mid1 = max(2, num_frames // 3)
    f_mid2 = max(3, (2 * num_frames) // 3)
    for idx in range(20):
        in_yard = idx < 11
        x0 = rng.uniform(-15.0, -4.0) if in_yard else rng.uniform(-22.0, 9.0)
        y0 = rng.uniform(-14.0, 3.0) if in_yard else rng.uniform(-31.0, -24.0)
        z0 = rng.uniform(2.2, 6.2) if in_yard else rng.uniform(2.0, 5.2)
        dz_tot = rng.uniform(1.6, 2.4)
        dx_tot = rng.uniform(0.7, 1.6)
        dy_tot = rng.uniform(-0.45, 0.45)

        inst = bpy.data.objects.new(f"FX_DriftingLeaf_{idx:02d}", None)
        inst.instance_type = "COLLECTION"
        inst.instance_collection = leaf_col
        sc = rng.uniform(1.15, 1.75)
        inst.scale = (sc, sc, sc)
        fx_col.objects.link(inst)

        r0 = (rng.uniform(0, 6), rng.uniform(0, 6), rng.uniform(0, 6))
        for f, frac in ((1, 0.0), (f_mid1, 0.34), (f_mid2, 0.68), (num_frames, 1.0)):
            flutter = math.sin(frac * math.pi * 2.5 + idx) * 0.22
            inst.location = (
                x0 + dx_tot * frac + flutter,
                y0 + dy_tot * frac + math.cos(frac * math.pi * 2.0 + idx) * 0.16,
                max(0.04, z0 - dz_tot * frac),
            )
            inst.rotation_euler = (
                r0[0] + frac * rng.uniform(1.4, 2.8),
                r0[1] + frac * rng.uniform(1.2, 2.4),
                r0[2] + frac * rng.uniform(2.0, 4.2),
            )
            inst.keyframe_insert(data_path="location", frame=f)
            inst.keyframe_insert(data_path="rotation_euler", frame=f)


def _add_chimney_smoke(num_frames: int) -> None:
    """Add soft radial-falloff volumetric smoke wisps at factory smokestack & coal stove."""
    import bmesh
    import bpy
    from mathutils import Vector

    fx_col = _ensure_collection("07_DemoDynamics")
    mat = bpy.data.materials.new("FX_SmokeWispMat")
    nt = getattr(mat, "node_tree", None)
    if nt is None:
        mat.use_nodes = True
        nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    vec_len = nt.nodes.new("ShaderNodeVectorMath")
    vec_len.operation = "LENGTH"
    falloff = nt.nodes.new("ShaderNodeMapRange")
    falloff.clamp = True
    falloff.inputs["From Min"].default_value = 0.0
    falloff.inputs["From Max"].default_value = 0.95
    falloff.inputs["To Min"].default_value = 0.14
    falloff.inputs["To Max"].default_value = 0.0
    vol = nt.nodes.new("ShaderNodeVolumeScatter")
    vol.inputs["Color"].default_value = (0.82, 0.83, 0.86, 1.0)
    vol.inputs["Anisotropy"].default_value = 0.35

    nt.links.new(tex_coord.outputs["Object"], vec_len.inputs[0])
    nt.links.new(vec_len.outputs["Value"], falloff.inputs["Value"])
    nt.links.new(falloff.outputs["Result"], vol.inputs["Density"])
    nt.links.new(vol.outputs["Volume"], out.inputs["Volume"])

    # The smokestack is its own split sub-asset (D4/D7): take the crown from the world bbox of
    # its placed meshes (the lightning conductor stands ~0.7 m above the crown rim).
    stack_meshes = [
        o
        for o in bpy.data.objects
        if o.type == "MESH" and o.name.startswith("env_county_smokestack_boiler_smokestack")
    ]
    if stack_meshes:
        corners = [o.matrix_world @ Vector(c) for o in stack_meshes for c in o.bound_box]
        xs, ys = [c.x for c in corners], [c.y for c in corners]
        top = max(c.z for c in corners) - 0.7
        stack_top = Vector(((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, top))
    else:
        stack_top = Vector((-80.5, -19.5, 28.5))

    stove_top = Vector((4.4, -32.7, 1.55))

    configs = [
        (stack_top, 6, 0.85, 2.10, 8.5, 5.2),
        (stove_top, 3, 0.08, 0.22, 1.6, 0.9),
    ]
    puff_idx = 0
    for origin, count, r_start, r_end, rise_h, drift_x in configs:
        for i in range(count):
            bm = bmesh.new()
            bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0)
            mesh = bpy.data.meshes.new(f"FX_SmokeMesh_{puff_idx:02d}")
            bm.to_mesh(mesh)
            bm.free()
            mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
            mesh.materials.append(mat)
            obj = bpy.data.objects.new(f"FX_SmokeWisp_{puff_idx:02d}", mesh)
            fx_col.objects.link(obj)
            puff_idx += 1

            phase = i / float(count)
            for f in (1, num_frames // 2, num_frames):
                t = (f - 1) / float(max(1, num_frames - 1))
                u = (phase + t * 0.75) % 1.0
                obj.location = (
                    origin.x + drift_x * u + 0.35 * math.sin(u * math.tau + i),
                    origin.y - drift_x * 0.35 * u,
                    origin.z + rise_h * u,
                )
                r = r_start + (r_end - r_start) * u
                obj.scale = (r, r * 0.9, r * 0.78)
                obj.keyframe_insert(data_path="location", frame=f)
                obj.keyframe_insert(data_path="scale", frame=f)


def _add_gliding_swallows(num_frames: int) -> None:
    """Spawn 5 tiny V-winged silhouette swallows gliding across the distant mountain sky."""
    import bmesh
    import bpy

    fx_col = _ensure_collection("07_DemoDynamics")
    mat = bpy.data.materials.new("FX_SwallowDark")
    mat.use_nodes = True
    bsdf = next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf is not None:
        bsdf.inputs["Base Color"].default_value = (0.04, 0.04, 0.05, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.8

    for i in range(5):
        bm = bmesh.new()
        v_head = bm.verts.new((0.0, 0.22, 0.0))
        v_tail = bm.verts.new((0.0, -0.24, 0.0))
        v_lw = bm.verts.new((-0.55, -0.04, 0.16))
        v_rw = bm.verts.new((0.55, -0.04, 0.16))
        bm.faces.new((v_head, v_tail, v_lw))
        bm.faces.new((v_head, v_rw, v_tail))
        mesh = bpy.data.meshes.new(f"FX_SwallowMesh_{i}")
        bm.to_mesh(mesh)
        bm.free()
        mesh.materials.append(mat)

        bird = bpy.data.objects.new(f"FX_BasinBird_{i}", mesh)
        fx_col.objects.link(bird)

        x0, y0, z0 = -38.0 + i * 3.8, 16.0 - i * 2.5, 31.0 + (i % 3) * 2.2
        x1, y1, z1 = 10.0 + i * 3.2, -10.0 - i * 2.0, 34.0 + (i % 3) * 1.8
        bird.rotation_euler = (0.0, 0.0, math.radians(-120.0))
        for step in range(7):
            f = 1 + int(round((step / 6.0) * (num_frames - 1)))
            t = (f - 1) / float(max(1, num_frames - 1))
            bird.location = (
                x0 + (x1 - x0) * t,
                y0 + (y1 - y0) * t,
                z0 + (z1 - z0) * t + 0.35 * math.sin(t * math.tau + i),
            )
            flap = 0.55 + 0.85 * math.sin(step * math.pi * 0.9 + i)
            bird.scale = (1.0, 1.0, flap)
            bird.keyframe_insert(data_path="location", frame=f)
            bird.keyframe_insert(data_path="scale", frame=f)


def _setup_environment_motion(num_frames: int) -> None:
    """Apply smooth 24 fps environmental animation across the entire campus & basin."""
    import bpy

    scene = bpy.context.scene
    scene.render.fps = 24
    scene.frame_start = 1
    scene.frame_end = num_frames
    scene.frame_set(1)

    _add_curtain_and_flag_wind()
    _add_drifting_leaves(num_frames)
    _add_chimney_smoke(num_frames)
    _add_gliding_swallows(num_frames)

    f_q1 = max(2, num_frames // 4)
    f_mid = max(3, num_frames // 2)
    f_q3 = max(4, (3 * num_frames) // 4)
    spin_frames = (1, f_q1, f_mid, f_q3, num_frames)

    for idx, obj in enumerate(bpy.data.objects):
        if obj.name.startswith("PIVOT_FAN_BLADES_STAND"):
            obj.animation_data_clear()
            for f in spin_frames:
                t = (f - 1) / float(max(1, num_frames - 1))
                obj.rotation_euler = (0.0, math.radians(1260.0 * t), 0.0)
                obj.keyframe_insert(data_path="rotation_euler", frame=f)
            _set_action_interpolation(obj, "LINEAR")
        elif obj.name.startswith("PIVOT_FAN_BLADES"):
            obj.animation_data_clear()
            for f in spin_frames:
                t = (f - 1) / float(max(1, num_frames - 1))
                obj.rotation_euler = (0.0, 0.0, math.radians(540.0 * t))
                obj.keyframe_insert(data_path="rotation_euler", frame=f)
            _set_action_interpolation(obj, "LINEAR")
        elif obj.name.startswith("PIVOT_WINDOW_SASH"):
            base_z = obj.rotation_euler.z
            obj.animation_data_clear()
            for f, dz in ((1, -0.6), (f_mid, 1.2), (num_frames, -0.6)):
                obj.rotation_euler.z = base_z + math.radians(dz)
                obj.keyframe_insert(data_path="rotation_euler", frame=f)
        elif obj.name.startswith("PIVOT_SWING_SEAT"):
            sign = 1.0 if obj.name.endswith("_L") else -1.0
            obj.animation_data_clear()
            for f, deg in ((1, 5.0 * sign), (f_mid, -6.0 * sign), (num_frames, 5.0 * sign)):
                obj.rotation_euler = (math.radians(deg), 0.0, 0.0)
                obj.keyframe_insert(data_path="rotation_euler", frame=f)
        elif obj.name == "Sunlit_Dust_Motes":
            base_loc = obj.location.copy()
            obj.animation_data_clear()
            for f, off in (
                (1, (0.0, 0.0, 0.0)),
                (f_mid, (0.09, 0.04, 0.07)),
                (num_frames, (0.16, 0.07, 0.12)),
            ):
                obj.location = (base_loc.x + off[0], base_loc.y + off[1], base_loc.z + off[2])
                obj.keyframe_insert(data_path="location", frame=f)
        elif obj.name.startswith(
            (
                "tree_sycamore_hero_a_ROOT",
                "tree_sycamore_hero_b_ROOT",
                "tree_locust_old_courtyard_ROOT",
                "tree_cypress_perimeter_ROOT",
                "tree_sycamore_hero_a_root",
                "tree_sycamore_hero_b_root",
                "tree_locust_old_courtyard_root",
                "tree_cypress_perimeter_root",
                "inst_street_tree_",
                "inst_sycamore_",
                "inst_cypress_",
                "inst_tree_",
            )
        ):
            base_r = obj.rotation_euler.copy()
            obj.animation_data_clear()
            phase = (idx * 0.73) % math.tau
            for f, t in (
                (1, 0.0),
                (max(2, num_frames // 3), 0.34),
                (max(3, (2 * num_frames) // 3), 0.68),
                (num_frames, 1.0),
            ):
                rx = math.radians(0.65 * math.sin(t * math.tau + phase))
                ry = math.radians(0.50 * math.cos(t * math.tau + phase * 1.3))
                obj.rotation_euler = (base_r.x + rx, base_r.y + ry, base_r.z)
                obj.keyframe_insert(data_path="rotation_euler", frame=f)

    # Subtle golden-hour Nishita sun elevation & rotation glide across 3 seconds
    world = scene.world
    if world is not None and world.use_nodes and world.node_tree is not None:
        for node in world.node_tree.nodes:
            if node.type == "TEX_SKY":
                base_rot = node.sun_rotation
                node.sun_elevation = math.radians(16.9)
                node.sun_rotation = base_rot
                node.keyframe_insert(data_path="sun_elevation", frame=1)
                node.keyframe_insert(data_path="sun_rotation", frame=1)
                node.sun_elevation = math.radians(16.1)
                node.sun_rotation = base_rot + math.radians(1.0)
                node.keyframe_insert(data_path="sun_elevation", frame=num_frames)
                node.keyframe_insert(data_path="sun_rotation", frame=num_frames)
                break

    # Gentle ±3% organic warm breathing on practical point lamps
    for idx, light_obj in enumerate(bpy.data.objects):
        if light_obj.type != "LIGHT" or not light_obj.name.startswith("Practical_"):
            continue
        ld = light_obj.data
        base_e = ld.energy
        ld.keyframe_insert(data_path="energy", frame=1)
        ld.energy = base_e * (1.03 if idx % 2 == 0 else 0.97)
        ld.keyframe_insert(data_path="energy", frame=f_mid)
        ld.energy = base_e
        ld.keyframe_insert(data_path="energy", frame=num_frames)


def _animate_pushin_camera(cam_obj: Any, clip: dict[str, Any], num_frames: int) -> None:
    from mathutils import Vector

    cam_obj.constraints.clear()
    cam_obj.animation_data_clear()
    cam_obj.data.lens = float(clip["lens_mm"])

    p0 = Vector(clip["start_loc"])
    p1 = Vector(clip["end_loc"])
    t0 = Vector(clip["start_tgt"])
    t1 = Vector(clip["end_tgt"])

    r0 = (t0 - p0).to_track_quat("-Z", "Y").to_euler("XYZ")
    r1 = (t1 - p1).to_track_quat("-Z", "Y").to_euler("XYZ")
    r1.make_compatible(r0)

    cam_obj.rotation_mode = "XYZ"
    cam_obj.location = p0
    cam_obj.rotation_euler = r0
    cam_obj.keyframe_insert(data_path="location", frame=1)
    cam_obj.keyframe_insert(data_path="rotation_euler", frame=1)

    cam_obj.location = p1
    cam_obj.rotation_euler = r1
    cam_obj.keyframe_insert(data_path="location", frame=num_frames)
    cam_obj.keyframe_insert(data_path="rotation_euler", frame=num_frames)

    _set_action_interpolation(cam_obj, "BEZIER")


def main() -> None:
    import bpy

    args = _parse_args()
    if args.clips.strip().lower() == "all":
        selected = CLIPS
    else:
        wanted = {int(x.strip()) for x in args.clips.split(",") if x.strip()}
        selected = [c for c in CLIPS if c["index"] in wanted]

    if not selected:
        raise ValueError(f"No matching clips for --clips={args.clips!r}")

    bpy.ops.wm.open_mainfile(filepath=str(MASTER_BLEND))
    scene = bpy.context.scene

    configure_cycles_and_compositor(
        scene,
        samples=args.samples,
        glare_threshold=2.0,
        glare_strength=0.18,
        enable_gpu=True,
        max_bounces=8,
        transparent_max_bounces=16,
        volume_bounces=1,
        enable_mist_pass=True,
        mist_start_m=24.0,
        mist_depth_m=260.0,
        look="AgX - Punchy",
        color_balance=((0.985, 0.996, 1.018), (1.012, 1.00, 0.985), (1.035, 1.008, 0.955)),
    )
    scene.render.resolution_x = args.width
    scene.render.resolution_y = args.height
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.use_persistent_data = True
    scene.cycles.samples = args.samples
    scene.cycles.diffuse_bounces = 4
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.032
    scene.cycles.use_animated_seed = False
    with contextlib.suppress(TypeError):
        scene.cycles.denoiser = "OPTIX"

    _setup_environment_motion(args.frames)
    tyndall_vol = bpy.data.objects.get("Classroom_Tyndall_Volume")

    for clip in selected:
        cam_obj = bpy.data.objects.get(clip["cam_name"])
        if cam_obj is None:
            raise KeyError(f"Camera {clip['cam_name']!r} not found in {MASTER_BLEND}")

        if tyndall_vol is not None:
            tyndall_vol.hide_render = not bool(clip["is_interior"])

        scene.camera = cam_obj
        scene.view_settings.exposure = float(clip["exposure"])
        _animate_pushin_camera(cam_obj, clip, args.frames)

        clip_dir = args.out_dir / clip["slug"]
        clip_dir.mkdir(parents=True, exist_ok=True)
        for frame_no in range(1, args.frames + 1):
            out_png = clip_dir / f"frame_{frame_no:04d}.png"
            if out_png.is_file() and out_png.stat().st_size > 0:
                continue
            scene.frame_set(frame_no)
            scene.render.filepath = str(out_png)
            bpy.ops.render.render(write_still=True)

        print(f"[OK] Rendered clip {clip['index']}: {clip['slug']} ({args.frames} frames)")


if __name__ == "__main__":
    main()
