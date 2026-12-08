"""Standalone asset builder: ext_wall_lantern_vintage (0.34 x 0.28 x 0.42 m), craft_kit.

Facade swan-neck porch lantern on the +X wall: a turned wall rosette with screws, a swept
round-section gooseneck arm with a scrolled brace and collars, a spun enamel shade with a
rolled rim and a finial cap, a screw-collar lamp holder and a frosted bulb. Origin
bottom-centre. Slot 0 = iron.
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
    lathe,
    ring,
    run,
    screw,
    sweep,
)

ASSET_ID = "ext_wall_lantern_vintage"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"
SLOTS = ["SLOT_METAL_IRON"]
WALL_X = 0.161
SX = -0.065  # shade axis
X_NEG = (-1.0, 0.0, 0.0)


def _rosette(bm) -> None:
    lathe(
        bm,
        [
            (0.004, 0.0),
            (0.056, 0.0),
            (0.058, 0.004),
            (0.05, 0.014),
            (0.026, 0.02),
            (0.02, 0.03),
            (0.004, 0.032),
        ],
        (WALL_X, 0.0, 0.3),
        axis=X_NEG,
        seg=20,
    )
    for k in range(4):
        a = 2.0 * math.pi * k / 4.0 + math.pi / 4.0
        screw(bm, (WALL_X - 0.01, 0.042 * math.cos(a), 0.3 + 0.042 * math.sin(a)), X_NEG, 0.004)


def _arm_pt(t: float) -> tuple[float, float, float]:
    x0 = WALL_X - 0.03
    return (x0 + (SX - x0) * t, 0.0, 0.3 + 0.1 * math.sin(math.pi * t))


def _arm(bm) -> None:
    pts = [_arm_pt(i / 16.0) for i in range(17)]
    sweep(bm, 0.022, 0.022, pts, r=0.0105, up=(0.0, 1.0, 0.0), ease=0.003, seg=3)
    # scrolled brace from below the rosette up under the arm
    br = []
    for i in range(12):
        t = i / 11.0
        br.append((WALL_X - 0.03 - 0.12 * t, 0.0, 0.25 + 0.1 * t - 0.025 * math.sin(math.pi * t)))
    sweep(bm, 0.012, 0.012, br, r=0.0055, up=(0.0, 1.0, 0.0), ease=0.002)
    for t in (0.12, 0.88):  # collars square to the arm
        x, _, z = _arm_pt(t)
        dx = SX - WALL_X + 0.03
        dz = 0.1 * math.pi * math.cos(math.pi * t)
        n = math.hypot(dx, dz)
        ring(bm, 0.013, 0.007, (x, 0.0, z), axis=(dx / n, 0.0, dz / n), seg=14)


def _shade(bm) -> None:
    lathe(
        bm,
        [
            (0.004, 0.262),
            (0.02, 0.262),
            (0.024, 0.24),
            (0.045, 0.218),
            (0.09, 0.18),
            (0.13, 0.15),
            (0.136, 0.142),
            (0.13, 0.14),
            (0.088, 0.17),
            (0.04, 0.205),
            (0.004, 0.214),
        ],
        (SX, 0.0, 0.0),
        seg=32,
    )
    ring(bm, 0.134, 0.008, (SX, 0.0, 0.142), seg=32)
    lathe(
        bm,
        [(0.004, 0.0), (0.012, 0.004), (0.008, 0.014), (0.012, 0.022), (0.003, 0.034)],
        (SX, 0.0, 0.258),
        seg=12,
    )  # finial cap
    lathe(
        bm, [(0.022, 0.0), (0.025, 0.004), (0.025, 0.034), (0.02, 0.04)], (SX, 0.0, 0.172), seg=16
    )  # lamp holder


def _bulb(bm) -> None:
    cz, r = 0.048, 0.046
    prof = [(0.003, 0.0)]
    for k in range(1, 9):
        a = math.pi * k / 10.0
        prof.append((r * math.sin(a), cz - r * math.cos(a)))
    prof += [(0.022, cz + r * 0.98), (0.016, 0.176)]
    lathe(bm, prof, (SX, 0.0, 0.0), seg=20)


PARTS = [Part("", SLOTS, (_rosette, _arm, _shade, _bulb), uv_scale=3.0, sharp_deg=35.0)]


def build():
    from scenes.vintage_old_school.assets._craft_prop import build_parts

    return build_parts(ASSET_ID, PARTS)


if __name__ == "__main__":
    run(ASSET_ID, PARTS, OUT_BLEND)
