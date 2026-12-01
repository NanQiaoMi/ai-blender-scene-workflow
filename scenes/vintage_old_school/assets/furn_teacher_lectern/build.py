"""Standalone asset builder: furn_teacher_lectern (1.20 x 0.68 x 1.04 m)."""

from __future__ import annotations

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
    add_pivot_empty,
    build_mesh_object,
    run_build_and_save,
)

ASSET_ID = "furn_teacher_lectern"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()
    wx, dy, _hz = 1.20, 0.68, 1.04

    # Recessed plinth base (z = 0.00 .. 0.08)
    add_box_bottom(bm, 0.0, 0.0, 0.0, wx - 0.06, dy - 0.06, 0.08, bevel=0.004, mat_idx=0)

    # Main paneled cabinet body (z = 0.08 .. 0.96)
    body_w, body_d, body_h = wx - 0.10, dy - 0.10, 0.88
    add_box_bottom(bm, 0.0, 0.0, 0.08, body_w, body_d, body_h, bevel=0.004, mat_idx=0)

    # Decorative stiles & frame molding on student-facing front (-Y)
    front_y = -body_d * 0.5 - 0.012
    for px in (-body_w * 0.45, 0.0, body_w * 0.45):
        add_box_bottom(bm, px, front_y, 0.08, 0.075, 0.024, body_h, bevel=0.003, mat_idx=0)
    add_box_bottom(bm, 0.0, front_y, 0.08, body_w, 0.024, 0.08, bevel=0.003, mat_idx=0)
    add_box_bottom(bm, 0.0, front_y, 0.88, body_w, 0.024, 0.08, bevel=0.003, mat_idx=0)

    # Decorative frame moldings on left & right side panels
    for sx in (-1.0, 1.0):
        px = sx * (body_w * 0.5 + 0.010)
        add_box_bottom(bm, px, 0.0, 0.08, 0.020, body_d, 0.07, bevel=0.002, mat_idx=0)
        add_box_bottom(bm, px, 0.0, 0.89, 0.020, body_d, 0.07, bevel=0.002, mat_idx=0)

    # Overhanging beveled desktop (z = 0.96 .. 1.002) + front book-stop rail (z = 1.002 .. 1.04)
    add_box_bottom(bm, 0.0, 0.0, 0.96, wx, dy, 0.042, bevel=0.005, bevel_segments=2, mat_idx=0)
    add_box_bottom(
        bm, 0.0, -dy * 0.5 + 0.02, 1.002, wx - 0.02, 0.032, 0.038, bevel=0.004, mat_idx=0
    )

    # Teacher-side (+Y) drawer front & wooden pull knob
    add_box_bottom(bm, 0.0, body_d * 0.5 + 0.012, 0.78, 0.64, 0.024, 0.14, bevel=0.003, mat_idx=0)
    add_cylinder(
        bm,
        (0.0, body_d * 0.5 + 0.034, 0.85),
        0.016,
        0.012,
        0.028,
        segments=12,
        rot_deg=(90.0, 0.0, 0.0),
        mat_idx=0,
    )

    obj = build_mesh_object(ASSET_ID, bm, ["SLOT_WOOD_DESK"], uv_scale=1.0)
    add_pivot_empty("PIVOT_DRAWER_LECTERN", (0.0, 0.25, 0.86), parent=obj)
    return obj


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
