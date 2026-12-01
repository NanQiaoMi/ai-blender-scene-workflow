"""Standalone asset builder: yard_guard_booth_small (3.20 x 2.80 x 2.95 m).

Upgraded 1980s Chinese school gatehouse / guard booth with multi-material brick walls,
concrete plinth/sills/lintels, recessed green-framed check-in windows with glass on both
street (-Y) and gate (-X) sides, courtyard wooden entry door (+Y), and ribbed clay-tile roof.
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
    build_mesh_object,
    run_build_and_save,
)

ASSET_ID = "yard_guard_booth_small"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()
    wx, dy = 3.20, 2.80

    # 1. Concrete foundation plinth (SLOT_CONCRETE_AGED = 1) & red-brick body (SLOT_BRICK_RED = 0)
    add_box_bottom(bm, 0.0, 0.0, 0.0, wx + 0.16, dy + 0.16, 0.20, bevel=0.008, mat_idx=1)
    add_box_bottom(bm, 0.0, 0.0, 0.20, wx, dy, 2.18, bevel=0.006, mat_idx=0)
    # Concrete eaves cornice trim
    add_box_bottom(bm, 0.0, 0.0, 2.30, wx + 0.12, dy + 0.12, 0.10, bevel=0.006, mat_idx=1)

    # 2. Street-facing (-Y) check-in window: concrete sill/lintel + green frame + glass
    wy_s = -dy * 0.5
    add_box_bottom(bm, 0.0, wy_s - 0.06, 0.96, 1.48, 0.14, 0.09, bevel=0.005, mat_idx=1)
    add_box_bottom(bm, 0.0, wy_s - 0.04, 2.02, 1.52, 0.10, 0.11, bevel=0.005, mat_idx=1)
    add_box_bottom(bm, 0.0, wy_s - 0.015, 1.05, 1.32, 0.02, 0.97, mat_idx=3)  # glass
    for mx in (-0.64, -0.22, 0.22, 0.64):
        add_box_bottom(bm, mx, wy_s - 0.03, 1.05, 0.045, 0.05, 0.97, mat_idx=2)
    for mz in (1.05, 1.52, 1.98):
        add_box_bottom(bm, 0.0, wy_s - 0.03, mz, 1.32, 0.05, 0.045, mat_idx=2)

    # 3. Gate-facing (-X) sliding pass-through window so the guard watches the iron gate
    wx_w = -wx * 0.5
    add_box_bottom(bm, wx_w - 0.06, 0.0, 0.96, 0.14, 1.28, 0.09, bevel=0.005, mat_idx=1)
    add_box_bottom(bm, wx_w - 0.04, 0.0, 2.02, 0.10, 1.32, 0.11, bevel=0.005, mat_idx=1)
    add_box_bottom(bm, wx_w - 0.015, 0.0, 1.05, 0.02, 1.14, 0.97, mat_idx=3)  # glass
    for my in (-0.55, 0.0, 0.55):
        add_box_bottom(bm, wx_w - 0.03, my, 1.05, 0.05, 0.045, 0.97, mat_idx=2)
    for mz in (1.05, 1.52, 1.98):
        add_box_bottom(bm, wx_w - 0.03, 0.0, mz, 0.05, 1.14, 0.045, mat_idx=2)

    # 4. Courtyard-facing (+Y) wooden entry door (SLOT_WOOD_DESK = 4)
    wy_n = dy * 0.5
    add_box_bottom(bm, 0.45, wy_n + 0.02, 0.20, 0.92, 0.06, 2.02, bevel=0.004, mat_idx=2)
    add_box_bottom(bm, 0.45, wy_n + 0.035, 0.22, 0.80, 0.04, 1.94, bevel=0.004, mat_idx=4)

    # 5. Overhanging pitched clay-tile roof with corrugated ribs & ridge cap (SLOT_ROOF_TILE = 5)
    for side in (-1.0, 1.0):
        add_box(
            bm,
            (0.0, side * 0.85, 2.66),
            (wx + 0.58, 1.88, 0.10),
            rot_deg=(-side * 19.0, 0.0, 0.0),
            bevel=0.01,
            mat_idx=5,
        )
        for rx_i in range(-7, 8):
            add_box(
                bm,
                (rx_i * 0.25, side * 0.85, 2.71),
                (0.05, 1.86, 0.045),
                rot_deg=(-side * 19.0, 0.0, 0.0),
                mat_idx=5,
            )
    add_box_bottom(bm, 0.0, 0.0, 2.86, wx + 0.62, 0.20, 0.12, bevel=0.015, mat_idx=5)

    return build_mesh_object(
        ASSET_ID,
        bm,
        [
            "SLOT_BRICK_RED",
            "SLOT_CONCRETE_AGED",
            "SLOT_DADO_GREEN",
            "SLOT_GLASS_CLEAR",
            "SLOT_WOOD_DESK",
            "SLOT_ROOF_TILE",
        ],
        uv_scale=0.6,
    )


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
