"""Standalone Blender build script for `env_county_smokestack_boiler_window_unit`.

山区小县城标志地标：红砖厂房大烟囱与锅炉房 · 锅炉房钢窗

Conventions:
- Units: real-world meters.
- Origin: bottom-center of bounding box at (0, 0, 0).
- Forward direction: -Y.
- Headless-safe `bmesh` construction with UV layer and `SLOT_*` placeholder material.
"""

from __future__ import annotations

from pathlib import Path

ASSET_ID = "env_county_smokestack_boiler_window_unit"
# (width_x, depth_y, height_z)
DIMENSIONS_M = (2.05, 0.16, 2.4)
PRIMARY_SLOT = "SLOT_METAL_IRON"


def build_asset() -> object:
    """Build the asset with headless-safe `bmesh` and return its root object."""
    import bmesh
    import bpy

    wx, dy, hz = DIMENSIONS_M
    mesh = bpy.data.meshes.new(f"{ASSET_ID}_mesh")
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for vert in bm.verts:
        vert.co.x *= wx
        vert.co.y *= dy
        vert.co.z = (vert.co.z + 0.5) * hz

    bm.normal_update()
    uv_layer = bm.loops.layers.uv.verify()
    # Enforce canonical 1 UV = 1m metric mapping (material Mapping controls tile_size_m).
    for face in bm.faces:
        normal = face.normal
        for loop in face.loops:
            co = loop.vert.co
            if abs(normal.z) >= max(abs(normal.x), abs(normal.y)):
                u, v = co.x, co.y
            elif abs(normal.x) >= abs(normal.y):
                u, v = co.y, co.z
            else:
                u, v = co.x, co.z
            loop[uv_layer].uv = (u, v)

    bm.to_mesh(mesh)
    bm.free()
    mesh.update()

    slot_mat = bpy.data.materials.get(PRIMARY_SLOT) or bpy.data.materials.new(name=PRIMARY_SLOT)
    mesh.materials.append(slot_mat)

    obj = bpy.data.objects.new(ASSET_ID, mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def build() -> object:
    """Entry point used by assembly and `blender_detail_audit.py`."""
    return build_asset()


def main() -> None:
    """Build the asset and save standalone `asset.blend` next to this script."""
    import bpy

    bpy.ops.wm.read_factory_settings(use_empty=True)
    build_asset()
    out_blend = Path(__file__).resolve().parent / "asset.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(out_blend), copy=True)


if __name__ == "__main__":
    main()
