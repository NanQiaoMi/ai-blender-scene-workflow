"""Standalone Blender build script for `billowing_curtains` (高精微风白纱窗帘).

Conventions:
- Units: real-world meters.
- Origin: bottom-center at (0, 0, 0).
- Three finely subdivided sheer voile panels with gathered top pleats, rings, and S-curve wind lift.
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
    billow_scale: float,
    parent: object,
) -> object:
    import bmesh
    import bpy

    cols = 48
    rows = 56
    mesh = bpy.data.meshes.new(f"{name}_mesh")
    bm = bmesh.new()

    verts_grid: list[list[object]] = []
    for r in range(rows + 1):
        v = r / rows  # 0 at top rod, 1 at bottom hem
        row_verts: list[object] = []
        for c in range(cols + 1):
            u = c / cols  # 0 to 1 across curtain width
            # Natural fabric width slightly widens & relaxes toward the billowing bottom hem
            spread = 1.0 + 0.14 * (v**1.4)
            y_base = y_center + (u - 0.5) * width_y * spread

            # Tight gathered pinch pleats near top rod relaxing into softer flowing folds below
            pleat_freq = 11.0 * math.pi
            pleat_amp = 0.042 * (1.0 - 0.35 * v) + 0.018 * math.sin(v * math.pi)
            pleat_x = pleat_amp * math.sin(u * pleat_freq + phase)
            # Secondary organic cloth ripple
            ripple_x = 0.016 * (v**0.9) * math.sin(u * 23.0 + v * 6.5 + phase * 1.7)

            # Graceful wind billow curving inward (+X) with soft S-bellied lift
            edge_lift = 0.68 + 0.32 * math.sin(u * math.pi)
            wind_x = billow_scale * (0.48 * (v**1.35) + 0.14 * math.sin(v * math.pi)) * edge_lift

            # Diagonal breeze sweep toward +Y (front of classroom) + subtle flutter at hem
            y_sweep = (0.42 * billow_scale) * (v**1.55) + 0.025 * v * math.cos(u * 15.0 + v * 5.0)

            # Subtle natural hem undulation so bottom edge never looks like a stiff ruler
            hem_lift = 0.12 * (v**1.8) * billow_scale + 0.03 * (v**2.0) * math.sin(u * 9.0 + phase)
            z = height_z * (1.0 - v) + hem_lift

            row_verts.append(bm.verts.new((pleat_x + ripple_x + wind_x, y_base + y_sweep, z)))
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
            radius1=0.022,
            radius2=0.022,
            depth=0.008,
        )
        for v in ret["verts"]:
            # Rotate ring to wrap around Y-axis rod
            nx, ny, nz = v.co.x, v.co.z, -v.co.y
            v.co.x = nx - 0.015
            v.co.y = ny + y
            v.co.z = nz + z_top
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(f"Curtain_RodRings_{y_center:+.2f}", mesh)
    bpy.context.scene.collection.objects.link(obj)
    obj.parent = parent


def build_asset() -> object:
    """Build `billowing_curtains` in Blender and return its root Empty object."""
    import bmesh
    import bpy

    _, dy, hz = DIMENSIONS_M
    root = bpy.data.objects.new(ASSET_ID, None)
    root.empty_display_type = "PLAIN_AXES"
    bpy.context.scene.collection.objects.link(root)

    # Slim vintage metal curtain rod + wall brackets along Y at top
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
    rod_obj.location = (-0.015, 0.0, hz + 0.022)
    rod_obj.rotation_euler = (math.radians(90.0), 0.0, 0.0)
    bpy.context.scene.collection.objects.link(rod_obj)
    rod_obj.parent = root

    # Three billowing sheer panels positioned near each window bay with varied wind lift
    panel_specs = [
        ("Curtain_Sheer_Back", -2.35, 1.05, 0.0, 1.05),
        ("Curtain_Sheer_Mid", -0.15, 1.15, 1.4, 1.18),
        ("Curtain_Sheer_Front", 2.05, 0.96, 2.7, 0.88),
    ]
    for name, y_pos, w_y, phase, billow in panel_specs:
        _create_curtain_panel(name, y_pos, w_y, hz, phase, billow, root)
        _add_curtain_rings(y_pos, w_y, hz + 0.015, 8, root)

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
