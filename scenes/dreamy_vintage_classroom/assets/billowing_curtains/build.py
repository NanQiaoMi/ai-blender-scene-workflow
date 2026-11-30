"""Standalone Blender build script for `billowing_curtains` (微风白纱窗帘).

Conventions:
- Units: real-world meters.
- Origin: bottom-center at (0, 0, 0).
- Three translucent window curtain panels billowing gently inward (+X) in the afternoon breeze.
"""

from __future__ import annotations

import math
from pathlib import Path

ASSET_ID = "billowing_curtains"
DIMENSIONS_M = (0.9, 6.2, 2.35)


def _create_curtain_panel(
    name: str,
    y_center: float,
    width_y: float,
    height_z: float,
    phase: float,
    parent: object,
) -> object:
    import bmesh
    import bpy

    cols = 20
    rows = 28
    mesh = bpy.data.meshes.new(f"{name}_mesh")
    bm = bmesh.new()

    verts_grid: list[list[object]] = []
    for r in range(rows + 1):
        v_frac = r / rows  # 0 at top rod, 1 at bottom hem
        row_verts: list[object] = []
        for c in range(cols + 1):
            u_frac = c / cols  # 0 to 1 across curtain width
            y = y_center + (u_frac - 0.5) * width_y
            # Subtle vertical pleats + graceful inward breeze billow (+X) increasing toward hem
            pleat_x = 0.045 * math.sin(u_frac * math.pi * 7.0 + phase)
            wind_billow_x = (0.58 * (v_frac**1.35)) * (0.75 + 0.25 * math.sin(u_frac * math.pi))
            wind_flutter = 0.06 * (v_frac**1.2) * math.sin(v_frac * 5.2 + u_frac * 4.0 + phase)
            x = pleat_x + wind_billow_x + wind_flutter

            # Slight diagonal breeze drift toward +Y (front of room) at bottom hem
            y_drift = 0.32 * (v_frac**1.4)
            z = height_z * (1.0 - v_frac) + 0.08 * (v_frac**1.5)
            row_verts.append(bm.verts.new((x, y + y_drift, z)))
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
    obj.parent = parent
    return obj


def build_asset() -> object:
    """Build `billowing_curtains` in Blender and return its root Empty object."""
    import bmesh
    import bpy

    _, dy, hz = DIMENSIONS_M
    root = bpy.data.objects.new(ASSET_ID, None)
    root.empty_display_type = "PLAIN_AXES"
    bpy.context.scene.collection.objects.link(root)

    # Slim vintage metal curtain rod along Y at top
    rod_mesh = bpy.data.meshes.new("Curtain_Rod_mesh")
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        segments=10,
        radius1=0.014,
        radius2=0.014,
        depth=dy + 0.3,
    )
    bm.to_mesh(rod_mesh)
    bm.free()
    rod_obj = bpy.data.objects.new("Curtain_Rod", rod_mesh)
    rod_obj.location = (-0.02, 0.0, hz + 0.02)
    rod_obj.rotation_euler = (math.radians(90.0), 0.0, 0.0)
    bpy.context.scene.collection.objects.link(rod_obj)
    rod_obj.parent = root

    # Three billowing sheer panels positioned near each window bay edge
    panel_specs = [
        ("Curtain_Sheer_Back", -2.35, 1.05, 0.0),
        ("Curtain_Sheer_Mid", -0.15, 1.12, 1.3),
        ("Curtain_Sheer_Front", 2.05, 0.95, 2.5),
    ]
    for name, y_pos, w_y, phase in panel_specs:
        _create_curtain_panel(name, y_pos, w_y, hz, phase, root)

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
