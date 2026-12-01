"""Standalone asset builder: ext_entrance_portico_canopy (3.20 x 1.85 x 3.40 m)."""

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
    add_lathe,
    add_sphere,
    build_mesh_object,
    run_build_and_save,
)

ASSET_ID = "ext_entrance_portico_canopy"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()
    wx, dy, hz = 3.20, 1.85, 3.40

    # Slots:
    # 0 = Precast concrete plinths, capitals & coffered canopy (SLOT_CONCRETE_AGED)
    # 1 = Red-brick entrance piers (SLOT_BRICK_RED)
    # 2 = Painted iron drip flashing & caged porch lamp hardware (SLOT_METAL_IRON)
    # 3 = Warm frosted porch lamp bulb diffuser (remapped to porch_bulb_glow_mat)

    # 1. Twin square red-brick columns with stepped stone plinth bases & layered capitals
    col_y = -dy * 0.5 + 0.28
    for sx in (-1.28, 1.28):
        add_box_bottom(bm, sx, col_y, 0.0, 0.48, 0.48, 0.24, bevel=0.008, mat_idx=0)
        add_box_bottom(bm, sx, col_y, 0.24, 0.42, 0.42, 0.14, bevel=0.006, mat_idx=0)
        add_box_bottom(bm, sx, col_y, 0.38, 0.36, 0.36, hz - 0.74, bevel=0.006, mat_idx=1)
        add_box_bottom(bm, sx, col_y, hz - 0.36, 0.42, 0.42, 0.07, bevel=0.006, mat_idx=0)
        add_box_bottom(bm, sx, col_y, hz - 0.29, 0.48, 0.48, 0.07, bevel=0.006, mat_idx=0)

    # 2. Reinforced-concrete canopy slab + recessed coffered soffit beams + iron perimeter drip trim
    add_box_bottom(bm, 0.0, 0.0, hz - 0.22, wx, dy, 0.22, bevel=0.010, mat_idx=0)
    add_box_bottom(bm, 0.0, 0.0, hz - 0.04, wx + 0.16, dy + 0.16, 0.09, bevel=0.008, mat_idx=0)
    add_box_bottom(bm, 0.0, 0.0, hz + 0.05, wx + 0.18, dy + 0.18, 0.025, bevel=0.004, mat_idx=2)
    # Under-canopy perimeter concrete beam ribs framing recessed soffit
    for sy_rib in (-dy * 0.5 + 0.10, dy * 0.5 - 0.10):
        add_box_bottom(bm, 0.0, sy_rib, hz - 0.30, wx - 0.08, 0.14, 0.08, bevel=0.005, mat_idx=0)
    for sx_rib in (-wx * 0.5 + 0.12, 0.0, wx * 0.5 - 0.12):
        add_box_bottom(bm, sx_rib, 0.0, hz - 0.30, 0.14, dy - 0.20, 0.08, bevel=0.005, mat_idx=0)

    # 3. Hanging vintage caged porch bulkhead lamp centered under soffit
    lx, ly, lz_ceil = 0.0, -0.22, hz - 0.22
    add_cylinder(bm, (lx, ly, lz_ceil - 0.015), 0.075, 0.065, 0.030, segments=16, mat_idx=2)
    add_cylinder(bm, (lx, ly, lz_ceil - 0.075), 0.014, 0.014, 0.110, segments=10, mat_idx=2)
    add_lathe(
        bm,
        [(0.035, 0.0), (0.145, -0.045), (0.165, -0.065), (0.140, -0.065), (0.032, -0.010)],
        segments=20,
        center=(lx, ly, lz_ceil - 0.12),
        close_top=True,
        mat_idx=2,
    )
    add_sphere(bm, (lx, ly, lz_ceil - 0.215), 0.058, u_segments=16, v_segments=12, mat_idx=3)
    # 4 protective wire cage bars around bulb
    for i in range(4):
        ang = math.radians(45.0 + i * 90.0)
        cx_b = lx + 0.066 * math.cos(ang)
        cy_b = ly + 0.066 * math.sin(ang)
        add_cylinder(bm, (cx_b, cy_b, lz_ceil - 0.215), 0.004, 0.004, 0.105, segments=6, mat_idx=2)

    return build_mesh_object(
        ASSET_ID,
        bm,
        ["SLOT_CONCRETE_AGED", "SLOT_BRICK_RED", "SLOT_METAL_IRON", "SLOT_GLASS_CLEAR"],
        uv_scale=0.6,
        smooth_angle_deg=35.0,
    )


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
