"""Standalone asset builder: prop_canvas_schoolbag (0.14 x 0.28 x 0.36 m).

Gate 3 rebuild (docs/DETAIL_BUDGET.md): 1980s army-green canvas satchel (军绿帆布书包)
instead of stacked boxes and a chain of box links —

* padded body "turned" round a rounded-rectangle plan so the canvas bulges between the
  welts, with piped seams round the base and the top gusset;
* one-piece front flap draped over the top and down the +X face, with real thickness and
  eased corners, and a piped hem;
* two vertical closing straps running over the flap onto the body, each through a
  rolled-wire buckle with a prong and a keeper loop;
* arched shoulder strap fixed to D-rings on the side gussets.

Single slot as before (SLOT_FABRIC_CURTAIN; lookdev tints it olive). Origin bottom-centre,
flap face toward +X (scene layout unchanged).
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
    add_rod,
    add_rr_lathe,
    add_screw_head,
    add_sweep,
    rounded_rect_profile,
)
from blender_lib.geo_primitives import build_mesh_object  # noqa: E402
from scenes.vintage_old_school.assets._geo_utils import run_build_and_save  # noqa: E402

ASSET_ID = "prop_canvas_schoolbag"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"
SLOTS = ["SLOT_FABRIC_CURTAIN"]

HALF_X, HALF_Y, CORNER = 0.058, 0.135, 0.035
X_AXIS = (1.0, 0.0, 0.0)
Y_AXIS = (0.0, 1.0, 0.0)
UP = (0.0, 0.0, 1.0)
BODY = [
    (0.030, 0.0),
    (0.012, 0.002),
    (0.004, 0.010),
    (0.0, 0.030),
    (-0.006, 0.090),
    (-0.008, 0.150),
    (-0.005, 0.210),
    (0.002, 0.245),
    (0.012, 0.258),
    (0.040, 0.262),
]


def body_front_x(z: float) -> float:
    """+X face of the padded body at height `z` (interpolated from BODY)."""
    for (i0, z0), (i1, z1) in zip(BODY, BODY[1:], strict=False):
        if z0 <= z <= z1 and z1 > z0:
            u = (z - z0) / (z1 - z0)
            return HALF_X - (i0 + (i1 - i0) * u)
    return HALF_X


def _circle(center: tuple[float, float], r: float, n: int = 8) -> list[tuple[float, float]]:
    return [
        (
            center[0] + r * math.cos(2 * math.pi * k / n),
            center[1] + r * math.sin(2 * math.pi * k / n),
        )
        for k in range(n)
    ]


def _body(bm) -> None:
    rows = [BODY[0]]
    for (i0, z0), (i1, z1) in zip(BODY, BODY[1:], strict=False):  # soft bulge: subdivide
        n = max(1, round((z1 - z0) / 0.012))
        rows += [(i0 + (i1 - i0) * k / n, z0 + (z1 - z0) * k / n) for k in range(1, n + 1)]
    add_rr_lathe(bm, rows, HALF_X, HALF_Y, CORNER, corner_segments=8)
    for inset, z in ((0.0015, 0.012), (0.0010, 0.246)):  # piped seams
        add_rr_lathe(
            bm, _circle((inset, z), 0.0032), HALF_X, HALF_Y, CORNER, corner_segments=8, closed=True
        )


def flap_outer() -> list[tuple[float, float]]:
    """(x, z) of the flap's outer skin: back of the top gusset -> over -> down the front."""
    pts = []
    for k in range(9):  # over the top
        a = math.pi / 2 * k / 8
        pts.append((-0.024 + 0.090 * math.sin(a), 0.250 + 0.019 * math.cos(a) - 0.010 * k / 8))
    for k in range(1, 9):  # down the front, following the padded body
        z = 0.240 - (0.240 - 0.100) * k / 8
        pts.append((body_front_x(z) + 0.0055, z))
    return pts


def flap_section(t: float = 0.004) -> list[tuple[float, float]]:
    outer = flap_outer()
    inner = []
    for i, (x, z) in enumerate(outer):
        a, b = outer[max(0, i - 1)], outer[min(len(outer) - 1, i + 1)]
        dx, dz = b[0] - a[0], b[1] - a[1]
        ln = math.hypot(dx, dz)
        inner.append((x + t * dz / ln, z - t * dx / ln))  # toward the body
    return outer + inner[::-1]


