"""Standalone asset builder: env_county_landmarks_tower (48.0 x 26.0 x 34.0 m).

Signature 1980s Chinese mountain-basin county-town skyline landmarks (山区小县城标志地标群):
1) Elevated octagonal red-brick & concrete county water tower (`县自来水塔`, height 21.5 m)
   with corbeled gallery walkway, ribbed cylindrical water drum, conical cap & lightning rod;
2) Tall tapered red-brick county factory smokestack (`红砖厂房大烟囱`, height 29.0 m) with
   steel tension rings, red-and-white aviation warning bands & adjoining brick boiler shed;
3) Steel lattice TV & radio relay mast (`电视转播铁塔`, height 33.5 m) with cross-bracing,
   microwave relay drums & top red warning beacon.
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
    add_lathe,
    add_sphere,
    build_mesh_object,
    run_build_and_save,
)

ASSET_ID = "env_county_landmarks_tower"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    # Material indices:
    # 0 = SLOT_BRICK_RED (red-brick water tower shaft, factory smokestack & workshop walls)
    # 1 = SLOT_CONCRETE_AGED (concrete water tank drum, rings, foundations, cap)
    # 2 = SLOT_WALL_PLASTER (white aviation warning bands & upper relay tower sections)
    # 3 = SLOT_METAL_IRON (steel tension bands, railings, ladder, lightning rod, tower bracing)
    # 4 = SLOT_ROOF_TILE (factory workshop pitched clay-tile roof)
    # 5 = SLOT_CHALKBOARD (dark recessed narrow tower windows & factory glazing)
    bm = bmesh.new()

    # --- 1. Elevated County Water Tower (`县自来水塔`, centered at x = -16.0, y = 0.0) ---
    wx, wy = -16.0, 0.0
    # Concrete base plinth + octagonal brick shaft (z = 0 .. 14.2 m)
    add_cylinder(bm, (wx, wy, 0.45), 3.1, 2.9, 0.90, segments=8, mat_idx=1)
    add_cylinder(bm, (wx, wy, 7.50), 2.55, 2.05, 13.2, segments=8, mat_idx=0)
    # Concrete stiffening collar bands & vertical slit windows along shaft
    for bz in (4.0, 8.2, 12.4):
        r_band = 2.55 - (bz / 14.0) * 0.45
        add_cylinder(bm, (wx, wy, bz), r_band + 0.14, r_band + 0.14, 0.30, segments=8, mat_idx=1)
    for wz in (3.0, 6.2, 9.6, 12.8):
        for ang_deg in (0.0, 90.0, 180.0, 270.0):
            ang = math.radians(ang_deg)
            rw = 2.30 - (wz / 14.0) * 0.35
            add_box(
                bm,
                (wx + rw * math.cos(ang), wy + rw * math.sin(ang), wz),
                (0.18, 0.48, 1.15),
                rot_deg=(0.0, 0.0, ang_deg),
                mat_idx=5,
            )
    # Corbeled concrete cantilever ring + ribbed cylindrical water drum (z = 14.0..19.4 m)
    add_lathe(
        bm,
        [(2.05, 13.8), (3.45, 14.7), (3.55, 15.1), (3.50, 19.2), (3.68, 19.5)],
        segments=16,
        center=(wx, wy, 0.0),
        close_top=True,
        mat_idx=1,
    )
    # Vertical architectural ribs around water tank drum
    for ri in range(16):
        ang = (2.0 * math.pi * ri) / 16.0
        add_box(
            bm,
            (wx + 3.55 * math.cos(ang), wy + 3.55 * math.sin(ang), 17.2),
            (0.18, 0.22, 4.2),
            rot_deg=(0.0, 0.0, math.degrees(ang)),
            mat_idx=1,
        )
    # Conical roof cap + ventilation cupola + lightning rod (up to z = 22.8 m)
    add_lathe(
        bm,
        [(3.72, 19.45), (1.80, 20.65), (0.65, 21.15), (0.65, 21.70), (0.05, 22.15)],
        segments=16,
        center=(wx, wy, 0.0),
        close_top=True,
        mat_idx=1,
    )
    add_cylinder(bm, (wx, wy, 22.85), 0.04, 0.015, 1.50, segments=8, mat_idx=3)

    # --- 2. Red-Brick County Factory Smokestack & Boiler Workshop (x = +4.5, y = +2.5) ---
    cx, cy = 4.5, 2.5
    # Square brick chimney pedestal (z = 0..4.5 m) + tapered round red-brick stack (z = 4.5..28.5 m)
    add_box_bottom(bm, cx, cy, 0.0, 3.2, 3.2, 4.5, bevel=0.03, mat_idx=0)
    add_box_bottom(bm, cx, cy, 4.4, 3.45, 3.45, 0.30, bevel=0.02, mat_idx=1)
    # Tapered stack split into brick shaft + red/white top aviation warning stripes
    stack_segs = (
        (4.5, 18.5, 1.42, 0.96, 0),
        (18.5, 21.0, 0.96, 0.88, 2),
        (21.0, 23.5, 0.88, 0.80, 0),
        (23.5, 26.0, 0.80, 0.72, 2),
        (26.0, 28.5, 0.72, 0.65, 0),
    )
    for z0, z1, r0, r1, m_idx in stack_segs:
        add_cylinder(bm, (cx, cy, 0.5 * (z0 + z1)), r0, r1, z1 - z0, segments=16, mat_idx=m_idx)
    # Steel reinforcement hoop bands & corbeled top chimney lip
    for hz in (8.0, 12.0, 16.0, 20.0, 24.0, 28.3):
        frac = (hz - 4.5) / 24.0
        rh = 1.42 * (1.0 - frac) + 0.65 * frac + 0.07
        add_cylinder(bm, (cx, cy, hz), rh, rh, 0.14, segments=16, mat_idx=3)
    add_cylinder(bm, (cx, cy, 28.65), 0.78, 0.82, 0.35, segments=16, mat_idx=1)

    # Adjoining brick factory boiler hall (x = +12.5, y = +2.5, 12 x 8 x 5.6 m + pitched roof)
    fx, fy = 12.5, 2.5
    add_box_bottom(bm, fx, fy, 0.0, 12.0, 8.2, 5.4, mat_idx=0)
    for fxi in (-4.2, -1.4, 1.4, 4.2):
        for side_y in (-1.0, 1.0):
            add_box_bottom(bm, fx + fxi, fy + side_y * 4.12, 2.4, 1.85, 0.06, 2.1, mat_idx=5)
    for side in (-1.0, 1.0):
        add_box(
            bm,
            (fx, fy + side * 2.25, 6.55),
            (12.6, 4.85, 0.18),
            rot_deg=(-side * 24.0, 0.0, 0.0),
            mat_idx=4,
        )
    add_box_bottom(bm, fx, fy, 7.45, 12.7, 0.32, 0.22, mat_idx=4)

    # --- 3. Lattice Steel TV & Radio Relay Tower (`电视转播铁塔`, x = -4.0, y = -8.5) ---
    tx, ty = -4.0, -8.5
    tower_h = 31.0
    levels = 7
    level_h = tower_h / levels
    for li in range(levels):
        z0 = li * level_h
        z1 = (li + 1) * level_h
        zm = 0.5 * (z0 + z1)
        w0 = 2.6 * (1.0 - (li / levels) * 0.78)
        w1 = 2.6 * (1.0 - ((li + 1) / levels) * 0.78)
        wm = 0.5 * (w0 + w1)
        m_sec = 0 if li % 2 == 0 else 2
        # 4 inclined corner steel legs
        for sx in (-1.0, 1.0):
            for sy in (-1.0, 1.0):
                dx = (w1 - w0) * sx
                dy = (w1 - w0) * sy
                leg_len = math.sqrt(dx * dx + dy * dy + level_h * level_h)
                tilt_x = math.degrees(math.atan2(dy, level_h))
                tilt_y = -math.degrees(math.atan2(dx, level_h))
                add_box(
                    bm,
                    (tx + sx * wm, ty + sy * wm, zm),
                    (0.14, 0.14, leg_len),
                    rot_deg=(tilt_x, tilt_y, 0.0),
                    mat_idx=m_sec,
                )
        # Horizontal tie-beams & diagonal cross-bracing on all 4 sides
        for sy in (-1.0, 1.0):
            add_box(bm, (tx, ty + sy * w1, z1), (w1 * 2.0, 0.10, 0.10), mat_idx=m_sec)
            add_box(
                bm,
                (tx, ty + sy * wm, zm),
                (wm * 2.1, 0.07, 0.07),
                rot_deg=(0.0, 42.0, 0.0),
                mat_idx=3,
            )
        for sx in (-1.0, 1.0):
            add_box(bm, (tx + sx * w1, ty, z1), (0.10, w1 * 2.0, 0.10), mat_idx=m_sec)
            add_box(
                bm,
                (tx + sx * wm, ty, zm),
                (0.07, wm * 2.1, 0.07),
                rot_deg=(42.0, 0.0, 0.0),
                mat_idx=3,
            )

    # Upper equipment platform, twin microwave relay dishes & broadcast antenna spire
    add_box_bottom(bm, tx, ty, 22.0, 2.4, 2.4, 0.20, mat_idx=3)
    for dy_d, rot_z in ((-1.25, 0.0), (1.25, 180.0)):
        add_cylinder(
            bm,
            (tx, ty + dy_d, 23.1),
            0.72,
            0.58,
            0.34,
            segments=14,
            rot_deg=(90.0, 0.0, rot_z),
            mat_idx=2,
        )
    add_cylinder(bm, (tx, ty, 33.2), 0.09, 0.04, 4.6, segments=10, mat_idx=2)
    add_sphere(bm, (tx, ty, 35.6), 0.18, u_segments=10, v_segments=8, mat_idx=0)

    return build_mesh_object(
        ASSET_ID,
        bm,
        [
            "SLOT_BRICK_RED",
            "SLOT_CONCRETE_AGED",
            "SLOT_WALL_PLASTER",
            "SLOT_METAL_IRON",
            "SLOT_ROOF_TILE",
            "SLOT_CHALKBOARD",
        ],
        uv_scale=0.32,
    )


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
