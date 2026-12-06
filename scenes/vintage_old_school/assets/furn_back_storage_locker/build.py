"""Standalone asset builder: furn_back_storage_locker (2.20 x 0.42 x 1.05 m).

Gate 3 rebuild (docs/DETAIL_BUDGET.md): the classroom's back-row wooden storage cabinet as
joiner's work instead of three boxes, four slabs and cylinder knobs —

* end panels running down to the floor as feet, recessed toe-kick plinth, boarded back;
* counter top with a thumbnail-moulded front edge, ovolo moulding returned under it;
* four frame-and-panel doors hung in pairs: stuck ovolo on the frames, a moulded mid rail,
  raised-and-fielded panels above and below;
* turned mushroom knobs, round escutcheons and barrel hinge knuckles.

Single SLOT_WOOD_DESK slot as before. Origin bottom-centre, doors face +Y (into the
classroom, unchanged), back against the wall at -Y.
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
    add_profiled_frame,
    add_rod,
    add_rounded_box,
    add_sweep,
    ease_polygon_corners,
    molding_profile,
    rr_lathe_rings,
)
from blender_lib.geo_primitives import build_mesh_object  # noqa: E402
from scenes.vintage_old_school.assets._geo_utils import run_build_and_save  # noqa: E402

ASSET_ID = "furn_back_storage_locker"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"
SLOTS = ["SLOT_WOOD_DESK"]

WX, DY, HZ = 2.20, 0.42, 1.05
TOP_T = 0.032
Z_TOP = HZ - TOP_T
HX = 1.08  # carcass half width
Y_BACK, Y_FRONT = -0.195, 0.165  # carcass back / front face
END_T = 0.022
DOOR_T = 0.022
Y_DOOR = Y_FRONT + 0.001  # door back face
Z_DOOR0, Z_DOOR1 = 0.100, 0.985
DOOR_GAP = 0.004
DOOR_W = (2 * HX - 0.004 - 3 * DOOR_GAP) / 4
STILE = 0.062
MID_H = 0.034  # half height of the mid rail
Z_MID = 0.52
X_AXIS, Y_AXIS, Z_AXIS = (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)
TO_ROOM = Y_AXIS


def _carcass(bm) -> None:
    depth = Y_FRONT - Y_BACK
    yc = (Y_FRONT + Y_BACK) / 2
    for sx in (-1.0, 1.0):  # end panels doubling as feet
        add_rounded_box(
            bm,
            (sx * (HX - END_T / 2), yc, Z_TOP / 2),
            (X_AXIS, Y_AXIS, Z_AXIS),
            (END_T, depth, Z_TOP),
            radius=0.004,
            segments=2,
        )
    # Recessed toe-kick plinth between the ends.
    add_rounded_box(
        bm,
        (0.0, yc - 0.020, 0.045),
        (X_AXIS, Y_AXIS, Z_AXIS),
        (2 * (HX - END_T), depth - 0.040, 0.090),
        radius=0.003,
        segments=2,
    )
    # Boarded back: five V-jointed boards.
    n = 5
    bw = 2 * (HX - END_T) / n
    for i in range(n):
        x = -(HX - END_T) + bw * (i + 0.5)
        add_rounded_box(
            bm,
            (x, Y_BACK + 0.006, Z_TOP / 2 + 0.040),
            (X_AXIS, Y_AXIS, Z_AXIS),
            (bw - 0.001, 0.012, Z_TOP - 0.080),
            radius=0.0025,
            segments=2,
        )


def top_section() -> list[tuple[float, float]]:
    """Path +X with up Z: s -> -Y (s = -DY/2 is the room-side edge), t = height."""
    f, b = -DY / 2, DY / 2
    pts = [(b, 0.0), (b, TOP_T)]
    for k in range(9):  # thumbnail edge rolling over the front
        a = (math.pi / 2) * k / 8
        pts.append((f + 0.014 - 0.014 * math.sin(a), TOP_T - 0.014 * (1 - math.cos(a))))
    pts += [(f + 0.002, 0.012), (f + 0.006, 0.005), (f + 0.010, 0.0)]
    return ease_polygon_corners(pts, 0.0012)


def _top(bm) -> None:
    add_sweep(
        bm,
        top_section(),
        [(-WX / 2, 0.0, Z_TOP), (0.0, 0.0, Z_TOP), (WX / 2, 0.0, Z_TOP)],
        up=Z_AXIS,
        end_ease=0.004,
    )
    # Ovolo returned round the front and both ends under the top.
    h = 0.028
    z = Z_TOP - h
    path = [(HX, Y_BACK, z), (HX, Y_FRONT, z), (-HX, Y_FRONT, z), (-HX, Y_BACK, z)]
    add_sweep(bm, molding_profile("ovolo", 0.014, h, samples=8), path, up=Z_AXIS)


def stile_section() -> list[tuple[float, float]]:
    """s = 0 outer edge -> STILE (panel side); t = thickness toward the room."""
    w, r = STILE, 0.008
    pts = [(0.0, 0.0), (w, 0.0), (w, 0.006)]
    for k in range(1, 9):  # stuck ovolo dropping into the panel groove
        a = (math.pi / 2) * k / 8
        pts.append((w - r + r * math.cos(a), 0.006 + r * math.sin(a)))
    pts += [(w - r - 0.003, DOOR_T - 0.002), (w - r - 0.005, DOOR_T)]
    for k in range(0, 7):  # rounded arris on the outer edge
        a = (math.pi / 2) * k / 6
        pts.append((0.004 - 0.004 * math.sin(a), DOOR_T - 0.004 + 0.004 * math.cos(a)))
    return ease_polygon_corners(pts, 0.0008)


def mid_rail_section() -> list[tuple[float, float]]:
    """Path +X with up +Y: s -> +Z (across the rail), t = thickness toward the room."""
    h, r = MID_H, 0.008
    lower = [(-h, 0.0), (h, 0.0), (h, 0.006)]
    for k in range(1, 9):
        a = (math.pi / 2) * k / 8
        lower.append((h - r + r * math.cos(a), 0.006 + r * math.sin(a)))
    lower.append((h - r - 0.004, DOOR_T))
    upper = [(-s, t) for s, t in reversed(lower[2:])]
    return ease_polygon_corners(lower + upper, 0.0008)


def _raised_panel(bm, cx: float, cz: float, hx: float, hz: float) -> None:
    """Raised-and-fielded panel lofted round a rounded rectangle in the door plane."""
    prof = [
        (-0.006, 0.000),
        (-0.006, 0.006),
        (-0.002, 0.008),
        (0.006, 0.010),
        (0.030, 0.015),
        (0.034, 0.017),
        (0.040, 0.0175),
    ]
    rings = rr_lathe_rings(prof, hx, hz, 0.010, center=(cx, cz, 0.0), corner_segments=3)
    y0 = Y_DOOR + 0.004
    # Plan (x, y) -> door plane (x, z); swapping axes mirrors, so reverse the ring order.
    add_loft(bm, [[(x, y0 + d, y) for x, y, d in reversed(ring)] for ring in rings])


def knob_profile() -> list[tuple[float, float]]:
    pts = [(0.001, 0.0), (0.011, 0.0), (0.0115, 0.002), (0.0070, 0.006), (0.0058, 0.010)]
    for k in range(11):  # squashed mushroom head, from under the rim over the crown
        a = math.radians(-50.0 + 140.0 * k / 10)
        pts.append((0.0153 * math.cos(a), 0.017 + 0.007 * math.sin(a)))
    return ease_polygon_corners(pts, 0.0005)


def escutcheon_profile() -> list[tuple[float, float]]:
    return ease_polygon_corners(
        [
            (0.001, 0.0),
            (0.012, 0.0),
            (0.0125, 0.0012),
            (0.010, 0.0026),
            (0.004, 0.0030),
            (0.003, 0.0018),
            (0.001, 0.0018),
        ],
        0.0004,
    )


def _door(bm, i: int) -> None:
    x0 = -HX + 0.002 + i * (DOOR_W + DOOR_GAP)
    cx = x0 + DOOR_W / 2
    add_profiled_frame(
        bm,
        (x0 + DOOR_W, Y_DOOR, Z_DOOR0),
        (-1.0, 0.0, 0.0),
        Z_AXIS,
        DOOR_W,
        Z_DOOR1 - Z_DOOR0,
        stile_section(),
    )
    xi0, xi1 = x0 + STILE - 0.004, x0 + DOOR_W - STILE + 0.004
    add_sweep(bm, mid_rail_section(), [(xi0, Y_DOOR, Z_MID), (xi1, Y_DOOR, Z_MID)], up=TO_ROOM)
    ohx = DOOR_W / 2 - STILE + 0.010
    for z_lo, z_hi in ((Z_DOOR0 + STILE, Z_MID - MID_H), (Z_MID + MID_H, Z_DOOR1 - STILE)):
        _raised_panel(bm, cx, (z_lo + z_hi) / 2, ohx, (z_hi - z_lo) / 2 + 0.010)
    hinge_left = i % 2 == 0  # doors hang in pairs, meeting stiles in the middle of each pair
    edge = x0 + DOOR_W if hinge_left else x0
    inward = -1.0 if hinge_left else 1.0
    kx = edge + inward * STILE / 2
    y_face = Y_DOOR + DOOR_T
    add_lathe_axis(bm, knob_profile(), origin=(kx, y_face, 0.64), axis=TO_ROOM, segments=16)
    add_lathe_axis(bm, escutcheon_profile(), origin=(kx, y_face, 0.585), axis=TO_ROOM, segments=14)
    hx = x0 - 0.001 if hinge_left else x0 + DOOR_W + 0.001
    for zc in (Z_DOOR0 + 0.10, Z_DOOR1 - 0.10):  # barrel hinge knuckles
        add_rod(
            bm,
            (hx, Y_DOOR + 0.002, zc - 0.035),
            (hx, Y_DOOR + 0.002, zc + 0.035),
            0.0045,
            segments=10,
            end_ease=0.0012,
        )


def build() -> bpy.types.Object:
    bm = bmesh.new()
    _carcass(bm)
    _top(bm)
    for i in range(4):
        _door(bm, i)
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
