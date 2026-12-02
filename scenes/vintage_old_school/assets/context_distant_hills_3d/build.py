"""Standalone asset builder: context_distant_hills_3d (700.0 x 700.0 x 112.0 m).

Sculpted 360-degree mountainous-basin amphitheater (`山区洼地群山环抱`) cradling the small
1980s county town (`青山县城`):
- Completely flat (z = 0) across the inner valley floor (radius <= 132 m) so the school,
  expanded county residential blocks, streets & outer town quarters sit cleanly with zero clipping;
- Two-tier mountain silhouette: nearer wooded foothill spurs (radius 145..225 m, 22..46 m tall)
  overlapping taller dramatic ridged mountain peaks behind them (radius 245..335 m, 58..106 m);
- Deterministic multi-octave ridged-multifractal crests + V-shaped erosion gullies + terraced
  lower slopes on a 120 x 120 mesh so peaks read as authentic mountain ranges, not smooth hills;
- Carefully sculpted WSW mountain valley pass (`山坳`, max elevation <= 13.0 deg) so the 16.5-deg
  golden afternoon sun streams cleanly through the saddle to bathe the entire county town!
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


def _ridged_fbm(x: float, y: float) -> float:
    """Deterministic 4-octave ridged multifractal returning [0..1] sharp geological crests."""
    val = 0.0
    amp = 0.52
    freq = 0.017
    px, py = x, y
    for oct_i in range(4):
        # Rotate domain each octave to eliminate grid-aligned artifacts
        ang = 0.63 * oct_i + 0.35
        ca, sa = math.cos(ang), math.sin(ang)
        rx = (px * ca - py * sa) * freq
        ry = (px * sa + py * ca) * freq
        n = 0.5 * (
            math.sin(rx + 0.7 * math.cos(ry * 1.13)) + math.cos(ry - 0.6 * math.sin(rx * 0.91))
        )
        ridge = 1.0 - abs(n)
        val += (ridge * ridge) * amp
        amp *= 0.50
        freq *= 2.08
    return max(0.0, min(1.0, val))


# Outer high mountain range peaks (x, y, peak_height, sigma_x, sigma_y, angle_deg).
# WSW peaks (ang ~ -155..+175 deg) stay <= 48 m at r ~ 275 m (<= 10.5 deg) so 16.5-deg sun clears!
_OUTER_PEAKS = (
    (-285.0, -92.0, 38.0, 72.0, 48.0, -25.0),  # West-SW ridge south of sun-pass
    (-280.0, 52.0, 52.0, 78.0, 52.0, 22.0),  # West-NW dramatic ridge framing Cam_06 skyline!
    (-220.0, 195.0, 78.0, 82.0, 54.0, 40.0),  # NW high peak behind water tower & TV relay tower!
    (-115.0, 265.0, 88.0, 86.0, 58.0, 12.0),  # North-NW towering ridge behind school & town
    (25.0, 275.0, 82.0, 84.0, 56.0, -15.0),  # Northern mountain wall
    (185.0, 235.0, 96.0, 88.0, 58.0, -35.0),  # North-East sunlit dramatic peak
    (275.0, 45.0, 92.0, 66.0, 86.0, 18.0),  # Eastern amphitheater mountain massif
    (225.0, -175.0, 80.0, 84.0, 56.0, 38.0),  # South-East peak
    (35.0, -275.0, 68.0, 86.0, 54.0, -10.0),  # Southern mountain wall
    (-155.0, -245.0, 46.0, 78.0, 52.0, -32.0),  # South-West ridge flanking basin
)

# Nearer layered foothill spurs (creates overlapping foreground-vs-background depth in Cam_07!)
_FOOTHILL_SPURS = (
    (-195.0, 48.0, 28.0, 46.0, 32.0, 30.0),
    (-155.0, 145.0, 34.0, 48.0, 34.0, -20.0),
    (-35.0, 195.0, 36.0, 54.0, 34.0, 10.0),
    (115.0, 165.0, 38.0, 52.0, 34.0, -30.0),
    (195.0, 15.0, 36.0, 40.0, 52.0, 15.0),
    (155.0, -135.0, 32.0, 48.0, 34.0, 35.0),
    (-15.0, -195.0, 28.0, 52.0, 34.0, -8.0),
    (-165.0, -135.0, 22.0, 46.0, 32.0, -35.0),
)


def _aniso_gauss(
    x: float, y: float, px: float, py: float, ph: float, sx: float, sy: float, ang_deg: float
) -> float:
    dx, dy = x - px, y - py
    rad = math.radians(ang_deg)
    ca, sa = math.cos(rad), math.sin(rad)
    lx = dx * ca + dy * sa
    ly = -dx * sa + dy * ca
    return ph * math.exp(-0.5 * ((lx / sx) ** 2 + (ly / sy) ** 2))


def eval_basin_height(x: float, y: float) -> float:
    """Evaluate deterministic ridged mountain-basin terrain height at local (x, y) in meters."""
    r = math.hypot(x, y)
    if r <= 132.0:
        return 0.0

    foothill = _smoothstep(132.0, 215.0, r)
    outer_wall = _smoothstep(185.0, 320.0, r)
    edge_taper = 1.0 - 0.18 * _smoothstep(315.0, 350.0, r)

    ang = math.atan2(y, x)
    # Valley sun-pass saddle in WSW (ang ~ -142 deg) keeps low 16.5-deg sun completely clear
    sun_pass_atten = 1.0 - 0.55 * math.exp(
        -((math.sin(0.5 * (ang - math.radians(-142.0)))) ** 2) / 0.16
    )

    ridge_f = _ridged_fbm(x, y)
    gully_f = 0.5 + 0.5 * math.sin(ang * 14.0 + r * 0.045 + 1.8 * ridge_f)

    base_h = (
        (14.0 * (foothill**1.25) + 22.0 * (outer_wall**1.15))
        * (0.68 + 0.48 * ridge_f)
        * sun_pass_atten
    )

    peak_sum = 0.0
    for px, py, ph, sx, sy, rot in _OUTER_PEAKS:
        peak_sum += _aniso_gauss(x, y, px, py, ph, sx, sy, rot)
    spur_sum = 0.0
    for px, py, ph, sx, sy, rot in _FOOTHILL_SPURS:
        spur_sum += _aniso_gauss(x, y, px, py, ph, sx, sy, rot)

    # Sharp mountain spine crests & carved erosion gullies on slopes
    crag = (13.0 * ridge_f - 5.0 * (1.0 - gully_f)) * outer_wall * sun_pass_atten
    # Subtle agricultural foothill terraces near valley edge
    terrace = 1.2 * math.sin(r * 0.30 + 2.0 * ridge_f) * foothill * (1.0 - outer_wall)

    total = (
        base_h
        + peak_sum * (0.62 + 0.34 * ridge_f) * foothill * sun_pass_atten
        + spur_sum * foothill * sun_pass_atten
        + crag
        + terrace
    )
    return max(0.0, total * edge_taper)


def build() -> bpy.types.Object:
    bm = bmesh.new()
    nx, ny = 120, 120
    wx, dy = 700.0, 700.0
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
        ASSET_ID, bm, ["SLOT_CONCRETE_AGED"], uv_scale=0.02, smooth_angle_deg=58.0
    )


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
