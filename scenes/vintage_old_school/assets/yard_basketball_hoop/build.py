"""Standalone asset builder: yard_basketball_hoop (1.80 x 1.65 x 3.65 m)."""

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
    build_mesh_object,
    run_build_and_save,
)

ASSET_ID = "yard_basketball_hoop"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()

    # Heavy concrete base footing & steel gooseneck support post (SLOT_METAL_IRON = index 0)
    add_box_bottom(bm, 0.0, 0.52, 0.0, 0.56, 0.56, 0.24, bevel=0.01, mat_idx=0)
    add_cylinder(bm, (0.0, 0.52, 1.72), 0.075, 0.068, 3.15, segments=14, mat_idx=0)
    # Forward overhang arm & diagonal support brace
    add_box_bottom(bm, 0.0, 0.05, 3.18, 0.11, 1.05, 0.11, bevel=0.005, mat_idx=0)
    add_box(bm, (0.0, 0.18, 2.72), (0.06, 0.95, 0.06), rot_deg=(48.0, 0.0, 0.0), mat_idx=0)

    # Framed wooden plank backboard (1.80 x 1.05 m, z = 2.60 .. 3.65, SLOT_WOOD_DESK = index 1)
    add_box_bottom(bm, 0.0, -0.46, 2.60, 1.80, 0.048, 1.05, bevel=0.006, mat_idx=1)

    # Steel rim hoop (radius = 0.23 m at z = 2.95) & tapered cord net strands
    rim_y, rim_z, rim_r = -0.74, 2.95, 0.23
    segs = 18
    for i in range(segs):
        a0 = (2.0 * math.pi * i) / segs
        a1 = (2.0 * math.pi * (i + 1)) / segs
        am = 0.5 * (a0 + a1)
        add_box(
            bm,
            (rim_r * math.cos(am), rim_y + rim_r * math.sin(am), rim_z),
            (0.022, rim_r * abs(a1 - a0) * 1.15, 0.022),
            rot_deg=(0.0, 0.0, math.degrees(am)),
            mat_idx=0,
        )
        # Hanging net cord strand tapering inward
        if i % 2 == 0:
            add_cylinder(
                bm,
                (rim_r * 0.82 * math.cos(am), rim_y + rim_r * 0.82 * math.sin(am), rim_z - 0.22),
                0.005,
                0.005,
                0.42,
                segments=6,
                mat_idx=0,
            )

    return build_mesh_object(ASSET_ID, bm, ["SLOT_METAL_IRON", "SLOT_WOOD_DESK"], uv_scale=1.0)


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
