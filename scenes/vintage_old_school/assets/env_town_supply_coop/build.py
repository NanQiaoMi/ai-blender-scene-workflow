"""Standalone asset builder: env_town_supply_coop (18.0 x 10.5 x 9.6 m).

Grand 1980s Chinese township Supply & Marketing Cooperative (`青山镇供销合作社综合大楼`):
- 2.5-story red-brick & concrete-pilaster facade facing -Y main town avenue;
- Ground-floor colonnade with wide timber-mullioned display windows, recessed lit goods counters,
  double glazed entry doors, concrete portico steps & glowing globe porch lamps;
- Upper story with concrete belt courses, stepped brick pediment parapet + crimson 5-point star,
  corrugated clay-tile pitched roof, brick chimneys, rooftop water tank & TV aerial;
- Dedicated child `env_town_supply_coop_Sign` mapped to `town_coop_sign_decal.png`.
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

ASSET_ID = "env_town_supply_coop"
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
    wx, dy = 17.6, 9.8
    h_l1 = 3.55
    h_l2 = 3.25
    wall_h = 0.45 + h_l1 + h_l2  # 7.25 m
    roof_h = 2.15

    # 1. Stepped concrete plinth, entry terrace steps (-Y), brick shell & belt courses
    add_box_bottom(bm, 0.0, 0.0, 0.0, wx + 0.24, dy + 0.24, 0.45, bevel=0.01, mat_idx=1)
    for step_i in range(3):
        add_box_bottom(
            bm,
            0.0,
            -dy * 0.5 - 0.52 - step_i * 0.34,
            0.0,
            6.8 + step_i * 0.45,
            0.42,
            0.45 - step_i * 0.14,
            bevel=0.008,
            mat_idx=1,
        )
    add_box_bottom(bm, 0.0, 0.0, 0.45, wx, dy, wall_h - 0.45, mat_idx=0)
    add_box_bottom(bm, 0.0, 0.0, 0.45 + h_l1 - 0.12, wx + 0.18, dy + 0.18, 0.20, mat_idx=1)
    add_box_bottom(bm, 0.0, 0.0, wall_h - 0.14, wx + 0.22, dy + 0.22, 0.18, mat_idx=1)

    # Fluted front concrete pilasters framing the 5 bays
    fy_front = -dy * 0.5
    for px in (-8.2, -4.4, -2.0, 2.0, 4.4, 8.2):
        add_box_bottom(bm, px, fy_front - 0.12, 0.45, 0.48, 0.26, wall_h - 0.45, mat_idx=1)

    # 2. Ground floor (-Y) shopfront: wide glazed windows, wooden shelves, central double door
    for bx in (-6.3, 6.3):
        add_box_bottom(bm, bx, fy_front - 0.08, 0.92, 3.15, 0.18, 0.12, mat_idx=1)
        add_box_bottom(bm, bx, fy_front - 0.01, 1.04, 2.90, 0.02, 2.05, mat_idx=9)
        # Interior display counter + 3 shelves visible through glass
        add_box_bottom(bm, bx, fy_front - 0.025, 1.04, 2.65, 0.24, 0.72, mat_idx=5)
        for sh_z in (1.92, 2.38):
            add_box_bottom(bm, bx, fy_front - 0.025, sh_z, 2.65, 0.18, 0.04, mat_idx=5)
        add_box_bottom(bm, bx, fy_front - 0.045, 1.04, 2.90, 0.01, 2.05, mat_idx=3)
        for mx in (bx - 1.42, bx - 0.48, bx + 0.48, bx + 1.42):
            add_box_bottom(bm, mx, fy_front - 0.06, 1.04, 0.055, 0.06, 2.05, mat_idx=2)
        add_box_bottom(bm, bx, fy_front - 0.06, 2.45, 2.90, 0.06, 0.055, mat_idx=2)

    # Central double-leaf glazed entrance & transom + projecting concrete canopy
    add_box_bottom(bm, 0.0, fy_front - 0.015, 0.45, 2.35, 0.02, 2.55, mat_idx=9)
    for dx in (-0.56, 0.56):
        add_box_bottom(bm, dx, fy_front - 0.04, 0.45, 1.06, 0.06, 2.08, bevel=0.004, mat_idx=5)
        add_box_bottom(bm, dx, fy_front - 0.06, 1.32, 0.72, 0.02, 0.96, mat_idx=3)
    add_box_bottom(bm, 0.0, fy_front - 0.72, 3.22, 16.8, 1.44, 0.16, bevel=0.01, mat_idx=1)
    for lx in (-5.6, -1.35, 1.35, 5.6):
        add_cylinder(bm, (lx, fy_front - 0.98, 3.16), 0.14, 0.04, 0.05, segments=12, mat_idx=6)
        add_sphere(bm, (lx, fy_front - 0.98, 3.08), 0.075, u_segments=10, v_segments=8, mat_idx=10)

    # 3. Second-story windows (-Y, +Y, & end walls)
    for sy in (-1.0, 1.0):
        fy = sy * (dy * 0.5)
        bays = (-6.3, -3.2, 0.0, 3.2, 6.3) if sy < 0 else (-6.4, -3.2, 0.0, 3.2, 6.4)
        levels = (4.85,) if sy < 0 else (1.35, 4.85)
        for wz in levels:
            for bx in bays:
                room_m = 9 if (abs(bx) < 3.5 and wz > 4.0) else 8
                add_box_bottom(bm, bx, fy + sy * 0.012, wz, 1.75, 0.015, 1.65, mat_idx=room_m)
                add_box_bottom(bm, bx, fy + sy * 0.032, wz, 1.75, 0.012, 1.65, mat_idx=3)
                add_box_bottom(bm, bx, fy + sy * 0.06, wz - 0.07, 1.94, 0.16, 0.10, mat_idx=1)
                add_box_bottom(bm, bx, fy + sy * 0.05, wz + 1.65, 1.98, 0.12, 0.12, mat_idx=1)
                for mx in (bx - 0.85, bx, bx + 0.85):
                    add_box_bottom(bm, mx, fy + sy * 0.048, wz, 0.05, 0.05, 1.65, mat_idx=2)
                add_box_bottom(bm, bx, fy + sy * 0.048, wz + 1.15, 1.75, 0.05, 0.05, mat_idx=2)

    # Stepped civic parapet pediment (`山花女儿墙`) above center facade (-Y) + crimson 5-point star
    add_box_bottom(bm, 0.0, fy_front + 0.12, wall_h, 16.6, 0.34, 0.62, mat_idx=0)
    add_box_bottom(bm, 0.0, fy_front + 0.12, wall_h + 0.62, 7.6, 0.36, 0.58, mat_idx=0)
    add_box_bottom(bm, 0.0, fy_front + 0.12, wall_h + 1.20, 4.2, 0.38, 0.48, mat_idx=0)
    add_box_bottom(bm, 0.0, fy_front + 0.12, wall_h + 1.68, 4.4, 0.44, 0.14, mat_idx=1)
    add_cylinder(
        bm,
        (0.0, fy_front - 0.10, wall_h + 0.96),
        0.34,
        0.34,
        0.10,
        segments=5,
        rot_deg=(90.0, 0.0, 0.0),
        mat_idx=11,
    )

    # 4. Sealed gables + double-pitched corrugated clay-tile roof + chimneys + water tank
    for sx in (-1.0, 1.0):
        gx = sx * (wx * 0.5 - 0.14)
        for gi in range(6):
            frac = (gi + 0.5) / 6.0
            gw = dy * (1.0 - frac * 0.92)
            gz = wall_h + gi * (roof_h / 6.0)
            add_box_bottom(bm, gx, 0.0, gz, 0.28, gw, roof_h / 6.0 + 0.04, mat_idx=0)

    half_y = (dy + 0.95) * 0.5
    slope_len = math.hypot(half_y, roof_h)
    pitch_deg = math.degrees(math.atan2(roof_h, half_y))
    for side in (-1.0, 1.0):
        add_box(
            bm,
            (0.0, side * half_y * 0.5, wall_h + roof_h * 0.5),
            (wx + 0.95, slope_len + 0.12, 0.14),
            rot_deg=(-side * pitch_deg, 0.0, 0.0),
            bevel=0.01,
            mat_idx=4,
        )
        for ri in range(18):
            rx = -(wx + 0.85) * 0.5 + ri * ((wx + 0.85) / 17.0)
            add_box(
                bm,
                (rx, side * half_y * 0.5, wall_h + roof_h * 0.5 + 0.08),
                (0.06, slope_len + 0.10, 0.055),
                rot_deg=(-side * pitch_deg, 0.0, 0.0),
                mat_idx=4,
            )
    add_box_bottom(bm, 0.0, 0.0, wall_h + roof_h - 0.04, wx + 1.0, 0.24, 0.18, mat_idx=4)

    for cx in (-5.5, 5.5):
        add_box_bottom(bm, cx, 1.8, wall_h + 0.6, 0.68, 0.68, 2.25, mat_idx=0)
        add_box_bottom(bm, cx, 1.8, wall_h + 2.85, 0.82, 0.82, 0.12, mat_idx=1)
    # Concrete cylindrical water tank on rear roof bay
    add_box_bottom(bm, 0.0, 2.6, wall_h + 0.4, 1.85, 1.85, 0.95, mat_idx=1)
    add_cylinder(bm, (0.0, 2.6, wall_h + 1.95), 0.78, 0.78, 1.25, segments=16, mat_idx=1)
    add_cylinder(bm, (0.0, 2.6, wall_h + 2.68), 0.82, 0.18, 0.26, segments=16, mat_idx=1)

    root_obj = build_mesh_object(ASSET_ID, bm, TOWN_MATERIALS, uv_scale=0.5)

    # Child marquee signboard above ground-floor canopy (-Y facing street)
    bm_sign = bmesh.new()
    add_box_bottom(bm_sign, 0.0, fy_front - 1.38, 3.36, 7.20, 0.12, 1.05, bevel=0.008, mat_idx=0)
    sign_obj = build_mesh_object(f"{ASSET_ID}_Sign", bm_sign, ["SLOT_WOOD_DESK"], uv_scale=1.0)
    sign_obj.parent = root_obj
    return root_obj


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
