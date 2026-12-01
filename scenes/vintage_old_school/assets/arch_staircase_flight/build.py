"""Standalone asset builder: arch_staircase_flight (2.40 x 3.20 x 3.60 m).

Upgraded with full 3D stairwell architectural enclosure (left/right green-dado plaster walls,
tall sunlit multi-pane north landing window, ceiling slab) so there is zero void behind the stairs!
"""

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
    wx, dy, _hz = 2.40, 3.20, 3.60
    wall_t = 0.20

    # 1. Lower flight on left half (-X, width 1.12m): 12 risers climbing +Y from z=0 to z=2.04
    num_steps = 12
    step_d = 2.25 / num_steps
    step_h = 2.04 / num_steps
    flight_w = wx * 0.48
    for i in range(num_steps):
        sy = -dy * 0.5 + (i + 0.5) * step_d
        sz = i * step_h
        add_box_bottom(
            bm,
            -wx * 0.25,
            sy,
            max(0.0, sz - 0.18),
            flight_w,
            step_d + 0.02,
            step_h + 0.18,
            mat_idx=1,
        )
        add_box_bottom(
            bm,
            -wx * 0.25,
            sy - 0.012,
            sz + step_h - 0.032,
            flight_w,
            step_d + 0.028,
            0.032,
            bevel=0.003,
            mat_idx=0,
        )

    # 2. Elevated half-landing slab at far +Y end (y = +0.65 .. +1.60, z = 1.88 .. 2.08)
    add_box_bottom(bm, 0.0, 1.12, 1.88, wx, 0.96, 0.17, mat_idx=1)
    add_box_bottom(bm, 0.0, 1.12, 2.05, wx, 0.96, 0.035, bevel=0.003, mat_idx=0)

    # 3. Upper return flight on right half (+X, 1.12m wide), climbing -Y to L2 (z = 2.08..3.60)
    for i in range(8):
        sy = 0.62 - (i + 0.5) * 0.24
        sz = 2.08 + i * 0.19
        add_box_bottom(bm, wx * 0.25, sy, sz - 0.12, flight_w, 0.26, 0.28, mat_idx=1)
        add_box_bottom(bm, wx * 0.25, sy, sz + 0.16, flight_w, 0.27, 0.03, bevel=0.003, mat_idx=0)

    # 4. Complete 3D stairwell enclosure walls up to L2 eaves (z = 7.20 m)
    # Left (-X) & right (+X) stairwell side walls
    for sx in (-wx * 0.5 - wall_t * 0.5, wx * 0.5 + wall_t * 0.5):
        add_box_bottom(bm, sx, 0.0, 0.0, wall_t, dy + 0.24, 2.25, mat_idx=3)
        add_box_bottom(bm, sx, 0.0, 2.25, wall_t, dy + 0.24, 4.95, mat_idx=2)

    # Far north landing wall (+Y) with tall sunlit multi-pane stairwell window (z = 2.35 .. 4.35)
    ny = dy * 0.5 + wall_t * 0.5
    add_box_bottom(bm, 0.0, ny, 0.0, wx + 2 * wall_t, wall_t, 2.35, mat_idx=3)
    add_box_bottom(bm, 0.0, ny, 4.35, wx + 2 * wall_t, wall_t, 2.85, mat_idx=2)
    for sx in (-wx * 0.5 + 0.16, wx * 0.5 - 0.16):
        add_box_bottom(bm, sx, ny, 2.35, 0.36, wall_t, 2.00, mat_idx=2)
    # Multi-pane stairwell window mullions & glass (SLOT_GLASS_CLEAR = 4)
    win_w, win_h = wx - 0.68, 2.00
    add_box_bottom(bm, 0.0, ny, 2.35, win_w, 0.01, win_h, mat_idx=4)
    for mx in (-0.42, 0.0, 0.42):
        add_box_bottom(bm, mx, ny, 2.35, 0.035, 0.07, win_h, mat_idx=3)
    for mz in (2.85, 3.35, 3.85):
        add_box_bottom(bm, 0.0, ny, mz, win_w, 0.07, 0.035, mat_idx=3)

    # Stairwell top ceiling slab at L2 ceiling height (z = 7.00 m)
    add_box_bottom(bm, 0.0, 0.0, 7.00, wx + 2 * wall_t, dy + 0.30, 0.20, mat_idx=2)

    return build_mesh_object(
        ASSET_ID,
        bm,
        [
            "SLOT_TERRAZZO_FLOOR",
            "SLOT_CONCRETE_AGED",
            "SLOT_WALL_PLASTER",
            "SLOT_DADO_GREEN",
            "SLOT_GLASS_CLEAR",
        ],
        uv_scale=0.55,
    )


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
