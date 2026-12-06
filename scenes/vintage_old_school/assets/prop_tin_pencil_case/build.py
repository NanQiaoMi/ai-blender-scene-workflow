"""Standalone asset builder: prop_tin_pencil_case (case 0.21 x 0.08 x 0.035 m,
vignette 0.28 x 0.15).

Gate 3 rebuild (docs/DETAIL_BUDGET.md): a 1980s "红星" pressed-tin pencil box and desk
stationery instead of bevelled boxes and plain cylinders —

* pressed-tin tray with a rolled foot and a stiffening rib, overlapping lid with a rolled
  skirt, raised embossed panel and a raised five-point star, three-knuckle rear hinge on a
  pin (axis = ``PIVOT_PENCIL_LID``), front thumb catch;
* capped fountain pen (钢笔): turned barrel and cap, brass cap ring, sprung clip with ball end;
* bevel-edged wooden 20 cm ruler with a brass edge inlay;
* worn white rubber eraser;
* square ink bottle (墨水瓶) whose shoulder turns into a round neck, knurled screw cap.

Slot order unchanged: 0 green tin, 1 pen / bottle, 2 brass trim, 3 ruler wood, 4 eraser.
Case centred on the origin (bottom at z = 0), props laid out in front as before.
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
    add_blade,
    add_lathe_axis,
    add_loft,
    add_ring,
    add_rod,
    add_rr_lathe,
    add_screw_head,
    add_sweep,
    ease_polygon_corners,
    rounded_rect_profile,
)
from blender_lib.geo_primitives import add_pivot_empty, build_mesh_object  # noqa: E402
from scenes.vintage_old_school.assets._geo_utils import run_build_and_save  # noqa: E402

ASSET_ID = "prop_tin_pencil_case"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"

TIN, PEN, BRASS, WOOD, RUBBER = range(5)
SLOTS = [
    "SLOT_METAL_IRON",
    "SLOT_CHALKBOARD",
    "SLOT_METAL_IRON",
    "SLOT_WOOD_DESK",
    "SLOT_WALL_PLASTER",
]
HX, HY = 0.105, 0.040  # case half size (manifest 0.21 x 0.08)
UP = (0.0, 0.0, 1.0)
HINGE = (0.040, 0.025)  # (y, z) of the lid pivot


def _case(bm) -> None:
    tray = [
        (0.030, 0.0),
        (0.004, 0.0),
        (0.0015, 0.0008),
        (-0.0006, 0.0025),
        (0.0, 0.0045),
        (0.0, 0.0085),
        (-0.0007, 0.0095),
        (0.0, 0.0105),
        (0.0, 0.0225),
        (0.030, 0.0225),
    ]
    add_rr_lathe(bm, tray, HX - 0.0025, HY - 0.0025, 0.007, corner_segments=4, mat_idx=TIN)
    lid = [
        (0.0015, 0.0215),
        (-0.0010, 0.0215),
        (-0.0024, 0.0228),
        (-0.0022, 0.0300),
        (-0.0012, 0.0330),
        (0.0010, 0.0342),
        (0.0050, 0.0345),
        (0.0090, 0.0345),
        (0.0100, 0.0350),
        (0.0112, 0.0352),
        (0.030, 0.0352),
    ]
    add_rr_lathe(bm, lid, HX - 0.0025, HY - 0.0025, 0.007, corner_segments=5, mat_idx=TIN)
    # Raised five-point star embossed on the panel (offset to the left like the print).
    sx, sy, z0 = -0.058, 0.0, 0.0352
    star = []
    for k in range(10):
        a = math.pi / 2 + math.pi * k / 5
        r = 0.011 if k % 2 == 0 else 0.0044
        star.append((r * math.cos(a), r * math.sin(a)))
    rings = []
    for shrink, dz in ((1.0, -0.0004), (1.0, 0.0006), (0.86, 0.0011)):
        rings.append([(sx + shrink * x, sy + shrink * y, z0 + dz) for x, y in star])
    add_loft(bm, rings, mat_idx=BRASS)
    # Three-knuckle hinge on a pin along X; outer knuckles on the tray, centre on the lid.
    y, z = HINGE
    for x0, x1 in ((-0.090, -0.058), (-0.016, 0.016), (0.058, 0.090)):
        add_rod(
            bm,
            (x0, y + 0.0008, z),
            (x1, y + 0.0008, z),
            0.0024,
            segments=12,
            end_ease=0.0006,
            mat_idx=TIN,
        )
    add_rod(
        bm, (-0.0935, y + 0.0008, z), (0.0935, y + 0.0008, z), 0.0009, segments=8, mat_idx=BRASS
    )
    # Front thumb catch folded over the tray lip.
    add_blade(
        bm,
        (0.0, -HY - 0.0012, 0.0300),
        (0.0, -HY - 0.0012, 0.0175),
        [0.016, 0.017, 0.014, 0.010],
        0.0009,
        (0.0, -1.0, 0.0),
        radius=0.0003,
        camber=0.0005,
        mat_idx=TIN,
    )


def _pen(bm) -> None:
    yaw = math.radians(5.0)
    ax = (math.cos(yaw), math.sin(yaw), 0.0)
    rc = 0.0071  # the proud cap ring sets the resting height
    tail = (-0.015 - 0.0675 * ax[0], -0.064 - 0.0675 * ax[1], rc)

    def along(d: float, lift: float = 0.0) -> tuple[float, float, float]:
        return (tail[0] + d * ax[0], tail[1] + d * ax[1], tail[2] + lift)

    barrel = [
        (0.001, 0.0),
        (0.0035, 0.0),
        (0.0048, 0.0015),
        (0.0052, 0.004),
        (0.0056, 0.040),
        (0.0057, 0.064),
        (0.0050, 0.066),
        (0.0050, 0.072),
        (0.001, 0.072),
    ]
    add_lathe_axis(
        bm, ease_polygon_corners(barrel, 0.0004), origin=tail, axis=ax, segments=20, mat_idx=PEN
    )
    cap = [
        (0.0058, 0.066),
        (0.0062, 0.068),
        (0.0063, 0.124),
        (0.0060, 0.130),
        (0.0050, 0.1335),
        (0.0030, 0.1350),
        (0.001, 0.1352),
        (0.001, 0.066),
    ]
    add_lathe_axis(
        bm, ease_polygon_corners(cap, 0.0004), origin=tail, axis=ax, segments=20, mat_idx=PEN
    )
    add_ring(
        bm,
        rounded_rect_profile(0.0012, 0.0045, 0.0005, segments=1, center=(0.0065, 0.0715)),
        origin=tail,
        axis=ax,
        segments=20,
        mat_idx=BRASS,
    )
    add_lathe_axis(
        bm,
        [(0.001, 0.1345), (0.0032, 0.1345), (0.0034, 0.1365), (0.0022, 0.1375), (0.001, 0.1377)],
        origin=tail,
        axis=ax,
        segments=16,
        mat_idx=BRASS,
    )
    # Clip: rises off the cap crown and runs back along the top with a ball tip.
    add_blade(
        bm,
        along(0.130, 0.0063 + 0.0010),
        along(0.084, 0.0063 + 0.0016),
        [0.0036, 0.0034, 0.0030, 0.0028, 0.0030],
        0.0008,
        UP,
        radius=0.0003,
        camber=0.0005,
        mat_idx=BRASS,
    )
    add_screw_head(
        bm, along(0.0855, 0.0063 + 0.0006), UP, 0.0022, height=0.0016, segments=10, mat_idx=BRASS
    )


def ruler_section() -> list[tuple[float, float]]:
    """s across the ruler (back edge 0 -> front edge 0.026), t = thickness; bevelled edge."""
    return ease_polygon_corners(
        [(0.0, 0.0), (0.026, 0.0), (0.026, 0.0012), (0.016, 0.0040), (0.0, 0.0040)], 0.0006
    )


def _ruler_eraser(bm) -> None:
    yaw = math.radians(-3.0)
    d = (math.cos(yaw), math.sin(yaw), 0.0)
    cx, cy, half = 0.005, -0.095, 0.0975
    # Travelling +d with up = Z puts s on the right-hand side (-Y-ish): back edge at the far side.
    back = (cx - 0.013 * d[1] * -1, cy + 0.013 * d[0], 0.0)
    path = [
        (back[0] + t * d[0], back[1] + t * d[1], 0.0)
        for t in (-half, -half / 2, 0.0, half / 2, half)
    ]
    add_sweep(bm, ruler_section(), path, up=UP, end_ease=0.0008, mat_idx=WOOD)
    # Brass edge inlay along the thin front edge.
    off = 0.0258
    n = (d[1], -d[0])
    p0 = (back[0] - half * d[0] + off * n[0], back[1] - half * d[1] + off * n[1], 0.0009)
    p1 = (back[0] + half * d[0] + off * n[0], back[1] + half * d[1] + off * n[1], 0.0009)
    add_rod(bm, p0, p1, 0.0008, segments=8, end_ease=0.0003, mat_idx=BRASS)
    # Worn rubber eraser: one end rubbed round and lower.
    yaw = math.radians(14.0)
    e = (math.cos(yaw), math.sin(yaw))
    ex, ey = -0.115, -0.074
    sec = rounded_rect_profile(0.018, 0.011, 0.0028, segments=3)
    path = []
    for k in range(6):
        t = -0.018 + 0.036 * k / 5
        path.append((ex + t * e[0], ey + t * e[1], 0.0055))
    add_sweep(bm, sec, path, up=UP, end_ease=0.0022, mat_idx=RUBBER)


def _ink_bottle(bm) -> None:
    c = (0.136, -0.015, 0.0)
    body = [
        (0.014, 0.0),
        (0.0025, 0.0),
        (0.0005, 0.0012),
        (0.0, 0.0035),
        (0.0, 0.0360),
        (0.0012, 0.0395),
        (0.0040, 0.0420),
        (0.0085, 0.0440),
        (0.0125, 0.0450),
        (0.0128, 0.0470),
        (0.0128, 0.0500),
        (0.0145, 0.0500),
    ]
    add_rr_lathe(bm, body, 0.021, 0.021, 0.0045, center=c, corner_segments=5, mat_idx=PEN)
    # The "inset" grows toward the neck, the corner radius follows; at 0.0128 inset the
    # 0.0082 m neck is fully round. Knurled bakelite screw cap on top.
    cap = [(0.001, 0.0485), (0.0108, 0.0485)]
    for k in range(9):
        z = 0.0500 + 0.0017 * k
        cap += [(0.0112, z), (0.0106, z + 0.00085)]
    cap += [(0.0112, 0.0655), (0.0100, 0.0668), (0.001, 0.0670)]
    add_lathe_axis(bm, cap, origin=c, axis=UP, segments=36, mat_idx=PEN)


def build() -> bpy.types.Object:
    bm = bmesh.new()
    _case(bm)
    _pen(bm)
    _ruler_eraser(bm)
    _ink_bottle(bm)
    obj = build_mesh_object(
        ASSET_ID,
        bm,
        SLOTS,
        uv_scale=4.0,
        smooth_shading=True,
        add_weighted_normals=True,
        auto_sharp_angle_deg=50.0,
    )
    add_pivot_empty("PIVOT_PENCIL_LID", (0.0, 0.04, 0.025), parent=obj, axis_display_size=0.04)
    return obj


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
