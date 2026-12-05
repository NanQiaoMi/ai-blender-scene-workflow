"""Standalone asset builder: furn_student_chair_vintage (0.40 x 0.42 x 0.78 m).

Gate 3 exemplar (docs/DETAIL_BUDGET.md): mortise-and-tenon school chair —
three-plank seat with thumbnail edges, tapered front legs, back legs canted 4 deg and running
up into the back, two steam-bent (curved) back rails joined by turned spindles, eased aprons
and an H of turned stretchers. Front faces -Y.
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

from blender_lib.craft_kit import (  # noqa: E402
    add_lathe_axis,
    add_loft,
    add_sweep,
    profiled_slab_rings,
    rounded_rect_profile,
    tapered_leg_rings,
    turned_profile,
)
from blender_lib.geo_primitives import add_box, build_mesh_object  # noqa: E402
from scenes.vintage_old_school.assets._geo_utils import run_build_and_save  # noqa: E402

ASSET_ID = "furn_student_chair_vintage"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"

SEAT_Z, SEAT_T = 0.42, 0.022
TOP_Z = 0.78
LEG_X = 0.170
FRONT_Y = -0.175
BACK_TOP_Y = 0.150
CANT_DEG = 4.0


def _back_leg_y(z: float) -> float:
    """Centre-line Y of the canted back leg at height z (foot kicked back towards +Y)."""
    return BACK_TOP_Y + (TOP_Z - z) * math.tan(math.radians(CANT_DEG))


def _board(bm, center, size) -> None:
    add_box(bm, center, size, bevel=0.0025, bevel_segments=2, mat_idx=0)


def build() -> bpy.types.Object:
    bm = bmesh.new()

    # --- Seat: three planks, rounded plan corners, thumbnail edge -------------------------
    seat_d, seat_w = 0.375, 0.39
    plank = seat_d / 3.0
    y0 = FRONT_Y - 0.025
    for i in range(3):
        add_loft(
            bm,
            profiled_slab_rings(
                (0.0, y0 + plank * (i + 0.5)),
                SEAT_Z,
                (seat_w, plank - 0.0015),
                edge=((0.004, 0.0), (0.0, 0.007), (0.0, SEAT_T - 0.005), (0.003, SEAT_T)),
                corner_r=0.018 if i in (0, 2) else 0.003,
                corner_segments=4,
            ),
        )

    # --- Legs ------------------------------------------------------------------------------
    for sx in (-1.0, 1.0):
        add_loft(
            bm,
            tapered_leg_rings(
                (sx * LEG_X, FRONT_Y),
                0.0,
                SEAT_Z,
                (0.034, 0.034),
                (0.026, 0.026),
                corner_r=0.005,
                corner_segments=3,
                straight_top=0.09,
            ),
        )
        add_loft(
            bm,
            tapered_leg_rings(
                (sx * LEG_X, BACK_TOP_Y),
                0.0,
                TOP_Z,
                (0.032, 0.030),
                (0.026, 0.026),
                corner_r=0.006,
                corner_segments=3,
                straight_top=TOP_Z - SEAT_Z + 0.09,
                cant_deg=(CANT_DEG, 0.0),
            ),
        )

    # --- Aprons under the seat ------------------------------------------------------------
    apron_h, apron_z = 0.06, SEAT_Z - 0.03
    back_y = _back_leg_y(apron_z)
    _board(bm, (0.0, FRONT_Y, apron_z), (LEG_X * 2 - 0.03, 0.018, apron_h))
    _board(bm, (0.0, back_y, apron_z), (LEG_X * 2 - 0.03, 0.018, apron_h))
    for sx in (-1.0, 1.0):
        _board(
            bm,
            (sx * LEG_X, 0.5 * (FRONT_Y + back_y), apron_z),
            (0.018, back_y - FRONT_Y - 0.03, apron_h),
        )

    # --- Curved back rails + turned spindles between them ---------------------------------
    rail_prof = rounded_rect_profile(0.018, 0.055, 0.006, segments=3)
    rails = {}
    for name, z in (("top", 0.725), ("mid", 0.585)):
        yl = _back_leg_y(z)
        path = []
        for k in range(17):
            x = -LEG_X + 2 * LEG_X * k / 16
            path.append((x, yl + 0.028 * (1 - (x / LEG_X) ** 2), z))
        add_sweep(bm, rail_prof, path, end_ease=0.002)
        rails[name] = yl
    spindle = turned_profile(0.14 - 0.055, 0.011, 0.007, beads=(0.5,), samples=28)
    for x in (-0.08, 0.0, 0.08):
        y = 0.5 * (rails["top"] + rails["mid"]) + 0.028 * (1 - (x / LEG_X) ** 2)
        add_lathe_axis(bm, spindle, origin=(x, y, 0.585 + 0.0275), segments=14)

    # --- H-stretcher: turned side bars + one cross bar ------------------------------------
    for sx in (-1.0, 1.0):
        yb = _back_leg_y(0.16)
        add_lathe_axis(
            bm,
            turned_profile(yb - FRONT_Y, 0.012, 0.009, beads=(0.2, 0.8), samples=32),
            origin=(sx * LEG_X, FRONT_Y, 0.16),
            axis=(0.0, 1.0, 0.0),
            segments=16,
        )
    add_lathe_axis(
        bm,
        turned_profile(LEG_X * 2, 0.012, 0.009, beads=(0.25, 0.5, 0.75), samples=32),
        origin=(-LEG_X, 0.5 * (FRONT_Y + _back_leg_y(0.16)), 0.16),
        axis=(1.0, 0.0, 0.0),
        segments=16,
    )
    # Front stretcher sits higher (worn by heels in real classrooms).
    add_lathe_axis(
        bm,
        turned_profile(LEG_X * 2, 0.012, 0.010, beads=(0.1, 0.9), samples=32),
        origin=(-LEG_X, FRONT_Y, 0.21),
        axis=(1.0, 0.0, 0.0),
        segments=16,
    )

    return build_mesh_object(
        ASSET_ID,
        bm,
        ["SLOT_WOOD_DESK"],
        uv_scale=1.2,
        smooth_shading=True,
        add_weighted_normals=True,
        auto_sharp_angle_deg=50.0,
    )


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
