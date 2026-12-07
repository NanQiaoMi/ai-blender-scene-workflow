"""Standalone asset builder: prop_corridor_cage_lamp (0.26 x 0.26 x 0.24 m), craft_kit.

Ceiling-hung industrial cage lamp: a screwed ceiling canopy, a threaded neck, a spun conical
shade with a rolled rim, the frosted globe in its screw collar, and a wire guard of six bent
ribs tied by two hoops into a bottom cap nut. Top touches the ceiling at z = 0.24.
Origin bottom-centre. Slot 0 = iron (the globe shares it, as before).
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

ASSET_ID = "prop_corridor_cage_lamp"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"
SLOTS = ["SLOT_METAL_IRON"]
TOP = 0.24


def _canopy(bm) -> None:
    lathe(
        bm,
        [
            (0.004, TOP),
            (0.058, TOP),
            (0.06, TOP - 0.004),
            (0.052, TOP - 0.018),
            (0.02, TOP - 0.022),
        ],
        (0.0, 0.0, 0.0),
        seg=24,
    )
    for k in range(3):
        a = 2.0 * math.pi * k / 3.0 + 0.5
        screw(bm, (0.045 * math.cos(a), 0.045 * math.sin(a), TOP - 0.012), (0.0, 0.0, -1.0), 0.004)
    # threaded neck: alternating collars
    prof = [(0.012, TOP - 0.022)]
    for k in range(5):
        z = TOP - 0.026 - k * 0.008
        prof += [(0.014, z), (0.011, z - 0.004)]
    prof.append((0.016, 0.17))
    lathe(bm, prof, (0.0, 0.0, 0.0), seg=14)


def _shade(bm) -> None:
    lathe(
        bm,
        [
            (0.004, 0.176),
            (0.03, 0.176),
            (0.06, 0.168),
            (0.1, 0.152),
            (0.124, 0.142),
            (0.124, 0.138),
            (0.004, 0.152),
        ],
        (0.0, 0.0, 0.0),
        seg=32,
    )
    ring(bm, 0.124, 0.007, (0.0, 0.0, 0.139), seg=32)
    lathe(
        bm, [(0.034, 0.0), (0.036, 0.004), (0.036, 0.022), (0.03, 0.026)], (0.0, 0.0, 0.124), seg=20
    )  # globe screw collar


def _globe(bm) -> None:
    prof = []
    for k in range(9):
        a = math.pi * k / 8.0
        prof.append((max(0.003, 0.058 * math.sin(a)), 0.09 + 0.058 * math.cos(a)))
    lathe(bm, prof[::-1], (0.0, 0.0, 0.0), seg=20)


def _cage(bm) -> None:
    r0 = 0.072
    for k in range(6):
        a = 2.0 * math.pi * k / 6.0
        c, s = math.cos(a), math.sin(a)
        pts = []
        for j in range(7):
            t = j / 6.0
            z = 0.13 - t * 0.11
            rr = max(r0 * math.sin(math.pi * (0.25 + 0.75 * t)), 0.012)
            pts.append((rr * c, rr * s, z))
        sweep(bm, 0.005, 0.005, pts, r=0.0022, up=(-s, c, 0.0), ease=0.001)
    for z, rr in ((0.115, 0.07), (0.07, 0.068)):
        ring(bm, rr, 0.005, (0.0, 0.0, z), seg=24)
    lathe(
        bm, [(0.003, 0.0), (0.014, 0.006), (0.016, 0.016), (0.01, 0.024)], (0.0, 0.0, 0.0), seg=12
    )


PARTS = [Part("", SLOTS, (_canopy, _shade, _globe, _cage), uv_scale=3.0, sharp_deg=35.0)]


def build():
    from scenes.vintage_old_school.assets._craft_prop import build_parts

    return build_parts(ASSET_ID, PARTS)


if __name__ == "__main__":
    run(ASSET_ID, PARTS, OUT_BLEND)
