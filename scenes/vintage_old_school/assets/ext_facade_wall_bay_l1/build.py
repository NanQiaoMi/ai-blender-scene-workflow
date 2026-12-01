"""Standalone asset builder: ext_facade_wall_bay_l1 (0.24 x 2.40 x 3.60 m)."""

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

ASSET_ID = "ext_facade_wall_bay_l1"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()
    wx, dy, hz = 0.24, 2.40, 3.60
    sill_z, head_z = 0.85, 2.65
    open_y = 1.80
    pier_y = (dy - open_y) * 0.5

    # Red-brick exterior cladding matching the 1.80x1.80m classroom window aperture
    add_box_bottom(bm, 0.0, 0.0, 0.0, wx, dy, sill_z, mat_idx=0)
    for sign in (-1.0, 1.0):
        py = sign * (open_y * 0.5 + pier_y * 0.5)
        add_box_bottom(bm, 0.0, py, sill_z, wx, pier_y, head_z - sill_z, mat_idx=0)
    add_box_bottom(bm, 0.0, 0.0, head_z, wx, dy, hz - head_z, mat_idx=0)

    # Raised exterior concrete lintel band & inter-story belt course (SLOT_STUCCO_EXTERIOR = 1)
    add_box_bottom(
        bm, -wx * 0.5 - 0.02, 0.0, head_z, 0.04, open_y + 0.24, 0.16, bevel=0.005, mat_idx=1
    )
    add_box_bottom(bm, -wx * 0.5 - 0.025, 0.0, hz - 0.18, 0.05, dy, 0.18, bevel=0.006, mat_idx=1)

    return build_mesh_object(ASSET_ID, bm, ["SLOT_BRICK_RED", "SLOT_STUCCO_EXTERIOR"], uv_scale=0.5)


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
