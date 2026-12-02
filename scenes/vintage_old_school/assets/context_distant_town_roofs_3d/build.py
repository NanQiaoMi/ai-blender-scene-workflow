"""Standalone asset builder: context_distant_town_roofs_3d (92.0 x 64.0 x 16.5 m).

Expanded 1980s mountain-county town residential & civic quarter cluster (24 varied buildings):
75% weathered red-brick & 25% warm-stucco county blocks with concrete window sills & lintels,
recessed mullioned windows, protruding upper balconies with wrought-iron rails & hanging
laundry, ground-floor shop rain awnings, clay-tile pitched roofs with gable ends, brick
chimneys, legged rooftop water tanks, slender TV aerials, & tucked courtyard trees.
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
    add_sphere,
    build_mesh_object,
    run_build_and_save,
)

ASSET_ID = "context_distant_town_roofs_3d"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    # Material indices (keep 0..4 identical to contract; slot 1 = roof_tile_mat):
    # 0 = SLOT_BRICK_RED (red-brick county blocks & chimneys)
    # 1 = SLOT_ROOF_TILE (clay-tile pitched roofs -> rebound to HeroMat_ClayRoofTiles)
    # 2 = SLOT_WALL_PLASTER (warm-stucco civic blocks & cream drying sheets)
    # 3 = SLOT_CHALKBOARD (dark recessed window glazing)
    # 4 = SLOT_CONCRETE_AGED (plinths, floor belt courses, sills, lintels, water tanks)
    # 5 = SLOT_METAL_IRON (balcony railings, ground awnings, TV antennas)
    # 6 = SLOT_BRICK_RED (rebound -> laundry_floral_coral_mat for hanging balcony quilts)
    # 7 = SLOT_DADO_GREEN (rebound -> laundry_sky_blue_mat for hanging laundry & frames)
    # 8 = SLOT_FOLIAGE_LEAF (rebound -> balcony_foliage_mat for tucked courtyard greenery)
    # 9 = SLOT_WALL_PLASTER (rebound -> warm_room_mat for warm lit interior window pockets)
    bm = bmesh.new()

    # 24 varied 1980s county-town buildings strictly inside the existing 92 x 64 m footprint
    for i in range(24):
        col = i % 6
        row = i // 6
        bx = -38.0 + col * 15.2 + (row % 2) * 3.2
        by = -23.0 + row * 15.2 + ((i * 5) % 3 - 1) * 1.6
        bw = 9.2 + (i % 4) * 1.9
        bd = 6.8 + ((i + 1) % 3) * 1.5
        floors = 2 + (i % 4)  # 2 to 5 stories
        bh = floors * 2.95 + 0.35
        # ~75% weathered red brick + ~25% warm stucco so outer blocks match hero town palette
        wall_mat = 2 if (i % 4 == 3) else 0

        # Concrete plinth + building mass + floor belt courses + subtle end-wall windows
        add_box_bottom(bm, bx, by, 0.0, bw + 0.20, bd + 0.20, 0.35, mat_idx=4)
        add_box_bottom(bm, bx, by, 0.35, bw, bd, bh - 0.35, mat_idx=wall_mat)
        for fi in range(1, floors):
            fz = 0.35 + fi * 2.95
            add_box_bottom(bm, bx, by, fz - 0.08, bw + 0.16, bd + 0.16, 0.14, mat_idx=4)

        # Window grids with concrete sills, lintels, center dividers & ~20% warm lit windows
        num_wins = max(3, int(bw / 2.6))
        for fi in range(floors):
            wz = 0.35 + fi * 2.95 + 0.95
            for wi in range(num_wins):
                wx = bx - bw * 0.38 + (wi / max(1, num_wins - 1)) * (bw * 0.76)
                for sy in (-1.0, 1.0):
                    wy_f = by + sy * (bd * 0.5)
                    is_lit = (i + fi * 3 + wi) % 5 == 0
                    add_box_bottom(
                        bm, wx, wy_f + sy * 0.02, wz, 1.15, 0.04, 1.25, mat_idx=9 if is_lit else 3
                    )
                    add_box_bottom(bm, wx, wy_f + sy * 0.04, wz - 0.06, 1.28, 0.10, 0.07, mat_idx=4)
                    add_box_bottom(
                        bm, wx, wy_f + sy * 0.035, wz + 1.25, 1.30, 0.08, 0.08, mat_idx=4
                    )
                    add_box_bottom(bm, wx, wy_f + sy * 0.04, wz, 0.04, 0.04, 1.25, mat_idx=7)

        # Sloped metal ground-floor shop rain awning on street-level blocks
        if i % 2 == 0:
            add_box(
                bm,
                (bx - bw * 0.22, by - bd * 0.5 - 0.38, 2.55),
                (bw * 0.42, 0.85, 0.05),
                rot_deg=(-16.0, 0.0, 0.0),
                mat_idx=5,
            )

        # Protruding upper residential balconies with wrought-iron rails & colorful drying laundry
        if floors >= 3:
            for fi in range(1, floors):
                fz = 0.35 + fi * 2.95
                for sy in (-1.0, 1.0):
                    bal_x = bx + (bw * 0.24 if (fi + i) % 2 == 0 else -bw * 0.24)
                    bal_y = by + sy * (bd * 0.5 + 0.44)
                    add_box_bottom(bm, bal_x, bal_y, fz, 2.25, 0.88, 0.12, mat_idx=4)
                    add_box_bottom(
                        bm, bal_x, bal_y + sy * 0.38, fz + 0.12, 2.25, 0.10, 0.46, mat_idx=wall_mat
                    )
                    add_box_bottom(
                        bm, bal_x, bal_y + sy * 0.38, fz + 0.88, 2.25, 0.05, 0.04, mat_idx=5
                    )
                    for bpi in range(-3, 4):
                        add_box_bottom(
                            bm,
                            bal_x + bpi * 0.32,
                            bal_y + sy * 0.38,
                            fz + 0.58,
                            0.025,
                            0.025,
                            0.30,
                            mat_idx=5,
                        )
                    # Draped colorful laundry sheets/garments hanging along outer balcony rail
                    l_mat = (6, 7, 2)[(i + fi + (0 if sy > 0 else 1)) % 3]
                    add_box_bottom(
                        bm,
                        bal_x - 0.35,
                        bal_y + sy * 0.52,
                        fz + 0.58,
                        0.76,
                        0.06,
                        0.66,
                        bevel=0.01,
                        mat_idx=l_mat,
                    )
                    if (fi + i) % 2 == 1:
                        add_box_bottom(
                            bm,
                            bal_x + 0.42,
                            bal_y + sy * 0.52,
                            fz + 0.70,
                            0.44,
                            0.05,
                            0.54,
                            bevel=0.008,
                            mat_idx=7 if l_mat == 6 else 6,
                        )

        # Sealed triangular gable ends at -X and +X + end-wall windows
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
            for fi in range(1, floors):
                add_box_bottom(
                    bm,
                    bx + sx * (bw * 0.5 + 0.02),
                    by,
                    0.35 + fi * 2.95 + 0.95,
                    0.04,
                    1.10,
                    1.15,
                    mat_idx=3,
                )

        # Seated clay-tile roof slopes + ridge cap + concrete verges + iron eaves gutters
        for side in (-1.0, 1.0):
            add_box(
                bm,
                (bx, by + side * half_y * 0.5, bh + roof_h * 0.5),
                (bw + 0.70, slope_len + 0.14, 0.16),
                rot_deg=(-side * pitch_deg, 0.0, 0.0),
                mat_idx=1,
            )
            add_box_bottom(
                bm,
                bx,
                by + side * (half_y + 0.04),
                bh - 0.02,
                bw + 0.72,
                0.09,
                0.09,
                mat_idx=5,
            )
            for sx_v in (-1.0, 1.0):
                add_box(
                    bm,
                    (
                        bx + sx_v * (bw * 0.5 + 0.25),
                        by + side * half_y * 0.5,
                        bh + roof_h * 0.5 + 0.04,
                    ),
                    (0.18, slope_len + 0.18, 0.12),
                    rot_deg=(-side * pitch_deg, 0.0, 0.0),
                    mat_idx=4,
                )
        add_box_bottom(bm, bx, by, bh + roof_h - 0.05, bw + 0.76, 0.26, 0.18, mat_idx=1)

        # Brick chimney with concrete coping, legged water tanks & slender TV aerial
        if i % 2 == 0:
            chx, chy = bx + bw * 0.26, by + bd * 0.18
            add_box_bottom(bm, chx, chy, bh + 0.6, 0.52, 0.52, 1.7, mat_idx=0)
            add_box_bottom(bm, chx, chy, bh + 2.3, 0.64, 0.64, 0.10, mat_idx=4)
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
        if i % 2 == 1:
            ax, ay = bx - bw * 0.18, by + 0.15
            add_cylinder(bm, (ax, ay, bh + roof_h + 0.95), 0.03, 0.02, 2.0, segments=6, mat_idx=5)
            add_box_bottom(bm, ax, ay, bh + roof_h + 1.85, 0.95, 0.04, 0.04, mat_idx=5)
        # Attic dormer (`老虎窗`) & rooftop solar water heater (`太阳热水器`) on varied rooftops
        if i % 3 == 1:
            dm_x = bx + bw * 0.14
            add_box_bottom(bm, dm_x, by - bd * 0.24, bh + 0.25, 1.35, 1.15, 0.95, mat_idx=wall_mat)
            add_box_bottom(bm, dm_x, by - bd * 0.24 - 0.58, bh + 0.42, 0.85, 0.04, 0.58, mat_idx=3)
            add_box_bottom(bm, dm_x, by - bd * 0.24, bh + 1.20, 1.50, 1.28, 0.14, mat_idx=1)
        if i % 3 == 2:
            sh_x = bx + bw * 0.18
            add_cylinder(
                bm,
                (sh_x, by - 0.55, bh + roof_h + 0.35),
                0.20,
                0.20,
                1.45,
                segments=10,
                rot_deg=(0.0, 90.0, 0.0),
                mat_idx=2,
            )
            add_box(
                bm,
                (sh_x, by - 0.95, bh + roof_h - 0.08),
                (1.35, 1.02, 0.05),
                rot_deg=(-28.0, 0.0, 0.0),
                mat_idx=3,
            )

        # Tucked red-brick courtyard garden wall with concrete coping + 4-lobe organic foliage tree
        if col < 5 and i % 3 == 0:
            wx_wall = bx + bw * 0.5 + 1.65
            add_box_bottom(bm, wx_wall, by - 0.4, 0.0, 3.2, 0.24, 1.05, mat_idx=0)
            add_box_bottom(bm, wx_wall, by - 0.4, 1.05, 3.28, 0.30, 0.08, mat_idx=4)
            tx = wx_wall
            ty = by + 0.75
            add_cylinder(bm, (tx, ty, 1.55), 0.20, 0.11, 3.1, segments=7, mat_idx=0)
            for ox, oy, oz, rad in (
                (0.0, 0.0, 3.85, 1.15),
                (0.78, 0.42, 3.35, 0.92),
                (-0.72, 0.55, 3.45, 0.96),
                (0.15, -0.76, 3.30, 0.88),
            ):
                add_sphere(bm, (tx + ox, ty + oy, oz), rad, u_segments=8, v_segments=6, mat_idx=8)

    return build_mesh_object(
        ASSET_ID,
        bm,
        [
            "SLOT_BRICK_RED",
            "SLOT_ROOF_TILE",
            "SLOT_WALL_PLASTER",
            "SLOT_CHALKBOARD",
            "SLOT_CONCRETE_AGED",
            "SLOT_METAL_IRON",
            "SLOT_BRICK_RED",
            "SLOT_DADO_GREEN",
            "SLOT_FOLIAGE_LEAF",
            "SLOT_WALL_PLASTER",
        ],
        uv_scale=0.40,
    )


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
