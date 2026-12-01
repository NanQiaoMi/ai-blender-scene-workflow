"""Standalone asset builder: env_corner_tuck_shop (5.80 x 4.60 x 3.72 m).

Authentic 1980s-1990s Chinese school-gate corner tuck shop & stationery store
("阳光小卖部 · 文具冷饮"): red-brick & cream-stucco walls, ribbed rain awning with
striped valance & warm hanging enamel porch lamp, wide sliding counter window with candy
jars & hanging colorful snack packets, horizontal signboard plaque (`env_corner_tuck_shop_Sign`),
sidewalk A-frame chalkboard menu (`env_corner_tuck_shop_Menu`), glass-lid ice-cream chest
freezer, soda crates packed with bottles, 4-legged stools, electrical meter box & potted plants.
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

ASSET_ID = "env_corner_tuck_shop"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()
    wx, dy = 5.60, 4.20

    # 1. Stepped concrete shop plinth & doorway stone step (SLOT_CONCRETE_AGED = 4)
    add_box_bottom(bm, 0.0, 0.0, 0.0, wx + 0.30, dy + 0.45, 0.16, bevel=0.01, mat_idx=4)
    add_box_bottom(bm, 1.65, dy * 0.5 + 0.25, 0.0, 1.24, 0.42, 0.14, bevel=0.008, mat_idx=4)

    # 2. Main red-brick lower wall, cream-stucco upper facade (BRICK=0, PLASTER=1)
    add_box_bottom(bm, 0.0, 0.0, 0.16, wx, dy, 1.15, mat_idx=0)
    add_box_bottom(bm, 0.0, 0.0, 1.31, wx, dy, 1.72, mat_idx=1)

    # 3. Wide front sliding counter window + wooden shop door facing +Y (toward school gate)
    front_y = dy * 0.5
    add_box_bottom(bm, -0.75, front_y + 0.01, 1.05, 2.55, 0.04, 1.25, mat_idx=2)
    for dx_m in (-2.00, -1.15, -0.35, 0.50):
        add_box_bottom(bm, dx_m, front_y + 0.03, 1.05, 0.05, 0.06, 1.25, mat_idx=3)
    add_box_bottom(bm, -0.75, front_y + 0.03, 1.05, 2.60, 0.06, 0.05, mat_idx=3)
    add_box_bottom(bm, -0.75, front_y + 0.03, 2.26, 2.60, 0.06, 0.05, mat_idx=3)

    # Protruding wooden service counter ledge + display candy jars, stationery boxes & scale
    add_box_bottom(bm, -0.75, front_y + 0.16, 0.98, 2.68, 0.32, 0.07, bevel=0.006, mat_idx=2)
    for jx in (-1.68, -1.45, -1.22, -0.98):
        add_cylinder(bm, (jx, front_y + 0.18, 1.15), 0.065, 0.062, 0.20, segments=12, mat_idx=1)
        add_cylinder(
            bm,
            (jx, front_y + 0.18, 1.265),
            0.068,
            0.068,
            0.032,
            segments=12,
            mat_idx=0 if jx < -1.3 else 3,
        )
    add_box_bottom(bm, -0.30, front_y + 0.18, 1.05, 0.32, 0.20, 0.12, bevel=0.004, mat_idx=0)
    add_box_bottom(bm, 0.15, front_y + 0.18, 1.05, 0.26, 0.18, 0.09, bevel=0.004, mat_idx=3)

    # Hanging string of colorful snack packets / small toys under counter eaves
    add_cylinder(
        bm,
        (-0.75, front_y + 0.24, 2.22),
        0.005,
        0.005,
        2.30,
        segments=8,
        rot_deg=(0.0, 90.0, 0.0),
        mat_idx=5,
    )
    for si in range(7):
        sx = -1.72 + si * 0.32
        add_box_bottom(
            bm,
            sx,
            front_y + 0.24,
            1.92,
            0.13,
            0.035,
            0.24,
            bevel=0.006,
            mat_idx=0 if si % 2 == 0 else 1,
        )

    # Right-side shop wooden entrance door with upper window pane & brass doorknob
    add_box_bottom(bm, 1.65, front_y + 0.02, 0.16, 1.08, 0.06, 2.15, bevel=0.005, mat_idx=2)
    add_sphere(bm, (1.22, front_y + 0.07, 1.18), 0.028, u_segments=10, v_segments=8, mat_idx=5)

    # Side gable electrical meter box + vertical steel feeder conduit + ceramic water vat
    add_box_bottom(bm, wx * 0.5 + 0.06, 0.65, 1.55, 0.14, 0.28, 0.36, bevel=0.005, mat_idx=5)
    add_cylinder(bm, (wx * 0.5 + 0.05, 0.65, 2.38), 0.014, 0.014, 1.35, segments=8, mat_idx=5)
    add_lathe(
        bm,
        [(0.16, 0.16), (0.24, 0.36), (0.26, 0.56), (0.22, 0.68)],
        segments=16,
        center=(2.48, front_y + 0.42, 0.0),
        close_bottom=True,
        mat_idx=0,
    )

    # 4. Overhanging corrugated awning canopy, striped valance & glowing enamel porch lamp
    add_box(
        bm,
        (0.0, front_y + 0.62, 2.58),
        (wx + 0.24, 1.35, 0.055),
        rot_deg=(12.0, 0.0, 0.0),
        bevel=0.006,
        mat_idx=5,
    )
    for ri in range(15):
        rx = -wx * 0.5 + 0.18 + ri * (wx / 15.0)
        add_box(
            bm,
            (rx, front_y + 0.62, 2.615),
            (0.045, 1.32, 0.035),
            rot_deg=(12.0, 0.0, 0.0),
            mat_idx=5,
        )
    # Alternating green & cream striped front awning valance + 3 steel support columns
    for vi in range(16):
        vx = -wx * 0.5 - 0.08 + (vi + 0.5) * ((wx + 0.16) / 16.0)
        add_box_bottom(
            bm,
            vx,
            front_y + 1.28,
            2.33,
            (wx + 0.14) / 16.0,
            0.025,
            0.14,
            mat_idx=3 if vi % 2 == 0 else 1,
        )
    for bx in (-2.35, 0.0, 2.35):
        add_cylinder(bm, (bx, front_y + 1.15, 1.32), 0.028, 0.028, 2.32, segments=10, mat_idx=5)
    # Hanging vintage enamel porch lamp & glowing bulb under awning center
    add_cylinder(bm, (0.65, front_y + 0.55, 2.46), 0.012, 0.012, 0.22, segments=8, mat_idx=5)
    add_cylinder(bm, (0.65, front_y + 0.55, 2.33), 0.04, 0.16, 0.09, segments=14, mat_idx=3)
    add_sphere(bm, (0.65, front_y + 0.55, 2.28), 0.035, u_segments=10, v_segments=8, mat_idx=1)

    # 5. Pitched clay-tile roof with corrugated tile ribs (z = 3.03 .. 3.72, mat_idx=6)
    for side in (-1.0, 1.0):
        add_box(
            bm,
            (0.0, side * 1.15, 3.36),
            (wx + 0.55, 2.45, 0.12),
            rot_deg=(-side * 16.0, 0.0, 0.0),
            bevel=0.01,
            mat_idx=6,
        )
        for ri in range(13):
            rx = -wx * 0.5 - 0.15 + ri * ((wx + 0.30) / 12.0)
            add_box(
                bm,
                (rx, side * 1.15, 3.425),
                (0.06, 2.42, 0.05),
                rot_deg=(-side * 16.0, 0.0, 0.0),
                mat_idx=6,
            )
    add_box_bottom(bm, 0.0, 0.0, 3.62, wx + 0.58, 0.18, 0.12, bevel=0.015, mat_idx=6)

    # 6. Street props outside: glass-top freezer, bottle-packed crates, stools & A-frame stand
    add_box_bottom(bm, -1.65, front_y + 0.55, 0.16, 1.08, 0.64, 0.72, bevel=0.010, mat_idx=1)
    add_box_bottom(bm, -1.65, front_y + 0.55, 0.88, 1.12, 0.68, 0.08, bevel=0.006, mat_idx=5)
    add_box_bottom(bm, -1.65, front_y + 0.55, 0.96, 0.96, 0.52, 0.02, mat_idx=4)

    # Two stacks of soda crates packed with 3x4 glass soda bottles
    for cx_s, cy_off, cz_base, rz in (
        (0.45, 0.52, 0.16, 0.0),
        (0.45, 0.50, 0.48, 8.0),
        (0.95, 0.48, 0.16, -6.0),
    ):
        add_box_bottom(
            bm,
            cx_s,
            front_y + cy_off,
            cz_base,
            0.44,
            0.34,
            0.24,
            rot_deg=(0.0, 0.0, rz),
            bevel=0.005,
            mat_idx=3,
        )
        if cz_base > 0.3 or cx_s > 0.8:
            for bi_x in (-0.13, -0.045, 0.045, 0.13):
                for bi_y in (-0.08, 0.0, 0.08):
                    add_cylinder(
                        bm,
                        (cx_s + bi_x, front_y + cy_off + bi_y, cz_base + 0.24),
                        0.028,
                        0.016,
                        0.22,
                        segments=8,
                        mat_idx=3,
                    )

    # True 4-legged vintage wooden stools with cross stretchers
    for sx in (-0.35, -0.95):
        sy = front_y + 0.78
        add_box_bottom(bm, sx, sy, 0.54, 0.32, 0.32, 0.032, bevel=0.005, mat_idx=2)
        for lx in (-0.11, 0.11):
            for ly in (-0.11, 0.11):
                add_box_bottom(
                    bm, sx + lx, sy + ly, 0.16, 0.034, 0.034, 0.38, bevel=0.003, mat_idx=2
                )
        for sz in (0.28, 0.46):
            add_box_bottom(bm, sx, sy - 0.11, sz, 0.22, 0.024, 0.028, mat_idx=2)
            add_box_bottom(bm, sx, sy + 0.11, sz, 0.22, 0.024, 0.028, mat_idx=2)

    # Wooden A-frame chalkboard easel stand on sidewalk right corner (x = +2.35, y = front_y + 1.05)
    ax, ay = 2.22, front_y + 1.05
    add_box(
        bm,
        (ax, ay + 0.11, 0.48),
        (0.56, 0.04, 0.94),
        rot_deg=(-12.0, 0.0, 14.0),
        bevel=0.004,
        mat_idx=2,
    )
    add_box(
        bm,
        (ax, ay - 0.11, 0.48),
        (0.56, 0.04, 0.94),
        rot_deg=(12.0, 0.0, 14.0),
        bevel=0.004,
        mat_idx=2,
    )

    shop_obj = build_mesh_object(
        ASSET_ID,
        bm,
        [
            "SLOT_BRICK_RED",
            "SLOT_WALL_PLASTER",
            "SLOT_WOOD_DESK",
            "SLOT_DADO_GREEN",
            "SLOT_CONCRETE_AGED",
            "SLOT_METAL_IRON",
            "SLOT_ROOF_TILE",
        ],
        uv_scale=0.6,
    )

    # Dedicated child signboard plaque so `tuck_shop_sign_decal.png` maps 1:1 cleanly
    bm_sign = bmesh.new()
    add_box_bottom(bm_sign, 0.0, front_y + 0.22, 2.74, 3.60, 0.08, 0.82, bevel=0.006, mat_idx=0)
    sign_obj = build_mesh_object(f"{ASSET_ID}_Sign", bm_sign, ["SLOT_WOOD_DESK"], uv_scale=1.0)
    sign_obj.parent = shop_obj

    # Dedicated child A-frame chalkboard menu face (`tuck_shop_menu_decal.png`)
    # Built axis-aligned in local mesh space and posed via object transform so Generated UV is 1:1.
    bm_menu = bmesh.new()
    add_box(bm_menu, (0.0, 0.0, 0.0), (0.48, 0.016, 0.72), mat_idx=0)
    menu_obj = build_mesh_object(f"{ASSET_ID}_Menu", bm_menu, ["SLOT_CHALKBOARD"], uv_scale=1.0)
    menu_obj.location = (ax, ay + 0.145, 0.54)
    menu_obj.rotation_euler = (math.radians(-12.0), 0.0, math.radians(14.0))
    menu_obj.parent = shop_obj
    return shop_obj


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
