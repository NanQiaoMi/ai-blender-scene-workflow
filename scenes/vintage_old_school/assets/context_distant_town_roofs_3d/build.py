"""Standalone asset builder: context_distant_town_roofs_3d (92.0 x 64.0 x 16.5 m).

Expanded 1980s mountain-county town residential & civic quarter cluster (24 varied buildings):
mix of 2-story red-brick courtyard houses, 3-to-5 story brick & cream-stucco county unit
blocks, county supply-coop pitched-roof halls, dark recessed window grids, concrete floor
belt courses, sealed gable ends, corrugated clay-tile roofs, brick chimneys, & rooftop water tanks.
"""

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
    add_cylinder,
    build_mesh_object,
    run_build_and_save,
)

ASSET_ID = "context_distant_town_roofs_3d"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    # Material indices:
    # 0 = SLOT_BRICK_RED (red-brick county blocks & chimneys)
    # 1 = SLOT_ROOF_TILE (clay-tile pitched roofs -> rebound to HeroMat_ClayRoofTiles)
    # 2 = SLOT_WALL_PLASTER (cream-stucco civic & apartment blocks)
    # 3 = SLOT_CHALKBOARD (dark recessed window strips)
    # 4 = SLOT_CONCRETE_AGED (foundation plinths, floor belt courses, rooftop water tanks)
    bm = bmesh.new()

    # 24 varied 1980s county-town buildings arranged across a 6x4 staggered street-block grid
    for i in range(24):
        col = i % 6
        row = i // 6
        bx = -38.0 + col * 15.2 + (row % 2) * 3.2
        by = -23.0 + row * 15.2 + ((i * 5) % 3 - 1) * 1.6
        bw = 9.2 + (i % 4) * 1.9
        bd = 6.8 + ((i + 1) % 3) * 1.5
        floors = 2 + (i % 4)  # 2 to 5 stories (6.2 m .. 14.5 m)
        bh = floors * 2.95 + 0.35
        wall_mat = 0 if (i % 3 != 1) else 2

        # Concrete plinth + main building volume + floor slab belt courses
        add_box_bottom(bm, bx, by, 0.0, bw + 0.20, bd + 0.20, 0.35, mat_idx=4)
        add_box_bottom(bm, bx, by, 0.35, bw, bd, bh - 0.35, mat_idx=wall_mat)
        for fi in range(1, floors):
            fz = 0.35 + fi * 2.95
            add_box_bottom(bm, bx, by, fz - 0.08, bw + 0.16, bd + 0.16, 0.14, mat_idx=4)

        # Recessed dark window bands on both long facades (+Y & -Y)
        num_wins = max(3, int(bw / 2.6))
        for fi in range(floors):
            wz = 0.35 + fi * 2.95 + 0.95
            for wi in range(num_wins):
                wx = bx - bw * 0.38 + (wi / max(1, num_wins - 1)) * (bw * 0.76)
                for sy in (-1.0, 1.0):
                    add_box_bottom(
                        bm, wx, by + sy * (bd * 0.5 + 0.02), wz, 1.15, 0.04, 1.25, mat_idx=3
                    )

        # Sealed triangular gable ends at -X and +X
        roof_h = bd * 0.25
        half_y = (bd + 0.85) * 0.5
        slope_len = math.hypot(half_y, roof_h)
        pitch_deg = math.degrees(math.atan2(roof_h, half_y))
        for sx in (-1.0, 1.0):
            gx = bx + sx * (bw * 0.5 - 0.14)
            for gi in range(4):
                frac = (gi + 0.5) / 4.0
                gd = bd * (1.0 - frac * 0.90)
                gz = bh + gi * (roof_h / 4.0)
                add_box_bottom(bm, gx, by, gz, 0.28, gd, roof_h / 4.0 + 0.04, mat_idx=wall_mat)

        # Seated double-pitched clay-tile roof slopes + ridge cap
        for side in (-1.0, 1.0):
            add_box(
                bm,
                (bx, by + side * half_y * 0.5, bh + roof_h * 0.5),
                (bw + 0.70, slope_len + 0.14, 0.16),
                rot_deg=(-side * pitch_deg, 0.0, 0.0),
                mat_idx=1,
            )
        add_box_bottom(bm, bx, by, bh + roof_h - 0.05, bw + 0.76, 0.26, 0.18, mat_idx=1)

        # Brick chimney on every 2nd block & concrete rooftop water tank on taller blocks
        if i % 2 == 0:
            add_box_bottom(bm, bx + bw * 0.26, by + bd * 0.18, bh + 0.6, 0.52, 0.52, 1.7, mat_idx=0)
        if floors >= 4 and i % 3 == 0:
            add_cylinder(
                bm,
                (bx - bw * 0.22, by, bh + roof_h + 0.45),
                0.75,
                0.75,
                1.15,
                segments=12,
                mat_idx=4,
            )

    return build_mesh_object(
        ASSET_ID,
        bm,
        [
            "SLOT_BRICK_RED",
            "SLOT_ROOF_TILE",
            "SLOT_WALL_PLASTER",
            "SLOT_CHALKBOARD",
            "SLOT_CONCRETE_AGED",
        ],
        uv_scale=0.40,
    )


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
