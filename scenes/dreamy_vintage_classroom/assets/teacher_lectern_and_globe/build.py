"""Standalone Blender build script for `teacher_lectern_and_globe` (木质讲台与复古地球仪).

Conventions:
- Units: real-world meters.
- Origin: bottom-center of podium at (0, 0, 0).
- Forward direction: -Y.
"""

from __future__ import annotations

import math
from pathlib import Path

ASSET_ID = "teacher_lectern_and_globe"
DIMENSIONS_M = (1.18, 0.66, 1.52)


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


def build_asset() -> object:
    """Build `teacher_lectern_and_globe` in Blender and return its root Empty object."""
    import bmesh
    import bpy

    wx, dy, _ = DIMENSIONS_M
    desk_h = 1.02

    root = bpy.data.objects.new(ASSET_ID, None)
    root.empty_display_type = "PLAIN_AXES"
    bpy.context.scene.collection.objects.link(root)

    # 1. Paneled vintage wooden teacher podium
    _add_box("Lectern_BasePlinth", (wx, dy, 0.08), (0.0, 0.0, 0.04), bevel=0.01, parent=root)
    _add_box(
        "Lectern_Body",
        (wx * 0.90, dy * 0.86, desk_h - 0.14),
        (0.0, 0.0, 0.08 + (desk_h - 0.14) * 0.5),
        bevel=0.008,
        parent=root,
    )
    # Recessed decorative front molding stiles & rails
    front_y = -dy * 0.43 - 0.012
    for sx in (-0.42, 0.0, 0.42):
        _add_box(
            f"Lectern_FrontStile_{sx:+.2f}",
            (0.075, 0.03, desk_h - 0.18),
            (sx, front_y, 0.08 + (desk_h - 0.18) * 0.5),
            bevel=0.006,
            parent=root,
        )
    for sz in (0.14, desk_h - 0.12):
        _add_box(
            f"Lectern_FrontRail_{sz:.2f}",
            (wx * 0.90, 0.03, 0.07),
            (0.0, front_y, sz),
            bevel=0.006,
            parent=root,
        )

    # Overhanging podium tabletop + front modesty lip
    _add_box(
        "Lectern_Top",
        (wx + 0.06, dy + 0.06, 0.065),
        (0.0, 0.0, desk_h - 0.03),
        bevel=0.012,
        parent=root,
    )
    _add_box(
        "Lectern_FrontLip",
        (wx + 0.04, 0.035, 0.055),
        (0.0, -dy * 0.5 - 0.015, desk_h + 0.02),
        parent=root,
    )

    # 2. Vintage terrestrial globe on turned wooden base & curved brass meridian arc
    gx, gy = 0.24, -0.04
    base_mesh = bpy.data.meshes.new("Globe_Base_mesh")
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=24, radius1=0.115, radius2=0.07, depth=0.045)
    bm.to_mesh(base_mesh)
    bm.free()
    base_obj = bpy.data.objects.new("Globe_WoodBase", base_mesh)
    base_obj.location = (gx, gy, desk_h + 0.025)
    bpy.context.scene.collection.objects.link(base_obj)
    base_obj.parent = root

    stem_mesh = bpy.data.meshes.new("Globe_Stem_mesh")
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=16, radius1=0.022, radius2=0.016, depth=0.09)
    bm.to_mesh(stem_mesh)
    bm.free()
    stem_obj = bpy.data.objects.new("Globe_BrassStem", stem_mesh)
    stem_obj.location = (gx, gy, desk_h + 0.085)
    bpy.context.scene.collection.objects.link(stem_obj)
    stem_obj.parent = root

    # Globe sphere (tilted 23.5 deg)
    globe_z = desk_h + 0.295
    sphere_mesh = bpy.data.meshes.new("Globe_Sphere_mesh")
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=28, v_segments=18, radius=0.175)
    bm.to_mesh(sphere_mesh)
    bm.free()
    for poly in sphere_mesh.polygons:
        poly.use_smooth = True
    sphere_obj = bpy.data.objects.new("Globe_Sphere", sphere_mesh)
    sphere_obj.location = (gx, gy, globe_z)
    sphere_obj.rotation_euler = (0.0, math.radians(23.5), math.radians(-20.0))
    bpy.context.scene.collection.objects.link(sphere_obj)
    sphere_obj.parent = root

    # Brass meridian arc ring around globe
    arc_mesh = bpy.data.meshes.new("Globe_BrassArc_mesh")
    bm = bmesh.new()
    arc_segs = 18
    arc_r = 0.198
    tube_r = 0.008
    rings: list[list[object]] = []
    for i in range(arc_segs + 1):
        theta = -math.pi * 0.58 + (i / arc_segs) * math.pi * 1.16
        cx = arc_r * math.cos(theta)
        cz = arc_r * math.sin(theta)
        nx, nz = math.cos(theta), math.sin(theta)
        ring: list[object] = []
        for j in range(6):
            phi = (j / 6.0) * 2.0 * math.pi
            vx = cx + tube_r * math.cos(phi) * nx
            vy = tube_r * math.sin(phi)
            vz = cz + tube_r * math.cos(phi) * nz
            ring.append(bm.verts.new((vx, vy, vz)))
        rings.append(ring)
    for i in range(arc_segs):
        for j in range(6):
            jn = (j + 1) % 6
            bm.faces.new((rings[i][j], rings[i][jn], rings[i + 1][jn], rings[i + 1][j]))
    bm.to_mesh(arc_mesh)
    bm.free()
    arc_obj = bpy.data.objects.new("Globe_BrassArc", arc_mesh)
    arc_obj.location = (gx, gy, globe_z)
    arc_obj.rotation_euler = (0.0, math.radians(23.5), math.radians(-15.0))
    bpy.context.scene.collection.objects.link(arc_obj)
    arc_obj.parent = root

    # 3. Stack of 3 weathered textbooks on left side of lectern top
    for idx, (bw, bd, bh, yaw) in enumerate(
        ((0.25, 0.18, 0.032, 4.0), (0.23, 0.17, 0.028, -5.0), (0.21, 0.16, 0.024, 8.0))
    ):
        _add_box(
            f"Lectern_Book_{idx}",
            (bw, bd, bh),
            (-0.26, -0.06, desk_h + 0.018 + idx * 0.030),
            rot_xyz=(0.0, 0.0, math.radians(yaw)),
            bevel=0.004,
            parent=root,
        )

    return root


def main() -> None:
    """Build `teacher_lectern_and_globe` and save standalone `asset.blend`."""
    import bpy

    bpy.ops.wm.read_factory_settings(use_empty=True)
    build_asset()
    out_blend = Path(__file__).resolve().parent / "asset.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(out_blend))


if __name__ == "__main__":
    main()
