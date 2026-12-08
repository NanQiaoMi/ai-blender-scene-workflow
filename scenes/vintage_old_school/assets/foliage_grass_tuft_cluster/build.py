"""Standalone asset builder: foliage_grass_tuft_cluster, craft_kit (P6c-5).

Radial clump of arching grass blades (scattered along the courtyard edges by
``scatter_courtyard_grass``): each blade is a pointed, cambered loft that leans out from the
crown and droops toward its tip, in three height bands so the clump has a soft dome outline.

Slots (lookdev assigns by index): 0 leaf.
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from blender_lib.craft_kit import add_loft, blade_rings  # noqa: E402
from scenes.vintage_old_school.assets._craft_prop import Part, hash01, run  # noqa: E402

ASSET_ID = "foliage_grass_tuft_cluster"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"
SLOTS = ["SLOT_FOLIAGE_LEAF"]
LEAF = 0

BLADES = 28
WIDTHS = (0.012, 0.014, 0.013, 0.011, 0.008, 0.004, 0.001)


def _blades(bm) -> None:
    for i in range(BLADES):
        a = 2.0 * math.pi * (i + 0.35 * hash01(i, 1)) / BLADES
        band = i % 3
        root_r = 0.015 + 0.03 * hash01(i, 2)
        h = (0.13, 0.18, 0.23)[band] * (0.9 + 0.15 * hash01(i, 3))
        lean = 0.05 + 0.1 * band / 2.0 + 0.04 * hash01(i, 4)
        out = (math.cos(a), math.sin(a), 0.0)
        start = (root_r * out[0], root_r * out[1], 0.0)
        end = (start[0] + lean * out[0], start[1] + lean * out[1], h)
        rings = blade_rings(start, end, WIDTHS, 0.0018, out, camber=0.002)
        n = len(rings) - 1
        bent = []
        for k, ring in enumerate(rings):  # droop the upper blade outward and down
            t = k / n
            dx = 0.06 * (0.6 + band * 0.3) * t * t
            dz = -0.35 * dx
            bent.append(
                [(p[0] + dx * out[0], p[1] + dx * out[1], max(0.0, p[2] + dz)) for p in ring]
            )
        add_loft(bm, bent, mat_idx=LEAF)


PARTS = [Part("", SLOTS, (_blades,), uv_scale=4.0, sharp_deg=70.0)]


def build():
    from scenes.vintage_old_school.assets._craft_prop import build_parts

    return build_parts(ASSET_ID, PARTS)


if __name__ == "__main__":
    run(ASSET_ID, PARTS, OUT_BLEND)
