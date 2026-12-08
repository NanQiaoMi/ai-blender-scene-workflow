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

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scenes.vintage_old_school.assets._craft_prop import (  # noqa: E402
    Part,
    lathe,
    ring,
    rod,
    run,
    sweep,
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
N_SEG = 18


def _z(z_groove: float, t: float) -> float:
    return z_groove - SAG * 4.0 * t * (1.0 - t) - MOUNT_Z


def _x(t: float) -> float:
    return -SPAN * 0.5 + INSULATOR_X + SPAN * t


def _wires(bm) -> None:
    for y, zg in GROOVES:
        path = [(_x(i / N_SEG), y, _z(zg, i / N_SEG)) for i in range(N_SEG + 1)]
        sweep(bm, 2 * WIRE_R, 2 * WIRE_R, path, r=WIRE_R * 0.9, mat=IRON)
        for t in (0.0, 1.0):  # wrapped binding tie at the insulator
            for k in range(4):
                dx = (0.025 + 0.018 * k) * (1.0 if t == 0.0 else -1.0)
                ring(
                    bm,
                    WIRE_R + 0.003,
                    0.004,
                    (_x(t) + dx, y, _z(zg, t)),
                    axis=(1.0, 0.0, 0.0),
                    seg=8,
                    tseg=1,
                    mat=IRON,
                )


def _dampers(bm) -> None:
    for y, zg in GROOVES[:2]:
        for t in (0.07, 0.93):
            x, z = _x(t), _z(zg, t)
            rod(bm, (x, y, z), (x, y, z - 0.06), 0.006, seg=6, mat=IRON)  # clamp drop
            lathe(
                bm,
                [(0.004, 0.0), (0.014, 0.0), (0.016, 0.02), (0.004, 0.03)],
                (x, y, z - 0.002),
                axis=(0.0, 0.0, -1.0),
                seg=8,
                mat=IRON,
            )
            rod(bm, (x - 0.16, y, z - 0.07), (x + 0.16, y, z - 0.07), 0.005, seg=6, mat=IRON)
            for s in (-1.0, 1.0):
                lathe(
                    bm,
                    [
                        (0.004, 0.0),
                        (0.018, 0.0),
                        (0.026, 0.03),
                        (0.026, 0.07),
                        (0.02, 0.09),
                        (0.004, 0.095),
                    ],
                    (x + s * 0.16, y, z - 0.07),
                    axis=(s, 0.0, 0.0),
                    seg=10,
                    mat=IRON,
                )


PARTS = [Part("", SLOTS, (_wires, _dampers), uv_scale=1.0, sharp_deg=40.0)]


def build():
    from scenes.vintage_old_school.assets._craft_prop import build_parts

    return build_parts(ASSET_ID, PARTS)


if __name__ == "__main__":
    run(ASSET_ID, PARTS, OUT_BLEND)
