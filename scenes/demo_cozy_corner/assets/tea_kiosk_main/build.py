"""Standalone Blender build script for `tea_kiosk_main` (木质茶亭主体).

Conventions:
- Units: real-world meters.
- Origin: bottom-center of bounding box at (0, 0, 0).
- Forward direction: -Y.
"""

from __future__ import annotations

import math
from pathlib import Path

ASSET_ID = "tea_kiosk_main"
DIMENSIONS_M = (2.4, 1.8, 2.85)  # (width_x, depth_y, height_z)


def _add_box(
    name: str,
    size_xyz: tuple[float, float, float],
    center_xyz: tuple[float, float, float],
    *,
    rot_xyz: tuple[float, float, float] = (0.0, 0.0, 0.0),
    bevel: float = 0.014,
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
    obj.location = center_xyz
    obj.rotation_euler = rot_xyz
    bpy.context.scene.collection.objects.link(obj)
    if parent is not None:
        obj.parent = parent
    return obj


def build_asset() -> object:
    """Build `tea_kiosk_main` in Blender and return its root Empty object."""
    import bpy

    wx, dy, hz = DIMENSIONS_M
    body_w = wx * 0.84
    body_d = dy * 0.80
    wall_h = 2.02

    root = bpy.data.objects.new(ASSET_ID, None)
    root.empty_display_type = "PLAIN_AXES"
    bpy.context.scene.collection.objects.link(root)

    # 1. Stone plinth foundation
    _add_box(
        "TeaKiosk_Plinth",
        (body_w + 0.12, body_d + 0.12, 0.22),
        (0.0, 0.0, 0.11),
        bevel=0.02,
        parent=root,
    )

    # 2. Cream plaster walls (back, left, right, lower front apron, upper front transom)
    wall_t = 0.12
    _add_box(
        "TeaKiosk_Wall_Back",
        (body_w, wall_t, wall_h - 0.22),
        (0.0, body_d * 0.5 - wall_t * 0.5, 0.22 + (wall_h - 0.22) * 0.5),
        parent=root,
    )
    for side, sign in (("Left", -1.0), ("Right", 1.0)):
        _add_box(
            f"TeaKiosk_Wall_{side}",
            (wall_t, body_d, wall_h - 0.22),
            (sign * (body_w * 0.5 - wall_t * 0.5), 0.0, 0.22 + (wall_h - 0.22) * 0.5),
            parent=root,
        )
    # Front lower plaster wall below counter
    _add_box(
        "TeaKiosk_Wall_FrontLower",
        (body_w - 0.16, wall_t, 0.72),
        (0.0, -body_d * 0.5 + wall_t * 0.5, 0.22 + 0.36),
        parent=root,
    )
    # Front upper plaster fascia above serving window
    _add_box(
        "TeaKiosk_Wall_FrontUpper",
        (body_w - 0.16, wall_t, 0.32),
        (0.0, -body_d * 0.5 + wall_t * 0.5, wall_h - 0.16),
        parent=root,
    )

    # 3. Structural cedar timber corner posts & beams
    post_w = 0.13
    for ix, sx in enumerate((-1.0, 1.0)):
        for iy, sy in enumerate((-1.0, 1.0)):
            _add_box(
                f"TeaKiosk_Post_{ix}_{iy}",
                (post_w, post_w, wall_h - 0.18),
                (
                    sx * (body_w * 0.5 - 0.04),
                    sy * (body_d * 0.5 - 0.04),
                    0.18 + (wall_h - 0.18) / 2,
                ),
                bevel=0.012,
                parent=root,
            )
    # Horizontal fascia timber beams
    for label, y_pos in (("Front", -body_d * 0.5), ("Back", body_d * 0.5)):
        _add_box(
            f"TeaKiosk_TopBeam_{label}",
            (body_w + 0.16, 0.14, 0.12),
            (0.0, y_pos, wall_h + 0.02),
            bevel=0.01,
            parent=root,
        )

    # 4. Serving counter shelf + support corbels + warm recessed glowing window glass
    _add_box(
        "TeaKiosk_CounterShelf",
        (body_w * 0.88, 0.42, 0.07),
        (0.0, -body_d * 0.5 - 0.10, 0.96),
        bevel=0.015,
        parent=root,
    )
    for idx, bx in enumerate((-0.65, 0.0, 0.65)):
        _add_box(
            f"TeaKiosk_CounterBracket_{idx}",
            (0.08, 0.22, 0.16),
            (bx, -body_d * 0.5 - 0.09, 0.84),
            bevel=0.008,
            parent=root,
        )
    # Recessed warm interior window pane (tagged "WindowGlow" for emissive shader)
    _add_box(
        "TeaKiosk_WindowGlow",
        (body_w * 0.72, 0.04, 0.74),
        (0.0, -body_d * 0.5 + 0.14, 1.35),
        bevel=0.0,
        parent=root,
    )
    # Window muntin mullions
    for idx, mx in enumerate((-0.42, 0.0, 0.42)):
        _add_box(
            f"TeaKiosk_MullionV_{idx}",
            (0.045, 0.06, 0.74),
            (mx, -body_d * 0.5 + 0.11, 1.35),
            bevel=0.005,
            parent=root,
        )
    _add_box(
        "TeaKiosk_MullionH",
        (body_w * 0.74, 0.06, 0.045),
        (0.0, -body_d * 0.5 + 0.11, 1.38),
        bevel=0.005,
        parent=root,
    )

    # 5. Pitched overhanging tiled roof (front & back slopes + ridge cap + rafters)
    roof_w = wx + 0.12
    slope_len = dy * 0.74
    pitch = math.radians(26.0)
    roof_peak_z = hz - 0.08
    dz = math.sin(pitch) * (slope_len * 0.5)
    dy_off = math.cos(pitch) * (slope_len * 0.5)

    for label, sign, rot_x in (("Front", -1.0, pitch), ("Back", 1.0, -pitch)):
        _add_box(
            f"TeaKiosk_RoofSlope_{label}",
            (roof_w, slope_len, 0.10),
            (0.0, sign * dy_off, roof_peak_z - dz),
            rot_xyz=(rot_x, 0.0, 0.0),
            bevel=0.018,
            parent=root,
        )
        # Layered stylized roof tile battens along each slope
        for course in range(4):
            frac = (course + 0.5) / 4.0
            c_dist = (frac - 0.5) * slope_len * 0.86
            cy = sign * dy_off + sign * math.cos(pitch) * c_dist
            cz = roof_peak_z - dz - math.sin(pitch) * c_dist + 0.06
            _add_box(
                f"TeaKiosk_RoofTile_{label}_{course}",
                (roof_w + 0.03, 0.14, 0.045),
                (0.0, cy, cz),
                rot_xyz=(rot_x, 0.0, 0.0),
                bevel=0.008,
                parent=root,
            )

    # Ridge beam cap
    _add_box(
        "TeaKiosk_RoofRidge",
        (roof_w + 0.14, 0.16, 0.14),
        (0.0, 0.0, roof_peak_z + 0.04),
        bevel=0.02,
        parent=root,
    )

    # Exposed overhanging eaves rafters
    for idx in range(7):
        rx = -roof_w * 0.44 + idx * (roof_w * 0.88 / 6.0)
        _add_box(
            f"TeaKiosk_Rafter_{idx:02d}",
            (0.07, dy * 1.18, 0.08),
            (rx, 0.0, wall_h + 0.12),
            bevel=0.006,
            parent=root,
        )

    # 6. Mounted front hand-painted signboard plaque (receives planar front UV)
    _add_box(
        "TeaKiosk_Signboard",
        (1.16, 0.055, 0.42),
        (0.0, -body_d * 0.5 - 0.12, wall_h - 0.02),
        bevel=0.01,
        parent=root,
    )

    return root


def main() -> None:
    """Build `tea_kiosk_main` and save standalone `asset.blend` next to this script."""
    import bpy

    bpy.ops.wm.read_factory_settings(use_empty=True)
    build_asset()
    out_blend = Path(__file__).resolve().parent / "asset.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(out_blend))


if __name__ == "__main__":
    main()
