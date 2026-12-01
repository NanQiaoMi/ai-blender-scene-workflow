"""Standalone asset builder: ext_entrance_stone_steps (3.00 x 1.40 x 0.45 m)."""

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

ASSET_ID = "ext_entrance_stone_steps"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()
    wx, dy, hz = 3.00, 1.40, 0.45

    # Slots:
    # 0 = Concrete steps, bullnose nosings & cheek curbs (SLOT_CONCRETE_AGED)
    # 1 = Welded painted iron pipe handrails & base plates (SLOT_METAL_IRON)
    # 2 = Woven coir entrance doormat on top landing (remapped to straw_mat)

    # 1. Three wide precast stone/concrete entrance steps + bullnose lip overhang
    for i in range(3):
        step_h = hz / 3.0
        step_d = dy - i * 0.34
        cy = (dy - step_d) * 0.5
        z0 = i * step_h
        add_box_bottom(bm, 0.0, cy, z0, wx - 0.24, step_d, step_h, bevel=0.008, mat_idx=0)
        front_edge_y = cy - step_d * 0.5 - 0.012
        add_box_bottom(
            bm,
            0.0,
            front_edge_y,
            z0 + step_h - 0.032,
            wx - 0.24,
            0.032,
            0.032,
            bevel=0.006,
            mat_idx=0,
        )

    # Flanking concrete cheek curbs
    for sx in (-wx * 0.5 + 0.08, wx * 0.5 - 0.08):
        add_box_bottom(bm, sx, 0.0, 0.0, 0.16, dy, hz + 0.06, bevel=0.008, mat_idx=0)

    # 2. Twin welded steel pipe handrails anchored on both cheek curbs (sx = +/- 1.42)
    top_y0, bot_y1 = 0.54, -0.56
    top_z0, bot_z1 = hz + 0.90, hz + 0.44  # slopes down along steps
    rail_len = math.hypot(top_y0 - bot_y1, top_z0 - bot_z1)
    rail_tilt = -math.degrees(math.atan2(top_z0 - bot_z1, top_y0 - bot_y1))

    for sx in (-wx * 0.5 + 0.08, wx * 0.5 - 0.08):
        # 3 vertical steel stanchions + square base anchor plates
        for sy_p, pz_top in (
            (bot_y1 + 0.05, bot_z1 + 0.02),
            (0.0, 0.5 * (top_z0 + bot_z1)),
            (top_y0 - 0.05, top_z0 - 0.02),
        ):
            curb_z = hz + 0.06
            post_h = pz_top - curb_z
            add_box_bottom(bm, sx, sy_p, curb_z, 0.095, 0.095, 0.014, bevel=0.002, mat_idx=1)
            add_cylinder(
                bm, (sx, sy_p, curb_z + post_h * 0.5), 0.018, 0.018, post_h, segments=12, mat_idx=1
            )
        # Top grab rail + parallel mid rail
        for z_off, rad in ((0.0, 0.022), (-0.34, 0.014)):
            add_cylinder(
                bm,
                (sx, 0.5 * (top_y0 + bot_y1), 0.5 * (top_z0 + bot_z1) + z_off),
                rad,
                rad,
                rail_len + 0.08,
                segments=12,
                rot_deg=(90.0 + rail_tilt, 0.0, 0.0),
                mat_idx=1,
            )
        # End cap knuckles
        add_cylinder(
            bm, (sx, bot_y1 - 0.03, bot_z1 - 0.01), 0.024, 0.024, 0.04, segments=10, mat_idx=1
        )

    # 3. Woven coir entrance doormat resting on top step landing
    add_box_bottom(bm, 0.0, 0.42, hz, 1.05, 0.52, 0.020, bevel=0.004, mat_idx=2)

    return build_mesh_object(
        ASSET_ID,
        bm,
        ["SLOT_CONCRETE_AGED", "SLOT_METAL_IRON", "SLOT_WOOD_DESK"],
        uv_scale=0.9,
        smooth_angle_deg=35.0,
    )


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
