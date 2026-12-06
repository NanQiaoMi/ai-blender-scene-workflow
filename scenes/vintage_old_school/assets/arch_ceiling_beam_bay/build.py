"""Standalone asset builder: arch_ceiling_beam_bay (7.20 x 9.60 x 0.30 m).

Gate 3 rebuild (docs/DETAIL_BUDGET.md): the classroom's exposed-beam plaster ceiling as
cast-and-plastered work instead of a slab with bevelled boxes —

* soffit slab with eased edges;
* five transverse beams on the 2.40 m structural bays, pencil-rounded arrises and the slight
  hand-floated undulation of old lime plaster;
* coved haunches where each beam side meets the soffit;
* a stepped plaster cornice on both long walls, run between the beams and stopping against
  their sides.

Single SLOT_WALL_PLASTER slot as before. Origin bottom-centre (beam soffits at z = 0).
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
    add_rounded_box,
    add_sweep,
    ease_polygon_corners,
)
from blender_lib.geo_primitives import build_mesh_object  # noqa: E402
from scenes.vintage_old_school.assets._geo_utils import run_build_and_save  # noqa: E402

ASSET_ID = "arch_ceiling_beam_bay"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"
SLOTS = ["SLOT_WALL_PLASTER"]

WX, DY, HZ = 7.20, 9.60, 0.30
Z_SOFFIT = 0.18
BEAM_W = 0.24
BEAM_YS = (-4.68, -2.40, 0.0, 2.40, 4.68)
UP = (0.0, 0.0, 1.0)


def _wave(u: float, phase: float) -> float:
    """Hand-floated plaster undulation (millimetres)."""
    return 0.0012 * math.sin(u * 1.7 + phase) + 0.0006 * math.sin(u * 4.3 + 2.0 * phase)


def beam_section() -> list[tuple[float, float]]:
    """Path +X with up Z: s -> -Y across the beam, t = height. Pencil-rounded soffit arrises."""
    hw, r = BEAM_W / 2, 0.016
    pts = [(-hw, Z_SOFFIT + 0.004)]
    for k in range(7):
        a = math.pi + (math.pi / 2) * k / 6
        pts.append((-hw + r + r * math.cos(a), r + r * math.sin(a)))
    for k in range(7):
        a = 1.5 * math.pi + (math.pi / 2) * k / 6
        pts.append((hw - r + r * math.cos(a), r + r * math.sin(a)))
    pts.append((hw, Z_SOFFIT + 0.004))
    return ease_polygon_corners(pts, 0.003)


def haunch_section(r: float = 0.040) -> list[tuple[float, float]]:
    """Cove filling the beam-side / soffit corner: s away from the beam, t up to the soffit."""
    pts = [(-0.002, -r)]
    for k in range(9):
        a = (math.pi / 2) * k / 8
        pts.append((r - r * math.cos(a), -r + r * math.sin(a)))
    pts += [(r, 0.002), (-0.002, 0.002)]
    return ease_polygon_corners(pts, 0.002)


def cornice_section() -> list[tuple[float, float]]:
    """s = projection from the wall, t = height below the soffit (0 = soffit)."""
    pts = [(0.0, -0.100), (0.010, -0.100), (0.012, -0.094), (0.022, -0.092), (0.024, -0.086)]
    for k in range(1, 10):  # large cove
        a = (math.pi / 2) * k / 10
        pts.append((0.024 + 0.120 * (1 - math.cos(a)), -0.086 + 0.074 * math.sin(a)))
    pts += [(0.150, -0.010), (0.152, -0.004), (0.180, -0.004), (0.180, 0.002), (0.0, 0.002)]
    return ease_polygon_corners(pts, 0.0015)


def _x_path(y: float, z: float, phase: float, reverse: bool = False) -> list:
    n = 24
    xs = [-WX / 2 + WX * k / n for k in range(n + 1)]
    if reverse:
        xs.reverse()
    return [(x, y, z + _wave(x, phase)) for x in xs]


def build() -> bpy.types.Object:
    bm = bmesh.new()
    add_rounded_box(
        bm,
        (0.0, 0.0, (Z_SOFFIT + HZ) / 2),
        ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), UP),
        (WX, DY, HZ - Z_SOFFIT),
        radius=0.006,
        segments=2,
    )
    for i, yb in enumerate(BEAM_YS):
        hw = BEAM_W / 2
        add_sweep(bm, beam_section(), _x_path(yb, 0.002, i), up=UP)
        for side in (-1.0, 1.0):
            y = yb + side * hw
            if abs(y) > DY / 2 - 0.01:
                continue
            # Path +X: s -> -Y; path -X: s -> +Y — either way away from the beam.
            add_sweep(bm, haunch_section(), _x_path(y, Z_SOFFIT, i + side, reverse=side > 0), up=UP)
    # Stepped cornice on the long walls (x = +-WX/2), run bay by bay between the beams.
    for j in range(len(BEAM_YS) - 1):
        y0, y1 = BEAM_YS[j] + BEAM_W / 2, BEAM_YS[j + 1] - BEAM_W / 2
        ys = [y0 + (y1 - y0) * k / 8 for k in range(9)]
        # Path +Y: s -> +X (left wall projects inward); path -Y: s -> -X (right wall).
        add_sweep(bm, cornice_section(), [(-WX / 2, y, Z_SOFFIT) for y in ys], up=UP)
        add_sweep(bm, cornice_section(), [(WX / 2, y, Z_SOFFIT) for y in reversed(ys)], up=UP)
    return build_mesh_object(
        ASSET_ID,
        bm,
        SLOTS,
        uv_scale=0.5,
        smooth_shading=True,
        add_weighted_normals=True,
        auto_sharp_angle_deg=50.0,
    )


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
