"""Standalone Blender build script for `wooden_planter_shrub` (木花箱与灌木绿植).

Conventions:
- Units: real-world meters.
- Origin: bottom-center of bounding box at (0, 0, 0).
- Forward direction: -Y.
"""

from __future__ import annotations

import math
from pathlib import Path

ASSET_ID = "wooden_planter_shrub"
DIMENSIONS_M = (0.72, 0.45, 0.85)  # (width_x, depth_y, height_z)


def _add_box(
    name: str,
    size_xyz: tuple[float, float, float],
    loc_xyz: tuple[float, float, float],
    *,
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
    bpy.context.scene.collection.objects.link(obj)
    if parent is not None:
        obj.parent = parent
    return obj


def build_asset() -> object:
    """Build `wooden_planter_shrub` in Blender and return its root Empty object."""
    import bmesh
    import bpy

    wx, dy, _ = DIMENSIONS_M
    box_h = 0.36

    root = bpy.data.objects.new(ASSET_ID, None)
    root.empty_display_type = "PLAIN_AXES"
    bpy.context.scene.collection.objects.link(root)

    # 1. Beveled wooden planter box body + top rim trim + corner posts
    _add_box(
        "Planter_WoodBody", (wx * 0.92, dy * 0.90, box_h), (0.0, 0.0, box_h * 0.5), parent=root
    )
    _add_box("Planter_WoodRim", (wx, dy, 0.048), (0.0, 0.0, box_h), bevel=0.01, parent=root)
    for ix, sx in enumerate((-1.0, 1.0)):
        for iy, sy in enumerate((-1.0, 1.0)):
            _add_box(
                f"Planter_WoodPost_{ix}_{iy}",
                (0.055, 0.055, box_h + 0.02),
                (sx * (wx * 0.45), sy * (dy * 0.43), box_h * 0.5 + 0.01),
                bevel=0.007,
                parent=root,
            )

    # 2. Organic stylized layered foliage canopy clusters
    foliage_mesh = bpy.data.meshes.new("Planter_ShrubFoliage_mesh")
    bm = bmesh.new()
    clusters = [
        (0.0, 0.0, 0.54, 0.24),
        (-0.20, -0.04, 0.50, 0.18),
        (0.21, 0.03, 0.51, 0.19),
        (-0.08, 0.09, 0.63, 0.17),
        (0.10, -0.08, 0.62, 0.16),
        (0.0, 0.02, 0.72, 0.14),
    ]
    for cx, cy, cz, rad in clusters:
        ret = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=rad)
        for v in ret["verts"]:
            # Organic painterly lumpiness
            bump = 1.0 + 0.10 * math.sin(v.co.x * 16.0 + cx * 9.0) * math.cos(v.co.y * 16.0)
            v.co.x = v.co.x * bump * 1.08 + cx
            v.co.y = v.co.y * bump * 0.92 + cy
            v.co.z = v.co.z * bump * 0.88 + cz
    bm.to_mesh(foliage_mesh)
    bm.free()
    foliage_obj = bpy.data.objects.new("Planter_ShrubFoliage", foliage_mesh)
    bpy.context.scene.collection.objects.link(foliage_obj)
    foliage_obj.parent = root

    # 3. Tiny warm stylized blossom accents on top of shrub
    blossom_mesh = bpy.data.meshes.new("Planter_Blossoms_mesh")
    bm = bmesh.new()
    buds = [
        (-0.18, -0.14, 0.58),
        (0.16, -0.13, 0.60),
        (0.02, -0.16, 0.68),
        (-0.07, 0.06, 0.78),
        (0.19, 0.08, 0.62),
        (-0.22, 0.05, 0.56),
    ]
    for bx, by, bz in buds:
        ret = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=0.032)
        for v in ret["verts"]:
            v.co.x += bx
            v.co.y += by
            v.co.z += bz
    bm.to_mesh(blossom_mesh)
    bm.free()
    blossom_obj = bpy.data.objects.new("Planter_Blossoms", blossom_mesh)
    bpy.context.scene.collection.objects.link(blossom_obj)
    blossom_obj.parent = root

    return root


def main() -> None:
    """Build `wooden_planter_shrub` and save standalone `asset.blend` next to this script."""
    import bpy

    bpy.ops.wm.read_factory_settings(use_empty=True)
    build_asset()
    out_blend = Path(__file__).resolve().parent / "asset.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(out_blend))


if __name__ == "__main__":
    main()
