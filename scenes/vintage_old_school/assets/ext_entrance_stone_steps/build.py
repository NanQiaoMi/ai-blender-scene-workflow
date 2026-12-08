"""Standalone asset builder: ext_entrance_stone_steps (4.44 x 2.62 x 0.57 m).

The raised stone entrance in front of the main door in refs/04 (Cam_04): a 1.90 m deep landing
level with the lobby floor and two 0.34 m treads below it, 0.15 m risers, 3.80 m clear between
two low stone cheek blocks.

* Treads are laid in three lengths of dressed stone with 6 mm joints, bullnosed fronts and a
  2 mm random set per stone so the arrisses never line up perfectly.
* The landing is paved in 0.60 x 0.45 m flags in staggered courses over a concrete bed.
* Cheek blocks carry a weathered coping with a chamfered arris; a coir doormat lies at the door.

Faces -Y, origin bottom-centre; the landing's back edge at local y = +1.29 meets the wall face.
"""

from __future__ import annotations

import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import bmesh  # noqa: E402
import bpy  # noqa: E402

from blender_lib.craft_kit import add_loft, add_rounded_box, profiled_slab_rings  # noqa: E402
from blender_lib.geo_primitives import build_mesh_object  # noqa: E402
from scenes.vintage_old_school.assets._geo_utils import run_build_and_save  # noqa: E402

ASSET_ID = "ext_entrance_stone_steps"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"

STONE, BED, MAT = 0, 1, 2  # SLOT_CONCRETE_AGED, SLOT_STUCCO_EXTERIOR, SLOT_WOOD_DESK (doormat)
W, CHEEK = 4.40, 0.30
CLEAR = W - 2 * CHEEK
RISER, TREAD, LANDING = 0.15, 0.34, 1.90
DEPTH = LANDING + 2 * TREAD
Y0, Y1 = -DEPTH * 0.5, DEPTH * 0.5
JOINT = 0.006
AXES = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))


def _box(bm, c, size, mat, r=0.006):
    add_rounded_box(bm, c, AXES, size, radius=r, segments=2, mat_idx=mat)


def _treads(bm, rng: random.Random) -> None:
    lengths = (1.30, 1.20, 1.30)
    for i in range(2):
        z_top = (i + 1) * RISER
        y_front = Y0 + i * TREAD
        # Concrete core so the stair body is solid behind the stone.
        _box(
            bm,
            (0.0, 0.5 * (y_front + 0.04 + Y1), (z_top - 0.02) * 0.5),
            (CLEAR, Y1 - y_front - 0.04, z_top - 0.02),
            BED,
            r=0.004,
        )
        x = -CLEAR * 0.5
        for ln in lengths:
            dz = rng.uniform(-0.002, 0.002)
            _box(  # tread stone with a bullnosed front
                bm,
                (x + ln * 0.5, y_front + (TREAD + 0.05) * 0.5 - 0.02, z_top - 0.035 + dz),
                (ln - JOINT, TREAD + 0.05, 0.07),
                STONE,
                r=0.022,
            )
            _box(  # riser stone set back 2 cm under the nosing
                bm,
                (x + ln * 0.5, y_front + 0.025, z_top - RISER + (RISER - 0.066) * 0.5),
                (ln - JOINT, 0.05, RISER - 0.066),
                STONE,
                r=0.005,
            )
            x += ln


def _landing(bm, rng: random.Random) -> None:
    y_front = Y0 + 2 * TREAD
    top = 3 * RISER
    _box(
        bm,
        (0.0, 0.5 * (y_front + Y1), (top - 0.04) * 0.5),
        (CLEAR, Y1 - y_front, top - 0.04),
        BED,
        r=0.004,
    )
    flag_w = 0.60
    rows = round((Y1 - y_front) / 0.45)
    d = (Y1 - y_front) / rows
    for r in range(rows):
        yc = y_front + d * (r + 0.5)
        widths = [flag_w * 0.5] if r % 2 else []
        rem = CLEAR - sum(widths)
        while rem > 1e-6:
            widths.append(min(flag_w, rem))
            rem -= widths[-1]
        nose = 0.02 if r == 0 else 0.0  # front course bullnosed over the top riser
        x = -CLEAR * 0.5
        for w in widths:
            _box(
                bm,
                (x + w * 0.5, yc - nose * 0.5, top - 0.02 + rng.uniform(-0.0025, 0.0015)),
                (w - JOINT, d - JOINT + nose, 0.04),
                STONE,
                r=0.018 if r == 0 else 0.006,
            )
            x += w


def _cheeks(bm) -> None:
    top = 3 * RISER + 0.12
    for sx in (-1.0, 1.0):
        xc = sx * (CLEAR + CHEEK) * 0.5
        _box(bm, (xc, 0.0, (top - 0.08) * 0.5), (CHEEK - 0.02, DEPTH, top - 0.08), STONE, r=0.008)
        add_loft(  # coping with an under-bevel and a weathered top arris
            bm,
            profiled_slab_rings(
                (xc, 0.0),
                top - 0.08,
                (CHEEK + 0.04, DEPTH + 0.04),
                edge=((0.02, 0.0), (0.0, 0.012), (0.0, 0.055), (0.018, 0.08)),
                corner_r=0.02,
            ),
            mat_idx=STONE,
        )


def build() -> bpy.types.Object:
    bm = bmesh.new()
    rng = random.Random(61)
    _treads(bm, rng)
    _landing(bm, rng)
    _cheeks(bm)
    _box(bm, (0.0, Y1 - 0.50, 3 * RISER + 0.009), (1.20, 0.60, 0.018), MAT, r=0.006)  # doormat
    return build_mesh_object(
        ASSET_ID,
        bm,
        ["SLOT_CONCRETE_AGED", "SLOT_STUCCO_EXTERIOR", "SLOT_WOOD_DESK"],
        uv_scale=1.0,
        smooth_shading=True,
        add_weighted_normals=True,
        auto_sharp_angle_deg=50.0,
    )


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
