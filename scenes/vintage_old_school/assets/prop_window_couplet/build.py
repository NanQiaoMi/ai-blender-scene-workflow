"""Standalone asset builder: prop_window_couplet (0.26 x 0.03 x 0.92 m).

The vertical red-calligraphy paper scroll hung on the pier between the classroom windows in
refs/01 (Cam_01 element ``window_couplet``). Built as a mounted hanging scroll, not a slab:

* paper sheet (child mesh ``prop_window_couplet_Paper``) with a gentle sag and lifted lower
  corners, so the calligraphy decal (lookdev ``window_couplet_decal.png``) lands only on it;
* turned top and bottom rollers with knopped end caps (the bottom roller weights the sheet);
* a cord running from the top roller ends to a domed nail in the wall.

Slots: SLOT_WOOD_DESK on the rollers, cord and nail; SLOT_FABRIC_CURTAIN on the paper (it is
replaced by the decal at lookdev). Origin bottom-centre, face toward -Y, wall at +Y.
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
    add_lathe_axis,
    add_loft,
    add_rod,
    add_screw_head,
    dome_profile,
    turned_profile,
)
from blender_lib.geo_primitives import build_mesh_object  # noqa: E402
from scenes.vintage_old_school.assets._geo_utils import run_build_and_save  # noqa: E402

ASSET_ID = "prop_window_couplet"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"

WX, HZ = 0.26, 0.92
PAPER_W, PAPER_T = 0.22, 0.0015
ROLLER_R = 0.011
Z_BOTTOM_ROLLER = ROLLER_R + 0.002
Z_TOP_ROLLER = 0.80
Y_WALL = 0.014  # the paper hangs this far off the wall (the rollers hold it out)
X_AXIS = (1.0, 0.0, 0.0)
TO_VIEWER = (0.0, -1.0, 0.0)


def _paper_rings(nu: int = 10, nv: int = 24) -> list[list[tuple[float, float, float]]]:
    """Closed thin-sheet cross-sections stacked up the scroll (one ring per height step).

    Each ring is the sheet's outline at height z: front face left-to-right, back face
    right-to-left. The sheet bows slightly off the wall mid-height and its lower corners
    curl forward, the way rolled rice paper relaxes.
    """
    z0, z1 = Z_BOTTOM_ROLLER, Z_TOP_ROLLER
    rings = []
    for j in range(nv + 1):
        v = j / nv
        z = z0 + (z1 - z0) * v
        bow = 0.004 * math.sin(math.pi * v)
        front, back = [], []
        for i in range(nu + 1):
            u = i / nu
            x = -PAPER_W / 2 + PAPER_W * u
            edge = abs(2 * u - 1) ** 3
            curl = 0.006 * edge * max(0.0, 1.0 - v * 4.0)  # bottom corners only
            y = Y_WALL - ROLLER_R - bow - curl
            front.append((x, y, z))
            back.append((x, y + PAPER_T, z))
        rings.append(front + back[::-1])
    return rings


def _roller(bm, z: float) -> None:
    """Turned roller across the scroll with knopped end caps."""
    y = Y_WALL - ROLLER_R
    length = PAPER_W + 0.016
    add_lathe_axis(
        bm,
        turned_profile(length, ROLLER_R, ROLLER_R * 0.86, beads=(), samples=12),
        origin=(-length / 2, y, z),
        axis=X_AXIS,
        segments=16,
    )
    knob = turned_profile(0.018, 0.0135, 0.008, beads=(0.55,), bead_r=0.003, samples=14)
    for sx in (-1.0, 1.0):
        add_lathe_axis(bm, knob, origin=(sx * length / 2, y, z), axis=(sx, 0.0, 0.0), segments=16)
        add_lathe_axis(
            bm,
            dome_profile(0.006, 0.004, samples=3),
            origin=(sx * (length / 2 + 0.018), y, z),
            axis=(sx, 0.0, 0.0),
            segments=12,
        )


def _cord_and_nail(bm) -> None:
    y = Y_WALL - ROLLER_R
    nail = (0.0, Y_WALL - 0.004, HZ - 0.008)
    for sx in (-1.0, 1.0):
        add_rod(bm, (sx * (PAPER_W / 2 + 0.004), y, Z_TOP_ROLLER + 0.006), nail, 0.0016)
    add_screw_head(bm, (0.0, Y_WALL, HZ - 0.008), TO_VIEWER, 0.006, segments=14)


def build() -> bpy.types.Object:
    bm = bmesh.new()
    _roller(bm, Z_TOP_ROLLER)
    _roller(bm, Z_BOTTOM_ROLLER)
    _cord_and_nail(bm)
    obj = build_mesh_object(
        ASSET_ID,
        bm,
        ["SLOT_WOOD_DESK"],
        uv_scale=1.0,
        smooth_shading=True,
        add_weighted_normals=True,
        auto_sharp_angle_deg=50.0,
    )

    bm_paper = bmesh.new()
    add_loft(bm_paper, _paper_rings(), cap=True)
    paper = build_mesh_object(
        f"{ASSET_ID}_Paper", bm_paper, ["SLOT_FABRIC_CURTAIN"], uv_scale=1.0, smooth_shading=True
    )
    paper.parent = obj
    return obj


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
