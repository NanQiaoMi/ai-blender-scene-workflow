"""Standalone asset builder: foliage_flowerbed_shrubs, craft_kit (P6c-5).

Mixed flowerbed planting (花坛灌木) inside the courtyard bed: seven rounded boxwood /
gardenia shrubs of varied size, each a lumpy foliage core on short woody stems, wrapped in a
skin of outward sprig cards, plus low filler clumps between them so no soil gap reads as a hole.

Slots (lookdev assigns by index): 0 leaf, 1 bark.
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
    blob,
    hash01,
    leaf_cluster,
    limb,
    run,
)

ASSET_ID = "foliage_flowerbed_shrubs"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"
SLOTS = ["SLOT_FOLIAGE_LEAF", "SLOT_BARK_TREE"]
LEAF, BARK = range(2)

# (x, y, crown radius, crown centre height)
SHRUBS = [
    (-1.1, -0.42, 0.42, 0.38),
    (-0.35, 0.32, 0.48, 0.42),
    (0.45, -0.3, 0.44, 0.4),
    (1.15, 0.25, 0.4, 0.36),
    (0.0, -0.08, 0.46, 0.46),
    (-0.88, 0.42, 0.36, 0.32),
    (0.95, -0.46, 0.38, 0.34),
]
FILLERS = [(-0.62, -0.05), (0.72, 0.0), (-0.1, 0.55), (0.3, -0.62), (-1.35, 0.1), (1.38, -0.2)]


def _shrubs(bm) -> None:
    for i, (x, y, r, z) in enumerate(SHRUBS):
        blob(bm, (x, y, z), (r * 0.78, r * 0.74, r * 0.5), 310 + i, noise=0.22, flat=0.45, mat=LEAF)
        leaf_cluster(
            bm,
            (x, y, z + 0.03),
            (r, r * 0.92, r * 0.56),
            330 + i,
            cards=34,
            size=0.34,
            shell=0.7,
            mat=LEAF,
        )
        for k in range(4):
            a = 2.0 * math.pi * (k + hash01(i, k)) / 4.0
            tip = (x + r * 0.45 * math.cos(a), y + r * 0.45 * math.sin(a), z * 0.8)
            limb(
                bm,
                [
                    (x + 0.03 * math.cos(a), y + 0.03 * math.sin(a), 0.0),
                    (x + 0.03 * math.cos(a), y + 0.03 * math.sin(a), 0.05),
                    (x + r * 0.2 * math.cos(a), y + r * 0.2 * math.sin(a), z * 0.35),
                    tip,
                ],
                [0.018, 0.016, 0.012, 0.006],
                segs=5,
                n=3,
                mat=BARK,
            )


def _fillers(bm) -> None:
    for i, (x, y) in enumerate(FILLERS):
        blob(
            bm,
            (x, y, 0.2),
            (0.2, 0.18, 0.1),
            360 + i,
            noise=0.25,
            lon=9,
            lat=5,
            flat=0.7,
            mat=LEAF,
        )
        leaf_cluster(
            bm, (x, y, 0.22), (0.22, 0.2, 0.1), 370 + i, cards=12, size=0.22, shell=0.7, mat=LEAF
        )


PARTS = [Part("", SLOTS, (_shrubs, _fillers), uv_scale=1.5, sharp_deg=60.0)]


def build():
    from scenes.vintage_old_school.assets._craft_prop import build_parts

    return build_parts(ASSET_ID, PARTS)


if __name__ == "__main__":
    run(ASSET_ID, PARTS, OUT_BLEND)
