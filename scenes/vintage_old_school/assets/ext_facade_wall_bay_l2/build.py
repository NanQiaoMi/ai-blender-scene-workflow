"""Standalone asset builder: ext_facade_wall_bay_l2 (0.24 x 2.40 x 3.60 m).

One 2.4 m window bay of the long-block facade (Cam_04), used on every upper-storey bay and on
the ground-floor bays of the south extension: laid Flemish-bond brickwork with a 1.80 x 1.80 m
opening, a weathered stone drip sill with horns, a moulded stone lintel with a tapered keystone
and the ogee belt course that caps the storey. The opening is left open; the green casement
(``ext_window_green_casement``) is instanced into it 12 cm behind the face so the reveal reads.

Same frame as ``ext_facade_wall_bay_l1``: wall along Y, exterior face -X (x = -0.12).
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import bmesh  # noqa: E402
import bpy  # noqa: E402

from blender_lib.geo_primitives import build_mesh_object  # noqa: E402
from scenes.vintage_old_school.assets._facade_kit import add_windowed_storey  # noqa: E402
from scenes.vintage_old_school.assets._geo_utils import run_build_and_save  # noqa: E402

ASSET_ID = "ext_facade_wall_bay_l2"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"

BRICK, STONE = 0, 1  # SLOT_BRICK_RED, SLOT_STUCCO_EXTERIOR (stone dressings + lime mortar)
BAY = 2.40


def build() -> bpy.types.Object:
    bm = bmesh.new()
    add_windowed_storey(bm, -BAY * 0.5, [0.0], BAY, BRICK, STONE, seed=23)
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
