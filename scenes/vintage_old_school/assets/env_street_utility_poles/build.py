"""Standalone asset builder: env_street_utility_poles (36.00 x 1.20 x 8.40 m).

Row of 4 vintage 1980s Chinese concrete street utility poles with steel crossarms,
white porcelain insulators, pole-mounted junction boxes, alternating steel climbing
rungs, cantilevered streetlamps with diffusers, and sagging overhead power lines.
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
    add_sphere,
    build_mesh_object,
    run_build_and_save,
)

ASSET_ID = "env_street_utility_poles"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()
    pole_xs = (-16.5, -5.5, 5.5, 16.5)

    for p_idx, px in enumerate(pole_xs):
        # 1. Tapered spun-concrete utility pole (0.00 .. 8.20 m, SLOT_CONCRETE_AGED = 0)
        add_cylinder(bm, (px, 0.0, 4.10), 0.16, 0.10, 8.20, segments=12, mat_idx=0)

        # Galvanized steel pole-clamp bands wrapping trunk at key hardware elevations
        for bz, b_r in ((2.15, 0.149), (2.35, 0.147), (6.20, 0.120), (7.18, 0.112), (7.78, 0.108)):
            add_cylinder(bm, (px, 0.0, bz), b_r, b_r, 0.042, segments=12, mat_idx=1)

        # White-and-red pole numbering & high-voltage safety placard facing road (-Y)
        add_box_bottom(bm, px, -0.155, 1.72, 0.13, 0.014, 0.24, mat_idx=2)
        add_box_bottom(bm, px, -0.158, 1.91, 0.13, 0.015, 0.055, mat_idx=1)

        # 2. Pole-mounted sheet-metal electrical junction box & feeder conduit at z = 2.15 m
        add_box_bottom(bm, px, 0.16, 2.05, 0.24, 0.16, 0.34, bevel=0.006, mat_idx=1)
        add_cylinder(bm, (px, 0.13, 4.65), 0.015, 0.015, 4.60, segments=8, mat_idx=1)

        # 3. Alternating steel climbing rungs up the pole (z = 2.60 .. 6.80 m)
        for ri in range(11):
            rz = 2.60 + ri * 0.40
            side_x = -0.17 if ri % 2 == 0 else 0.17
            add_box_bottom(bm, px + side_x, 0.0, rz, 0.14, 0.022, 0.022, mat_idx=1)

        # 4. Twin steel crossarms & white porcelain ceramic insulators (mat 2 = white porcelain)
        for cz in (7.15, 7.75):
            add_box_bottom(bm, px, 0.0, cz, 0.08, 1.35, 0.08, mat_idx=1)
            for iy in (-0.56, -0.22, 0.22, 0.56):
                add_cylinder(bm, (px, iy, cz + 0.14), 0.032, 0.028, 0.12, segments=10, mat_idx=2)

        # Coiled spare service-drop wire loop hanging near lower crossarm
        if p_idx in (0, 2):
            for l_i in range(8):
                ang0 = (l_i / 8.0) * math.tau
                lx = px + 0.18 + 0.08 * math.cos(ang0)
                lz = 6.95 + 0.12 * math.sin(ang0)
                add_box(
                    bm,
                    (lx, -0.36, lz),
                    (0.016, 0.024, 0.07),
                    rot_deg=(0.0, math.degrees(ang0), 0.0),
                    mat_idx=1,
                )

        # 5. Cantilevered streetlamp arm + hood + warm glowing bulb over road (-Y)
        add_box(bm, (px, -0.58, 6.25), (0.04, 1.25, 0.04), rot_deg=(-14.0, 0.0, 0.0), mat_idx=1)
        add_cylinder(bm, (px, -1.16, 6.38), 0.20, 0.06, 0.14, segments=14, mat_idx=1)
        add_sphere(bm, (px, -1.16, 6.31), 0.058, u_segments=10, v_segments=8, mat_idx=3)

    # Overhead sagging catenary power cables connecting consecutive poles
    for idx in range(len(pole_xs) - 1):
        x0, x1 = pole_xs[idx], pole_xs[idx + 1]
        span = x1 - x0
        for cy, cz in ((-0.56, 7.82), (0.56, 7.82), (-0.56, 7.22), (0.56, 7.22)):
            segs = 10
            for s in range(segs):
                t0 = s / segs
                t1 = (s + 1) / segs
                tm = 0.5 * (t0 + t1)
                z0 = cz - 0.52 * 4.0 * t0 * (1.0 - t0)
                z1 = cz - 0.52 * 4.0 * t1 * (1.0 - t1)
                zm = 0.5 * (z0 + z1)
                seg_dx = span / segs
                seg_dz = z1 - z0
                seg_len = math.hypot(seg_dx, seg_dz)
                pitch = math.degrees(math.atan2(seg_dz, seg_dx))
                add_box(
                    bm,
                    (x0 + tm * span, cy, zm),
                    (seg_len * 1.03, 0.016, 0.016),
                    rot_deg=(0.0, -pitch, 0.0),
                    mat_idx=1,
                )

    return build_mesh_object(
        ASSET_ID,
        bm,
        ["SLOT_CONCRETE_AGED", "SLOT_METAL_IRON", "SLOT_WALL_PLASTER", "SLOT_WALL_PLASTER"],
        uv_scale=0.8,
    )


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
