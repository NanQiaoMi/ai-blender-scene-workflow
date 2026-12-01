"""Standalone asset builder: env_street_newspaper_kiosk (2.60 x 1.80 x 2.55 m).

Detailed 1980s Chinese sidewalk newsstand / book kiosk + vintage green cylindrical
postbox (邮筒) with stacked folded newspapers, interior magazine shelf, and embossed
rain-hood mail slot.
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

    # 1. Green-painted paneled kiosk base & molded corner rails (SLOT_DADO_GREEN = 0)
    add_box_bottom(bm, -0.25, 0.0, 0.0, 2.12, 1.62, 0.08, bevel=0.006, mat_idx=0)
    add_box_bottom(bm, -0.25, 0.0, 0.08, 2.05, 1.55, 0.87, bevel=0.008, mat_idx=0)
    # Recessed decorative wainscoting moldings on street-facing side (+Y)
    for mx in (-0.82, 0.32):
        add_box_bottom(bm, mx, 0.785, 0.20, 0.86, 0.025, 0.62, bevel=0.004, mat_idx=0)

    # Upper glazed display booth + interior shelving + exterior wooden counter shelf
    add_box_bottom(bm, -0.25, 0.0, 0.95, 2.00, 1.50, 1.25, mat_idx=2)
    for sx in (-1.22, -0.25, 0.72):
        for sy in (-0.72, 0.72):
            add_box_bottom(bm, sx, sy, 0.95, 0.08, 0.08, 1.25, mat_idx=0)
    add_box_bottom(bm, -0.25, 0.85, 0.92, 1.98, 0.30, 0.055, bevel=0.005, mat_idx=1)

    # Interior display board + hanging magazine strips + folded newspaper stacks (mat 3 = paper)
    add_box_bottom(bm, -0.25, -0.20, 1.38, 1.72, 0.04, 0.62, mat_idx=1)
    for mx in (-0.95, -0.52, -0.08, 0.36):
        add_box_bottom(bm, mx, -0.16, 1.44, 0.30, 0.025, 0.44, mat_idx=3)
    for nx, nz_off, rot_z in ((-0.75, 0.98, 4.0), (-0.32, 0.98, -6.0), (0.14, 0.98, 2.0)):
        for stack_i in range(4):
            add_box_bottom(
                bm,
                nx,
                0.86,
                nz_off + stack_i * 0.018,
                0.32,
                0.24,
                0.015,
                rot_deg=(0.0, 0.0, rot_z + stack_i * 2.5),
                mat_idx=3,
            )

    # Overhanging sloped kiosk roof + rain visor + header fascia strip
    add_box(
        bm, (-0.25, 0.08, 2.34), (2.45, 2.05, 0.08), rot_deg=(7.0, 0.0, 0.0), bevel=0.01, mat_idx=0
    )
    add_box_bottom(bm, -0.25, 0.82, 2.15, 2.10, 0.06, 0.16, bevel=0.004, mat_idx=0)

    # 2. Vintage Chinese green cylindrical postbox (邮筒) with collar bands & mail slot
    px, py = 1.12, 0.10
    add_cylinder(bm, (px, py, 0.06), 0.22, 0.22, 0.12, segments=18, mat_idx=0)
    add_cylinder(bm, (px, py, 0.62), 0.19, 0.19, 1.04, segments=18, mat_idx=0)
    for rz in (0.42, 0.88, 1.14):
        add_cylinder(bm, (px, py, rz), 0.205, 0.205, 0.032, segments=18, mat_idx=0)
    # Angled steel rain-hood mail slot & small pickup door on street-facing (+Y) side
    add_box(bm, (px, py + 0.185, 0.98), (0.20, 0.06, 0.055), rot_deg=(-22.0, 0.0, 0.0), mat_idx=0)
    add_box_bottom(bm, px, py + 0.185, 0.50, 0.18, 0.03, 0.26, bevel=0.003, mat_idx=0)
    add_lathe(
        bm,
        [(0.22, 1.16), (0.21, 1.24), (0.14, 1.32), (0.04, 1.36)],
        segments=18,
        center=(px, py, 0.0),
        close_top=True,
        mat_idx=0,
    )

    return build_mesh_object(
        ASSET_ID,
        bm,
        ["SLOT_DADO_GREEN", "SLOT_WOOD_DESK", "SLOT_GLASS_CLEAR", "SLOT_WALL_PLASTER"],
        uv_scale=1.0,
    )


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
