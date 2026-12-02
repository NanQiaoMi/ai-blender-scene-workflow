"""Standalone asset builder: foliage_climbing_wall_ivy (0.28 x 3.20 x 5.20 m).

Upgraded with delicate branching woody vine stems and ~240 individual angled 3D ivy leaves
so close-up classroom window views show crisp botanical silhouettes instead of coarse blobs.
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
from mathutils import Euler, Matrix, Vector  # noqa: E402

from scenes.vintage_old_school.assets._geo_utils import (  # noqa: E402
    add_cylinder,
    build_mesh_object,
    run_build_and_save,
)

ASSET_ID = "foliage_climbing_wall_ivy"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def _add_ivy_leaf(
    bm: bmesh.types.BMesh,
    pos: Vector,
    rot_deg: tuple[float, float, float],
    scale: float,
    mat_idx: int = 0,
) -> None:
    """Create a 5-point heart/lobed 3D ivy leaf blade with gentle center fold."""
    local_pts = [
        Vector((0.0, 0.0, 0.0)),
        Vector((-0.032, -0.020, 0.008)),
        Vector((-0.024, 0.036, 0.004)),
        Vector((0.0, 0.062, -0.004)),
        Vector((0.024, 0.036, 0.004)),
        Vector((0.032, -0.020, 0.008)),
    ]
    mat_rot = Euler(tuple(math.radians(a) for a in rot_deg), "XYZ").to_matrix().to_4x4()
    xform = Matrix.Translation(pos) @ mat_rot
    verts = [bm.verts.new(xform @ (p * scale)) for p in local_pts]
    for i in range(1, len(verts) - 1):
        f = bm.faces.new((verts[0], verts[i], verts[i + 1]))
        f.material_index = mat_idx


def build() -> bpy.types.Object:
    bm = bmesh.new()

    # 7 meandering climbing woody ivy vines + ~250 crisp individual angled 3D leaf blades
    for vine in range(7):
        base_y = -1.35 + vine * 0.45
        for step in range(18):
            t = step / 17.0
            z = 0.25 + t * 4.85
            y = base_y + 0.28 * math.sin(t * 5.2 + vine * 1.1)
            x = -0.04 + 0.06 * math.cos(t * 7.0 + vine)
            # Slender vine stem segment
            add_cylinder(
                bm,
                (x, y, z),
                0.007 * (1.1 - 0.5 * t),
                0.006 * (1.1 - 0.5 * t),
                0.29,
                segments=5,
                rot_deg=(12.0 * math.cos(t * 5.2 + vine), 0.0, 0.0),
                mat_idx=0,
            )
            # 2 angled leaves sprouting at each node
            for side in (-1.0, 1.0):
                lx = x - 0.035 - 0.04 * ((step + vine) % 3) * 0.5
                ly = y + side * (0.045 + 0.025 * (step % 2))
                lz = z + side * 0.03
                leaf_scale = 1.15 + 0.45 * ((step * 3 + vine) % 3) * 0.5
                _add_ivy_leaf(
                    bm,
                    Vector((lx, ly, lz)),
                    (
                        30.0 * side + 15.0 * math.sin(step + vine),
                        -55.0 + 25.0 * math.cos(step * 1.7),
                        90.0 + 35.0 * side,
                    ),
                    scale=leaf_scale,
                    mat_idx=0,
                )

    return build_mesh_object(
        ASSET_ID, bm, ["SLOT_FOLIAGE_LEAF"], uv_scale=4.0, smooth_angle_deg=45.0
    )


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
