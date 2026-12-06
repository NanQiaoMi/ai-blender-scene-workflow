"""Standalone asset builder: arch_wall_front_blackboard (7.20 x 0.24 x 3.60 m).

Gate 3 rebuild (docs/DETAIL_BUDGET.md): the classroom's front (blackboard) wall as
plastered work instead of two stacked boxes with box trims —

* hand-floated lime plaster above a painted green dado, both with a faint float ripple;
* moulded skirting (ogee top), dado chair rail (cove, rounded nose, bead) and a small ovolo
  picture rail;
* 1980s electrics by the door (x = +3.32): wooden pattress board with eased edges, skirted
  fan-speed dial, two bat-toggle switches on turned bases, and a surface steel conduit
  rising to the ceiling, held by saddle clips with screws and entering through a bush.

Slots unchanged: 0 SLOT_WALL_PLASTER, 1 SLOT_DADO_GREEN, 2 SLOT_WOOD_DESK,
3 SLOT_METAL_IRON. Origin bottom-centre, room face toward -Y.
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
    add_ring,
    add_rod,
    add_rounded_box,
    add_screw_head,
    ease_polygon_corners,
    rounded_rect_profile,
)
from blender_lib.geo_primitives import build_mesh_object  # noqa: E402
from scenes.vintage_old_school.assets._geo_utils import run_build_and_save  # noqa: E402
from scenes.vintage_old_school.assets._wall_kit import (  # noqa: E402
    add_standard_trims,
    add_wall_body,
)

ASSET_ID = "arch_wall_front_blackboard"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"
PLASTER, DADO, WOOD, IRON = 0, 1, 2, 3
SLOTS = ["SLOT_WALL_PLASTER", "SLOT_DADO_GREEN", "SLOT_WOOD_DESK", "SLOT_METAL_IRON"]

WX, DY, HZ = 7.20, 0.24, 3.60
ROOM = -1
HALF_T = DY / 2
X_AXIS, Y_AXIS, Z_AXIS = (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)
TO_ROOM = (0.0, -1.0, 0.0)

SW_X = 3.32
BOARD_Z0, BOARD_H, BOARD_T = 1.32, 0.24, 0.024
Y_FACE = -HALF_T - 0.0015  # painted plaster face
Y_BOARD = Y_FACE - BOARD_T  # room face of the pattress board
CONDUIT_R = 0.010
Y_CONDUIT = Y_FACE - CONDUIT_R - 0.001


def dial_profile() -> list[tuple[float, float]]:
    """Skirted Bakelite fan-speed dial: (r, height toward the room)."""
    pts = [
        (0.001, 0.0),
        (0.024, 0.0),
        (0.025, 0.002),
        (0.023, 0.005),
        (0.016, 0.007),
        (0.015, 0.016),
    ]
    for k in range(1, 6):
        a = (math.pi / 2) * k / 6
        pts.append((0.015 - 0.004 * math.sin(a), 0.016 + 0.004 * math.sin(a)))
    pts += [(0.008, 0.021), (0.001, 0.0215)]
    return ease_polygon_corners(pts, 0.0007)


def _switchboard(bm) -> None:
    zc = BOARD_Z0 + BOARD_H / 2
    add_rounded_box(
        bm,
        (SW_X, Y_FACE - BOARD_T / 2, zc),
        (X_AXIS, Y_AXIS, Z_AXIS),
        (0.15, BOARD_T, BOARD_H),
        radius=0.005,
        segments=2,
        mat_idx=WOOD,
    )
    add_lathe_axis(
        bm, dial_profile(), origin=(SW_X, Y_BOARD, 1.48), axis=TO_ROOM, segments=20, mat_idx=IRON
    )
    base = ease_polygon_corners(
        [
            (0.001, 0.0),
            (0.016, 0.0),
            (0.0165, 0.003),
            (0.012, 0.008),
            (0.006, 0.011),
            (0.001, 0.0115),
        ],
        0.0008,
    )
    for tx in (SW_X - 0.034, SW_X + 0.034):
        add_lathe_axis(
            bm, base, origin=(tx, Y_BOARD, 1.375), axis=TO_ROOM, segments=16, mat_idx=IRON
        )
        # Bat toggle thrown upward.
        tip = (tx, Y_BOARD - 0.026, 1.375 + 0.012)
        add_rod(
            bm, (tx, Y_BOARD - 0.009, 1.375), tip, 0.0028, segments=8, end_ease=0.0012, mat_idx=IRON
        )
    for dx, dz in (
        (-0.058, 0.020),
        (0.058, 0.020),
        (-0.058, BOARD_H - 0.020),
        (0.058, BOARD_H - 0.020),
    ):
        add_screw_head(
            bm, (SW_X + dx, Y_BOARD, BOARD_Z0 + dz), TO_ROOM, 0.0045, segments=10, mat_idx=IRON
        )


def _conduit(bm) -> None:
    z0, z1 = BOARD_Z0 + BOARD_H, HZ
    add_rod(
        bm,
        (SW_X, Y_CONDUIT, z0 + 0.010),
        (SW_X, Y_CONDUIT, z1),
        CONDUIT_R,
        segments=14,
        mat_idx=IRON,
    )
    # Entry bush where the conduit enters the board.
    bush = ease_polygon_corners(
        [
            (0.001, 0.0),
            (0.016, 0.0),
            (0.016, 0.006),
            (0.013, 0.010),
            (0.0125, 0.020),
            (0.001, 0.020),
        ],
        0.0008,
    )
    add_lathe_axis(
        bm, bush, origin=(SW_X, Y_CONDUIT, z0 - 0.002), axis=Z_AXIS, segments=16, mat_idx=IRON
    )
    # Saddle clips with two fixing screws each.
    sec = rounded_rect_profile(0.0022, 0.016, 0.0010, segments=2, center=(CONDUIT_R + 0.0011, 0.0))
    for z in (1.85, 2.35, 2.85, 3.35):
        add_ring(bm, sec, origin=(SW_X, Y_CONDUIT, z), axis=Z_AXIS, segments=18, mat_idx=IRON)
        for sx in (-1.0, 1.0):
            add_rounded_box(
                bm,
                (SW_X + sx * 0.019, Y_FACE - 0.0011, z),
                (X_AXIS, Y_AXIS, Z_AXIS),
                (0.014, 0.0022, 0.016),
                radius=0.0008,
                segments=1,
                mat_idx=IRON,
            )
            add_screw_head(
                bm,
                (SW_X + sx * 0.020, Y_FACE - 0.0022, z),
                TO_ROOM,
                0.0032,
                segments=8,
                mat_idx=IRON,
            )


def build() -> bpy.types.Object:
    bm = bmesh.new()
    add_wall_body(bm, -WX / 2, WX / 2, HALF_T, HZ, ROOM, plaster_idx=PLASTER, dado_idx=DADO)
    add_standard_trims(bm, -WX / 2, WX / 2, HALF_T, ROOM, dado_idx=DADO, plaster_idx=PLASTER)
    _switchboard(bm)
    _conduit(bm)
    return build_mesh_object(
        ASSET_ID,
        bm,
        SLOTS,
        uv_scale=0.5,
        smooth_shading=True,
        add_weighted_normals=True,
        auto_sharp_angle_deg=50.0,
    )


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
