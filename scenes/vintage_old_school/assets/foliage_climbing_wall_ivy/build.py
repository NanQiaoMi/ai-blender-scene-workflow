"""Standalone asset builder: foliage_climbing_wall_ivy, craft_kit (P6c-5).

Boston ivy / creeper (爬山虎) climbing a brick wall: the wall plane is on the +X side of the
asset, seven woody vines meander up it with short side runners, and sprig cards fan out from
every node toward -X (each card keeps its own [0, 1] UVs for the alpha leaf texture).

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
    hash01,
    leaf_card,
    limb,
    run,
)

ASSET_ID = "foliage_climbing_wall_ivy"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"
SLOTS = ["SLOT_FOLIAGE_LEAF", "SLOT_BARK_TREE"]
LEAF, BARK = range(2)

VINES = 7
NODES = 20
HEIGHT = 4.95
WALL_X = 0.02  # vines hug this plane


def _path(v: int) -> list[tuple[float, float, float]]:
    base = -1.2 + v * 0.4
    out = []
    for s in range(NODES + 1):
        t = s / NODES
        y = base + 0.16 * math.sin(t * 5.2 + v * 1.1)
        out.append(
            (WALL_X - 0.012 * math.cos(t * 7.0 + v), y, t * HEIGHT * (0.82 + 0.18 * hash01(v, 2)))
        )
    return out


def _vines(bm) -> None:
    for v in range(VINES):
        pts = _path(v)
        trunk = [
            pts[0],
            (pts[0][0], pts[0][1], 0.1),
            (pts[0][0], pts[0][1], 0.2),
            *pts[3::2],
        ]  # roots leave the ground upright
        limb(
            bm,
            trunk,
            [0.016 - 0.011 * k / (len(trunk) - 1) for k in range(len(trunk))],
            segs=6,
            n=16,
            mat=BARK,
        )
        for s in range(3, NODES - 1, 4):  # side runners
            p = pts[s]
            side = 1.0 if (s + v) % 2 else -1.0
            q = (WALL_X - 0.01, p[1] + side * 0.12, p[2] + 0.12)
            r = (WALL_X - 0.008, p[1] + side * 0.2, p[2] + 0.3)
            limb(bm, [p, q, r], [0.007, 0.005, 0.003], segs=4, n=4, mat=BARK)


def _leaves(bm) -> None:
    for v in range(VINES):
        pts = _path(v)
        for s in range(1, NODES + 1):
            p = pts[s]
            for side in (-1.0, 1.0):
                j = hash01(v * 41 + s, 1 if side > 0 else 2)
                half = 0.1 + 0.06 * j
                pos = (
                    WALL_X - 0.05 - 0.07 * j,
                    p[1] + side * (0.06 + 0.05 * j),
                    max(0.2, p[2] + 0.04 * side),
                )
                nrm = (-1.0, side * 0.35 * j, 0.25 - 0.3 * j)
                leaf_card(bm, pos, nrm, half, math.tau * hash01(s, v + 7), bow=0.25, mat=LEAF)


PARTS = [Part("", SLOTS, (_leaves, _vines), uv_scale=4.0, sharp_deg=60.0)]


def build():
    from scenes.vintage_old_school.assets._craft_prop import build_parts

    return build_parts(ASSET_ID, PARTS)


if __name__ == "__main__":
    run(ASSET_ID, PARTS, OUT_BLEND)
