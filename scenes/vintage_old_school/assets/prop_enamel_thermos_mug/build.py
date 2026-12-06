"""Standalone asset builder: prop_enamel_thermos_mug (0.34 x 0.16 x 0.34 m vignette).

1980s teacher's tea set, Gate 3 rebuild (docs/DETAIL_BUDGET.md):

* cream enamel mug with a real wall and floor, rolled dark-blue rims on cup and lid, raised
  crimson band, domed lid with turned knob, eased C-strap handle;
* woven-bamboo thermos (竹壳暖水瓶): rippled weave shell, three eased split-bamboo hoops,
  pressed-metal base ring and shoulder collar with flared pouring lip, tapered red cork, swept
  bamboo handle with metal ferrules.

Slot order unchanged (lookdev: 0 enamel, 1 blue rim, 3 red, 2 bamboo, 4 metal).
Mug stands at the origin, thermos at x = -0.17.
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
    add_ring,
    add_rod,
    add_sweep,
    ease_polygon_corners,
    rounded_rect_profile,
)
from blender_lib.geo_primitives import build_mesh_object  # noqa: E402
from scenes.vintage_old_school.assets._geo_utils import run_build_and_save  # noqa: E402

ASSET_ID = "prop_enamel_thermos_mug"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"

ENAMEL, BLUE, BAMBOO, RED, METAL = range(5)
SLOTS = [
    "SLOT_WALL_PLASTER",
    "SLOT_CHALKBOARD",
    "SLOT_WOOD_DESK",
    "SLOT_FABRIC_CURTAIN",
    "SLOT_METAL_IRON",
]
UP = (0.0, 0.0, 1.0)
TX, TY = -0.17, 0.02


def _mug(bm) -> None:
    o = (0.0, 0.0, 0.0)
    body = [
        (0.001, 0.0),
        (0.049, 0.0),
        (0.054, 0.003),
        (0.056, 0.010),
        (0.056, 0.134),
        (0.0525, 0.134),
        (0.0525, 0.014),
        (0.050, 0.0105),
        (0.001, 0.0105),
    ]
    add_lathe_axis(
        bm, ease_polygon_corners(body, 0.0008), origin=o, axis=UP, segments=40, mat_idx=ENAMEL
    )
    add_ring(
        bm,
        rounded_rect_profile(0.0058, 0.0052, 0.0025, segments=3, center=(0.0543, 0.1355)),
        origin=o,
        axis=UP,
        segments=40,
        mat_idx=BLUE,
    )
    add_ring(
        bm,
        rounded_rect_profile(0.0014, 0.014, 0.0006, segments=1, center=(0.0563, 0.095)),
        origin=o,
        axis=UP,
        segments=40,
        mat_idx=RED,
    )
    lid = [
        (0.001, 0.1385),
        (0.058, 0.1385),
        (0.0605, 0.1415),
        (0.0590, 0.1455),
        (0.050, 0.1525),
        (0.034, 0.1585),
        (0.016, 0.1615),
        (0.0105, 0.1640),
        (0.0110, 0.1680),
        (0.0135, 0.1720),
        (0.0140, 0.1770),
        (0.0120, 0.1810),
        (0.0060, 0.1830),
        (0.001, 0.1832),
    ]
    add_lathe_axis(
        bm, ease_polygon_corners(lid, 0.0008), origin=o, axis=UP, segments=40, mat_idx=ENAMEL
    )
    add_ring(
        bm,
        rounded_rect_profile(0.0048, 0.0045, 0.0021, segments=3, center=(0.0598, 0.1425)),
        origin=o,
        axis=UP,
        segments=40,
        mat_idx=BLUE,
    )
    path = []
    for i in range(17):
        a = math.radians(80.0 - 160.0 * i / 16)
        path.append((0.050 + 0.036 * math.cos(a), 0.0, 0.076 + 0.044 * math.sin(a)))
    add_sweep(
        bm,
        rounded_rect_profile(0.0085, 0.016, 0.0038, segments=3),
        path,
        up=(0.0, 1.0, 0.0),
        end_ease=0.002,
        mat_idx=ENAMEL,
    )


def _thermos(bm) -> None:
    o = (TX, TY, 0.0)
    shell = [(0.001, 0.006), (0.064, 0.006), (0.069, 0.012)]
    z = 0.016
    k = 0
    while z < 0.232:  # woven rows: alternating proud / sunk strands
        shell.append((0.0705 if k % 2 == 0 else 0.0692, z))
        z += 0.0045
        k += 1
    for j in range(1, 9):  # shoulder
        u = j / 8
        shell.append((0.070 - 0.034 * math.sin(u * math.pi / 2), 0.232 + 0.060 * u))
    shell.append((0.001, 0.292))
    add_lathe_axis(bm, shell, origin=o, axis=UP, segments=36, mat_idx=BAMBOO)
    for hz in (0.055, 0.145, 0.226):
        add_ring(
            bm,
            rounded_rect_profile(0.0045, 0.012, 0.0021, segments=3, center=(0.0725, hz)),
            origin=o,
            axis=UP,
            segments=36,
            mat_idx=BAMBOO,
        )
    base = [
        (0.060, 0.0),
        (0.0705, 0.0),
        (0.0725, 0.004),
        (0.0725, 0.012),
        (0.0700, 0.016),
        (0.0660, 0.016),
        (0.0660, 0.004),
    ]
    add_ring(bm, ease_polygon_corners(base, 0.0008), origin=o, axis=UP, segments=36, mat_idx=METAL)
    collar = [
        (0.001, 0.284),
        (0.040, 0.284),
        (0.046, 0.292),
        (0.044, 0.304),
        (0.040, 0.308),
        (0.047, 0.312),
        (0.048, 0.316),
        (0.042, 0.318),
        (0.031, 0.316),
        (0.001, 0.316),
    ]
    add_lathe_axis(
        bm, ease_polygon_corners(collar, 0.0008), origin=o, axis=UP, segments=36, mat_idx=METAL
    )
    cork = [
        (0.001, 0.306),
        (0.024, 0.306),
        (0.027, 0.318),
        (0.030, 0.332),
        (0.031, 0.336),
        (0.029, 0.339),
        (0.001, 0.340),
    ]
    add_lathe_axis(
        bm,
        ease_polygon_corners(cork, 0.0012),
        origin=(TX, TY, 0.0),
        axis=UP,
        segments=28,
        mat_idx=RED,
    )
    path = []
    for i in range(17):
        a = math.radians(-78.0 + 156.0 * i / 16)
        path.append((TX - 0.068 - 0.036 * math.cos(a), TY, 0.142 + 0.076 * math.sin(a)))
    add_sweep(
        bm,
        rounded_rect_profile(0.011, 0.018, 0.0045, segments=3),
        path,
        up=(0.0, 1.0, 0.0),
        end_ease=0.002,
        mat_idx=BAMBOO,
    )
    for cz in (0.068, 0.216):
        add_rod(
            bm,
            (TX - 0.083, TY, cz),
            (TX - 0.061, TY, cz),
            0.0115,
            segments=16,
            end_ease=0.002,
            mat_idx=METAL,
        )


def build() -> bpy.types.Object:
    bm = bmesh.new()
    _mug(bm)
    _thermos(bm)
    return build_mesh_object(
        ASSET_ID,
        bm,
        SLOTS,
        uv_scale=3.0,
        smooth_shading=True,
        add_weighted_normals=True,
        auto_sharp_angle_deg=50.0,
    )


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
