"""Standalone asset builder: ext_facade_east_l2_wall (0.24 x 12.24 x 3.60 m).

Placed at world (6.12, 1.20, 3.60) — upgraded to seal the entire upper/east/north shell of the
main school building so orbiting 360 degrees never reveals hollow rooms or open back walls:
- L2 east corridor brick wall with 5 glazed multi-pane vintage green windows, sills & lintels;
- L2 structural floor slab (with stairwell cutout), L2 interior classroom/corridor wall & ceiling;
- Full two-story NORTH back facade (world Y = +7.32, X = -3.80 .. +6.20, Z = 0.0 .. 7.20) with
  recessed multi-pane windows on the classroom side and a clean opening for the stairwell window.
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

ASSET_ID = "ext_facade_east_l2_wall"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()
    wx, dy, hz = 0.24, 12.24, 3.60
    sill_z, head_z = 0.95, 2.75

    # 1. East L2 corridor brick facade (local x = 0, y = -6.12 .. +6.12, z = 0 .. 3.60)
    add_box_bottom(bm, 0.0, 0.0, 0.0, wx, dy, sill_z, mat_idx=0)
    add_box_bottom(bm, 0.0, 0.0, head_z, wx, dy, hz - head_z, mat_idx=0)
    # Concrete belt course & eaves cornice on east face (+X)
    add_box_bottom(bm, wx * 0.5 + 0.03, 0.0, -0.10, 0.07, dy + 0.12, 0.20, bevel=0.006, mat_idx=1)
    add_box_bottom(
        bm, wx * 0.5 + 0.04, 0.0, hz - 0.22, 0.09, dy + 0.16, 0.22, bevel=0.006, mat_idx=1
    )

    for i in range(6):
        py = -6.0 + i * 2.40
        pw = 0.42 if i in (0, 5) else 0.56
        pc = py + (0.09 if i == 0 else (-0.09 if i == 5 else 0.0))
        add_box_bottom(bm, 0.0, pc, sill_z, wx, pw, head_z - sill_z, mat_idx=0)
        # Exterior brick pilaster rib
        add_box_bottom(bm, wx * 0.5 + 0.03, pc, 0.0, 0.06, 0.32, hz, bevel=0.006, mat_idx=0)

    # 5 glazed multi-pane L2 east corridor windows (mullions + sills + lintels + glass)
    win_h = head_z - sill_z
    for i in range(5):
        wy = -4.80 + i * 2.40
        ow = 1.84
        # Concrete sill & lintel
        add_box_bottom(
            bm, wx * 0.5 + 0.05, wy, sill_z - 0.10, 0.13, ow + 0.14, 0.11, bevel=0.005, mat_idx=1
        )
        add_box_bottom(
            bm, wx * 0.5 + 0.03, wy, head_z, 0.08, ow + 0.18, 0.13, bevel=0.005, mat_idx=1
        )
        # Glass pane (SLOT_GLASS_CLEAR = 3)
        add_box_bottom(bm, 0.0, wy, sill_z, 0.015, ow, win_h, mat_idx=3)
        # Outer frame & vertical/horizontal vintage green mullions (SLOT_DADO_GREEN = 2)
        for dy_m in (-ow * 0.5 + 0.025, -ow * 0.25, 0.0, ow * 0.25, ow * 0.5 - 0.025):
            add_box_bottom(bm, 0.0, wy + dy_m, sill_z, 0.075, 0.045, win_h, mat_idx=2)
        for dz_m in (0.02, 0.48, 0.96, 1.38, win_h - 0.04):
            add_box_bottom(bm, 0.0, wy, sill_z + dz_m, 0.075, ow, 0.045, mat_idx=2)

    # 2. L2 structural floor slab, interior partition, and ceiling slab (no hollow upper story!)
    # Local origin is world (6.12, 1.20, 3.60), so main building spans local x = -9.84 .. 0.00
    # L2 classroom floor slab: x = -9.84..-2.52 (w=7.32, cx=-6.18), full y = -6.12..+6.12
    add_box_bottom(bm, -6.18, 0.0, -0.10, 7.32, dy, 0.18, mat_idx=1)
    # L2 corridor floor slab: x = -2.52..0.00, y = -6.12..+3.40 (leaves stairwell shaft open)
    add_box_bottom(bm, -1.26, -1.36, -0.10, 2.52, 9.52, 0.18, mat_idx=1)
    # L2 interior classroom/corridor dividing wall at x = -2.52 (world X = 3.60)
    add_box_bottom(bm, -2.52, -0.60, 0.08, 0.22, 10.90, hz - 0.24, mat_idx=4)
    # L2 full ceiling slab sealing below the pitched roof (z = 3.44 .. 3.60)
    add_box_bottom(bm, -4.92, 0.0, hz - 0.16, 9.84, dy, 0.16, mat_idx=4)

    # 3. Full two-story NORTH back facade (world Y = +7.32 -> local y = +6.12, z = -3.60 .. +3.60)
    # Spans local x = -9.92 .. +0.12 (width 10.04, center -4.90)
    ny = 6.12
    # Left classroom north wall (x = -9.92 .. -2.52, width 7.40, center -6.22, full height 7.20m)
    add_box_bottom(bm, -6.22, ny, -3.60, 7.40, 0.24, 7.20, mat_idx=0)
    # Right stairwell north wall with opening for stairwell window:
    # world X=3.94..5.66 (local x=-2.18..-0.46), world Z=2.35..4.35 (local z=-1.25..+0.75)
    add_box_bottom(bm, -1.20, ny, -3.60, 2.64, 0.24, 2.35, mat_idx=0)  # below stairwell window
    add_box_bottom(bm, -1.20, ny, 0.75, 2.64, 0.24, 2.85, mat_idx=0)  # above stairwell window
    add_box_bottom(bm, -2.35, ny, -1.25, 0.34, 0.24, 2.00, mat_idx=0)  # left of stairwell window
    add_box_bottom(bm, -0.17, ny, -1.25, 0.58, 0.24, 2.00, mat_idx=0)  # right of stairwell window

    # North facade concrete belt course, eaves cornice & pilasters facing +Y
    add_box_bottom(bm, -4.90, ny + 0.15, -0.12, 10.14, 0.07, 0.20, bevel=0.006, mat_idx=1)
    add_box_bottom(bm, -4.90, ny + 0.16, 3.38, 10.18, 0.09, 0.22, bevel=0.006, mat_idx=1)
    for px in (-9.74, -6.55, -3.25, -0.08):
        add_box_bottom(bm, px, ny + 0.15, -3.60, 0.36, 0.06, 7.20, bevel=0.006, mat_idx=0)

    # Recessed multi-pane north windows on classroom bays (2 bays x 2 floors)
    for floor_z in (-2.65, 0.95):
        for wx_c in (-8.14, -4.90):
            ow, oh = 1.68, 1.72
            add_box_bottom(
                bm, wx_c, ny + 0.18, floor_z - 0.10, ow + 0.16, 0.13, 0.11, bevel=0.005, mat_idx=1
            )
            add_box_bottom(
                bm, wx_c, ny + 0.15, floor_z + oh, ow + 0.20, 0.07, 0.14, bevel=0.005, mat_idx=1
            )
            add_box_bottom(bm, wx_c, ny + 0.122, floor_z, ow, 0.012, oh, mat_idx=5)
            add_box_bottom(bm, wx_c, ny + 0.140, floor_z, ow, 0.012, oh, mat_idx=3)
            for dx_m in (-0.82, -0.41, 0.0, 0.41, 0.82):
                add_box_bottom(bm, wx_c + dx_m, ny + 0.155, floor_z, 0.042, 0.045, oh, mat_idx=2)
            for dz_m in (0.02, 0.45, 0.90, 1.32, oh - 0.04):
                add_box_bottom(bm, wx_c, ny + 0.155, floor_z + dz_m, ow, 0.045, 0.042, mat_idx=2)

    # Seal L1 north-west utility bay gap (world X=-3.72 -> local x=-9.84,
    # world Y=4.80..7.32 -> local y=3.60..6.12, L1 z=-3.60..0.0)
    add_box_bottom(bm, -9.84, 4.86, -3.60, 0.24, 2.52, 3.60, mat_idx=0)

    return build_mesh_object(
        ASSET_ID,
        bm,
        [
            "SLOT_BRICK_RED",
            "SLOT_CONCRETE_AGED",
            "SLOT_DADO_GREEN",
            "SLOT_GLASS_CLEAR",
            "SLOT_WALL_PLASTER",
            "SLOT_CHALKBOARD",
        ],
        uv_scale=0.5,
    )


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
