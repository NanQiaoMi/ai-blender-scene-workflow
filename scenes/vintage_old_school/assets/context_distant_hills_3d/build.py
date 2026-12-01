"""Standalone asset builder: context_distant_hills_3d (240.0 x 220.0 x 38.0 m).

Hollow 3D rolling mountain/hill horizon ring surrounding the campus at radius 95..120 m.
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
    rx, ry, hz = 120.0, 110.0, 36.0
    segs = 48
    inner_ring, ridge_ring, outer_ring = [], [], []
    for i in range(segs):
        ang = (2.0 * math.pi * i) / segs
        ca, sa = math.cos(ang), math.sin(ang)
        undul = 0.45 + 0.35 * math.sin(ang * 3.0 + 0.4) + 0.20 * math.cos(ang * 7.0 - 0.8)
        inner_ring.append(bm.verts.new((ca * rx * 0.78, sa * ry * 0.78, 0.0)))
        ridge_ring.append(bm.verts.new((ca * rx * 0.90, sa * ry * 0.90, hz * max(0.22, undul))))
        outer_ring.append(bm.verts.new((ca * rx, sa * ry, 0.0)))

    for i in range(segs):
        j = (i + 1) % segs
        f1 = bm.faces.new((inner_ring[i], inner_ring[j], ridge_ring[j], ridge_ring[i]))
        f2 = bm.faces.new((ridge_ring[i], ridge_ring[j], outer_ring[j], outer_ring[i]))
        f1.material_index = 0
        f2.material_index = 0

    return build_mesh_object(
        ASSET_ID, bm, ["SLOT_CONCRETE_AGED"], uv_scale=0.05, smooth_angle_deg=55.0
    )


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
