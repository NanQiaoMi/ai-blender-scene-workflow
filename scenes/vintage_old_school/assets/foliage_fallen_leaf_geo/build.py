"""Standalone asset builder: foliage_fallen_leaf_geo (0.14 x 0.14 x 0.02 m)."""

from __future__ import annotations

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

ASSET_ID = "foliage_fallen_leaf_geo"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()
    # Gently curled maple/sycamore fallen leaf geometry (for GeoNodes courtyard scatter)
    pts = [
        (0.0, -0.065, 0.002),
        (0.055, -0.020, 0.012),
        (0.068, 0.025, 0.016),
        (0.022, 0.048, 0.010),
        (0.0, 0.070, 0.018),
        (-0.022, 0.048, 0.010),
        (-0.068, 0.025, 0.016),
        (-0.055, -0.020, 0.012),
    ]
    center = bm.verts.new((0.0, 0.005, 0.003))
    ring = [bm.verts.new(p) for p in pts]
    for i in range(len(ring)):
        f = bm.faces.new((center, ring[i], ring[(i + 1) % len(ring)]))
        f.material_index = 0
    return build_mesh_object(
        ASSET_ID, bm, ["SLOT_FOLIAGE_LEAF"], uv_scale=8.0, smooth_angle_deg=45.0
    )


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
