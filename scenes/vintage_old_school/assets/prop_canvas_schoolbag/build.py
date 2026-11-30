"""Standalone asset builder: prop_canvas_schoolbag (0.14 x 0.28 x 0.36 m)."""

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
    build_mesh_object,
    run_build_and_save,
)

ASSET_ID = "prop_canvas_schoolbag"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()
    wx, dy, _hz = 0.14, 0.28, 0.36

    # Softly beveled vintage olive canvas satchel body (z = 0.00 .. 0.26)
    add_box_bottom(
        bm, 0.0, 0.0, 0.0, wx * 0.85, dy, 0.255, bevel=0.018, bevel_segments=2, mat_idx=0
    )

    # Overhanging curved front flap on +X face + twin canvas straps & buckle tabs
    add_box_bottom(
        bm,
        0.022,
        0.0,
        0.105,
        wx * 0.72,
        dy + 0.012,
        0.155,
        bevel=0.014,
        bevel_segments=2,
        mat_idx=0,
    )
    for sy in (-0.078, 0.078):
        add_box_bottom(bm, wx * 0.50, sy, 0.065, 0.014, 0.028, 0.185, bevel=0.003, mat_idx=0)
        add_box_bottom(bm, wx * 0.54, sy, 0.088, 0.016, 0.036, 0.024, bevel=0.002, mat_idx=0)

    # Arched canvas shoulder strap loop rising to hook at z = 0.36
    segs = 10
    for i in range(segs):
        t = i / (segs - 1)
        ang = math.radians(-85.0 + 170.0 * t)
        sy = 0.135 * math.sin(ang)
        sz = 0.245 + 0.112 * math.cos(ang)
        add_box(
            bm,
            (0.0, sy, sz),
            (0.036, 0.026, 0.012),
            rot_deg=(math.degrees(ang), 0.0, 0.0),
            bevel=0.002,
            mat_idx=0,
        )

    return build_mesh_object(
        ASSET_ID, bm, ["SLOT_FABRIC_CURTAIN"], uv_scale=2.5, smooth_angle_deg=35.0
    )


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
