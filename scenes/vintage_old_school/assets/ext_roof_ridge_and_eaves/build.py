"""Standalone asset builder: ext_roof_ridge_and_eaves (11.42 x 21.02 x 3.25 m).

Ridge and hip capping for the hipped roof (``ext_pitched_roof_main``) in refs/04 (Cam_04):

* a lime-mortar bed swept along the 9.60 m ridge and the four hips;
* half-round clay cap tiles laid on it one by one (0.33 m each, every tile tapering slightly
  toward its head so each one overlaps the next and the line reads as tiles, not a pipe);
* a turned clay finial where the hips meet the ridge, and a hip-end stop at each eaves corner.

Plan frame identical to the roof; origin bottom-centre on the eaves line (the underside of the
hip-end stops), i.e. 0.38 m above the roof asset's origin.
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
    add_rounded_box,
    add_sweep,
    ease_polygon_corners,
)
from blender_lib.geo_primitives import build_mesh_object  # noqa: E402
from scenes.vintage_old_school.assets._geo_utils import run_build_and_save  # noqa: E402

ASSET_ID = "ext_roof_ridge_and_eaves"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"

TILE, MORTAR = 0, 1  # SLOT_ROOF_TILE, SLOT_STUCCO_EXTERIOR
HX, HY, RISE = 5.59, 10.39, 2.73  # must match ext_pitched_roof_main
RD = HY - HX  # ridge half length
PITCH = math.atan2(RISE, HX)
BED_OFF = 0.05  # bed sits into the tile corrugations
CAP_R, CAP_LEN = 0.10, 0.33


def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _add(a, b, k=1.0):
    return (a[0] + b[0] * k, a[1] + b[1] * k, a[2] + b[2] * k)


def _norm(a):
    n = math.sqrt(a[0] ** 2 + a[1] ** 2 + a[2] ** 2)
    return (a[0] / n, a[1] / n, a[2] / n)


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _lines():
    """(start, end, up) for the ridge and the four hips, already lifted onto the tiles."""
    sp, cp = math.sin(PITCH), math.cos(PITCH)
    out = [((0.0, -RD, RISE + BED_OFF), (0.0, RD, RISE + BED_OFF), (0.0, 0.0, 1.0))]
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            up = _norm((sx * sp, sy * sp, 2.0 * cp))
            apex = _add((0.0, sy * RD, RISE), up, BED_OFF)
            foot = _add((sx * HX, sy * HY, 0.0), up, BED_OFF)
            out.append((apex, foot, up))
    return out


def _cap_section(scale: float):
    pts = [(CAP_R * math.cos(a), 0.03 + CAP_R * math.sin(a)) for a in _arc(0.0, math.pi, 11)]
    pts.append((-CAP_R, 0.0))
    pts.append((CAP_R, 0.0))
    return [(s * scale, t * scale) for s, t in pts]


def _arc(a0, a1, n):
    return [a0 + (a1 - a0) * i / (n - 1) for i in range(n)]


def _ring(p, tan, up, section):
    side = _norm(_cross(tan, up))
    up2 = _cross(side, tan)
    return [_add(_add(p, side, s), up2, t) for s, t in section]


def _cap_tiles(bm, a, b, up) -> None:
    d = _sub(b, a)
    length = math.sqrt(d[0] ** 2 + d[1] ** 2 + d[2] ** 2)
    tan = _norm(d)
    n = max(1, round(length / CAP_LEN))
    step = length / n
    for i in range(n):
        p0 = _add(a, tan, i * step - 0.02)
        p1 = _add(a, tan, (i + 1) * step + 0.02)
        head, tail = _cap_section(0.90), _cap_section(1.0)
        rings = [
            _ring(_add(p0, tan, -0.006), tan, up, [(s * 0.94, t * 0.94) for s, t in head]),
            _ring(p0, tan, up, head),
            _ring(p1, tan, up, tail),
            _ring(_add(p1, tan, 0.012), tan, up, [(s * 0.96, t * 0.96) for s, t in tail]),
        ]
        add_loft(bm, rings, mat_idx=TILE)


def build() -> bpy.types.Object:
    bm = bmesh.new()
    bed = ease_polygon_corners([(-0.17, 0.0), (0.17, 0.0), (0.12, 0.045), (-0.12, 0.045)], 0.008)
    for a, b, up in _lines():
        add_sweep(bm, bed, [a, b], up=up, end_ease=0.01, mat_idx=MORTAR)
        _cap_tiles(bm, a, b, up)
    # Turned finials where the hips meet the ridge.
    finial = [
        (0.16, 0.0),
        (0.16, 0.06),
        (0.11, 0.10),
        (0.13, 0.16),
        (0.09, 0.24),
        (0.05, 0.30),
        (0.075, 0.35),
        (0.05, 0.40),
        (0.004, 0.42),
    ]
    for sy in (-1.0, 1.0):
        add_lathe_axis(bm, finial, origin=(0.0, sy * RD, RISE + 0.10), segments=20, mat_idx=TILE)
    # Hip-end stops at the eaves corners, seated on the eaves line (z = 0 = asset bottom).
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            yaw = math.atan2(sy, sx)
            ax = (
                (math.cos(yaw), math.sin(yaw), 0.0),
                (-math.sin(yaw), math.cos(yaw), 0.0),
                (0.0, 0.0, 1.0),
            )
            add_rounded_box(
                bm,
                (sx * (HX - 0.05), sy * (HY - 0.05), 0.09),
                ax,
                (0.26, 0.22, 0.18),
                radius=0.04,
                segments=3,
                mat_idx=TILE,
            )
    return build_mesh_object(
        ASSET_ID,
        bm,
        ["SLOT_ROOF_TILE", "SLOT_STUCCO_EXTERIOR"],
        uv_scale=1.0,
        smooth_shading=True,
        add_weighted_normals=True,
        auto_sharp_angle_deg=50.0,
    )


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
