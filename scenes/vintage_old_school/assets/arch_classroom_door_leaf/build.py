"""Standalone asset builder: arch_classroom_door_leaf (0.06 x 0.96 x 2.12 m).

Gate 3 rebuild (docs/DETAIL_BUDGET.md): the green classroom door as a joiner's
frame-and-panel leaf instead of slabs and box handles —

* stiles and top / bottom rails with ovolo sticking on both faces, a moulded lock rail and a
  centre muntin;
* two raised-and-fielded panels below (fielded on both faces);
* a four-light glazed upper half: cross glazing bars, rippled cylinder-glass panes held by
  bevelled beads on the room face;
* lock furniture on both faces (long backplate, rose, cranked lever, keyhole escutcheon) and
  three butt-hinge knuckles on the hinge edge.

Slots: 0 SLOT_WOOD_DESK, 1 SLOT_GLASS_CLEAR, 2 SLOT_METAL_IRON (new: the hardware; the
project has no brass slot, the material list's ``metal_aged_brass`` binds to it).
Origin bottom-centre, faces ±X (room -X), hinge edge at y = -0.48 (``PIVOT_DOOR_HINGE``).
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
    add_profiled_frame,
    add_rod,
    add_rounded_box,
    add_sweep,
    ease_polygon_corners,
    rr_lathe_rings,
)
from blender_lib.geo_primitives import add_pivot_empty, build_mesh_object  # noqa: E402
from scenes.vintage_old_school.assets._geo_utils import run_build_and_save  # noqa: E402
from scenes.vintage_old_school.assets.arch_casement_window_sash.build import (  # noqa: E402
    add_cylinder_glass,
)

ASSET_ID = "arch_classroom_door_leaf"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"
WOOD, GLASS, IRON = 0, 1, 2
SLOTS = ["SLOT_WOOD_DESK", "SLOT_GLASS_CLEAR", "SLOT_METAL_IRON"]

WX, DY, HZ = 0.06, 0.96, 2.12
HT = WX / 2  # half thickness
HY = DY / 2
STILE = 0.11
LOCK_Z, LOCK_H = 1.02, 0.07  # lock rail centre / half height
MUNTIN = 0.032  # half width of the lower centre muntin
BAR = 0.013  # half width of the glazing bars
X_AXIS, Y_AXIS, Z_AXIS = (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)
TO_ROOM = (-1.0, 0.0, 0.0)
HANDLE_Y = HY - STILE / 2


def _round_over(s_edge: float, r: float) -> tuple[list, list]:
    """Rounded arrises at the opening edge: (room-face arc, corridor-face arc), bottom to top."""
    q = [math.pi / 2 * k / 8 for k in range(9)]
    low = [(s_edge - r + r * math.sin(a), -HT + r - r * math.cos(a)) for a in q]
    high = [(s_edge - r + r * math.cos(a), HT - r + r * math.sin(a)) for a in q]
    return low, high


def stile_section() -> list[tuple[float, float]]:
    """s = 0 outer edge -> STILE (opening side); t = x, -HT (room) .. +HT (corridor)."""
    low, high = _round_over(STILE, 0.009)
    pts = [
        (0.0, -HT + 0.003),
        (0.003, -HT),
        *low,
        (STILE, -0.008),
        (STILE - 0.003, -0.004),
        (STILE - 0.003, 0.004),
        (STILE, 0.008),
        *high,
        (0.003, HT),
        (0.0, HT - 0.003),
    ]
    return ease_polygon_corners(pts, 0.0008)


def rail_section(h: float) -> list[tuple[float, float]]:
    """Rail / muntin centred on s = 0 (half width h), rounded over on both edges and faces."""
    low, high = _round_over(h, 0.009)
    right = [*low, (h, -0.008), (h - 0.003, -0.004), (h - 0.003, 0.004), (h, 0.008), *high]
    left = [(-s, t) for s, t in reversed(right)]
    return ease_polygon_corners(right + left, 0.0008)


def bar_section() -> list[tuple[float, float]]:
    """Glazing bar centred on s = 0 with a lamb's-tongue nose on both faces."""
    right = [
        (0.003, -0.022),
        (BAR * 0.55, -0.020),
        (BAR * 0.85, -0.015),
        (BAR, -0.008),
        (BAR, 0.008),
        (BAR * 0.85, 0.015),
        (BAR * 0.55, 0.020),
        (0.003, 0.022),
    ]
    left = [(-s, t) for s, t in reversed(right)]
    return ease_polygon_corners(right + left, 0.0006)


