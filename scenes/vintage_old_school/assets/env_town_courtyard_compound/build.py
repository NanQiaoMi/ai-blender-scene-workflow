"""Standalone asset builder: env_town_courtyard_compound (14.4 x 11.8 x 5.4 m).

Traditional 1980s mountain-town walled courtyard house compound (`四合小院砖木民居组团`):
- Enclosed red-brick perimeter courtyard wall topped with pitched clay-tile wall coping;
- Traditional pitched-roof entry gatehouse (`门楼`) facing -Y with recessed timber double doors,
  stone threshold step, warm gate lantern bulb, and red Spring Festival couplets;
- L-shaped main tiled residence & side kitchen wing inside the compound with reflective windows,
  timber rafters, brick chimney, courtyard timber grape trellis (`葡萄架`) canopy, ceramic vat,
  wooden washstand, and hanging laundry quilt/shirt on a bamboo drying pole.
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
    add_lathe,
    add_sphere,
    build_mesh_object,
    run_build_and_save,
)
from scenes.vintage_old_school.assets._town_detail_utils import (  # noqa: E402
    add_botanical_flowerpot,
    add_sculpted_draped_quilt,
    add_sculpted_shirt,
)

ASSET_ID = "env_town_courtyard_compound"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"

TOWN_MATERIALS = [
    "SLOT_BRICK_RED",
    "SLOT_CONCRETE_AGED",
    "SLOT_DADO_GREEN",
    "SLOT_GLASS_CLEAR",
    "SLOT_ROOF_TILE",
    "SLOT_WOOD_DESK",
    "SLOT_METAL_IRON",
    "SLOT_STUCCO_EXTERIOR",
    "SLOT_CHALKBOARD",
    "SLOT_WALL_PLASTER",
    "SLOT_WALL_PLASTER",
    "SLOT_BRICK_RED",
    "SLOT_DADO_GREEN",
    "SLOT_FABRIC_CURTAIN",
    "SLOT_FOLIAGE_LEAF",
]


def _add_wing(
    bm: bmesh.types.BMesh,
    cx: float,
    cy: float,
    wx: float,
    dy: float,
    wall_h: float,
    roof_h: float,
    *,
    num_wins: int = 3,
    lit_idx: int = 1,
) -> None:
    """Build a red-brick & clay-tile single-story wing facing -Y."""
    add_box_bottom(bm, cx, cy, 0.0, wx + 0.16, dy + 0.16, 0.34, bevel=0.006, mat_idx=1)
    add_box_bottom(bm, cx, cy, 0.34, wx, dy, wall_h - 0.34, mat_idx=0)
    add_box_bottom(bm, cx, cy, wall_h - 0.10, wx + 0.14, dy + 0.14, 0.12, mat_idx=1)

    fy = cy - dy * 0.5
    for wi in range(num_wins):
        bx = cx - wx * 0.32 + (wi / max(1, num_wins - 1)) * (wx * 0.64)
        add_box_bottom(
            bm, bx, fy - 0.01, 0.92, 1.24, 0.015, 1.24, mat_idx=9 if wi == lit_idx else 8
        )
        add_box_bottom(bm, bx, fy - 0.028, 0.92, 1.24, 0.01, 1.24, mat_idx=3)
        add_box_bottom(bm, bx, fy - 0.05, 0.87, 1.40, 0.10, 0.07, mat_idx=1)
        for mx in (bx - 0.59, bx, bx + 0.59):
            add_box_bottom(bm, mx, fy - 0.04, 0.92, 0.04, 0.04, 1.24, mat_idx=2)

    for sx in (-1.0, 1.0):
        gx = cx + sx * (wx * 0.5 - 0.12)
        for gi in range(4):
            frac = (gi + 0.5) / 4.0
            gd = dy * (1.0 - frac * 0.90)
            gz = wall_h + gi * (roof_h / 4.0)
            add_box_bottom(bm, gx, cy, gz, 0.24, gd, roof_h / 4.0 + 0.04, mat_idx=0)

    half_y = (dy + 0.78) * 0.5
    slope_len = math.hypot(half_y, roof_h)
    pitch_deg = math.degrees(math.atan2(roof_h, half_y))
    for side in (-1.0, 1.0):
        add_box(
            bm,
            (cx, cy + side * half_y * 0.5, wall_h + roof_h * 0.5),
            (wx + 0.75, slope_len + 0.10, 0.11),
            rot_deg=(-side * pitch_deg, 0.0, 0.0),
            bevel=0.008,
            mat_idx=4,
        )
        for ri in range(11):
            rx = cx - (wx + 0.65) * 0.5 + ri * ((wx + 0.65) / 10.0)
            add_box(
                bm,
                (rx, cy + side * half_y * 0.5, wall_h + roof_h * 0.5 + 0.06),
                (0.045, slope_len + 0.08, 0.04),
                rot_deg=(-side * pitch_deg, 0.0, 0.0),
                mat_idx=4,
            )
    add_box_bottom(bm, cx, cy, wall_h + roof_h - 0.03, wx + 0.78, 0.18, 0.14, mat_idx=4)


def build() -> bpy.types.Object:
    bm = bmesh.new()
    cw, cd = 13.8, 11.2
    fy_south = -cd * 0.5

    # 1. Weathered inner stone-concrete courtyard terrace paving (y in -5.4..+5.4)
    add_box_bottom(bm, 0.0, 0.0, 0.0, cw, cd, 0.08, bevel=0.008, mat_idx=1)

    # 2. Back main house (+Y north wing) + East side kitchen wing
    _add_wing(bm, 0.0, 2.85, 13.2, 5.2, 3.25, 1.65, num_wins=4, lit_idx=2)
    add_box_bottom(bm, 0.0, 0.23, 0.34, 1.24, 0.06, 2.05, mat_idx=5)
    add_box_bottom(bm, 0.0, -0.04, 0.0, 1.56, 0.56, 0.22, mat_idx=1)
    add_box_bottom(bm, -3.4, 3.8, 3.6, 0.52, 0.52, 1.75, mat_idx=0)
    # Side east wing facing inner courtyard (-X)
    _add_wing(bm, 4.4, -1.8, 4.4, 3.8, 2.85, 1.25, num_wins=2, lit_idx=0)

    # 3. Red-brick perimeter garden wall + clay-tile coping + South Gatehouse (`门楼`)
    wall_z = 2.25
    # West & East perimeter walls
    add_box_bottom(bm, -cw * 0.5 + 0.14, 0.0, 0.0, 0.28, cd, wall_z, mat_idx=0)
    add_box_bottom(bm, -cw * 0.5 + 0.14, 0.0, wall_z, 0.42, cd + 0.14, 0.14, mat_idx=4)
    add_box_bottom(bm, cw * 0.5 - 0.14, -1.8, 0.0, 0.28, cd - 3.6, wall_z, mat_idx=0)
    add_box_bottom(bm, cw * 0.5 - 0.14, -1.8, wall_z, 0.42, cd - 3.4, 0.14, mat_idx=4)
    # South wall split left & right of central Gatehouse
    for sx, len_x in ((-4.3, 5.2), (4.3, 5.2)):
        add_box_bottom(bm, sx, fy_south + 0.14, 0.0, len_x, 0.28, wall_z, mat_idx=0)
        add_box_bottom(bm, sx, fy_south + 0.14, wall_z, len_x + 0.12, 0.44, 0.14, mat_idx=4)

    # Traditional Gatehouse (`门楼`, x in -1.7..+1.7, y = fy_south)
    for gx in (-1.52, 1.52):
        add_box_bottom(bm, gx, fy_south + 0.14, 0.0, 0.46, 0.56, 2.75, mat_idx=0)
        add_box_bottom(bm, gx, fy_south - 0.14, 0.48, 0.11, 0.01, 1.55, mat_idx=11)
    add_box_bottom(bm, 0.0, fy_south + 0.14, 2.48, 3.48, 0.58, 0.28, mat_idx=0)
    add_box_bottom(bm, 0.0, fy_south - 0.16, 2.54, 0.85, 0.01, 0.12, mat_idx=11)
    for lx in (-0.42, 0.42):
        add_box_bottom(bm, lx, fy_south + 0.14, 0.12, 0.78, 0.06, 2.28, mat_idx=5)
        add_box(
            bm,
            (lx, fy_south + 0.10, 1.55),
            (0.16, 0.008, 0.16),
            rot_deg=(0.0, 45.0, 0.0),
            mat_idx=11,
        )
    add_sphere(bm, (0.0, fy_south - 0.20, 2.42), 0.075, u_segments=8, v_segments=6, mat_idx=10)
    # Pitched clay-tile gatehouse roof
    for s_g in (-1.0, 1.0):
        add_box(
            bm,
            (0.0, fy_south + 0.14 + s_g * 0.52, 3.12),
            (3.95, 1.22, 0.11),
            rot_deg=(-s_g * 26.0, 0.0, 0.0),
            bevel=0.008,
            mat_idx=4,
        )
    add_box_bottom(bm, 0.0, fy_south + 0.14, 3.36, 4.02, 0.20, 0.14, mat_idx=4)

    # 4. Inner courtyard grape trellis pergola (`葡萄架`), water vat, bamboo laundry & pots
    px_c, py_c = -3.4, -2.2
    for tx in (-1.4, 1.4):
        for ty in (-1.1, 1.1):
            add_cylinder(bm, (px_c + tx, py_c + ty, 1.25), 0.06, 0.055, 2.50, segments=8, mat_idx=5)
    for rx in (-1.4, 0.0, 1.4):
        add_box_bottom(bm, px_c + rx, py_c, 2.46, 0.08, 2.6, 0.09, mat_idx=5)
    for ry in (-1.1, -0.35, 0.35, 1.1):
        add_box_bottom(bm, px_c, py_c + ry, 2.54, 3.2, 0.06, 0.06, mat_idx=5)
    for lx_g, ly_g, r_g in ((-0.7, 0.2, 0.62), (0.4, -0.4, 0.58), (0.8, 0.5, 0.52)):
        add_sphere(
            bm, (px_c + lx_g, py_c + ly_g, 2.68), r_g, u_segments=8, v_segments=6, mat_idx=14
        )
    # Bamboo laundry pole, quilt, shirt, vat & potted flowers
    add_cylinder(
        bm, (-2.8, 0.0, 2.25), 0.016, 0.016, 2.6, segments=8, rot_deg=(0.0, 90.0, 0.0), mat_idx=5
    )
    add_sculpted_draped_quilt(bm, (-3.35, 0.0, 2.25), 0.78, 0.66, -1.0, 13, mat_trim=9)
    add_sculpted_shirt(bm, (-2.25, 0.0, 2.25), -1.0, 11, 5, scale=0.92)
    add_lathe(
        bm,
        [(0.18, 0.08), (0.24, 0.38), (0.21, 0.62), (0.17, 0.62)],
        segments=14,
        center=(1.65, -0.1, 0.0),
        close_bottom=True,
        close_top=True,
        mat_idx=0,
    )
    add_botanical_flowerpot(bm, (1.15, -0.25, 0.08), 0.14, 0.24, 0, 14, mat_flower=11, seed=11)

    return build_mesh_object(ASSET_ID, bm, TOWN_MATERIALS, uv_scale=0.55)


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
