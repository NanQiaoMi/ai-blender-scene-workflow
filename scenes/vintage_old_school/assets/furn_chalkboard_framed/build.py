"""Standalone asset builder: furn_chalkboard_framed (3.80 x 0.14 x 1.28 m).

Gate 3 rebuild (docs/DETAIL_BUDGET.md): a joiner-made school chalkboard instead of four
bevelled boxes round a slab —

* mitred hardwood frame with an outer bead, flat face and ovolo sticking into a rebate;
* slate panel seated in the rebate behind a mitred astragal slip-bead;
* a full-width chalk trough swept from one section (back upstand, curved trough, rounded
  front lip) with turned end stops;
* brass corner L-straps and bottom straps fixed with round-head screws, D-ring hangers;
* felt eraser with a moulded wooden back, seven turned chalk sticks (white / yellow / red)
  and a tapered teacher's pointer with a turned knob.

Material indices are unchanged from the previous script (lookdev binds by slot order).
Origin bottom-centre, board face toward -Y, wall side at +Y.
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
    add_profiled_frame,
    add_rod,
    add_rounded_box,
    add_screw_head,
    add_sweep,
    ease_polygon_corners,
    molding_profile,
    rounded_rect_profile,
    turned_profile,
)
from blender_lib.geo_primitives import build_mesh_object  # noqa: E402
from scenes.vintage_old_school.assets._geo_utils import run_build_and_save  # noqa: E402

ASSET_ID = "furn_chalkboard_framed"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"

WOOD, SLATE, BRASS, CHALK_W, CHALK_Y, CHALK_R, FELT = range(7)
SLOTS = [
    "SLOT_WOOD_DESK",
    "SLOT_CHALKBOARD",
    "SLOT_METAL_IRON",
    "SLOT_WALL_PLASTER",
    "SLOT_WALL_PLASTER",
    "SLOT_BRICK_RED",
    "SLOT_CHALKBOARD",
]

WX, HZ = 3.80, 1.28
Y_BACK = 0.055  # wall side of the frame
FW, FT = 0.068, 0.045  # frame face width, frame depth (toward -Y)
Y_FRONT = Y_BACK - FT  # frame face plane
X_AXIS, Z_AXIS, Y_AXIS = (1.0, 0.0, 0.0), (0.0, 0.0, 1.0), (0.0, 1.0, 0.0)
TO_VIEWER = (0.0, -1.0, 0.0)


def frame_section() -> list[tuple[float, float]]:
    """s = 0 outer edge -> FW (opening side); t = projection from the wall toward -Y."""
    pts: list[tuple[float, float]] = [(0.0, 0.0), (FW, 0.0), (FW, 0.014)]
    r = 0.012
    for k in range(1, 12):  # ovolo sticking dropping into the slate rebate
        a = (math.pi / 2) * k / 12
        pts.append((FW - r + r * math.cos(a), 0.014 + r * math.sin(a)))
    pts += [(FW - r - 0.004, 0.026 + 0.004)]
    for k in range(1, 7):  # small cove up onto the flat face
        a = (math.pi / 2) * k / 6
        pts.append((FW - r - 0.004 - 0.006 * math.sin(a), 0.030 + 0.006 * (1 - math.cos(a))))
    rb = 0.013
    pts.append((rb + 0.004, FT - 0.002))
    for k in range(0, 11):  # outer bead (half round) rolling over the outside edge
        a = (math.pi / 2) * k / 10
        pts.append((rb - rb * math.sin(a), FT - rb + rb * math.cos(a)))
    return ease_polygon_corners(pts, 0.0015)


def _frame(bm) -> None:
    add_profiled_frame(
        bm, (-WX / 2, Y_BACK, 0.0), X_AXIS, Z_AXIS, WX, HZ, frame_section(), mat_idx=WOOD
    )
    # Astragal slip-bead holding the slate in its rebate (swap s/t: width across, t = proud).
    bead = [(t, s) for s, t in molding_profile("astragal", 0.009, 0.014, samples=10)]
    y_slate = Y_BACK - 0.020
    add_profiled_frame(
        bm,
        (-WX / 2 + FW - 0.004, y_slate, FW - 0.004),
        X_AXIS,
        Z_AXIS,
        WX - 2 * FW + 0.008,
        HZ - 2 * FW + 0.008,
        bead,
        mat_idx=WOOD,
    )
    add_rounded_box(
        bm,
        (0.0, y_slate + 0.010, HZ / 2),
        (X_AXIS, Z_AXIS, Y_AXIS),
        (WX - 2 * FW + 0.024, HZ - 2 * FW + 0.024, 0.020),
        radius=0.003,
        segments=2,
        mat_idx=SLATE,
    )


def tray_section() -> list[tuple[float, float]]:
    """s = distance in front of the frame face (toward -Y), t = height above the board foot."""
    pts = [(0.0, 0.0), (0.090, 0.0)]
    for k in range(0, 9):  # rounded front lip
        a = math.pi * k / 8
        pts.append((0.090 - 0.007 + 0.007 * math.cos(a - math.pi / 2), 0.026 + 0.007 * math.sin(a)))
    pts += [(0.076, 0.018)]
    for k in range(1, 12):  # curved trough floor
        a = math.pi * k / 12
        pts.append((0.048 + 0.028 * math.cos(a), 0.018 - 0.008 * math.sin(a)))
    pts += [(0.014, 0.024), (0.012, 0.050), (0.004, 0.056), (0.0, 0.056)]
    return ease_polygon_corners(pts, 0.0015)


def _tray(bm) -> float:
    x0, x1 = -WX / 2 + 0.03, WX / 2 - 0.03
    path = [(x0 + (x1 - x0) * k / 12, Y_FRONT, 0.0) for k in range(13)]
    add_sweep(bm, tray_section(), path, up=Z_AXIS, end_ease=0.004, mat_idx=WOOD)
    stop = turned_profile(0.022, 0.016, 0.010, beads=(0.5,), bead_r=0.003, samples=14)
    for sx, x in ((1.0, x0), (-1.0, x1)):  # turned end stops close the trough
        add_lathe_axis(
            bm, stop, origin=(x + sx * 0.012, Y_FRONT - 0.048, 0.016), axis=Z_AXIS, segments=16
        )
    return 0.012  # trough floor height


def _strap(bm, path) -> None:
    add_sweep(
        bm,
        rounded_rect_profile(0.024, 0.003, 0.0012, segments=2),
        path,
        up=TO_VIEWER,
        end_ease=0.0015,
        mat_idx=BRASS,
    )


def _hardware(bm) -> None:
    y = Y_FRONT - 0.0015
    arm = 0.15
    for sx in (-1.0, 1.0):
        cx = sx * (WX / 2 - 0.016)
        # Top corner L-strap
        c = (cx, y, HZ - 0.016)
        _strap(bm, [(cx - sx * arm, y, c[2]), c, (cx, y, c[2] - arm)])
        for p in (
            (cx - sx * 0.05, c[2]),
            (cx - sx * 0.12, c[2]),
            (cx, c[2] - 0.05),
            (cx, c[2] - 0.12),
        ):
            add_screw_head(bm, (p[0], y - 0.0015, p[1]), TO_VIEWER, 0.0045, mat_idx=BRASS)
        # Bottom corner strap above the chalk trough
        _strap(bm, [(cx, y, 0.070), (cx, y, 0.070 + arm)])
        for z in (0.095, 0.195):
            add_screw_head(bm, (cx, y - 0.0015, z), TO_VIEWER, 0.0045, mat_idx=BRASS)
        # D-ring hanger on the top rail
        hx, hz = sx * 1.20, HZ - 0.034
        add_rounded_box(
            bm,
            (hx, y - 0.001, hz - 0.012),
            (X_AXIS, Z_AXIS, TO_VIEWER),
            (0.040, 0.030, 0.003),
            radius=0.001,
            mat_idx=BRASS,
        )
        add_screw_head(bm, (hx, y - 0.0045, hz - 0.016), TO_VIEWER, 0.004, mat_idx=BRASS)
        ring = [
            (
                hx + 0.012 * math.cos(2 * math.pi * k / 16),
                y - 0.006,
                hz + 0.012 * math.sin(2 * math.pi * k / 16),
            )
            for k in range(16)
        ]
        add_sweep(
            bm,
            rounded_rect_profile(0.004, 0.004, 0.0019, segments=3),
            ring,
            up=TO_VIEWER,
            closed_path=True,
            mat_idx=BRASS,
        )


def _tray_items(bm, floor: float) -> None:
    yc = Y_FRONT - 0.048
    # Felt eraser: felt pad, moulded wooden back, finger grip
    ex = -0.78
    add_rounded_box(
        bm,
        (ex, yc, floor + 0.010),
        (X_AXIS, Y_AXIS, Z_AXIS),
        (0.140, 0.044, 0.018),
        radius=0.004,
        segments=2,
        mat_idx=FELT,
    )
    add_rounded_box(
        bm,
        (ex, yc, floor + 0.026),
        (X_AXIS, Y_AXIS, Z_AXIS),
        (0.146, 0.048, 0.014),
        radius=0.005,
        segments=3,
        mat_idx=WOOD,
    )
    grip = [
        (ex - 0.055 + 0.11 * k / 10, yc, floor + 0.033 + 0.010 * math.sin(math.pi * k / 10))
        for k in range(11)
    ]
    add_sweep(
        bm,
        rounded_rect_profile(0.022, 0.010, 0.0045, segments=3),
        grip,
        up=Z_AXIS,
        end_ease=0.003,
        mat_idx=WOOD,
    )
    # Seven chalk sticks lying in the trough
    r = 0.0055
    for cx, dy, length, yaw, mat in (
        (-0.52, 0.006, 0.072, 12.0, CHALK_W),
        (-0.45, -0.002, 0.064, -8.0, CHALK_Y),
        (-0.36, 0.004, 0.076, 5.0, CHALK_W),
        (0.35, -0.004, 0.068, -14.0, CHALK_W),
        (0.44, 0.005, 0.062, 18.0, CHALK_R),
        (0.88, -0.005, 0.078, -6.0, CHALK_Y),
        (0.96, 0.003, 0.060, 9.0, CHALK_W),
    ):
        a = math.radians(yaw)
        hx, hy = 0.5 * length * math.cos(a), 0.5 * length * math.sin(a)
        c = (cx, yc + dy, floor + r)
        add_rod(
            bm,
            (c[0] - hx, c[1] - hy, c[2]),
            (c[0] + hx, c[1] + hy, c[2]),
            r,
            segments=12,
            end_ease=0.002,
            mat_idx=mat,
        )
    # Teacher's pointer: tapered rod, brass ferrule, turned knob
    a = math.radians(2.5)
    p0 = (1.12, yc + 0.004, floor + 0.0085)
    p1 = (p0[0] + 0.70 * math.cos(a), p0[1] + 0.70 * math.sin(a), floor + 0.0045)
    add_rod(bm, p0, p1, 0.0085, 0.0038, segments=14, end_ease=0.0015, mat_idx=WOOD)
    tip = (p1[0] + 0.012 * math.cos(a), p1[1] + 0.012 * math.sin(a), p1[2])
    add_rod(bm, (p1[0] - 0.004, p1[1], p1[2]), tip, 0.0042, 0.0036, segments=12, mat_idx=BRASS)
    knob = turned_profile(0.030, 0.0115, 0.0075, beads=(0.3,), bead_r=0.002, samples=12)
    add_lathe_axis(
        bm, knob, origin=(p0[0] + 0.004, p0[1], p0[2]), axis=(-1.0, 0.0, 0.0), segments=14
    )


def build() -> bpy.types.Object:
    bm = bmesh.new()
    _frame(bm)
    floor = _tray(bm)
    _hardware(bm)
    _tray_items(bm, floor)
    return build_mesh_object(
        ASSET_ID,
        bm,
        SLOTS,
        uv_scale=0.8,
        smooth_shading=True,
        add_weighted_normals=True,
        auto_sharp_angle_deg=50.0,
    )


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
