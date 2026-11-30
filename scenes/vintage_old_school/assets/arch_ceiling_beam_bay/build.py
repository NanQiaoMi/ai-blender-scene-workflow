"""Standalone asset builder: arch_ceiling_beam_bay (7.20 x 9.60 x 0.30 m)."""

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

ASSET_ID = "arch_ceiling_beam_bay"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()
    wx, dy = 7.20, 9.60

    # Upper ceiling slab (z = 0.18 .. 0.30)
    add_box_bottom(bm, 0.0, 0.0, 0.18, wx, dy, 0.12, mat_idx=0)

    # Transverse structural concrete beams aligned to 2.40 m structural bays
    for y_beam in (-4.68, -2.40, 0.0, 2.40, 4.68):
        add_box_bottom(bm, 0.0, y_beam, 0.0, wx, 0.24, 0.18, bevel=0.008, mat_idx=0)

    # Perimeter cornice coving along X walls
    for x_side in (-wx * 0.5 + 0.09, wx * 0.5 - 0.09):
        add_box_bottom(bm, x_side, 0.0, 0.08, 0.18, dy, 0.10, bevel=0.006, mat_idx=0)

    return build_mesh_object(ASSET_ID, bm, ["SLOT_WALL_PLASTER"], uv_scale=0.5)


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
