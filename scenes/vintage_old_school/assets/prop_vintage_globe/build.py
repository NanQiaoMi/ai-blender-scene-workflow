"""Standalone asset builder: prop_vintage_globe (0.36 x 0.36 x 0.48 m)."""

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
    add_cylinder,
    add_lathe,
    add_pivot_empty,
    add_sphere,
    build_mesh_object,
    run_build_and_save,
)

ASSET_ID = "prop_vintage_globe"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm_stand = bmesh.new()

    # Turned stepped circular wooden base (z = 0.00 .. 0.095)
    add_lathe(
        bm_stand,
        [
            (0.095, 0.0),
            (0.095, 0.016),
            (0.082, 0.028),
            (0.068, 0.038),
            (0.024, 0.056),
            (0.018, 0.088),
            (0.028, 0.098),
        ],
        segments=24,
        close_bottom=True,
        close_top=True,
        mat_idx=0,
    )

    # Curved semi-circular brass meridian arc cradling the tilted sphere
    center_z = 0.285
    arc_r = 0.172
    segs = 18
    for i in range(segs):
        a0 = math.radians(-115.0 + (230.0 * i) / segs)
        a1 = math.radians(-115.0 + (230.0 * (i + 1)) / segs)
        am = 0.5 * (a0 + a1)
        seg_len = arc_r * abs(a1 - a0) * 1.1
        px = arc_r * math.sin(am)
        pz = center_z + arc_r * math.cos(am)
        add_box(
            bm_stand,
            (px, 0.0, pz),
            (0.014, 0.016, seg_len),
            rot_deg=(0.0, math.degrees(am) + 90.0, 0.0),
            mat_idx=0,
        )

    # Axis spindle tilted 23.5 deg
    add_cylinder(
        bm_stand,
        (0.0, 0.0, center_z),
        0.006,
        0.006,
        0.345,
        segments=10,
        rot_deg=(0.0, 23.5, 0.0),
        mat_idx=0,
    )

    stand_obj = build_mesh_object(ASSET_ID, bm_stand, ["SLOT_WOOD_DESK"], uv_scale=2.5)
    pivot = add_pivot_empty(
        "PIVOT_GLOBE_SPIN", (0.0, 0.0, center_z), parent=stand_obj, axis_display_size=0.08
    )

    bm_sphere = bmesh.new()
    add_sphere(bm_sphere, (0.0, 0.0, 0.0), 0.155, u_segments=28, v_segments=18, mat_idx=0)
    # Subtle equatorial seam ring
    add_cylinder(bm_sphere, (0.0, 0.0, 0.0), 0.158, 0.158, 0.008, segments=28, mat_idx=0)
    sphere_obj = build_mesh_object(
        f"{ASSET_ID}_Sphere", bm_sphere, ["SLOT_WOOD_DESK"], uv_scale=2.0, smooth_angle_deg=40.0
    )
    sphere_obj.rotation_euler = (0.0, math.radians(23.5), 0.0)
    sphere_obj.parent = pivot
    return stand_obj


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
