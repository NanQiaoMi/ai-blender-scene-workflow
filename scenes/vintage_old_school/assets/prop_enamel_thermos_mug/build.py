"""Standalone asset builder: prop_enamel_thermos_mug (0.34 x 0.16 x 0.34 m).

Authentic 1980s Chinese teacher lectern tea set:
- Cream enamel tea mug with dark-blue rim ring, domed lid & C-strap handle;
- Tall woven-bamboo thermos flask (竹壳暖水瓶) standing beside the mug with red cork
  stopper, metal pouring collar, and bamboo bail handle.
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
    add_cylinder,
    add_lathe,
    build_mesh_object,
    run_build_and_save,
)

ASSET_ID = "prop_enamel_thermos_mug"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()

    # 1. Cream enamel tea mug at (0, 0, 0) with dark-blue rim ring (mat 0 cream, mat 1 rim)
    add_lathe(
        bm,
        [
            (0.052, 0.0),
            (0.056, 0.008),
            (0.056, 0.136),
            (0.052, 0.136),
            (0.052, 0.012),
        ],
        segments=24,
        close_bottom=True,
        mat_idx=0,
    )
    add_lathe(
        bm,
        [
            (0.056, 0.136),
            (0.062, 0.146),
            (0.056, 0.150),
            (0.052, 0.146),
            (0.052, 0.136),
        ],
        segments=24,
        mat_idx=1,
    )
    # Domed lid + knob on top
    add_lathe(
        bm,
        [
            (0.060, 0.148),
            (0.058, 0.158),
            (0.036, 0.168),
            (0.010, 0.172),
            (0.014, 0.184),
            (0.011, 0.190),
        ],
        segments=24,
        close_top=True,
        mat_idx=0,
    )
    for i in range(9):
        t = i / 8.0
        ang = math.radians(-78.0 + 156.0 * t)
        hx = 0.056 + 0.032 * math.cos(ang)
        hz = 0.078 + 0.044 * math.sin(ang)
        add_box(
            bm,
            (hx, 0.0, hz),
            (0.012, 0.018, 0.018),
            rot_deg=(0.0, math.degrees(ang), 0.0),
            bevel=0.002,
            mat_idx=0,
        )

    # 2. Classic 1980s woven-bamboo thermos flask (竹壳暖水瓶, h=0.34m) at x = -0.17, y = +0.02
    tx, ty = -0.17, 0.02
    add_lathe(
        bm,
        [
            (0.068, 0.0),
            (0.072, 0.022),
            (0.070, 0.235),
            (0.052, 0.275),
            (0.036, 0.295),
        ],
        segments=24,
        center=(tx, ty, 0.0),
        close_bottom=True,
        mat_idx=2,  # bamboo woven shell
    )
    # Metal pouring collar & shoulder ring (mat 4 = metal) + red cork stopper (mat 3)
    add_cylinder(bm, (tx, ty, 0.298), 0.040, 0.044, 0.022, segments=20, mat_idx=4)
    add_cylinder(bm, (tx, ty, 0.322), 0.026, 0.030, 0.034, segments=16, mat_idx=3)
    # Bamboo thermos handle on -X side
    for i in range(7):
        t = i / 6.0
        ang = math.radians(-70.0 + 140.0 * t)
        hx = tx - 0.070 - 0.034 * math.cos(ang)
        hz = 0.145 + 0.075 * math.sin(ang)
        add_box(
            bm,
            (hx, ty, hz),
            (0.012, 0.018, 0.024),
            rot_deg=(0.0, -math.degrees(ang), 0.0),
            bevel=0.002,
            mat_idx=2,
        )

    return build_mesh_object(
        ASSET_ID,
        bm,
        [
            "SLOT_WALL_PLASTER",
            "SLOT_CHALKBOARD",
            "SLOT_WOOD_DESK",
            "SLOT_FABRIC_CURTAIN",
            "SLOT_METAL_IRON",
        ],
        uv_scale=3.0,
        smooth_angle_deg=35.0,
    )


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
