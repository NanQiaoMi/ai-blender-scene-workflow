"""Standalone asset builder: ext_facade_corner_pilaster (0.18 x 0.56 x 6.65 m).

Light stone pilaster of the long-block facade grid in refs/04 (Cam_04 element ``pilasters``),
standing on the block-stone plinth (instances sit at z = 0.55) and running up to the eaves:

* rusticated shaft of coursed stone blocks (alternating 0.44 / 0.38 m quoin widths) with eased
  arrises over a recessed core, so the joints read as dark V-lines; projects 0.12 m;
* a plinth block with a half-round torus as the base;
* an ovolo impost band at the floor line, level with the brick bays' belt course;
* an ogee capital returned round both sides under the eaves.

Frame: exterior face -X, back face on the wall at x = +0.06; origin bottom-centre of the shaft.
Instance on a -Y face with rotation +90 deg.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import bmesh  # noqa: E402
import bpy  # noqa: E402

from blender_lib.craft_kit import add_rounded_box, add_sweep, molding_profile  # noqa: E402
from blender_lib.geo_primitives import build_mesh_object  # noqa: E402
from scenes.vintage_old_school.assets._geo_utils import run_build_and_save  # noqa: E402

ASSET_ID = "ext_facade_corner_pilaster"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"

STONE = 0  # SLOT_STUCCO_EXTERIOR (pale stone)
X_BACK, X_FRONT = 0.06, -0.06
HALF_W = 0.22
HEIGHT = 6.65
BASE_H = 0.30
IMPOST_Z = 2.87  # world 3.42 when the instance sits on the 0.55 m plinth
CAP_H = 0.26
COURSE = 0.30
JOINT = 0.010
AXES = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))


def _box(bm, c, size, r=0.010):
    add_rounded_box(bm, c, AXES, size, radius=r, segments=2, mat_idx=STONE)


def _wrap(bm, profile, z: float, grow: float = 0.0) -> None:
    """Moulding swept across the front and returned along both sides to the wall."""
    hw, xf = HALF_W + grow, X_FRONT - grow
    path = [(X_BACK, hw, z), (xf, hw, z), (xf, -hw, z), (X_BACK, -hw, z)]
    add_sweep(bm, profile, path, up=(0.0, 0.0, 1.0), mat_idx=STONE)


def build() -> bpy.types.Object:
    bm = bmesh.new()
    depth = X_BACK - X_FRONT
    xc = 0.5 * (X_BACK + X_FRONT)

    # Recessed core behind the blocks: the joints show it as shadow lines.
    core_z0, core_z1 = BASE_H, HEIGHT - CAP_H
    _box(
        bm,
        (xc + 0.012, 0.0, 0.5 * (core_z0 + core_z1)),
        (depth - 0.024, 2 * HALF_W - 0.03, core_z1 - core_z0),
        0.004,
    )

    # Rusticated shaft blocks, skipping the impost band.
    z, k = BASE_H, 0
    while z < core_z1 - 0.05:
        top = min(z + COURSE, core_z1)
        if not (IMPOST_Z - 0.02 < 0.5 * (z + top) < IMPOST_Z + 0.20):
            w = 2 * HALF_W if k % 2 == 0 else 2 * HALF_W - 0.06
            _box(bm, (xc, 0.0, 0.5 * (z + top)), (depth, w, top - z - JOINT), 0.012)
        z, k = top, k + 1

    # Base: plinth block and torus.
    _box(bm, (xc - 0.01, 0.0, 0.11), (depth + 0.02, 2 * HALF_W + 0.08, 0.22), 0.008)
    _wrap(bm, molding_profile("bead", 0.035, 0.08, samples=10), 0.22)
    # Impost band at the floor line.
    _box(bm, (xc, 0.0, IMPOST_Z + 0.09), (depth, 2 * HALF_W, 0.18), 0.006)
    _wrap(bm, molding_profile("ovolo", 0.030, 0.18, samples=10), IMPOST_Z)
    # Capital under the eaves: neck block, ogee, abacus.
    _box(bm, (xc, 0.0, HEIGHT - CAP_H + 0.04), (depth, 2 * HALF_W, 0.08), 0.006)
    _wrap(bm, molding_profile("ogee", 0.055, 0.14, samples=12), HEIGHT - CAP_H + 0.08)
    _box(bm, (xc - 0.03, 0.0, HEIGHT - 0.02), (depth + 0.06, 2 * HALF_W + 0.12, 0.04), 0.006)

    return build_mesh_object(
        ASSET_ID,
        bm,
        ["SLOT_STUCCO_EXTERIOR"],
        uv_scale=0.8,
        smooth_shading=True,
        add_weighted_normals=True,
        auto_sharp_angle_deg=50.0,
    )


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
