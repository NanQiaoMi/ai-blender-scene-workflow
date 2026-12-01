"""Standalone asset builder: yard_flagpole_and_flag (2.80 x 2.80 x 9.20 m)."""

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

    # Three-tier stepped concrete flag-raising plinth (SLOT_CONCRETE_AGED = 0)
    add_box_bottom(bm, 0.0, 0.0, 0.0, 2.80, 2.80, 0.18, bevel=0.010, mat_idx=0)
    add_box_bottom(bm, 0.0, 0.0, 0.18, 2.25, 2.25, 0.18, bevel=0.010, mat_idx=0)
    add_box_bottom(bm, 0.0, 0.0, 0.36, 1.70, 1.70, 0.22, bevel=0.010, mat_idx=0)
    add_cylinder(bm, (0.0, 0.0, 0.68), 0.24, 0.20, 0.22, segments=20, mat_idx=0)

    # Tall tapered metal flagpole mast + finial orb (SLOT_METAL_IRON = 1)
    add_cylinder(bm, (0.0, 0.0, 4.90), 0.068, 0.036, 8.30, segments=16, mat_idx=1)
    add_sphere(bm, (0.0, 0.0, 9.10), 0.085, u_segments=16, v_segments=12, mat_idx=1)

    # Rippling cloth flag hoisted at z = 7.75 .. 8.85 (SLOT_FABRIC_CURTAIN = 2)
    cols, rows = 16, 10
    flag_len, flag_h = 1.65, 1.10
    grid = []
    for r in range(rows + 1):
        vf = r / rows
        z = 8.85 - vf * flag_h
        row_v = []
        for c in range(cols + 1):
            uf = c / cols
            x = 0.045 + uf * flag_len
            y = 0.14 * (uf**1.2) * math.sin(uf * math.pi * 2.4 + vf * 0.8)
            z_sag = -0.10 * (uf**1.4)
            row_v.append(bm.verts.new((x, y, z + z_sag)))
        grid.append(row_v)
    for r in range(rows):
        for c in range(cols):
            f = bm.faces.new((grid[r][c], grid[r][c + 1], grid[r + 1][c + 1], grid[r + 1][c]))
            f.material_index = 2

    return build_mesh_object(
        ASSET_ID,
        bm,
        ["SLOT_CONCRETE_AGED", "SLOT_METAL_IRON", "SLOT_FABRIC_CURTAIN"],
        uv_scale=0.8,
        smooth_angle_deg=40.0,
    )


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
