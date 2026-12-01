"""Standalone asset builder: prop_fire_extinguisher_box (0.24 x 0.56 x 0.72 m)."""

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
    add_lathe,
    build_mesh_object,
    run_build_and_save,
)

ASSET_ID = "prop_fire_extinguisher_box"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()
    wx, dy, hz = 0.24, 0.56, 0.72
    wall_t = 0.018

    # Slots:
    # 0 = Fire-engine red enamel cabinet & tank (remapped to fire_box_mat)
    # 1 = Viewing window clear glass (SLOT_GLASS_CLEAR)
    # 2 = Brass fittings, hinges, latch, valve & pressure gauge bezel (remapped to brass_gold_mat)
    # 3 = Black rubber hose & nozzle (remapped to dark_rubber_mat)
    # 4 = White pressure dial face (remapped to enamel_mug_mat)

    # 1. Hollow sheet-metal cabinet shell (back, bottom, top, +/-Y walls) behind window glass
    add_box_bottom(bm, wx * 0.5 - wall_t * 0.5, 0.0, 0.0, wall_t, dy, hz, bevel=0.004, mat_idx=0)
    add_box_bottom(bm, 0.0, 0.0, 0.0, wx, dy, wall_t, bevel=0.004, mat_idx=0)
    add_box_bottom(bm, 0.0, 0.0, hz - wall_t, wx, dy, wall_t, bevel=0.004, mat_idx=0)
    for sy in (-dy * 0.5 + wall_t * 0.5, dy * 0.5 - wall_t * 0.5):
        add_box_bottom(bm, 0.0, sy, wall_t, wx, wall_t, hz - 2.0 * wall_t, bevel=0.004, mat_idx=0)
    # Inner interior shelf dividing extinguisher bay & lower placard apron
    add_box_bottom(bm, 0.01, 0.0, 0.02, wx - 0.05, dy - 0.04, 0.012, mat_idx=0)

    # 2. Hinged front door on -X face with recessed glazed upper viewing window (z = 0.26..0.64)
    dx_door = -wx * 0.5 - 0.007
    # Lower solid apron panel (holds "消火栓 · 119" sign), top header & left/right stiles
    add_box_bottom(bm, dx_door, 0.0, 0.015, 0.014, dy - 0.03, 0.245, bevel=0.003, mat_idx=0)
    add_box_bottom(bm, dx_door, 0.0, 0.640, 0.014, dy - 0.03, 0.065, bevel=0.003, mat_idx=0)
    for sy_rail in (-dy * 0.5 + 0.048, dy * 0.5 - 0.048):
        add_box_bottom(bm, dx_door, sy_rail, 0.260, 0.014, 0.066, 0.380, bevel=0.003, mat_idx=0)

    # Window glass pane is built as a flat-shaded child object below (avoids smooth-normal lensing)

    # Twin brass barrel hinges on +Y edge + chrome/brass recessed turn-latch handle on -Y edge
    for hz_hinge in (0.14, 0.58):
        add_cylinder(
            bm,
            (dx_door - 0.006, dy * 0.5 - 0.016, hz_hinge),
            0.007,
            0.007,
            0.038,
            segments=10,
            mat_idx=2,
        )
    add_box_bottom(bm, dx_door - 0.009, -0.215, 0.32, 0.012, 0.036, 0.11, bevel=0.003, mat_idx=2)
    add_box_bottom(bm, dx_door - 0.018, -0.215, 0.345, 0.014, 0.016, 0.060, bevel=0.002, mat_idx=2)

    # 3. Inside right bay (y = -0.09): Red fire extinguisher tank, brass valve & rubber hose
    ex_x, ex_y = 0.01, -0.09
    add_lathe(
        bm,
        [
            (0.064, 0.032),
            (0.064, 0.340),
            (0.056, 0.385),
            (0.034, 0.415),
            (0.018, 0.425),
            (0.018, 0.448),
        ],
        segments=20,
        center=(ex_x, ex_y, 0.0),
        close_bottom=True,
        close_top=True,
        mat_idx=0,
    )
    # Brass neck collar, squeeze handles, and white-face pressure gauge
    add_cylinder(bm, (ex_x, ex_y, 0.452), 0.021, 0.021, 0.022, segments=14, mat_idx=2)
    add_box(
        bm,
        (ex_x - 0.018, ex_y - 0.026, 0.468),
        (0.042, 0.075, 0.010),
        rot_deg=(12.0, 0.0, 0.0),
        mat_idx=2,
    )
    add_box(bm, (ex_x - 0.018, ex_y - 0.022, 0.446), (0.038, 0.068, 0.009), mat_idx=2)
    add_cylinder(
        bm,
        (ex_x - 0.024, ex_y + 0.004, 0.462),
        0.018,
        0.018,
        0.010,
        segments=14,
        rot_deg=(0.0, 90.0, 0.0),
        mat_idx=2,
    )
    add_cylinder(
        bm,
        (ex_x - 0.028, ex_y + 0.004, 0.462),
        0.013,
        0.013,
        0.005,
        segments=14,
        rot_deg=(0.0, 90.0, 0.0),
        mat_idx=4,
    )
    # Curved black rubber discharge hose + flared nozzle clipped beside tank
    for i in range(6):
        t = i / 5.0
        ang = t * math.pi * 0.65
        hx = ex_x - 0.025 + 0.015 * math.sin(ang)
        hy = ex_y + 0.022 + 0.060 * (1.0 - math.cos(ang))
        hz_h = 0.455 - 0.24 * t
        add_cylinder(
            bm,
            (hx, hy, hz_h),
            0.0085,
            0.0085,
            0.058,
            segments=8,
            rot_deg=(28.0 * (1.0 - t), 0.0, 0.0),
            mat_idx=3,
        )
    add_cylinder(
        bm, (ex_x - 0.024, ex_y + 0.082, 0.175), 0.016, 0.009, 0.075, segments=10, mat_idx=3
    )

    # 4. Inside left bay (y = +0.13): Brass hydrant angle valve wheel + coiled canvas hose reel
    vx, vy = 0.02, 0.14
    add_cylinder(bm, (vx, vy, 0.36), 0.022, 0.022, 0.12, segments=12, mat_idx=2)
    add_cylinder(
        bm,
        (vx - 0.035, vy, 0.41),
        0.048,
        0.048,
        0.014,
        segments=16,
        rot_deg=(0.0, 90.0, 0.0),
        mat_idx=0,
    )
    add_cylinder(
        bm,
        (vx - 0.012, vy, 0.23),
        0.068,
        0.068,
        0.062,
        segments=18,
        rot_deg=(0.0, 90.0, 0.0),
        mat_idx=4,
    )
    add_cylinder(
        bm,
        (vx - 0.014, vy, 0.23),
        0.026,
        0.026,
        0.068,
        segments=14,
        rot_deg=(0.0, 90.0, 0.0),
        mat_idx=2,
    )

    root_obj = build_mesh_object(
        ASSET_ID,
        bm,
        [
            "SLOT_METAL_IRON",
            "SLOT_GLASS_CLEAR",
            "SLOT_WOOD_DESK",
            "SLOT_CONCRETE_AGED",
            "SLOT_WALL_PLASTER",
        ],
        uv_scale=2.0,
        smooth_angle_deg=35.0,
    )

    # Dedicated child decal plaque on lower apron facing -X ("消火栓 · 119")
    sign_bm = bmesh.new()
    add_box_bottom(sign_bm, dx_door - 0.009, 0.0, 0.060, 0.004, 0.390, 0.155, mat_idx=0)
    sign_obj = build_mesh_object(f"{ASSET_ID}_Sign", sign_bm, ["SLOT_METAL_IRON"], uv_scale=1.0)
    sign_obj.parent = root_obj

    # Flat-shaded clear glass window pane (z = 0.26..0.64) so normals stay strictly planar
    glass_bm = bmesh.new()
    add_box_bottom(glass_bm, dx_door + 0.002, 0.0, 0.260, 0.004, 0.400, 0.380, mat_idx=0)
    glass_obj = build_mesh_object(
        f"{ASSET_ID}_Glass",
        glass_bm,
        ["SLOT_GLASS_CLEAR"],
        uv_scale=1.0,
        smooth_angle_deg=None,
    )
    glass_obj.parent = root_obj
    return root_obj


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
