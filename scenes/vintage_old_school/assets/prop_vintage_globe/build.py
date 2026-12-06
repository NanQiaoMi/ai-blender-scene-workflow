"""Standalone asset builder: prop_vintage_globe (0.36 x 0.36 x 0.48 m).

Gate 3 rebuild (docs/DETAIL_BUDGET.md): a classroom desk globe —

* stand (``prop_vintage_globe``): turned hardwood foot on three bun feet, brass collar and
  knuckle, graduated half-meridian with engraved 10 deg ticks, through-spindle tilted 23.5 deg
  with pole nuts, hour circle with pointer and a turned top finial;
* sphere (``prop_vintage_globe_Sphere``, child of ``PIVOT_GLOBE_SPIN``): a 48 x 40 lathe
  sphere plus the brass equator seam only, so the spherical map projection (Generated
  coords) still spans exactly the ball.

Slots unchanged: 0 = SLOT_WOOD_DESK (sphere: lookdev map), 1 = SLOT_METAL_IRON (brass).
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
    add_sweep,
    dome_profile,
    ease_polygon_corners,
    rounded_rect_profile,
    turned_profile,
)
from blender_lib.geo_primitives import add_pivot_empty, build_mesh_object  # noqa: E402
from scenes.vintage_old_school.assets._geo_utils import run_build_and_save  # noqa: E402

ASSET_ID = "prop_vintage_globe"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"

WOOD, BRASS = 0, 1
SLOTS = ["SLOT_WOOD_DESK", "SLOT_METAL_IRON"]
UP = (0.0, 0.0, 1.0)
CZ = 0.285  # PIVOT_GLOBE_SPIN
BALL_R = 0.155
ARC_R = 0.172
TILT = math.radians(23.5)
AXIS = (math.sin(TILT), 0.0, math.cos(TILT))


def _on_axis(d: float) -> tuple[float, float, float]:
    return (AXIS[0] * d, 0.0, CZ + AXIS[2] * d)


def _arc(deg: float, r: float = ARC_R, y: float = 0.0) -> tuple[float, float, float]:
    a = math.radians(deg)
    return (r * math.sin(a), y, CZ + r * math.cos(a))


def _base(bm) -> None:
    foot = [
        (0.001, 0.010),
        (0.090, 0.010),
        (0.096, 0.013),
        (0.098, 0.020),
        (0.096, 0.026),
        (0.091, 0.029),
        (0.088, 0.034),
    ]
    for k in range(1, 9):  # ogee rising to the neck
        u = k / 8
        foot.append((0.088 - 0.050 * (0.5 - 0.5 * math.cos(math.pi * u)), 0.034 + 0.026 * u))
    foot += [
        (0.034, 0.064),
        (0.024, 0.072),
        (0.021, 0.084),
        (0.026, 0.090),
        (0.024, 0.096),
        (0.001, 0.096),
    ]
    add_lathe_axis(
        bm, ease_polygon_corners(foot, 0.0012), origin=(0, 0, 0), axis=UP, segments=48, mat_idx=WOOD
    )
    for k in range(3):  # bun feet
        a = 2 * math.pi * k / 3 + math.pi / 6
        add_lathe_axis(
            bm,
            dome_profile(0.013, 0.0105, samples=5),
            origin=(0.072 * math.cos(a), 0.072 * math.sin(a), 0.0105),
            axis=(0, 0, -1),
            segments=16,
            mat_idx=WOOD,
        )
    collar = turned_profile(0.014, 0.024, 0.019, beads=(0.5,), bead_r=0.002, samples=12)
    add_lathe_axis(bm, collar, origin=(0, 0, 0.094), axis=UP, segments=28, mat_idx=BRASS)
    knuckle = turned_profile(0.016, 0.013, 0.008, beads=(0.4,), bead_r=0.002, samples=12)
    add_lathe_axis(bm, knuckle, origin=(0, 0, 0.106), axis=UP, segments=20, mat_idx=BRASS)


def _meridian(bm) -> None:
    path = [_arc(23.5 + (-188.0 - 23.5) * k / 60) for k in range(61)]
    sec = rounded_rect_profile(0.011, 0.017, 0.0022, segments=3)
    add_sweep(bm, sec, path, up=(0.0, 1.0, 0.0), end_ease=0.002, mat_idx=BRASS)
    for k in range(1, 20):  # engraved-look raised ticks on the front face
        deg = 23.5 - 10.0 * k
        if deg < -185.0:
            break
        long_tick = k % 3 == 0
        add_blade(
            bm,
            _arc(deg, ARC_R - 0.004, -0.0090),
            _arc(deg, ARC_R + (0.004 if long_tick else 0.0), -0.0090),
            [0.0012, 0.0014, 0.0012],
            0.0008,
            (0.0, -1.0, 0.0),
            mat_idx=BRASS,
        )


def _spindle(bm) -> None:
    add_rod(bm, _on_axis(-0.182), _on_axis(0.182), 0.0038, segments=12, mat_idx=BRASS)
    for sgn in (1.0, -1.0):  # pole nuts seated on the meridian
        ax = (AXIS[0] * sgn, 0.0, AXIS[2] * sgn)
        add_lathe_axis(
            bm,
            [
                (0.001, 0.0),
                (0.0095, 0.0),
                (0.0105, 0.002),
                (0.0105, 0.006),
                (0.008, 0.0085),
                (0.001, 0.0085),
            ],
            origin=_on_axis(sgn * (ARC_R + 0.0045)),
            axis=ax,
            segments=6,
            mat_idx=BRASS,
        )  # hex nut
    fin = turned_profile(0.020, 0.0075, 0.0035, beads=(0.35,), bead_r=0.0018, samples=14)
    add_lathe_axis(bm, fin, origin=_on_axis(ARC_R + 0.012), axis=AXIS, segments=16, mat_idx=BRASS)
    # Hour circle round the north pole, pointer clipped to the meridian.
    add_ring(
        bm,
        rounded_rect_profile(0.0035, 0.0065, 0.0015, segments=2, center=(0.034, 0.0)),
        origin=_on_axis(0.160),
        axis=AXIS,
        segments=40,
        mat_idx=BRASS,
    )
    add_blade(
        bm,
        _on_axis(0.166),
        (AXIS[0] * 0.166 + 0.030 * AXIS[2], 0.0, CZ + AXIS[2] * 0.166 - 0.030 * AXIS[0]),
        [0.004, 0.003, 0.0015, 0.0006],
        0.0012,
        AXIS,
        mat_idx=BRASS,
    )


def _sphere(bm) -> None:
    prof = []
    for k in range(41):
        a = math.pi * k / 40
        prof.append((max(0.0008, BALL_R * math.sin(a)), -BALL_R * math.cos(a)))
    add_lathe_axis(bm, prof, origin=(0, 0, 0), axis=UP, segments=48, mat_idx=WOOD)
    add_ring(
        bm,
        rounded_rect_profile(0.0035, 0.004, 0.0016, segments=2, center=(BALL_R + 0.0008, 0.0)),
        origin=(0, 0, 0),
        axis=UP,
        segments=48,
        mat_idx=BRASS,
    )


def build() -> bpy.types.Object:
    bm_stand = bmesh.new()
    _base(bm_stand)
    _meridian(bm_stand)
    _spindle(bm_stand)
    stand_obj = build_mesh_object(
        ASSET_ID,
        bm_stand,
        SLOTS,
        uv_scale=2.5,
        smooth_shading=True,
        add_weighted_normals=True,
        auto_sharp_angle_deg=50.0,
    )
    pivot = add_pivot_empty(
        "PIVOT_GLOBE_SPIN", (0.0, 0.0, CZ), parent=stand_obj, axis_display_size=0.08
    )
    bm_sphere = bmesh.new()
    _sphere(bm_sphere)
    sphere_obj = build_mesh_object(
        f"{ASSET_ID}_Sphere",
        bm_sphere,
        SLOTS,
        uv_scale=1.0,
        smooth_shading=True,
        add_weighted_normals=False,
        auto_sharp_angle_deg=60.0,
    )
    sphere_obj.rotation_euler = (0.0, TILT, 0.0)
    sphere_obj.parent = pivot
    return stand_obj


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
