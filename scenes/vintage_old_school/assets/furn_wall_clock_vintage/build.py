"""Standalone asset builder: furn_wall_clock_vintage (0.54 x 0.09 x 0.54 m).

Gate 3 rebuild (docs/DETAIL_BUDGET.md): a turned schoolroom wall clock instead of stacked
cylinders and 28 box segments —

* one turned hardwood case (eased back, beaded side, rounded front lip, bezel seat);
* hinged brass bezel ring with knuckle hinge and latch, convex domed glass lens;
* printed dial disc (decal slot) with raised iron batons, double minute track and 60 ticks,
  two brass-bushed winding arbors;
* tapered spade hour hand, leaf minute hand and counter-weighted red seconds hand on a
  brass collet stack with a domed cap nut.

Material indices are unchanged (lookdev binds 1 = dial decal, 3 = brass, 4 = red).
Origin bottom-centre, dial faces -Y, wall side at +Y.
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
    add_blade,
    add_lathe_axis,
    add_ring,
    add_rod,
    add_rounded_box,
    add_screw_head,
    dome_profile,
    ease_polygon_corners,
    rounded_rect_profile,
)
from blender_lib.geo_primitives import add_pivot_empty, build_mesh_object  # noqa: E402
from scenes.vintage_old_school.assets._geo_utils import run_build_and_save  # noqa: E402

ASSET_ID = "furn_wall_clock_vintage"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"

WOOD, DIAL, IRON, BRASS, RED, GLASS = range(6)
SLOTS = [
    "SLOT_WOOD_DESK",
    "SLOT_WALL_PLASTER",
    "SLOT_METAL_IRON",
    "SLOT_CONCRETE_AGED",
    "SLOT_BRICK_RED",
    "SLOT_GLASS_CLEAR",
]

R = 0.27
CZ = R
Y_BACK = 0.045
AXIS = (0.0, -1.0, 0.0)  # toward the viewer
ORIGIN = (0.0, Y_BACK, CZ)
SEG = 64

DIAL_Z = 0.0535  # dial top, measured from the case back along AXIS
DIAL_R = 0.232


def _at(r: float, ang_deg: float, z: float) -> tuple[float, float, float]:
    """Point on the dial plane: `ang_deg` clockwise from 12 o'clock as seen from the front."""
    a = math.radians(ang_deg)
    return (r * math.sin(a), Y_BACK - z, CZ + r * math.cos(a))


def case_profile() -> list[tuple[float, float]]:
    pts = [
        (0.001, 0.0),
        (0.248, 0.0),
        (0.262, 0.004),
        (0.268, 0.012),
        (0.270, 0.022),
        (0.2665, 0.026),  # bead groove
        (0.270, 0.030),
        (0.270, 0.042),
        (0.266, 0.050),
        (0.258, 0.055),
        (0.248, 0.057),
        (0.244, 0.056),  # bezel seat
        (0.242, 0.050),
        (0.001, 0.050),
    ]
    return ease_polygon_corners(pts, 0.0015)


def lens_profile() -> list[tuple[float, float]]:
    """Convex lens from the bezel lip to the clock front (y = -0.045)."""
    r0, z0, rise, th = 0.236, 0.0635, 0.0265, 0.0015

    def dome(u: float) -> float:  # 0 at the axis, 1 at the rim
        return rise * (1.0 - u * u)

    n = 12
    inner = [(max(0.001, r0 * k / n), z0 - th + dome(k / n)) for k in range(n + 1)]
    outer = [(max(0.001, (r0 + 0.0008) * k / n), z0 + dome(k / n)) for k in range(n, -1, -1)]
    return inner + [(r0 + 0.0008, z0 - th)] + outer


def _case_and_glass(bm) -> None:
    add_lathe_axis(bm, case_profile(), origin=ORIGIN, axis=AXIS, segments=SEG, mat_idx=WOOD)
    # Hinged brass bezel: half-round ring seated on the case lip.
    bezel = rounded_rect_profile(0.016, 0.014, 0.0055, segments=4, center=(0.242, 0.0625))
    add_ring(bm, bezel, origin=ORIGIN, axis=AXIS, segments=SEG, mat_idx=BRASS)
    add_lathe_axis(bm, lens_profile(), origin=ORIGIN, axis=AXIS, segments=SEG, mat_idx=GLASS)
    # Knuckle hinge (9 o'clock) and latch (3 o'clock) on the bezel rim.
    hx = -0.252
    add_rod(
        bm,
        (hx, Y_BACK - 0.050, CZ - 0.022),
        (hx, Y_BACK - 0.050, CZ + 0.022),
        0.0045,
        segments=12,
        end_ease=0.0015,
        mat_idx=BRASS,
    )
    add_rounded_box(
        bm,
        (hx + 0.006, Y_BACK - 0.050, CZ),
        ((1, 0, 0), (0, 0, 1), (0, 1, 0)),
        (0.012, 0.040, 0.0025),
        radius=0.0009,
        mat_idx=BRASS,
    )
    add_lathe_axis(
        bm,
        dome_profile(0.007, 0.006, samples=5),
        origin=(0.252, Y_BACK - 0.056, CZ),
        axis=(1.0, 0.0, 0.0),
        segments=12,
        mat_idx=BRASS,
    )


