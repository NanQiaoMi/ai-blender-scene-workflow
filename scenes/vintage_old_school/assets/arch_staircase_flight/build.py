"""Standalone asset builder: arch_staircase_flight (2.40 x 3.20 x 3.60 m)."""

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

ASSET_ID = "arch_staircase_flight"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()
    wx, dy, hz = 2.40, 3.20, 3.60

    # Lower flight (10 risers climbing along +Y from z=0 to z=1.80) + half-landing + upper return
    num_steps = 12
    step_d = 2.30 / num_steps
    step_h = 2.04 / num_steps

    for i in range(num_steps):
        sy = -dy * 0.5 + (i + 0.5) * step_d
        sz = i * step_h
        # Concrete stair carriage riser (SLOT_CONCRETE_AGED = index 1)
        add_box_bottom(
            bm, 0.0, sy, max(0.0, sz - 0.18), wx, step_d + 0.02, step_h + 0.18, mat_idx=1
        )
        # Terrazzo step tread with crisp nosing overhang (SLOT_TERRAZZO_FLOOR = index 0)
        add_box_bottom(
            bm,
            0.0,
            sy - 0.012,
            sz + step_h - 0.032,
            wx,
            step_d + 0.028,
            0.032,
            bevel=0.003,
            mat_idx=0,
        )

    # Elevated half-landing slab at far +Y end (y = +0.70 .. +1.60, z = 1.88 .. 2.08)
    add_box_bottom(bm, 0.0, 1.15, 1.88, wx, 0.90, 0.17, mat_idx=1)
    add_box_bottom(bm, 0.0, 1.15, 2.05, wx, 0.90, 0.035, bevel=0.003, mat_idx=0)

    # Upper return flight stub climbing along -Y on right half toward L2 (z = 2.08 .. 3.60)
    for i in range(8):
        sy = 0.65 - (i + 0.5) * 0.24
        sz = 2.08 + i * 0.19
        add_box_bottom(bm, wx * 0.25, sy, sz - 0.12, wx * 0.48, 0.26, 0.28, mat_idx=1)
        add_box_bottom(bm, wx * 0.25, sy, sz + 0.16, wx * 0.48, 0.27, 0.03, bevel=0.003, mat_idx=0)

    # Stairwell end parapet wall behind landing
    add_box_bottom(bm, 0.0, dy * 0.5 - 0.08, 0.0, wx, 0.16, hz, mat_idx=1)

    return build_mesh_object(
        ASSET_ID, bm, ["SLOT_TERRAZZO_FLOOR", "SLOT_CONCRETE_AGED"], uv_scale=0.6
    )


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
