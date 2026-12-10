"""Standalone asset builder: env_street_newspaper_kiosk, craft_kit (P6c-4).

1980s sidewalk newsstand ("人民报刊亭") with a China Post green pillar box beside it, counter
toward +Y (the street): a concrete curb pad, a green panelled base with raised wainscot panels
and a red waist band, an upper booth glazed between turned corner posts and mullions, a warm
pendant bulb and a table radio inside, a profiled counter ledge carrying stacks of folded papers
under brass press bars, two stepped magazine racks, a wire comic rack on the side, a pitched roof
with a moulded fascia, a striped rain visor on struts with a scalloped valance, a folding stool,
and the turned pillar box with banded rings, a hooded mail slot and a domed cap.

Child ``_Sign`` (fascia board, decal ``newspaper_kiosk_decal.png``) faces +Y.
Slots (lookdev assigns by index): 0 green, 1 wood, 2 glass, 3 plaster/paper, 4 red, 5 iron.
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from blender_lib.craft_kit import add_sweep, ease_polygon_corners  # noqa: E402
from scenes.vintage_old_school.assets._craft_prop import (  # noqa: E402
    Part,
    box,
    cbox,
    hash01,
    lathe,
    plank_top,
    ring,
    rod,
    rot_axes,
    run,
    screw,
)

ASSET_ID = "env_street_newspaper_kiosk"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"
SLOTS = [
    "SLOT_DADO_GREEN",
    "SLOT_WOOD_DESK",
    "SLOT_GLASS_CLEAR",
    "SLOT_WALL_PLASTER",
    "SLOT_BRICK_RED",
    "SLOT_METAL_IRON",
]
GREEN, WOOD, GLASS, PAPER, RED, IRON = range(6)

KX = -0.28
BW, BD = 2.16, 1.62  # base footprint
UW, UD = 2.08, 1.54  # glazed booth footprint
PX, PY = 1.18, 0.12  # pillar box


def _base(bm) -> None:
    box(bm, KX, 0.0, 0.0, 2.26, 1.72, 0.07, r=0.015, seg=2, mat=IRON)
    box(bm, KX, 0.0, 0.07, BW, BD, 0.79, r=0.02, seg=2, mat=GREEN)
    box(bm, KX, 0.0, 0.07, BW + 0.02, BD + 0.02, 0.06, r=0.012, mat=GREEN)  # plinth rail
    for mx in (KX - 0.56, KX + 0.56):  # raised wainscot panels (front)
        box(bm, mx, BD * 0.5 + 0.008, 0.19, 0.86, 0.016, 0.56, r=0.008, seg=2, mat=GREEN)
        box(bm, mx, BD * 0.5 + 0.016, 0.24, 0.72, 0.012, 0.46, r=0.01, seg=2, mat=GREEN)
    box(bm, KX - BW * 0.5 - 0.008, 0.0, 0.19, 0.016, 1.24, 0.56, r=0.008, seg=2, mat=GREEN)
    box(bm, KX, 0.0, 0.86, BW + 0.03, BD + 0.03, 0.06, r=0.012, seg=2, mat=RED)  # waist band


def _booth(bm) -> None:
    z0, h = 0.92, 1.29
    # glass panes on all four faces, set in from the posts
    for s in (-1.0, 1.0):
        box(bm, KX, s * (UD * 0.5 - 0.02), z0, UW - 0.1, 0.008, h, r=0.002, mat=GLASS)
        box(bm, KX + s * (UW * 0.5 - 0.02), 0.0, z0, 0.008, UD - 0.1, h, r=0.002, mat=GLASS)
    box(bm, KX, 0.0, z0, UW - 0.06, UD - 0.06, 0.03, r=0.006, mat=GREEN)  # sill floor
    for sx in (KX - 1.04, KX - 0.34, KX + 0.34, KX + 1.04):  # turned posts / mullions
        for sy in (-0.77, 0.77):
            lathe(
                bm,
                [
                    (0.004, 0.0),
                    (0.045, 0.0),
                    (0.045, 0.04),
                    (0.034, 0.07),
                    (0.032, h - 0.06),
                    (0.044, h - 0.03),
                    (0.044, h),
                    (0.004, h),
                ],
                (sx, sy, z0),
                seg=10,
                mat=GREEN,
            )
    for s in (-1.0, 1.0):  # side mullion and the sliding-window track
        rod(bm, (KX + s * 1.04, 0.0, z0), (KX + s * 1.04, 0.0, z0 + h), 0.03, seg=10, mat=GREEN)
    for z in (z0 + 0.03, z0 + 0.62):
        box(bm, KX, UD * 0.5 + 0.005, z, UW - 0.08, 0.03, 0.025, r=0.008, mat=IRON)
    box(bm, KX, 0.0, z0 + h - 0.06, UW + 0.02, UD + 0.02, 0.07, r=0.012, seg=2, mat=GREEN)  # head
    # pendant bulb and the table radio inside
    rod(bm, (KX, 0.0, 2.2), (KX, 0.0, 1.98), 0.006, seg=6, mat=IRON)
    lathe(
        bm,
        [(0.004, 0.0), (0.016, 0.0), (0.04, -0.03), (0.048, -0.06), (0.03, -0.09), (0.004, -0.1)],
        (KX, 0.0, 1.98),
        seg=12,
        mat=PAPER,
    )
    box(bm, KX + 0.55, 0.22, 0.96, 0.32, 0.16, 0.2, r=0.03, seg=3, mat=WOOD)
    box(bm, KX + 0.55, 0.302, 1.0, 0.24, 0.01, 0.1, r=0.004, mat=PAPER)  # dial
    for kx in (-0.08, 0.08):
        lathe(
            bm,
            [(0.004, 0.0), (0.018, 0.0), (0.018, 0.012), (0.004, 0.016)],
            (KX + 0.55 + kx, 0.3, 1.1),
            axis=(0.0, 1.0, 0.0),
            seg=10,
            mat=IRON,
        )
    # interior display board with clipped magazines
    box(bm, KX, -0.35, 1.32, 1.8, 0.04, 0.68, r=0.008, mat=WOOD)
    for mi in range(5):
        mx = KX - 0.72 + mi * 0.36
        box(bm, mx, -0.32, 1.42, 0.28, 0.012, 0.42, r=0.003, mat=RED if mi % 2 == 0 else PAPER)
        rod(bm, (mx - 0.05, -0.31, 1.83), (mx + 0.05, -0.31, 1.83), 0.008, seg=6, mat=IRON)


def _counter(bm) -> None:
    plank_top(bm, KX, 0.92, 0.91, 2.12, 0.34, 0.055, mat=WOOD, corner=0.03)
    for bx in (KX - 0.9, KX, KX + 0.9):  # shelf brackets
        rod(bm, (bx, BD * 0.5, 0.7), (bx, 1.02, 0.905), 0.012, seg=6, mat=IRON)
    for nx, rz, top in (
        (KX - 0.66, 5.0, PAPER),
        (KX - 0.18, -4.0, PAPER),
        (KX + 0.32, 3.0, RED),
        (KX + 0.74, -7.0, PAPER),
    ):
        for k in range(5):  # folded paper stacks, each sheet slightly skewed
            cbox(
                bm,
                (nx, 0.93, 0.972 + k * 0.016),
                (0.34, 0.24, 0.013),
                r=0.005,
                mat=top if k == 4 else PAPER,
                axes=rot_axes(0.0, 0.0, rz + k * 2.0),
            )
        rod(
            bm, (nx - 0.17, 0.82, 1.06), (nx + 0.17, 0.82, 1.06), 0.008, seg=8, mat=IRON
        )  # press bar
    for tier, (ty, tz) in enumerate(((0.94, 0.34), (0.88, 0.62))):  # stepped magazine racks
        plank_top(bm, KX, ty, tz, 1.88, 0.14, 0.032, mat=WOOD)
        rod(
            bm,
            (KX - 0.94, ty + 0.065, tz + 0.09),
            (KX + 0.94, ty + 0.065, tz + 0.09),
            0.009,
            seg=8,
            mat=IRON,
        )
        for mi in range(6):
            mx = KX - 0.76 + mi * 0.305
            mat = (PAPER, RED, WOOD, PAPER, RED, GREEN)[(mi + tier) % 6]
            cbox(
                bm,
                (mx, ty - 0.01, tz + 0.17),
                (0.22, 0.014, 0.28),
                r=0.004,
                mat=mat,
                axes=rot_axes(-14.0, 0.0, 0.0),
            )
    for row_z in (1.18, 1.56):  # side wire comic rack
        rod(bm, (KX - 1.12, -0.62, row_z), (KX - 1.12, 0.62, row_z), 0.008, seg=6, mat=IRON)
        for ci in range(4):
            cy = -0.44 + ci * 0.295
            cbox(
                bm,
                (KX - 1.13, cy, row_z - 0.12),
                (0.012, 0.22, 0.26),
                r=0.004,
                mat=RED if ci % 2 == 0 else PAPER,
                axes=rot_axes(0.0, 0.0, 6.0 * (hash01(ci, 3) - 0.5)),
            )


def _roof_section() -> list[tuple[float, float]]:
    """Roof slab cross-section (depth, height) in the kiosk frame: a 7 deg fall to the back, a
    rounded drip nose over the street, and a fascia step under both edges."""
    a = math.radians(7.0)
    pts = [
        (-1.075, 0.04),
        (1.075, 0.04),
        (1.095, 0.01),
        (1.085, -0.04),
        (1.05, -0.045),
        (1.05, -0.085),
        (0.98, -0.085),
        (0.98, -0.04),
        (-0.98, -0.04),
        (-0.98, -0.085),
        (-1.05, -0.085),
        (-1.05, -0.04),
        (-1.075, -0.04),
    ]
    rot = [(u * math.cos(a) - v * math.sin(a), u * math.sin(a) + v * math.cos(a)) for u, v in pts]
    return ease_polygon_corners([(0.08 + u, 2.38 + v) for u, v in rot], 0.008)


def _roof(bm) -> None:
    add_sweep(
        bm,
        _roof_section(),
        [(KX + 1.28, 0.0, 0.0), (KX - 1.28, 0.0, 0.0)],
        end_ease=0.012,
        mat_idx=GREEN,
    )
    # striped rain visor with a scalloped valance, on struts
    for si in range(9):
        sx = KX - 1.04 + si * 0.26
        mat = RED if si % 2 == 0 else PAPER
        cbox(
            bm,
            (sx, 1.16, 2.14),
            (0.256, 0.68, 0.018),
            r=0.006,
            mat=mat,
            axes=rot_axes(24.0, 0.0, 0.0),
        )
        box(bm, sx, 1.46, 1.94, 0.254, 0.012, 0.09, r=0.004, mat=mat)
        lathe(
            bm,
            [(0.004, 0.0), (0.12, 0.0), (0.1, -0.025), (0.004, -0.04)],
            (sx, 1.46, 1.94),
            axis=(0.0, 1.0, 0.0),
            seg=8,
            mat=mat,
        )
    rod(bm, (KX - 1.18, 1.47, 2.03), (KX + 1.18, 1.47, 2.03), 0.012, seg=8, mat=IRON)
    for bx in (KX - 0.98, KX + 0.98):
        rod(bm, (bx, BD * 0.5 + 0.02, 1.66), (bx, 1.4, 2.0), 0.014, seg=8, mat=IRON)
        screw(bm, (bx, BD * 0.5 + 0.02, 1.66), (0.0, 1.0, 0.0), 0.012, mat=IRON)


def _stool(bm) -> None:
    sx, sy = KX - 1.38, 0.56
    a = math.radians(18.0)
    plank_top(bm, sx, sy, 0.36, 0.3, 0.24, 0.028, mat=WOOD, corner=0.03)
    for lx in (-0.1, 0.1):
        for ly in (-0.08, 0.08):
            x = sx + lx * math.cos(a) - ly * math.sin(a)
            y = sy + lx * math.sin(a) + ly * math.cos(a)
            rod(bm, (x, y, 0.36), (x + lx * 0.25, y + ly * 0.25, 0.0), 0.014, seg=8, mat=WOOD)
    rod(bm, (sx - 0.12, sy, 0.16), (sx + 0.12, sy, 0.16), 0.009, seg=6, mat=WOOD)


def _postbox(bm) -> None:
    lathe(
        bm,
        [
            (0.004, 0.0),
            (0.245, 0.0),
            (0.245, 0.06),
            (0.23, 0.12),
            (0.196, 0.14),
            (0.195, 1.16),
            (0.23, 1.18),
            (0.22, 1.26),
            (0.145, 1.34),
            (0.06, 1.37),
            (0.004, 1.38),
        ],
        (PX, PY, 0.0),
        seg=24,
        mat=GREEN,
    )
    for rz, band in ((0.44, GREEN), (0.88, PAPER), (1.12, GREEN)):
        ring(bm, 0.2, 0.034, (PX, PY, rz), seg=24, tseg=1, mat=band)
    lathe(
        bm,
        [(0.004, 0.0), (0.03, 0.0), (0.03, 0.03), (0.012, 0.05), (0.004, 0.05)],
        (PX, PY, 1.37),
        seg=12,
        mat=GREEN,
    )  # finial
    cbox(
        bm,
        (PX, PY + 0.2, 1.01),
        (0.21, 0.07, 0.05),
        r=0.012,
        mat=IRON,
        axes=rot_axes(-24.0, 0.0, 0.0),
    )
    box(bm, PX, PY + 0.195, 0.5, 0.19, 0.016, 0.28, r=0.006, mat=GREEN)  # pickup door
    lathe(
        bm,
        [(0.004, 0.0), (0.014, 0.0), (0.014, 0.02), (0.004, 0.024)],
        (PX + 0.06, PY + 0.2, 0.64),
        axis=(0.0, 1.0, 0.0),
        seg=8,
        mat=IRON,
    )


def _sign(bm) -> None:
    box(bm, KX, 1.18, 2.30, 2.28, 0.055, 0.44, r=0.005)


PARTS = [
    Part(
        "",
        SLOTS,
        (_base, _booth, _counter, _roof, _stool, _postbox),
        uv_scale=1.0,
        sharp_deg=40.0,
    ),
    Part("Sign", ["SLOT_DADO_GREEN"], (_sign,), uv_scale=1.0, smooth=False),
]


def build():
    from scenes.vintage_old_school.assets._craft_prop import build_parts

    return build_parts(ASSET_ID, PARTS)


if __name__ == "__main__":
    run(ASSET_ID, PARTS, OUT_BLEND)