def _dial(bm) -> None:
    add_lathe_axis(
        bm,
        [
            (0.001, 0.0505),
            (DIAL_R - 0.001, 0.0505),
            (DIAL_R, 0.0515),
            (DIAL_R, DIAL_Z - 0.0006),
            (DIAL_R - 0.0008, DIAL_Z),
            (0.001, DIAL_Z),
        ],
        origin=ORIGIN,
        axis=AXIS,
        segments=SEG,
        mat_idx=DIAL,
    )
    zt = DIAL_Z + 0.0006
    for rc in (0.2155, 0.2235):  # double minute track
        sec = rounded_rect_profile(0.0016, 0.0012, 0.0005, segments=1, center=(rc, zt))
        add_ring(bm, sec, origin=ORIGIN, axis=AXIS, segments=SEG, mat_idx=IRON)
    for i in range(60):
        if i % 5 == 0:
            continue
        ang = 6.0 * i
        add_blade(
            bm,
            _at(0.2165, ang, zt),
            _at(0.2225, ang, zt),
            [0.0012, 0.0014, 0.0012],
            0.0008,
            AXIS,
            mat_idx=IRON,
        )
    for i in range(12):  # raised hour batons, double at 12
        ang = 30.0 * i
        cardinal = i % 3 == 0
        w = 0.010 if cardinal else 0.0065
        r0 = 0.168 if cardinal else 0.180
        offs = (-0.0085, 0.0085) if i == 0 else (0.0,)
        for o in offs:
            a = ang + math.degrees(o / 0.19)
            add_blade(
                bm,
                _at(r0, a, zt + 0.0006),
                _at(0.212, a, zt + 0.0006),
                [w * 0.8, w, w, w * 0.8],
                0.0022,
                AXIS,
                radius=0.0008,
                mat_idx=IRON,
            )
    for ang in (120.0, 240.0):  # winding arbors with brass bushings
        c = _at(0.115, ang, 0.0)
        o = (c[0], Y_BACK, c[2])
        sec = rounded_rect_profile(
            0.0035, 0.003, 0.0012, segments=2, center=(0.0075, DIAL_Z + 0.001)
        )
        add_ring(bm, sec, origin=o, axis=AXIS, segments=20, mat_idx=BRASS)
        add_lathe_axis(
            bm,
            [
                (0.001, DIAL_Z - 0.002),
                (0.0032, DIAL_Z - 0.002),
                (0.0032, DIAL_Z + 0.004),
                (0.0024, DIAL_Z + 0.005),
                (0.001, DIAL_Z + 0.005),
            ],
            origin=o,
            axis=AXIS,
            segments=4,
            mat_idx=IRON,
        )  # square winding key


def _hand(bm, ang, z, back, front, widths, thickness, mat) -> None:
    add_blade(
        bm,
        _at(-back, ang, z),
        _at(front, ang, z),
        widths,
        thickness,
        AXIS,
        radius=0.0006,
        segments=2,
        mat_idx=mat,
    )


def _hands(bm) -> None:
    # 10:09:36 — the shop-window pose.
    hour, minute, second = 304.8, 57.6, 216.0
    _hand(
        bm,
        hour,
        DIAL_Z + 0.0045,
        0.028,
        0.132,
        [0.006, 0.011, 0.007, 0.005, 0.005, 0.014, 0.020, 0.013, 0.006, 0.0015],
        0.0016,
        IRON,
    )
    _hand(
        bm,
        minute,
        DIAL_Z + 0.0075,
        0.034,
        0.198,
        [0.005, 0.009, 0.006, 0.0045, 0.0045, 0.0045, 0.010, 0.013, 0.008, 0.0015],
        0.0016,
        IRON,
    )
    _hand(
        bm,
        second,
        DIAL_Z + 0.0105,
        0.052,
        0.212,
        [0.004, 0.011, 0.011, 0.004, 0.0022, 0.0020, 0.0018, 0.0016, 0.0012, 0.0008],
        0.0010,
        RED,
    )
    # Collet stack and domed cap nut.
    add_lathe_axis(
        bm,
        [
            (0.001, DIAL_Z - 0.001),
            (0.0065, DIAL_Z - 0.001),
            (0.0065, DIAL_Z + 0.002),
            (0.0042, DIAL_Z + 0.003),
            (0.0036, DIAL_Z + 0.012),
            (0.001, DIAL_Z + 0.012),
        ],
        origin=ORIGIN,
        axis=AXIS,
        segments=16,
        mat_idx=BRASS,
    )
    add_screw_head(
        bm,
        (0.0, Y_BACK - DIAL_Z - 0.0115, CZ),
        AXIS,
        0.0058,
        height=0.0045,
        segments=16,
        mat_idx=BRASS,
    )


def build() -> bpy.types.Object:
    bm = bmesh.new()
    _case_and_glass(bm)
    _dial(bm)
    _hands(bm)
    obj = build_mesh_object(
        ASSET_ID,
        bm,
        SLOTS,
        uv_scale=2.0,
        smooth_shading=True,
        add_weighted_normals=True,
        auto_sharp_angle_deg=50.0,
    )
    # Manifest rig_pivots (rotation axis Y through the dial centre).
    add_pivot_empty("PIVOT_CLOCK_HOUR", (0.0, -0.040, CZ), parent=obj)
    add_pivot_empty("PIVOT_CLOCK_MINUTE", (0.0, -0.045, CZ), parent=obj)
    return obj


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
