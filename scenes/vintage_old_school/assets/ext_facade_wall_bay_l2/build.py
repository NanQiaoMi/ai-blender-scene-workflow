"""Standalone asset builder: ext_facade_wall_bay_l2 (0.24 x 12.24 x 3.60 m)."""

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

ASSET_ID = "ext_facade_wall_bay_l2"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()
    wx, dy, hz = 0.24, 12.24, 3.60
    sill_z, head_z = 0.85, 2.65

    # Continuous lower spandrel & upper frieze band
    add_box_bottom(bm, 0.0, 0.0, 0.0, wx, dy, sill_z, mat_idx=0)
    add_box_bottom(bm, 0.0, 0.0, head_z, wx, dy, hz - head_z, mat_idx=0)
    # Upper concrete roof cornice & belt course (SLOT_STUCCO_EXTERIOR = index 1)
    add_box_bottom(bm, -wx * 0.5 - 0.03, 0.0, hz - 0.22, 0.06, dy, 0.22, bevel=0.008, mat_idx=1)
    add_box_bottom(bm, -wx * 0.5 - 0.025, 0.0, 0.0, 0.05, dy, 0.14, bevel=0.006, mat_idx=1)

    # 5 second-floor red-brick window bays with piers, concrete sills, lintels & muntin windows
    for i in range(6):
        py = -6.0 + i * 2.40
        pw = 0.42 if i in (0, 5) else 0.60
        pc = py + (0.09 if i == 0 else (-0.09 if i == 5 else 0.0))
        add_box_bottom(bm, 0.0, pc, sill_z, wx, pw, head_z - sill_z, mat_idx=0)
        # Subtle protruding red-brick pilaster relief between bays
        add_box_bottom(bm, -wx * 0.5 - 0.025, pc, 0.0, 0.05, 0.34, hz, bevel=0.005, mat_idx=0)

    for bay in range(5):
        cy = -6.0 + (bay + 0.5) * 2.40
        ow = 1.80
        oh = head_z - sill_z
        # Exterior concrete sill & lintel
        add_box_bottom(
            bm, -wx * 0.5 - 0.05, cy, sill_z - 0.10, 0.12, ow + 0.16, 0.11, bevel=0.005, mat_idx=1
        )
        add_box_bottom(
            bm, -wx * 0.5 - 0.02, cy, head_z, 0.04, ow + 0.20, 0.14, bevel=0.005, mat_idx=1
        )
        # Recessed backing & multi-pane window mullions
        add_box_bottom(bm, 0.05, cy, sill_z, 0.04, ow, oh, mat_idx=1)
        for dy_m in (-0.45, 0.0, 0.45):
            add_box_bottom(bm, -0.02, cy + dy_m, sill_z, 0.06, 0.035, oh, mat_idx=1)
        for dz_m in (0.45, 0.90, 1.32):
            add_box_bottom(bm, -0.02, cy, sill_z + dz_m, 0.06, ow, 0.035, mat_idx=1)

    return build_mesh_object(ASSET_ID, bm, ["SLOT_BRICK_RED", "SLOT_STUCCO_EXTERIOR"], uv_scale=0.5)


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
