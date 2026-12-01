"""Standalone asset builder: yard_basketball_hoop (1.80 x 1.65 x 3.65 m).

Upgraded 1980s outdoor school hoop with painted white backboard target border/square,
orange-red steel rim & bracket flange, 16 diamond-mesh criss-crossing net cords,
and an orange 3D basketball resting beside the concrete base footing.
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import bmesh  # noqa: E402
import bpy  # noqa: E402

from scenes.vintage_old_school.assets._geo_utils import (  # noqa: E402
    add_box,
    add_box_bottom,
    add_cylinder,
    add_sphere,
    build_mesh_object,
    run_build_and_save,
)

ASSET_ID = "yard_basketball_hoop"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()

    # 1. Concrete base footing & steel gooseneck post + overhang arm (SLOT_METAL_IRON = 0)
    add_box_bottom(bm, 0.0, 0.52, 0.0, 0.56, 0.56, 0.24, bevel=0.01, mat_idx=0)
    add_cylinder(bm, (0.0, 0.52, 1.72), 0.075, 0.068, 3.15, segments=14, mat_idx=0)
    add_box_bottom(bm, 0.0, 0.05, 3.18, 0.11, 1.05, 0.11, bevel=0.005, mat_idx=0)
    add_box(bm, (0.0, 0.18, 2.72), (0.06, 0.95, 0.06), rot_deg=(48.0, 0.0, 0.0), mat_idx=0)

    # 2. Framed wooden plank backboard (1.80 x 1.05 m, z = 2.60..3.65, SLOT_WOOD_DESK = 1)
    by = -0.46
    add_box_bottom(bm, 0.0, by, 2.60, 1.80, 0.048, 1.05, bevel=0.006, mat_idx=1)

    # White painted outer backboard border & shooter's target square on -Y face (mat 2 = white)
    fy = by - 0.025
    add_box_bottom(bm, 0.0, fy, 2.615, 1.74, 0.006, 0.035, mat_idx=2)
    add_box_bottom(bm, 0.0, fy, 3.600, 1.74, 0.006, 0.035, mat_idx=2)
    for bx in (-0.855, 0.855):
        add_box_bottom(bm, bx, fy, 2.615, 0.035, 0.006, 1.02, mat_idx=2)
    # Shooter's rectangle (0.59 x 0.45 m above rim)
    add_box_bottom(bm, 0.0, fy, 2.94, 0.59, 0.006, 0.032, mat_idx=2)
    add_box_bottom(bm, 0.0, fy, 3.36, 0.59, 0.006, 0.032, mat_idx=2)
    for tx in (-0.28, 0.28):
        add_box_bottom(bm, tx, fy, 2.94, 0.032, 0.006, 0.45, mat_idx=2)

    # 3. Painted orange-red rim flange & hoop ring (mat_idx=3 -> basketball/rim orange)
    add_box_bottom(bm, 0.0, by - 0.04, 2.89, 0.16, 0.06, 0.14, bevel=0.004, mat_idx=3)
    rim_y, rim_z, rim_r = -0.74, 2.95, 0.23
    segs = 18
    for i in range(segs):
        a0 = (2.0 * math.pi * i) / segs
        a1 = (2.0 * math.pi * (i + 1)) / segs
        am = 0.5 * (a0 + a1)
        add_box(
            bm,
            (rim_r * math.cos(am), rim_y + rim_r * math.sin(am), rim_z),
            (0.022, rim_r * abs(a1 - a0) * 1.15, 0.022),
            rot_deg=(0.0, 0.0, math.degrees(am)),
            mat_idx=3,
        )

    # 16 criss-crossing angled white diamond-mesh net cords tapering down 0.42 m (mat 2 = cord)
    net_n = 12
    for i in range(net_n):
        ang0 = (2.0 * math.pi * i) / net_n
        for dir_s in (-1.0, 1.0):
            ang1 = ang0 + dir_s * (math.pi / net_n) * 1.4
            p0 = (rim_r * math.cos(ang0), rim_y + rim_r * math.sin(ang0), rim_z)
            p1 = (
                rim_r * 0.58 * math.cos(ang1),
                rim_y + rim_r * 0.58 * math.sin(ang1),
                rim_z - 0.42,
            )
            mx = 0.5 * (p0[0] + p1[0])
            my = 0.5 * (p0[1] + p1[1])
            mz = 0.5 * (p0[2] + p1[2])
            dx, dy_c, dz = p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2]
            seg_len = math.sqrt(dx * dx + dy_c * dy_c + dz * dz)
            yaw = math.degrees(math.atan2(dy_c, dx))
            pitch = -math.degrees(math.atan2(dz, math.hypot(dx, dy_c)))
            add_box(bm, (mx, my, mz), (seg_len, 0.008, 0.008), rot_deg=(0.0, pitch, yaw), mat_idx=2)

    # 4. 3D orange basketball resting beside the concrete footing at (0.42, 0.38, 0.12)
    add_sphere(bm, (0.42, 0.38, 0.12), 0.12, u_segments=18, v_segments=14, mat_idx=3)

    return build_mesh_object(
        ASSET_ID,
        bm,
        ["SLOT_METAL_IRON", "SLOT_WOOD_DESK", "SLOT_WALL_PLASTER", "SLOT_FABRIC_CURTAIN"],
        uv_scale=1.0,
        smooth_angle_deg=40.0,
    )


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
