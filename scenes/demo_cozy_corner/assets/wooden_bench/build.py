"""Standalone Blender build script for `wooden_bench` (曲木休憩长椅).

Conventions:
- Units: real-world meters.
- Origin: bottom-center of bounding box at (0, 0, 0).
- Forward direction: -Y.
"""

from __future__ import annotations

import math
from pathlib import Path

ASSET_ID = "wooden_bench"
DIMENSIONS_M = (1.35, 0.52, 0.82)  # (width_x, depth_y, height_z)


def _add_beveled_part(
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
    """Build `wooden_bench` in Blender and return its root Empty object."""
    import bpy

    wx, dy, hz = DIMENSIONS_M
    seat_h = 0.44
    leg_x = wx * 0.42

    root = bpy.data.objects.new(ASSET_ID, None)
    root.empty_display_type = "PLAIN_AXES"
    bpy.context.scene.collection.objects.link(root)

    # Splayed front & back timber legs + side rails
    for side, sx in (("L", -1.0), ("R", 1.0)):
        _add_beveled_part(
            f"Bench_LegFront_{side}",
            (0.065, 0.065, seat_h),
            (sx * leg_x, -dy * 0.34, seat_h * 0.5),
            rot_xyz=(math.radians(-6.0), 0.0, 0.0),
            parent=root,
        )
        _add_beveled_part(
            f"Bench_LegBack_{side}",
            (0.065, 0.065, hz * 0.96),
            (sx * leg_x, dy * 0.34, hz * 0.48),
            rot_xyz=(math.radians(10.0), 0.0, 0.0),
            parent=root,
        )
        _add_beveled_part(
            f"Bench_SideRail_{side}",
            (0.055, dy * 0.72, 0.06),
            (sx * leg_x, 0.0, seat_h - 0.06),
            parent=root,
        )
        # Subtle curved armrest
        _add_beveled_part(
            f"Bench_Armrest_{side}",
            (0.065, dy * 0.68, 0.045),
            (sx * (leg_x + 0.01), 0.02, seat_h + 0.18),
            parent=root,
        )

    # Lower horizontal stretcher bar
    _add_beveled_part(
        "Bench_Stretcher",
        (wx * 0.84, 0.05, 0.05),
        (0.0, 0.0, 0.16),
        parent=root,
    )

    # Contoured seat slats (4 planks with slight ergonomic angle)
    for i in range(4):
        frac = i / 3.0
        sy = -dy * 0.36 + frac * (dy * 0.64)
        sz = seat_h + (0.012 if i in (0, 3) else 0.0)
        _add_beveled_part(
            f"Bench_SeatSlat_{i}",
            (wx, 0.095, 0.032),
            (0.0, sy, sz),
            rot_xyz=(math.radians(-3.0 + i * 2.0), 0.0, 0.0),
            bevel=0.007,
            parent=root,
        )

    # Slatted backrest (3 gently reclined planks)
    for i in range(3):
        sz = seat_h + 0.16 + i * 0.105
        sy = dy * 0.31 + i * 0.025
        _add_beveled_part(
            f"Bench_BackSlat_{i}",
            (wx * 0.98, 0.032, 0.082),
            (0.0, sy, sz),
            rot_xyz=(math.radians(11.0), 0.0, 0.0),
            bevel=0.007,
            parent=root,
        )

    return root


def main() -> None:
    """Build `wooden_bench` and save standalone `asset.blend` next to this script."""
    import bpy

    bpy.ops.wm.read_factory_settings(use_empty=True)
    build_asset()
    out_blend = Path(__file__).resolve().parent / "asset.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(out_blend))


if __name__ == "__main__":
    main()
