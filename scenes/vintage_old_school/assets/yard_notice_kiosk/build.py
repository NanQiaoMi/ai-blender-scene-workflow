"""Standalone asset builder: yard_notice_kiosk (2.40 x 0.55 x 2.35 m).

Upgraded 1980s double-sided school honor bulletin pavilion:
- Concrete footing plinths + timber uprights with diagonal eaves knee-braces;
- Double-pitched corrugated clay-tile mini pavilion roof (SLOT_ROOF_TILE);
- Twin wood-framed glass cabinet doors with center divider stile & brass handles on BOTH sides;
- Dual child meshes (`yard_notice_kiosk_Board` on -Y and `yard_notice_kiosk_BoardBack` on +Y)
  so crisp `notice_kiosk_decal.png` posters display cleanly from both front and courtyard sides.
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
    add_box,
    add_box_bottom,
    add_sphere,
    build_mesh_object,
    run_build_and_save,
)

ASSET_ID = "yard_notice_kiosk"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()
    wx = 2.40

    # 1. Stepped concrete footings (SLOT_CONCRETE_AGED = 2) & timber uprights (SLOT_WOOD_DESK = 0)
    for sx in (-1.02, 1.02):
        add_box_bottom(bm, sx, 0.0, 0.0, 0.22, 0.22, 0.14, bevel=0.006, mat_idx=2)
        add_box_bottom(bm, sx, 0.0, 0.14, 0.16, 0.16, 0.24, bevel=0.006, mat_idx=2)
        add_box_bottom(bm, sx, 0.0, 0.38, 0.11, 0.11, 1.72, bevel=0.004, mat_idx=0)
        for sy in (-0.16, 0.16):
            add_box(
                bm,
                (sx, sy, 1.98),
                (0.055, 0.34, 0.055),
                rot_deg=(-45.0 if sy > 0 else 45.0, 0.0, 0.0),
                bevel=0.003,
                mat_idx=0,
            )

    # 2. Double-sided wooden display cabinet core + twin glazed showcase doors on BOTH -Y and +Y
    add_box_bottom(bm, 0.0, 0.0, 0.85, 1.96, 0.11, 1.12, bevel=0.005, mat_idx=0)
    for face_sign in (-1.0, 1.0):
        fy = face_sign * 0.075
        add_box_bottom(bm, 0.0, fy, 0.86, 1.88, 0.032, 0.055, bevel=0.003, mat_idx=0)
        add_box_bottom(bm, 0.0, fy, 1.90, 1.88, 0.032, 0.055, bevel=0.003, mat_idx=0)
        for mx in (-0.91, 0.0, 0.91):
            add_box_bottom(bm, mx, fy, 0.86, 0.05, 0.032, 1.10, bevel=0.003, mat_idx=0)
        for kx in (-0.06, 0.06):
            add_sphere(
                bm, (kx, face_sign * 0.10, 1.38), 0.016, u_segments=8, v_segments=6, mat_idx=4
            )
        add_box_bottom(bm, 0.0, fy, 0.91, 1.78, 0.006, 1.00, mat_idx=1)

    # 3. Overhanging double-pitched corrugated clay-tile mini pavilion roof (SLOT_ROOF_TILE = 3)
    roof_wx = wx + 0.18
    for side in (-1.0, 1.0):
        add_box(
            bm,
            (0.0, side * 0.24, 2.22),
            (roof_wx, 0.56, 0.055),
            rot_deg=(-side * 24.0, 0.0, 0.0),
            bevel=0.006,
            mat_idx=3,
        )
        for ri in range(9):
            rx = -roof_wx * 0.5 + 0.12 + ri * ((roof_wx - 0.24) / 8.0)
            add_box(
                bm,
                (rx, side * 0.24, 2.255),
                (0.045, 0.54, 0.035),
                rot_deg=(-side * 24.0, 0.0, 0.0),
                mat_idx=3,
            )
    add_box_bottom(bm, 0.0, 0.0, 2.30, roof_wx + 0.04, 0.12, 0.08, bevel=0.01, mat_idx=3)

    kiosk_obj = build_mesh_object(
        ASSET_ID,
        bm,
        [
            "SLOT_WOOD_DESK",
            "SLOT_GLASS_CLEAR",
            "SLOT_CONCRETE_AGED",
            "SLOT_ROOF_TILE",
            "SLOT_METAL_IRON",
        ],
        uv_scale=1.0,
    )

    # Dedicated child bulletin boards on BOTH sides (-Y front and +Y back)
    bm_board = bmesh.new()
    add_box_bottom(bm_board, 0.0, -0.056, 0.92, 1.76, 0.010, 0.98, mat_idx=0)
    board_obj = build_mesh_object(f"{ASSET_ID}_Board", bm_board, ["SLOT_CHALKBOARD"], uv_scale=1.0)
    board_obj.parent = kiosk_obj

    bm_board_back = bmesh.new()
    add_box_bottom(bm_board_back, 0.0, 0.056, 0.92, 1.76, 0.010, 0.98, mat_idx=0)
    board_back_obj = build_mesh_object(
        f"{ASSET_ID}_BoardBack", bm_board_back, ["SLOT_CHALKBOARD"], uv_scale=1.0
    )
    board_back_obj.parent = kiosk_obj
    return kiosk_obj


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
