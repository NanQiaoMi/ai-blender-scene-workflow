"""Standalone Blender build script for `classroom_shell` (老教室建筑壳体).

Conventions:
- Units: real-world meters.
- Origin: bottom-center of room footprint at (0, 0, 0).
- Front blackboard wall is at +Y; tall sunlit windows are along -X.
"""

from __future__ import annotations

from pathlib import Path

ASSET_ID = "classroom_shell"
DIMENSIONS_M = (7.4, 8.2, 3.4)  # (width_x, depth_y, height_z)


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
    bpy.context.scene.collection.objects.link(obj)
    if parent is not None:
        obj.parent = parent
    return obj


def build_asset() -> object:
    """Build `classroom_shell` in Blender and return its root Empty object."""
    import bpy

    wx, dy, hz = DIMENSIONS_M
    half_x = wx * 0.5
    half_y = dy * 0.5
    wall_t = 0.18
    dado_h = 1.15

    root = bpy.data.objects.new(ASSET_ID, None)
    root.empty_display_type = "PLAIN_AXES"
    bpy.context.scene.collection.objects.link(root)

    # 1. Worn wooden floor & planked ceiling + exposed wooden ceiling beams
    _add_box(
        "Classroom_Floor", (wx + 0.4, dy + 0.4, 0.12), (0.0, 0.0, -0.06), bevel=0.0, parent=root
    )
    _add_box(
        "Classroom_Ceiling",
        (wx + 0.4, dy + 0.4, 0.12),
        (0.0, 0.0, hz + 0.06),
        bevel=0.0,
        parent=root,
    )
    for idx, y_pos in enumerate((-2.8, -0.6, 1.6, 3.6)):
        _add_box(
            f"Classroom_CeilingBeam_{idx}",
            (wx, 0.16, 0.14),
            (0.0, y_pos, hz - 0.07),
            bevel=0.008,
            parent=root,
        )

    # 2. Front wall (+Y): lower sage dado + upper cream plaster + chair rail & baseboard
    _add_box(
        "Classroom_Dado_Front",
        (wx, wall_t, dado_h),
        (0.0, half_y + wall_t * 0.5, dado_h * 0.5),
        bevel=0.0,
        parent=root,
    )
    _add_box(
        "Classroom_Plaster_Front",
        (wx, wall_t, hz - dado_h),
        (0.0, half_y + wall_t * 0.5, dado_h + (hz - dado_h) * 0.5),
        bevel=0.0,
        parent=root,
    )
    _add_box(
        "Classroom_ChairRail_Front",
        (wx, 0.055, 0.065),
        (0.0, half_y - 0.015, dado_h),
        bevel=0.008,
        parent=root,
    )

    # 3. Right wall (+X) and Back wall (-Y) to enclose ambient bounce light cleanly
    _add_box(
        "Classroom_Dado_Right",
        (wall_t, dy, dado_h),
        (half_x + wall_t * 0.5, 0.0, dado_h * 0.5),
        bevel=0.0,
        parent=root,
    )
    _add_box(
        "Classroom_Plaster_Right",
        (wall_t, dy, hz - dado_h),
        (half_x + wall_t * 0.5, 0.0, dado_h + (hz - dado_h) * 0.5),
        bevel=0.0,
        parent=root,
    )
    _add_box(
        "Classroom_ChairRail_Right",
        (0.055, dy, 0.065),
        (half_x - 0.015, 0.0, dado_h),
        bevel=0.008,
        parent=root,
    )
    _add_box(
        "Classroom_Plaster_Back",
        (wx, wall_t, hz),
        (0.0, -half_y - wall_t * 0.5, hz * 0.5),
        bevel=0.0,
        parent=root,
    )

    # 4. Left sunlit window wall (-X): low dado apron + upper header + 3 tall multi-pane windows
    sill_z = 0.88
    head_z = 3.04
    win_h = head_z - sill_z

    _add_box(
        "Classroom_Dado_Left",
        (wall_t, dy, sill_z),
        (-half_x - wall_t * 0.5, 0.0, sill_z * 0.5),
        bevel=0.0,
        parent=root,
    )
    _add_box(
        "Classroom_Plaster_LeftHeader",
        (wall_t, dy, hz - head_z),
        (-half_x - wall_t * 0.5, 0.0, head_z + (hz - head_z) * 0.5),
        bevel=0.0,
        parent=root,
    )
    # Continuous sunlit wooden window sill ledge
    _add_box(
        "Classroom_WindowSill",
        (0.28, dy - 0.2, 0.065),
        (-half_x - 0.02, 0.0, sill_z + 0.02),
        bevel=0.01,
        parent=root,
    )

    # Structural wall piers between 3 tall window bays (bays at y = -2.15, 0.15, 2.45)
    pier_ys = (-3.65, -1.00, 1.30, 3.65)
    pier_widths = (0.90, 0.36, 0.36, 0.90)
    for idx, (py, pw) in enumerate(zip(pier_ys, pier_widths, strict=True)):
        _add_box(
            f"Classroom_Plaster_LeftPier_{idx}",
            (wall_t, pw, win_h),
            (-half_x - wall_t * 0.5, py, sill_z + win_h * 0.5),
            bevel=0.005,
            parent=root,
        )

    # Vintage wooden window sashes & mullions (casts crisp rectangular afternoon sunbeams!)
    bay_centers = (-2.15, 0.15, 2.45)
    bay_w = 1.94
    for b_idx, by in enumerate(bay_centers):
        # Outer frame top & bottom
        _add_box(
            f"Classroom_WinFrameTop_{b_idx}",
            (0.11, bay_w, 0.07),
            (-half_x - 0.06, by, head_z - 0.035),
            bevel=0.005,
            parent=root,
        )
        # Transom crossbar (classic 1980s upper hopper window division)
        transom_z = sill_z + win_h * 0.72
        _add_box(
            f"Classroom_WinTransom_{b_idx}",
            (0.09, bay_w, 0.065),
            (-half_x - 0.06, by, transom_z),
            bevel=0.005,
            parent=root,
        )
        # Mid horizontal glazing bar
        _add_box(
            f"Classroom_WinMidBar_{b_idx}",
            (0.055, bay_w, 0.042),
            (-half_x - 0.06, by, sill_z + win_h * 0.36),
            bevel=0.004,
            parent=root,
        )
        # 3 vertical mullions dividing each window bay into crisp panes
        for m_idx, offset in enumerate((-0.64, 0.0, 0.64)):
            _add_box(
                f"Classroom_WinMullion_{b_idx}_{m_idx}",
                (0.065, 0.055, win_h),
                (-half_x - 0.06, by + offset, sill_z + win_h * 0.5),
                bevel=0.004,
                parent=root,
            )

    # 5. Raised 2-step wooden teacher's dais along front wall
    dais_w = 4.65
    dais_x = 0.65
    _add_box(
        "Classroom_Dais_Step1",
        (dais_w, 1.48, 0.13),
        (dais_x, half_y - 0.74, 0.065),
        bevel=0.012,
        parent=root,
    )
    _add_box(
        "Classroom_Dais_Step2",
        (dais_w - 0.18, 1.18, 0.13),
        (dais_x, half_y - 0.59, 0.195),
        bevel=0.012,
        parent=root,
    )

    return root


def main() -> None:
    """Build `classroom_shell` and save standalone `asset.blend`."""
    import bpy

    bpy.ops.wm.read_factory_settings(use_empty=True)
    build_asset()
    out_blend = Path(__file__).resolve().parent / "asset.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(out_blend))


if __name__ == "__main__":
    main()
