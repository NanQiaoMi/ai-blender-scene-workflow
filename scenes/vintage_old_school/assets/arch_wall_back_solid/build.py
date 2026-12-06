"""Standalone asset builder: arch_wall_back_solid (7.20 x 0.24 x 3.60 m).

Gate 3 rebuild (docs/DETAIL_BUDGET.md): the classroom's back wall as plastered work instead
of stacked boxes —

* hand-floated lime plaster over a painted green dado (shared ``_wall_kit``), moulded
  skirting, dado chair rail and picture rail;
* the class "blackboard newspaper" (黑板报) board: a moulded frame round a painted board,
  with a chalk ledge along its foot.

Slots unchanged: 0 SLOT_WALL_PLASTER, 1 SLOT_DADO_GREEN. Origin bottom-centre, room face
toward +Y.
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
    add_profiled_frame,
    add_rounded_box,
    add_sweep,
    ease_polygon_corners,
)
from blender_lib.geo_primitives import build_mesh_object  # noqa: E402
from scenes.vintage_old_school.assets._geo_utils import run_build_and_save  # noqa: E402
from scenes.vintage_old_school.assets._wall_kit import (  # noqa: E402
    DADO_SKIN,
    add_standard_trims,
    add_wall_body,
)

ASSET_ID = "arch_wall_back_solid"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"
PLASTER, DADO = 0, 1
SLOTS = ["SLOT_WALL_PLASTER", "SLOT_DADO_GREEN"]

WX, DY, HZ = 7.20, 0.24, 3.60
ROOM = 1
HALF_T = DY / 2
Y_FACE = HALF_T
BOARD_W, BOARD_H, BOARD_Z0 = 3.20, 1.15, 1.32
FW, FT = 0.050, 0.030
UP = (0.0, 0.0, 1.0)


def frame_section() -> list[tuple[float, float]]:
    """s = 0 outer edge -> FW (board side); t = projection from the wall toward the room."""
    pts = [(0.0, 0.0), (FW, 0.0), (FW, 0.012)]
    for k in range(1, 8):  # ovolo down onto the board
        a = (math.pi / 2) * k / 8
        pts.append((FW - 0.010 + 0.010 * math.cos(a), 0.012 + 0.010 * math.sin(a)))
    pts.append((FW - 0.016, FT - 0.002))
    for k in range(0, 8):  # rounded outer edge
        a = (math.pi / 2) * k / 7
        pts.append((0.010 - 0.010 * math.sin(a), FT - 0.010 + 0.010 * math.cos(a)))
    return ease_polygon_corners(pts, 0.0010)


def ledge_section() -> list[tuple[float, float]]:
    """Chalk ledge: s = projection toward the room, t = height (tray with a rounded lip)."""
    pts = [(0.0, -0.030), (0.010, -0.030)]
    for k in range(1, 6):  # coved bracket face under the tray
        a = (math.pi / 2) * k / 6
        pts.append((0.010 + 0.040 * math.sin(a), -0.030 + 0.020 * (1 - math.cos(a))))
    pts += [(0.055, -0.006)]
    for k in range(0, 7):  # rounded lip
        a = -math.pi / 2 + math.pi * k / 6
        pts.append((0.055 + 0.005 * math.cos(a), 0.0 + 0.006 * math.sin(a)))
    pts += [(0.050, 0.006), (0.048, -0.001), (0.014, -0.001), (0.012, 0.010), (0.0, 0.010)]
    return ease_polygon_corners(pts, 0.0010)


def _newspaper_board(bm) -> None:
    y = Y_FACE + DADO_SKIN - 0.001
    x_r = BOARD_W / 2
    # up = cross(-X, Z) = +Y: frame depth toward the room.
    add_profiled_frame(
        bm,
        (x_r, y, BOARD_Z0),
        (-1.0, 0.0, 0.0),
        UP,
        BOARD_W,
        BOARD_H,
        frame_section(),
        mat_idx=DADO,
    )
    add_rounded_box(
        bm,
        (0.0, y + 0.006, BOARD_Z0 + BOARD_H / 2),
        ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), UP),
        (BOARD_W - 2 * FW + 0.020, 0.012, BOARD_H - 2 * FW + 0.020),
        radius=0.002,
        segments=2,
        mat_idx=DADO,
    )
    xs = [x_r - FW - (BOARD_W - 2 * FW) * k / 8 for k in range(9)]  # path -X: s -> +Y
    add_sweep(
        bm,
        ledge_section(),
        [(x, y, BOARD_Z0 + FW - 0.004) for x in xs],
        up=UP,
        end_ease=0.004,
        mat_idx=DADO,
    )


def build() -> bpy.types.Object:
    bm = bmesh.new()
    add_wall_body(
        bm, -WX / 2, WX / 2, HALF_T, HZ, ROOM, plaster_idx=PLASTER, dado_idx=DADO, phase=1.3
    )
    add_standard_trims(bm, -WX / 2, WX / 2, HALF_T, ROOM, dado_idx=DADO, plaster_idx=PLASTER)
    _newspaper_board(bm)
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
