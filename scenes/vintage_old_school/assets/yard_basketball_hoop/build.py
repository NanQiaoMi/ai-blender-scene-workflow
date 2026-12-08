"""Standalone asset builder: yard_basketball_hoop (1.80 x 1.65 x 3.65 m), craft_kit.

1980s school-yard hoop: a chamfered concrete footing with anchor bolts, a tapered steel
gooseneck post swept over to the board with a diagonal strut and clamp collars, a framed
timber plank backboard with a steel back frame, painted white border and shooter's square,
the orange rim on a welded flange with net hooks, a diamond-mesh net of cords, and a ball
resting by the footing. Origin bottom-centre (old frame: post toward +Y, board facing -Y).
Slots: 0 = iron, 1 = desk wood, 2 = white paint / cord, 3 = orange (rim, ball).
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scenes.vintage_old_school.assets._craft_prop import (  # noqa: E402
    Part,
    box,
    cbox,
    lathe,
    ring,
    rod,
    run,
    screw,
    sweep,
)

ASSET_ID = "yard_basketball_hoop"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"
SLOTS = ["SLOT_METAL_IRON", "SLOT_WOOD_DESK", "SLOT_WALL_PLASTER", "SLOT_FABRIC_CURTAIN"]
IRON, WOOD, PAINT, ORANGE = range(4)
PY = 0.52  # post axis y
BY = -0.46  # backboard centre plane
BZ0, BZ1, BW = 2.60, 3.65, 1.80
RIM_Y, RIM_Z, RIM_R = -0.74, 2.95, 0.23


def _footing(bm) -> None:
    box(bm, 0.0, PY, 0.0, 0.56, 0.56, 0.2, r=0.02, seg=2, mat=IRON)
    box(bm, 0.0, PY, 0.2, 0.46, 0.46, 0.04, r=0.012, mat=IRON)
    box(bm, 0.0, PY, 0.24, 0.3, 0.3, 0.02, r=0.006, mat=IRON)  # base plate
    for sx in (-0.11, 0.11):
        for sy in (-0.11, 0.11):
            lathe(
                bm,
                [
                    (0.004, 0.0),
                    (0.022, 0.0),
                    (0.022, 0.016),
                    (0.01, 0.018),
                    (0.01, 0.04),
                    (0.004, 0.044),
                ],
                (sx, PY + sy, 0.26),
                seg=6,
            )
    lathe(
        bm, [(0.004, 0.0), (0.12, 0.0), (0.12, 0.012), (0.0745, 0.03)], (0.0, PY, 0.26), seg=20
    )  # flange skirt


def _post(bm) -> None:
    pts = []
    for i in range(14):
        t = i / 13.0
        if t < 0.72:
            pts.append((0.0, PY, 0.28 + (3.05 - 0.28) * t / 0.72))
        else:
            u = (t - 0.72) / 0.28
            a = u * math.pi * 0.5
            pts.append(
                (
                    0.0,
                    PY - 0.32 * math.sin(a),
                    3.05 + 0.2 * (1.0 - math.cos(a)) * 0.6 + 0.12 * math.sin(a),
                )
            )
    pts.append((0.0, BY + 0.12, pts[-1][2]))
    sweep(bm, 0.14, 0.14, pts, r=0.06, up=(1.0, 0.0, 0.0), seg=3, ease=0.01)
    for z in (1.0, 2.2):
        lathe(
            bm, [(0.072, -0.03), (0.082, -0.02), (0.082, 0.02), (0.072, 0.03)], (0.0, PY, z), seg=18
        )
    lathe(bm, [(0.004, 0.0), (0.08, 0.0), (0.08, 0.02), (0.004, 0.03)], (0.0, PY, 3.24), seg=16)
    rod(bm, (0.0, PY, 2.3), (0.0, BY + 0.1, 2.78), 0.028, seg=12, ease=0.006)  # strut
    for y, z in ((PY - 0.02, 2.31), (BY + 0.12, 2.77)):
        cbox(bm, (0.0, y, z), (0.09, 0.05, 0.08), r=0.01)
        screw(bm, (0.048, y, z), (1.0, 0.0, 0.0), 0.009)


def _backboard(bm) -> None:
    # steel back frame
    for z in (BZ0 + 0.12, BZ1 - 0.12, (BZ0 + BZ1) * 0.5):
        sweep(
            bm,
            0.05,
            0.05,
            [(-BW * 0.5 + 0.1, BY + 0.06, z), (BW * 0.5 - 0.1, BY + 0.06, z)],
            r=0.008,
            up=(0.0, 0.0, 1.0),
            ease=0.004,
        )
    for x in (-0.45, 0.45):
        sweep(
            bm,
            0.05,
            0.05,
            [(x, BY + 0.06, BZ0 + 0.06), (x, BY + 0.06, BZ1 - 0.06)],
            r=0.008,
            up=(0.0, 1.0, 0.0),
            ease=0.004,
        )
    cbox(bm, (0.0, BY + 0.09, 2.95), (0.26, 0.05, 0.36), r=0.01)  # post mount plate
    # timber planks with a framed edge
    n = 7
    ph = (BZ1 - BZ0 - 0.08) / n
    for i in range(n):
        box(
            bm, 0.0, BY, BZ0 + 0.04 + i * ph + 0.002, BW - 0.08, 0.04, ph - 0.004, r=0.006, mat=WOOD
        )
    x, z0, z1 = BW * 0.5 - 0.02, BZ0 + 0.02, BZ1 - 0.02
    sweep(
        bm,
        0.05,
        0.06,
        [(-x, BY, z0), (-x, BY, z1), (x, BY, z1), (x, BY, z0)],
        r=0.01,
        up=(0.0, 1.0, 0.0),
        closed=True,
        mat=WOOD,
        seg=3,
    )
    for sx in (-1.0, 1.0):
        for z in (BZ0 + 0.3, BZ1 - 0.3):
            screw(bm, (sx * (BW * 0.5 - 0.12), BY - 0.021, z), (0.0, -1.0, 0.0), 0.008)
    # painted border and shooter's square
    fy = BY - 0.023
    x, z0, z1 = 0.855, BZ0 + 0.04, BZ1 - 0.04
    sweep(
        bm,
        0.035,
        0.004,
        [(-x, fy, z0), (-x, fy, z1), (x, fy, z1), (x, fy, z0)],
        r=0.0015,
        up=(0.0, -1.0, 0.0),
        closed=True,
        mat=PAINT,
        seg=1,
    )
    x, z0, z1 = 0.28, 2.955, 3.375
    sweep(
        bm,
        0.032,
        0.004,
        [(-x, fy, z0), (-x, fy, z1), (x, fy, z1), (x, fy, z0)],
        r=0.0015,
        up=(0.0, -1.0, 0.0),
        closed=True,
        mat=PAINT,
        seg=1,
    )


def _rim(bm) -> None:
    cbox(bm, (0.0, BY - 0.05, 2.93), (0.18, 0.04, 0.16), r=0.012, mat=ORANGE)
    for sx in (-0.05, 0.05):
        for z in (2.88, 2.98):
            screw(bm, (sx, BY - 0.071, z), (0.0, -1.0, 0.0), 0.007, mat=ORANGE)
    for sx in (-0.06, 0.06):  # gussets under the ring
        rod(
            bm,
            (sx, BY - 0.07, 2.87),
            (sx * 0.8, RIM_Y + RIM_R - 0.02, RIM_Z - 0.005),
            0.009,
            seg=8,
            mat=ORANGE,
        )
    rod(bm, (0.0, BY - 0.07, RIM_Z), (0.0, RIM_Y + RIM_R, RIM_Z), 0.012, seg=10, mat=ORANGE)
    ring(bm, RIM_R, 0.02, (0.0, RIM_Y, RIM_Z), seg=40, tseg=2, mat=ORANGE)
    for k in range(12):  # net hooks
        a = 2.0 * math.pi * (k + 0.5) / 12.0
        ring(
            bm,
            0.008,
            0.004,
            (RIM_R * math.cos(a), RIM_Y + RIM_R * math.sin(a), RIM_Z - 0.016),
            axis=(-math.sin(a), math.cos(a), 0.0),
            seg=8,
            tseg=1,
            mat=ORANGE,
        )


def _net(bm) -> None:
    levels = [
        (RIM_Z - 0.02, RIM_R),
        (RIM_Z - 0.14, RIM_R * 0.86),
        (RIM_Z - 0.27, RIM_R * 0.72),
        (RIM_Z - 0.4, RIM_R * 0.6),
    ]
    n = 12
    for li in range(len(levels) - 1):
        (z0, r0), (z1, r1) = levels[li], levels[li + 1]
        off0, off1 = (li % 2) * 0.5, ((li + 1) % 2) * 0.5
        for k in range(n):
            a0 = 2.0 * math.pi * (k + off0) / n
            for d in (-0.5, 0.5):
                a1 = 2.0 * math.pi * (k + off0 + d + (off1 - off0) * 0.0) / n
                p0 = (r0 * math.cos(a0), RIM_Y + r0 * math.sin(a0), z0)
                p1 = (r1 * math.cos(a1), RIM_Y + r1 * math.sin(a1), z1)
                rod(bm, p0, p1, 0.0045, seg=6, mat=PAINT)
    for z, r in levels[1:]:  # knots
        for k in range(n):
            a = 2.0 * math.pi * (k + (levels.index((z, r)) % 2) * 0.5) / n
            lathe(
                bm,
                [(0.003, -0.006), (0.008, 0.0), (0.003, 0.006)],
                (r * math.cos(a), RIM_Y + r * math.sin(a), z),
                seg=6,
                mat=PAINT,
            )


def _ball(bm) -> None:
    prof = []
    for k in range(13):
        a = math.pi * k / 12.0
        prof.append((max(0.003, 0.12 * math.sin(a)), 0.12 - 0.12 * math.cos(a)))
    lathe(bm, prof, (0.42, 0.38, 0.0), seg=24, mat=ORANGE)
    ring(bm, 0.118, 0.004, (0.42, 0.38, 0.12), seg=24, tseg=1, mat=IRON)  # seam
    ring(bm, 0.118, 0.004, (0.42, 0.38, 0.12), axis=(1.0, 0.0, 0.0), seg=24, tseg=1, mat=IRON)


PARTS = [
    Part("", SLOTS, (_footing, _post, _backboard, _rim, _net, _ball), uv_scale=1.0, sharp_deg=40.0)
]


def build():
    from scenes.vintage_old_school.assets._craft_prop import build_parts

    return build_parts(ASSET_ID, PARTS)


if __name__ == "__main__":
    run(ASSET_ID, PARTS, OUT_BLEND)
