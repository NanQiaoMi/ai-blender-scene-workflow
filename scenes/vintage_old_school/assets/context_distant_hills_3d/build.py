"""Standalone asset builder: context_distant_hills_3d (680.0 x 680.0 x 86.0 m).

Sculpted 360-degree mountainous-basin amphitheater (`山区洼地群山环抱`) cradling the small
1980s county town:
- Completely flat (z = 0) across the inner valley floor (radius <= 122 m) so the school,
  expanded county residential blocks, streets & town roofs sit cleanly with zero clipping;
- Terraced green-olive foothills (radius 122..210 m) rising into sunlit multi-layered
  mountain basin ridges (height 42..84 m at radius 220..320 m);
- Carefully sculpted western/southwestern mountain valley pass (`山坳`, max elevation <= 13.5 deg)
  so the 16.5-deg golden afternoon sun streams cleanly through the mountain saddle to bathe
  the classroom, courtyard, street, and eastern mountain peaks in warm sunlight!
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

from scenes.vintage_old_school.assets._geo_utils import (  # noqa: E402
    build_mesh_object,
    run_build_and_save,
)

ASSET_ID = "context_distant_hills_3d"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def _smoothstep(edge0: float, edge1: float, x: float) -> float:
    t = max(0.0, min(1.0, (x - edge0) / (edge1 - edge0)))
    return t * t * (3.0 - 2.0 * t)


# Sculpted landmark mountain peaks ringing the basin (x, y, peak_height, sigma).
# Western/SW peaks stay <= 56 m at r~260 m (<= 12.2 deg) so the 16.5-deg sun never eclipses!
_BASIN_PEAKS = (
    (-265.0, -78.0, 44.0, 74.0),  # West-SW ridge left of valley sun-pass
    (-268.0, 38.0, 48.0, 76.0),  # West-NW ridge right of valley sun-pass (frames Cam_06 skyline!)
    (-215.0, 165.0, 56.0, 78.0),  # NW mountain peak behind water tower & TV relay tower
    (-145.0, -235.0, 46.0, 76.0),  # South-West ridge flanking the basin
    (38.0, -255.0, 58.0, 84.0),  # Southern mountain wall
    (215.0, -155.0, 68.0, 82.0),  # South-East dramatic peak
    (255.0, 22.0, 76.0, 86.0),  # Eastern amphitheater mountain ridge
    (175.0, 225.0, 82.0, 88.0),  # North-East sunlit mountain peak visible behind school!
    (-22.0, 255.0, 72.0, 84.0),  # Northern mountain wall behind school & northern town
)


def eval_basin_height(x: float, y: float) -> float:
    """Evaluate deterministic mountain-basin terrain height at local (x, y) in meters."""
    r = math.hypot(x, y)
    if r <= 122.0:
        return 0.0

    foothill = _smoothstep(122.0, 215.0, r)
    outer_wall = _smoothstep(175.0, 310.0, r)
    edge_taper = 1.0 - 0.22 * _smoothstep(305.0, 340.0, r)

    ang = math.atan2(y, x)
    # Natural valley sun-pass saddle in WSW direction (ang ~ -155..+175 deg) keeps low sun clear
    sun_pass_atten = 1.0 - 0.34 * math.exp(
        -((math.sin(0.5 * (ang - math.radians(-145.0)))) ** 2) / 0.14
    )

    undul = (
        0.78
        + 0.20 * math.sin(ang * 3.0 + 0.5)
        + 0.15 * math.cos(ang * 5.0 - 1.0)
        + 0.14 * math.sin(x * 0.022 + y * 0.018)
        + 0.10 * math.cos(x * 0.041 - y * 0.036)
    )
    base_h = (
        (18.0 * (foothill**1.35) + 24.0 * (outer_wall**1.20)) * max(0.42, undul) * sun_pass_atten
    )

    peak_sum = 0.0
    for px, py, ph, sigma in _BASIN_PEAKS:
        d2 = (x - px) ** 2 + (y - py) ** 2
        peak_sum += ph * math.exp(-d2 / (2.0 * sigma * sigma))

    terrace = 1.1 * math.sin(r * 0.24) * foothill * (1.0 - outer_wall)
    return max(0.0, (base_h + peak_sum * foothill + terrace) * edge_taper)


def build() -> bpy.types.Object:
    bm = bmesh.new()
    nx, ny = 76, 76
    wx, dy = 680.0, 680.0
    verts_grid: list[list[bmesh.types.BMVert]] = []

    for iy in range(ny + 1):
        row: list[bmesh.types.BMVert] = []
        y = -dy * 0.5 + (iy / ny) * dy
        for ix in range(nx + 1):
            x = -wx * 0.5 + (ix / nx) * wx
            row.append(bm.verts.new((x, y, eval_basin_height(x, y))))
        verts_grid.append(row)

    for iy in range(ny):
        for ix in range(nx):
            f = bm.faces.new(
                (
                    verts_grid[iy][ix],
                    verts_grid[iy][ix + 1],
                    verts_grid[iy + 1][ix + 1],
                    verts_grid[iy + 1][ix],
                )
            )
            f.material_index = 0

    return build_mesh_object(
        ASSET_ID, bm, ["SLOT_CONCRETE_AGED"], uv_scale=0.02, smooth_angle_deg=82.0
    )


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
