"""Standalone asset builder: ext_school_nameplate_sign (0.06 x 0.36 x 1.45 m), craft_kit.

Vertical school name plaque hung on the gate pier (+X wall, face toward -X): a thick hardwood
board with eased arrises, a bolection frame moulding round the lettering field, a small cornice
cap and a drip moulding at the foot, four brass dome studs and two brass wall cleats.
The lettering decal lives on the child ``_Face`` panel (kept from the old build).
Origin bottom-centre. Slots: 0 = desk wood, 1 = brass (``SLOT_METAL_IRON`` remapped).
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scenes.vintage_old_school.assets._craft_prop import (  # noqa: E402
    Part,
    box,
    cbox,
    lathe,
    run,
    sweep,
)

ASSET_ID = "ext_school_nameplate_sign"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"
SLOTS = ["SLOT_WOOD_DESK", "SLOT_METAL_IRON"]
WX, DY, HZ = 0.06, 0.36, 1.45
WOOD, BRASS = 0, 1
FX = -WX * 0.5  # front (lettering) face


def _board(bm) -> None:
    box(bm, 0.004, 0.0, 0.03, WX - 0.008, DY - 0.03, HZ - 0.075, r=0.008, seg=3)
    # cornice cap and foot drip moulding, both proud of the board
    box(bm, -0.002, 0.0, HZ - 0.045, WX + 0.004, DY, 0.026, r=0.008, seg=3)
    sweep(
        bm,
        0.012,
        0.012,
        [(FX - 0.006, -DY * 0.5 + 0.01, HZ - 0.052), (FX - 0.006, DY * 0.5 - 0.01, HZ - 0.052)],
        r=0.005,
        up=(0.0, 0.0, 1.0),
        ease=0.003,
        seg=3,
    )  # bed mould under the cap
    sweep(
        bm,
        0.012,
        0.012,
        [(FX - 0.006, -DY * 0.5 + 0.01, 0.038), (FX - 0.006, DY * 0.5 - 0.01, 0.038)],
        r=0.005,
        up=(0.0, 0.0, 1.0),
        ease=0.003,
        seg=3,
    )
    box(bm, 0.0, 0.0, HZ - 0.02, WX - 0.012, DY - 0.02, 0.02, r=0.007, seg=3)
    box(bm, -0.002, 0.0, 0.0, WX + 0.004, DY, 0.032, r=0.008, seg=3)


def _frame(bm) -> None:
    y, z0, z1 = DY * 0.5 - 0.024, 0.052, HZ - 0.07
    x = FX - 0.002
    path = [(x, -y, z0), (x, -y, z1), (x, y, z1), (x, y, z0)]
    sweep(bm, 0.022, 0.014, path, r=0.006, up=(-1.0, 0.0, 0.0), closed=True, seg=4)
    # carved paterae where the frame mitres meet
    for yy in (-y, y):
        for zz in (z0, z1):
            lathe(
                bm,
                [
                    (0.004, 0.0),
                    (0.016, 0.0),
                    (0.017, 0.003),
                    (0.012, 0.007),
                    (0.008, 0.006),
                    (0.004, 0.01),
                ],
                (x - 0.006, yy, zz),
                axis=(-1.0, 0.0, 0.0),
                seg=16,
            )
    # inner bead
    y2, z2, z3 = y - 0.018, z0 + 0.018, z1 - 0.018
    path = [(x, -y2, z2), (x, -y2, z3), (x, y2, z3), (x, y2, z2)]
    sweep(bm, 0.006, 0.006, path, r=0.0026, up=(-1.0, 0.0, 0.0), closed=True, seg=3)


def _brass(bm) -> None:
    for sy in (-DY * 0.5 + 0.024, DY * 0.5 - 0.024):
        for sz in (0.028 + 0.02, HZ - 0.068):
            lathe(
                bm,
                [
                    (0.0085, 0.0),
                    (0.0095, 0.0015),
                    (0.009, 0.003),
                    (0.0075, 0.005),
                    (0.005, 0.007),
                    (0.002, 0.008),
                ],
                (FX - 0.009, sy, sz),
                axis=(-1.0, 0.0, 0.0),
                seg=16,
                mat=BRASS,
            )
    for sz in (0.3, HZ - 0.3):  # wall cleats on the back
        cbox(bm, (WX * 0.5 - 0.004, 0.0, sz), (0.008, 0.12, 0.04), r=0.003, mat=BRASS)


def _face(bm) -> None:
    box(bm, FX - 0.0045, 0.0, 0.07, 0.005, DY - 0.11, HZ - 0.16, r=0.001)


PARTS = [
    Part("", SLOTS, (_board, _frame, _brass), uv_scale=1.5, sharp_deg=35.0),
    Part("Face", ["SLOT_WALL_PLASTER"], (_face,), uv_scale=1.0, smooth=False),
]


def build():
    from scenes.vintage_old_school.assets._craft_prop import build_parts

    return build_parts(ASSET_ID, PARTS)


if __name__ == "__main__":
    run(ASSET_ID, PARTS, OUT_BLEND)
