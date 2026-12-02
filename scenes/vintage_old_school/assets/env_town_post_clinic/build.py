"""Standalone asset builder: env_town_post_clinic (14.5 x 8.8 x 8.4 m).

1980s mountain-town China Post & Township Health Clinic (`中国邮电 · 青山镇邮电所与卫生院`):
- Two-tone facade breaking up masonry rows: weathered red-brick 1F base + warm cream stucco 2F;
- Left bay (Post Office): deep emerald-green window grilles, awning, illuminated parcel window,
  & iconic cylindrical green China Post pillar mailbox on the front curb;
- Right bay (Clinic): projecting white-stucco medical portico crowned with crimson Red Cross relief;
- 2F open gallery balcony with hanging laundry, potted flowers, attic dormer & rooftop solar heater;
- Dedicated child `env_town_post_clinic_Sign` (`town_post_sign_decal.png`).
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
from scenes.vintage_old_school.assets._town_detail_utils import (  # noqa: E402
    add_botanical_flowerpot,
    add_sculpted_draped_quilt,
    add_sculpted_shirt,
)

ASSET_ID = "env_town_post_clinic"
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
    wx, dy = 14.0, 8.2
    h_l1 = 3.25
    wall_h = 0.38 + h_l1 + 2.95  # 6.58 m
    roof_h = 1.75
    fy_front = -dy * 0.5

    # 1. Plinth + two-tone facade (1F red brick + 2F warm cream stucco) + belt courses
    add_box_bottom(bm, 0.0, 0.0, 0.0, wx + 0.22, dy + 0.22, 0.38, bevel=0.01, mat_idx=1)
    add_box_bottom(bm, 0.0, 0.0, 0.38, wx, dy, h_l1, mat_idx=0)
    add_box_bottom(bm, 0.0, 0.0, 0.38 + h_l1 - 0.10, wx + 0.16, dy + 0.16, 0.16, mat_idx=1)
    add_box_bottom(bm, 0.0, 0.0, 0.38 + h_l1 + 0.06, wx, dy, 2.90, mat_idx=7)
    add_box_bottom(bm, 0.0, 0.0, wall_h - 0.12, wx + 0.20, dy + 0.20, 0.15, mat_idx=1)

    # 2. Post Office Left Bay (-X): recessed postal counter, emerald awning & green pillar mailbox
    add_box_bottom(bm, -3.5, fy_front - 0.015, 1.02, 4.4, 0.02, 1.75, mat_idx=9)
    add_box_bottom(bm, -3.5, fy_front - 0.04, 1.02, 4.4, 0.01, 1.75, mat_idx=3)
    add_box_bottom(bm, -3.5, fy_front - 0.07, 0.96, 4.6, 0.14, 0.08, mat_idx=1)
    for mx in (-5.65, -4.2, -2.8, -1.35):
        add_box_bottom(bm, mx, fy_front - 0.055, 1.02, 0.05, 0.05, 1.75, mat_idx=12)
    add_box(
        bm,
        (-3.5, fy_front - 0.52, 2.95),
        (5.4, 1.08, 0.055),
        rot_deg=(-18.0, 0.0, 0.0),
        mat_idx=12,
    )
    add_cylinder(bm, (-3.5, fy_front - 0.72, 2.86), 0.12, 0.04, 0.04, segments=10, mat_idx=6)
    add_sphere(bm, (-3.5, fy_front - 0.72, 2.79), 0.065, u_segments=8, v_segments=6, mat_idx=10)

    # Cylindrical green China Post pillar mailbox standing on front left sidewalk
    add_box_bottom(bm, -6.25, fy_front - 0.95, 0.0, 0.44, 0.44, 0.18, mat_idx=1)
    add_cylinder(bm, (-6.25, fy_front - 0.95, 0.66), 0.16, 0.16, 0.96, segments=16, mat_idx=12)
    add_cylinder(bm, (-6.25, fy_front - 0.95, 1.18), 0.18, 0.05, 0.14, segments=16, mat_idx=12)
    add_box_bottom(bm, -6.25, fy_front - 1.11, 0.94, 0.16, 0.03, 0.045, mat_idx=11)

    # 3. Clinic Right Bay (+X): entry portico + sculpted crimson Red Cross emblem (`红十字`)
    for cx in (2.3, 5.1):
        add_box_bottom(bm, cx, fy_front - 0.95, 0.0, 0.34, 0.34, 2.95, mat_idx=7)
    add_box_bottom(bm, 3.7, fy_front - 0.55, 0.0, 3.2, 1.15, 0.38, mat_idx=1)
    add_box_bottom(bm, 3.7, fy_front - 0.58, 2.95, 3.4, 1.24, 0.34, mat_idx=7)
    add_box_bottom(bm, 3.7, fy_front - 0.03, 0.38, 1.56, 0.04, 2.25, mat_idx=5)
    add_box_bottom(bm, 3.7, fy_front - 0.06, 1.28, 1.15, 0.02, 0.95, mat_idx=3)
    # Red Cross emblem centered on white clinic pediment
    add_box_bottom(bm, 3.7, fy_front - 1.21, 3.01, 0.36, 0.03, 0.11, mat_idx=11)
    add_box_bottom(bm, 3.7, fy_front - 1.21, 2.89, 0.11, 0.03, 0.36, mat_idx=11)
    add_sphere(bm, (3.7, fy_front - 0.65, 2.88), 0.06, u_segments=8, v_segments=6, mat_idx=10)

    # 4. 2F gallery balcony + hanging laundry + windows (+/-Y)
    add_box_bottom(bm, 0.0, fy_front - 0.52, 3.56, 11.6, 1.05, 0.14, mat_idx=1)
    add_box_bottom(bm, 0.0, fy_front - 1.00, 4.52, 11.6, 0.05, 0.05, mat_idx=12)
    for px_r in range(-11, 12):
        add_box_bottom(bm, px_r * 0.50, fy_front - 1.00, 3.70, 0.026, 0.026, 0.82, mat_idx=12)
    add_cylinder(
        bm,
        (1.8, fy_front - 0.86, 5.22),
        0.015,
        0.015,
        3.4,
        segments=8,
        rot_deg=(0.0, 90.0, 0.0),
        mat_idx=5,
    )
    add_sculpted_draped_quilt(bm, (1.15, fy_front - 0.86, 5.22), 0.82, 0.70, -1.0, 13, mat_trim=9)
    add_sculpted_shirt(bm, (2.35, fy_front - 0.86, 5.22), -1.0, 9, 5, scale=0.92)
    add_botanical_flowerpot(
        bm, (-2.8, fy_front - 0.78, 3.70), 0.14, 0.24, 0, 14, mat_flower=11, seed=5
    )

    for sy in (-1.0, 1.0):
        fy = sy * (dy * 0.5)
        for bx in (-4.8, -1.6, 1.6, 4.8):
            wz = 4.42
            add_box_bottom(
                bm, bx, fy + sy * 0.012, wz, 1.48, 0.015, 1.42, mat_idx=9 if bx < 0 else 8
            )
            add_box_bottom(bm, bx, fy + sy * 0.030, wz, 1.48, 0.012, 1.42, mat_idx=3)
            add_box_bottom(bm, bx, fy + sy * 0.055, wz - 0.06, 1.64, 0.12, 0.08, mat_idx=1)
            for mx in (bx - 0.72, bx, bx + 0.72):
                add_box_bottom(bm, mx, fy + sy * 0.045, wz, 0.045, 0.045, 1.42, mat_idx=12)

    # 5. Gables, clay-tile pitched roof, brick chimney & solar water heater
    for sx in (-1.0, 1.0):
        gx = sx * (wx * 0.5 - 0.14)
        for gi in range(5):
            frac = (gi + 0.5) / 5.0
            gd = dy * (1.0 - frac * 0.90)
            gz = wall_h + gi * (roof_h / 5.0)
            add_box_bottom(bm, gx, 0.0, gz, 0.28, gd, roof_h / 5.0 + 0.04, mat_idx=7)

    half_y = (dy + 0.85) * 0.5
    slope_len = math.hypot(half_y, roof_h)
    pitch_deg = math.degrees(math.atan2(roof_h, half_y))
    for side in (-1.0, 1.0):
        add_box(
            bm,
            (0.0, side * half_y * 0.5, wall_h + roof_h * 0.5),
            (wx + 0.88, slope_len + 0.12, 0.13),
            rot_deg=(-side * pitch_deg, 0.0, 0.0),
            bevel=0.01,
            mat_idx=4,
        )
        for ri in range(15):
            rx = -(wx + 0.78) * 0.5 + ri * ((wx + 0.78) / 14.0)
            add_box(
                bm,
                (rx, side * half_y * 0.5, wall_h + roof_h * 0.5 + 0.075),
                (0.055, slope_len + 0.10, 0.05),
                rot_deg=(-side * pitch_deg, 0.0, 0.0),
                mat_idx=4,
            )
    add_box_bottom(bm, 0.0, 0.0, wall_h + roof_h - 0.04, wx + 0.92, 0.22, 0.16, mat_idx=4)
    add_box_bottom(bm, -4.6, 1.6, wall_h + 0.4, 0.58, 0.58, 1.95, mat_idx=0)
    # Rooftop solar water heater
    add_cylinder(
        bm,
        (3.2, -1.35, wall_h + 1.52),
        0.21,
        0.21,
        1.55,
        segments=14,
        rot_deg=(0.0, 90.0, 0.0),
        mat_idx=9,
    )
    add_box(
        bm, (3.2, -1.78, wall_h + 1.05), (1.42, 1.08, 0.05), rot_deg=(-28.0, 0.0, 0.0), mat_idx=8
    )

    root_obj = build_mesh_object(ASSET_ID, bm, TOWN_MATERIALS, uv_scale=0.5)

    bm_sign = bmesh.new()
    add_box_bottom(bm_sign, -0.3, fy_front - 1.06, 3.60, 6.60, 0.10, 0.90, bevel=0.008, mat_idx=0)
    sign_obj = build_mesh_object(f"{ASSET_ID}_Sign", bm_sign, ["SLOT_WOOD_DESK"], uv_scale=1.0)
    sign_obj.parent = root_obj
    return root_obj


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
