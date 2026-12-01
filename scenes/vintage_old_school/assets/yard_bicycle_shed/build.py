"""Standalone asset builder: yard_bicycle_shed (2.60 x 6.40 x 2.45 m)."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import bmesh  # noqa: E402
import bpy  # noqa: E402

from scenes.vintage_old_school.assets._geo_utils import (  # noqa: E402
    add_box,
    add_box_bottom,
    add_cylinder,
    build_mesh_object,
    run_build_and_save,
)

ASSET_ID = "yard_bicycle_shed"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()
    wx, dy, _hz = 2.60, 6.40, 2.45

    # Low concrete pad + rear red-brick half-wall along -X (SLOT_BRICK_RED = index 1)
    add_box_bottom(bm, 0.0, 0.0, 0.0, wx, dy, 0.08, mat_idx=1)
    add_box_bottom(bm, -wx * 0.5 + 0.12, 0.0, 0.08, 0.24, dy, 1.35, mat_idx=1)

    # Tubular steel support posts & roof purlins (SLOT_METAL_IRON = index 0)
    for py in (-2.95, -0.98, 0.98, 2.95):
        add_cylinder(bm, (-wx * 0.5 + 0.14, py, 1.05), 0.036, 0.036, 1.98, segments=10, mat_idx=0)
        add_cylinder(bm, (wx * 0.5 - 0.14, py, 1.20), 0.036, 0.036, 2.28, segments=10, mat_idx=0)
        # Sloped roof rafter truss bar
        add_box(bm, (0.0, py, 2.18), (wx + 0.18, 0.045, 0.055), rot_deg=(0.0, -7.5, 0.0), mat_idx=0)

    # Corrugated metal mono-pitch canopy roof tilted down toward -X
    add_box(
        bm,
        (0.0, 0.0, 2.26),
        (wx + 0.30, dy + 0.25, 0.05),
        rot_deg=(0.0, -7.5, 0.0),
        bevel=0.006,
        mat_idx=0,
    )
    for i in range(18):
        ry = -dy * 0.5 + (i + 0.5) * (dy / 18.0)
        add_box(bm, (0.0, ry, 2.295), (wx + 0.28, 0.05, 0.025), rot_deg=(0.0, -7.5, 0.0), mat_idx=0)

    return build_mesh_object(ASSET_ID, bm, ["SLOT_METAL_IRON", "SLOT_BRICK_RED"], uv_scale=0.6)


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
