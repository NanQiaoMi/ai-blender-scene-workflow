"""Standalone asset builder: ext_balcony_railing_l2 (0.12 x 12.0 x 1.08 m), craft_kit.

Second-floor balcony balustrade along Y: square newel posts every 2.40 m on base shoes with
moulded caps and ball finials, a moulded flat-bar handrail, an intermediate rail and a toe
rail, round pickets with collars between them, and a cast quatrefoil ring in the frieze of
each bay. Origin bottom-centre. Slot 0 = iron.
"""

from __future__ import annotations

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
    sweep,
)

ASSET_ID = "ext_balcony_railing_l2"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"
SLOTS = ["SLOT_METAL_IRON"]
DY, HZ = 12.0, 1.08
BAY = 2.40
N_BAYS = 5
PICKETS_PER_BAY = 12
TOE_Z, MID_Z = 0.08, HZ - 0.2
Y_AX = (0.0, 1.0, 0.0)


def _post_y(i: int) -> float:
    return -DY * 0.5 + i * BAY


def _rails(bm) -> None:
    y0, y1 = -DY * 0.5 + 0.03, DY * 0.5 - 0.03
    sweep(bm, 0.065, 0.032, [(0.0, y0, HZ - 0.03), (0.0, y1, HZ - 0.03)], r=0.012, seg=3)
    sweep(bm, 0.04, 0.016, [(0.0, y0, HZ - 0.054), (0.0, y1, HZ - 0.054)], r=0.006)
    sweep(bm, 0.03, 0.024, [(0.0, y0, MID_Z), (0.0, y1, MID_Z)], r=0.007)
    sweep(bm, 0.034, 0.028, [(0.0, y0, TOE_Z + 0.014), (0.0, y1, TOE_Z + 0.014)], r=0.007)


def _posts(bm) -> None:
    for i in range(N_BAYS + 1):
        y = _post_y(i)
        y = max(-DY * 0.5 + 0.035, min(DY * 0.5 - 0.035, y))
        box(bm, 0.0, y, 0.0, 0.12, 0.07, 0.014, r=0.004)  # base shoe
        box(bm, 0.0, y, 0.014, 0.07, 0.07, 0.04, r=0.008)
        box(bm, 0.0, y, 0.054, 0.055, 0.055, HZ - 0.12, r=0.006)
        box(bm, 0.0, y, HZ - 0.066, 0.07, 0.07, 0.02, r=0.006)  # cap
        lathe(
            bm,
            [
                (0.012, 0.0),
                (0.018, 0.006),
                (0.01, 0.012),
                (0.017, 0.02),
                (0.02, 0.028),
                (0.016, 0.038),
                (0.004, 0.044),
            ],
            (0.0, y, HZ - 0.046),
            seg=12,
        )


def _pickets(bm) -> None:
    for b in range(N_BAYS):
        ya, yb = _post_y(b) + 0.04, _post_y(b + 1) - 0.04
        for k in range(PICKETS_PER_BAY):
            y = ya + (k + 0.5) / PICKETS_PER_BAY * (yb - ya)
            rod(bm, (0.0, y, TOE_Z + 0.028), (0.0, y, HZ - 0.062), 0.008, seg=8)
            for z in (TOE_Z + 0.06, MID_Z - 0.03):
                lathe(
                    bm,
                    [(0.008, 0.0), (0.012, 0.006), (0.012, 0.014), (0.008, 0.02)],
                    (0.0, y, z),
                    seg=8,
                )
        # frieze ring with a centre boss between the middle pickets
        yc = (_post_y(b) + _post_y(b + 1)) * 0.5
        zc = (MID_Z + HZ - 0.062) * 0.5 + 0.005
        ring(bm, 0.055, 0.012, (0.0, yc, zc), axis=(1.0, 0.0, 0.0), seg=20)
        lathe(
            bm,
            [(0.004, 0.0), (0.018, 0.004), (0.014, 0.014), (0.004, 0.018)],
            (-0.009, yc, zc),
            axis=(1.0, 0.0, 0.0),
            seg=12,
        )


PARTS = [Part("", SLOTS, (_rails, _posts, _pickets), uv_scale=1.5, sharp_deg=35.0)]


def build():
    from scenes.vintage_old_school.assets._craft_prop import build_parts

    return build_parts(ASSET_ID, PARTS)


if __name__ == "__main__":
    run(ASSET_ID, PARTS, OUT_BLEND)
