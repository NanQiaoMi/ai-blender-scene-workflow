"""Standalone asset builder: furn_teacher_lectern (2.00 x 0.68 x 1.04 m).

Gate 3 exemplar (docs/DETAIL_BUDGET.md): a panelled joiner's lectern, not stacked boxes —
moulded plinth, mitred ogee skirting, frame-and-panel carcass (ovolo-stuck frames round
raised fielded panels) on all four sides, engaged turned columns at the front corners, an
astragal under a thumbnail-edged top, an ovolo book-stop with turned finials, and two moulded
drawers with turned pulls. The 2 m width matches the long teacher's bench in refs/01 (Cam_01).

Drawers and pivot follow the manifest: PIVOT_DRAWER_LECTERN at (0, -0.25, 0.86) is the drawer
row's centre; drawer fronts are on the -Y face.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import math  # noqa: E402

import bmesh  # noqa: E402
import bpy  # noqa: E402

from blender_lib.craft_kit import (  # noqa: E402
    add_lathe_axis,
    add_loft,
    add_oriented_box,
    add_profiled_frame,
    add_sweep,
    dome_profile,
    ease_polygon_corners,
    molding_profile,
    profiled_slab_rings,
    rounded_rect_profile,
    turned_profile,
)
from blender_lib.geo_primitives import add_pivot_empty, build_mesh_object  # noqa: E402
from scenes.vintage_old_school.assets._geo_utils import run_build_and_save  # noqa: E402

ASSET_ID = "furn_teacher_lectern"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"

WOOD = 0
WX, DY, HZ = 2.00, 0.68, 1.04
BODY_W, BODY_D = 1.90, 0.58
DRAWER_XS = (-0.46, 0.46)  # drawer centres along the front frieze
PLINTH_H = 0.08
TOP_Z, TOP_T = 0.962, 0.040
FRAME_W, FRAME_T = 0.065, 0.018


def frame_section(fw: float = FRAME_W) -> list[tuple[float, float]]:
    """Frame stile: s = 0 outer edge -> fw (panel side); t = projection off the carcass."""
    pts = [(0.0, 0.0), (fw, 0.0), (fw, 0.006)]
    r, n = min(0.012, fw * 0.3), 10
    for k in range(1, n):  # ovolo sticking on the panel edge
        a = (math.pi / 2) * k / n
        pts.append((fw - r + r * math.cos(a), 0.006 + r * math.sin(a)))
    pts += [(fw - r, FRAME_T), (0.0, FRAME_T)]
    return ease_polygon_corners(pts, 0.0015)


def _panel(bm, center, axes, w: float, h: float) -> None:
    """Raised fielded panel lofted in one piece: thin tongue, sloped bevel, flat field."""
    a, b, n = axes
    # (inset from the panel edge, offset along the face normal) for each loft ring; the
    # raised-field bevel is ~50 mm on a full panel and scales down on narrow frieze panels.
    bev = min(0.05, 0.22 * min(w, h))
    steps = (
        (0.0, -0.004),
        (0.0, 0.004),
        (0.004, 0.006),
        (0.004 + bev, 0.014),
        (0.007 + bev, 0.017),
        (0.010 + bev, 0.018),
    )
    rings = []
    for inset, off in steps:
        prof = rounded_rect_profile(w - 2 * inset, h - 2 * inset, 0.003, segments=2)
        rings.append(
            [tuple(center[i] + a[i] * u + b[i] * v + n[i] * off for i in range(3)) for u, v in prof]
        )
    add_loft(bm, rings, cap=True, mat_idx=WOOD)


def _framed_face(bm, origin, a, b, n, width: float, height: float, fw: float = FRAME_W) -> None:
    """Mitred ovolo frame (up = a x b = n) with a fielded panel in its opening."""
    add_profiled_frame(bm, origin, a, b, width, height, frame_section(fw), mat_idx=WOOD)
    c = tuple(origin[i] + a[i] * width * 0.5 + b[i] * height * 0.5 for i in range(3))
    _panel(bm, c, (a, b, n), width - 2 * fw + 0.01, height - 2 * fw + 0.01)


def _ring_path(w: float, d: float, z: float) -> list[tuple[float, float, float]]:
    """Counter-clockwise (seen from above) so profile depth s points out of the carcass."""
    return [(-w / 2, -d / 2, z), (w / 2, -d / 2, z), (w / 2, d / 2, z), (-w / 2, d / 2, z)]


def _drawer(bm, cx: float, hy: float, dw: float, dh: float, dz: float, pull) -> None:
    """One drawer front centred at x = cx: cock-bead surround, eased front, two turned pulls."""
    xs, up = (1, 0, 0), (0.0, 0.0, 1.0)
    add_profiled_frame(
        bm,
        (cx - dw / 2 - 0.012, -hy, dz - dh / 2 - 0.012),
        xs,
        up,
        dw + 0.024,
        dh + 0.024,
        molding_profile("bead", 0.012, 0.010, samples=6),
        mat_idx=WOOD,
    )
    add_oriented_box(
        bm,
        (cx, -hy - 0.010, dz),
        (xs, (0, 1, 0), up),
        (dw, 0.020, dh),
        bevel=0.005,
        bevel_segments=3,
        mat_idx=WOOD,
    )
    for px in (-0.18, 0.18):
        add_lathe_axis(
            bm,
            pull,
            origin=(cx + px, -hy - 0.020, dz),
            axis=(0.0, -1.0, 0.0),
            segments=20,
            mat_idx=WOOD,
        )
        add_lathe_axis(
            bm,
            dome_profile(0.0035, 0.002, samples=3),
            origin=(cx + px, -hy - 0.054, dz),
            axis=(0.0, -1.0, 0.0),
            segments=12,
            mat_idx=WOOD,
        )


def build() -> bpy.types.Object:
    bm = bmesh.new()
    hx, hy = BODY_W * 0.5, BODY_D * 0.5

    # --- Plinth: eased slab, set back from the carcass, ogee skirting on top -------------
    add_loft(
        bm,
        profiled_slab_rings(
            (0.0, 0.0),
            0.0,
            (BODY_W + 0.02, BODY_D + 0.02),
            edge=((0.006, 0.0), (0.0, 0.008), (0.0, PLINTH_H - 0.006), (0.004, PLINTH_H)),
            corner_r=0.004,
            corner_segments=2,
        ),
        mat_idx=WOOD,
    )
    add_sweep(
        bm,
        molding_profile("ogee", 0.024, 0.075, samples=12),
        _ring_path(BODY_W, BODY_D, PLINTH_H),
        up=(0.0, 0.0, 1.0),
        closed_path=True,
        mat_idx=WOOD,
    )

    # --- Carcass core (eased) ------------------------------------------------------------
    add_loft(
        bm,
        profiled_slab_rings(
            (0.0, 0.0),
            PLINTH_H,
            (BODY_W, BODY_D),
            edge=(
                (0.003, 0.0),
                (0.0, 0.004),
                (0.0, TOP_Z - PLINTH_H - 0.004),
                (0.003, TOP_Z - PLINTH_H),
            ),
            corner_r=0.004,
            corner_segments=2,
        ),
        mat_idx=WOOD,
    )

    # --- Frame-and-panel faces ------------------------------------------------------------
    z0, fh = PLINTH_H + 0.085, 0.53  # lower panels (above the skirting)
    xs, ys = (1, 0, 0), (0, 1, 0)
    up = (0.0, 0.0, 1.0)
    half = BODY_W * 0.5 - 0.075
    for x0 in (-hx + 0.05, 0.05 - 0.025):  # front (-Y): two panels flanking the centre
        _framed_face(bm, (x0, -hy, z0), xs, up, (0, -1, 0), half, fh)
    for x0 in (hx - 0.05, 0.025 - 0.05):  # back (+Y, teacher side): mirrored order
        _framed_face(bm, (x0, hy, z0), (-1, 0, 0), up, (0, 1, 0), half, fh)
    side_w = BODY_D - 0.10
    _framed_face(bm, (hx, -hy + 0.05, z0), ys, up, (1, 0, 0), side_w, fh)
    _framed_face(bm, (-hx, hy - 0.05, z0), (0, -1, 0), up, (-1, 0, 0), side_w, fh)
    # Upper frieze panels on the sides and back (drawer occupies the front frieze).
    fz0, ffh = z0 + fh + 0.03, 0.15
    _framed_face(bm, (hx, -hy + 0.05, fz0), ys, up, (1, 0, 0), side_w, ffh, fw=0.035)
    _framed_face(bm, (-hx, hy - 0.05, fz0), (0, -1, 0), up, (-1, 0, 0), side_w, ffh, fw=0.035)
    _framed_face(bm, (hx - 0.05, hy, fz0), (-1, 0, 0), up, (0, 1, 0), BODY_W - 0.10, ffh, fw=0.035)

    # --- Drawers on the -Y face: moulded fronts, cock-bead surrounds, turned pulls -------
    dw, dh, dz = 0.66, 0.13, 0.86
    pull = turned_profile(0.034, 0.017, 0.007, beads=(), samples=16, end_r_frac=0.6)
    for cx in DRAWER_XS:
        _drawer(bm, cx, hy, dw, dh, dz, pull)

    # --- Engaged turned columns at the four corners ----------------------------------------
    col_h = TOP_Z - PLINTH_H - 0.095
    col = turned_profile(col_h, 0.024, 0.017, beads=(0.08, 0.5, 0.92), bead_r=0.004, samples=48)
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            add_lathe_axis(
                bm,
                col,
                origin=(sx * (hx + 0.004), sy * (hy + 0.004), PLINTH_H + 0.085),
                axis=(0.0, 0.0, 1.0),
                segments=20,
                mat_idx=WOOD,
            )

    # --- Astragal under the top, thumbnail-edged top, ovolo book-stop with finials --------
    add_sweep(
        bm,
        molding_profile("astragal", 0.016, 0.030, samples=8),
        _ring_path(BODY_W, BODY_D, TOP_Z - 0.032),
        up=(0.0, 0.0, 1.0),
        closed_path=True,
        mat_idx=WOOD,
    )
    add_loft(
        bm,
        profiled_slab_rings(
            (0.0, 0.0),
            TOP_Z,
            (WX, DY),
            edge=((0.010, 0.0), (0.002, 0.006), (0.0, 0.016), (0.0, TOP_T - 0.008), (0.004, TOP_T)),
            corner_r=0.022,
            corner_segments=4,
        ),
        mat_idx=WOOD,
    )
    stop_y, stop_z = -DY * 0.5 + 0.020, TOP_Z + TOP_T
    add_sweep(
        bm,
        molding_profile("ovolo", 0.022, HZ - stop_z, samples=10),
        [(-WX / 2 + 0.05, stop_y + 0.011, stop_z), (WX / 2 - 0.05, stop_y + 0.011, stop_z)],
        up=(0.0, 0.0, 1.0),
        end_ease=0.003,
        mat_idx=WOOD,
    )
    finial = turned_profile(HZ - stop_z + 0.012, 0.012, 0.006, beads=(0.5,), samples=16)
    for sx in (-1.0, 1.0):
        add_lathe_axis(
            bm,
            finial,
            origin=(sx * (WX / 2 - 0.035), stop_y, stop_z),
            axis=(0.0, 0.0, 1.0),
            segments=16,
            mat_idx=WOOD,
        )

    obj = build_mesh_object(
        ASSET_ID,
        bm,
        ["SLOT_WOOD_DESK"],
        uv_scale=1.0,
        smooth_shading=True,
        add_weighted_normals=True,
        auto_sharp_angle_deg=50.0,
    )
    add_pivot_empty("PIVOT_DRAWER_LECTERN", (0.0, -0.25, 0.86), parent=obj)
    return obj


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
