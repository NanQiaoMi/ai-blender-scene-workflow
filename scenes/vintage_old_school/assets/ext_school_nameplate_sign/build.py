"""Standalone asset builder: ext_school_nameplate_sign (0.06 x 0.36 x 1.45 m)."""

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

ASSET_ID = "ext_school_nameplate_sign"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()
    wx, dy, hz = 0.06, 0.36, 1.45

    # Vertical wooden "东风小学" school plaque with beveled outer border
    add_box_bottom(bm, 0.0, 0.0, 0.0, wx, dy, hz, bevel=0.008, mat_idx=0)
    add_box_bottom(
        bm, -wx * 0.5 - 0.006, 0.0, 0.05, 0.012, dy - 0.07, hz - 0.10, bevel=0.003, mat_idx=0
    )

    return build_mesh_object(ASSET_ID, bm, ["SLOT_WOOD_DESK"], uv_scale=1.5)


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