def _flap(bm) -> None:
    hy = HALF_Y + 0.004
    path = [(0.0, -hy + 2 * hy * k / 12, 0.0) for k in range(13)]
    # Path along +Y with up = Z: section s -> +X, t -> +Z.
    add_sweep(bm, flap_section(), path, up=UP, end_ease=0.006)
    hem_x = flap_outer()[-1][0] - 0.002
    add_rod(
        bm,
        (hem_x, -hy + 0.008, 0.101),
        (hem_x, hy - 0.008, 0.101),
        0.0034,
        segments=10,
        end_ease=0.003,
    )


def _strap_and_buckle(bm, y: float) -> None:
    path = [(x + 0.0035, y, z) for x, z in flap_outer()[10:]]
    for z in (0.085, 0.070, 0.056):
        path.append((body_front_x(z) + 0.0030, y, z))
    add_sweep(
        bm, rounded_rect_profile(0.026, 0.0032, 0.0014, segments=2), path, up=X_AXIS, end_ease=0.003
    )
    # Rolled-wire buckle frame on the body below the flap hem.
    bz, bx = 0.074, body_front_x(0.074) + 0.0075
    ring = []
    hw, hh, r = 0.019, 0.013, 0.004
    for sy, sz, a0 in ((1, 1, 0.0), (-1, 1, 90.0), (-1, -1, 180.0), (1, -1, 270.0)):
        for k in range(4):
            a = math.radians(a0 + 90.0 * k / 4)
            ring.append(
                (bx, y + sy * (hw - r) + r * math.cos(a), bz + sz * (hh - r) + r * math.sin(a))
            )
    add_sweep(
        bm,
        rounded_rect_profile(0.0032, 0.0032, 0.0015, segments=2),
        ring,
        up=X_AXIS,
        closed_path=True,
    )
    add_rod(bm, (bx, y - hw + 0.002, bz), (bx, y + hw - 0.002, bz), 0.0017, segments=8)  # bar
    add_rod(
        bm,
        (bx + 0.001, y, bz),
        (bx + 0.0025, y, bz + hh - 0.002),
        0.0012,
        segments=8,
        end_ease=0.0005,
    )  # prong
    # Keeper loop just under the buckle.
    kz, kx = 0.050, body_front_x(0.050) + 0.0045
    keeper = []
    for k in range(12):
        a = 2 * math.pi * k / 12
        keeper.append((kx + 0.0030 * math.cos(a) - 0.0015, y + 0.0165 * math.sin(a), kz))
    add_sweep(
        bm, rounded_rect_profile(0.0016, 0.008, 0.0007, segments=1), keeper, up=UP, closed_path=True
    )


def _shoulder_strap(bm) -> None:
    path = []
    for k in range(25):
        a = math.radians(-82.0 + 164.0 * k / 24)
        path.append((-0.008, (HALF_Y + 0.010) * math.sin(a), 0.205 + 0.152 * math.cos(a)))
    add_sweep(
        bm, rounded_rect_profile(0.0042, 0.034, 0.0019, segments=2), path, up=X_AXIS, end_ease=0.003
    )
    for sy in (-1.0, 1.0):  # D-rings on the side gussets, tab stitched with two rivets
        y = sy * (HALF_Y + 0.006)
        d = []
        for k in range(14):
            a = 2 * math.pi * k / 14
            d.append((-0.008 + 0.017 * math.cos(a), y, 0.196 + 0.011 * math.sin(a)))
        add_sweep(
            bm,
            rounded_rect_profile(0.0034, 0.0034, 0.0016, segments=2),
            d,
            up=Y_AXIS,
            closed_path=True,
        )
        tab = [(-0.008, sy * (HALF_Y + 0.002), z) for z in (0.150, 0.165, 0.180, 0.192)]
        add_sweep(
            bm,
            rounded_rect_profile(0.0030, 0.028, 0.0013, segments=2),
            tab,
            up=X_AXIS,
            end_ease=0.002,
        )
        for z in (0.160, 0.176):
            add_screw_head(
                bm, (-0.008, sy * (HALF_Y + 0.0035), z), (0.0, sy, 0.0), 0.0032, segments=10
            )


def build() -> bpy.types.Object:
    bm = bmesh.new()
    _body(bm)
    _flap(bm)
    for y in (-0.078, 0.078):
        _strap_and_buckle(bm, y)
    _shoulder_strap(bm)
    return build_mesh_object(
        ASSET_ID,
        bm,
        SLOTS,
        uv_scale=2.5,
        smooth_shading=True,
        add_weighted_normals=True,
        auto_sharp_angle_deg=50.0,
    )


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
