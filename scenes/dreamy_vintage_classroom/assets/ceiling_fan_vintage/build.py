"""Standalone Blender build script for `ceiling_fan_vintage` (老式薄荷绿吊扇).

Conventions:
- Units: real-world meters.
- Origin: bottom-center of fan envelope at (0, 0, 0); mounts upward to ceiling at z = 0.56.
"""

from __future__ import annotations

import math
from pathlib import Path

ASSET_ID = "ceiling_fan_vintage"
DIMENSIONS_M = (1.32, 1.32, 0.56)


def _add_cylinder(
    name: str,
    r1: float,
    r2: float,
    depth: float,
    loc_xyz: tuple[float, float, float],
    *,
    segments: int = 24,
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
        radius1=r1,
        radius2=r2,
        depth=depth,
    )
    bm.to_mesh(mesh)
    bm.free()
    for poly in mesh.polygons:
        poly.use_smooth = True

    obj = bpy.data.objects.new(name, mesh)
    obj.location = loc_xyz
    bpy.context.scene.collection.objects.link(obj)
    if parent is not None:
        obj.parent = parent
    return obj


def build_asset() -> object:
    """Build `ceiling_fan_vintage` in Blender and return its root Empty object."""
    import bmesh
    import bpy

    _, _, hz = DIMENSIONS_M
    root = bpy.data.objects.new(ASSET_ID, None)
    root.empty_display_type = "PLAIN_AXES"
    bpy.context.scene.collection.objects.link(root)

    # Ceiling canopy cup, vertical downrod, motor hub & bottom cap
    _add_cylinder("Fan_Canopy", 0.085, 0.055, 0.07, (0.0, 0.0, hz - 0.035), parent=root)
    _add_cylinder(
        "Fan_Downrod",
        0.015,
        0.015,
        hz - 0.14,
        (0.0, 0.0, hz * 0.5 + 0.04),
        segments=12,
        parent=root,
    )
    _add_cylinder("Fan_MotorHousing", 0.115, 0.125, 0.095, (0.0, 0.0, 0.11), parent=root)
    _add_cylinder("Fan_BottomCap", 0.045, 0.095, 0.04, (0.0, 0.0, 0.045), parent=root)

    # Three classic tapered metal blades spaced 120 degrees apart with slight pitch
    for i in range(3):
        angle = math.radians(i * 120.0)
        mesh = bpy.data.meshes.new(f"Fan_Blade_{i}_mesh")
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0)
        for v in bm.verts:
            # Tapered paddle extending along +X from hub
            t_x = v.co.x + 0.5  # 0 at root, 1 at tip
            v.co.x = 0.11 + t_x * 0.54
            v.co.y *= 0.075 + 0.065 * t_x
            v.co.z *= 0.008
        bmesh.ops.bevel(
            bm, geom=list(bm.edges), offset=0.003, segments=2, affect="EDGES", clamp_overlap=True
        )
        bm.to_mesh(mesh)
        bm.free()

        blade = bpy.data.objects.new(f"Fan_Blade_{i}", mesh)
        blade.location = (0.0, 0.0, 0.105)
        blade.rotation_euler = (math.radians(8.0), 0.0, angle)
        bpy.context.scene.collection.objects.link(blade)
        blade.parent = root

    return root


def main() -> None:
    """Build `ceiling_fan_vintage` and save standalone `asset.blend`."""
    import bpy

    bpy.ops.wm.read_factory_settings(use_empty=True)
    build_asset()
    out_blend = Path(__file__).resolve().parent / "asset.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(out_blend))


if __name__ == "__main__":
    main()
