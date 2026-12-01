"""Standalone asset builder: yard_vintage_bicycle (0.58 x 1.78 x 1.05 m).

Detailed 1980s Flying Pigeon 28-inch bicycle with front/rear curved mudguard fenders,
front wire handlebar basket, chrome handlebar bell & headlamp, chain guard, leather saddle,
and a strapped canvas schoolbag/parcel on the rear carrier rack.
"""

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
    add_pivot_empty,
    build_mesh_object,
    run_build_and_save,
)

ASSET_ID = "yard_vintage_bicycle"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def _add_spoked_wheel(bm: bmesh.types.BMesh, cy: float, cz: float, radius: float = 0.34) -> None:
    """Build a 28-inch vintage bicycle tire rim, hub, 12 thin spokes & curved mudguard fender."""
    segs = 24
    for i in range(segs):
        a0 = (2.0 * math.pi * i) / segs
        a1 = (2.0 * math.pi * (i + 1)) / segs
        am = 0.5 * (a0 + a1)
        seg_len = radius * abs(a1 - a0) * 1.08
        add_box(
            bm,
            (0.0, cy + radius * math.cos(am), cz + radius * math.sin(am)),
            (0.034, seg_len, 0.036),
            rot_deg=(math.degrees(am) + 90.0, 0.0, 0.0),
            mat_idx=0,
        )
    # Upper curved steel mudguard fender (top 140 deg arc)
    fender_r = radius + 0.032
    for fi in range(10):
        a0 = math.radians(22.0 + fi * 13.6)
        a1 = math.radians(22.0 + (fi + 1) * 13.6)
        am = 0.5 * (a0 + a1)
        add_box(
            bm,
            (0.0, cy + fender_r * math.cos(am), cz + fender_r * math.sin(am)),
            (0.056, fender_r * abs(a1 - a0) * 1.08, 0.012),
            rot_deg=(math.degrees(am) + 90.0, 0.0, 0.0),
            mat_idx=0,
        )
    add_cylinder(
        bm, (0.0, cy, cz), 0.018, 0.018, 0.09, segments=10, rot_deg=(0.0, 90.0, 0.0), mat_idx=0
    )
    for i in range(6):
        ang = i * 30.0
        add_cylinder(
            bm,
            (0.0, cy, cz),
            0.003,
            0.003,
            radius * 1.94,
            segments=6,
            rot_deg=(ang, 0.0, 0.0),
            mat_idx=0,
        )


def build() -> bpy.types.Object:
    bm = bmesh.new()
    wheel_r = 0.34

    # 1. Front (+Y = +0.54) and Rear (-Y = -0.54) spoked wheels + curved mudguards
    _add_spoked_wheel(bm, 0.54, wheel_r, wheel_r)
    _add_spoked_wheel(bm, -0.54, wheel_r, wheel_r)

    # 2. Classic 28-inch Flying Pigeon double-bar steel diamond frame + chain guard
    add_cylinder(
        bm, (0.0, 0.05, 0.78), 0.015, 0.015, 0.62, segments=10, rot_deg=(90.0, 0.0, 0.0), mat_idx=0
    )
    add_cylinder(
        bm, (0.0, 0.05, 0.71), 0.013, 0.013, 0.62, segments=10, rot_deg=(90.0, 0.0, 0.0), mat_idx=0
    )
    add_cylinder(
        bm, (0.0, -0.18, 0.58), 0.015, 0.015, 0.56, segments=10, rot_deg=(16.0, 0.0, 0.0), mat_idx=0
    )
    add_cylinder(
        bm, (0.0, 0.14, 0.56), 0.015, 0.015, 0.62, segments=10, rot_deg=(-48.0, 0.0, 0.0), mat_idx=0
    )
    add_cylinder(
        bm, (0.0, 0.43, 0.62), 0.016, 0.016, 0.66, segments=10, rot_deg=(-18.0, 0.0, 0.0), mat_idx=0
    )
    # Chainstay & stamped sheet-metal chain guard
    add_cylinder(
        bm, (0.0, -0.34, 0.36), 0.011, 0.011, 0.44, segments=8, rot_deg=(88.0, 0.0, 0.0), mat_idx=0
    )
    add_box_bottom(bm, 0.032, -0.31, 0.28, 0.024, 0.48, 0.11, bevel=0.006, mat_idx=0)
    add_cylinder(
        bm, (0.0, -0.38, 0.56), 0.011, 0.011, 0.52, segments=8, rot_deg=(-42.0, 0.0, 0.0), mat_idx=0
    )

    # 3. Rear luggage rack + strapped student parcel/satchel (SLOT_WOOD_DESK = 1)
    add_box_bottom(bm, 0.0, -0.54, 0.72, 0.16, 0.44, 0.018, bevel=0.003, mat_idx=0)
    add_box_bottom(bm, 0.0, -0.54, 0.74, 0.18, 0.28, 0.10, bevel=0.012, mat_idx=1)

    # 4. Sprung leather saddle, handlebars, front wire basket, bell & headlamp
    add_box_bottom(bm, 0.0, -0.22, 0.87, 0.17, 0.24, 0.055, bevel=0.014, mat_idx=1)
    add_cylinder(
        bm, (0.0, 0.38, 0.97), 0.013, 0.013, 0.54, segments=10, rot_deg=(0.0, 90.0, 0.0), mat_idx=0
    )
    # Chrome handlebar bell & dynamo front headlamp
    add_cylinder(bm, (0.14, 0.39, 0.995), 0.022, 0.016, 0.022, segments=10, mat_idx=0)
    add_cylinder(
        bm, (0.0, 0.49, 0.83), 0.032, 0.026, 0.068, segments=10, rot_deg=(90.0, 0.0, 0.0), mat_idx=0
    )
    # Front wire handlebar basket (0.28 x 0.22 x 0.18 m at y = +0.58, z = 0.76..0.94)
    bx, by, bz, bw, bd, bh = 0.0, 0.58, 0.76, 0.28, 0.22, 0.18
    add_box_bottom(bm, bx, by, bz, bw, bd, 0.012, mat_idx=0)
    for rx_m in (-bw * 0.5, bw * 0.5):
        add_box_bottom(bm, rx_m, by, bz + bh - 0.012, 0.012, bd, 0.014, mat_idx=0)
        for ry_p in (-bd * 0.45, 0.0, bd * 0.45):
            add_box_bottom(bm, rx_m, by + ry_p, bz, 0.010, 0.010, bh, mat_idx=0)
    for ry_m in (by - bd * 0.5, by + bd * 0.5):
        add_box_bottom(bm, bx, ry_m, bz + bh - 0.012, bw, 0.012, 0.014, mat_idx=0)
        for rx_p in (-bw * 0.36, 0.0, bw * 0.36):
            add_box_bottom(bm, rx_p, ry_m, bz, 0.010, 0.010, bh, mat_idx=0)

    obj = build_mesh_object(ASSET_ID, bm, ["SLOT_METAL_IRON", "SLOT_WOOD_DESK"], uv_scale=2.0)
    add_pivot_empty("PIVOT_BIKE_HANDLE", (0.0, 0.45, 0.92), parent=obj, axis_display_size=0.08)
    return obj


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
