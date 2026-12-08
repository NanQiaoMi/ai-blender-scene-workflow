"""Standalone asset builder: ext_facade_north_south_ends (10.08 x 0.24 x 7.20 m).

South gable-end wall of the long block after the Cam_04 remass (the building now runs 3 bays
further south, so the old corridor exit at the south end became an interior door into the new
entrance lobby). Two storeys of laid Flemish-bond brickwork across the full 10.08 m end, four
1.80 x 1.80 m window bays per storey (local x -3.6, -1.2, 1.2, 3.6) with stone drip sills,
keystoned lintels and an ogee belt course capping each storey. The openings are left open for
``ext_window_green_casement`` instances; stone pilasters are separate instances.

Faces -Y (exterior at y = -0.12); built in the shared wall frame and turned +90 deg about Z.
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
from mathutils import Matrix  # noqa: E402

from blender_lib.geo_primitives import build_mesh_object  # noqa: E402
from scenes.vintage_old_school.assets._facade_kit import (  # noqa: E402
    STOREY_H,
    add_windowed_storey,
)
from scenes.vintage_old_school.assets._geo_utils import run_build_and_save  # noqa: E402

ASSET_ID = "ext_facade_north_south_ends"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"

BRICK, STONE = 0, 1  # SLOT_BRICK_RED, SLOT_STUCCO_EXTERIOR
LENGTH = 10.08
BAY_CENTRES = (-3.6, -1.2, 1.2, 3.6)


def build() -> bpy.types.Object:
    bm = bmesh.new()
    for storey in range(2):
        add_windowed_storey(
            bm,
            -LENGTH * 0.5,
            BAY_CENTRES,
            LENGTH,
            BRICK,
            STONE,
            z0=storey * STOREY_H,
            seed=31 + storey,
        )
    # Wall frame (along Y, face -X) -> end-wall frame (along X, face -Y).
    bmesh.ops.rotate(
        bm, verts=list(bm.verts), cent=(0.0, 0.0, 0.0), matrix=Matrix.Rotation(math.pi / 2, 3, "Z")
    )
    return build_mesh_object(
        ASSET_ID,
        bm,
        ["SLOT_BRICK_RED", "SLOT_STUCCO_EXTERIOR"],
        uv_scale=0.5,
        smooth_shading=True,
        add_weighted_normals=True,
        auto_sharp_angle_deg=50.0,
    )


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
