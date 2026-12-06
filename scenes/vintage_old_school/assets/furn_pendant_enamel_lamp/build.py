"""Standalone asset builder: furn_pendant_enamel_lamp (0.40 x 0.40 x 0.82 m).

Gate 3 rebuild (docs/DETAIL_BUDGET.md): spun enamel factory pendant instead of a cylinder
cord and a sphere bulb —

* turned ceiling rose with bead and two fixing screws, threaded cord grip;
* twisted two-strand cloth flex swept along a helix;
* lamp-holder cap, ribbed bakelite socket with a switch-less shroud ring;
* spun shade with real wall thickness, neck collar, three set screws and a rolled bead rim;
* pear-shaped incandescent bulb on its own clear-glass slot.

Slot 0 stays SLOT_METAL_IRON (lookdev swaps in the green enamel); slot 1 is new and only
carries the bulb glass. Origin bottom-centre (bulb tip at z = 0), ceiling plane z = 0.82.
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
    add_ring,
    add_screw_head,
    add_sweep,
    ease_polygon_corners,
    rounded_rect_profile,
    turned_profile,
)
from blender_lib.geo_primitives import build_mesh_object  # noqa: E402
from scenes.vintage_old_school.assets._geo_utils import run_build_and_save  # noqa: E402

ASSET_ID = "furn_pendant_enamel_lamp"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"

METAL, GLASS = 0, 1
SLOTS = ["SLOT_METAL_IRON", "SLOT_GLASS_CLEAR"]
UP = (0.0, 0.0, 1.0)
ORIGIN = (0.0, 0.0, 0.0)
TOP = 0.82
SHADE_R = 0.200


def _ceiling(bm) -> None:
    rose = [
        (0.001, TOP - 0.034),
        (0.020, TOP - 0.034),
        (0.030, TOP - 0.030),
        (0.042, TOP - 0.020),
        (0.050, TOP - 0.012),
        (0.054, TOP - 0.006),
        (0.056, TOP - 0.002),
        (0.055, TOP),
        (0.001, TOP),
    ]
    add_lathe_axis(bm, ease_polygon_corners(rose, 0.001), origin=ORIGIN, axis=UP, segments=40)
    add_ring(
        bm,
        rounded_rect_profile(0.004, 0.004, 0.0019, segments=2, center=(0.046, TOP - 0.017)),
        origin=ORIGIN,
        axis=UP,
        segments=40,
    )
    for a in (0.0, math.pi):
        d = (math.cos(a) * 0.7071, math.sin(a) * 0.7071, -0.7071)
        add_screw_head(bm, (0.040 * math.cos(a), 0.040 * math.sin(a), TOP - 0.0235), d, 0.0035)
    grip = turned_profile(0.030, 0.012, 0.0075, beads=(0.2, 0.5, 0.8), bead_r=0.0016, samples=20)
    add_lathe_axis(bm, grip, origin=(0, 0, TOP - 0.064), axis=UP, segments=20)


def _flex(bm) -> None:
    """Two cloth-covered strands twisted round each other."""
    z0, z1 = 0.268, TOP - 0.060
    turns = (z1 - z0) / 0.026
    n = int(turns * 8)
    strand = rounded_rect_profile(0.0050, 0.0050, 0.0024, segments=2)
    for phase in (0.0, math.pi):
        path = []
        for k in range(n + 1):
            u = k / n
            a = phase + 2 * math.pi * turns * u
            path.append((0.0026 * math.cos(a), 0.0026 * math.sin(a), z0 + (z1 - z0) * u))
        add_sweep(bm, strand, path, up=(1.0, 0.0, 0.0), end_ease=0.0012)


def shade_outer() -> list[tuple[float, float]]:
    """Outer (top) skin of the spun bell, neck -> rim."""
    pts = [(0.036, 0.262), (0.040, 0.248), (0.044, 0.232)]
    for k in range(1, 18):
        u = k / 17
        r = 0.044 + (SHADE_R - 0.008 - 0.044) * math.sin(u * math.pi / 2) ** 1.4
        z = 0.232 - (0.232 - 0.068) * u**1.15
        pts.append((r, z))
    return pts


def shade_profile(t: float = 0.0016) -> list[tuple[float, float]]:
    """Closed (r, z) section with a real wall: outer skin, then the skin offset inward/down."""
    outer = shade_outer()
    inner = []
    for i, (r, z) in enumerate(outer):
        a, b = outer[max(0, i - 1)], outer[min(len(outer) - 1, i + 1)]
        dr, dz = b[0] - a[0], b[1] - a[1]
        ln = math.hypot(dr, dz)
        # travelling neck -> rim, the shade's underside is on the right-hand side
        inner.append((r + t * dz / ln, z - t * dr / ln))
    return outer + inner[::-1]


def _shade(bm) -> None:
    add_ring(bm, shade_profile(), origin=ORIGIN, axis=UP, segments=56)
    rim = shade_outer()[-1]
    add_ring(
        bm,
        rounded_rect_profile(
            0.0075, 0.0075, 0.0036, segments=4, center=(rim[0] + 0.0010, rim[1] - 0.0012)
        ),
        origin=ORIGIN,
        axis=UP,
        segments=56,
    )  # rolled bead rim
    collar = [
        (0.046, 0.236),
        (0.050, 0.244),
        (0.050, 0.262),
        (0.046, 0.268),
        (0.030, 0.268),
        (0.030, 0.236),
    ]
    add_ring(bm, ease_polygon_corners(collar, 0.0012), origin=ORIGIN, axis=UP, segments=32)
    for k in range(3):
        a = 2 * math.pi * k / 3 + 0.3
        d = (math.cos(a), math.sin(a), 0.0)
        add_screw_head(bm, (0.050 * d[0], 0.050 * d[1], 0.253), d, 0.0042, segments=10)
    cap = turned_profile(0.020, 0.024, 0.018, beads=(0.5,), bead_r=0.002, samples=12)
    add_lathe_axis(bm, cap, origin=(0, 0, 0.262), axis=UP, segments=24)


def _socket_and_bulb(bm) -> None:
    sock = [(0.001, 0.132), (0.015, 0.132), (0.017, 0.136)]
    for k in range(6):  # moulded grip ribs
        z = 0.142 + 0.010 * k
        sock += [(0.0195, z), (0.0182, z + 0.005)]
    sock += [(0.0195, 0.202), (0.0215, 0.210), (0.0215, 0.226), (0.016, 0.236), (0.001, 0.236)]
    add_lathe_axis(bm, ease_polygon_corners(sock, 0.0008), origin=ORIGIN, axis=UP, segments=24)
    add_ring(
        bm,
        rounded_rect_profile(0.006, 0.004, 0.0018, segments=2, center=(0.0215, 0.205)),
        origin=ORIGIN,
        axis=UP,
        segments=24,
    )
    # Screw cap (E27) with thread rings, then the pear bulb.
    cap = [(0.001, 0.104), (0.0125, 0.104)]
    for k in range(4):
        z = 0.108 + 0.0065 * k
        cap += [(0.0135, z), (0.0122, z + 0.003)]
    cap += [(0.0135, 0.134), (0.001, 0.134)]
    add_lathe_axis(bm, cap, origin=ORIGIN, axis=UP, segments=20)
    bulb = [(0.001, 0.0)]
    for k in range(1, 17):
        a = math.pi * k / 16
        r = 0.032 * math.sin(a) * (1.0 + 0.10 * math.cos(a))
        z = 0.032 - 0.032 * math.cos(a)
        bulb.append((r, z))
    bulb += [(0.022, 0.078), (0.015, 0.092), (0.012, 0.104), (0.001, 0.104)]
    add_lathe_axis(bm, bulb, origin=ORIGIN, axis=UP, segments=28, mat_idx=GLASS)


def build() -> bpy.types.Object:
    bm = bmesh.new()
    _ceiling(bm)
    _flex(bm)
    _shade(bm)
    _socket_and_bulb(bm)
    return build_mesh_object(
        ASSET_ID,
        bm,
        SLOTS,
        uv_scale=2.0,
        smooth_shading=True,
        add_weighted_normals=True,
        auto_sharp_angle_deg=50.0,
    )


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
