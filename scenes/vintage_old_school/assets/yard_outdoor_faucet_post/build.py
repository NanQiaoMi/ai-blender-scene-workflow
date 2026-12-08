"""Standalone asset builder: yard_outdoor_faucet_post (0.48 x 0.48 x 0.92 m), craft_kit.

School-yard tap post: a rimmed concrete splash basin with a sunken floor and a slotted iron
drain grate, a chamfered concrete pillar with a cap and a drip groove, a brass wall flange,
elbowed supply pipe and bibcock with a T-handle and hose nozzle, and an enamel bucket with a
wire bail resting in the basin. Origin bottom-centre. Slots: 0 = concrete, 1 = iron / brass.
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
    lathe,
    ring,
    rod,
    run,
    screw,
    sweep,
)

ASSET_ID = "yard_outdoor_faucet_post"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"
SLOTS = ["SLOT_CONCRETE_AGED", "SLOT_METAL_IRON"]
CONC, IRON = 0, 1
W = 0.48
PY = 0.12  # pillar centre y
SPOUT = (0.0, -0.08, 0.7)


def _basin(bm) -> None:
    box(bm, 0.0, 0.0, 0.0, W, W, 0.06, r=0.012, seg=2)
    for sy in (-1.0, 1.0):
        box(bm, 0.0, sy * (W * 0.5 - 0.035), 0.06, W, 0.07, 0.08, r=0.014, seg=2)
    for sx in (-1.0, 1.0):
        box(bm, sx * (W * 0.5 - 0.035), 0.0, 0.06, 0.07, W - 0.14, 0.08, r=0.014, seg=2)
    box(bm, 0.0, -0.06, 0.06, 0.15, 0.15, 0.006, r=0.003, mat=IRON)  # grate frame
    for gi in range(-3, 4):
        box(bm, gi * 0.018, -0.06, 0.066, 0.008, 0.13, 0.008, r=0.002, mat=IRON)


def _pillar(bm) -> None:
    box(bm, 0.0, PY, 0.06, 0.2, 0.2, 0.78, r=0.016, seg=2)
    box(bm, 0.0, PY, 0.84, 0.25, 0.25, 0.04, r=0.012, seg=2)
    box(bm, 0.0, PY, 0.88, 0.22, 0.22, 0.03, r=0.012, seg=2)
    lathe(bm, [(0.004, 0.0), (0.06, 0.0), (0.03, 0.01), (0.004, 0.012)], (0.0, PY, 0.91), seg=4)
    box(bm, 0.0, PY, 0.82, 0.21, 0.21, 0.01, r=0.004)  # drip band
    box(bm, 0.0, PY, 0.1, 0.214, 0.214, 0.02, r=0.006)  # skirting band


def _tap(bm) -> None:
    y_face = PY - 0.1
    lathe(
        bm,
        [(0.004, 0.0), (0.04, 0.0), (0.04, 0.006), (0.022, 0.014), (0.018, 0.02)],
        (0.0, y_face, 0.74),
        axis=(0.0, -1.0, 0.0),
        seg=16,
        mat=IRON,
    )
    for k in range(3):
        a = 2.0 * math.pi * k / 3.0 + 0.3
        screw(
            bm,
            (0.03 * math.cos(a), y_face - 0.006, 0.74 + 0.03 * math.sin(a)),
            (0.0, -1.0, 0.0),
            0.0045,
            mat=IRON,
        )
    sweep(
        bm,
        0.03,
        0.03,
        [(0.0, y_face - 0.01, 0.74), (0.0, -0.06, 0.74), (0.0, -0.08, 0.725), (0.0, -0.08, 0.7)],
        r=0.014,
        up=(1.0, 0.0, 0.0),
        seg=3,
        ease=0.004,
        mat=IRON,
    )
    lathe(
        bm,
        [(0.018, 0.0), (0.024, 0.006), (0.024, 0.026), (0.018, 0.032)],
        (0.0, -0.04, 0.74),
        axis=(0.0, -1.0, 0.0),
        seg=12,
        mat=IRON,
    )  # valve body
    rod(bm, (0.0, -0.045, 0.765), (0.0, -0.045, 0.8), 0.006, seg=8, mat=IRON)
    rod(bm, (-0.04, -0.045, 0.806), (0.04, -0.045, 0.806), 0.007, seg=8, mat=IRON, ease=0.004)
    for sx in (-1.0, 1.0):
        lathe(
            bm,
            [(0.004, 0.0), (0.011, 0.004), (0.004, 0.012)],
            (sx * 0.04, -0.045, 0.806),
            axis=(sx, 0.0, 0.0),
            seg=8,
            mat=IRON,
        )
    lathe(
        bm,
        [(0.004, 0.0), (0.016, 0.0), (0.018, -0.01), (0.014, -0.034), (0.011, -0.04)],
        SPOUT,
        seg=12,
        mat=IRON,
    )  # hose nozzle
    for z in (0.686, 0.676):
        ring(bm, 0.016, 0.004, (0.0, SPOUT[1], z), seg=12, tseg=1, mat=IRON)


def _bucket(bm) -> None:
    c = (0.08, -0.08, 0.06)
    lathe(
        bm,
        [
            (0.004, 0.0),
            (0.075, 0.0),
            (0.078, 0.006),
            (0.098, 0.2),
            (0.102, 0.206),
            (0.096, 0.206),
            (0.072, 0.012),
            (0.004, 0.012),
        ],
        c,
        seg=24,
        mat=IRON,
    )
    ring(bm, 0.1, 0.008, (c[0], c[1], c[2] + 0.204), seg=24, tseg=1, mat=IRON)
    for z in (0.06, 0.14):
        ring(bm, 0.079 + z * 0.1, 0.005, (c[0], c[1], c[2] + z), seg=24, tseg=1, mat=IRON)
    pts = []
    for k in range(9):
        a = math.pi * k / 8.0
        pts.append(
            (
                c[0] + 0.1 * math.cos(a),
                c[1] + 0.03 * math.sin(a) * 0.0,
                c[2] + 0.19 + 0.09 * math.sin(a),
            )
        )
    sweep(bm, 0.005, 0.005, pts, r=0.0022, up=(0.0, 1.0, 0.0), ease=0.001, mat=IRON)
    for sx in (-1.0, 1.0):
        lathe(
            bm,
            [(0.004, 0.0), (0.012, 0.0), (0.012, 0.006), (0.004, 0.008)],
            (c[0] + sx * 0.099, c[1], c[2] + 0.18),
            axis=(sx, 0.0, 0.0),
            seg=8,
            mat=IRON,
        )


PARTS = [Part("", SLOTS, (_basin, _pillar, _tap, _bucket), uv_scale=2.0, sharp_deg=40.0)]


def build():
    from scenes.vintage_old_school.assets._craft_prop import build_parts

    return build_parts(ASSET_ID, PARTS)


if __name__ == "__main__":
    run(ASSET_ID, PARTS, OUT_BLEND)
