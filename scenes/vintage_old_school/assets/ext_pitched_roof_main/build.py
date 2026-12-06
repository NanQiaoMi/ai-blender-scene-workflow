"""Standalone asset builder: ext_pitched_roof_main (11.50 x 21.10 x 3.16 m).

The hipped clay-tile roof of the long block in refs/04 (Cam_04), replacing the old gable roof:

* four planes at ~26 deg over an eaves footprint of 11.18 x 20.78 m (0.55 m overhang all round),
  ridge 9.60 m long at +2.73 m;
* tiles laid as 0.30 m courses: each course is a barrel-corrugated strip (0.24 m tile pitch)
  whose butt stands 25 mm proud of the course below, cut to the hip lines; a few millimetres of
  sag per course so the rows never read as one ruled surface;
* a solid deck under the tiles, a painted fascia, a closed soffit carried on tapered stone
  consoles every 0.60 m, and a half-round iron gutter with a beaded lip right round the eaves.

Origin: bottom-centre (underside of the soffit consoles); the eaves line is at local z = 0.38.
The ridge and hip caps (``ext_roof_ridge_and_eaves``) are built in the same plan frame with their
origin on the eaves line, i.e. placed 0.38 m higher.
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

from blender_lib.craft_kit import add_loft, add_sweep  # noqa: E402
from blender_lib.geo_primitives import build_mesh_object  # noqa: E402
from scenes.vintage_old_school.assets._geo_utils import run_build_and_save  # noqa: E402

ASSET_ID = "ext_pitched_roof_main"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"

TILE, TRIM, IRON = 0, 1, 2  # SLOT_ROOF_TILE, SLOT_STUCCO_EXTERIOR, SLOT_METAL_IRON
HX, HY = 5.59, 10.39  # half eaves footprint
RISE = 2.73
PITCH = math.atan2(RISE, HX)
OVERHANG = 0.55
FASCIA_H = 0.22
COURSE = 0.30
TILE_P, TILE_A, TILE_T, BUTT = 0.24, 0.035, 0.015, 0.025
STEP = TILE_P / 6.0
CONSOLE_H = 0.16
Z_BASE = FASCIA_H + CONSOLE_H  # eaves line sits this high so the console soffits rest on z = 0


def _planes():
    """(eave midpoint, along-eave unit, inward horizontal unit, half eave length)."""
    return [
        ((-HX, 0.0), (0.0, -1.0), (1.0, 0.0), HY),  # west
        ((HX, 0.0), (0.0, 1.0), (-1.0, 0.0), HY),  # east
        ((0.0, -HY), (1.0, 0.0), (0.0, 1.0), HX),  # south hip end
        ((0.0, HY), (-1.0, 0.0), (0.0, -1.0), HX),  # north hip end
    ]


def _point(plane, u: float, d: float, w: float):
    (ex, ey), (ax, ay), (nx, ny), _ = plane
    sp, cp = math.sin(PITCH), math.cos(PITCH)
    # Outward plane normal: away from the inward direction, tilted up.
    return (
        ex + ax * u + nx * d - nx * sp * w,
        ey + ay * u + ny * d - ny * sp * w,
        d * math.tan(PITCH) + cp * w,
    )


def _wave(u: float, k: int) -> float:
    return TILE_A * abs(math.sin(math.pi * u / TILE_P)) + 0.004 * math.sin(0.7 * u + 1.3 * k)


def _course_ring(plane, d: float, hw_grid: float, hw_clip: float, base: float, k: int):
    n = max(2, math.ceil(2 * hw_grid / STEP))
    us = [-hw_grid + 2 * hw_grid * i / n for i in range(n + 1)]
    # Clip to this ring's hip width; spread the clipped points 1 mm so no face is degenerate.
    over_r = [i for i, u in enumerate(us) if u > hw_clip]
    over_l = [i for i, u in enumerate(us) if u < -hw_clip]
    for j, i in enumerate(over_r):
        us[i] = hw_clip - 0.001 * (len(over_r) - 1 - j)
    for j, i in enumerate(over_l):
        us[i] = -hw_clip + 0.001 * j
    front = [_point(plane, u, d, base + TILE_T + _wave(u, k)) for u in us]
    back = [_point(plane, u, d, base + 0.002 * math.sin(0.7 * u + 1.3 * k)) for u in us]
    return front + back[::-1]


def _tiles(bm) -> None:
    cp = math.cos(PITCH)
    slope = HX / cp
    for plane in _planes():
        half = plane[3]
        n = math.ceil((slope + 0.06) / COURSE)
        c = (slope + 0.06) / n
        for k in range(n):
            s0 = -0.06 + k * c  # first course oversails the gutter by 6 cm
            s1 = min(slope, s0 + c + 0.05)  # overlap under the next course
            d0, d1 = s0 * cp, s1 * cp
            hw0 = half - d0  # widens past the corner for the oversailing first course
            hw1 = max(0.02, half - d1)
            r0 = _course_ring(plane, d0, hw0, hw0, BUTT, k)
            r1 = _course_ring(plane, d1, hw0, hw1, 0.0, k)
            add_loft(bm, [r0, r1], mat_idx=TILE)


def _deck(bm) -> None:
    """Solid hip block under the tiles with a fascia skirt down to the soffit."""
    rd = HY - HX
    z_s = -FASCIA_H
    corners = [(-HX, -HY), (HX, -HY), (HX, HY), (-HX, HY)]
    bot = [bm.verts.new((x, y, z_s)) for x, y in corners]
    eave = [bm.verts.new((x, y, -0.004)) for x, y in corners]
    r_s = bm.verts.new((0.0, -rd, RISE - 0.004))
    r_n = bm.verts.new((0.0, rd, RISE - 0.004))

    def face(vs, mat):
        bm.faces.new(vs).material_index = mat

    face(bot[::-1], TRIM)  # soffit
    for i in range(4):
        j = (i + 1) % 4
        face([bot[i], bot[j], eave[j], eave[i]], TRIM)  # fascia
    face([eave[0], eave[1], r_s], TILE)  # south
    face([eave[1], eave[2], r_n, r_s], TILE)  # east
    face([eave[2], eave[3], r_n], TILE)  # north
    face([eave[3], eave[0], r_s, r_n], TILE)  # west


def _consoles(bm) -> None:
    """Tapered stone consoles under the soffit, from the wall face out toward the fascia."""
    out = OVERHANG - 0.10
    for (ex, ey), (ax, ay), (nx, ny), half in _planes():
        span = 2 * (half - OVERHANG - 0.30)
        n = round(span / 0.60)
        for i in range(n + 1):
            u = -span * 0.5 + i * span / n
            rings = []
            for t, h, w in ((0.0, CONSOLE_H, 0.09), (out, 0.07, 0.07)):
                cx = ex + ax * u + nx * (OVERHANG - t)
                cy = ey + ay * u + ny * (OVERHANG - t)
                z1 = -FASCIA_H
                rings.append(
                    [
                        (cx - ax * w * 0.5, cy - ay * w * 0.5, z1),
                        (cx + ax * w * 0.5, cy + ay * w * 0.5, z1),
                        (cx + ax * w * 0.5, cy + ay * w * 0.5, z1 - h),
                        (cx - ax * w * 0.5, cy - ay * w * 0.5, z1 - h),
                    ]
                )
            add_loft(bm, rings, mat_idx=TRIM)


def _gutter(bm) -> None:
    r_o, r_i = 0.075, 0.068
    outer = [(r_o + r_o * math.cos(a), r_o * math.sin(a)) for a in _arc(math.pi, 2 * math.pi)]
    inner = [(r_o + r_i * math.cos(a), r_i * math.sin(a)) for a in _arc(2 * math.pi, math.pi)]
    bead = [
        (2 * r_o + 0.012 * math.cos(a), 0.012 * math.sin(a))
        for a in _arc(-math.pi * 0.5, math.pi * 0.5)
    ]
    profile = outer[:-1] + bead + inner[1:]
    path = [(-HX, -HY, -0.03), (HX, -HY, -0.03), (HX, HY, -0.03), (-HX, HY, -0.03)]
    add_sweep(bm, profile, path, up=(0.0, 0.0, 1.0), closed_path=True, cap=False, mat_idx=IRON)


def _arc(a0: float, a1: float, n: int = 9):
    return [a0 + (a1 - a0) * i / (n - 1) for i in range(n)]


def build() -> bpy.types.Object:
    bm = bmesh.new()
    _deck(bm)
    _tiles(bm)
    _consoles(bm)
    _gutter(bm)
    bmesh.ops.translate(bm, verts=list(bm.verts), vec=(0.0, 0.0, Z_BASE))
    return build_mesh_object(
        ASSET_ID,
        bm,
        ["SLOT_ROOF_TILE", "SLOT_STUCCO_EXTERIOR", "SLOT_METAL_IRON"],
        uv_scale=1.0,
        smooth_shading=True,
        add_weighted_normals=True,
        auto_sharp_angle_deg=50.0,
    )


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
