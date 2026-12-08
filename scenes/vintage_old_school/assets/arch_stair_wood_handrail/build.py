"""Standalone asset builder: arch_stair_wood_handrail (0.12 x 3.10 x 1.05 m rail), craft_kit.

Stair balustrade following the lower flight (run 3.10 m along +Y, rise 1.95 m): turned
wrought-iron balusters with collars and foot shoes screwed to the stringer, square newel posts
with turned finials at both ends, a sloped iron sub-rail, and a moulded "mushroom" wooden
handrail swept along the pitch with eased ends and a scrolled drop at the foot.
Origin bottom-centre of the first baluster run. Slots: 0 = desk wood, 1 = iron.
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
    screw,
    sweep,
)

ASSET_ID = "arch_stair_wood_handrail"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"
SLOTS = ["SLOT_WOOD_DESK", "SLOT_METAL_IRON"]
DY, RISE = 3.10, 1.95
N_POSTS = 14
RAIL_Z = 0.985  # handrail centre above the nosing line
WOOD, IRON = 0, 1


def _line_z(y: float) -> float:
    """Nosing line height at ``y`` (0 at the foot, RISE at the head)."""
    return (y + DY * 0.5) / DY * RISE


def _balusters(bm) -> None:
    for i in range(1, N_POSTS - 1):
        y = -DY * 0.5 + i / (N_POSTS - 1) * DY
        z0 = _line_z(y)
        top = RAIL_Z - 0.05
        # shoe plate screwed to the stringer, then the turned bar with two collars
        box(bm, 0.0, y, z0, 0.034, 0.034, 0.008, r=0.002, mat=IRON)
        screw(bm, (0.0, y, z0 + 0.008), (0.0, 0.0, 1.0), 0.0035, mat=IRON)
        lathe(
            bm,
            [
                (0.009, 0.0),
                (0.009, 0.06),
                (0.013, 0.07),
                (0.013, 0.085),
                (0.008, 0.095),
                (0.007, top * 0.5 - 0.02),
                (0.012, top * 0.5),
                (0.007, top * 0.5 + 0.02),
                (0.0075, top - 0.03),
                (0.011, top - 0.02),
                (0.009, top),
            ],
            (0.0, y, z0 + 0.008),
            seg=8,
            mat=IRON,
        )


def _newels(bm) -> None:
    for y in (-DY * 0.5, DY * 0.5):
        z0 = _line_z(y)
        h = RAIL_Z + 0.04
        box(bm, 0.0, y, z0, 0.082, 0.082, 0.05, r=0.006, mat=WOOD)  # plinth
        box(bm, 0.0, y, z0 + 0.05, 0.068, 0.068, h - 0.08, r=0.008, mat=WOOD)
        box(bm, 0.0, y, z0 + h - 0.03, 0.082, 0.082, 0.026, r=0.008, mat=WOOD)  # cap
        lathe(
            bm,
            [(0.022, 0.0), (0.03, 0.012), (0.018, 0.03), (0.024, 0.05), (0.004, 0.072)],
            (0.0, y, z0 + h - 0.004),
            seg=12,
            mat=WOOD,
        )


def _rails(bm) -> None:
    y0, y1 = -DY * 0.5 + 0.04, DY * 0.5 - 0.04
    a = (0.0, y0, _line_z(y0) + RAIL_Z - 0.045)
    b = (0.0, y1, _line_z(y1) + RAIL_Z - 0.045)
    sweep(bm, 0.032, 0.02, [a, b], r=0.005, up=(1.0, 0.0, 0.0), mat=IRON, ease=0.004)
    # moulded handrail: broad rounded top over a narrower neck
    ya, yb = -DY * 0.5 - 0.02, DY * 0.5 + 0.02
    top = [(0.0, ya, _line_z(ya) + RAIL_Z + 0.008), (0.0, yb, _line_z(yb) + RAIL_Z + 0.008)]
    neck = [(0.0, ya, _line_z(ya) + RAIL_Z - 0.026), (0.0, yb, _line_z(yb) + RAIL_Z - 0.026)]
    sweep(bm, 0.03, 0.078, top, r=0.013, up=(1.0, 0.0, 0.0), mat=WOOD, ease=0.008, seg=3)
    sweep(bm, 0.022, 0.046, neck, r=0.006, up=(1.0, 0.0, 0.0), mat=WOOD, ease=0.004)
    # scrolled drop easing the rail down into the foot newel
    yf = -DY * 0.5 - 0.02
    zf = _line_z(yf) + RAIL_Z + 0.008
    sweep(
        bm,
        0.03,
        0.07,
        [
            (0.0, yf + 0.05, zf + 0.03),
            (0.0, yf, zf),
            (0.0, yf - 0.03, zf - 0.04),
            (0.0, yf - 0.025, zf - 0.075),
        ],
        r=0.012,
        up=(1.0, 0.0, 0.0),
        mat=WOOD,
        ease=0.008,
        seg=3,
    )
    # rail brackets on the head newel side
    for y in (-0.6, 0.6):
        z = _line_z(y) + RAIL_Z - 0.065
        cbox(bm, (0.0, y, z), (0.012, 0.03, 0.03), r=0.003, mat=IRON)


PARTS = [Part("", SLOTS, (_balusters, _newels, _rails), uv_scale=1.5)]


def build():
    from scenes.vintage_old_school.assets._craft_prop import build_parts

    return build_parts(ASSET_ID, PARTS)


if __name__ == "__main__":
    run(ASSET_ID, PARTS, OUT_BLEND)
