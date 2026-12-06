"""Standalone asset builder: prop_china_wall_map (0.95 x 0.03 x 1.10 m).

Gate 3 rebuild (docs/DETAIL_BUDGET.md): a printed classroom wall map (中国地图挂图) on
wooden rollers instead of two cylinders and a slab —

* printed sheet with real paper thickness, rounded edges, gentle cockling and a bottom
  edge that bows away from the wall; both ends wrap onto the rollers;
* top and bottom hardwood rollers with turned end knobs (the whole map stays within the
  0.95 m width);
* braided hanging cord from the top roller ends up to a wall nail with a turned head.

Single SLOT_WOOD_DESK slot as before (lookdev maps the print onto the sheet).
Origin bottom-centre, print faces -Y, wall at +Y.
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
    add_rod,
    add_screw_head,
    add_sweep,
    ease_polygon_corners,
    rounded_rect_profile,
)
from blender_lib.geo_primitives import build_mesh_object  # noqa: E402
from scenes.vintage_old_school.assets._geo_utils import run_build_and_save  # noqa: E402

ASSET_ID = "prop_china_wall_map"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"
SLOTS = ["SLOT_WOOD_DESK"]

WX, HZ = 0.95, 1.10
PAPER_HW = 0.420
ROLL_R = 0.011
Z_BOT_ROLL, Z_TOP_ROLL = 0.0155, 0.965
Y_WALL = 0.015
Y_ROLL = Y_WALL - 0.0145  # knobs (r 0.014) just touch the wall
PAPER_T = 0.0012
X_AXIS = (1.0, 0.0, 0.0)
TO_VIEWER = (0.0, -1.0, 0.0)


def _paper_y(x: float, z: float) -> float:
    """Front-skin y of the sheet: cockling plus a bottom edge bowing off the wall."""
    cockle = 0.0016 * math.sin(x * 23.0 + z * 9.0) * math.sin(z * 17.0 + 0.6)
    bow = -0.010 * max(0.0, 1.0 - (z - Z_BOT_ROLL) / 0.25) ** 2
    return Y_ROLL - 0.5 * PAPER_T + cockle + bow


def paper_ring(z: float, *, t: float = PAPER_T, inset: float = 0.0, nx: int = 48):
    """Closed XY section of the sheet at height z: front skin, rounded edge, back skin."""
    hw = PAPER_HW - inset
    front = [(-hw + 2 * hw * i / nx, z) for i in range(nx + 1)]
    pts = [(x, _paper_y(x, z) + 0.5 * (PAPER_T - t)) for x, _ in front]
    ring = list(pts)
    for k in range(1, 3):  # half-round edge at +x
        a = math.pi * k / 3
        ring.append((hw + 0.5 * t * math.sin(a), pts[-1][1] + 0.5 * t * (1 - math.cos(a))))
    ring += [(x, y + t) for x, y in reversed(pts)]
    for k in range(1, 3):  # half-round edge at -x
        a = math.pi * k / 3
        ring.append((-hw - 0.5 * t * math.sin(a), pts[0][1] + t - 0.5 * t * (1 - math.cos(a))))
    return [(x, y, z) for x, y in ring]


def _paper(bm) -> None:
    z0, z1 = Z_BOT_ROLL + 0.004, Z_TOP_ROLL - 0.004
    n = 22
    rings = [paper_ring(z0 - 0.0006, t=0.0003, inset=0.0006)]
    rings += [paper_ring(z0 + (z1 - z0) * k / n) for k in range(n + 1)]
    rings.append(paper_ring(z1 + 0.0006, t=0.0003, inset=0.0006))
    add_loft(bm, rings)
    # Where the sheet wraps onto each roller: a turned-over lap glued round the wood.
    for zc in (Z_BOT_ROLL, Z_TOP_ROLL):
        lap = rounded_rect_profile(0.024, 0.0024, 0.0011, segments=2)  # s = z, t = -y
        path = [(-PAPER_HW + 2 * PAPER_HW * k / 8, Y_ROLL - ROLL_R + 0.0004, zc) for k in range(9)]
        add_sweep(bm, lap, path, up=TO_VIEWER, end_ease=0.0008)


def knob_profile() -> list[tuple[float, float]]:
    pts = [(0.001, 0.0), (0.0135, 0.0), (0.0140, 0.003), (0.0115, 0.006), (0.0110, 0.009)]
    for k in range(1, 8):  # onion knob
        a = math.pi * k / 8
        pts.append((0.0110 + 0.0040 * math.sin(a), 0.009 + 0.018 * k / 8))
    pts += [(0.0085, 0.029), (0.0045, 0.033), (0.0025, 0.036), (0.001, 0.0365)]
    return ease_polygon_corners(pts, 0.0006)


def _rollers(bm) -> None:
    half = PAPER_HW + 0.006
    for zc in (Z_BOT_ROLL, Z_TOP_ROLL):
        y = Y_ROLL
        add_rod(bm, (-half, y, zc), (half, y, zc), ROLL_R, segments=18, end_ease=0.0015)
        for sx in (-1.0, 1.0):
            add_lathe_axis(
                bm,
                knob_profile(),
                origin=(sx * (half - 0.002), y, zc),
                axis=(sx, 0.0, 0.0),
                segments=18,
            )


def _cord_and_nail(bm) -> None:
    y = Y_ROLL
    nail = (0.0, Y_WALL - 0.012, HZ - 0.008)
    for sx in (-1.0, 1.0):
        start = (sx * (PAPER_HW - 0.012), y, Z_TOP_ROLL + ROLL_R - 0.002)
        path = []
        for k in range(13):
            u = k / 12
            sag = 0.006 * math.sin(math.pi * u)
            path.append(
                (
                    start[0] + (nail[0] - start[0]) * u,
                    start[1] + (nail[1] + 0.002 - start[1]) * u,
                    start[2] + (nail[2] - 0.004 - start[2]) * u - sag,
                )
            )
        add_sweep(
            bm,
            rounded_rect_profile(0.0034, 0.0034, 0.0016, segments=2),
            path,
            up=TO_VIEWER,
            end_ease=0.0010,
        )
        # Whipped cord binding round the roller.
        add_rod(
            bm,
            (start[0] - 0.007, y, Z_TOP_ROLL),
            (start[0] + 0.007, y, Z_TOP_ROLL),
            ROLL_R + 0.0018,
            segments=18,
            end_ease=0.0012,
        )
    add_rod(bm, (0.0, Y_WALL, nail[2]), (0.0, nail[1], nail[2]), 0.0018, segments=8)
    add_screw_head(bm, nail, TO_VIEWER, 0.0050, height=0.0030, segments=14)


def build() -> bpy.types.Object:
    bm = bmesh.new()
    _paper(bm)
    _rollers(bm)
    _cord_and_nail(bm)
    return build_mesh_object(
        ASSET_ID,
        bm,
        SLOTS,
        uv_scale=1.0,
        smooth_shading=True,
        add_weighted_normals=True,
        auto_sharp_angle_deg=50.0,
    )


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
