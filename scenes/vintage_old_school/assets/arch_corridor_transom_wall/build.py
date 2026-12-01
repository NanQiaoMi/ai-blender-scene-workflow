"""Standalone asset builder: arch_corridor_transom_wall (0.24 x 7.20 x 3.60 m)."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import bmesh  # noqa: E402
import bpy  # noqa: E402

from scenes.vintage_old_school.assets._geo_utils import (  # noqa: E402
    add_box_bottom,
    build_mesh_object,
    run_build_and_save,
)

ASSET_ID = "arch_corridor_transom_wall"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()
    wx, dy, hz = 0.24, 7.20, 3.60
    dado_h = 1.22
    transom_bot, transom_top = 2.18, 2.86

    # Solid lower dado wall (0.00 .. 1.22) and mid plaster wall (1.22 .. 2.18)
    add_box_bottom(bm, 0.0, 0.0, 0.0, wx, dy, dado_h, mat_idx=1)
    add_box_bottom(bm, 0.0, 0.0, dado_h, wx, dy, transom_bot - dado_h, mat_idx=0)
    # Upper lintel above transom strip (2.86 .. 3.60)
    add_box_bottom(bm, 0.0, 0.0, transom_top, wx, dy, hz - transom_top, mat_idx=0)

    # 3 high corridor-to-classroom clerestory transom windows separated by piers
    for i in range(4):
        py = -dy * 0.5 + i * 2.40
        pw = 0.30 if i in (0, 3) else 0.52
        pc = py + (0.15 if i == 0 else (-0.15 if i == 3 else 0.0))
        add_box_bottom(bm, 0.0, pc, transom_bot, wx, pw, transom_top - transom_bot, mat_idx=0)

    for bay in range(3):
        cy = -dy * 0.5 + (bay + 0.5) * 2.40
        tw = 1.88
        th = transom_top - transom_bot
        add_box_bottom(bm, 0.0, cy, transom_bot, 0.08, tw, 0.04, mat_idx=1)
        add_box_bottom(bm, 0.0, cy, transom_top - 0.04, 0.08, tw, 0.04, mat_idx=1)
        for dy_m in (-0.47, 0.0, 0.47):
            add_box_bottom(bm, 0.0, cy + dy_m, transom_bot, 0.055, 0.028, th, mat_idx=1)
        add_box_bottom(bm, 0.0, cy, transom_bot + 0.04, 0.008, tw, th - 0.08, mat_idx=2)

    # Dado rail & baseboard on both classroom (-X) and corridor (+X) faces
    for side in (-1.0, 1.0):
        add_box_bottom(
            bm, side * (wx * 0.5 + 0.01), 0.0, dado_h - 0.03, 0.02, dy, 0.05, bevel=0.003, mat_idx=1
        )
        add_box_bottom(
            bm, side * (wx * 0.5 + 0.01), 0.0, 0.0, 0.02, dy, 0.11, bevel=0.003, mat_idx=1
        )

    return build_mesh_object(
        ASSET_ID,
        bm,
        ["SLOT_WALL_PLASTER", "SLOT_DADO_GREEN", "SLOT_GLASS_CLEAR"],
        uv_scale=0.5,
    )


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
