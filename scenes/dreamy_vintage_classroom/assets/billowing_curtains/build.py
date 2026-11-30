"""Standalone Blender build script for `billowing_curtains` (物理布料模拟专用窗帘网格).

Conventions:
- Units: real-world meters.
- Origin: bottom-center at (0, 0, 0).
- Builds high-density gathered sheer panels with a `Curtain_Pin` top vertex group
  ready for real Blender Cloth + Wind + Turbulence simulation in `assemble.py`.
"""

from __future__ import annotations

import math
from pathlib import Path

ASSET_ID = "billowing_curtains"
DIMENSIONS_M = (0.9, 6.2, 2.35)


def _create_cloth_ready_curtain_panel(
    name: str,
    y_center: float,
    width_y: float,
    height_z: float,
    phase: float,
    parent: object,
) -> object:
    import bmesh
    import bpy

    cols = 40
    rows = 52
    mesh = bpy.data.meshes.new(f"{name}_mesh")
    bm = bmesh.new()

    verts_grid: list[list[object]] = []
    pin_indices: list[int] = []
    idx = 0
    for r in range(rows + 1):
        v = r / rows  # 0 at top rod, 1 at bottom hem
        row_verts: list[object] = []
        for c in range(cols + 1):
            u = c / cols
            y = y_center + (u - 0.5) * width_y
            # Subtle initial gathered top pleats so Cloth simulation drapes into rich natural folds
            pleat_x = 0.036 * (1.0 - 0.5 * v) * math.sin(u * math.pi * 10.0 + phase)
            # Slight initial +X nudge so wind catches the sheet cleanly without self-folding
            x = pleat_x + 0.04 * (v**1.2)
            z = height_z * (1.0 - v)
            row_verts.append(bm.verts.new((x, y, z)))
            if r == 0:
                pin_indices.append(idx)
            idx += 1
        verts_grid.append(row_verts)

    for r in range(rows):
        for c in range(cols):
            bm.faces.new(
                (
                    verts_grid[r][c],
                    verts_grid[r][c + 1],
                    verts_grid[r + 1][c + 1],
                    verts_grid[r + 1][c],
                )
            )

    bm.to_mesh(mesh)
    bm.free()
    for poly in mesh.polygons:
        poly.use_smooth = True

    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    vg = obj.vertex_groups.new(name="Curtain_Pin")
    vg.add(pin_indices, 1.0, "REPLACE")
    obj.parent = parent
    return obj


def _add_curtain_rings(
    y_center: float,
    width_y: float,
    z_top: float,
    count: int,
    parent: object,
) -> None:
    import bmesh
    import bpy

    mesh = bpy.data.meshes.new(f"Curtain_Rings_{y_center:+.2f}_mesh")
    bm = bmesh.new()
    for i in range(count):
        frac = i / max(1, count - 1)
        y = y_center + (frac - 0.5) * width_y
        ret = bmesh.ops.create_cone(
            bm,
            cap_ends=False,
            segments=12,
            radius1=0.020,
            radius2=0.020,
            depth=0.007,
        )
        for v in ret["verts"]:
            nx, ny, nz = v.co.x, v.co.z, -v.co.y
            v.co.x = nx - 0.012
            v.co.y = ny + y
            v.co.z = nz + z_top
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(f"Curtain_RodRings_{y_center:+.2f}", mesh)
    bpy.context.scene.collection.objects.link(obj)
    obj.parent = parent


def build_asset() -> object:
    """Build cloth-simulation-ready `billowing_curtains` in Blender."""
    import bmesh
    import bpy

    _, dy, hz = DIMENSIONS_M
    root = bpy.data.objects.new(ASSET_ID, None)
    root.empty_display_type = "PLAIN_AXES"
    bpy.context.scene.collection.objects.link(root)

    rod_mesh = bpy.data.meshes.new("Curtain_Rod_mesh")
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        segments=14,
        radius1=0.013,
        radius2=0.013,
        depth=dy + 0.35,
    )
    bm.to_mesh(rod_mesh)
    bm.free()
    for poly in rod_mesh.polygons:
        poly.use_smooth = True
    rod_obj = bpy.data.objects.new("Curtain_Rod", rod_mesh)
    rod_obj.location = (-0.012, 0.0, hz + 0.020)
    rod_obj.rotation_euler = (math.radians(90.0), 0.0, 0.0)
    bpy.context.scene.collection.objects.link(rod_obj)
    rod_obj.parent = root

    # Three full-height sheer panels placed at the window mullions so 2-3 panels enter camera view
    panel_specs = [
        ("Curtain_Sheer_Back", -2.25, 1.15, 0.0),
        ("Curtain_Sheer_Mid", -0.10, 1.22, 1.4),
        ("Curtain_Sheer_Front", 2.05, 1.05, 2.7),
    ]
    for name, y_pos, w_y, phase in panel_specs:
        _create_cloth_ready_curtain_panel(name, y_pos, w_y, hz, phase, root)
        _add_curtain_rings(y_pos, w_y, hz + 0.015, 9, root)

    return root


def main() -> None:
    """Build `billowing_curtains` and save standalone `asset.blend`."""
    import bpy

    bpy.ops.wm.read_factory_settings(use_empty=True)
    build_asset()
    out_blend = Path(__file__).resolve().parent / "asset.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(out_blend))


if __name__ == "__main__":
    main()
