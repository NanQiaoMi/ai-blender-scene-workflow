"""Standalone asset builder: prop_vintage_school_bell (0.22 x 0.14 x 0.26 m), craft_kit.

Wall-mounted electric school bell: a screwed back plate on the -X wall, a cast arm with a
diagonal brace, a coil housing with a terminal block, the spun gong dome with a rolled lip
and a centre nut, and the striker arm with its hammer ball. Origin bottom-centre.
Slot 0 = iron.
"""

from __future__ import annotations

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
)

ASSET_ID = "prop_vintage_school_bell"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"
SLOTS = ["SLOT_METAL_IRON"]
BX = 0.045  # bell axis x


def _mount(bm) -> None:
    cbox(bm, (-0.095, 0.0, 0.17), (0.018, 0.06, 0.18), r=0.005)
    for z in (0.1, 0.24):
        screw(bm, (-0.086, 0.0, z), (1.0, 0.0, 0.0), 0.006)
    rod(bm, (-0.088, 0.0, 0.236), (BX, 0.0, 0.236), 0.009, seg=10, ease=0.004)
    rod(bm, (-0.088, 0.0, 0.12), (-0.005, 0.0, 0.232), 0.006, seg=8, ease=0.003)
    # coil housing with terminal block under the arm
    lathe(
        bm,
        [(0.018, 0.0), (0.022, 0.006), (0.022, 0.05), (0.016, 0.058)],
        (-0.055, 0.0, 0.13),
        seg=14,
    )
    cbox(bm, (-0.074, 0.0, 0.112), (0.02, 0.034, 0.02), r=0.004)


def _gong(bm) -> None:
    lathe(
        bm,
        [
            (0.004, 0.226),
            (0.014, 0.222),
            (0.026, 0.202),
            (0.037, 0.168),
            (0.049, 0.118),
            (0.062, 0.074),
            (0.066, 0.062),
            (0.063, 0.056),
            (0.054, 0.058),
            (0.004, 0.06),
        ],
        (BX, 0.0, 0.0),
        seg=28,
    )
    ring(bm, 0.064, 0.006, (BX, 0.0, 0.059), seg=28)
    lathe(
        bm, [(0.008, 0.0), (0.011, 0.004), (0.011, 0.01), (0.004, 0.014)], (BX, 0.0, 0.222), seg=6
    )


def _striker(bm) -> None:
    rod(bm, (BX, 0.0, 0.07), (BX, 0.0, 0.036), 0.004, seg=8)
    rod(bm, (-0.055, 0.0, 0.135), (BX - 0.01, 0.0, 0.03), 0.004, seg=8, ease=0.002)
    lathe(
        bm,
        [(0.003, 0.0), (0.011, 0.004), (0.016, 0.016), (0.011, 0.028), (0.003, 0.032)],
        (BX, 0.0, 0.0),
        seg=12,
    )


PARTS = [Part("", SLOTS, (_mount, _gong, _striker), uv_scale=4.0, sharp_deg=35.0)]


def build():
    from scenes.vintage_old_school.assets._craft_prop import build_parts

    return build_parts(ASSET_ID, PARTS)


if __name__ == "__main__":
    run(ASSET_ID, PARTS, OUT_BLEND)
