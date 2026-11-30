"""Standalone Blender build script for `chalkboard_and_clock` (磨损绿黑板与复古圆钟).

Conventions:
- Units: real-world meters.
- Origin: bottom-center of chalkboard assembly at (0, 0, 0).
- Forward direction: -Y.
"""

from __future__ import annotations

import math
from pathlib import Path

ASSET_ID = "chalkboard_and_clock"
DIMENSIONS_M = (3.65, 0.18, 2.15)


def _add_box(
    name: str,
    size_xyz: tuple[float, float, float],
    loc_xyz: tuple[float, float, float],
    *,
    rot_xyz: tuple[float, float, float] = (0.0, 0.0, 0.0),
    bevel: float = 0.008,
    parent: object | None = None,
) -> object:
    import bmesh
    import bpy

    mesh = bpy.data.meshes.new(f"{name}_mesh")
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= size_xyz[0]
        v.co.y *= size_xyz[1]
        v.co.z *= size_xyz[2]
    if bevel > 0.0:
        bmesh.ops.bevel(
            bm,
            geom=list(bm.edges),
            offset=bevel,
            segments=2,
            affect="EDGES",
            clamp_overlap=True,
        )
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    obj.location = loc_xyz
    obj.rotation_euler = rot_xyz
    bpy.context.scene.collection.objects.link(obj)
    if parent is not None:
        obj.parent = parent
    return obj


def _add_cylinder(
    name: str,
    radius: float,
    depth: float,
    loc_xyz: tuple[float, float, float],
    *,
    segments: int = 32,
    rot_xyz: tuple[float, float, float] = (0.0, 0.0, 0.0),
    parent: object | None = None,
) -> object:
    import bmesh
    import bpy

    mesh = bpy.data.meshes.new(f"{name}_mesh")
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        segments=segments,
        radius1=radius,
        radius2=radius,
        depth=depth,
    )
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    obj.location = loc_xyz
    obj.rotation_euler = rot_xyz
    bpy.context.scene.collection.objects.link(obj)
    if parent is not None:
        obj.parent = parent
    return obj


def build_asset() -> object:
    """Build `chalkboard_and_clock` in Blender and return its root Empty object."""
    import bpy

    board_w = 3.55
    board_h = 1.24
    frame_w = 0.075

    root = bpy.data.objects.new(ASSET_ID, None)
    root.empty_display_type = "PLAIN_AXES"
    bpy.context.scene.collection.objects.link(root)

    # 1. Flat chalkboard slate surface (receives planar front UV chalkboard texture)
    _add_box(
        "Chalkboard_Surface",
        (board_w - frame_w * 1.4, 0.03, board_h - frame_w * 1.4),
        (0.0, 0.0, board_h * 0.5 + 0.05),
        bevel=0.0,
        parent=root,
    )

    # 2. Oak outer frame moldings + full-width chalk ledge tray
    _add_box(
        "Chalkboard_FrameTop", (board_w, 0.07, frame_w), (0.0, -0.01, board_h + 0.05), parent=root
    )
    _add_box(
        "Chalkboard_FrameBot", (board_w + 0.08, 0.14, frame_w), (0.0, -0.04, 0.05), parent=root
    )
    for side, sx in (("L", -1.0), ("R", 1.0)):
        _add_box(
            f"Chalkboard_FrameSide_{side}",
            (frame_w, 0.07, board_h),
            (sx * (board_w * 0.5 - frame_w * 0.5), -0.01, board_h * 0.5 + 0.05),
            parent=root,
        )

    # 3. Chalk tray props: felt eraser + 3 white chalk sticks
    _add_box(
        "Chalkboard_Eraser", (0.14, 0.05, 0.042), (-0.75, -0.075, 0.108), bevel=0.006, parent=root
    )
    _add_box(
        "Chalkboard_Eraser_R", (0.14, 0.05, 0.042), (1.15, -0.075, 0.108), bevel=0.006, parent=root
    )
    for idx, cx in enumerate((-0.45, -0.32, 0.18)):
        _add_cylinder(
            f"Chalkboard_Chalk_{idx}",
            0.007,
            0.075,
            (cx, -0.078, 0.095),
            segments=8,
            rot_xyz=(0.0, math.radians(90.0), math.radians(idx * 8.0)),
            parent=root,
        )

    # 4. Round vintage wooden wall clock mounted centered above the chalkboard
    clock_z = board_h + 0.46
    clock_r = 0.27
    _add_cylinder(
        "Clock_WoodRim",
        clock_r,
        0.075,
        (0.0, -0.02, clock_z),
        segments=36,
        rot_xyz=(math.radians(90.0), 0.0, 0.0),
        parent=root,
    )
    # Build flat front-facing dial disc in local XZ plane so planar front UV maps cleanly!
    import bmesh

    dial_mesh = bpy.data.meshes.new("Clock_DialFace_mesh")
    bm = bmesh.new()
    dial_r = clock_r - 0.032
    ring_verts = [
        bm.verts.new(
            (
                dial_r * math.cos(2.0 * math.pi * i / 36.0),
                0.0,
                dial_r * math.sin(2.0 * math.pi * i / 36.0),
            )
        )
        for i in range(36)
    ]
    bm.faces.new(ring_verts)
    bm.to_mesh(dial_mesh)
    bm.free()
    dial_obj = bpy.data.objects.new("Clock_DialFace", dial_mesh)
    dial_obj.location = (0.0, -0.058, clock_z)
    bpy.context.scene.collection.objects.link(dial_obj)
    dial_obj.parent = root
    # 3D clock hands pointing to nostalgic 4:20 PM
    _add_box(
        "Clock_HandHour",
        (0.016, 0.008, 0.13),
        (0.045, -0.068, clock_z - 0.032),
        rot_xyz=(0.0, math.radians(-125.0), 0.0),
        bevel=0.002,
        parent=root,
    )
    _add_box(
        "Clock_HandMinute",
        (0.011, 0.008, 0.185),
        (-0.048, -0.072, clock_z + 0.038),
        rot_xyz=(0.0, math.radians(52.0), 0.0),
        bevel=0.002,
        parent=root,
    )
    _add_cylinder(
        "Clock_CenterPin",
        0.014,
        0.02,
        (0.0, -0.072, clock_z),
        segments=12,
        rot_xyz=(math.radians(90.0), 0.0, 0.0),
        parent=root,
    )

    return root


def main() -> None:
    """Build `chalkboard_and_clock` and save standalone `asset.blend`."""
    import bpy

    bpy.ops.wm.read_factory_settings(use_empty=True)
    build_asset()
    out_blend = Path(__file__).resolve().parent / "asset.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(out_blend))


if __name__ == "__main__":
    main()
