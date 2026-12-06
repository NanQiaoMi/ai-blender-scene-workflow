"""Standalone asset builder: ext_brick_foundation_plinth (10.48 x 20.08 x 1.00 m).

Block-stone plinth (water table) round the whole long block after the Cam_04 remass (refs/04
element ``plinth``: ~0.6 m of grey block stone at the wall foot). Placed at z = -0.45, so 0.40 m
is footing below the courtyard (z = -0.05) and ~0.6 m shows:

* three courses of rock-faced blocks with random lengths and broken joints, eased arrises and a
  recessed core so the joints read; the blocks project 0.16 m beyond the brick face;
* a weathered drip coping swept round the perimeter with mitred corners;
* a gap on the west face where the entrance landing (``ext_entrance_stone_steps``) meets the wall.

Built in world-aligned axes around the building footprint (x -3.84..6.24, y -12.24..7.44);
origin bottom-centre of the plinth's bounding box at world (1.2, -2.4, -0.45).
"""

from __future__ import annotations

import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import bmesh  # noqa: E402
import bpy  # noqa: E402

from blender_lib.craft_kit import add_rounded_box, add_sweep, molding_profile  # noqa: E402
from blender_lib.geo_primitives import build_mesh_object  # noqa: E402
from scenes.vintage_old_school.assets._geo_utils import run_build_and_save  # noqa: E402

ASSET_ID = "ext_brick_foundation_plinth"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"

BLOCK, COPING = 0, 1  # SLOT_CONCRETE_AGED, SLOT_STUCCO_EXTERIOR
ORIGIN = (1.2, -2.4)  # world xy of the asset origin
X0, X1, Y0, Y1 = -3.84, 6.24, -12.24, 7.44  # brick faces of the building (world)
PROJ = 0.16  # block face beyond the brick face
EMBED = 0.10  # blocks run this far behind the brick face
HEIGHT = 1.00
COPING_H = 0.08
COURSES = 3
DOOR_GAP = (-8.2, -3.8)  # west-face y range taken by the entrance landing (world)
AXES_X = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))


def _local(x: float, y: float) -> tuple[float, float]:
    return x - ORIGIN[0], y - ORIGIN[1]


def _segments(a0: float, a1: float, rng: random.Random, offset: float) -> list[tuple[float, float]]:
    out, a = [], a0
    first = True
    while a < a1 - 1e-3:
        length = rng.uniform(0.45, 0.85) * (offset if first else 1.0)
        b = min(a + max(length, 0.2), a1)
        if a1 - b < 0.25:
            b = a1
        out.append((a, b))
        a, first = b, False
    return out


def _course_side(bm, rng, side: str, a0: float, a1: float, z0: float, z1: float, k: int) -> None:
    """One course of blocks along a side; a runs along the side in world coordinates."""
    depth = PROJ + EMBED
    for s0, s1 in _segments(a0, a1, rng, 0.5 + 0.25 * (k % 2)):
        length = s1 - s0 - 0.012
        mid = 0.5 * (s0 + s1)
        proud = rng.uniform(-0.006, 0.008)  # rock-faced blocks are not coplanar
        zc, h = 0.5 * (z0 + z1), z1 - z0 - 0.012
        if side == "W":
            c, size = (*_local(X0 - PROJ + depth * 0.5 - proud, mid), zc), (depth, length, h)
        elif side == "E":
            c, size = (*_local(X1 + PROJ - depth * 0.5 + proud, mid), zc), (depth, length, h)
        elif side == "S":
            c, size = (*_local(mid, Y0 - PROJ + depth * 0.5 - proud), zc), (length, depth, h)
        else:
            c, size = (*_local(mid, Y1 + PROJ - depth * 0.5 + proud), zc), (length, depth, h)
        add_rounded_box(bm, c, AXES_X, size, radius=0.018, segments=2, mat_idx=BLOCK)


def _core(bm, x0, y0, x1, y1) -> None:
    (lx0, ly0), (lx1, ly1) = _local(x0, y0), _local(x1, y1)
    size = (abs(lx1 - lx0), abs(ly1 - ly0), HEIGHT - COPING_H)
    c = (0.5 * (lx0 + lx1), 0.5 * (ly0 + ly1), size[2] * 0.5)
    add_rounded_box(bm, c, AXES_X, size, radius=0.004, segments=1, mat_idx=BLOCK)


def build() -> bpy.types.Object:
    bm = bmesh.new()
    rng = random.Random(53)
    rec = PROJ - 0.014  # core face sits 14 mm behind the block faces
    # Recessed cores (W face split round the landing gap).
    _core(bm, X0 - rec, Y0 - PROJ, X0 + EMBED, DOOR_GAP[0])
    _core(bm, X0 - rec, DOOR_GAP[1], X0 + EMBED, Y1 + PROJ)
    _core(bm, X1 - EMBED, Y0 - PROJ, X1 + rec, Y1 + PROJ)
    _core(bm, X0, Y0 - rec, X1, Y0 + EMBED)
    _core(bm, X0, Y1 - EMBED, X1, Y1 + rec)

    ch = (HEIGHT - COPING_H) / COURSES
    for k in range(COURSES):
        z0, z1 = k * ch, (k + 1) * ch
        _course_side(bm, rng, "W", Y0 - PROJ, DOOR_GAP[0], z0, z1, k)
        _course_side(bm, rng, "W", DOOR_GAP[1], Y1 + PROJ, z0, z1, k + 1)
        _course_side(bm, rng, "E", Y0 - PROJ, Y1 + PROJ, z0, z1, k)
        _course_side(bm, rng, "S", X0 - PROJ + 0.12, X1 + PROJ - 0.12, z0, z1, k + 1)
        _course_side(bm, rng, "N", X0 - PROJ + 0.12, X1 + PROJ - 0.12, z0, z1, k)

    # Weathered drip coping round the perimeter (s = tangent x up points out of the wall).
    zc = HEIGHT - COPING_H
    path = [
        (*_local(X0, DOOR_GAP[0]), zc),
        (*_local(X0, Y0), zc),
        (*_local(X1, Y0), zc),
        (*_local(X1, Y1), zc),
        (*_local(X0, Y1), zc),
        (*_local(X0, DOOR_GAP[1]), zc),
    ]
    coping = molding_profile("drip_sill", PROJ + 0.04, COPING_H, samples=10)
    add_sweep(bm, coping, path, up=(0.0, 0.0, 1.0), end_ease=0.006, mat_idx=COPING)

    return build_mesh_object(
        ASSET_ID,
        bm,
        ["SLOT_CONCRETE_AGED", "SLOT_STUCCO_EXTERIOR"],
        uv_scale=0.6,
        smooth_shading=True,
        add_weighted_normals=True,
        auto_sharp_angle_deg=50.0,
    )


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
