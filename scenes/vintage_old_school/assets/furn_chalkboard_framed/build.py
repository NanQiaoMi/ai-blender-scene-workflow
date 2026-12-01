"""Standalone asset builder: furn_chalkboard_framed (3.80 x 0.14 x 1.28 m)."""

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

ASSET_ID = "furn_chalkboard_framed"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()
    wx, _dy, hz = 3.80, 0.14, 1.28
    frame_w = 0.065
    frame_d = 0.065

    # Recessed slate chalkboard surface (SLOT_CHALKBOARD = index 1)
    add_box_bottom(
        bm,
        0.0,
        0.025,
        frame_w,
        wx - 2 * frame_w + 0.01,
        0.022,
        hz - 2 * frame_w + 0.01,
        mat_idx=1,
    )

    # Outer beveled wooden perimeter frame (SLOT_WOOD_DESK = index 0)
    add_box_bottom(bm, 0.0, 0.015, 0.0, wx, frame_d, frame_w, bevel=0.004, mat_idx=0)
    add_box_bottom(bm, 0.0, 0.015, hz - frame_w, wx, frame_d, frame_w, bevel=0.004, mat_idx=0)
    for sx in (-1.0, 1.0):
        add_box_bottom(
            bm,
            sx * (wx * 0.5 - frame_w * 0.5),
            0.015,
            frame_w,
            frame_w,
            frame_d,
            hz - 2 * frame_w,
            bevel=0.004,
            mat_idx=0,
        )

    # Protruding full-width wooden chalk tray along bottom front (-Y)
    add_box_bottom(bm, 0.0, -0.032, 0.0, wx - 0.04, 0.095, 0.022, bevel=0.003, mat_idx=0)
    add_box_bottom(bm, 0.0, -0.072, 0.020, wx - 0.04, 0.016, 0.028, bevel=0.002, mat_idx=0)

    return build_mesh_object(ASSET_ID, bm, ["SLOT_WOOD_DESK", "SLOT_CHALKBOARD"], uv_scale=0.8)


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
