"""Standalone asset builder: ext_entrance_door (0.34 x 2.40 x 3.60 m).

The main entrance bay behind the portico in refs/04 (Cam_04 element ``entrance_door``): one
2.4 m storey bay of laid Flemish-bond brickwork with a 1.50 x 2.55 m door opening whose sill is
the raised lobby floor (z = 0.40, the top of the entrance landing), and in it:

* a stone threshold, a stepped stone architrave with an inner bead round the jambs and head,
  plinth blocks at the jamb feet, a tapered keystone and an ogee hood moulding above;
* a green timber door frame set 10 cm back so the reveal reads, a transom, a three-light fixed
  fanlight;
* two half-glazed leaves: stiles and rails, fielded lower panels, 2 x 3 glazing bars above the
  lock rail, iron pull handles and kick plates; a dark lobby backing behind the glass;
* the ogee belt course that caps the storey, continuous with the window bays.

Same frame as the wall bays: wall along Y, exterior face -X (x = -0.12), origin bottom-centre.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import bmesh  # noqa: E402
import bpy  # noqa: E402

from blender_lib.craft_kit import (  # noqa: E402
    add_profiled_frame,
    add_rod,
    add_rounded_box,
    add_sweep,
    ease_polygon_corners,
    molding_profile,
)
from blender_lib.geo_primitives import build_mesh_object  # noqa: E402
from scenes.vintage_old_school.assets._facade_kit import (  # noqa: E402
    BELT_H,
    FACE_X,
    STOREY_H,
    add_belt_course,
    add_brick_field,
    add_keystone,
    stone_run,
)
from scenes.vintage_old_school.assets._geo_utils import run_build_and_save  # noqa: E402

ASSET_ID = "ext_entrance_door"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"

BRICK, STONE, FRAME, GLASS, IRON, ROOM = range(6)
BAY = 2.40
OPEN_W, Z0, Z1 = 1.50, 0.40, 2.95  # door opening; Z0 = lobby floor = landing top
SURROUND_W = 0.14  # outer edge 0.89 clears the 0.56 pilasters at +-1.2
X_FRAME = FACE_X + 0.10  # door frame front: 10 cm reveal
FRAME_W = 0.07
TRANSOM_Z = Z0 + 2.10
AXES = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))
FRAME_AXES = ((0.0, 1.0, 0.0), (0.0, 0.0, 1.0))  # depth runs +X (into the wall)


def _box(bm, c, size, mat, r=0.004):
    add_rounded_box(bm, c, AXES, size, radius=r, segments=2, mat_idx=mat)


def _architrave_profile() -> list[tuple[float, float]]:
    # (s outward from the opening edge, t proud of the wall face): bead on the opening arris,
    # a sunk fascia, a stepped outer band.
    loop = [
        (0.0, 0.0),
        (SURROUND_W, 0.0),
        (SURROUND_W, 0.030),
        (SURROUND_W - 0.015, 0.042),
        (0.050, 0.042),
        (0.034, 0.058),
        (0.012, 0.058),
        (0.0, 0.046),
    ]
    return ease_polygon_corners(loop, 0.003)


def _stone_dressings(bm) -> None:
    h = OPEN_W * 0.5
    # Threshold through the reveal, nosed past the face.
    _box(bm, (-0.025, 0.0, Z0 - 0.03), (0.25, OPEN_W + 0.10, 0.06), STONE, r=0.008)
    # Architrave round jambs and head (open sweep: s = tangent x up points away from the hole).
    path = [(FACE_X, -h, Z0), (FACE_X, -h, Z1), (FACE_X, h, Z1), (FACE_X, h, Z0)]
    add_sweep(bm, _architrave_profile(), path, up=(-1.0, 0.0, 0.0), mat_idx=STONE)
    for sy in (-1.0, 1.0):  # plinth blocks the architrave stands on
        _box(
            bm,
            (FACE_X - 0.036, sy * (h + SURROUND_W * 0.5), Z0 + 0.16),
            (0.072, SURROUND_W + 0.02, 0.32),
            STONE,
            r=0.006,
        )
    add_keystone(bm, 0.0, Z1 + 0.01, STONE, face_x=FACE_X - 0.05)
    hood = molding_profile("ogee", 0.09, 0.12, samples=12)
    stone_run(
        bm, hood, -h - SURROUND_W - 0.02, h + SURROUND_W + 0.02, Z1 + SURROUND_W, FACE_X, STONE
    )


def _leaf(bm, y0: float, w: float, handle_side: float) -> None:
    """Half-glazed leaf from y0 to y0 + w, front face at the frame rebate."""
    x_f, t = X_FRAME + 0.012, 0.045
    xc = x_f + t * 0.5
    z0, h = Z0 + FRAME_W + 0.004, TRANSOM_Z - 0.03 - (Z0 + FRAME_W + 0.004)
    stile, top_r, lock_r, bot_r = 0.10, 0.10, 0.14, 0.20
    lock_z = z0 + 0.92
    yc = y0 + w * 0.5
    for sy in (y0 + stile * 0.5, y0 + w - stile * 0.5):
        _box(bm, (xc, sy, z0 + h * 0.5), (t, stile, h), FRAME)
    for zc, rh in ((z0 + bot_r * 0.5, bot_r), (lock_z, lock_r), (z0 + h - top_r * 0.5, top_r)):
        _box(bm, (xc, yc, zc), (t, w - 2 * stile + 0.004, rh), FRAME)
    # Fielded lower panel: thin sunk panel with a raised field proud of it.
    pz0, pz1 = z0 + bot_r, lock_z - lock_r * 0.5
    pw = w - 2 * stile
    _box(bm, (xc + 0.006, yc, 0.5 * (pz0 + pz1)), (0.018, pw + 0.004, pz1 - pz0 + 0.004), FRAME)
    _box(
        bm, (xc - 0.004, yc, 0.5 * (pz0 + pz1)), (0.016, pw - 0.09, pz1 - pz0 - 0.09), FRAME, r=0.01
    )
    # Glazed upper part with 2 x 3 glazing bars.
    gz0, gz1 = lock_z + lock_r * 0.5, z0 + h - top_r
    gh = gz1 - gz0
    _box(bm, (xc + 0.008, yc, 0.5 * (gz0 + gz1)), (0.005, pw + 0.01, gh + 0.01), GLASS, r=0.001)
    bx = xc - 0.004
    _box(bm, (bx, yc, 0.5 * (gz0 + gz1)), (0.028, 0.022, gh), FRAME, r=0.003)
    for j in (1, 2):
        _box(bm, (bx, yc, gz0 + gh * j / 3), (0.028, pw, 0.022), FRAME, r=0.003)
    # Iron pull handle near the meeting stile, kick plate on the bottom rail.
    hy = y0 + (w - stile * 0.5 if handle_side > 0 else stile * 0.5)
    hx = x_f - 0.045
    add_rod(bm, (hx, hy, lock_z - 0.20), (hx, hy, lock_z + 0.25), 0.011, mat_idx=IRON)
    for dz in (-0.17, 0.22):
        add_rod(bm, (x_f, hy, lock_z + dz), (hx, hy, lock_z + dz), 0.008, mat_idx=IRON)
    _box(bm, (x_f - 0.002, yc, z0 + 0.10), (0.004, w - 0.04, 0.16), IRON, r=0.0015)


def _joinery(bm) -> None:
    h = OPEN_W * 0.5
    casing = ease_polygon_corners(
        [(0.0, 0.0), (0.058, 0.0), (0.070, 0.010), (0.070, 0.090), (0.0, 0.090)], 0.002
    )
    add_profiled_frame(bm, (X_FRAME, -h, Z0), *FRAME_AXES, OPEN_W, Z1 - Z0, casing, mat_idx=FRAME)
    in_w = OPEN_W - 2 * FRAME_W
    _box(bm, (X_FRAME + 0.045, 0.0, TRANSOM_Z), (0.09, in_w + 0.01, 0.06), FRAME)
    _box(bm, (X_FRAME - 0.008, 0.0, TRANSOM_Z + 0.022), (0.022, in_w, 0.022), FRAME, r=0.006)
    # Fixed three-light fanlight.
    fz0, fz1 = TRANSOM_Z + 0.03, Z1 - FRAME_W
    fh = fz1 - fz0
    _box(
        bm, (X_FRAME + 0.05, 0.0, 0.5 * (fz0 + fz1)), (0.005, in_w + 0.01, fh + 0.01), GLASS, 0.001
    )
    for k in (-1, 1):
        _box(bm, (X_FRAME + 0.03, k * in_w / 6, 0.5 * (fz0 + fz1)), (0.03, 0.024, fh), FRAME, 0.003)
    # Two leaves meeting in the middle.
    gap = 0.004
    lw = in_w * 0.5 - 1.5 * gap
    _leaf(bm, -in_w * 0.5 + gap, lw, handle_side=1.0)
    _leaf(bm, gap * 0.5, lw, handle_side=-1.0)
    # Dark lobby behind the glass.
    _box(bm, (0.112, 0.0, 0.5 * (Z0 + Z1)), (0.006, OPEN_W, Z1 - Z0), ROOM, r=0.001)


def build() -> bpy.types.Object:
    bm = bmesh.new()
    u0 = (BAY - OPEN_W) * 0.5
    add_brick_field(
        bm,
        -BAY * 0.5,
        BAY,
        STOREY_H - BELT_H + 0.02,
        [(u0, u0 + OPEN_W, Z0, Z1)],
        BRICK,
        STONE,
        seed=41,
    )
    add_belt_course(bm, -BAY * 0.5, BAY * 0.5, STOREY_H, STONE)
    _stone_dressings(bm)
    _joinery(bm)
    return build_mesh_object(
        ASSET_ID,
        bm,
        [
            "SLOT_BRICK_RED",
            "SLOT_STUCCO_EXTERIOR",
            "SLOT_DADO_GREEN",
            "SLOT_GLASS_CLEAR",
            "SLOT_METAL_IRON",
            "SLOT_WALL_PLASTER",
        ],
        uv_scale=0.5,
        smooth_shading=True,
        add_weighted_normals=True,
        auto_sharp_angle_deg=50.0,
    )


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
