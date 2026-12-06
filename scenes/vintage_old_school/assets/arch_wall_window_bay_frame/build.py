"""Standalone asset builder: arch_wall_window_bay_frame (0.24 x 2.40 x 3.60 m).

Conforms to `docs/ARCH_GRID.md`:
- Structural bay width along Y = 2.40 m, wall thickness along X = 0.24 m, height = 3.60 m.
- True 3D window opening: 1.80 m wide (y = -0.90..+0.90) x 1.80 m tall (z = 0.85..2.65).

Gate 3 rebuild (docs/DETAIL_BUDGET.md): plastered window bay instead of boxes —

* spandrel, piers and lintel as hand-floated plaster over the painted dado (``_wall_kit``);
* rebated timber lining round the reveal, moulded architrave on the room face, transom bar
  between the casements and the hopper light;
* window board with a rounded nosing over a coved apron;
* skirting, dado rail on the piers and picture rail over the lintel.

Built in the wall kit's frame (wall along X, room toward -Y) and turned 90 deg about Z at the
end, so the room face is +X as before. Slots unchanged: 0 SLOT_WALL_PLASTER,
1 SLOT_DADO_GREEN, 2 SLOT_WOOD_DESK.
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
    add_profiled_frame,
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

ASSET_ID = "arch_wall_window_bay_frame"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"
PLASTER, DADO, WOOD = 0, 1, 2
SLOTS = ["SLOT_WALL_PLASTER", "SLOT_DADO_GREEN", "SLOT_WOOD_DESK"]

BAY, HALF_T, HZ = 2.40, 0.12, 3.60
SILL_Z, HEAD_Z = 0.85, 2.65
OPEN_HALF = 0.90
ROOM = -1  # kit frame: room toward -Y, turned to +X at the end
ARCH_W = 0.070
TRANSOM_Z = 2.14
UP = (0.0, 0.0, 1.0)
X_AXIS = (1.0, 0.0, 0.0)
STEP, DZ = 0.05, 0.03


def _walls(bm) -> None:
    hb = BAY / 2
    kw = {"plaster_idx": PLASTER, "dado_idx": DADO, "step": STEP, "dz": DZ}
    add_wall_body(bm, -hb, hb, HALF_T, SILL_Z, ROOM, phase=0.3, **kw)  # spandrel
    for x0, x1 in ((-hb, -OPEN_HALF), (OPEN_HALF, hb)):  # piers
        add_wall_body(bm, x0, x1, HALF_T, HEAD_Z, ROOM, z_bottom=SILL_Z - 0.004, phase=0.3, **kw)
    add_wall_body(bm, -hb, hb, HALF_T, HZ, ROOM, z_bottom=HEAD_Z - 0.004, phase=0.3, **kw)


def lining_section() -> list[tuple[float, float]]:
    """Reveal lining: s inward from the reveal, t through the wall toward the room (-Y)."""
    d = 2 * HALF_T - 0.04
    pts = [
        (0.0, 0.0),
        (0.030, 0.0),
        (0.030, 0.050),
        (0.055, 0.052),  # rebate / stop
        (0.056, 0.070),
        (0.030, 0.072),
        (0.028, d),
        (0.0, d),
    ]
    return ease_polygon_corners(pts, 0.0018)


def architrave_section() -> list[tuple[float, float]]:
    """s = 0 outer edge -> ARCH_W (reveal side); t = projection into the room."""
    pts = [(0.0, 0.0), (ARCH_W, 0.0), (ARCH_W, 0.012)]
    for k in range(1, 8):  # bead on the reveal edge
        a = (math.pi / 2) * k / 8
        pts.append((ARCH_W - 0.008 + 0.008 * math.cos(a), 0.012 + 0.008 * math.sin(a)))
    pts += [(ARCH_W - 0.014, 0.020), (0.026, 0.024)]
    for k in range(1, 8):  # ogee rising to the back band
        u = k / 8
        pts.append((0.026 - 0.012 * u, 0.024 + 0.006 * (0.5 - 0.5 * math.cos(math.pi * u))))
    for k in range(0, 6):  # rounded back band
        a = (math.pi / 2) * k / 5
        pts.append((0.006 - 0.006 * math.sin(a), 0.024 + 0.006 * math.cos(a)))
    return ease_polygon_corners(pts, 0.0008)


def window_board_section() -> list[tuple[float, float]]:
    """Path +X, up Z: s -> -Y (into the room), t = height. Rounded nosing."""
    back, front, t = -0.08, HALF_T + 0.055, 0.035
    pts = [(back, 0.0), (front - 0.018, 0.0)]
    for k in range(9):
        a = -math.pi / 2 + math.pi * k / 8
        pts.append((front - 0.018 + 0.018 * math.cos(a), t / 2 + t / 2 * math.sin(a)))
    pts.append((back, t))
    return ease_polygon_corners(pts, 0.0015)


def transom_section() -> list[tuple[float, float]]:
    """Path +X, up Z: s -> -Y; weathered top falls to the outside (+Y), drip groove under."""
    pts = [
        (-0.055, 0.0),
        (-0.020, 0.0),
        (-0.018, 0.006),
        (-0.012, 0.006),
        (-0.010, 0.0),
        (0.055, 0.0),
        (0.055, 0.058),
    ]
    for k in range(1, 6):
        a = (math.pi / 2) * k / 6
        pts.append((0.055 - 0.010 * math.sin(a), 0.058 + 0.002 * (1 - math.cos(a))))
    pts += [(-0.055, 0.046)]
    return ease_polygon_corners(pts, 0.0015)


def _joinery(bm) -> None:
    # Lining round the reveal: up = cross(X, Z) = -Y, so t runs toward the room.
    add_profiled_frame(
        bm,
        (-OPEN_HALF, HALF_T - 0.02, SILL_Z),
        X_AXIS,
        UP,
        2 * OPEN_HALF,
        HEAD_Z - SILL_Z,
        lining_section(),
        mat_idx=WOOD,
    )
    # Three-sided architrave on the room face, standing on the window board.
    yf = -HALF_T - DADO_SKIN + 0.001
    zb = SILL_Z + 0.035
    xo, zo = OPEN_HALF + ARCH_W, HEAD_Z + ARCH_W
    path = [(-xo, yf, zb), (-xo, yf, zo), (xo, yf, zo), (xo, yf, zb)]
    add_sweep(bm, architrave_section(), path, up=(0.0, -1.0, 0.0), mat_idx=WOOD)
    hw = OPEN_HALF + ARCH_W + 0.030
    xs = [-hw + 2 * hw * k / 12 for k in range(13)]
    add_sweep(
        bm,
        window_board_section(),
        [(x, 0.0, SILL_Z) for x in xs],
        up=UP,
        end_ease=0.004,
        mat_idx=WOOD,
    )
    # Coved apron under the board's nosing.
    add_trim(
        bm,
        molding_profile("cove", 0.020, 0.040, samples=6),
        -hw + 0.030,
        hw - 0.030,
        -HALF_T - DADO_SKIN,
        SILL_Z - 0.040,
        ROOM,
        mat_idx=WOOD,
    )
    xs = [-OPEN_HALF + 2 * OPEN_HALF * k / 8 for k in range(9)]
    add_sweep(bm, transom_section(), [(x, 0.0, TRANSOM_Z) for x in xs], up=UP, mat_idx=WOOD)


def _trims(bm) -> None:
    hb = BAY / 2
    yf = ROOM * (HALF_T + DADO_SKIN)
    add_trim(bm, skirting_section(), -hb, hb, yf, 0.0, ROOM, mat_idx=DADO)
    for x0, x1 in ((-hb, -OPEN_HALF - ARCH_W), (OPEN_HALF + ARCH_W, hb)):
        add_trim(bm, chair_rail_section(), x0, x1, yf, DADO_H - 0.030, ROOM, mat_idx=DADO)
    add_trim(
        bm,
        molding_profile("ovolo", 0.016, 0.030, samples=6),
        -hb,
        hb,
        ROOM * HALF_T,
        3.05,
        ROOM,
        mat_idx=PLASTER,
    )


def _turn_to_world(bm) -> None:
    """Kit frame (wall along X, room -Y) -> world (wall along Y, room +X): +90 deg about Z."""
    for v in bm.verts:
        x, y, z = v.co
        v.co = (-y, x, z)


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
