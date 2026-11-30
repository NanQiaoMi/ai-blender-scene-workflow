"""Standalone asset builder: furn_student_desk_double (1.14 x 0.50 x 0.75 m)."""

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
    build_mesh_object,
    run_build_and_save,
)

ASSET_ID = "furn_student_desk_double"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()
    wx, dy, hz = 1.14, 0.50, 0.75
    top_t = 0.026
    leg_w = 0.042
    cubby_bot = 0.565
    cubby_h = hz - top_t - cubby_bot

    # Multi-plank beveled wooden desktop with subtle pencil groove lip (SLOT_WOOD_DESK = 0)
    add_box_bottom(
        bm, 0.0, 0.0, hz - top_t, wx, dy, top_t, bevel=0.004, bevel_segments=2, mat_idx=0
    )
    # Raised front pencil stop strip along +Y (back edge of desk)
    add_box_bottom(bm, 0.0, dy * 0.5 - 0.018, hz, wx - 0.02, 0.018, 0.010, bevel=0.002, mat_idx=0)

    # Four straight mortised timber legs
    leg_x = wx * 0.5 - 0.065
    leg_y = dy * 0.5 - 0.055
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            add_box_bottom(
                bm,
                sx * leg_x,
                sy * leg_y,
                0.0,
                leg_w,
                leg_w,
                hz - top_t,
                bevel=0.003,
                mat_idx=0,
            )

    # Open under-desk book cubby (bottom shelf, side panels, front modesty panel, center divider)
    cubby_w = leg_x * 2.0
    cubby_d = leg_y * 2.0
    add_box_bottom(bm, 0.0, 0.0, cubby_bot, cubby_w, cubby_d, 0.018, bevel=0.002, mat_idx=0)
    for sx in (-1.0, 1.0):
        add_box_bottom(
            bm, sx * leg_x, 0.0, cubby_bot, 0.020, cubby_d, cubby_h, bevel=0.002, mat_idx=0
        )
    # Front modesty panel (facing +Y, toward teacher)
    add_box_bottom(
        bm, 0.0, leg_y, cubby_bot - 0.04, cubby_w, 0.020, cubby_h + 0.04, bevel=0.002, mat_idx=0
    )
    # Center divider separating left & right student cubbies
    add_box_bottom(
        bm, 0.0, 0.0, cubby_bot + 0.018, 0.020, cubby_d - 0.02, cubby_h - 0.018, mat_idx=0
    )

    # Lower side stretchers & horizontal footrest bar
    for sx in (-1.0, 1.0):
        add_box_bottom(bm, sx * leg_x, 0.0, 0.14, 0.026, cubby_d, 0.040, bevel=0.002, mat_idx=0)
    add_box_bottom(bm, 0.0, 0.06, 0.15, cubby_w, 0.032, 0.036, bevel=0.002, mat_idx=0)

    # Bent metal satchel hooks on both outer sides (SLOT_METAL_IRON = index 1)
    for sx in (-1.0, 1.0):
        hx = sx * (leg_x + leg_w * 0.5 + 0.012)
        add_box_bottom(bm, hx, 0.0, 0.62, 0.016, 0.022, 0.055, mat_idx=1)
        add_cylinder(
            bm,
            (hx + sx * 0.014, 0.0, 0.63),
            0.005,
            0.005,
            0.036,
            segments=8,
            rot_deg=(0.0, 90.0, 0.0),
            mat_idx=1,
        )
        add_cylinder(
            bm,
            (hx + sx * 0.028, 0.0, 0.642),
            0.005,
            0.005,
            0.028,
            segments=8,
            mat_idx=1,
        )

    return build_mesh_object(ASSET_ID, bm, ["SLOT_WOOD_DESK", "SLOT_METAL_IRON"], uv_scale=1.2)


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
