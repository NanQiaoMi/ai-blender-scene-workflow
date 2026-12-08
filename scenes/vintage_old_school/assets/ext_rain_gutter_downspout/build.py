"""Standalone asset builder: ext_rain_gutter_downspout (0.51 x 0.30 x 6.99 m).

One cast-iron rainwater pipe for the long block (Cam_04). The eaves gutter itself is part of
``ext_pitched_roof_main``; this asset runs from the gutter outlet down the wall:

* outlet flange in the gutter sole, a swan neck that clears the soffit consoles and comes back
  to the wall, then a straight 90 mm pipe with spigot-and-socket collars every 1.5 m;
* iron ear brackets (band + stand-off pin + wall plate) at every collar;
* a straight run down the face of a corner pilaster (clear of the plinth, which projects only
  2 cm past the pilaster) and a shoe discharging onto a cast-iron gully grate.

Frame: the pilaster face is on +X (0.12 m behind the pipe axis), the outlet is 0.325 m toward
-X under the gutter. Geometry is shifted so the bounding box is centred: the pipe axis sits at
local x = +0.1325; origin bottom-centre (underside of the grate).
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

from blender_lib.craft_kit import add_lathe_axis, add_rod, add_rounded_box, add_sweep  # noqa: E402
from blender_lib.geo_primitives import build_mesh_object  # noqa: E402
from scenes.vintage_old_school.assets._geo_utils import run_build_and_save  # noqa: E402

ASSET_ID = "ext_rain_gutter_downspout"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"

IRON = 0
R = 0.045
OUTLET_X, TOP_Z = -0.325, 6.99
WALL_X = 0.12
X_SHIFT = 0.1325
GRATE_X = -0.235
AXES = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))
PATH = [
    (OUTLET_X, 0.0, TOP_Z),
    (OUTLET_X, 0.0, 6.70),
    (0.0, 0.0, 6.30),
    (0.0, 0.0, 0.30),
    (-0.16, 0.0, 0.08),
]


def _circle(r: float, n: int = 16):
    return [
        (r * math.cos(2 * math.pi * k / n), r * math.sin(2 * math.pi * k / n)) for k in range(n)
    ]


def _collar(bm, z: float) -> None:
    prof = [(R + 0.002, -0.035), (R + 0.008, -0.03), (R + 0.008, 0.03), (R + 0.002, 0.035)]
    add_lathe_axis(bm, prof, origin=(0.0, 0.0, z), segments=16, mat_idx=IRON)


def _bracket(bm, z: float) -> None:
    add_lathe_axis(
        bm,
        [(R + 0.004, -0.015), (R + 0.012, -0.012), (R + 0.012, 0.012), (R + 0.004, 0.015)],
        origin=(0.0, 0.0, z),
        segments=16,
        mat_idx=IRON,
    )
    for sy in (-1.0, 1.0):  # ears bolted together, pin to the wall
        add_rounded_box(
            bm, (0.0, sy * (R + 0.022), z), AXES, (0.012, 0.024, 0.028), radius=0.003, mat_idx=IRON
        )
    add_rod(bm, (R + 0.01, 0.0, z), (WALL_X - 0.004, 0.0, z), 0.010, mat_idx=IRON)
    add_rounded_box(
        bm, (WALL_X - 0.004, 0.0, z), AXES, (0.008, 0.07, 0.07), radius=0.003, mat_idx=IRON
    )


def build() -> bpy.types.Object:
    bm = bmesh.new()
    add_sweep(bm, _circle(R), PATH, up=(0.0, 1.0, 0.0), end_ease=0.004, mat_idx=IRON)
    # Outlet flange in the gutter sole.
    add_lathe_axis(
        bm,
        [(0.06, -0.012), (0.06, 0.0), (R + 0.004, 0.004)],
        origin=(OUTLET_X, 0.0, TOP_Z - 0.02),
        segments=16,
        mat_idx=IRON,
    )
    z = 1.5
    while z < 6.2:
        _collar(bm, z + 0.10)
        _bracket(bm, z)
        z += 1.5
    _collar(bm, 0.95)
    # Cast-iron gully grate under the shoe: frame plus bars.
    add_rounded_box(
        bm, (GRATE_X, 0.0, 0.012), AXES, (0.30, 0.30, 0.024), radius=0.004, mat_idx=IRON
    )
    for k in range(-3, 4):
        add_rounded_box(
            bm,
            (GRATE_X + k * 0.038, 0.0, 0.03),
            AXES,
            (0.014, 0.26, 0.014),
            radius=0.003,
            mat_idx=IRON,
        )
    bmesh.ops.translate(bm, verts=list(bm.verts), vec=(X_SHIFT, 0.0, 0.0))
    return build_mesh_object(
        ASSET_ID,
        bm,
        ["SLOT_METAL_IRON"],
        uv_scale=1.0,
        smooth_shading=True,
        add_weighted_normals=True,
        auto_sharp_angle_deg=50.0,
    )


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
