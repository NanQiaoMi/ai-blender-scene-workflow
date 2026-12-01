"""Standalone asset builder: site_courtyard_terrain (county basin floor, street grid & courtyard).

Upgraded for the mountainous-basin small county town (`山区洼地中的小县城`):
- Vast 640 x 640 m continuous valley-floor meadow skirt meeting the 360-deg mountain basin;
- Properly aligned east-west main county street (`红星路`, world y in [-32.0, -24.8]) with
  beveled north & south raised sidewalks, subtle dashed road centerline & school-gate zebra
  crosswalk stripes;
- Connecting west cross-avenue, east lane, and southern town backstreet forming a real
  mountain-county street grid;
- Weathered concrete schoolyard paving slabs + painted basketball half-court lines.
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

ASSET_ID = "site_courtyard_terrain"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    # Terrain root is placed at world (-8.0, -3.0, -0.45):
    #   local z = 0.400 -> world z = -0.050 (courtyard paving & raised sidewalk top)
    #   local z = 0.370 -> world z = -0.080 (asphalt county street roadway top)
    #   local z = 0.320 -> world z = -0.130 (outer valley-floor grass meadow)
    bm = bmesh.new()

    # 1. Vast 640 x 640 m valley-floor grassy meadow skirt (SLOT_FOLIAGE_LEAF = 1 -> solid grass)
    add_box_bottom(bm, 0.0, 0.0, -0.08, 640.0, 640.0, 0.40, mat_idx=1)

    # 2. Main east-west county street (`红星路`, world y in [-32.0, -24.8] -> local y = -25.4)
    add_box_bottom(bm, 0.0, -25.4, 0.32, 260.0, 7.2, 0.05, mat_idx=0)
    # Raised north sidewalk (world y in [-24.8, -20.4] -> local y = -19.6)
    add_box_bottom(bm, 0.0, -19.6, 0.32, 260.0, 4.4, 0.085, bevel=0.012, mat_idx=0)
    # Raised south sidewalk (world y in [-35.2, -32.0] -> local y = -30.6)
    add_box_bottom(bm, 0.0, -30.6, 0.32, 260.0, 3.2, 0.085, bevel=0.012, mat_idx=0)

    # Subtle weathered white dashed road centerline along main county street
    for di in range(-18, 19):
        cx_line = di * 6.5
        if abs(cx_line - (-1.2)) < 3.6:
            continue
        add_box_bottom(bm, cx_line, -25.4, 0.371, 3.0, 0.11, 0.004, mat_idx=2)

    # School-gate zebra crosswalk stripes in front of main iron gate (world x=-9.2 -> local x=-1.2)
    for zi in range(6):
        zy = -28.0 + zi * 1.04
        add_box_bottom(bm, -1.2, zy, 0.371, 2.8, 0.44, 0.004, mat_idx=2)

    # 3. Connecting county town cross-streets & southern back-avenue (clear of all buildings)
    # West cross-avenue (world x in [-41.2, -36.0] -> local x = -30.6, along T-junction)
    add_box_bottom(bm, -30.6, -24.0, 0.315, 5.2, 160.0, 0.052, mat_idx=0)
    # East side-alley (world x in [11.2, 15.6] -> local x = +21.4, runs cleanly east of school wall)
    add_box_bottom(bm, 21.4, -22.0, 0.315, 4.4, 150.0, 0.052, mat_idx=0)
    # Parallel southern town backstreet (world y in [-52.0, -46.0] -> local y = -46.0)
    add_box_bottom(bm, 0.0, -46.0, 0.315, 220.0, 6.0, 0.052, mat_idx=0)

    # 4. Main schoolyard concrete paving slab (world x in [-26, +10.2], y in [-20.5, +15.5])
    # Centered locally around (0.0, 0.5) spanning 38 x 37 m
    add_box_bottom(bm, 0.0, 0.5, 0.0, 38.0, 37.0, 0.37, mat_idx=0)
    for ix in range(-4, 5):
        for iy in range(-4, 5):
            add_box_bottom(
                bm,
                ix * 4.2,
                0.5 + iy * 4.1,
                0.37,
                4.16,
                4.06,
                0.03,
                bevel=0.006,
                mat_idx=0,
            )

    # 5. Crisp painted white basketball half-court boundary lines (SLOT_WALL_PLASTER = 2)
    cx, cy = -10.5, -10.0
    add_box_bottom(bm, cx, cy - 5.5, 0.401, 11.0, 0.09, 0.004, mat_idx=2)
    add_box_bottom(bm, cx, cy + 5.5, 0.401, 11.0, 0.09, 0.004, mat_idx=2)
    add_box_bottom(bm, cx - 5.5, cy, 0.401, 0.09, 11.0, 0.004, mat_idx=2)
    add_box_bottom(bm, cx + 5.5, cy, 0.401, 0.09, 11.0, 0.004, mat_idx=2)

    return build_mesh_object(
        ASSET_ID,
        bm,
        ["SLOT_CONCRETE_AGED", "SLOT_FOLIAGE_LEAF", "SLOT_WALL_PLASTER"],
        uv_scale=0.18,
    )


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
