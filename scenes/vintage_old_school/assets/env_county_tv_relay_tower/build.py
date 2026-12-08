"""Standalone asset builder: env_county_tv_relay_tower, craft_kit (P6c-5).

The county lattice-steel TV and radio relay tower (电视转播铁塔), split out of the old
``env_county_landmarks_tower`` group mesh. Built around its own axis: four concrete footings
with anchor plates, four tapering corner legs painted in red / white aviation sections, a
horizontal girt and X-bracing in every bay, a gridded service platform with a guardrail at
the dish level, two microwave relay dishes with feed struts, a ladder up the centre, a top
platform, an antenna mast with cross dipoles and a red warning beacon.

Slots (lookdev assigns by index): 0 red paint, 1 concrete, 2 white paint, 3 iron.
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
    box,
    lathe,
    ring,
    rod,
    run,
)

ASSET_ID = "env_county_tv_relay_tower"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"
SLOTS = [
    "SLOT_BRICK_RED",
    "SLOT_CONCRETE_AGED",
    "SLOT_WALL_PLASTER",
    "SLOT_METAL_IRON",
]
RED, CONC, WHITE, IRON = range(4)

H = 31.0
LEVELS = 7
BASE_W = 2.6
DISH_Z = 22.0


def half_w(z: float) -> float:
    return BASE_W * (1.0 - 0.78 * z / H)


def _corners(z: float) -> list[tuple[float, float, float]]:
    w = half_w(z)
    return [(-w, -w, z), (w, -w, z), (w, w, z), (-w, w, z)]


def _lattice(bm) -> None:
    for c in _corners(0.0):  # footings and anchor plates
        box(bm, c[0], c[1], 0.0, 0.8, 0.8, 0.5, r=0.02, mat=CONC)
        box(bm, c[0], c[1], 0.5, 0.5, 0.5, 0.15, r=0.015, mat=CONC)
        box(bm, c[0], c[1], 0.65, 0.36, 0.36, 0.03, r=0.004, mat=IRON)
    dz = H / LEVELS
    for li in range(LEVELS):
        z0, z1 = li * dz, (li + 1) * dz
        z0 = max(z0, 0.68)
        paint = RED if li % 2 == 0 else WHITE
        c0, c1 = _corners(z0), _corners(z1)
        for k in range(4):
            kn = (k + 1) % 4
            rod(bm, c0[k], c1[k], 0.11, r1=0.09, seg=6, mat=paint)  # leg
            rod(bm, c1[k], c1[kn], 0.06, seg=6, mat=paint)  # girt
            rod(bm, c0[k], c1[kn], 0.04, seg=6, mat=IRON)  # X-brace
            rod(bm, c0[kn], c1[k], 0.04, seg=6, mat=IRON)
        for k in range(4):  # plan diagonals stiffen each girt
            rod(bm, c1[k], c1[(k + 2) % 4], 0.03, seg=6, mat=IRON)
    rod(bm, (0.0, 0.0, 0.68), (0.0, 0.0, H), 0.05, seg=6, mat=IRON)  # ladder stiles + rungs
    rod(bm, (0.4, 0.0, 0.68), (0.4, 0.0, H), 0.03, seg=6, mat=IRON)
    for k in range(int((H - 1.0) / 0.6)):
        z = 1.0 + k * 0.6
        rod(bm, (0.0, 0.0, z), (0.4, 0.0, z), 0.015, seg=6, mat=IRON)


def _platform(bm, z: float, w: float) -> None:
    box(bm, 0.0, 0.0, z, 2.0 * w, 2.0 * w, 0.08, r=0.01, mat=IRON)
    for k in range(9):  # deck grating bars
        t = -w + k * w / 4.0
        rod(bm, (t, -w, z + 0.09), (t, w, z + 0.09), 0.02, seg=6, mat=IRON)
    corners = [(-w, -w), (w, -w), (w, w), (-w, w)]
    for k in range(4):
        (ax, ay), (bx, by) = corners[k], corners[(k + 1) % 4]
        rod(bm, (ax, ay, z), (ax, ay, z + 1.1), 0.03, seg=6, mat=IRON)
        for rz in (0.55, 1.1):
            rod(bm, (ax, ay, z + rz), (bx, by, z + rz), 0.03, seg=6, mat=IRON)
        rod(
            bm,
            ((ax + bx) / 2, (ay + by) / 2, z),
            ((ax + bx) / 2, (ay + by) / 2, z + 1.1),
            0.025,
            seg=6,
            mat=IRON,
        )


def _equipment(bm) -> None:
    _platform(bm, DISH_Z, half_w(DISH_Z) + 0.55)
    _platform(bm, H, half_w(H) + 0.35)
    for sy in (-1.0, 1.0):  # microwave dishes facing +/-Y
        y = sy * (half_w(DISH_Z) + 0.55)
        lathe(
            bm,
            [
                (0.004, 0.32),
                (0.25, 0.3),
                (0.5, 0.22),
                (0.7, 0.08),
                (0.74, 0.0),
                (0.7, 0.0),
                (0.004, 0.0),
            ],
            (0.0, y, DISH_Z + 1.1),
            axis=(0.0, sy, 0.0),
            seg=20,
            mat=WHITE,
        )
        ring(
            bm,
            0.74,
            0.03,
            (0.0, y + sy * 0.32, DISH_Z + 1.1),
            axis=(0.0, 1.0, 0.0),
            seg=20,
            tseg=6,
            mat=WHITE,
        )
        for k in range(3):  # feed struts to the horn
            a = 2.0 * math.pi * k / 3.0
            rod(
                bm,
                (0.68 * math.cos(a), y + sy * 0.3, DISH_Z + 1.1 + 0.68 * math.sin(a)),
                (0.0, y + sy * 0.85, DISH_Z + 1.1),
                0.015,
                seg=6,
                mat=IRON,
            )
        lathe(
            bm,
            [(0.004, 0.0), (0.08, 0.0), (0.05, 0.12), (0.004, 0.12)],
            (0.0, y + sy * 0.82, DISH_Z + 1.1),
            axis=(0.0, sy, 0.0),
            seg=8,
            mat=IRON,
        )
        rod(bm, (0.0, y - sy * 0.3, DISH_Z + 0.1), (0.0, y, DISH_Z + 1.1), 0.05, seg=6, mat=IRON)
    # antenna mast, dipole crosses and beacon
    rod(bm, (0.0, 0.0, H), (0.0, 0.0, 35.2), 0.09, r1=0.04, seg=10, mat=WHITE)
    for k, z in enumerate((32.2, 33.2, 34.2)):
        a = math.pi / 4.0 * (k % 2)
        for b in (a, a + math.pi / 2.0):
            rod(
                bm,
                (-0.5 * math.cos(b), -0.5 * math.sin(b), z),
                (0.5 * math.cos(b), 0.5 * math.sin(b), z),
                0.02,
                seg=6,
                mat=IRON,
            )
    lathe(
        bm,
        [(0.004, 0.0), (0.12, 0.0), (0.18, 0.1), (0.18, 0.24), (0.1, 0.36), (0.004, 0.4)],
        (0.0, 0.0, 35.2),
        seg=12,
        mat=RED,
    )


PARTS = [Part("", SLOTS, (_lattice, _equipment), uv_scale=0.8, sharp_deg=40.0)]


def build():
    from scenes.vintage_old_school.assets._craft_prop import build_parts

    return build_parts(ASSET_ID, PARTS)


if __name__ == "__main__":
    run(ASSET_ID, PARTS, OUT_BLEND)