def _raised_panel(bm, cy: float, cz: float, hy: float, hz: float) -> None:
    """Panel fielded on both faces, tongue in the frame groove; plan (x, y) -> (Y, Z)."""
    prof = [
        (0.045, -0.012),
        (0.040, -0.0125),
        (0.030, -0.011),
        (0.006, -0.0045),
        (-0.005, -0.004),
        (-0.006, 0.0),
        (-0.005, 0.004),
        (0.006, 0.0045),
        (0.030, 0.011),
        (0.040, 0.0125),
        (0.045, 0.012),
    ]
    rings = rr_lathe_rings(prof, hy, hz, 0.012, center=(cy, cz, 0.0), corner_segments=3)
    add_loft(bm, [[(d, x, y) for x, y, d in ring] for ring in rings], mat_idx=WOOD)


def _frame(bm) -> None:
    # up = Y x Z = +X: t runs from the room face (-X) to the corridor face.
    add_profiled_frame(bm, (0.0, -HY, 0.0), Y_AXIS, Z_AXIS, DY, HZ, stile_section(), mat_idx=WOOD)
    yi = HY - STILE + 0.006
    # Lock rail: path +Y, up +X -> s = -Z (symmetric section).
    add_sweep(
        bm, rail_section(LOCK_H), [(0.0, -yi, LOCK_Z), (0.0, yi, LOCK_Z)], up=X_AXIS, mat_idx=WOOD
    )
    z0, z1 = STILE - 0.006, LOCK_Z - LOCK_H + 0.006
    add_sweep(bm, rail_section(MUNTIN), [(0.0, 0.0, z0), (0.0, 0.0, z1)], up=X_AXIS, mat_idx=WOOD)
    zc, hz = (STILE + LOCK_Z - LOCK_H) / 2, (LOCK_Z - LOCK_H - STILE) / 2
    hy = (HY - STILE - MUNTIN) / 2
    for sy in (-1.0, 1.0):
        _raised_panel(bm, sy * (MUNTIN + hy), zc, hy + 0.004, hz + 0.004)


def _glazing(bm) -> None:
    za, zb = LOCK_Z + LOCK_H, HZ - STILE
    ya = HY - STILE
    zm = (za + zb) / 2
    add_sweep(
        bm, bar_section(), [(0.0, 0.0, za - 0.004), (0.0, 0.0, zb + 0.004)], up=X_AXIS, mat_idx=WOOD
    )
    add_sweep(
        bm, bar_section(), [(0.0, -ya - 0.004, zm), (0.0, ya + 0.004, zm)], up=X_AXIS, mat_idx=WOOD
    )
    bead = ease_polygon_corners([(0.0, 0.0), (0.012, 0.0), (0.003, 0.011), (0.0, 0.011)], 0.0006)
    for i, (y0, y1) in enumerate(((-ya, -BAR), (BAR, ya))):
        for j, (z0, z1) in enumerate(((za, zm - BAR), (zm + BAR, zb))):
            add_cylinder_glass(
                bm,
                -0.002,
                y0 - 0.005,
                y1 + 0.003,
                z0 - 0.005,
                z1 + 0.003,
                seed=3 + 5 * i + 11 * j,
                nu=10,
                nv=12,
            )
            # Bead on the room face: up = Z x Y = -X, so t rises toward the room.
            add_profiled_frame(
                bm, (-0.0045, y0, z0), Z_AXIS, Y_AXIS, z1 - z0, y1 - y0, bead, mat_idx=WOOD
            )


