"""Standalone asset builder: yard_trash_bin_vintage (0.42 x 0.42 x 0.78 m), craft_kit.

Old school-yard litter bin: a chamfered concrete pad, a ribbed green enamel steel drum with
rolled rim beads and a riveted seam strap, a galvanised liner collar, two side uprights with
pivot bolts carrying a domed green rain hood with a rolled lip and a knob finial, and a few
crumpled paper scraps inside. Origin bottom-centre.
Slots: 0 = iron, 1 = concrete, 2 = green enamel, 3 = paper.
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
    hash01,
    lathe,
    ring,
    rod,
    run,
    screw,
    sweep,
)

ASSET_ID = "yard_trash_bin_vintage"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"
SLOTS = ["SLOT_METAL_IRON", "SLOT_CONCRETE_AGED", "SLOT_DADO_GREEN", "SLOT_WALL_PLASTER"]
IRON, CONC, GREEN, PAPER = range(4)


def _pad(bm) -> None:
    box(bm, 0.0, 0.0, 0.0, 0.42, 0.42, 0.048, r=0.012, seg=2, mat=CONC)


def _drum(bm) -> None:
    lathe(
        bm,
        [
            (0.004, 0.048),
            (0.158, 0.048),
            (0.165, 0.056),
            (0.172, 0.18),
            (0.18, 0.186),
            (0.18, 0.198),
            (0.174, 0.205),
            (0.178, 0.36),
            (0.186, 0.366),
            (0.186, 0.378),
            (0.18, 0.385),
            (0.184, 0.556),
            (0.192, 0.564),
            (0.194, 0.578),
            (0.186, 0.588),
            (0.166, 0.586),
            (0.158, 0.57),
            (0.152, 0.07),
            (0.004, 0.07),
        ],
        (0.0, 0.0, 0.0),
        seg=32,
        mat=GREEN,
    )
    sweep(
        bm,
        0.022,
        0.004,
        [(0.0, -0.172, 0.07), (0.0, -0.185, 0.55)],
        r=0.0015,
        up=(0.0, -1.0, 0.0),
        mat=GREEN,
        seg=1,
    )  # seam strap
    for k in range(6):
        z = 0.1 + k * 0.088
        t = (z - 0.07) / 0.48
        screw(bm, (0.0, -(0.172 + 0.013 * t) - 0.004, z), (0.0, -1.0, 0.0), 0.0045)
    lathe(
        bm,
        [(0.148, 0.42), (0.156, 0.42), (0.16, 0.596), (0.152, 0.6), (0.145, 0.598), (0.144, 0.43)],
        (0.0, 0.0, 0.0),
        seg=28,
    )  # liner collar
    ring(bm, 0.155, 0.008, (0.0, 0.0, 0.598), seg=28, tseg=1)


def _hood(bm) -> None:
    for sx in (-1.0, 1.0):
        box(bm, sx * 0.188, 0.0, 0.54, 0.014, 0.036, 0.17, r=0.004)
        lathe(
            bm,
            [(0.004, 0.0), (0.014, 0.0), (0.014, 0.008), (0.008, 0.014)],
            (sx * 0.196, 0.0, 0.69),
            axis=(sx, 0.0, 0.0),
            seg=8,
        )
        for z in (0.56, 0.6):
            screw(bm, (sx * 0.196, 0.0, z), (sx, 0.0, 0.0), 0.004)
    lathe(
        bm,
        [
            (0.2, 0.672),
            (0.21, 0.68),
            (0.212, 0.692),
            (0.2, 0.7),
            (0.182, 0.74),
            (0.14, 0.764),
            (0.095, 0.776),
            (0.04, 0.784),
            (0.004, 0.785),
        ],
        (0.0, 0.0, 0.0),
        seg=32,
        mat=GREEN,
    )
    ring(bm, 0.205, 0.01, (0.0, 0.0, 0.676), seg=32, tseg=1, mat=GREEN)
    lathe(
        bm,
        [(0.004, 0.0), (0.016, 0.0), (0.018, 0.006), (0.01, 0.012), (0.014, 0.022), (0.004, 0.026)],
        (0.0, 0.0, 0.782),
        seg=12,
    )
    rod(bm, (-0.188, 0.0, 0.69), (-0.16, 0.0, 0.70), 0.006, seg=6)


def _paper(bm) -> None:
    for i, (px, py, pz, pr) in enumerate(
        (
            (-0.05, 0.04, 0.46, 0.038),
            (0.06, -0.03, 0.47, 0.034),
            (0.0, 0.05, 0.49, 0.03),
            (-0.03, -0.06, 0.46, 0.028),
        )
    ):
        prof = []
        for k in range(6):
            a = math.pi * k / 5.0
            jr = 0.75 + 0.5 * hash01(i, k)
            prof.append((max(0.003, pr * jr * math.sin(a)), pr - pr * math.cos(a)))
        lathe(bm, prof, (px, py, pz - pr), seg=7, mat=PAPER)


PARTS = [Part("", SLOTS, (_pad, _drum, _hood, _paper), uv_scale=2.5, sharp_deg=35.0)]


def build():
    from scenes.vintage_old_school.assets._craft_prop import build_parts

    return build_parts(ASSET_ID, PARTS)


if __name__ == "__main__":
    run(ASSET_ID, PARTS, OUT_BLEND)
