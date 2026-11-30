"""Standalone asset builder: arch_wall_window_bay_frame (0.24 x 2.40 x 3.60 m).

Conforms to `docs/ARCH_GRID.md`:
- Structural bay width along Y = 2.40 m, wall thickness along X = 0.24 m, height = 3.60 m.
- True 3D window opening: 1.80 m wide (y = -0.90..+0.90) x 1.80 m tall (z = 0.85..2.65).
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
    add_box_bottom,
    build_mesh_object,
    run_build_and_save,
)

ASSET_ID = "arch_wall_window_bay_frame"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()
    wx, dy, hz = 0.24, 2.40, 3.60
    sill_z, head_z = 0.85, 2.65
    open_y = 1.80
    pier_y = (dy - open_y) * 0.5  # 0.30 m left/right piers
    dado_h = 1.22

    # Spandrel below sill (0.00 .. 0.85) in green dado
    add_box_bottom(bm, 0.0, 0.0, 0.0, wx, dy, sill_z, mat_idx=1)

    # Left & right structural piers split at dado height (1.22 m)
    for sign in (-1.0, 1.0):
        py = sign * (open_y * 0.5 + pier_y * 0.5)
        add_box_bottom(bm, 0.0, py, sill_z, wx, pier_y, dado_h - sill_z, mat_idx=1)
        add_box_bottom(bm, 0.0, py, dado_h, wx, pier_y, head_z - dado_h, mat_idx=0)

    # Lintel wall above window (2.65 .. 3.60) in upper plaster
    add_box_bottom(bm, 0.0, 0.0, head_z, wx, dy, hz - head_z, mat_idx=0)

    # Interior wooden window sill board & outer timber jamb frame (SLOT_WOOD_DESK = index 2)
    add_box_bottom(
        bm, 0.03, 0.0, sill_z - 0.035, wx + 0.08, open_y + 0.10, 0.04, bevel=0.005, mat_idx=2
    )
    # Fixed perimeter casing inside reveal
    frame_t = 0.055
    add_box_bottom(bm, 0.0, 0.0, head_z - frame_t, 0.12, open_y, frame_t, bevel=0.003, mat_idx=2)
    for sign in (-1.0, 1.0):
        add_box_bottom(
            bm,
            0.0,
            sign * (open_y * 0.5 - frame_t * 0.5),
            sill_z,
            0.12,
            frame_t,
            head_z - sill_z,
            bevel=0.003,
            mat_idx=2,
        )
    # Horizontal transom bar at z = 2.17 m (separating casement below & hopper above)
    add_box_bottom(bm, 0.0, 0.0, 2.14, 0.11, open_y - 2 * frame_t, 0.06, bevel=0.003, mat_idx=2)

    # Interior baseboard & dado rail trim on +X face
    add_box_bottom(bm, wx * 0.5 + 0.01, 0.0, 0.0, 0.02, dy, 0.11, bevel=0.003, mat_idx=1)
    for sign in (-1.0, 1.0):
        py = sign * (open_y * 0.5 + pier_y * 0.5)
        add_box_bottom(
            bm, wx * 0.5 + 0.01, py, dado_h - 0.03, 0.02, pier_y, 0.05, bevel=0.003, mat_idx=1
        )

    return build_mesh_object(
        ASSET_ID,
        bm,
        ["SLOT_WALL_PLASTER", "SLOT_DADO_GREEN", "SLOT_WOOD_DESK"],
        uv_scale=0.6,
    )


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
