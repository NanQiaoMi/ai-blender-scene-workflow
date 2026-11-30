"""Standalone Blender build script for `pendant_lamp_vintage` (复古墨绿搪瓷吊灯).

Conventions:
- Units: real-world meters.
- Origin: bottom-center of bulb/lamp envelope at (0, 0, 0); cord rises to z = 0.85.
"""

from __future__ import annotations

from pathlib import Path

ASSET_ID = "pendant_lamp_vintage"
DIMENSIONS_M = (0.38, 0.38, 0.85)


def build_asset() -> object:
    """Build `pendant_lamp_vintage` in Blender and return its root Empty object."""
    import bmesh
    import bpy

    _, _, hz = DIMENSIONS_M
    root = bpy.data.objects.new(ASSET_ID, None)
    root.empty_display_type = "PLAIN_AXES"
    bpy.context.scene.collection.objects.link(root)

    # Ceiling mount & slim cord
    cord_mesh = bpy.data.meshes.new("Lamp_Cord_mesh")
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm, cap_ends=True, segments=10, radius1=0.006, radius2=0.006, depth=hz - 0.18
    )
    bm.to_mesh(cord_mesh)
    bm.free()
    cord = bpy.data.objects.new("Lamp_Cord", cord_mesh)
    cord.location = (0.0, 0.0, 0.18 + (hz - 0.18) * 0.5)
    bpy.context.scene.collection.objects.link(cord)
    cord.parent = root

    # Vintage flared green enamel dome shade
    shade_mesh = bpy.data.meshes.new("Lamp_EnamelShade_mesh")
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=28, radius1=0.19, radius2=0.048, depth=0.145)
    bm.to_mesh(shade_mesh)
    bm.free()
    for poly in shade_mesh.polygons:
        poly.use_smooth = True
    shade = bpy.data.objects.new("Lamp_EnamelShade", shade_mesh)
    shade.location = (0.0, 0.0, 0.11)
    bpy.context.scene.collection.objects.link(shade)
    shade.parent = root

    # Warm glowing filament bulb peeking beneath shade
    bulb_mesh = bpy.data.meshes.new("Lamp_BulbGlow_mesh")
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=12, radius=0.042)
    bm.to_mesh(bulb_mesh)
    bm.free()
    for poly in bulb_mesh.polygons:
        poly.use_smooth = True
    bulb = bpy.data.objects.new("Lamp_BulbGlow", bulb_mesh)
    bulb.location = (0.0, 0.0, 0.055)
    bpy.context.scene.collection.objects.link(bulb)
    bulb.parent = root

    return root


def main() -> None:
    """Build `pendant_lamp_vintage` and save standalone `asset.blend`."""
    import bpy

    bpy.ops.wm.read_factory_settings(use_empty=True)
    build_asset()
    out_blend = Path(__file__).resolve().parent / "asset.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(out_blend))


if __name__ == "__main__":
    main()
