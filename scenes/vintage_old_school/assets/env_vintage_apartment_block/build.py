"""Standalone asset builder: env_vintage_apartment_block (18.00 x 8.80 x 14.50 m).

Classic 1980s-1990s Chinese 4-story red-brick & stucco residential apartment building
(老居民楼 / 家属院单元楼): recessed concrete balconies with iron railings, multi-pane
green windows, central vertical stairwell slit window, pitched clay-tile roof & rooftop
water tank — grounding the school in an authentic living neighborhood.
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
    build_mesh_object,
    run_build_and_save,
)

ASSET_ID = "env_vintage_apartment_block"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()
    wx, dy = 18.00, 8.80
    floor_h = 3.05
    wall_h = floor_h * 4  # 12.20 m

    # 1. Foundation plinth + 4-story red-brick & cream-stucco body (BRICK=0, PLASTER=1)
    add_box_bottom(bm, 0.0, 0.0, 0.0, wx + 0.24, dy + 0.24, 0.45, bevel=0.01, mat_idx=2)
    add_box_bottom(bm, 0.0, 0.0, 0.45, wx, dy, wall_h - 0.45, mat_idx=0)
    # Horizontal concrete floor-slab belt courses between all 4 floors (CONCRETE=2)
    for f_i in range(1, 5):
        add_box_bottom(
            bm, 0.0, 0.0, f_i * floor_h - 0.10, wx + 0.16, dy + 0.16, 0.18, bevel=0.008, mat_idx=2
        )

    # 2. Both front (+Y) & back (-Y) facades: 5 residential bays per floor (balconies + windows)
    bay_xs = (-6.8, -3.4, 0.0, 3.4, 6.8)
    for side_y in (-1.0, 1.0):
        fy = side_y * (dy * 0.5)
        for f_i in range(4):
            fz = f_i * floor_h
            for bi, bx in enumerate(bay_xs):
                if bi == 2 and f_i == 0:
                    # Ground-floor stairwell unit entrance: concrete canopy, brick piers,
                    # stone threshold steps & dark recessed iron security door
                    add_box_bottom(
                        bm, bx, fy + side_y * 0.55, 0.0, 2.35, 1.15, 0.22, bevel=0.008, mat_idx=2
                    )
                    for psx in (-0.98, 0.98):
                        add_box_bottom(
                            bm, bx + psx, fy + side_y * 0.92, 0.22, 0.34, 0.34, 2.48, mat_idx=0
                        )
                    add_box_bottom(
                        bm, bx, fy + side_y * 0.56, 2.70, 2.55, 1.18, 0.16, bevel=0.008, mat_idx=2
                    )
                    add_box_bottom(bm, bx, fy + side_y * 0.03, 0.22, 1.32, 0.06, 2.28, mat_idx=5)
                    continue
                if bi == 2:
                    # Central stairwell vertical glass window bay
                    add_box_bottom(
                        bm, bx, fy + side_y * 0.02, fz + 0.75, 1.35, 0.05, 1.85, mat_idx=4
                    )
                    add_box_bottom(
                        bm, bx, fy + side_y * 0.04, fz + 0.75, 1.35, 0.04, 0.05, mat_idx=3
                    )
                    add_box_bottom(
                        bm, bx, fy + side_y * 0.04, fz + 1.65, 1.35, 0.04, 0.05, mat_idx=3
                    )
                    continue
                if bi in (0, 4) and f_i >= 1:
                    # Protruding residential concrete balcony with iron railing on floors 2..4
                    bal_y = fy + side_y * 0.52
                    add_box_bottom(bm, bx, bal_y, fz, 2.55, 1.08, 0.14, bevel=0.008, mat_idx=2)
                    # Balcony front parapet & side returns + iron railing bars (METAL=5)
                    add_box_bottom(
                        bm, bx, bal_y + side_y * 0.48, fz + 0.14, 2.55, 0.12, 0.56, mat_idx=1
                    )
                    add_box_bottom(
                        bm, bx, bal_y + side_y * 0.48, fz + 1.02, 2.55, 0.06, 0.05, mat_idx=5
                    )
                    for sx in (-1.22, 1.22):
                        add_box_bottom(bm, bx + sx, bal_y, fz + 0.14, 0.12, 1.04, 0.92, mat_idx=1)
                    for p in range(-5, 6):
                        add_box_bottom(
                            bm,
                            bx + p * 0.22,
                            bal_y + side_y * 0.48,
                            fz + 0.70,
                            0.02,
                            0.02,
                            0.32,
                            mat_idx=5,
                        )
                    # Lived-in 1980s balcony props: flowerpot & extending bamboo laundry pole
                    add_cylinder(
                        bm,
                        (bx - 0.72, bal_y + side_y * 0.35, fz + 0.82),
                        0.11,
                        0.15,
                        0.24,
                        segments=12,
                        mat_idx=0,
                    )
                    if (f_i + bi) % 2 == 1:
                        add_cylinder(
                            bm,
                            (bx + 0.25, bal_y + side_y * 0.72, fz + 1.55),
                            0.016,
                            0.016,
                            1.85,
                            segments=8,
                            rot_deg=(0.0, 90.0, 0.0),
                            mat_idx=6,
                        )
                        for cx_off in (-0.32, 0.22, 0.68):
                            add_box_bottom(
                                bm,
                                bx + 0.25 + cx_off,
                                bal_y + side_y * 0.72,
                                fz + 1.02,
                                0.34,
                                0.03,
                                0.52,
                                bevel=0.004,
                                mat_idx=1 if cx_off < 0 else 3,
                            )
                # Recessed residential window with concrete sill, dark glass & green mullions
                ow, oh = 1.65, 1.55
                add_box_bottom(
                    bm,
                    bx,
                    fy + side_y * 0.05,
                    fz + 0.85,
                    ow + 0.18,
                    0.12,
                    0.10,
                    bevel=0.005,
                    mat_idx=2,
                )
                add_box_bottom(bm, bx, fy + side_y * 0.015, fz + 0.95, ow, 0.03, oh, mat_idx=4)
                for dx_m in (-0.80, -0.26, 0.26, 0.80):
                    add_box_bottom(
                        bm, bx + dx_m, fy + side_y * 0.035, fz + 0.95, 0.04, 0.04, oh, mat_idx=3
                    )
                for dz_m in (0.02, 0.76, oh - 0.04):
                    add_box_bottom(
                        bm, bx, fy + side_y * 0.035, fz + 0.95 + dz_m, ow, 0.04, 0.04, mat_idx=3
                    )

    # 3. Overhanging double-pitched clay-tile roof (z = 12.20 .. 14.40, mat_idx=6 clay tiles)
    roof_h = 2.20
    half_y = (dy + 1.0) * 0.5
    slope_len = math.hypot(half_y, roof_h)
    pitch_deg = math.degrees(math.atan2(roof_h, half_y))
    # Seal both -X and +X brick triangular gable ends under the pitched roof (zero hollow gap)
    for sx in (-1.0, 1.0):
        gx = sx * (wx * 0.5 - 0.14)
        for gi in range(6):
            frac = (gi + 0.5) / 6.0
            gd = dy * (1.0 - frac * 0.94)
            gz = wall_h + gi * (roof_h / 6.0)
            add_box_bottom(bm, gx, 0.0, gz, 0.28, gd, roof_h / 6.0 + 0.04, mat_idx=0)
    roof_wx = wx + 0.90
    for side in (-1.0, 1.0):
        add_box(
            bm,
            (0.0, side * half_y * 0.5, wall_h + roof_h * 0.5),
            (roof_wx, slope_len + 0.15, 0.16),
            rot_deg=(-side * pitch_deg, 0.0, 0.0),
            bevel=0.01,
            mat_idx=6,
        )
        num_ribs = int(roof_wx / 0.48)
        for ri in range(num_ribs + 1):
            rx = -roof_wx * 0.5 + ri * (roof_wx / num_ribs)
            add_box(
                bm,
                (rx, side * half_y * 0.5, wall_h + roof_h * 0.5 + 0.085),
                (0.065, slope_len + 0.12, 0.06),
                rot_deg=(-side * pitch_deg, 0.0, 0.0),
                mat_idx=6,
            )
    add_box_bottom(
        bm, 0.0, 0.0, wall_h + roof_h - 0.06, wx + 0.95, 0.30, 0.22, bevel=0.02, mat_idx=6
    )

    # End-wall (-X & +X) recessed gable windows (2 cols x 3 upper floors) & corner downspouts
    for sx in (-1.0, 1.0):
        fx = sx * (wx * 0.5)
        for f_i in (1, 2, 3):
            fz = f_i * floor_h
            for wy_c in (-2.05, 2.05):
                ow, oh = 1.32, 1.48
                add_box_bottom(
                    bm,
                    fx + sx * 0.05,
                    wy_c,
                    fz + 0.88,
                    0.12,
                    ow + 0.16,
                    0.10,
                    bevel=0.004,
                    mat_idx=2,
                )
                add_box_bottom(bm, fx + sx * 0.015, wy_c, fz + 0.98, 0.03, ow, oh, mat_idx=4)
                for dy_m in (-0.64, 0.0, 0.64):
                    add_box_bottom(
                        bm, fx + sx * 0.035, wy_c + dy_m, fz + 0.98, 0.04, 0.04, oh, mat_idx=3
                    )
                add_box_bottom(
                    bm, fx + sx * 0.035, wy_c, fz + 0.98 + oh * 0.5, 0.04, ow, 0.04, mat_idx=3
                )
        for dy_c in (-dy * 0.5 + 0.14, dy * 0.5 - 0.14):
            add_cylinder(
                bm,
                (fx + sx * 0.06, dy_c, wall_h * 0.5),
                0.048,
                0.048,
                wall_h,
                segments=10,
                mat_idx=5,
            )

    # Rooftop cylindrical water tank, brick chimney & 3 1980s fishbone Yagi TV antennas
    add_cylinder(bm, (4.5, 0.0, wall_h + roof_h + 0.45), 0.75, 0.75, 1.15, segments=16, mat_idx=2)
    add_box_bottom(bm, -5.2, 1.2, wall_h + 1.0, 0.65, 0.65, 1.85, bevel=0.01, mat_idx=0)
    for ax, ay in ((-3.2, -0.35), (1.2, 0.35), (6.4, -0.25)):
        az_base = wall_h + roof_h - 0.15
        add_cylinder(bm, (ax, ay, az_base + 1.10), 0.024, 0.018, 2.20, segments=8, mat_idx=5)
        add_cylinder(
            bm,
            (ax, ay, az_base + 2.05),
            0.014,
            0.014,
            1.45,
            segments=8,
            rot_deg=(0.0, 90.0, 0.0),
            mat_idx=5,
        )
        for ei, ex_off in enumerate((-0.55, -0.25, 0.05, 0.35, 0.60)):
            bar_len = 0.85 - ei * 0.11
            add_box_bottom(bm, ax + ex_off, ay, az_base + 2.04, 0.018, bar_len, 0.018, mat_idx=5)

    return build_mesh_object(
        ASSET_ID,
        bm,
        [
            "SLOT_BRICK_RED",
            "SLOT_WALL_PLASTER",
            "SLOT_CONCRETE_AGED",
            "SLOT_DADO_GREEN",
            "SLOT_CHALKBOARD",
            "SLOT_METAL_IRON",
            "SLOT_WOOD_DESK",
        ],
        uv_scale=0.45,
    )


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
