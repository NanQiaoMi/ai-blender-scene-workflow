"""Standalone asset builder: prop_slogan_banner (2.65 x 0.04 x 0.42 m).

Gate 3 rebuild (docs/DETAIL_BUDGET.md): the "团结紧张 严肃活泼" slogan board as a joiner-made
frame instead of four boxes round a slab —

* mitred hardwood frame with an outer bead, flat face and ovolo into the panel rebate;
* astragal slip-bead holding the painted slogan panel (one flat board, lettering decal on
  its -Y face);
* turned fixing rosettes with domed screws: four corners, six on the rails, two on the
  stiles (sized to stay inside the frame face so the board keeps its 2.65 x 0.42 outline).

Single SLOT_WOOD_DESK slot as before. Origin bottom-centre, face toward -Y, wall at +Y.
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
    add_profiled_frame,
    add_rounded_box,
    add_screw_head,
    ease_polygon_corners,
    molding_profile,
)
from blender_lib.geo_primitives import build_mesh_object  # noqa: E402
from scenes.vintage_old_school.assets._geo_utils import run_build_and_save  # noqa: E402

ASSET_ID = "prop_slogan_banner"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"
SLOTS = ["SLOT_WOOD_DESK"]

WX, HZ = 2.65, 0.42
Y_BACK = 0.020
FW, FT = 0.040, 0.034  # frame face width and projection (toward -Y)
X_AXIS, Z_AXIS, Y_AXIS = (1.0, 0.0, 0.0), (0.0, 0.0, 1.0), (0.0, 1.0, 0.0)
TO_VIEWER = (0.0, -1.0, 0.0)


def frame_section() -> list[tuple[float, float]]:
    """s = 0 outer edge -> FW (panel side); t = projection from the wall toward -Y."""
    pts: list[tuple[float, float]] = [(0.0, 0.0), (FW, 0.0), (FW, 0.010)]
    r = 0.008
    for k in range(1, 9):  # ovolo dropping into the panel rebate
        a = (math.pi / 2) * k / 9
        pts.append((FW - r + r * math.cos(a), 0.010 + r * math.sin(a)))
    pts.append((FW - r - 0.003, 0.021))
    for k in range(1, 5):  # small cove onto the flat
        a = (math.pi / 2) * k / 5
        pts.append((FW - r - 0.003 - 0.004 * math.sin(a), 0.021 + 0.004 * (1 - math.cos(a))))
    rb = 0.009
    pts.append((rb + 0.003, FT - 0.001))
    for k in range(0, 9):  # outer half-round bead
        a = (math.pi / 2) * k / 8
        pts.append((rb - rb * math.sin(a), FT - rb + rb * math.cos(a)))
    return ease_polygon_corners(pts, 0.0012)


def rosette_profile() -> list[tuple[float, float]]:
    """Turned boss (r, height toward the viewer): stepped dish, bead, domed centre."""
    pts = [(0.001, 0.0), (0.032, 0.0), (0.033, 0.002), (0.031, 0.004)]
    for k in range(1, 7):  # bead ring
        a = math.pi * k / 7
        pts.append((0.026 + 0.004 * math.cos(a), 0.006 + 0.003 * math.sin(a)))
    pts += [(0.021, 0.006), (0.019, 0.008)]
    for k in range(1, 7):  # domed centre
        a = (math.pi / 2) * k / 7
        pts.append((0.017 * math.cos(a), 0.008 + 0.006 * math.sin(a)))
    pts.append((0.001, 0.014))
    k = 0.58  # fit inside the 0.040 frame face
    return ease_polygon_corners([(r * k, z) for r, z in pts], 0.0006)


def _frame_and_panel(bm) -> None:
    add_profiled_frame(bm, (-WX / 2, Y_BACK, 0.0), X_AXIS, Z_AXIS, WX, HZ, frame_section())
    bead = [(t, s) for s, t in molding_profile("astragal", 0.006, 0.010, samples=8)]
    y_panel = Y_BACK - 0.012
    add_profiled_frame(
        bm,
        (-WX / 2 + FW - 0.003, y_panel, FW - 0.003),
        X_AXIS,
        Z_AXIS,
        WX - 2 * FW + 0.006,
        HZ - 2 * FW + 0.006,
        bead,
    )
    # Painted slogan board seated in the rebate (lettering is the decal on its -Y face).
    add_rounded_box(
        bm,
        (0.0, y_panel + 0.006, HZ / 2),
        (X_AXIS, Z_AXIS, Y_AXIS),
        (WX - 2 * FW + 0.016, HZ - 2 * FW + 0.016, 0.012),
        radius=0.002,
        segments=2,
    )


def _rosettes(bm) -> None:
    y_face = Y_BACK - FT
    spots = [(sx * (WX / 2 - FW / 2), z) for sx in (-1.0, 1.0) for z in (FW / 2, HZ - FW / 2)]
    spots += [(x, z) for x in (-0.66, 0.0, 0.66) for z in (FW / 2, HZ - FW / 2)]  # rail fixings
    spots += [(sx * (WX / 2 - FW / 2), HZ / 2) for sx in (-1.0, 1.0)]  # stile centres
    for x, z in spots:
        # The rosette sits on the flat of the frame face (a little behind the bead crown).
        o = (x, y_face + 0.010, z)
        add_lathe_axis(bm, rosette_profile(), origin=o, axis=TO_VIEWER, segments=28)
        add_screw_head(bm, (x, o[1] - 0.0138, z), TO_VIEWER, 0.0032, segments=12)


def build() -> bpy.types.Object:
    bm = bmesh.new()
    _frame_and_panel(bm)
    _rosettes(bm)
    return build_mesh_object(
        ASSET_ID,
        bm,
        SLOTS,
        uv_scale=1.0,
        smooth_shading=True,
        add_weighted_normals=True,
        auto_sharp_angle_deg=50.0,
    )


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
