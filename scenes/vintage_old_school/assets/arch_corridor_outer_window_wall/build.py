"""Standalone asset builder: arch_corridor_outer_window_wall (0.24 x 12.00 x 3.60 m)."""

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

ASSET_ID = "arch_corridor_outer_window_wall"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()
    wx, dy, hz = 0.24, 12.00, 3.60
    sill_z, head_z = 1.05, 2.75
    dado_h = 1.22

    # Continuous lower parapet wall below corridor windows (0.00 .. 1.05) in green dado
    add_box_bottom(bm, 0.0, 0.0, 0.0, wx, dy, sill_z, mat_idx=1)
    # Continuous upper lintel beam above corridor windows (2.75 .. 3.60) in plaster
    add_box_bottom(bm, 0.0, 0.0, head_z, wx, dy, hz - head_z, mat_idx=0)

    # 5 structural bays along 12.0 m (2.40 m each) with 1.80 m wide glazed openings
    for i in range(6):
        py = -dy * 0.5 + i * 2.40
        pw = 0.30 if i in (0, 5) else 0.54
        pc = py + (0.15 if i == 0 else (-0.15 if i == 5 else 0.0))
        add_box_bottom(bm, 0.0, pc, sill_z, wx, pw, dado_h - sill_z, mat_idx=1)
        add_box_bottom(bm, 0.0, pc, dado_h, wx, pw, head_z - dado_h, mat_idx=0)

    # Mullion frames & thin glass panes inside each of the 5 corridor window bays
    for bay in range(5):
        cy = -dy * 0.5 + (bay + 0.5) * 2.40
        open_w = 1.86
        win_h = head_z - sill_z
        # Sill cap & window perimeter frame
        add_box_bottom(
            bm, -0.02, cy, sill_z - 0.03, wx + 0.06, open_w + 0.08, 0.04, bevel=0.004, mat_idx=1
        )
        # Vertical & horizontal muntins
        for dy_m in (-0.46, 0.0, 0.46):
            add_box_bottom(bm, 0.0, cy + dy_m, sill_z, 0.055, 0.028, win_h, mat_idx=1)
        for dz_m in (0.55, 1.15):
            add_box_bottom(bm, 0.0, cy, sill_z + dz_m, 0.055, open_w, 0.032, mat_idx=1)
        # Clear glass pane (SLOT_GLASS_CLEAR = index 2)
        add_box_bottom(bm, 0.0, cy, sill_z + 0.02, 0.008, open_w, win_h - 0.04, mat_idx=2)

    return build_mesh_object(
        ASSET_ID,
        bm,
        ["SLOT_WALL_PLASTER", "SLOT_DADO_GREEN", "SLOT_GLASS_CLEAR"],
        uv_scale=0.5,
    )


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
