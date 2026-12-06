"""Standalone asset builder: arch_classroom_door_frame (0.24 x 2.40 x 3.60 m).

Conforms to `docs/ARCH_GRID.md`: bay 2.40 m along Y, wall 0.24 m thick along X, 3.60 m
tall; door opening 1.02 m wide (y = -0.51..+0.51), door head at 2.16 m with an open
transom light up to the lintel at 2.68 m.

Gate 3 rebuild (docs/DETAIL_BUDGET.md): the classroom door opening as joinery set into
plastered piers instead of boxes —

* piers and lintel as hand-floated plaster over the painted dado (``_wall_kit``);
* full-depth rebated jamb lining with a planted door stop (the leaf closes against it from
  the room side), a weathered transom bar over the door head;
* moulded architraves on both faces standing on plinth blocks;
* skirting and dado rail on both faces of the piers, picture rail over the lintel.

Built in the wall kit's frame (wall along X, room toward -Y) and turned -90 deg about Z at
the end, so the room face is -X (the classroom side; the corridor is +X).
Slots unchanged: 0 SLOT_WALL_PLASTER, 1 SLOT_DADO_GREEN, 2 SLOT_WOOD_DESK.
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
    add_rounded_box,
    add_sweep,
    ease_polygon_corners,
    molding_profile,
)
from blender_lib.geo_primitives import build_mesh_object  # noqa: E402
from scenes.vintage_old_school.assets._geo_utils import run_build_and_save  # noqa: E402
from scenes.vintage_old_school.assets._wall_kit import (  # noqa: E402
    DADO_H,
    DADO_SKIN,
    add_trim,
    add_wall_body,
    chair_rail_section,
    skirting_section,
)

ASSET_ID = "arch_classroom_door_frame"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"
PLASTER, DADO, WOOD = 0, 1, 2
SLOTS = ["SLOT_WALL_PLASTER", "SLOT_DADO_GREEN", "SLOT_WOOD_DESK"]

BAY, HALF_T, HZ = 2.40, 0.12, 3.60
OPEN_HALF = 0.51
DOOR_H, LINTEL_Z = 2.16, 2.68
ROOM = -1  # kit frame: room toward -Y, turned to world -X at the end
LINING_T = 0.025
ARCH_W, ARCH_D = 0.070, 0.030
PLINTH_H = 0.22
UP = (0.0, 0.0, 1.0)
STEP, DZ = 0.05, 0.03


def _walls(bm) -> None:
    hb = BAY / 2
    kw = {"plaster_idx": PLASTER, "dado_idx": DADO, "step": STEP, "dz": DZ}
    for x0, x1 in ((-hb, -OPEN_HALF), (OPEN_HALF, hb)):  # piers
        add_wall_body(bm, x0, x1, HALF_T, LINTEL_Z, ROOM, phase=0.8, **kw)
    add_wall_body(bm, -hb, hb, HALF_T, HZ, ROOM, z_bottom=LINTEL_Z - 0.004, phase=0.8, **kw)


def lining_section() -> list[tuple[float, float]]:
    """s inward from the reveal, t from the corridor face (+Y) through to the room face.

    The leaf (0.06 thick, centred in the wall) closes from the room side against the stop.
    """
    d = 2 * HALF_T
    stop_a, stop_b = HALF_T - 0.030 - 0.022, HALF_T - 0.030 - 0.002
    pts = [
        (0.0, 0.0),
        (LINING_T, 0.0),
        (LINING_T, stop_a),
        (LINING_T + 0.016, stop_a + 0.002),
        (LINING_T + 0.017, stop_b - 0.002),
        (LINING_T, stop_b),
        (LINING_T, d),
        (0.0, d),
    ]
    return ease_polygon_corners(pts, 0.0018)


def architrave_section() -> list[tuple[float, float]]:
    """s = 0 outer edge -> ARCH_W (opening side); t = projection off the wall face."""
    pts = [(0.0, 0.0), (ARCH_W, 0.0), (ARCH_W, 0.014)]
    for k in range(1, 8):  # quirked bead on the opening edge
        a = (math.pi / 2) * k / 8
        pts.append((ARCH_W - 0.009 + 0.009 * math.cos(a), 0.014 + 0.009 * math.sin(a)))
    pts += [(ARCH_W - 0.016, 0.022), (0.030, ARCH_D - 0.004)]
    for k in range(1, 8):  # ogee to the back band
        u = k / 8
        pts.append(
            (0.030 - 0.014 * u, ARCH_D - 0.004 + 0.004 * (0.5 - 0.5 * math.cos(math.pi * u)))
        )
    for k in range(0, 6):  # rounded back band
        a = (math.pi / 2) * k / 5
        pts.append((0.007 - 0.007 * math.sin(a), ARCH_D - 0.007 + 0.007 * math.cos(a)))
    return ease_polygon_corners(pts, 0.0008)


def transom_section() -> list[tuple[float, float]]:
    """Path +X, up Z: s -> -Y (room), t = height. Weathered top, rebate for the leaf head."""
    h = 0.060
    pts = [
        (-HALF_T, 0.0),
        (-0.050, 0.0),
        (-0.050, -0.012),
        (-0.032, -0.012),
        (-0.032, 0.0),
        (HALF_T, 0.0),
        (HALF_T, h - 0.012),
    ]
    for k in range(1, 6):  # rounded nose on the room side; top falls toward the corridor
        a = (math.pi / 2) * k / 6
        pts.append((HALF_T - 0.012 * math.sin(a), h - 0.012 + 0.012 * (1 - math.cos(a))))
    pts += [(-HALF_T + 0.010, h + 0.004), (-HALF_T, h - 0.006)]
    return ease_polygon_corners(pts, 0.0015)


def _architrave(bm, face: int) -> None:
    """Three-sided casing standing on plinth blocks; face = -1 room side, +1 corridor side."""
    yf = face * (HALF_T + DADO_SKIN - 0.001)
    xo, zo = OPEN_HALF + ARCH_W, LINTEL_Z + ARCH_W
    left = [(-xo, yf, PLINTH_H), (-xo, yf, zo)]
    right = [(xo, yf, zo), (xo, yf, PLINTH_H)]
    # up = -Y: clockwise from the left keeps s pointing into the opening; up = +Y mirrors s,
    # so the corridor casing runs the other way round.
    path = left + right if face < 0 else right[::-1] + left[::-1]
    add_sweep(bm, architrave_section(), path, up=(0.0, float(face), 0.0), mat_idx=WOOD)
    for sx in (-1.0, 1.0):
        add_rounded_box(
            bm,
            (sx * (OPEN_HALF + ARCH_W / 2), yf + face * (ARCH_D + 0.006) / 2, PLINTH_H / 2),
            ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), UP),
            (ARCH_W + 0.008, ARCH_D + 0.006, PLINTH_H),
            radius=0.003,
            segments=2,
            mat_idx=WOOD,
        )


def _joinery(bm) -> None:
    # Jamb + head lining: up = -Y, clockwise path -> s into the opening, t toward the room.
    y0 = HALF_T
    path = [
        (-OPEN_HALF, y0, 0.0),
        (-OPEN_HALF, y0, LINTEL_Z),
        (OPEN_HALF, y0, LINTEL_Z),
        (OPEN_HALF, y0, 0.0),
    ]
    add_sweep(bm, lining_section(), path, up=(0.0, -1.0, 0.0), mat_idx=WOOD)
    xi = OPEN_HALF - LINING_T + 0.001
    xs = [-xi + 2 * xi * k / 8 for k in range(9)]
    add_sweep(bm, transom_section(), [(x, 0.0, DOOR_H) for x in xs], up=UP, mat_idx=WOOD)
    for face in (-1, 1):
        _architrave(bm, face)


def _trims(bm) -> None:
    hb = BAY / 2
    for face in (-1, 1):
        yf = face * (HALF_T + DADO_SKIN)
        for x0, x1 in ((-hb, -OPEN_HALF - ARCH_W - 0.004), (OPEN_HALF + ARCH_W + 0.004, hb)):
            add_trim(bm, skirting_section(), x0, x1, yf, 0.0, face, mat_idx=DADO)
            add_trim(bm, chair_rail_section(), x0, x1, yf, DADO_H - 0.030, face, mat_idx=DADO)
        add_trim(
            bm,
            molding_profile("ovolo", 0.016, 0.030, samples=6),
            -hb,
            hb,
            face * HALF_T,
            3.05,
            face,
            mat_idx=PLASTER,
        )


def _turn_to_world(bm) -> None:
    """Kit frame (wall along X, room -Y) -> world (wall along Y, room -X): -90 deg about Z."""
    for v in bm.verts:
        x, y, z = v.co
        v.co = (y, -x, z)


def build() -> bpy.types.Object:
    bm = bmesh.new()
    _walls(bm)
    _joinery(bm)
    _trims(bm)
    _turn_to_world(bm)
    return build_mesh_object(
        ASSET_ID,
        bm,
        SLOTS,
        uv_scale=0.6,
        smooth_shading=True,
        add_weighted_normals=True,
        auto_sharp_angle_deg=50.0,
    )


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
