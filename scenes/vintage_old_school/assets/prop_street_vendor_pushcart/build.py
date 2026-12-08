"""Standalone asset builder: prop_street_vendor_pushcart, craft_kit (P6c-4).

1980s street vendor ice-lolly & soda pushcart (街头老式冰棍汽水零食推车), front toward -Y:
two spoked 26-inch wheels on a steel axle, a plank bed on side rails with iron corner straps,
long push handles with rubber grips and a fold-down stand, a white insulated ice-lolly chest
with a hinged lid, clasps and a quilted cotton cover draped over it, a crate of turned green
soda bottles with red caps, a round woven basket of fruit, a steelyard beam scale with its
weight, and a bamboo pole carrying a striped twelve-gore market umbrella with ribs, a scalloped
valance and a turned finial.

Child ``_Sign`` (plaque on the chest front, decal ``pushcart_sign_decal.png``) faces -Y.
Slots (lookdev assigns by index): 0 wood, 1 iron, 2 cream, 3 rubber, 4 green, 5 red.
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from blender_lib.craft_kit import add_blade  # noqa: E402
from scenes.vintage_old_school.assets._craft_prop import (  # noqa: E402
    Part,
    box,
    cbox,
    lathe,
    plank_top,
    ring,
    rod,
    rot_axes,
    run,
    screw,
    spoked_wheel,
    sweep,
)

ASSET_ID = "prop_street_vendor_pushcart"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"
SLOTS = [
    "SLOT_WOOD_DESK",
    "SLOT_METAL_IRON",
    "SLOT_WALL_PLASTER",
    "SLOT_CHALKBOARD",
    "SLOT_DADO_GREEN",
    "SLOT_BRICK_RED",
]
WOOD, IRON, CREAM, RUBBER, GREEN, RED = range(6)

WHEEL_R = 0.34
BED_Z = 0.42
BOX_Z = BED_Z + 0.082
POLE = (-0.36, 0.36)
UMB_Z, UMB_R, GORES = 2.06, 0.88, 12


def _chassis(bm) -> None:
    for sx in (-0.54, 0.54):
        spoked_wheel(bm, (sx, -0.05, WHEEL_R), WHEEL_R, tire_mat=RUBBER, rim_mat=IRON)
    rod(bm, (-0.6, -0.05, WHEEL_R), (0.6, -0.05, WHEEL_R), 0.016, seg=10, mat=IRON)
    for sx in (-0.42, 0.42):  # axle hangers up to the bed
        rod(bm, (sx, -0.05, WHEEL_R), (sx, -0.05, BED_Z), 0.014, seg=8, mat=IRON)
    for sx in (-0.4, 0.4):  # fold-down stand legs with feet
        rod(bm, (sx, 0.5, BED_Z), (sx, 0.52, 0.02), 0.018, seg=8, mat=IRON)
        lathe(
            bm,
            [(0.004, 0.0), (0.03, 0.0), (0.026, 0.02), (0.004, 0.022)],
            (sx, 0.52, 0.0),
            seg=10,
            mat=RUBBER,
        )
    rod(bm, (-0.4, 0.51, 0.15), (0.4, 0.51, 0.15), 0.013, seg=8, mat=IRON)
    # bed: frame, deck planks, side and front rails with iron corner straps
    box(bm, 0.0, 0.02, BED_Z, 0.94, 1.24, 0.06, r=0.01, seg=2, mat=WOOD)
    for pi in range(6):
        plank_top(bm, -0.38 + pi * 0.152, 0.02, BED_Z + 0.06, 0.136, 1.22, 0.022, mat=WOOD)
    for sx in (-0.45, 0.45):
        box(bm, sx, 0.02, BED_Z + 0.08, 0.036, 1.22, 0.035, r=0.008, mat=WOOD)
        box(bm, sx, 0.02, BED_Z + 0.285, 0.036, 1.22, 0.035, r=0.008, mat=WOOD)
        for py in (-0.5, -0.1, 0.3):  # rail spindles
            rod(bm, (sx, py, BED_Z + 0.11), (sx, py, BED_Z + 0.29), 0.012, seg=8, mat=WOOD)
        for py in (-0.58, 0.6):
            cbox(bm, (sx, py, BED_Z + 0.16), (0.045, 0.05, 0.22), r=0.004, mat=IRON)
            screw(
                bm,
                (sx * 1.06, py, BED_Z + 0.2),
                (math.copysign(1.0, sx), 0.0, 0.0),
                0.007,
                mat=IRON,
            )
        # push handle with rubber grip
        sweep(
            bm,
            0.042,
            0.042,
            [(sx, 0.55, BED_Z + 0.1), (sx, 0.8, BED_Z + 0.2), (sx, 1.05, BED_Z + 0.33)],
            mat=WOOD,
            ease=0.006,
        )
        rod(
            bm,
            (sx, 1.03, BED_Z + 0.32),
            (sx, 1.15, BED_Z + 0.38),
            0.026,
            seg=10,
            mat=RUBBER,
            ease=0.008,
        )
    box(bm, 0.0, -0.58, BED_Z + 0.08, 0.92, 0.036, 0.24, r=0.008, mat=WOOD)
    rod(bm, (-0.45, 0.78, BED_Z + 0.18), (0.45, 0.78, BED_Z + 0.18), 0.016, seg=8, mat=IRON)


def _chest(bm) -> None:
    box(bm, -0.15, -0.05, BOX_Z, 0.56, 0.72, 0.52, r=0.02, seg=3, mat=CREAM)
    box(bm, -0.15, -0.05, BOX_Z, 0.58, 0.74, 0.05, r=0.012, seg=2, mat=CREAM)  # kick band
    box(bm, -0.15, -0.05, BOX_Z + 0.52, 0.6, 0.76, 0.055, r=0.018, seg=2, mat=CREAM)  # lid
    for cy in (-0.22, 0.12):
        box(bm, -0.45, cy, BOX_Z + 0.48, 0.018, 0.055, 0.08, r=0.004, mat=IRON)
        rod(bm, (-0.462, cy, BOX_Z + 0.5), (-0.462, cy, BOX_Z + 0.56), 0.006, seg=6, mat=IRON)
    for hx in (-0.3, 0.0):  # lid hinges at the back
        rod(
            bm,
            (hx - 0.04, 0.33, BOX_Z + 0.53),
            (hx + 0.04, 0.33, BOX_Z + 0.53),
            0.01,
            seg=8,
            mat=IRON,
        )
    # quilted cotton cover: puffy pad on the lid and a fold hanging down the front
    for qx in (-0.3, -0.14, 0.02):
        for qy in (-0.06, 0.08, 0.22):
            cbox(
                bm,
                (qx, qy, BOX_Z + 0.61),
                (0.17, 0.15, 0.07),
                r=0.03,
                seg=3,
                mat=CREAM,
                axes=rot_axes(0.0, 0.0, 6.0),
            )
    cbox(
        bm,
        (-0.14, -0.17, BOX_Z + 0.53),
        (0.5, 0.06, 0.16),
        r=0.025,
        seg=3,
        mat=CREAM,
        axes=rot_axes(-22.0, 0.0, 4.0),
    )


def _crate_basket_scale(bm) -> None:
    cx, cy = 0.27, -0.3
    box(bm, cx, cy, BOX_Z, 0.32, 0.34, 0.18, r=0.01, seg=2, mat=WOOD)
    for s in (-1.0, 1.0):  # hand slots
        box(bm, cx + s * 0.162, cy, BOX_Z + 0.12, 0.008, 0.1, 0.03, r=0.004, mat=IRON)
    for bx in (-0.09, 0.0, 0.09):
        for by in (-0.09, 0.0, 0.09):
            lathe(
                bm,
                [
                    (0.004, 0.0),
                    (0.028, 0.0),
                    (0.029, 0.12),
                    (0.016, 0.18),
                    (0.013, 0.22),
                    (0.015, 0.23),
                    (0.004, 0.232),
                ],
                (cx + bx, cy + by, BOX_Z + 0.04),
                seg=10,
                mat=GREEN,
            )
            lathe(
                bm,
                [(0.004, 0.0), (0.017, 0.0), (0.017, 0.012), (0.004, 0.014)],
                (cx + bx, cy + by, BOX_Z + 0.272),
                seg=10,
                mat=RED,
            )
    # woven basket: flared turned body with weave rings, fruit heaped inside
    bx, by = 0.25, 0.22
    lathe(
        bm,
        [
            (0.004, 0.0),
            (0.15, 0.0),
            (0.2, 0.22),
            (0.21, 0.24),
            (0.19, 0.24),
            (0.14, 0.03),
            (0.004, 0.03),
        ],
        (bx, by, BOX_Z),
        seg=20,
        mat=WOOD,
    )
    for z in (0.06, 0.12, 0.18):
        ring(bm, 0.15 + 0.23 * z, 0.008, (bx, by, BOX_Z + z), seg=20, tseg=1, mat=WOOD)
    for fx, fy, fz in (
        (0.2, 0.18, 0.2),
        (0.3, 0.24, 0.21),
        (0.24, 0.28, 0.2),
        (0.27, 0.15, 0.22),
        (0.25, 0.22, 0.26),
    ):
        lathe(
            bm,
            [(0.004, -0.048), (0.035, -0.04), (0.048, 0.0), (0.035, 0.04), (0.004, 0.046)],
            (fx, fy, BOX_Z + fz),
            seg=12,
            mat=RED,
        )
    # steelyard beam scale hung on the side rail, with its weight
    rod(
        bm,
        (0.47, -0.19, BOX_Z + 0.27),
        (0.47, 0.29, BOX_Z + 0.25),
        0.008,
        r1=0.005,
        seg=8,
        mat=WOOD,
    )
    for ty in (-0.12, -0.02, 0.08, 0.18):
        ring(
            bm,
            0.009,
            0.003,
            (0.47, ty, BOX_Z + 0.264),
            axis=(0.0, 1.0, 0.0),
            seg=8,
            tseg=1,
            mat=IRON,
        )
    rod(bm, (0.47, -0.1, BOX_Z + 0.26), (0.48, -0.1, BOX_Z + 0.19), 0.003, seg=4, mat=IRON)
    lathe(
        bm,
        [(0.004, 0.0), (0.024, 0.0), (0.032, 0.02), (0.022, 0.045), (0.006, 0.05), (0.004, 0.055)],
        (0.48, -0.1, BOX_Z + 0.135),
        seg=12,
        mat=RUBBER,
    )


def _umbrella(bm) -> None:
    px, py = POLE
    lathe(
        bm,
        [(0.004, BOX_Z), (0.024, BOX_Z), (0.022, 2.1), (0.012, 2.12), (0.004, 2.12)],
        (px, py, 0.0),
        seg=10,
        mat=WOOD,
    )
    for z in (0.9, 1.3, 1.7):  # bamboo nodes
        ring(bm, 0.022, 0.008, (px, py, z), seg=10, tseg=1, mat=WOOD)
    rod(bm, (px, py, BOX_Z), (-0.45, py, BOX_Z + 0.2), 0.008, seg=6, mat=IRON)  # rail clamp
    lathe(
        bm,
        [(0.004, 0.0), (0.03, 0.0), (0.03, 0.03), (0.02, 0.05), (0.024, 0.07), (0.004, 0.1)],
        (px, py, UMB_Z + 0.03),
        seg=12,
        mat=WOOD,
    )
    slope = math.radians(15.0)
    w = 2.0 * UMB_R * math.sin(math.pi / GORES) * 1.02
    for gi in range(GORES):
        a = 2.0 * math.pi * (gi + 0.5) / GORES
        ca, sa = math.cos(a), math.sin(a)
        mat = RED if gi % 2 == 0 else CREAM
        tip = (
            px + UMB_R * math.cos(slope) * ca,
            py + UMB_R * math.cos(slope) * sa,
            UMB_Z + 0.06 - UMB_R * math.sin(slope),
        )
        nrm = (ca * math.sin(slope), sa * math.sin(slope), math.cos(slope))
        add_blade(
            bm,
            (px, py, UMB_Z + 0.06),
            tip,
            (0.01, w * 0.26, w * 0.52, w * 0.78, w),
            0.008,
            nrm,
            segments=1,
            camber=0.012,
            mat_idx=mat,
        )
        cbox(
            bm,
            (tip[0] + 0.01 * ca, tip[1] + 0.01 * sa, tip[2] - 0.06),
            (0.012, w * 0.96, 0.11),
            r=0.005,
            mat=mat,
            axes=rot_axes(0.0, 0.0, math.degrees(a)),
        )
        lathe(
            bm,
            [(0.004, 0.0), (w * 0.45, 0.0), (w * 0.38, -0.03), (0.004, -0.045)],
            (tip[0] + 0.012 * ca, tip[1] + 0.012 * sa, tip[2] - 0.115),
            axis=(ca, sa, 0.0),
            seg=8,
            mat=mat,
        )
        ra = 2.0 * math.pi * gi / GORES
        rib_tip = (
            px + 0.86 * math.cos(ra),
            py + 0.86 * math.sin(ra),
            UMB_Z + 0.04 - 0.86 * math.tan(slope),
        )
        rod(bm, (px, py, UMB_Z + 0.04), rib_tip, 0.004, seg=4, mat=IRON)
        rod(
            bm,
            (px, py, UMB_Z - 0.35),
            (px + 0.4 * math.cos(ra), py + 0.4 * math.sin(ra), UMB_Z - 0.06),
            0.003,
            seg=4,
            mat=IRON,
        )
    ring(bm, 0.03, 0.012, (px, py, UMB_Z - 0.35), seg=10, tseg=1, mat=IRON)  # runner


def _sign(bm) -> None:
    box(bm, -0.15, -0.425, BOX_Z + 0.25, 0.56, 0.022, 0.24, r=0.002)


PARTS = [
    Part(
        "", SLOTS, (_chassis, _chest, _crate_basket_scale, _umbrella), uv_scale=1.2, sharp_deg=40.0
    ),
    Part("Sign", ["SLOT_WALL_PLASTER"], (_sign,), uv_scale=1.0, smooth=False),
]


def build():
    from scenes.vintage_old_school.assets._craft_prop import build_parts

    return build_parts(ASSET_ID, PARTS)


if __name__ == "__main__":
    run(ASSET_ID, PARTS, OUT_BLEND)
