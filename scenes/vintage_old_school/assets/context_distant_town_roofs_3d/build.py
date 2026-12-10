"""Standalone asset builder: context_distant_town_roofs_3d, far-distance kit (D4/D7 PR4).

A 1980s mountain-county town quarter seen from 100 m+ (six placements ring the campus):
24 varied two- to five-storey blocks, ~75% weathered red brick and ~25% warm stucco, built on
`blender_lib.kits.far_town` instead of boxes. Long facades are piers and spandrels around real
window holes over a dark core (set-back framed windows, sills, lintels, ~20% warmly lit), floor
belts and plinths. Swept clay-tile gable roofs carry course ribs, ridge rolls, verges and
gutters. There are shop awnings, balconies with balusters and laundry, brick chimneys with flue
pots, legged water tanks, Yagi aerials, dormers and solar heaters, plus walled courtyard trees
built from tapered limbs and leaf cards.

The layout (positions, sizes, floor counts and which block has which fixture) is the old box
cluster's, so the skyline and every placement keep their silhouette.
Slots (lookdev assigns by index, unchanged): 0 brick, 1 roof tile, 2 stucco / cream cloth,
3 dark glazing, 4 concrete, 5 iron, 6 coral laundry, 7 sky-blue laundry, 8 foliage, 9 lit room.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from blender_lib.kits.far_town import far_building  # noqa: E402
from scenes.vintage_old_school.assets._craft_prop import (  # noqa: E402
    Part,
    box,
    hash01,
    leaf_cluster,
    limb,
    run,
)

ASSET_ID = "context_distant_town_roofs_3d"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"
SLOTS = [
    "SLOT_BRICK_RED",
    "SLOT_ROOF_TILE",
    "SLOT_WALL_PLASTER",
    "SLOT_CHALKBOARD",
    "SLOT_CONCRETE_AGED",
    "SLOT_METAL_IRON",
    "SLOT_BRICK_RED",
    "SLOT_DADO_GREEN",
    "SLOT_FOLIAGE_LEAF",
    "SLOT_WALL_PLASTER",
]
BRICK, TILE, RENDER, DARK, CONC, IRON, CORAL, SKY, LEAF, LIT = range(10)
ROLES = {
    "brick": BRICK,
    "roof_tile": TILE,
    "render": RENDER,
    "dark": DARK,
    "trim": CONC,
    "metal": IRON,
    "cloth_a": CORAL,
    "cloth_b": SKY,
    "lit": LIT,
}


#: The old cluster's layout is off-centre by this much; subtracting it keeps the asset
#: bottom-centred (the manifest placements were moved by the same offset once, so the
#: buildings stay where they stood in the world).
CENTRE = (3.025, 0.175)


def layout() -> list[dict]:
    """The 24 blocks of the old cluster, inside its 92 x 64 m footprint."""
    out = []
    for i in range(24):
        col, row = i % 6, i // 6
        floors = 2 + (i % 4)
        out.append(
            {
                "x": -38.0 + col * 15.2 + (row % 2) * 3.2 - CENTRE[0],
                "y": -23.0 + row * 15.2 + ((i * 5) % 3 - 1) * 1.6 - CENTRE[1],
                "w": 9.2 + (i % 4) * 1.9,
                "d": 6.8 + ((i + 1) % 3) * 1.5,
                "floors": floors,
                "wall": "render" if i % 4 == 3 else "brick",
                "seed": i,
                "awning": i % 2 == 0,
                "balconies": floors >= 3,
                "chimney": i % 2 == 0,
                "tank": floors >= 4 and i % 3 == 0,
                "aerial": i % 2 == 1,
                "dormer": i % 3 == 1,
                "solar": i % 3 == 2,
                "yard": col < 5 and i % 3 == 0,
            }
        )
    return out


def _buildings(bm) -> None:
    for b in layout():
        far_building(bm, b, ROLES)


def _yards(bm) -> None:
    """Brick courtyard walls with concrete coping and a tree behind each."""
    for b in layout():
        if not b["yard"]:
            continue
        wx, wy = b["x"] + b["w"] / 2 + 1.65, b["y"] - 0.4
        box(bm, wx, wy, 0.0, 3.2, 0.24, 1.05, r=0.02, seg=1, mat=BRICK)
        box(bm, wx, wy, 1.05, 3.28, 0.3, 0.08, r=0.02, seg=1, mat=CONC)
        tx, ty, s = wx, b["y"] + 0.75, b["seed"]
        limb(
            bm,
            [(tx, ty, 0.03), (tx + 0.1, ty, 1.6), (tx - 0.05, ty + 0.1, 3.0)],
            [0.2, 0.15, 0.08],
            segs=7,
            n=6,
            mat=BRICK,
        )
        for k, (ox, oy, oz) in enumerate(((0.7, 0.3, 2.9), (-0.6, 0.45, 3.1), (0.1, -0.6, 2.8))):
            limb(
                bm,
                [(tx, ty, 2.2 + 0.2 * k), (tx + ox, ty + oy, oz + 0.3)],
                [0.08, 0.04],
                segs=5,
                n=3,
                mat=BRICK,
            )
        crowns = (
            (0.0, 0.0, 3.85, 1.15),
            (0.78, 0.42, 3.35, 0.92),
            (-0.72, 0.55, 3.45, 0.96),
            (0.15, -0.76, 3.3, 0.88),
        )
        for k, (ox, oy, oz, r) in enumerate(crowns):
            leaf_cluster(
                bm,
                (tx + ox, ty + oy, oz),
                (r, r * 0.95, r * 0.8),
                s * 7 + k,
                cards=18,
                size=0.7 + 0.2 * hash01(s, k),
                mat=LEAF,
            )


PARTS = [Part("", SLOTS, (_buildings, _yards), uv_scale=0.4, sharp_deg=40.0)]


def build():
    from scenes.vintage_old_school.assets._craft_prop import build_parts

    return build_parts(ASSET_ID, PARTS)


if __name__ == "__main__":
    run(ASSET_ID, PARTS, OUT_BLEND)
