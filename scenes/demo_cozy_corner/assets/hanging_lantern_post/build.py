"""Standalone Blender build script for `hanging_lantern_post` (暖光纸灯笼立柱).

Conventions:
- Units: real-world meters.
- Origin: bottom-center of bounding box at (0, 0, 0).
- Forward direction: -Y.
"""

from __future__ import annotations

import math
from pathlib import Path

ASSET_ID = "hanging_lantern_post"
DIMENSIONS_M = (0.55, 0.55, 2.35)  # (width_x, depth_y, height_z)


def _add_cylinder(
    name: str,
    radius1: float,
    radius2: float,
    depth: float,
    loc_xyz: tuple[float, float, float],
    *,
    segments: int = 12,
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
        cap_tris=False,
        segments=segments,
        radius1=radius1,
        radius2=radius2,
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
    """Build `hanging_lantern_post` in Blender and return its root Empty object."""
    import bmesh
    import bpy

    _, _, hz = DIMENSIONS_M
    root = bpy.data.objects.new(ASSET_ID, None)
    root.empty_display_type = "PLAIN_AXES"
    bpy.context.scene.collection.objects.link(root)

    # 1. Octagonal stone plinth base
    _add_cylinder(
        "LanternPost_StoneBase", 0.16, 0.12, 0.24, (0.0, 0.0, 0.12), segments=8, parent=root
    )

    # 2. Tapered cedar timber vertical post
    _add_cylinder(
        "LanternPost_TimberPole",
        0.068,
        0.048,
        hz - 0.24,
        (0.0, 0.0, 0.24 + (hz - 0.24) * 0.5),
        segments=8,
        parent=root,
    )

    # 3. Decorative iron collar bands
    for idx, z_pos in enumerate((0.26, 1.72, hz - 0.10)):
        _add_cylinder(
            f"LanternPost_Collar_{idx}",
            0.072,
            0.072,
            0.045,
            (0.0, 0.0, z_pos),
            segments=12,
            parent=root,
        )

    # 4. Finial cap at top of post
    _add_cylinder(
        "LanternPost_Finial", 0.075, 0.012, 0.11, (0.0, 0.0, hz + 0.03), segments=8, parent=root
    )

    # 5. Horizontal cantilever iron arm + diagonal support brace extending toward -Y
    arm_y = -0.18
    arm_z = hz - 0.18
    _add_cylinder(
        "LanternPost_Arm",
        0.018,
        0.015,
        0.38,
        (0.0, arm_y, arm_z),
        segments=10,
        rot_xyz=(math.radians(90.0), 0.0, 0.0),
        parent=root,
    )
    _add_cylinder(
        "LanternPost_Brace",
        0.014,
        0.014,
        0.34,
        (0.0, -0.11, arm_z - 0.13),
        segments=10,
        rot_xyz=(math.radians(48.0), 0.0, 0.0),
        parent=root,
    )

    # 6. Ribbed paper lantern body (named with `LanternGlow` so assembler applies warm emission)
    lantern_y = -0.34
    lantern_z = arm_z - 0.24
    _add_cylinder(
        "LanternPost_Hook",
        0.008,
        0.008,
        0.11,
        (0.0, lantern_y, arm_z - 0.055),
        segments=8,
        parent=root,
    )

    lantern_mesh = bpy.data.meshes.new("LanternPost_LanternGlow_mesh")
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=12, radius=0.145)
    for v in bm.verts:
        v.co.z *= 1.28
        # Gentle horizontal paper-rib undulation
        rib = 1.0 + 0.045 * math.sin(v.co.z * 38.0)
        v.co.x *= rib
        v.co.y *= rib
    bm.to_mesh(lantern_mesh)
    bm.free()
    lantern_obj = bpy.data.objects.new("LanternPost_LanternGlow", lantern_mesh)
    lantern_obj.location = (0.0, lantern_y, lantern_z)
    bpy.context.scene.collection.objects.link(lantern_obj)
    lantern_obj.parent = root

    # Top & bottom wooden lantern caps + hanging tassel
    _add_cylinder(
        "LanternPost_CapTop",
        0.085,
        0.075,
        0.032,
        (0.0, lantern_y, lantern_z + 0.18),
        segments=12,
        parent=root,
    )
    _add_cylinder(
        "LanternPost_CapBottom",
        0.075,
        0.085,
        0.032,
        (0.0, lantern_y, lantern_z - 0.18),
        segments=12,
        parent=root,
    )
    _add_cylinder(
        "LanternPost_Tassel",
        0.012,
        0.022,
        0.10,
        (0.0, lantern_y, lantern_z - 0.24),
        segments=8,
        parent=root,
    )

    return root


def main() -> None:
    """Build `hanging_lantern_post` and save standalone `asset.blend` next to this script."""
    import bpy

    bpy.ops.wm.read_factory_settings(use_empty=True)
    build_asset()
    out_blend = Path(__file__).resolve().parent / "asset.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(out_blend))


if __name__ == "__main__":
    main()
