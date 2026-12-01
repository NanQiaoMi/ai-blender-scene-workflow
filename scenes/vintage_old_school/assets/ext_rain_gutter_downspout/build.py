"""Standalone asset builder: ext_rain_gutter_downspout (0.22 x 13.20 x 7.35 m)."""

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

ASSET_ID = "ext_rain_gutter_downspout"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()
    dy, hz = 13.20, 7.35

    # Horizontal galvanized eaves rain gutter trough at z = 7.18 .. 7.34
    add_box_bottom(bm, 0.0, 0.0, hz - 0.16, 0.15, dy, 0.14, bevel=0.01, mat_idx=0)

    # Twin vertical downspouts at north & south corners with pipe wall clamps & bottom elbow shoe
    for sy in (-dy * 0.5 + 0.35, dy * 0.5 - 0.35):
        add_cylinder(
            bm, (0.04, sy, (hz - 0.16) * 0.5), 0.045, 0.045, hz - 0.20, segments=12, mat_idx=0
        )
        # Wall clamp straps every 1.6 m
        for cz in (1.2, 2.8, 4.4, 6.0):
            add_box_bottom(bm, 0.06, sy, cz, 0.12, 0.11, 0.035, mat_idx=0)
        # Bottom angled splash elbow shoe
        add_cylinder(
            bm,
            (-0.04, sy, 0.16),
            0.048,
            0.048,
            0.22,
            segments=12,
            rot_deg=(0.0, 52.0, 0.0),
            mat_idx=0,
        )

    return build_mesh_object(ASSET_ID, bm, ["SLOT_METAL_IRON"], uv_scale=1.5)


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
