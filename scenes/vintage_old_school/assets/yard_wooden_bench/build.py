"""Standalone asset builder: yard_wooden_bench (1.65 x 0.58 x 0.84 m)."""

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
    build_mesh_object,
    run_build_and_save,
)

ASSET_ID = "yard_wooden_bench"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()
    wx = 1.65

    # Slots:
    # 0 = Aged timber seat & backrest slats (SLOT_WOOD_DESK)
    # 1 = Cast-iron side frames, scrolled armrests & tie struts (SLOT_METAL_IRON)
    # 2 = Brass/bronze carriage bolt heads (remapped to brass_gold_mat)

    # 1. Cast-iron end frames, splayed foot pads, diagonal tie-rods & scrolled armrests
    for sx in (-0.68, 0.68):
        add_box_bottom(bm, sx, -0.22, 0.0, 0.045, 0.055, 0.60, bevel=0.005, mat_idx=1)
        add_box_bottom(
            bm, sx, 0.22, 0.0, 0.045, 0.055, 0.80, rot_deg=(-9.0, 0.0, 0.0), bevel=0.005, mat_idx=1
        )
        # Splayed cast-iron floor foot pads
        for fy in (-0.22, 0.22):
            add_box_bottom(bm, sx, fy, 0.0, 0.080, 0.085, 0.018, bevel=0.003, mat_idx=1)
        # Seat cross-bearer & curved front bullnose knee
        add_box_bottom(bm, sx, -0.01, 0.39, 0.042, 0.48, 0.044, bevel=0.004, mat_idx=1)
        # Scrolled cast-iron armrest rail + front C-scroll volute
        add_box_bottom(bm, sx, -0.01, 0.585, 0.046, 0.44, 0.028, bevel=0.005, mat_idx=1)
        for seg in range(5):
            ang = math.radians(seg * 42.0)
            vy = -0.22 - 0.032 * math.sin(ang)
            vz = 0.57 - 0.032 * (1.0 - math.cos(ang))
            add_cylinder(
                bm,
                (sx, vy, vz),
                0.016,
                0.016,
                0.042,
                segments=8,
                rot_deg=(0.0, 90.0, 0.0),
                mat_idx=1,
            )

    # Under-seat diagonal iron tie-rod struts to center support bracket
    add_box_bottom(bm, 0.0, -0.02, 0.405, 0.036, 0.42, 0.024, bevel=0.003, mat_idx=1)
    for sx in (-0.34, 0.34):
        tilt_y = 26.0 if sx < 0 else -26.0
        add_cylinder(
            bm,
            (sx, -0.02, 0.31),
            0.009,
            0.009,
            0.68,
            segments=8,
            rot_deg=(0.0, 90.0 + tilt_y, 0.0),
            mat_idx=1,
        )

    # 2. Four beveled timber seat slats + carriage bolts
    for sy in (-0.195, -0.100, -0.005, 0.090):
        add_box_bottom(bm, 0.0, sy, 0.434, wx, 0.076, 0.026, bevel=0.004, mat_idx=0)
        for bx in (-0.68, 0.0, 0.68):
            add_cylinder(bm, (bx, sy, 0.461), 0.007, 0.005, 0.006, segments=8, mat_idx=2)

    # 3. Three angled timber backrest slats + bolts
    for bz, by in ((0.54, 0.195), (0.645, 0.212), (0.75, 0.230)):
        add_box_bottom(
            bm, 0.0, by, bz, wx, 0.024, 0.082, rot_deg=(-9.0, 0.0, 0.0), bevel=0.004, mat_idx=0
        )
        for bx in (-0.68, 0.68):
            add_cylinder(
                bm,
                (bx, by - 0.014, bz + 0.041),
                0.007,
                0.005,
                0.006,
                segments=8,
                rot_deg=(81.0, 0.0, 0.0),
                mat_idx=2,
            )

    return build_mesh_object(
        ASSET_ID,
        bm,
        ["SLOT_WOOD_DESK", "SLOT_METAL_IRON", "SLOT_CONCRETE_AGED"],
        uv_scale=1.2,
        smooth_angle_deg=35.0,
    )


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
