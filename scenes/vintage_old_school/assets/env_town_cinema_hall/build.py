"""Standalone asset builder: env_town_cinema_hall (20.0 x 13.0 x 11.2 m).

Iconic 1980s Chinese county-town auditorium & cinema (`红星人民电影院`):
- Grand stepped entrance terrace, projecting cantilevered marquee canopy with 5 glowing bulbs,
  ticket-window alcove, twin glazed movie-poster cabinets & tall mullioned foyer windows;
- Rhythmic red-brick vertical buttresses & high clerestory windows along both auditorium flanks;
- Monumental stepped brick pediment crowned with a crimson five-point star crest + clay roof;
- Dedicated child marquee sign `env_town_cinema_hall_Sign` (`town_cinema_sign_decal.png`).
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

ASSET_ID = "env_town_cinema_hall"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"

TOWN_MATERIALS = [
    "SLOT_BRICK_RED",
    "SLOT_CONCRETE_AGED",
    "SLOT_DADO_GREEN",
    "SLOT_GLASS_CLEAR",
    "SLOT_ROOF_TILE",
    "SLOT_WOOD_DESK",
    "SLOT_METAL_IRON",
    "SLOT_STUCCO_EXTERIOR",
    "SLOT_CHALKBOARD",
    "SLOT_WALL_PLASTER",
    "SLOT_WALL_PLASTER",
    "SLOT_BRICK_RED",
    "SLOT_DADO_GREEN",
    "SLOT_FABRIC_CURTAIN",
    "SLOT_FOLIAGE_LEAF",
]


def build() -> bpy.types.Object:
    bm = bmesh.new()
    wx, dy = 18.8, 12.2
    wall_h = 8.40
    roof_h = 2.40
    fy_front = -dy * 0.5

    # 1. Monumental concrete plinth, wide entrance stairs & auditorium red-brick shell
    add_box_bottom(bm, 0.0, 0.0, 0.0, wx + 0.30, dy + 0.30, 0.55, bevel=0.012, mat_idx=1)
    for si in range(4):
        add_box_bottom(
            bm,
            0.0,
            fy_front - 0.65 - si * 0.38,
            0.0,
            10.8 + si * 0.55,
            0.46,
            0.55 - si * 0.13,
            bevel=0.008,
            mat_idx=1,
        )
    add_box_bottom(bm, 0.0, 0.0, 0.55, wx, dy, wall_h - 0.55, mat_idx=0)
    add_box_bottom(bm, 0.0, 0.0, 4.35, wx + 0.22, dy + 0.22, 0.22, mat_idx=1)
    add_box_bottom(bm, 0.0, 0.0, wall_h - 0.18, wx + 0.28, dy + 0.28, 0.22, mat_idx=1)

    # Grand facade pilasters (-Y) & vertical auditorium wall buttresses (+/-X)
    for px in (-8.6, -5.0, -2.5, 2.5, 5.0, 8.6):
        add_box_bottom(bm, px, fy_front - 0.16, 0.55, 0.58, 0.34, wall_h - 0.55, mat_idx=1)
    for sx in (-1.0, 1.0):
        for by in (-3.8, -1.2, 1.4, 4.0):
            add_box_bottom(
                bm, sx * (wx * 0.5 + 0.16), by, 0.55, 0.34, 0.52, wall_h - 0.70, mat_idx=0
            )
            # Clerestory auditorium windows along side bays
            add_box_bottom(bm, sx * (wx * 0.5 + 0.02), by + 1.3, 5.45, 0.02, 1.35, 1.45, mat_idx=8)
            add_box_bottom(bm, sx * (wx * 0.5 + 0.04), by + 1.3, 5.45, 0.02, 1.35, 1.45, mat_idx=3)

    # 2. Triple cinema foyer doors + twin lit movie-poster showcases + cantilevered marquee canopy
    for dx in (-1.45, 0.0, 1.45):
        add_box_bottom(bm, dx, fy_front - 0.02, 0.55, 1.24, 0.03, 2.55, mat_idx=9)
        add_box_bottom(bm, dx, fy_front - 0.05, 0.55, 1.18, 0.06, 2.45, bevel=0.005, mat_idx=5)
        add_box_bottom(bm, dx, fy_front - 0.07, 1.25, 0.84, 0.02, 1.25, mat_idx=3)
    # Side glass movie-poster display cabinets + ticket booth window
    for px in (-6.8, -3.75, 3.75, 6.8):
        is_poster = abs(px) > 5.0
        add_box_bottom(bm, px, fy_front - 0.08, 1.20, 1.65, 0.12, 2.05, bevel=0.005, mat_idx=5)
        add_box_bottom(
            bm,
            px,
            fy_front - 0.13,
            1.35,
            1.38,
            0.02,
            1.72,
            mat_idx=11 if is_poster else 9,
        )
        add_box_bottom(bm, px, fy_front - 0.145, 1.35, 1.38, 0.01, 1.72, mat_idx=3)

    # Projecting concrete marquee canopy + 5 warm underside bulbs
    add_box_bottom(bm, 0.0, fy_front - 1.05, 3.35, 11.2, 2.10, 0.24, bevel=0.012, mat_idx=1)
    for bx in (-4.0, -2.0, 0.0, 2.0, 4.0):
        add_cylinder(bm, (bx, fy_front - 1.45, 3.29), 0.14, 0.05, 0.05, segments=12, mat_idx=6)
        add_sphere(bm, (bx, fy_front - 1.45, 3.21), 0.085, u_segments=10, v_segments=8, mat_idx=10)

    # Upper foyer triple-tall windows (-Y)
    for wx_u in (-6.8, -3.75, 0.0, 3.75, 6.8):
        rm = 9 if abs(wx_u) < 4.5 else 8
        add_box_bottom(bm, wx_u, fy_front - 0.02, 5.15, 1.68, 0.02, 2.25, mat_idx=rm)
        add_box_bottom(bm, wx_u, fy_front - 0.04, 5.15, 1.68, 0.012, 2.25, mat_idx=3)
        add_box_bottom(bm, wx_u, fy_front - 0.07, 5.08, 1.92, 0.16, 0.10, mat_idx=1)
        add_box_bottom(bm, wx_u, fy_front - 0.06, 7.40, 1.96, 0.14, 0.12, mat_idx=1)
        for mx in (wx_u - 0.80, wx_u, wx_u + 0.80):
            add_box_bottom(bm, mx, fy_front - 0.055, 5.15, 0.055, 0.055, 2.25, mat_idx=2)
        add_box_bottom(bm, wx_u, fy_front - 0.055, 6.35, 1.68, 0.055, 0.055, mat_idx=2)

    # Monumental stepped parapet crest & red five-point star above facade
    add_box_bottom(bm, 0.0, fy_front + 0.14, wall_h, 17.6, 0.42, 0.72, mat_idx=0)
    add_box_bottom(bm, 0.0, fy_front + 0.14, wall_h + 0.72, 8.8, 0.46, 0.82, mat_idx=7)
    add_box_bottom(bm, 0.0, fy_front + 0.14, wall_h + 1.54, 4.4, 0.48, 0.56, mat_idx=0)
    add_box_bottom(bm, 0.0, fy_front + 0.14, wall_h + 2.10, 4.6, 0.56, 0.16, mat_idx=1)
    add_cylinder(
        bm,
        (0.0, fy_front - 0.12, wall_h + 1.18),
        0.44,
        0.44,
        0.12,
        segments=5,
        rot_deg=(90.0, 0.0, 0.0),
        mat_idx=11,
    )

    # 3. Sealed side gables & corrugated clay-tile pitched roof
    for sx in (-1.0, 1.0):
        gx = sx * (wx * 0.5 - 0.14)
        for gi in range(6):
            frac = (gi + 0.5) / 6.0
            gd = dy * (1.0 - frac * 0.92)
            gz = wall_h + gi * (roof_h / 6.0)
            add_box_bottom(bm, gx, 0.0, gz, 0.28, gd, roof_h / 6.0 + 0.04, mat_idx=0)

    half_y = (dy + 1.0) * 0.5
    slope_len = math.hypot(half_y, roof_h)
    pitch_deg = math.degrees(math.atan2(roof_h, half_y))
    for side in (-1.0, 1.0):
        add_box(
            bm,
            (0.0, side * half_y * 0.5, wall_h + roof_h * 0.5),
            (wx + 0.95, slope_len + 0.14, 0.15),
            rot_deg=(-side * pitch_deg, 0.0, 0.0),
            bevel=0.01,
            mat_idx=4,
        )
        for ri in range(19):
            rx = -(wx + 0.85) * 0.5 + ri * ((wx + 0.85) / 18.0)
            add_box(
                bm,
                (rx, side * half_y * 0.5, wall_h + roof_h * 0.5 + 0.085),
                (0.06, slope_len + 0.12, 0.055),
                rot_deg=(-side * pitch_deg, 0.0, 0.0),
                mat_idx=4,
            )
    add_box_bottom(bm, 0.0, 0.0, wall_h + roof_h - 0.04, wx + 1.0, 0.24, 0.18, mat_idx=4)

    root_obj = build_mesh_object(ASSET_ID, bm, TOWN_MATERIALS, uv_scale=0.5)

    bm_sign = bmesh.new()
    add_box_bottom(bm_sign, 0.0, fy_front - 0.85, 3.62, 7.60, 0.12, 1.15, bevel=0.008, mat_idx=0)
    sign_obj = build_mesh_object(f"{ASSET_ID}_Sign", bm_sign, ["SLOT_WOOD_DESK"], uv_scale=1.0)
    sign_obj.parent = root_obj
    return root_obj


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
