"""Standalone asset builder: context_distant_town_roofs_3d (85.0 x 45.0 x 14.0 m)."""

from __future__ import annotations

import math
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
    build_mesh_object,
    run_build_and_save,
)

ASSET_ID = "context_distant_town_roofs_3d"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()
    # Cluster of 14 distant 1980s low-rise town blocks with sealed brick gables & seated clay roofs
    for i in range(14):
        bx = -34.0 + (i % 5) * 16.5 + (i // 5) * 4.0
        by = -16.0 + (i // 5) * 15.0 + ((i * 3) % 3) * 2.5
        bw = 9.5 + (i % 3) * 2.2
        bd = 7.2 + ((i + 1) % 3) * 1.8
        bh = 6.2 + (i % 4) * 1.6
        add_box_bottom(bm, bx, by, 0.0, bw, bd, bh, mat_idx=0)

        roof_h = bd * 0.24
        half_y = (bd + 0.8) * 0.5
        slope_len = math.hypot(half_y, roof_h)
        pitch_deg = math.degrees(math.atan2(roof_h, half_y))

        # Sealed brick triangular gable ends at -X and +X (mat_idx=0)
        for sx in (-1.0, 1.0):
            gx = bx + sx * (bw * 0.5 - 0.14)
            for gi in range(4):
                frac = (gi + 0.5) / 4.0
                gd = bd * (1.0 - frac * 0.90)
                gz = bh + gi * (roof_h / 4.0)
                add_box_bottom(bm, gx, by, gz, 0.28, gd, roof_h / 4.0 + 0.04, mat_idx=0)

        # Seated double-pitched clay-tile roof slopes + ridge cap (mat_idx=1 -> SLOT_ROOF_TILE)
        for side in (-1.0, 1.0):
            add_box(
                bm,
                (bx, by + side * half_y * 0.5, bh + roof_h * 0.5),
                (bw + 0.6, slope_len + 0.12, 0.16),
                rot_deg=(-side * pitch_deg, 0.0, 0.0),
                mat_idx=1,
            )
        add_box_bottom(bm, bx, by, bh + roof_h - 0.05, bw + 0.66, 0.26, 0.18, mat_idx=1)

    return build_mesh_object(ASSET_ID, bm, ["SLOT_BRICK_RED", "SLOT_ROOF_TILE"], uv_scale=0.45)


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
