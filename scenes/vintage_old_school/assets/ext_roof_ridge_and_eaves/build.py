"""Standalone asset builder: ext_roof_ridge_and_eaves (0.55 x 13.50 x 0.60 m)."""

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
    add_sphere,
    build_mesh_object,
    run_build_and_save,
)

ASSET_ID = "ext_roof_ridge_and_eaves"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()
    dy = 13.50

    # Raised masonry/clay ridge spine + rounded ridge-cap tile barrel along full roof length
    add_box_bottom(bm, 0.0, 0.0, 0.0, 0.36, dy, 0.24, bevel=0.015, mat_idx=0)
    add_cylinder(
        bm,
        (0.0, 0.0, 0.28),
        0.14,
        0.14,
        dy + 0.06,
        segments=14,
        rot_deg=(90.0, 0.0, 0.0),
        mat_idx=0,
    )
    # Sculpted upturned traditional clay ridge-end finials (翘角脊头) at north & south gable ends
    for sy_sign in (-1.0, 1.0):
        sy = sy_sign * (dy * 0.5 - 0.14)
        add_box_bottom(bm, 0.0, sy, 0.22, 0.28, 0.34, 0.20, bevel=0.02, mat_idx=0)
        add_box(
            bm,
            (0.0, sy + sy_sign * 0.16, 0.42),
            (0.20, 0.24, 0.22),
            rot_deg=(sy_sign * -28.0, 0.0, 0.0),
            bevel=0.02,
            mat_idx=0,
        )
        add_sphere(
            bm, (0.0, sy + sy_sign * 0.22, 0.54), 0.10, u_segments=12, v_segments=10, mat_idx=0
        )

    return build_mesh_object(ASSET_ID, bm, ["SLOT_WOOD_DESK"], uv_scale=0.8)


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
