"""Standalone Blender build script for `vintage_bookshelf` (窗角老木书架与挂画).

Conventions:
- Units: real-world meters.
- Origin: bottom-center of bookshelf at (0, 0, 0).
- Forward direction: -Y.
"""

from __future__ import annotations

import random
from pathlib import Path

ASSET_ID = "vintage_bookshelf"
DIMENSIONS_M = (0.96, 0.36, 2.48)


def _add_box(
    name: str,
    size_xyz: tuple[float, float, float],
    loc_xyz: tuple[float, float, float],
    *,
    rot_xyz: tuple[float, float, float] = (0.0, 0.0, 0.0),
    bevel: float = 0.005,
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
    """Build `vintage_bookshelf` with books and framed wall poster above."""
    import bpy

    wx, dy, _ = DIMENSIONS_M
    shelf_h = 1.72
    t = 0.032

    root = bpy.data.objects.new(ASSET_ID, None)
    root.empty_display_type = "PLAIN_AXES"
    bpy.context.scene.collection.objects.link(root)

    # 1. Tall 4-tier wooden bookshelf cabinet
    _add_box(
        "Bookshelf_Back",
        (wx, 0.018, shelf_h),
        (0.0, dy * 0.5 - 0.01, shelf_h * 0.5),
        bevel=0.0,
        parent=root,
    )
    for side, sx in (("L", -1.0), ("R", 1.0)):
        _add_box(
            f"Bookshelf_Side_{side}",
            (t, dy, shelf_h),
            (sx * (wx * 0.5 - t * 0.5), 0.0, shelf_h * 0.5),
            parent=root,
        )

    shelf_zs = (0.06, 0.46, 0.86, 1.28, shelf_h - t * 0.5)
    for idx, sz in enumerate(shelf_zs):
        _add_box(f"Bookshelf_Board_{idx}", (wx + 0.02, dy + 0.01, t), (0.0, 0.0, sz), parent=root)

    # 2. Packed rows of varied colorful vintage textbooks
    rng = random.Random(1989)
    for s_idx, sz in enumerate(shelf_zs[:-1]):
        cursor_x = -wx * 0.5 + t + 0.035
        b_idx = 0
        while cursor_x < wx * 0.5 - t - 0.05:
            bw = rng.uniform(0.026, 0.048)
            bh = rng.uniform(0.21, 0.30)
            bd = rng.uniform(0.18, 0.25)
            tilt = rng.uniform(-0.04, 0.04)
            color_tag = (s_idx * 7 + b_idx) % 4
            _add_box(
                f"Bookshelf_BookC{color_tag}_{s_idx}_{b_idx}",
                (bw, bd, bh),
                (cursor_x + bw * 0.5, 0.01 + rng.uniform(-0.02, 0.02), sz + t * 0.5 + bh * 0.5),
                rot_xyz=(0.0, tilt, 0.0),
                bevel=0.002,
                parent=root,
            )
            cursor_x += bw + 0.004
            b_idx += 1

    # 3. Framed nostalgic mountain wall poster mounted above the bookshelf
    poster_z = shelf_h + 0.44
    _add_box("Bookshelf_PosterFrame", (0.56, 0.035, 0.68), (0.0, dy * 0.48, poster_z), parent=root)
    _add_box(
        "Bookshelf_PosterCanvas",
        (0.49, 0.012, 0.61),
        (0.0, dy * 0.48 - 0.02, poster_z),
        bevel=0.0,
        parent=root,
    )

    return root


def main() -> None:
    """Build `vintage_bookshelf` and save standalone `asset.blend`."""
    import bpy

    bpy.ops.wm.read_factory_settings(use_empty=True)
    build_asset()
    out_blend = Path(__file__).resolve().parent / "asset.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(out_blend))


if __name__ == "__main__":
    main()
