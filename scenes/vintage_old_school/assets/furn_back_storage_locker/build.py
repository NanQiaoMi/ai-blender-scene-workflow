"""Standalone asset builder: furn_back_storage_locker (2.20 x 0.42 x 1.05 m)."""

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
    add_cylinder,
    build_mesh_object,
    run_build_and_save,
)

ASSET_ID = "furn_back_storage_locker"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()
    wx, dy, hz = 2.20, 0.42, 1.05

    # Plinth, carcass, and overhanging counter top
    add_box_bottom(bm, 0.0, 0.0, 0.0, wx - 0.06, dy - 0.06, 0.08, mat_idx=0)
    add_box_bottom(bm, 0.0, 0.0, 0.08, wx - 0.04, dy - 0.04, hz - 0.11, bevel=0.004, mat_idx=0)
    add_box_bottom(bm, 0.0, 0.0, hz - 0.032, wx, dy, 0.032, bevel=0.004, mat_idx=0)

    # 4 cabinet doors with recessed frames & wooden knobs facing +Y (into classroom)
    num_doors = 4
    door_w = (wx - 0.12) / num_doors
    for i in range(num_doors):
        dx = -wx * 0.5 + 0.06 + (i + 0.5) * door_w
        add_box_bottom(
            bm,
            dx,
            dy * 0.5 - 0.008,
            0.10,
            door_w - 0.012,
            0.022,
            hz - 0.15,
            bevel=0.003,
            mat_idx=0,
        )
        knob_x = dx + (door_w * 0.34 if i % 2 == 0 else -door_w * 0.34)
        add_cylinder(
            bm,
            (knob_x, dy * 0.5 + 0.012, 0.62),
            0.014,
            0.010,
            0.024,
            segments=10,
            rot_deg=(90.0, 0.0, 0.0),
            mat_idx=0,
        )

    return build_mesh_object(ASSET_ID, bm, ["SLOT_WOOD_DESK"], uv_scale=1.0)


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
