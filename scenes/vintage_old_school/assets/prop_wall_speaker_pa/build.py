"""Standalone asset builder: prop_wall_speaker_pa (0.28 x 0.16 x 0.34 m)."""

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

ASSET_ID = "prop_wall_speaker_pa"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()
    wx, dy, hz = 0.28, 0.16, 0.34

    # Vintage tilted wooden PA broadcast speaker box
    add_box_bottom(bm, 0.0, 0.0, 0.0, wx, dy, hz, rot_deg=(8.0, 0.0, 0.0), bevel=0.006, mat_idx=0)

    # Front horizontal louvered speaker grille slats facing -Y
    for i in range(7):
        sz = 0.065 + i * 0.036
        add_box_bottom(
            bm, 0.0, -dy * 0.5 - 0.006, sz, wx - 0.05, 0.012, 0.016, bevel=0.002, mat_idx=0
        )

    return build_mesh_object(ASSET_ID, bm, ["SLOT_WOOD_DESK"], uv_scale=2.5)


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
