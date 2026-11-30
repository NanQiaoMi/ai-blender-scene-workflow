"""Standalone Blender build script for `cobble_base` (青苔石板街角底座).

Conventions:
- Units: real-world meters.
- Origin: bottom-center of bounding box at (0, 0, 0).
- Forward direction: -Y.
"""

from __future__ import annotations

from pathlib import Path

ASSET_ID = "cobble_base"
DIMENSIONS_M = (5.2, 4.4, 0.18)  # (width_x, depth_y, height_z)


def _create_beveled_box(
    name: str,
    size_xyz: tuple[float, float, float],
    center_xyz: tuple[float, float, float],
    bevel_width: float = 0.02,
    segments: int = 2,
) -> object:
    import bmesh
    import bpy

    mesh = bpy.data.meshes.new(f"{name}_mesh")
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x = v.co.x * size_xyz[0] + center_xyz[0]
        v.co.y = v.co.y * size_xyz[1] + center_xyz[1]
        v.co.z = v.co.z * size_xyz[2] + center_xyz[2]
    bmesh.ops.bevel(
        bm,
        geom=list(bm.edges),
        offset=bevel_width,
        segments=segments,
        affect="EDGES",
        clamp_overlap=True,
    )
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def build_asset() -> object:
    """Build `cobble_base` in Blender and return its root Empty object."""
    import bpy

    wx, dy, hz = DIMENSIONS_M
    root = bpy.data.objects.new(ASSET_ID, None)
    root.empty_display_type = "PLAIN_AXES"
    bpy.context.scene.collection.objects.link(root)

    # Main beveled stone foundation slab
    slab = _create_beveled_box(
        "CobbleBase_Slab",
        (wx, dy, hz * 0.78),
        (0.0, 0.0, hz * 0.39),
        bevel_width=0.035,
        segments=3,
    )
    slab.parent = root

    # Raised sidewalk terrace pad in rear-center where tea kiosk sits
    terrace = _create_beveled_box(
        "CobbleBase_Terrace",
        (wx * 0.90, dy * 0.86, hz * 0.24),
        (0.0, 0.08, hz * 0.88),
        bevel_width=0.022,
        segments=2,
    )
    terrace.parent = root

    # Front segmented stone curb stones along -Y edge
    curb_count = 7
    curb_gap = 0.015
    usable_w = wx * 0.88
    curb_w = (usable_w - curb_gap * (curb_count - 1)) / curb_count
    start_x = -usable_w * 0.5 + curb_w * 0.5
    curb_y = -dy * 0.41
    for i in range(curb_count):
        cx = start_x + i * (curb_w + curb_gap)
        curb = _create_beveled_box(
            f"CobbleBase_Curb_{i:02d}",
            (curb_w, 0.24, hz * 0.30),
            (cx, curb_y, hz * 0.85),
            bevel_width=0.018,
            segments=2,
        )
        curb.parent = root

    # Subtle side stepping stones along right edge
    for idx, y_pos in enumerate((-1.1, -0.35, 0.45)):
        step = _create_beveled_box(
            f"CobbleBase_StepStone_{idx:02d}",
            (0.46, 0.36, 0.035),
            (wx * 0.41, y_pos, hz + 0.006),
            bevel_width=0.012,
            segments=2,
        )
        step.parent = root

    return root


def main() -> None:
    """Build `cobble_base` and save standalone `asset.blend` next to this script."""
    import bpy

    bpy.ops.wm.read_factory_settings(use_empty=True)
    build_asset()
    out_blend = Path(__file__).resolve().parent / "asset.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(out_blend))


if __name__ == "__main__":
    main()
