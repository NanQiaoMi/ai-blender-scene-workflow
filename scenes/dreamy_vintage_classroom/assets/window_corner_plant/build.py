"""Standalone Blender build script for `window_corner_plant` (窗角盆栽与垂藤绿植).

Conventions:
- Units: real-world meters.
- Origin: bottom-center of terracotta pot at (0, 0, 0).
"""

from __future__ import annotations

import math
from pathlib import Path

ASSET_ID = "window_corner_plant"
DIMENSIONS_M = (0.55, 0.45, 0.52)


def build_asset() -> object:
    """Build `window_corner_plant` in Blender and return its root Empty object."""
    import bmesh
    import bpy

    root = bpy.data.objects.new(ASSET_ID, None)
    root.empty_display_type = "PLAIN_AXES"
    bpy.context.scene.collection.objects.link(root)

    # 1. Terracotta flower pot + rim
    pot_mesh = bpy.data.meshes.new("Plant_TerracottaPot_mesh")
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=20, radius1=0.085, radius2=0.118, depth=0.19)
    bm.to_mesh(pot_mesh)
    bm.free()
    for poly in pot_mesh.polygons:
        poly.use_smooth = True
    pot = bpy.data.objects.new("Plant_TerracottaPot", pot_mesh)
    pot.location = (0.0, 0.0, 0.095)
    bpy.context.scene.collection.objects.link(pot)
    pot.parent = root

    # 2. Lush trailing stylized ivy & leafy cluster canopy
    leaves_mesh = bpy.data.meshes.new("Plant_FoliageLeaves_mesh")
    bm = bmesh.new()
    clusters = [
        (0.0, 0.0, 0.25, 0.13),
        (-0.11, -0.04, 0.23, 0.10),
        (0.11, -0.03, 0.24, 0.10),
        (-0.04, 0.08, 0.30, 0.095),
        (0.06, -0.09, 0.21, 0.085),
        # Trailing ivy clusters cascading over bookshelf front edge (-Y)
        (-0.08, -0.14, 0.14, 0.065),
        (-0.06, -0.18, 0.06, 0.055),
        (0.09, -0.15, 0.12, 0.060),
    ]
    for cx, cy, cz, rad in clusters:
        ret = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=rad)
        for v in ret["verts"]:
            wobble = 1.0 + 0.12 * math.sin(v.co.x * 20.0 + cx * 12.0) * math.cos(v.co.y * 20.0)
            v.co.x = v.co.x * wobble + cx
            v.co.y = v.co.y * wobble + cy
            v.co.z = v.co.z * wobble * 0.85 + cz
    bm.to_mesh(leaves_mesh)
    bm.free()
    for poly in leaves_mesh.polygons:
        poly.use_smooth = True
    leaves = bpy.data.objects.new("Plant_FoliageLeaves", leaves_mesh)
    bpy.context.scene.collection.objects.link(leaves)
    leaves.parent = root

    return root


def main() -> None:
    """Build `window_corner_plant` and save standalone `asset.blend`."""
    import bpy

    bpy.ops.wm.read_factory_settings(use_empty=True)
    build_asset()
    out_blend = Path(__file__).resolve().parent / "asset.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(out_blend))


if __name__ == "__main__":
    main()
