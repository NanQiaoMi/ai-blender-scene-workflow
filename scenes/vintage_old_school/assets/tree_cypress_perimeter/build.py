"""Standalone asset builder: tree_cypress_perimeter, craft_kit (P6c-5).

Columnar Chinese arborvitae / cypress (侧柏) planted along the campus wall: a flared, ridged
trunk with ascending branch limbs, and a dense flame-shaped crown built from lumpy foliage
cores wrapped in outward-facing alpha sprig cards (each card keeps its own [0, 1] UVs).

Slots (lookdev assigns by index): 0 bark, 1 leaf.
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
    leaf_cluster,
    limb,
    run,
)

ASSET_ID = "tree_cypress_perimeter"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"
SLOTS = ["SLOT_BARK_TREE", "SLOT_FOLIAGE_LEAF"]
BARK, LEAF = range(2)

H = 5.4
TOP = 4.95  # top of the leader


def crown_r(z: float) -> float:
    """Flame silhouette: swells to ~1.1 m at 1.8 m, tapers to a point at the top."""
    rise = min(1.0, max(0.0, (z - 0.55) / 1.1))
    fall = max(0.0, 1.0 - max(0.0, z - 1.8) / (H - 1.8)) ** 0.85
    return 1.14 * rise**0.6 * fall


def _trunk(bm) -> None:
    limb(
        bm,
        [
            (0.0, 0.0, 0.0),
            (0.0, 0.0, 0.35),
            (0.0, 0.0, 0.7),
            (0.02, 0.01, 1.6),
            (-0.01, 0.02, 3.4),
            (0.0, 0.0, TOP),
        ],
        [0.17, 0.13, 0.115, 0.1, 0.06, 0.012],
        segs=12,
        n=14,
        mat=BARK,
        bark=0.08,
    )
    for k in range(14):  # ascending limbs feeding the crown
        z = 0.75 + k * 0.27
        a = k * 2.39996 + 0.4
        reach = crown_r(z + 0.5) * 0.7
        tip = (reach * math.cos(a), reach * math.sin(a), z + 0.75)
        mid = (tip[0] * 0.45, tip[1] * 0.45, z + 0.3)
        limb(bm, [(0.0, 0.0, z), mid, tip], [0.035, 0.022, 0.008], segs=6, n=5, mat=BARK)


def _crown(bm) -> None:
    from blender_lib.craft_kit import add_mesh, leaf_cluster_mesh

    z, k = 0.85, 0
    while z < H - 0.35:
        r = crown_r(z)
        # D2: dense core of small separate leaves instead of a closed spheroid.
        core = (r * 0.62, r * 0.62, 0.42)
        add_mesh(
            bm,
            leaf_cluster_mesh(
                (0.0, 0.0, z),
                core,
                130 + k,
                leaves=int(60 + 260 * r * r),
                leaf_len=0.085,
                leaf_w=0.05,
                shell=0.25,
            ),
            mat_idx=LEAF,
        )
        subs = 3 if r > 0.45 else 2
        for s in range(subs):
            a = 2.0 * math.pi * (s + hash01(k, 5)) / subs
            c = (r * 0.42 * math.cos(a), r * 0.42 * math.sin(a), z + 0.12 * hash01(k, s))
            rr = max(0.18, r * 0.58)
            leaf_cluster(bm, c, (rr, rr, 0.4), 160 + k * 5 + s, cards=24, size=0.44, mat=LEAF)
        z += 0.36
        k += 1
    leaf_cluster(bm, (0.0, 0.0, H - 0.3), (0.12, 0.12, 0.26), 199, cards=10, size=0.3, mat=LEAF)


PARTS = [Part("", SLOTS, (_trunk, _crown), uv_scale=1.0, sharp_deg=60.0)]


def build():
    from scenes.vintage_old_school.assets._craft_prop import build_parts

    return build_parts(ASSET_ID, PARTS)


if __name__ == "__main__":
    run(ASSET_ID, PARTS, OUT_BLEND)
