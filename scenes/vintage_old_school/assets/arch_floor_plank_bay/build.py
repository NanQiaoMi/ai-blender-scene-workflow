"""Standalone asset builder: arch_floor_plank_bay (7.20 x 9.60 x 0.12 m).

Gate 3 rebuild (docs/DETAIL_BUDGET.md): an old classroom strip floor instead of 72 bevelled
boxes on a slab —

* every board swept from a real floorboard section: eased arrises, a slight cup across the
  face and a tongue-and-groove V-joint, so the seams read in grazing light;
* boards undulate a fraction of a millimetre along their length (worn, settled floor) and
  stand at slightly different heights;
* staggered butt joints with eased board ends, each end face-nailed with two cut-nail heads.

Single SLOT_WOOD_FLOOR slot as before. Origin bottom-centre, boards run along Y.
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
    add_rounded_box,
    add_screw_head,
    add_sweep,
    ease_polygon_corners,
)
from blender_lib.geo_primitives import build_mesh_object  # noqa: E402
from scenes.vintage_old_school.assets._geo_utils import run_build_and_save  # noqa: E402

ASSET_ID = "arch_floor_plank_bay"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"
SLOTS = ["SLOT_WOOD_FLOOR"]

WX, DY, HZ = 7.20, 9.60, 0.12
SUB_T = 0.095
BOARD_T = HZ - SUB_T - 0.0014  # leaves room for the cup and wear wave
PLANK_W = 0.20
SEAM = 0.003
UP = (0.0, 0.0, 1.0)


def board_section(w: float, t: float, cup: float) -> list[tuple[float, float]]:
    """Path +Y with up Z: s -> +X across the board, t = height. Cupped face, eased arrises."""
    hw = w / 2
    pts = [
        (-hw + 0.004, 0.0),
        (hw - 0.004, 0.0),
        (hw, 0.004),  # relieved underside
        (hw, t - 0.004),
        (hw - 0.0012, t - 0.0010),
    ]
    for k in range(1, 8):  # cupped face: edges a fraction higher than the middle
        u = k / 8
        s = hw - 0.0025 - (w - 0.005) * u
        pts.append((s, t - cup * (1.0 - (2 * u - 1) ** 2)))
    pts += [(-hw + 0.0012, t - 0.0010), (-hw, t - 0.004), (-hw, 0.004)]
    return ease_polygon_corners(pts, 0.0009)


def _board(bm, x: float, y0: float, y1: float, seed: int) -> None:
    n = max(3, round((y1 - y0) / 0.9))
    lift = 0.0003 * math.sin(seed * 1.7)
    path = []
    for k in range(n + 1):
        y = y0 + (y1 - y0) * k / n
        wave = 0.0004 * math.sin(y * 2.3 + seed * 0.9)
        path.append((x, y, SUB_T + lift + wave + 0.0006))
    cup = 0.0005 + 0.0003 * ((seed * 7) % 3)
    add_sweep(bm, board_section(PLANK_W - SEAM, BOARD_T, cup), path, up=UP, end_ease=0.0018)
    for y in (y0 + 0.035, y1 - 0.035):  # cut-nail heads at each board end, set into the cup
        z = SUB_T + 0.0006 + lift + 0.0004 * math.sin(y * 2.3 + seed * 0.9) + BOARD_T - cup
        for sx in (-1.0, 1.0):
            add_screw_head(bm, (x + sx * 0.055, y, z), UP, 0.0026, height=0.0008, segments=6)


def build() -> bpy.types.Object:
    bm = bmesh.new()
    add_rounded_box(
        bm,
        (0.0, 0.0, SUB_T / 2),
        ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), UP),
        (WX, DY, SUB_T),
        radius=0.004,
        segments=2,
    )
    n = round(WX / PLANK_W)
    for ix in range(n):
        x = -WX / 2 + (ix + 0.5) * PLANK_W
        joint = -DY / 2 + DY * (0.32 + 0.29 * ((ix * 5) % 7) / 6)  # staggered butt joints
        _board(bm, x, -DY / 2, joint - SEAM / 2, 2 * ix)
        _board(bm, x, joint + SEAM / 2, DY / 2, 2 * ix + 1)
    return build_mesh_object(
        ASSET_ID,
        bm,
        SLOTS,
        uv_scale=0.65,
        smooth_shading=True,
        add_weighted_normals=True,
        auto_sharp_angle_deg=50.0,
    )


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
