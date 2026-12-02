"""Standalone asset builder: prop_ceramic_wash_trough (0.52 x 1.85 x 0.88 m)."""

from __future__ import annotations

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
    add_lathe,
    build_mesh_object,
    run_build_and_save,
)

ASSET_ID = "prop_ceramic_wash_trough"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()
    wx, dy = 0.52, 1.85

    # Two sturdy concrete/terrazzo support pedestal legs (0.00 .. 0.58, SLOT_CONCRETE_AGED = 1)
    for sy in (-0.64, 0.64):
        add_box_bottom(bm, 0.0, sy, 0.0, 0.38, 0.16, 0.08, bevel=0.008, mat_idx=1)
        add_box_bottom(bm, 0.0, sy, 0.08, 0.34, 0.13, 0.50, bevel=0.008, mat_idx=1)

    # Hollow rectangular glazed white ceramic washbasin trough (SLOT_WALL_PLASTER = 0)
    add_box_bottom(bm, 0.0, 0.0, 0.56, wx, dy, 0.065, bevel=0.008, mat_idx=0)
    wall_t = 0.065
    add_box_bottom(bm, wx * 0.5 - wall_t * 0.5, 0.0, 0.62, wall_t, dy, 0.18, bevel=0.008, mat_idx=0)
    add_box_bottom(
        bm, -wx * 0.5 + wall_t * 0.5, 0.0, 0.62, wall_t, dy, 0.28, bevel=0.008, mat_idx=0
    )
    for sy in (-1.0, 1.0):
        add_box_bottom(
            bm, 0.0, sy * (dy * 0.5 - wall_t * 0.5), 0.62, wx, wall_t, 0.18, bevel=0.008, mat_idx=0
        )

    # Horizontal wall supply pipe connecting 3 chrome/iron faucets + escutcheon plates (mat_idx=2)
    add_cylinder(
        bm,
        (-wx * 0.5 + 0.020, 0.0, 0.84),
        0.011,
        0.011,
        1.22,
        segments=10,
        rot_deg=(90.0, 0.0, 0.0),
        mat_idx=2,
    )
    for fy in (-0.55, 0.0, 0.55):
        add_cylinder(
            bm,
            (-wx * 0.5 + 0.048, fy, 0.84),
            0.026,
            0.026,
            0.012,
            segments=12,
            rot_deg=(0.0, 90.0, 0.0),
            mat_idx=2,
        )
        add_cylinder(
            bm,
            (-wx * 0.5 + 0.11, fy, 0.84),
            0.014,
            0.014,
            0.14,
            segments=10,
            rot_deg=(0.0, 90.0, 0.0),
            mat_idx=2,
        )
        add_cylinder(bm, (-wx * 0.5 + 0.17, fy, 0.81), 0.011, 0.011, 0.06, segments=10, mat_idx=2)
        add_box_bottom(bm, -wx * 0.5 + 0.12, fy, 0.86, 0.055, 0.014, 0.016, mat_idx=2)
        add_box_bottom(bm, -wx * 0.5 + 0.12, fy, 0.86, 0.014, 0.055, 0.016, mat_idx=2)

    # Stainless drain strainer disc + under-trough P-trap waste pipe (mat_idx=2)
    add_cylinder(bm, (0.0, 0.0, 0.626), 0.038, 0.038, 0.008, segments=14, mat_idx=2)
    add_cylinder(bm, (0.0, 0.0, 0.42), 0.026, 0.026, 0.28, segments=12, mat_idx=2)
    add_box(bm, (-0.06, 0.0, 0.27), (0.14, 0.048, 0.048), bevel=0.012, mat_idx=2)
    add_cylinder(bm, (-0.12, 0.0, 0.14), 0.024, 0.024, 0.28, segments=12, mat_idx=2)

    # Vintage green enamel washbasin resting inside trough (mat_idx=3 -> enamel_lamp_mat)
    add_lathe(
        bm,
        [
            (0.01, 0.626),
            (0.132, 0.626),
            (0.172, 0.715),
            (0.188, 0.722),
            (0.182, 0.722),
            (0.165, 0.712),
            (0.126, 0.634),
            (0.01, 0.634),
        ],
        segments=20,
        center=(0.015, -0.42, 0.0),
        close_bottom=True,
        mat_idx=3,
    )

    # Red plastic soap dish & cream soap bar on north rim (mat_idx=4 -> flag_red_mat)
    add_box_bottom(bm, 0.02, 0.885, 0.80, 0.12, 0.08, 0.016, bevel=0.004, mat_idx=4)
    add_box_bottom(bm, 0.02, 0.885, 0.816, 0.078, 0.048, 0.020, bevel=0.006, mat_idx=0)

    # Galvanized metal cleaning bucket tucked beneath trough between pedestals (mat_idx=2 & 3)
    add_lathe(
        bm,
        [
            (0.01, 0.0),
            (0.115, 0.0),
            (0.148, 0.265),
            (0.158, 0.276),
            (0.150, 0.276),
            (0.140, 0.260),
            (0.108, 0.012),
            (0.01, 0.012),
        ],
        segments=18,
        center=(0.04, -0.24, 0.0),
        close_bottom=True,
        mat_idx=2,
    )
    add_box_bottom(bm, 0.04, -0.24, 0.268, 0.31, 0.012, 0.016, mat_idx=3)

    return build_mesh_object(
        ASSET_ID,
        bm,
        [
            "SLOT_WALL_PLASTER",
            "SLOT_CONCRETE_AGED",
            "SLOT_METAL_IRON",
            "SLOT_DADO_GREEN",
            "SLOT_BRICK_RED",
        ],
        uv_scale=1.2,
    )


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
