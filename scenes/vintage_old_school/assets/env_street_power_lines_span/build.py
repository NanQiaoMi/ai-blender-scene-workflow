"""Standalone asset builder: env_street_power_lines_span, craft_kit (P6c-4).

One 11 m span of bare overhead conductors between two ``env_street_utility_poles`` (placed by
manifest ``instances`` at every gap of a pole row): four sagging catenaries tied onto the outer
pin insulators of both crossarms, a wrapped binding tie at each end, and a Stockbridge
vibration damper (messenger rod with two cast weights) near both ends of the upper pair.

Local frame: X runs pole to pole, the poles stand at x = +-5.5 (the insulators sit
``INSULATOR_X`` in front of the trunk axis), origin bottom-centre of the lowest sag, so an
instance goes at the pole row's ground height + :data:`MOUNT_Z`. Slot: 0 iron.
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
    lathe,
    rod,
    run,
)

ASSET_ID = "env_street_power_lines_span"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"
SLOTS = ["SLOT_METAL_IRON"]
IRON = 0

SPAN = 11.0
SAG = 0.52
WIRE_R = 0.008
INSULATOR_X = 0.122  # crossarm insulator offset from the trunk axis (see the pole build)
GROOVES = ((-0.56, 7.93), (0.56, 7.93), (-0.56, 7.33), (0.56, 7.33))  # (y, z) above the pole foot
MOUNT_Z = min(z for _, z in GROOVES) - SAG - WIRE_R  # pole foot -> this asset's origin
N_SEG = 36


def _catenary_scale():
    # Match both pin heights and the specified sag at mid-span.
    lo, hi = SPAN / 10, SPAN * SPAN / (4 * SAG)
    for _ in range(40):
        a = (lo + hi) / 2
        if a * (math.cosh(SPAN / (2 * a)) - 1) > SAG:
            lo = a
        else:
            hi = a
    return (lo + hi) / 2


SCALE = _catenary_scale()


def _circle(radius, count=24):
    return [
        (radius * math.cos(math.tau * i / count), radius * math.sin(math.tau * i / count))
        for i in range(count)
    ]


def _z(z_groove: float, t: float) -> float:
    return z_groove - SAG - MOUNT_Z + SCALE * (math.cosh(SPAN * (t - 0.5) / SCALE) - 1)


def _x(t: float) -> float:
    return -SPAN * 0.5 + INSULATOR_X + SPAN * t


def _wires(bm) -> None:
    from blender_lib.craft_kit import add_sweep

    for y, zg in GROOVES:
        path = [(_x(i / N_SEG), y, _z(zg, i / N_SEG)) for i in range(N_SEG + 1)]
        add_sweep(bm, _circle(WIRE_R), path, end_ease=0.002, mat_idx=IRON)
        # Continuous four-turn helical tie following the conductor at each pin.
        for end, sign in ((0, 1), (1, -1)):
            tie = []
            for k in range(81):
                t = end + sign * (0.022 + 0.006 * k / 20) / SPAN
                angle = k * math.tau / 20
                tie.append(
                    (_x(t), y + 0.010 * math.cos(angle), _z(zg, t) + 0.010 * math.sin(angle))
                )
            add_sweep(bm, _circle(0.002, 20), tie, up=(1, 0, 0), end_ease=0.0006, mat_idx=IRON)


def _cast_weight():
    # Cast iron bell ends with a continuous 14 mm rolled shoulder.
    arc = [
        (0.012 + 0.014 * math.sin(i * math.pi / 8), 0.014 * (1 - math.cos(i * math.pi / 8)))
        for i in range(5)
    ]
    return [(0.0, 0.0), *arc, *((r, 0.095 - z) for r, z in reversed(arc)), (0.0, 0.095)]


def _dampers(bm) -> None:
    for y, zg in GROOVES[:2]:
        for t in (0.07, 0.93):
            x, z = _x(t), _z(zg, t)
            rod(bm, (x, y, z), (x, y, z - 0.07), 0.006, seg=20, mat=IRON)  # clamp drop
            lathe(
                bm,
                [(0.004, 0.0), (0.014, 0.0), (0.016, 0.02), (0.004, 0.03)],
                (x, y, z - 0.002),
                axis=(0.0, 0.0, -1.0),
                seg=20,
                mat=IRON,
            )
            rod(bm, (x - 0.16, y, z - 0.07), (x + 0.16, y, z - 0.07), 0.005, seg=20, mat=IRON)
            for s in (-1.0, 1.0):
                lathe(
                    bm,
                    _cast_weight(),
                    (x + s * 0.16, y, z - 0.07),
                    axis=(s, 0.0, 0.0),
                    seg=20,
                    mat=IRON,
                )


PARTS = [Part("", SLOTS, (_wires, _dampers), uv_scale=1.0, sharp_deg=40.0)]


def build():
    from scenes.vintage_old_school.assets._craft_prop import build_parts

    return build_parts(ASSET_ID, PARTS)


if __name__ == "__main__":
    run(ASSET_ID, PARTS, OUT_BLEND)
