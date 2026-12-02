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

import math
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
    add_box_bottom(bm, 8.0, -25.4, 0.32, 200.0, 7.2, 0.05, mat_idx=0)
    # Raised north sidewalk (world y in [-24.8, -20.4] -> local y = -19.6)
    add_box_bottom(bm, 8.0, -19.6, 0.32, 200.0, 4.4, 0.085, bevel=0.012, mat_idx=0)
    # Raised south sidewalk (world y in [-35.2, -32.0] -> local y = -30.6)
    add_box_bottom(bm, 8.0, -30.6, 0.32, 200.0, 3.2, 0.085, bevel=0.012, mat_idx=0)

    # Subtle weathered white dashed road centerline along main county street
    for di in range(-14, 15):
        cx_line = 8.0 + di * 6.5
        if abs(cx_line - (-1.2)) < 3.6 or abs(cx_line - 65.4) < 4.5:
            continue
        add_box_bottom(bm, cx_line, -25.4, 0.371, 3.0, 0.11, 0.004, mat_idx=2)

    # School-gate zebra crosswalk stripes in front of main iron gate (world x=-9.2 -> local x=-1.2)
    for zi in range(6):
        zy = -28.0 + zi * 1.04
        add_box_bottom(bm, -1.2, zy, 0.371, 2.8, 0.44, 0.004, mat_idx=2)

    # Segmented beveled concrete curbstones & cast-iron storm-drain grates along county street
    for gx in range(-88, 105, 3):
        if (-3.0 <= gx <= 0.6) or (62.5 <= gx <= 68.3):
            continue
        for cy_curb, cy_grate in ((-21.74, -22.02), (-29.06, -28.78)):
            add_box_bottom(bm, float(gx), cy_curb, 0.365, 2.94, 0.16, 0.095, bevel=0.010, mat_idx=0)
            if gx % 12 == 0:
                # Recessed cast-iron roadside storm drain grate frame + 5 slatted bars (mat_idx=4)
                add_box_bottom(bm, float(gx), cy_grate, 0.366, 0.64, 0.34, 0.012, mat_idx=4)
                for b_i in range(-2, 3):
                    add_box_bottom(
                        bm, float(gx) + b_i * 0.11, cy_grate, 0.374, 0.035, 0.30, 0.010, mat_idx=4
                    )

    # Red-brick square tree-pit curbs (`树池`, mat_idx=3) around street sidewalk trees
    for tx_w, ty_w in (
        (-24.0, -22.2),
        (-34.8, -22.2),
        (4.5, -24.2),
        (15.5, -24.2),
        (-14.6, -32.15),
        (15.6, -33.0),
    ):
        px, py = tx_w + 8.0, ty_w + 3.0
        pit_s = 1.24 if ty_w > -28.0 else 1.32
        curb_w = 0.16
        half_p = pit_s * 0.5 - curb_w * 0.5
        add_box_bottom(bm, px, py - half_p, 0.37, pit_s, curb_w, 0.17, bevel=0.008, mat_idx=3)
        add_box_bottom(bm, px, py + half_p, 0.37, pit_s, curb_w, 0.17, bevel=0.008, mat_idx=3)
        add_box_bottom(
            bm, px - half_p, py, 0.37, curb_w, pit_s - curb_w * 1.9, 0.17, bevel=0.008, mat_idx=3
        )
        add_box_bottom(
            bm, px + half_p, py, 0.37, curb_w, pit_s - curb_w * 1.9, 0.17, bevel=0.008, mat_idx=3
        )
        add_box_bottom(
            bm, px, py, 0.37, pit_s - curb_w * 1.9, pit_s - curb_w * 1.9, 0.06, mat_idx=1
        )

    # 3. Connecting county town cross-streets & expanded town avenues (clear of all buildings)
    # West cross-avenue (world x in [-41.2, -36.0] -> local x = -30.6, along T-junction)
    add_box_bottom(bm, -30.6, -4.0, 0.315, 5.2, 118.0, 0.052, mat_idx=0)
    # East side-alley (world x in [11.2, 15.6] -> local x = +21.4, runs cleanly east of school wall)
    add_box_bottom(bm, 21.4, -4.0, 0.315, 4.4, 118.0, 0.052, mat_idx=0)
    # Eastern main cross-avenue (world x in [54.8, 60.0] -> local x = +65.4) serving Coop & Cinema
    add_box_bottom(bm, 65.4, -4.0, 0.315, 5.2, 118.0, 0.052, mat_idx=0)
    # Crosswalk stripes at East Cross-Avenue junction
    for zi in range(6):
        add_box_bottom(bm, 65.4, -28.0 + zi * 1.04, 0.371, 2.8, 0.44, 0.004, mat_idx=2)
    # Parallel southern town backstreet (world y in [-52.0, -46.0] -> local y = -46.0)
    add_box_bottom(bm, 8.0, -46.0, 0.315, 196.0, 6.0, 0.052, mat_idx=0)
    # Northern residential avenue (world y in [33.6, 37.2] -> local y = +38.4)
    add_box_bottom(bm, 8.0, 38.4, 0.315, 192.0, 3.6, 0.052, mat_idx=0)
    # Town Crossroads Pocket Plaza (`镇中心小广场`) & planter at NE corner (world ~[68, -20.5])
    plx, ply = 76.0, -17.6
    add_box_bottom(bm, plx, ply, 0.318, 12.0, 5.2, 0.065, bevel=0.012, mat_idx=0)
    add_box_bottom(bm, plx - 3.6, ply - 0.6, 0.383, 2.0, 2.0, 0.30, bevel=0.01, mat_idx=3)
    add_box_bottom(bm, plx - 3.6, ply - 0.6, 0.383, 1.6, 1.6, 0.34, mat_idx=1)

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

    # 5. Crisp painted white basketball half-court, free-throw key & chalk hopscotch grid
    cx, cy = -10.5, -10.0
    add_box_bottom(bm, cx, cy - 5.5, 0.401, 11.0, 0.09, 0.004, mat_idx=2)
    add_box_bottom(bm, cx, cy + 5.5, 0.401, 11.0, 0.09, 0.004, mat_idx=2)
    add_box_bottom(bm, cx - 5.5, cy, 0.401, 0.09, 11.0, 0.004, mat_idx=2)
    add_box_bottom(bm, cx + 5.5, cy, 0.401, 0.09, 11.0, 0.004, mat_idx=2)
    # Free-throw key rectangle (width 3.6 m, depth 4.2 m) + segmented free-throw circle arc
    key_y0 = cy - 5.5
    key_y1 = key_y0 + 4.2
    add_box_bottom(bm, cx - 1.8, 0.5 * (key_y0 + key_y1), 0.401, 0.08, 4.2, 0.004, mat_idx=2)
    add_box_bottom(bm, cx + 1.8, 0.5 * (key_y0 + key_y1), 0.401, 0.08, 4.2, 0.004, mat_idx=2)
    add_box_bottom(bm, cx, key_y1, 0.401, 3.68, 0.08, 0.004, mat_idx=2)
    for si in range(14):
        a0 = (si / 14.0) * math.pi
        a1 = ((si + 1) / 14.0) * math.pi
        am = 0.5 * (a0 + a1)
        seg_len = 1.8 * (a1 - a0) * 1.05
        add_box_bottom(
            bm,
            cx + 1.8 * math.cos(am),
            key_y1 + 1.8 * math.sin(am),
            0.401,
            seg_len,
            0.075,
            0.004,
            rot_deg=(0.0, 0.0, math.degrees(am) + 90.0),
            mat_idx=2,
        )

    # Classic 1980s Chinese schoolyard chalk hopscotch grid (`跳房子`) in sunlit courtyard
    hx, hy = -3.8, -6.2
    bs = 0.55
    lw = 0.035

    def _chalk_box(bx: float, by: float) -> None:
        add_box_bottom(bm, bx, by - bs * 0.5, 0.402, bs + lw, lw, 0.003, mat_idx=2)
        add_box_bottom(bm, bx, by + bs * 0.5, 0.402, bs + lw, lw, 0.003, mat_idx=2)
        add_box_bottom(bm, bx - bs * 0.5, by, 0.402, lw, bs, 0.003, mat_idx=2)
        add_box_bottom(bm, bx + bs * 0.5, by, 0.402, lw, bs, 0.003, mat_idx=2)

    # 1-2-1-2-1 layout running +Y toward classroom steps
    _chalk_box(hx, hy)
    _chalk_box(hx - bs * 0.5, hy + bs)
    _chalk_box(hx + bs * 0.5, hy + bs)
    _chalk_box(hx, hy + bs * 2.0)
    _chalk_box(hx - bs * 0.5, hy + bs * 3.0)
    _chalk_box(hx + bs * 0.5, hy + bs * 3.0)
    _chalk_box(hx, hy + bs * 4.0)
    # Semicircle "天" landing arc at far end
    arc_y0 = hy + bs * 4.5
    for si in range(8):
        a0 = (si / 8.0) * math.pi
        a1 = ((si + 1) / 8.0) * math.pi
        am = 0.5 * (a0 + a1)
        seg_l = bs * (a1 - a0) * 1.08
        add_box_bottom(
            bm,
            hx + bs * math.cos(am),
            arc_y0 + bs * math.sin(am),
            0.402,
            seg_l,
            lw,
            0.003,
            rot_deg=(0.0, 0.0, math.degrees(am) + 90.0),
            mat_idx=2,
        )

    return build_mesh_object(
        ASSET_ID,
        bm,
        [
            "SLOT_CONCRETE_AGED",
            "SLOT_FOLIAGE_LEAF",
            "SLOT_WALL_PLASTER",
            "SLOT_BRICK_RED",
            "SLOT_METAL_IRON",
        ],
        uv_scale=0.18,
    )


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