def lever_profile() -> list[tuple[float, float]]:
    """Rose + neck of the lever, turned along the face normal (r, height off the face)."""
    pts = [
        (0.001, 0.0),
        (0.024, 0.0),
        (0.0245, 0.002),
        (0.020, 0.005),
        (0.010, 0.007),
        (0.008, 0.012),
        (0.009, 0.040),
        (0.0075, 0.050),
        (0.001, 0.051),
    ]
    return ease_polygon_corners(pts, 0.0006)


def _hardware(bm) -> None:
    for face in (-1.0, 1.0):
        xf = face * HT
        n = (face, 0.0, 0.0)
        add_rounded_box(
            bm,
            (xf + face * 0.002, HANDLE_Y, LOCK_Z - 0.035),
            (X_AXIS, Y_AXIS, Z_AXIS),
            (0.004, 0.048, 0.230),
            radius=0.0015,
            segments=2,
            mat_idx=IRON,
        )
        add_lathe_axis(
            bm,
            lever_profile(),
            origin=(xf + face * 0.004, HANDLE_Y, LOCK_Z),
            axis=n,
            segments=16,
            mat_idx=IRON,
        )
        # Cranked lever toward the hinge side, ending in a rounded grip.
        xl = xf + face * 0.050
        add_rod(
            bm,
            (xl, HANDLE_Y, LOCK_Z),
            (xl, HANDLE_Y - 0.075, LOCK_Z - 0.006),
            0.0075,
            segments=12,
            end_ease=0.0025,
            mat_idx=IRON,
        )
        add_rod(
            bm,
            (xl, HANDLE_Y - 0.073, LOCK_Z - 0.006),
            (xl, HANDLE_Y - 0.120, LOCK_Z - 0.016),
            0.0085,
            segments=12,
            end_ease=0.004,
            mat_idx=IRON,
        )
        esc = ease_polygon_corners(
            [
                (0.001, 0.0),
                (0.011, 0.0),
                (0.0115, 0.0012),
                (0.009, 0.003),
                (0.003, 0.0034),
                (0.0025, 0.002),
                (0.001, 0.002),
            ],
            0.0004,
        )
        add_lathe_axis(
            bm,
            esc,
            origin=(xf + face * 0.004, HANDLE_Y, LOCK_Z - 0.105),
            axis=n,
            segments=14,
            mat_idx=IRON,
        )
    # Butt-hinge knuckles on the room face of the hinge edge.
    for zc in (0.25, 1.06, HZ - 0.25):
        add_rod(
            bm,
            (-HT - 0.004, -HY + 0.004, zc - 0.050),
            (-HT - 0.004, -HY + 0.004, zc + 0.050),
            0.0065,
            segments=12,
            end_ease=0.002,
            mat_idx=IRON,
        )
        for sz in (-1.0, 1.0):  # turned finials on the pin
            add_lathe_axis(
                bm,
                [(0.001, 0.0), (0.0055, 0.0), (0.006, 0.002), (0.003, 0.005), (0.001, 0.0055)],
                origin=(-HT - 0.004, -HY + 0.004, zc + sz * 0.050),
                axis=(0.0, 0.0, sz),
                segments=10,
                mat_idx=IRON,
            )


def build() -> bpy.types.Object:
    bm = bmesh.new()
    _frame(bm)
    _glazing(bm)
    _hardware(bm)
    obj = build_mesh_object(
        ASSET_ID,
        bm,
        SLOTS,
        uv_scale=1.0,
        smooth_shading=True,
        add_weighted_normals=True,
        auto_sharp_angle_deg=50.0,
    )
    add_pivot_empty("PIVOT_DOOR_HINGE", (0.0, -HY, 1.06), parent=obj)
    return obj


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
