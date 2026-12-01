"""Standalone asset builder: ext_balcony_railing_l2 (0.12 x 12.00 x 1.08 m)."""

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

ASSET_ID = "ext_balcony_railing_l2"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()
    dy, hz = 12.00, 1.08

    # Top flat steel handrail, mid accent bar & lower toe rail
    add_box_bottom(bm, 0.0, 0.0, hz - 0.045, 0.065, dy, 0.045, bevel=0.004, mat_idx=0)
    add_box_bottom(bm, 0.0, 0.0, hz - 0.20, 0.032, dy, 0.025, mat_idx=0)
    add_box_bottom(bm, 0.0, 0.0, 0.08, 0.032, dy, 0.028, mat_idx=0)

    # Heavy newel posts every 2.40 m & evenly spaced vertical square iron pickets
    for i in range(6):
        py = -dy * 0.5 + i * 2.40
        add_box_bottom(bm, 0.0, py, 0.0, 0.055, 0.055, hz, bevel=0.004, mat_idx=0)

    num_pickets = 60
    for i in range(num_pickets + 1):
        py = -dy * 0.5 + (i / num_pickets) * dy
        add_box_bottom(bm, 0.0, py, 0.08, 0.018, 0.018, hz - 0.12, mat_idx=0)

    return build_mesh_object(ASSET_ID, bm, ["SLOT_METAL_IRON"], uv_scale=1.5)


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
