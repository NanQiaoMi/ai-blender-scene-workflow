"""Standalone asset builder: env_street_newspaper_kiosk (2.60 x 1.80 x 2.55 m).

Classic 1980s Chinese sidewalk newsstand / book kiosk + vintage green cylindrical postbox
(邮筒) right outside the school gate.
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
    add_cylinder,
    add_lathe,
    build_mesh_object,
    run_build_and_save,
)

ASSET_ID = "env_street_newspaper_kiosk"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()

    # 1. Green-painted wooden/iron sidewalk newspaper kiosk body (SLOT_DADO_GREEN = 0)
    add_box_bottom(bm, -0.25, 0.0, 0.0, 2.05, 1.55, 0.95, bevel=0.008, mat_idx=0)
    # Upper glazed display booth + counter shelf (SLOT_WOOD_DESK = 1, SLOT_GLASS_CLEAR = 2)
    add_box_bottom(bm, -0.25, 0.0, 0.95, 2.00, 1.50, 1.25, mat_idx=2)
    for sx in (-1.22, -0.25, 0.72):
        for sy in (-0.72, 0.72):
            add_box_bottom(bm, sx, sy, 0.95, 0.08, 0.08, 1.25, mat_idx=0)
    add_box_bottom(bm, -0.25, 0.85, 0.92, 1.95, 0.28, 0.05, bevel=0.005, mat_idx=1)

    # Overhanging sloped kiosk roof + rain visor
    add_box(
        bm, (-0.25, 0.08, 2.34), (2.45, 2.05, 0.08), rot_deg=(7.0, 0.0, 0.0), bevel=0.01, mat_idx=0
    )

    # 2. Classic vintage Chinese green cylindrical street postbox (邮筒) standing at x = +1.12
    add_cylinder(bm, (1.12, 0.10, 0.58), 0.19, 0.19, 1.16, segments=18, mat_idx=0)
    add_lathe(
        bm,
        [(0.22, 1.16), (0.21, 1.24), (0.14, 1.32), (0.04, 1.36)],
        segments=18,
        center=(1.12, 0.10, 0.0),
        close_top=True,
        mat_idx=0,
    )

    return build_mesh_object(
        ASSET_ID,
        bm,
        ["SLOT_DADO_GREEN", "SLOT_WOOD_DESK", "SLOT_GLASS_CLEAR"],
        uv_scale=1.0,
    )


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
