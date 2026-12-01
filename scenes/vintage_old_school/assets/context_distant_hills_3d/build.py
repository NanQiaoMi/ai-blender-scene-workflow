"""Standalone asset builder: context_distant_hills_3d (340.0 x 340.0 x 26.0 m).

Smooth multi-ring subdivided rolling horizon ridges (zero sharp low-poly cone artifacts).
Flat (z=0) across the entire inner 256m x 256m campus + neighborhood zone (given root at
(-30, +45, -2), keeps world X in [-158, +98] and world Y in [-83, +173] completely clear)
and rises smoothly at the far perimeter (128..170 m radial distance) to frame the 360-deg sky.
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


def build() -> bpy.types.Object:
    bm = bmesh.new()
    nx, ny = 40, 40
    wx, dy = 340.0, 340.0
    verts_grid: list[list[bmesh.types.BMVert]] = []

    for iy in range(ny + 1):
        row: list[bmesh.types.BMVert] = []
        y = -dy * 0.5 + (iy / ny) * dy
        for ix in range(nx + 1):
            x = -wx * 0.5 + (ix / nx) * wx
            # Radial envelope: stay completely flat (z=0) inside r_box <= 0.76 (half-extent 129 m)
            # so campus, street, and neighborhood apartments are never intersected.
            rx_norm = abs(x) / (wx * 0.5)
            ry_norm = abs(y) / (dy * 0.5)
            r_box = max(rx_norm, ry_norm)
            belt = max(0.0, math.sin(min(1.0, max(0.0, (r_box - 0.76) / 0.24)) * math.pi))
            ridge_wave = (
                0.58
                + 0.24 * math.sin(x * 0.035 + 0.4) * math.cos(y * 0.032 - 0.3)
                + 0.18 * math.sin((x + y) * 0.05)
            )
            hz = 26.0 * (belt**1.35) * max(0.32, ridge_wave)
            row.append(bm.verts.new((x, y, hz)))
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
        ASSET_ID, bm, ["SLOT_CONCRETE_AGED"], uv_scale=0.04, smooth_angle_deg=80.0
    )


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
