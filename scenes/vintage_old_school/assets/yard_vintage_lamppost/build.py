"""Standalone asset builder: yard_vintage_lamppost (0.65 x 0.65 x 4.20 m), craft_kit.

Cast-iron yard lamppost: a turned, fluted base pedestal with an access door, a tapered shaft
with collars and a ladder-rest bar, a swept cantilever arm with a scroll brace, a wide enamel
hood with a rolled rim and a finial, and the lamp holder with a frosted bulb. The pole stands
at the origin; the lamp hangs toward +X as before. Origin bottom-centre of the pole.
Slot 0 = iron.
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
    cbox,
    lathe,
    ring,
    rod,
    run,
    screw,
    sweep,
)

ASSET_ID = "yard_vintage_lamppost"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"
SLOTS = ["SLOT_METAL_IRON"]
LX = 0.34  # lamp axis x
SHAFT_Z0, SHAFT_Z1 = 0.85, 3.92


def _base(bm) -> None:
    lathe(
        bm,
        [
            (0.004, 0.0),
            (0.18, 0.0),
            (0.18, 0.03),
            (0.165, 0.045),
            (0.17, 0.16),
            (0.15, 0.19),
            (0.12, 0.36),
            (0.13, 0.38),
            (0.1, 0.42),
            (0.085, 0.75),
            (0.095, 0.77),
            (0.07, 0.82),
            (0.062, 0.85),
        ],
        (0.0, 0.0, 0.0),
        seg=24,
    )
    for k in range(12):  # flutes on the pedestal
        a = 2.0 * math.pi * k / 12.0
        rod(
            bm,
            (0.098 * math.cos(a), 0.098 * math.sin(a), 0.44),
            (0.084 * math.cos(a), 0.084 * math.sin(a), 0.72),
            0.01,
            seg=6,
            ease=0.004,
        )
    cbox(bm, (-0.164, 0.0, 0.095), (0.012, 0.11, 0.11), r=0.004)  # access door
    screw(bm, (-0.171, 0.0, 0.095), (-1.0, 0.0, 0.0), 0.006)


def _shaft(bm) -> None:
    lathe(bm, [(0.058, 0.0), (0.036, SHAFT_Z1 - SHAFT_Z0)], (0.0, 0.0, SHAFT_Z0), seg=16)
    for z, r in ((1.2, 0.058), (2.6, 0.05), (3.7, 0.042)):
        lathe(
            bm,
            [(r - 0.004, -0.02), (r + 0.008, -0.01), (r + 0.008, 0.01), (r - 0.004, 0.02)],
            (0.0, 0.0, z),
            seg=16,
        )
    rod(bm, (0.0, -0.3, 3.5), (0.0, 0.3, 3.5), 0.014, seg=8, ease=0.006)  # ladder rest
    for sy in (-0.3, 0.3):
        lathe(
            bm,
            [(0.004, 0.0), (0.02, 0.006), (0.004, 0.03)],
            (0.0, sy, 3.5),
            axis=(0.0, 1.0 if sy > 0 else -1.0, 0.0),
            seg=10,
        )
    lathe(
        bm, [(0.036, 0.0), (0.046, 0.02), (0.03, 0.05), (0.004, 0.08)], (0.0, 0.0, SHAFT_Z1), seg=14
    )  # top finial


def _arm(bm) -> None:
    pts = []
    for i in range(11):
        t = i / 10.0
        pts.append((0.03 + (LX - 0.03) * t, 0.0, 3.86 + 0.25 * math.sin(math.pi * t * 0.8)))
    sweep(bm, 0.036, 0.036, pts, r=0.016, up=(0.0, 1.0, 0.0), ease=0.004, seg=3)
    br = []
    for i in range(12):
        t = i / 11.0
        a = math.pi * 1.5 * t
        br.append(
            (0.03 + 0.2 * t + 0.03 * math.sin(a), 0.0, 3.62 + 0.3 * t - 0.03 * math.cos(a) + 0.03)
        )
    sweep(bm, 0.016, 0.016, br, r=0.007, up=(0.0, 1.0, 0.0), ease=0.003)
    for i in range(4):  # rivets along the brace
        x, _, z = br[2 + i * 3]
        ring(bm, 0.012, 0.006, (x, 0.0, z), axis=(0.0, 1.0, 0.0), seg=10)


def _lamp(bm) -> None:
    z_top = pts_top = 3.86 + 0.25 * math.sin(math.pi * 0.8)
    del pts_top
    rod(bm, (LX, 0.0, z_top), (LX, 0.0, 4.13), 0.012, seg=10)
    lathe(
        bm,
        [
            (0.004, 4.2),
            (0.03, 4.19),
            (0.05, 4.15),
            (0.12, 4.07),
            (0.2, 4.0),
            (0.21, 3.99),
            (0.2, 3.985),
            (0.11, 4.05),
            (0.04, 4.1),
            (0.004, 4.11),
        ],
        (LX, 0.0, 0.0),
        seg=32,
    )
    ring(bm, 0.205, 0.012, (LX, 0.0, 3.99), seg=32)
    lathe(
        bm, [(0.028, 0.0), (0.032, 0.006), (0.032, 0.05), (0.024, 0.056)], (LX, 0.0, 4.02), seg=16
    )
    prof = [(0.004, 3.86)]
    for k in range(1, 9):
        a = math.pi * k / 10.0
        prof.append((0.075 * math.sin(a), 3.94 - 0.075 * math.cos(a)))
    prof.append((0.03, 4.02))
    lathe(bm, prof, (LX, 0.0, 0.0), seg=20)


PARTS = [Part("", SLOTS, (_base, _shaft, _arm, _lamp), uv_scale=1.5, sharp_deg=35.0)]


def build():
    from scenes.vintage_old_school.assets._craft_prop import build_parts

    return build_parts(ASSET_ID, PARTS)


if __name__ == "__main__":
    run(ASSET_ID, PARTS, OUT_BLEND)
