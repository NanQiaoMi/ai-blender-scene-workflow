"""Standalone asset builder: furn_student_chair_vintage (0.40 x 0.42 x 0.78 m)."""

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
    build_mesh_object,
    run_build_and_save,
)

ASSET_ID = "furn_student_chair_vintage"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()
    wx, dy, hz = 0.40, 0.42, 0.78
    seat_z = 0.43
    leg = 0.034
    lx = wx * 0.5 - 0.032
    ly = dy * 0.5 - 0.032

    # Front two legs facing +Y toward desk/blackboard (0 .. seat_z)
    for sx in (-1.0, 1.0):
        add_box_bottom(bm, sx * lx, ly, 0.0, leg, leg, seat_z, bevel=0.003, mat_idx=0)

    # Rear two continuous backrest posts at -Y (0 .. hz, slightly canted back)
    for sx in (-1.0, 1.0):
        add_box_bottom(bm, sx * lx, -ly, 0.0, leg, leg, seat_z, bevel=0.003, mat_idx=0)
        add_box_bottom(
            bm,
            sx * lx,
            -ly - 0.012,
            seat_z - 0.01,
            leg * 0.92,
            leg * 0.92,
            hz - seat_z + 0.01,
            rot_deg=(4.5, 0.0, 0.0),
            bevel=0.003,
            mat_idx=0,
        )

    # Multi-plank contoured wooden seat
    for _idx, sy_off in enumerate((-0.125, 0.0, 0.125)):
        add_box_bottom(
            bm,
            0.0,
            sy_off,
            seat_z,
            wx - 0.01,
            0.118,
            0.022,
            bevel=0.004,
            mat_idx=0,
        )

    # Under-seat apron rails & lower H-stretchers
    for sx in (-1.0, 1.0):
        add_box_bottom(
            bm, sx * lx, 0.0, seat_z - 0.055, 0.022, dy - 0.08, 0.050, bevel=0.002, mat_idx=0
        )
        add_box_bottom(bm, sx * lx, 0.0, 0.13, 0.022, dy - 0.08, 0.030, bevel=0.002, mat_idx=0)
    add_box_bottom(bm, 0.0, -ly, seat_z - 0.055, wx - 0.08, 0.022, 0.050, bevel=0.002, mat_idx=0)
    add_box_bottom(bm, 0.0, ly, seat_z - 0.055, wx - 0.08, 0.022, 0.050, bevel=0.002, mat_idx=0)
    add_box_bottom(bm, 0.0, 0.0, 0.14, wx - 0.08, 0.026, 0.026, bevel=0.002, mat_idx=0)

    # Twin horizontal backrest slats at -Y (behind seated student)
    for bz, bh in ((0.58, 0.068), (0.695, 0.078)):
        add_box_bottom(
            bm,
            0.0,
            -ly - 0.018,
            bz,
            wx - 0.04,
            0.020,
            bh,
            rot_deg=(4.5, 0.0, 0.0),
            bevel=0.004,
            mat_idx=0,
        )

    return build_mesh_object(ASSET_ID, bm, ["SLOT_WOOD_DESK"], uv_scale=1.4)


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
