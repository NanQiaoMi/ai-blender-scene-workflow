"""Standalone asset builder: prop_enamel_thermos_mug (0.14 x 0.14 x 0.19 m)."""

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
    add_lathe,
    build_mesh_object,
    run_build_and_save,
)

ASSET_ID = "prop_enamel_thermos_mug"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()

    # Classic Chinese cylindrical enamel tea mug body + rolled rim + domed lid + knob
    add_lathe(
        bm,
        [
            (0.052, 0.0),
            (0.056, 0.008),
            (0.056, 0.138),
            (0.062, 0.146),
            (0.056, 0.150),
            (0.052, 0.146),
            (0.052, 0.012),
        ],
        segments=24,
        close_bottom=True,
        mat_idx=0,
    )
    # Domed lid + knob on top (z = 0.148 .. 0.190)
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

    # Curved C-shaped enamel strap handle on +X side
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

    return build_mesh_object(ASSET_ID, bm, ["SLOT_METAL_IRON"], uv_scale=4.0, smooth_angle_deg=35.0)


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
