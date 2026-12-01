"""Standalone asset builder: context_distant_treeline_3d (120.0 x 120.0 x 16.0 m).

Hollow 3D perimeter forest treeline ring surrounding the campus at radius 48..60 m so every
camera angle sees genuine volumetric 3D trees with zero 2D backdrop cards and zero obstruction.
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
from mathutils import Vector  # noqa: E402

from scenes.vintage_old_school.assets._geo_utils import (  # noqa: E402
    build_mesh_object,
    run_build_and_save,
)

ASSET_ID = "context_distant_treeline_3d"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()
    # 56 volumetric 3D distant tree crowns arranged in a staggered outer ring (radius 48..58 m)
    num_trees = 56
    for i in range(num_trees):
        ang = (2.0 * math.pi * i) / num_trees
        rad = 48.0 + 9.0 * ((i * 7) % 5) / 4.0
        tx = rad * math.cos(ang)
        ty = rad * math.sin(ang)
        h = 9.5 + 5.5 * ((i * 11) % 7) / 6.0
        cr = 3.8 + 1.8 * ((i * 5) % 4) / 3.0

        res = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=1.0)
        verts = res["verts"]
        vset = set(verts)
        for v in verts:
            v.co = Vector((tx + v.co.x * cr, ty + v.co.y * cr, h * 0.58 + v.co.z * (h * 0.44)))
        for f in bm.faces:
            if all(v in vset for v in f.verts):
                f.material_index = 0

    return build_mesh_object(
        ASSET_ID, bm, ["SLOT_FOLIAGE_LEAF"], uv_scale=0.1, smooth_angle_deg=45.0
    )


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
