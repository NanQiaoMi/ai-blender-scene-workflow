"""Headless Cycles/bpy physics preroll baking for organic cloth & zero-float rigid bodies."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from blender_lib.geo_primitives import ensure_slot_material

CLOTH_PRESETS: dict[str, dict[str, float]] = {
    "curtain_linen": {
        "mass": 0.28,
        "tension_stiffness": 15.0,
        "bending_stiffness": 0.4,
        "air_damping": 1.2,
        "quality": 5,
    },
    "awning_canvas": {
        "mass": 0.65,
        "tension_stiffness": 45.0,
        "bending_stiffness": 6.0,
        "air_damping": 1.5,
        "quality": 6,
    },
    "fabric_bag": {
        "mass": 0.55,
        "tension_stiffness": 35.0,
        "bending_stiffness": 4.5,
        "air_damping": 1.4,
        "quality": 6,
    },
    "laundry_cotton": {
        "mass": 0.24,
        "tension_stiffness": 18.0,
        "bending_stiffness": 0.5,
        "air_damping": 1.3,
        "quality": 5,
    },
    "tablecloth": {
        "mass": 0.35,
        "tension_stiffness": 22.0,
        "bending_stiffness": 1.2,
        "air_damping": 1.2,
        "quality": 5,
    },
}


def validate_physics_bake_params(preroll_frames: int, *, max_frames: int = 120) -> int:
    """Validate bounded headless physics simulation preroll frames."""
    frames = int(preroll_frames)
    if frames < 2 or frames > int(max_frames):
        raise ValueError(f"`preroll_frames` must be in [2, {max_frames}], got {preroll_frames}.")
    return frames


def create_pinned_cloth_mesh(
    name: str,
    width_m: float,
    height_m: float,
    *,
    seg_x: int = 20,
    seg_y: int = 24,
    pin_edge: str = "top",
    location_m: tuple[float, float, float] = (0.0, 0.0, 2.0),
    slot_name: str = "SLOT_FABRIC_CURTAIN",
    collection: Any | None = None,
) -> Any:
    """Create a subdivided quad cloth sheet with `[0, 1]` UVs and a named `PinGroup`."""
    import bmesh
    import bpy

    if width_m <= 0.0 or height_m <= 0.0:
        raise ValueError("`width_m` and `height_m` must be > 0.0")
    sx = max(2, int(seg_x))
    sy = max(2, int(seg_y))

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.verify()
    grid_verts: list[list[Any]] = []
    for iy in range(sy + 1):
        v_frac = iy / float(sy)
        z = -v_frac * float(height_m)
        row: list[Any] = []
        for ix in range(sx + 1):
            u_frac = ix / float(sx)
            x = (u_frac - 0.5) * float(width_m)
            row.append(bm.verts.new((x, 0.0, z)))
        grid_verts.append(row)

    for iy in range(sy):
        for ix in range(sx):
            v0 = grid_verts[iy][ix]
            v1 = grid_verts[iy][ix + 1]
            v2 = grid_verts[iy + 1][ix + 1]
            v3 = grid_verts[iy + 1][ix]
            face = bm.faces.new((v0, v1, v2, v3))
            uvs = (
                (ix / float(sx), 1.0 - iy / float(sy)),
                ((ix + 1) / float(sx), 1.0 - iy / float(sy)),
                ((ix + 1) / float(sx), 1.0 - (iy + 1) / float(sy)),
                (ix / float(sx), 1.0 - (iy + 1) / float(sy)),
            )
            for loop, uv in zip(face.loops, uvs, strict=True):
                loop[uv_layer].uv = uv

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(f"{name}_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(ensure_slot_material(slot_name))
    mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))

    obj = bpy.data.objects.new(name, mesh)
    obj.location = tuple(float(v) for v in location_m)
    target_col = collection or bpy.context.scene.collection
    target_col.objects.link(obj)

    pin_vg = obj.vertex_groups.new(name="PinGroup")
    stride = sx + 1
    pinned_indices: list[int] = []
    mode = pin_edge.strip().lower()
    if mode == "top":
        pinned_indices = list(range(stride))
    elif mode == "corners":
        pinned_indices = [0, sx, sy * stride, sy * stride + sx]
    elif mode == "left_right":
        for iy in range(sy + 1):
            pinned_indices.extend((iy * stride, iy * stride + sx))
    elif mode == "perimeter":
        for iy in range(sy + 1):
            for ix in range(sx + 1):
                if iy in (0, sy) or ix in (0, sx):
                    pinned_indices.append(iy * stride + ix)
    else:
        raise ValueError(
            f"Unknown `pin_edge` `{pin_edge}`; expected top|corners|left_right|perimeter."
        )
    pin_vg.add(pinned_indices, 1.0, "REPLACE")
    return obj


def bake_cloth_to_static_mesh(
    obj: Any,
    *,
    preset: str = "curtain_linen",
    pin_group: str = "PinGroup",
    wind_strength: float = 25.0,
    wind_direction: tuple[float, float, float] = (0.3, 0.95, 0.0),
    preroll_frames: int = 36,
    solidify_thickness_m: float = 0.005,
) -> Any:
    """Run headless Cloth physics for `preroll_frames` and freeze into a clean static mesh."""
    import bpy
    from mathutils import Vector

    if getattr(obj, "type", None) != "MESH":
        raise TypeError("`obj` must be a Blender MESH object.")
    if preset not in CLOTH_PRESETS:
        raise ValueError(f"Unknown cloth preset `{preset}`; expected {sorted(CLOTH_PRESETS)}")
    frames = validate_physics_bake_params(preroll_frames)
    cfg = CLOTH_PRESETS[preset]

    scene = bpy.context.scene
    prev_frame = scene.frame_current

    cloth_mod = obj.modifiers.new(name="ClothBake", type="CLOTH")
    cs = cloth_mod.settings
    cs.mass = float(cfg["mass"])
    cs.tension_stiffness = float(cfg["tension_stiffness"])
    cs.bending_stiffness = float(cfg["bending_stiffness"])
    cs.air_damping = float(cfg["air_damping"])
    cs.quality = int(cfg["quality"])
    if pin_group and pin_group in obj.vertex_groups:
        cs.vertex_group_mass = pin_group

    if hasattr(cloth_mod, "point_cache") and cloth_mod.point_cache is not None:
        cloth_mod.point_cache.frame_start = 1
        cloth_mod.point_cache.frame_end = frames

    wind_obj: Any | None = None
    if wind_strength != 0.0:
        dvec = Vector(wind_direction).normalized()
        bpy.ops.object.effector_add(type="WIND", location=obj.location - dvec * 2.0)
        wind_obj = bpy.context.active_object
        wind_obj.name = f"__TmpClothWind_{obj.name}"
        wind_obj.field.strength = float(wind_strength)
        wind_obj.rotation_euler = dvec.to_track_quat("Z", "Y").to_euler()

    try:
        scene.frame_start = 1
        scene.frame_end = max(scene.frame_end, frames)
        for frame in range(1, frames + 1):
            scene.frame_set(frame)

        depsgraph = bpy.context.evaluated_depsgraph_get()
        eval_obj = obj.evaluated_get(depsgraph)
        baked_mesh = bpy.data.meshes.new_from_object(
            eval_obj, preserve_all_data_layers=True, depsgraph=depsgraph
        )
        orig_mats = list(obj.data.materials)
        baked_mesh.materials.clear()
        for m in orig_mats:
            baked_mesh.materials.append(m)
        old_mesh = obj.data
        obj.modifiers.remove(cloth_mod)
        obj.data = baked_mesh
        if old_mesh is not None and old_mesh.users == 0:
            bpy.data.meshes.remove(old_mesh)
    finally:
        if wind_obj is not None:
            bpy.data.objects.remove(wind_obj, do_unlink=True)
        scene.frame_set(prev_frame)

    if solidify_thickness_m > 0.0:
        sol = obj.modifiers.new(name="ClothThickness", type="SOLIDIFY")
        sol.thickness = float(solidify_thickness_m)
        sol.offset = 0.0
    return obj


def bake_rigid_body_settle(
    prop_objects: Sequence[Any],
    ground_objects: Sequence[Any],
    *,
    preroll_frames: int = 36,
    friction: float = 0.75,
    bounciness: float = 0.05,
) -> list[tuple[float, float, float]]:
    """Drop `prop_objects` onto `ground_objects` via Rigid Body physics and freeze resting pose."""
    import bpy

    if not prop_objects:
        return []
    frames = validate_physics_bake_params(preroll_frames)
    scene = bpy.context.scene
    prev_frame = scene.frame_current
    created_world = False
    if scene.rigidbody_world is None:
        bpy.ops.rigidbody.world_add()
        created_world = True

    rbw = scene.rigidbody_world
    if rbw.point_cache is not None:
        rbw.point_cache.frame_start = 1
        rbw.point_cache.frame_end = frames

    added_rb: list[Any] = []
    recentered_offsets: dict[Any, Any] = {}

    def _center_mesh_to_bbox(target_obj: Any) -> None:
        from mathutils import Vector

        if getattr(target_obj, "type", None) != "MESH" or target_obj.data is None:
            return
        mesh = target_obj.data
        if len(mesh.vertices) == 0:
            return
        pts = [v.co.copy() for v in mesh.vertices]
        cx = 0.5 * (min(p.x for p in pts) + max(p.x for p in pts))
        cy = 0.5 * (min(p.y for p in pts) + max(p.y for p in pts))
        cz = 0.5 * (min(p.z for p in pts) + max(p.z for p in pts))
        local_center = Vector((cx, cy, cz))
        if local_center.length <= 1e-4:
            return
        for v in mesh.vertices:
            v.co -= local_center
        mesh.update()
        world_delta = target_obj.matrix_world.to_3x3() @ local_center
        target_obj.location = Vector(target_obj.location) + world_delta
        recentered_offsets[target_obj] = local_center

    def _add_rb(target_obj: Any, rb_type: str, shape: str) -> None:
        bpy.ops.object.select_all(action="DESELECT")
        target_obj.select_set(True)
        bpy.context.view_layer.objects.active = target_obj
        if target_obj.rigid_body is None:
            bpy.ops.rigidbody.object_add(type=rb_type)
            added_rb.append(target_obj)
        rb = target_obj.rigid_body
        rb.type = rb_type
        rb.collision_shape = shape
        if hasattr(rb, "use_margin"):
            rb.use_margin = True
            rb.collision_margin = 0.002
        rb.friction = float(friction)
        rb.restitution = float(bounciness)

    try:
        for obj in (*ground_objects, *prop_objects):
            _center_mesh_to_bbox(obj)
        bpy.context.view_layer.update()

        for g_obj in ground_objects:
            _add_rb(g_obj, "PASSIVE", "MESH")
        for p_obj in prop_objects:
            _add_rb(p_obj, "ACTIVE", "CONVEX_HULL")

        scene.frame_start = 1
        scene.frame_end = max(scene.frame_end, frames)
        for frame in range(1, frames + 1):
            scene.frame_set(frame)

        depsgraph = bpy.context.evaluated_depsgraph_get()
        final_matrices = [p.evaluated_get(depsgraph).matrix_world.copy() for p in prop_objects]
    finally:
        for obj in added_rb:
            if obj.rigid_body is not None:
                bpy.ops.object.select_all(action="DESELECT")
                obj.select_set(True)
                bpy.context.view_layer.objects.active = obj
                bpy.ops.rigidbody.object_remove()
        if created_world and scene.rigidbody_world is not None:
            bpy.ops.rigidbody.world_remove()
        scene.frame_set(prev_frame)

    settled_locs: list[tuple[float, float, float]] = []
    for p_obj, mat_w in zip(prop_objects, final_matrices, strict=True):
        p_obj.matrix_world = mat_w
        if p_obj in recentered_offsets:
            delta = recentered_offsets[p_obj]
            for v in p_obj.data.vertices:
                v.co += delta
            p_obj.data.update()
            p_obj.location = p_obj.location - (mat_w.to_3x3() @ delta)
        loc = p_obj.location
        settled_locs.append((float(loc.x), float(loc.y), float(loc.z)))
    for g_obj in ground_objects:
        if g_obj in recentered_offsets:
            delta = recentered_offsets[g_obj]
            for v in g_obj.data.vertices:
                v.co += delta
            g_obj.data.update()
            g_obj.location = g_obj.location - (g_obj.matrix_world.to_3x3() @ delta)
    bpy.context.view_layer.update()
    return settled_locs
