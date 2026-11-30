"""Standalone Blender build script for `student_desk_chair_set` (精雕复古双人课桌椅套装).

Conventions:
- Units: real-world meters.
- Origin: bottom-center of desk+chair footprint at (0, 0, 0).
- Forward direction: +Y (facing the front chalkboard wall).
"""

from __future__ import annotations

import math
from pathlib import Path

ASSET_ID = "student_desk_chair_set"
DIMENSIONS_M = (1.12, 0.96, 0.80)


def _add_box(
    name: str,
    size_xyz: tuple[float, float, float],
    loc_xyz: tuple[float, float, float],
    *,
    rot_xyz: tuple[float, float, float] = (0.0, 0.0, 0.0),
    bevel: float = 0.006,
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


def _add_open_curved_book(
    loc_xyz: tuple[float, float, float], yaw_deg: float, parent: object
) -> None:
    """Build an open textbook with realistically arched left & right paper pages."""
    import bmesh
    import bpy

    mesh = bpy.data.meshes.new("Desk_OpenBook_Pages_mesh")
    bm = bmesh.new()
    cols = 14
    rows = 8
    half_w = 0.165
    depth_y = 0.225

    grid: list[list[object]] = []
    for r in range(rows + 1):
        v = r / rows
        y = (v - 0.5) * depth_y
        row_v: list[object] = []
        for c in range(cols + 1):
            u = (c / cols) * 2.0 - 1.0  # -1..+1 across open spread
            x = u * half_w
            # Realistic book spine dip at u=0 and arched page swell around |u|=0.45
            au = abs(u)
            z = 0.004 + 0.022 * math.sin(au * math.pi) * (1.0 - 0.15 * au)
            row_v.append(bm.verts.new((x, y, z)))
        grid.append(row_v)

    for r in range(rows):
        for c in range(cols):
            bm.faces.new((grid[r][c], grid[r][c + 1], grid[r + 1][c + 1], grid[r + 1][c]))

    # Solidify slightly for page stack thickness
    bmesh.ops.solidify(bm, geom=list(bm.faces), thickness=0.008)
    bm.to_mesh(mesh)
    bm.free()
    for poly in mesh.polygons:
        poly.use_smooth = True

    pages = bpy.data.objects.new("Desk_OpenBook_Pages", mesh)
    pages.location = loc_xyz
    pages.rotation_euler = (0.0, 0.0, math.radians(yaw_deg))
    bpy.context.scene.collection.objects.link(pages)
    pages.parent = parent

    # Dark cloth cover underneath open spread
    _add_box(
        "Desk_OpenBook_Cover",
        (half_w * 2.06, depth_y + 0.012, 0.006),
        (loc_xyz[0], loc_xyz[1], loc_xyz[2] + 0.002),
        rot_xyz=(0.0, 0.0, math.radians(yaw_deg)),
        bevel=0.002,
        parent=parent,
    )


def _add_sculpted_schoolbag(hook_xyz: tuple[float, float, float], parent: object) -> None:
    """Build a soft-beveled vintage canvas schoolbag with flap, straps & brass buckles."""
    import bmesh
    import bpy

    hx, hy, hz = hook_xyz
    # Metal side hook attached to desk leg
    _add_box("Desk_BagHook", (0.035, 0.016, 0.04), (hx - 0.01, hy, hz), bevel=0.003, parent=parent)

    # Soft sagging canvas main body
    bag_mesh = bpy.data.meshes.new("Desk_Schoolbag_Body_mesh")
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.subdivide_edges(bm, edges=list(bm.edges), cuts=3, use_grid_fill=True)
    for v in bm.verts:
        # Gently wider & fuller toward the bottom (gravity sag!)
        z_t = v.co.z + 0.5  # 0 bottom .. 1 top
        belly = 1.0 + 0.24 * (1.0 - z_t) * math.cos(v.co.y * math.pi)
        v.co.x = v.co.x * 0.095 * belly
        v.co.y = v.co.y * 0.275 * (1.0 + 0.08 * (1.0 - z_t))
        v.co.z = v.co.z * 0.30
    bm.to_mesh(bag_mesh)
    bm.free()
    for poly in bag_mesh.polygons:
        poly.use_smooth = True
    body = bpy.data.objects.new("Desk_Schoolbag_Body", bag_mesh)
    body.location = (hx + 0.048, hy, hz - 0.26)
    body.rotation_euler = (0.0, math.radians(4.0), 0.0)
    bpy.context.scene.collection.objects.link(body)
    body.parent = parent

    # Fold-over top canvas flap + 2 vertical leather buckle straps
    _add_box(
        "Desk_Schoolbag_Flap",
        (0.032, 0.27, 0.145),
        (hx + 0.095, hy, hz - 0.18),
        rot_xyz=(0.0, math.radians(6.0), 0.0),
        bevel=0.012,
        parent=parent,
    )
    for idx, sy in enumerate((-0.075, 0.075)):
        _add_box(
            f"Desk_Schoolbag_Strap_{idx}",
            (0.014, 0.024, 0.21),
            (hx + 0.112, hy + sy, hz - 0.22),
            rot_xyz=(0.0, math.radians(5.0), 0.0),
            bevel=0.004,
            parent=parent,
        )
        _add_box(
            f"Desk_Schoolbag_BuckleBrass_{idx}",
            (0.018, 0.032, 0.026),
            (hx + 0.115, hy + sy, hz - 0.255),
            bevel=0.004,
            parent=parent,
        )

    # Arched hanging handle loop over the hook
    loop_mesh = bpy.data.meshes.new("Desk_Schoolbag_Handle_mesh")
    bm = bmesh.new()
    segs = 14
    rings: list[list[object]] = []
    for i in range(segs + 1):
        t = i / segs
        ang = t * math.pi
        ly = hy + 0.075 * math.cos(ang)
        lz = hz - 0.115 + 0.12 * math.sin(ang)
        lx = hx + 0.032 - 0.018 * math.sin(ang)
        ring: list[object] = []
        for j in range(6):
            phi = (j / 6.0) * math.tau
            ring.append(
                bm.verts.new(
                    (
                        lx + 0.009 * math.cos(phi),
                        ly + 0.009 * math.sin(phi),
                        lz + 0.005 * math.sin(phi),
                    )
                )
            )
        rings.append(ring)
    for i in range(segs):
        for j in range(6):
            jn = (j + 1) % 6
            bm.faces.new((rings[i][j], rings[i][jn], rings[i + 1][jn], rings[i + 1][j]))
    bm.to_mesh(loop_mesh)
    bm.free()
    for poly in loop_mesh.polygons:
        poly.use_smooth = True
    loop = bpy.data.objects.new("Desk_Schoolbag_Handle", loop_mesh)
    bpy.context.scene.collection.objects.link(loop)
    loop.parent = parent


def build_asset(*, include_hero_props: bool = True) -> object:
    """Build `student_desk_chair_set` in Blender and return its root Empty object."""
    import bpy

    desk_w = 1.12
    desk_d = 0.50
    desk_h = 0.74
    desk_y = 0.22

    root = bpy.data.objects.new(ASSET_ID, None)
    root.empty_display_type = "PLAIN_AXES"
    bpy.context.scene.collection.objects.link(root)

    # 1. Vintage double wooden student desk
    _add_box(
        "Desk_Top", (desk_w, desk_d, 0.034), (0.0, desk_y, desk_h - 0.017), bevel=0.008, parent=root
    )
    cubby_h = 0.13
    _add_box(
        "Desk_CubbyBottom",
        (desk_w - 0.09, desk_d - 0.06, 0.022),
        (0.0, desk_y, desk_h - cubby_h - 0.03),
        parent=root,
    )
    _add_box(
        "Desk_CubbyFront",
        (desk_w - 0.09, 0.022, cubby_h),
        (0.0, desk_y + desk_d * 0.5 - 0.04, desk_h - cubby_h * 0.5 - 0.03),
        parent=root,
    )
    for side, sx in (("L", -1.0), ("R", 1.0)):
        _add_box(
            f"Desk_CubbySide_{side}",
            (0.022, desk_d - 0.06, cubby_h),
            (sx * (desk_w * 0.5 - 0.055), desk_y, desk_h - cubby_h * 0.5 - 0.03),
            parent=root,
        )
        for ly_name, ly in (("F", desk_y + desk_d * 0.42), ("B", desk_y - desk_d * 0.42)):
            _add_box(
                f"Desk_Leg_{side}_{ly_name}",
                (0.045, 0.045, desk_h - 0.03),
                (sx * (desk_w * 0.5 - 0.055), ly, (desk_h - 0.03) * 0.5),
                bevel=0.005,
                parent=root,
            )
        _add_box(
            f"Desk_Stretcher_{side}",
            (0.035, desk_d * 0.84, 0.04),
            (sx * (desk_w * 0.5 - 0.055), desk_y, 0.16),
            parent=root,
        )

    # 2. Two matching vintage wooden student chairs
    for c_idx, (cx, cy, yaw) in enumerate(((-0.27, -0.22, 3.0), (0.28, -0.24, -4.5))):
        seat_h = 0.43
        cw, cd = 0.39, 0.38
        _add_box(
            f"Chair_Seat_{c_idx}",
            (cw, cd, 0.026),
            (cx, cy, seat_h),
            rot_xyz=(0.0, 0.0, math.radians(yaw)),
            bevel=0.006,
            parent=root,
        )
        for lx in (-cw * 0.42, cw * 0.42):
            _add_box(
                f"Chair_LegF_{c_idx}_{lx:+.2f}",
                (0.034, 0.034, seat_h),
                (cx + lx, cy + cd * 0.40, seat_h * 0.5),
                parent=root,
            )
            _add_box(
                f"Chair_LegB_{c_idx}_{lx:+.2f}",
                (0.034, 0.034, 0.78),
                (cx + lx, cy - cd * 0.40, 0.39),
                rot_xyz=(math.radians(-5.0), 0.0, 0.0),
                parent=root,
            )
        _add_box(
            f"Chair_Backrest_{c_idx}",
            (cw * 0.96, 0.024, 0.17),
            (cx, cy - cd * 0.42, 0.69),
            rot_xyz=(math.radians(-6.0), 0.0, math.radians(yaw)),
            bevel=0.005,
            parent=root,
        )

    # 3. Stacked books tucked inside under-desk cubby
    _add_box(
        "Desk_CubbyBook_0",
        (0.24, 0.18, 0.035),
        (-0.22, desk_y - 0.02, desk_h - 0.13),
        rot_xyz=(0.0, 0.0, math.radians(4.0)),
        bevel=0.003,
        parent=root,
    )
    _add_box(
        "Desk_CubbyBook_1",
        (0.22, 0.17, 0.028),
        (-0.20, desk_y - 0.03, desk_h - 0.098),
        rot_xyz=(0.0, 0.0, math.radians(-3.0)),
        bevel=0.003,
        parent=root,
    )

    if include_hero_props:
        # Real curved-page open notebook + vintage green tin pencil case with lid lip
        _add_open_curved_book((-0.18, desk_y - 0.01, desk_h), 6.0, root)
        _add_box(
            "Desk_PencilCase",
            (0.205, 0.078, 0.024),
            (0.25, desk_y + 0.04, desk_h + 0.012),
            rot_xyz=(0.0, 0.0, math.radians(-7.0)),
            bevel=0.005,
            parent=root,
        )
        _add_box(
            "Desk_PencilCase_Lid",
            (0.212, 0.082, 0.009),
            (0.25, desk_y + 0.04, desk_h + 0.026),
            rot_xyz=(0.0, 0.0, math.radians(-7.0)),
            bevel=0.003,
            parent=root,
        )
        # Sculpted soft canvas schoolbag hanging on right desk hook
        _add_sculpted_schoolbag((desk_w * 0.5 - 0.02, desk_y - 0.04, desk_h - 0.08), root)

    return root


def main() -> None:
    """Build `student_desk_chair_set` and save standalone `asset.blend`."""
    import bpy

    bpy.ops.wm.read_factory_settings(use_empty=True)
    build_asset(include_hero_props=True)
    out_blend = Path(__file__).resolve().parent / "asset.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(out_blend))


if __name__ == "__main__":
    main()
