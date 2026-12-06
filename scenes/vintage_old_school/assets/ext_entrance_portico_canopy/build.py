"""Standalone asset builder: ext_entrance_portico_canopy (3.40 x 1.80 x 3.33 m).

The stone porch over the main door in refs/04 (Cam_04): two square stone columns standing on the
entrance landing, lined up with the wall pilasters either side of the door bay so the side beams
bear straight into them.

* Columns 0.40 m square: moulded plinth with a torus, a rusticated shaft of seven drafted blocks
  with 10 mm sunk joints, astragal, neck, ogee echinus and abacus.
* A front beam and two side beams with a bead on the soffit arris; a soffit panel moulding.
* A flat canopy slab with a moulded cornice edge (drip under-cut, fascia, weathered top) and a
  lead-style upstand against the wall.

Faces -Y; origin bottom-centre on the landing (lobby floor). Back edge y = +0.90 = wall face.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import bmesh  # noqa: E402
import bpy  # noqa: E402

from blender_lib.craft_kit import (  # noqa: E402
    add_loft,
    add_profiled_frame,
    add_rod,
    add_rounded_box,
    add_rr_lathe,
    ease_polygon_corners,
    profiled_slab_rings,
)
from blender_lib.geo_primitives import build_mesh_object  # noqa: E402
from scenes.vintage_old_school.assets._geo_utils import run_build_and_save  # noqa: E402

ASSET_ID = "ext_entrance_portico_canopy"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"

STONE, SLAB = 0, 1  # SLOT_STUCCO_EXTERIOR, SLOT_CONCRETE_AGED
COL_X, COL_Y, COL_HW = 1.20, -0.55, 0.20
BASE_TOP, CAP_Z, BEAM_Z, SLAB_Z = 0.30, 2.29, 2.65, 2.95
SLAB_W, Y_BACK = 3.40, 0.90
AXES = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))


def _box(bm, c, size, mat, r=0.006):
    add_rounded_box(bm, c, AXES, size, radius=r, segments=2, mat_idx=mat)


def _column(bm, x: float) -> None:
    base = [
        (-0.07, 0.0),
        (-0.07, 0.16),
        (-0.06, 0.18),
        (-0.045, 0.19),
        (-0.05, 0.215),
        (-0.045, 0.24),
        (-0.025, 0.255),
        (-0.01, 0.27),
        (0.0, BASE_TOP),
    ]
    add_rr_lathe(bm, base, COL_HW, COL_HW, 0.004, center=(x, COL_Y, 0.0), mat_idx=STONE)
    # Rusticated shaft: drafted blocks over a recessed core.
    _box(bm, (x, COL_Y, 0.5 * (BASE_TOP + CAP_Z)), (0.37, 0.37, CAP_Z - BASE_TOP), STONE, r=0.004)
    n = 7
    h = (CAP_Z - BASE_TOP) / n
    for k in range(n):
        zc = BASE_TOP + h * (k + 0.5)
        _box(bm, (x, COL_Y, zc), (2 * COL_HW, 2 * COL_HW, h - 0.010), STONE, r=0.016)
    cap = [
        (0.0, 0.0),
        (-0.012, 0.01),
        (-0.012, 0.03),
        (0.0, 0.04),
        (0.0, 0.16),
        (-0.015, 0.18),
        (-0.04, 0.21),
        (-0.06, 0.25),
        (-0.065, 0.27),
        (-0.075, 0.28),
        (-0.075, BEAM_Z - CAP_Z),
    ]
    add_rr_lathe(bm, cap, COL_HW, COL_HW, 0.004, center=(x, COL_Y, CAP_Z), mat_idx=STONE)


def _beams(bm) -> None:
    bh = SLAB_Z - BEAM_Z
    x1 = COL_X + COL_HW + 0.075
    _box(bm, (0.0, COL_Y, BEAM_Z + bh * 0.5), (2 * x1, 0.36, bh), STONE, r=0.012)
    add_rod(
        bm,
        (-x1 + 0.02, COL_Y - 0.18, BEAM_Z + 0.02),
        (x1 - 0.02, COL_Y - 0.18, BEAM_Z + 0.02),
        0.014,
        mat_idx=STONE,
    )
    for sx in (-1.0, 1.0):  # side beams bearing into the wall pilasters (front at y = 0.72)
        y0, y1 = COL_Y, Y_BACK - 0.10
        _box(
            bm,
            (sx * COL_X, 0.5 * (y0 + y1), BEAM_Z + bh * 0.5),
            (0.32, y1 - y0, bh),
            STONE,
            r=0.012,
        )
    # Soffit panel moulding between the beams.
    bead = ease_polygon_corners([(0.0, 0.0), (0.05, 0.0), (0.05, 0.03), (0.0, 0.03)], 0.008)
    px0, py0 = -COL_X + 0.16, COL_Y + 0.18
    add_profiled_frame(
        bm,
        (px0, py0, SLAB_Z - 0.03),
        (1.0, 0.0, 0.0),
        (0.0, 1.0, 0.0),
        -2 * px0,
        0.72 - py0,
        bead,
        mat_idx=STONE,
    )


def _slab(bm) -> None:
    edge = (
        (0.08, 0.0),
        (0.08, 0.02),
        (0.05, 0.03),
        (0.03, 0.06),
        (0.0, 0.09),
        (0.0, 0.22),
        (0.015, 0.235),
        (0.015, 0.27),
        (0.03, 0.30),
    )
    depth = Y_BACK - (COL_Y - 0.35)
    yc = Y_BACK - depth * 0.5
    add_loft(
        bm,
        profiled_slab_rings((0.0, yc), SLAB_Z, (SLAB_W, depth), edge=edge, corner_r=0.03),
        mat_idx=SLAB,
    )
    # Flashing upstand where the slab meets the wall.
    _box(bm, (0.0, Y_BACK - 0.06, SLAB_Z + 0.33), (SLAB_W - 0.08, 0.04, 0.10), SLAB, r=0.01)


def build() -> bpy.types.Object:
    bm = bmesh.new()
    for sx in (-1.0, 1.0):
        _column(bm, sx * COL_X)
    _beams(bm)
    _slab(bm)
    return build_mesh_object(
        ASSET_ID,
        bm,
        ["SLOT_STUCCO_EXTERIOR", "SLOT_CONCRETE_AGED"],
        uv_scale=1.0,
        smooth_shading=True,
        add_weighted_normals=True,
        auto_sharp_angle_deg=50.0,
    )


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
