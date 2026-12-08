"""Standalone asset builder: foliage_courtyard_hedge, craft_kit (P6c-5).

Clipped privet hedge row (修剪女贞绿篱) along the courtyard path, long axis on Y: a lumpy,
flat-topped clipped body (overlapping squashed foliage cores), a skin of outward sprig cards
so the silhouette breaks up against the light, and woody stems showing at the shaded foot.

Slots (lookdev assigns by index): 0 leaf, 1 bark.
"""

from __future__ import annotations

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

ASSET_ID = "foliage_courtyard_hedge"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"
SLOTS = ["SLOT_FOLIAGE_LEAF", "SLOT_BARK_TREE"]
LEAF, BARK = range(2)

N = 10
STEP = 0.4
Y0 = -STEP * (N - 1) / 2.0


def _body(bm) -> None:
    for i in range(N):
        y = Y0 + i * STEP
        z = 0.5 + 0.03 * (hash01(i, 1) - 0.5)
        blob(
            bm,
            (0.0, y, z),
            (0.3, 0.3, 0.36),
            200 + i,
            noise=0.12,
            lon=12,
            lat=7,
            flat=0.5,
            mat=LEAF,
        )
        leaf_cluster(
            bm,
            (0.0, y, z + 0.04),
            (0.3, 0.27, 0.36),
            240 + i,
            cards=30,
            size=0.3,
            shell=0.8,
            mat=LEAF,
        )


def _stems(bm) -> None:
    for i in range(N * 2):
        y = Y0 - 0.1 + i * STEP * 0.5
        x = 0.12 * (hash01(i, 3) - 0.5)
        lean = 0.1 * (hash01(i, 4) - 0.5)
        limb(
            bm,
            [(x, y, 0.0), (x, y, 0.05), (x + lean * 0.5, y, 0.12), (x + lean, y + 0.03, 0.26)],
            [0.016, 0.015, 0.012, 0.007],
            segs=5,
            n=3,
            mat=BARK,
        )


PARTS = [Part("", SLOTS, (_body, _stems), uv_scale=1.2, sharp_deg=60.0)]


def build():
    from scenes.vintage_old_school.assets._craft_prop import build_parts

    return build_parts(ASSET_ID, PARTS)


if __name__ == "__main__":
    run(ASSET_ID, PARTS, OUT_BLEND)
