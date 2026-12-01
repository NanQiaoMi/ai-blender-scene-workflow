"""Standalone asset builder: yard_flagpole_and_flag (2.80 x 2.80 x 9.20 m).

Detailed 1980s Chinese school flag-raising plaza centerpiece:
- 3-tier stepped concrete plinth with 4 stone corner bollards & draped iron chains;
- Tapered steel mast with stepped base flange collar, cleat hook + coiled halyard rope,
  taut vertical halyard line, brass pulley block, and golden finial orb;
- Dedicated child `yard_flagpole_and_flag_Flag` rippling 28x18 3D cloth mesh with white
  hoist canvas sleeve and brass grommet clips for crisp 1:1 five-star fabric mapping.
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

ASSET_ID = "yard_flagpole_and_flag"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()

    # 1. Three-tier stepped concrete flag-raising plinth (SLOT_CONCRETE_AGED = 0)
    add_box_bottom(bm, 0.0, 0.0, 0.0, 2.80, 2.80, 0.18, bevel=0.010, mat_idx=0)
    add_box_bottom(bm, 0.0, 0.0, 0.18, 2.25, 2.25, 0.18, bevel=0.010, mat_idx=0)
    add_box_bottom(bm, 0.0, 0.0, 0.36, 1.70, 1.70, 0.22, bevel=0.010, mat_idx=0)
    # Stepped concrete mast collar plinth
    add_cylinder(bm, (0.0, 0.0, 0.68), 0.24, 0.20, 0.22, segments=20, mat_idx=0)

    # 4 corner stone guard bollards + draped catenary iron chains around the top tier
    bol_d = 1.24
    corners = ((-bol_d, -bol_d), (bol_d, -bol_d), (bol_d, bol_d), (-bol_d, bol_d))
    for bx, by in corners:
        add_box_bottom(bm, bx, by, 0.18, 0.18, 0.18, 0.65, bevel=0.010, mat_idx=0)
        add_box_bottom(bm, bx, by, 0.83, 0.22, 0.22, 0.05, bevel=0.008, mat_idx=0)
        add_sphere(bm, (bx, by, 0.90), 0.042, u_segments=10, v_segments=8, mat_idx=2)

    for idx in range(4):
        x0, y0 = corners[idx]
        x1, y1 = corners[(idx + 1) % 4]
        segs = 10
        for s in range(segs):
            t0 = s / segs
            t1 = (s + 1) / segs
            tm = 0.5 * (t0 + t1)
            px = x0 + (x1 - x0) * tm
            py = y0 + (y1 - y0) * tm
            sag = 0.14 * math.sin(tm * math.pi)
            pz = 0.74 - sag
            dx = (x1 - x0) / segs
            dy = (y1 - y0) / segs
            dz = -0.14 * (math.sin(t1 * math.pi) - math.sin(t0 * math.pi))
            seg_len = math.sqrt(dx * dx + dy * dy + dz * dz) + 0.01
            yaw = math.degrees(math.atan2(dy, dx))
            pitch = -math.degrees(math.atan2(dz, math.hypot(dx, dy)))
            add_box(
                bm,
                (px, py, pz),
                (seg_len, 0.024, 0.024),
                rot_deg=(0.0, pitch, yaw),
                bevel=0.004,
                mat_idx=1,
            )

    # 2. Metal base flange, tapered steel flagpole mast, halyard cleat, pulley & finial
    add_cylinder(bm, (0.0, 0.0, 0.82), 0.125, 0.125, 0.04, segments=20, mat_idx=1)
    add_cylinder(bm, (0.0, 0.0, 4.90), 0.068, 0.036, 8.30, segments=18, mat_idx=1)
    # Taut vertical halyard cord running up mast (x = 0.055, z = 1.35 .. 8.95)
    add_cylinder(bm, (0.055, 0.0, 5.15), 0.007, 0.007, 7.60, segments=8, mat_idx=3)
    # Cleat horn & coiled rope wrap at waist height (z = 1.35)
    add_box_bottom(bm, 0.068, 0.0, 1.32, 0.035, 0.022, 0.14, bevel=0.004, mat_idx=1)
    add_cylinder(bm, (0.072, 0.0, 1.35), 0.048, 0.048, 0.09, segments=14, mat_idx=3)
    # Top brass pulley block, collar neck ring & golden finial orb (mat_idx=2 -> brass/gold)
    add_cylinder(bm, (0.0, 0.0, 9.02), 0.052, 0.042, 0.06, segments=16, mat_idx=2)
    add_box_bottom(bm, 0.048, 0.0, 8.92, 0.038, 0.026, 0.075, bevel=0.004, mat_idx=2)
    add_sphere(bm, (0.0, 0.0, 9.12), 0.092, u_segments=18, v_segments=14, mat_idx=2)

    # White canvas hoist sleeve & twin brass grommet clips connecting flag to halyard
    add_cylinder(bm, (0.058, 0.0, 8.30), 0.015, 0.015, 1.12, segments=10, mat_idx=3)
    for gz in (7.80, 8.80):
        add_cylinder(bm, (0.058, 0.0, gz), 0.022, 0.022, 0.028, segments=10, mat_idx=2)

    pole_obj = build_mesh_object(
        ASSET_ID,
        bm,
        ["SLOT_CONCRETE_AGED", "SLOT_METAL_IRON", "SLOT_METAL_IRON", "SLOT_WALL_PLASTER"],
        uv_scale=0.8,
        smooth_angle_deg=45.0,
    )

    # 3. Dedicated rippling 3D cloth flag (`28x18` grid) for crisp 1:1 five-star fabric mapping
    bm_flag = bmesh.new()
    cols, rows = 28, 18
    flag_len, flag_h = 1.65, 1.10
    grid: list[list[bmesh.types.BMVert]] = []
    for r in range(rows + 1):
        vf = r / rows
        z = 8.85 - vf * flag_h
        row_v: list[bmesh.types.BMVert] = []
        for c in range(cols + 1):
            uf = c / cols
            x = 0.062 + uf * flag_len
            # Compound wind wave + subtle vertical flutter + natural gravity drape at fly tip
            y = (0.14 * (uf**1.15) * math.sin(uf * math.pi * 2.5 + vf * 0.85)) + (
                0.03 * uf * math.cos(uf * math.pi * 4.5 - vf * 1.4)
            )
            z_sag = -0.10 * (uf**1.4) - 0.02 * uf * math.sin(vf * math.pi)
            row_v.append(bm_flag.verts.new((x, y, z + z_sag)))
        grid.append(row_v)
    for r in range(rows):
        for c in range(cols):
            f = bm_flag.faces.new((grid[r][c], grid[r][c + 1], grid[r + 1][c + 1], grid[r + 1][c]))
            f.material_index = 0

    flag_obj = build_mesh_object(
        f"{ASSET_ID}_Flag", bm_flag, ["SLOT_FABRIC_CURTAIN"], uv_scale=1.0, smooth_angle_deg=70.0
    )
    flag_obj.parent = pole_obj
    return pole_obj


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
