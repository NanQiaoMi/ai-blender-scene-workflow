"""Standalone asset builder: arch_cast_iron_radiator (0.18 x 1.35 x 0.68 m)."""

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

ASSET_ID = "arch_cast_iron_radiator"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()
    wx, dy, hz = 0.18, 1.35, 0.68
    num_fins = 14
    body_len = dy - 0.18
    step_y = body_len / (num_fins - 1)

    # Cast-iron twin-column ribbed fin sections
    for i in range(num_fins):
        fy = -body_len * 0.5 + i * step_y
        # Front & back vertical columns of each fin
        for cx in (-wx * 0.28, wx * 0.28):
            add_cylinder(
                bm,
                (cx, fy, hz * 0.5),
                0.028,
                0.028,
                hz - 0.06,
                segments=10,
                mat_idx=0,
            )
        # Central vertical web rib connecting front & back columns
        add_box_bottom(bm, 0.0, fy, 0.04, wx * 0.72, 0.024, hz - 0.08, bevel=0.004, mat_idx=0)
        # Rounded top & bottom shoulder caps
        add_box_bottom(bm, 0.0, fy, hz - 0.045, wx * 0.82, 0.052, 0.045, bevel=0.008, mat_idx=0)
        add_box_bottom(bm, 0.0, fy, 0.0, wx * 0.82, 0.052, 0.045, bevel=0.008, mat_idx=0)

    # Top & bottom horizontal manifold pipes connecting all 14 fins
    for mz in (0.075, hz - 0.075):
        add_cylinder(
            bm,
            (0.0, 0.0, mz),
            0.030,
            0.030,
            body_len + 0.10,
            segments=12,
            rot_deg=(90.0, 0.0, 0.0),
            mat_idx=0,
        )

    # Supply pipe & vintage spoked shut-off handwheel valve on +Y end
    valve_y = body_len * 0.5 + 0.075
    add_cylinder(bm, (0.0, valve_y, 0.30), 0.016, 0.016, 0.60, segments=10, mat_idx=0)
    add_cylinder(bm, (0.0, valve_y, hz - 0.075), 0.024, 0.024, 0.08, segments=10, mat_idx=0)
    add_cylinder(bm, (0.0, valve_y, hz - 0.01), 0.045, 0.045, 0.016, segments=14, mat_idx=0)

    # Wall mounting brackets behind (-X)
    for by in (-body_len * 0.34, body_len * 0.34):
        add_box_bottom(bm, -wx * 0.5 - 0.02, by, 0.12, 0.06, 0.03, 0.03, mat_idx=0)
        add_box_bottom(bm, -wx * 0.5 - 0.02, by, hz - 0.14, 0.06, 0.03, 0.03, mat_idx=0)

    return build_mesh_object(ASSET_ID, bm, ["SLOT_METAL_IRON"], uv_scale=1.5)


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
