"""Standalone asset builder: prop_wall_speaker_pa (0.28 x 0.16 x 0.34 m).

Gate 3 rebuild (docs/DETAIL_BUDGET.md): the classroom's 1980s wall-hung broadcast speaker
(广播喇叭) as a cabinet-maker's box instead of tilted slabs —

* a lathed cabinet with radiused corners and a rounded-over back edge;
* a moulded front frame round a gently padded woven baffle cloth (eased all round, so the
  cloth no longer reads as a hard-edged board);
* eight lens-section wooden louvres across the baffle;
* a turned medallion on the cloth, a knurled volume knob on the right cheek;
* two iron hanging brackets with screw heads on the back, and the twin-lead cable rising to
  the ceiling run.

The whole box is canted 10 deg forward off the wall as before. Slots unchanged:
0 SLOT_WOOD_DESK, 1 SLOT_FABRIC_CURTAIN (cloth), 2 SLOT_CONCRETE_AGED (medallion / knob,
remapped to brass), 3 SLOT_METAL_IRON. Origin bottom-centre, front -Y.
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
    add_screw_head,
    add_sweep,
    ease_polygon_corners,
    rounded_rect_profile,
    rr_lathe_rings,
)
from blender_lib.geo_primitives import build_mesh_object  # noqa: E402
from scenes.vintage_old_school.assets._geo_utils import run_build_and_save  # noqa: E402

ASSET_ID = "prop_wall_speaker_pa"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"
WOOD, CLOTH, BRASS, IRON = 0, 1, 2, 3
SLOTS = ["SLOT_WOOD_DESK", "SLOT_FABRIC_CURTAIN", "SLOT_CONCRETE_AGED", "SLOT_METAL_IRON"]

HX, HZ = 0.135, 0.165  # cabinet half width / half height
ZC = 0.172  # cabinet centre height before the cant
Y_FRONT, Y_BACK = -0.066, 0.074
FRAME_W, FRAME_T = 0.024, 0.012
TILT = math.radians(10.0)
TO_FRONT = (0.0, -1.0, 0.0)
CLOTH_T = 0.0042  # half thickness of the padded baffle cloth


def _xz_loft(bm, prof, hx, hz, r, *, mat_idx: int, cx: float = 0.0, cz: float = ZC) -> None:
    """rr-lathe in the X-Z plane: profile ``(inset, y)``; plan (x, y) -> (x, z)."""
    rings = rr_lathe_rings(prof, hx, hz, r, center=(cx, cz, 0.0), corner_segments=4)
    add_loft(bm, [[(x, d, z) for x, z, d in ring] for ring in rings], mat_idx=mat_idx)


def _cabinet(bm) -> None:
    prof = [
        (0.016, Y_BACK),
        (0.006, Y_BACK - 0.002),
        (0.001, Y_BACK - 0.008),
        (0.0, Y_BACK - 0.016),
        (0.0, Y_FRONT + 0.004),
        (0.002, Y_FRONT + 0.001),
        (0.006, Y_FRONT),
    ]
    _xz_loft(bm, prof, HX, HZ, 0.020, mat_idx=WOOD)


def frame_section() -> list[tuple[float, float]]:
    """s = 0 outer edge -> FRAME_W (opening side); t = projection forward (-Y)."""
    pts = [(0.0, 0.0), (FRAME_W, 0.0), (FRAME_W, 0.003)]
    for k in range(1, 8):  # ovolo falling to the cloth
        a = (math.pi / 2) * k / 8
        pts.append((FRAME_W - 0.006 + 0.006 * math.cos(a), 0.003 + 0.006 * math.sin(a)))
    for k in range(0, 7):  # rounded outer arris
        a = (math.pi / 2) * k / 6
        pts.append((0.005 - 0.005 * math.sin(a), FRAME_T - 0.005 + 0.005 * math.cos(a)))
    return ease_polygon_corners(pts, 0.0006)


def louvre_section() -> list[tuple[float, float]]:
    """Path +X, up -Y: s -> -Z ... lens-shaped slat, t forward."""
    pts = []
    for k in range(16):
        a = 2 * math.pi * k / 16
        pts.append((0.0065 * math.cos(a), 0.0045 + 0.0035 * math.sin(a)))
    return pts


def _front(bm) -> None:
    y0 = Y_FRONT + 0.0005
    # up = X x Z = -Y: frame depth forward.
    add_profiled_frame(
        bm,
        (-HX + 0.003, y0, ZC - HZ + 0.003),
        (1.0, 0.0, 0.0),
        (0.0, 0.0, 1.0),
        2 * (HX - 0.003),
        2 * (HZ - 0.003),
        frame_section(),
        mat_idx=WOOD,
    )
    ihx, ihz = HX - 0.003 - FRAME_W + 0.006, HZ - 0.003 - FRAME_W + 0.006
    # Padded cloth: a half-ellipse roll all round, so no edge turns more than ~20 deg.
    cloth = [
        (0.008 * (1 - math.sin(a)), y0 + CLOTH_T * math.cos(a))
        for a in (math.pi * k / 20 for k in range(21))
    ]
    _xz_loft(bm, cloth, ihx, ihz, 0.006, mat_idx=CLOTH)
    xa, xb = -ihx + 0.002, ihx - 0.002
    for i in range(8):
        z = ZC - ihz + 2 * ihz * (i + 0.5) / 8
        if abs(z - ZC) < 0.012:
            continue  # leave the medallion clear
        xs = [xa + (xb - xa) * k / 6 for k in range(7)]
        add_sweep(
            bm,
            louvre_section(),
            [(x, y0 - CLOTH_T, z) for x in xs],
            up=TO_FRONT,
            end_ease=0.002,
            mat_idx=WOOD,
        )
    medal = ease_polygon_corners(
        [
            (0.001, 0.0),
            (0.024, 0.0),
            (0.025, 0.002),
            (0.021, 0.004),
            (0.012, 0.0055),
            (0.011, 0.0035),
            (0.006, 0.0040),
            (0.001, 0.0065),
        ],
        0.0005,
    )
    add_lathe_axis(
        bm,
        medal,
        origin=(0.0, y0 - CLOTH_T + 0.0005, ZC),
        axis=TO_FRONT,
        segments=24,
        mat_idx=BRASS,
    )


def knob_profile() -> list[tuple[float, float]]:
    pts = [(0.001, 0.0), (0.016, 0.0), (0.0165, 0.002), (0.013, 0.004)]
    for k in range(13):  # knurled skirt: alternating radius up the side
        pts.append((0.013 - 0.0008 * (k % 2), 0.004 + 0.012 * k / 12))
    pts += [(0.012, 0.0175), (0.008, 0.019), (0.001, 0.0192)]
    return ease_polygon_corners(pts, 0.0003)


def _hardware(bm) -> None:
    add_lathe_axis(
        bm,
        knob_profile(),
        origin=(HX, -0.010, ZC - 0.060),
        axis=(1.0, 0.0, 0.0),
        segments=24,
        mat_idx=BRASS,
    )
    # Hanging bracket: wall plate at y_wall, arm reaching forward into the cabinet back.
    # Path +X, up Z: s -> -Y (from the wall toward the cabinet), t = height.
    bracket = ease_polygon_corners(
        [(-0.003, 0.0), (0.024, 0.0), (0.024, 0.003), (0.0, 0.003), (0.0, 0.050), (-0.003, 0.050)],
        0.0008,
    )
    y_wall = Y_BACK + 0.024
    for sx in (-0.085, 0.085):
        add_sweep(
            bm,
            bracket,
            [(sx - 0.011, y_wall, ZC + 0.020), (sx + 0.011, y_wall, ZC + 0.020)],
            mat_idx=IRON,
        )
        for dz in (0.034, 0.056):
            add_screw_head(bm, (sx, y_wall, ZC + dz), TO_FRONT, 0.0035, segments=8, mat_idx=IRON)
    # Twin-lead cable: two touching wires leaving the top-back and rising to the ceiling.
    sec = rounded_rect_profile(0.0026, 0.0026, 0.0026, segments=3)
    for dx in (-0.0027, 0.0027):
        x = 0.040 + dx
        path = [
            (x, Y_BACK - 0.010, ZC + HZ - 0.002),
            (x, Y_BACK - 0.004, ZC + HZ + 0.030),
            (x, Y_BACK + 0.006, ZC + HZ + 0.060),
            (x, Y_BACK + 0.010, ZC + HZ + 0.20),
            (x, Y_BACK + 0.010, ZC + HZ + 0.50),
        ]
        add_sweep(bm, sec, path, up=(1.0, 0.0, 0.0), mat_idx=IRON)
    add_rod(
        bm,
        (0.040, Y_BACK - 0.012, ZC + HZ - 0.006),
        (0.040, Y_BACK - 0.008, ZC + HZ + 0.008),
        0.0075,
        segments=12,
        end_ease=0.002,
        mat_idx=IRON,
    )  # rubber grommet


def _cant_forward(bm) -> None:
    """Tip the top 10 deg off the wall (about X), then sit it back on z = 0."""
    c, s = math.cos(TILT), math.sin(TILT)
    for v in bm.verts:
        x, y, z = v.co
        v.co = (x, y * c - z * s, y * s + z * c)
    zmin = min(v.co[2] for v in bm.verts)
    for v in bm.verts:
        x, y, z = v.co
        v.co = (x, y, z - zmin)


def build() -> bpy.types.Object:
    bm = bmesh.new()
    _cabinet(bm)
    _front(bm)
    _hardware(bm)
    _cant_forward(bm)
    return build_mesh_object(
        ASSET_ID,
        bm,
        SLOTS,
        uv_scale=2.5,
        smooth_shading=True,
        add_weighted_normals=True,
        auto_sharp_angle_deg=50.0,
    )


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
