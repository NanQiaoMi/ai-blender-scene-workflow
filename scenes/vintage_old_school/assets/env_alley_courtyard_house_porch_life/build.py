"""Standalone asset builder: env_alley_courtyard_house_porch_life (D4/D7 rebuild).

The alley house's household life, split off the wall shell so both stay bottom-centred and
ported unchanged from the old one-mesh house: the porch vignette (stool, tea table and teapot,
red paper lantern, potted flowers, pickle vats, a vegetable crate with an enamel basin, chili
strings, a bamboo birdcage), a bamboo laundry pole with a quilt, a shirt and trousers, and the
coal lean-to with briquettes and spare roof tiles on the east side.

Laid out in the house's building frame (front toward +Y, ``FY`` the front wall face) and moved
by the spec's ``street_life.origin`` so the asset is bottom-centred; the same origin places it
in the parent (``tools/asset_split``), and the build refuses to save if the two ever disagree.
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import bmesh  # noqa: E402
import bpy  # noqa: E402

from blender_lib.geo_primitives import build_mesh_object  # noqa: E402
from blender_lib.kits.town_buildings import building_spec, street_life_spec  # noqa: E402
from scenes.vintage_old_school.assets._craft_prop import (  # noqa: E402
    blob,
    box,
    cbox,
    hash01,
    lathe,
    leaf_cluster,
    ring,
    rod,
    rot_axes,
    sweep,
)
from scenes.vintage_old_school.assets._geo_utils import run_build_and_save  # noqa: E402
from scenes.vintage_old_school.assets._town_detail_utils import recentre_on_origin  # noqa: E402

ASSET_ID = "env_alley_courtyard_house_porch_life"
PARENT_ID = "env_alley_courtyard_house"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"

SLOTS = list(street_life_spec(PARENT_ID)["slots"])
WOOD, IRON, SKY, LEAF, BLOSSOM, CREAM, BRICK, TILE, GREEN = range(9)
CORAL, POT = BLOSSOM, BRICK  # coral laundry reads red; terracotta pots take the brick slot

_BLK = building_spec(PARENT_ID)["shell"]["blocks"][0]
WX, DY = float(_BLK["x"]), float(_BLK["y"])
FY = DY / 2.0  # front (+Y) wall face


def _vignette(bm) -> None:
    sx, sy = 0.88, FY + 0.72
    cbox(bm, (sx, sy, 0.325), (0.3, 0.24, 0.03), r=0.008, mat=WOOD, axes=rot_axes(0.0, 0.0, -14.0))
    for lx in (-0.1, 0.1):
        for ly in (-0.08, 0.08):
            rod(
                bm,
                (sx + lx * 1.2, sy + ly * 1.2, 0.0),
                (sx + lx, sy + ly, 0.31),
                0.014,
                seg=6,
                mat=WOOD,
            )
    tx, ty = 1.24, FY + 0.74
    lathe(
        bm,
        [(0.004, 0.44), (0.24, 0.44), (0.245, 0.455), (0.24, 0.475), (0.004, 0.475)],
        (tx, ty, 0.0),
        seg=20,
        mat=WOOD,
    )
    rod(bm, (tx, ty, 0.03), (tx, ty, 0.44), 0.03, seg=8, mat=WOOD)
    for a in (0.0, 90.0):
        cbox(bm, (tx, ty, 0.02), (0.34, 0.05, 0.035), r=0.01, mat=WOOD, axes=rot_axes(0.0, 0.0, a))
    lathe(
        bm,
        [
            (0.004, 0.0),
            (0.05, 0.0),
            (0.068, 0.05),
            (0.058, 0.1),
            (0.04, 0.11),
            (0.03, 0.125),
            (0.004, 0.13),
        ],
        (tx - 0.05, ty + 0.02, 0.475),
        seg=14,
        mat=CREAM,
    )
    rod(
        bm,
        (tx - 0.0, ty + 0.02, 0.52),
        (tx + 0.05, ty + 0.02, 0.57),
        0.008,
        r1=0.005,
        seg=6,
        mat=CREAM,
    )
    ring(
        bm,
        0.035,
        0.008,
        (tx - 0.11, ty + 0.02, 0.53),
        axis=(0.0, 1.0, 0.0),
        seg=10,
        tseg=2,
        mat=CREAM,
    )
    lathe(
        bm,
        [(0.004, 0.0), (0.024, 0.0), (0.032, 0.05), (0.028, 0.05), (0.004, 0.006)],
        (tx + 0.1, ty - 0.06, 0.475),
        seg=10,
        mat=CREAM,
    )
    # red paper lantern from the tie beam
    lx, ly = 0.95, FY + 1.16
    rod(bm, (lx, ly, 2.44), (lx, ly, 2.43 - 0.03), 0.006, seg=4, mat=IRON)
    lathe(
        bm,
        [(0.004, 0.0), (0.055, 0.0), (0.055, 0.03), (0.004, 0.03)],
        (lx, ly, 2.37),
        seg=12,
        mat=WOOD,
    )
    lathe(
        bm,
        [(0.05, 0.0), (0.11, 0.04), (0.14, 0.12), (0.11, 0.2), (0.05, 0.24)],
        (lx, ly, 2.13),
        seg=16,
        mat=BLOSSOM,
    )
    lathe(
        bm,
        [(0.004, 0.0), (0.055, 0.0), (0.055, 0.03), (0.004, 0.03)],
        (lx, ly, 2.1),
        seg=12,
        mat=WOOD,
    )
    rod(bm, (lx, ly, 2.1), (lx, ly, 1.92), 0.012, r1=0.025, seg=6, mat=BLOSSOM)  # tassel
    # potted flowers flanking the step
    for i, (px, r, h) in enumerate(((-0.82, 0.13, 0.24), (1.05, 0.13, 0.24), (1.62, 0.16, 0.28))):
        py = FY + 0.9 if i else FY + 0.36
        lathe(
            bm,
            [
                (0.004, 0.0),
                (r * 0.7, 0.0),
                (r, h * 0.92),
                (r * 1.08, h * 0.94),
                (r * 1.06, h),
                (r * 0.9, h),
                (0.004, h * 0.9),
            ],
            (px, py, 0.0),
            seg=14,
            mat=POT,
        )
        blob(
            bm,
            (px, py, h + r * 0.6),
            (r * 1.1, r * 1.1, r * 0.8),
            500 + i,
            noise=0.25,
            lon=9,
            lat=6,
            flat=0.5,
            mat=LEAF,
        )
        leaf_cluster(
            bm,
            (px, py, h + r * 0.7),
            (r * 1.3, r * 1.3, r),
            520 + i,
            cards=14,
            size=0.12,
            shell=0.7,
            mat=LEAF,
        )
        for j in range(6):
            a = 2.0 * math.pi * (j + hash01(i, j)) / 6.0
            fp = (
                px + r * 0.9 * math.cos(a),
                py + r * 0.9 * math.sin(a),
                h + r * (1.1 + 0.4 * hash01(j, i)),
            )
            lathe(
                bm,
                [(0.004, 0.0), (0.03, 0.006), (0.035, 0.02), (0.004, 0.024)],
                fp,
                seg=8,
                mat=BLOSSOM if (i + j) % 2 else CREAM,
            )
    # glazed pickle / water vats with timber lids
    for vx, vr, vh in ((-1.45, 0.24, 0.56), (-1.92, 0.19, 0.44)):
        lathe(
            bm,
            [
                (0.004, 0.0),
                (vr * 0.78, 0.0),
                (vr, vh * 0.58),
                (vr * 0.88, vh),
                (vr * 0.72, vh),
                (0.004, vh - 0.02),
            ],
            (vx, FY + 0.4, 0.0),
            seg=16,
            mat=POT,
        )
        lathe(
            bm,
            [(0.004, 0.0), (vr * 0.92, 0.0), (vr * 0.92, 0.028), (0.004, 0.032)],
            (vx, FY + 0.4, vh),
            seg=14,
            mat=WOOD,
        )
        rod(
            bm,
            (vx - 0.06, FY + 0.4, vh + 0.05),
            (vx + 0.06, FY + 0.4, vh + 0.05),
            0.012,
            seg=6,
            mat=WOOD,
        )
    # slatted vegetable crate with an enamel basin
    cx, cy = 1.95, FY + 0.82
    for z in (0.02, 0.12, 0.22):
        for s in (-1.0, 1.0):
            box(bm, cx, cy + s * 0.17, z, 0.48, 0.02, 0.06, r=0.004, mat=WOOD)
            box(bm, cx + s * 0.23, cy, z, 0.02, 0.36, 0.06, r=0.004, mat=WOOD)
    for s in (-1.0, 1.0):
        for t in (-1.0, 1.0):
            box(bm, cx + s * 0.22, cy + t * 0.16, 0.0, 0.035, 0.035, 0.28, r=0.006, mat=WOOD)
    lathe(
        bm,
        [
            (0.004, 0.28),
            (0.1, 0.28),
            (0.16, 0.36),
            (0.175, 0.37),
            (0.17, 0.375),
            (0.15, 0.36),
            (0.09, 0.29),
            (0.004, 0.29),
        ],
        (cx, cy, 0.0),
        seg=18,
        mat=CREAM,
    )
    ring(bm, 0.173, 0.006, (cx, cy, 0.372), seg=18, tseg=2, mat=CORAL)
    # dried chili strings and a bamboo birdcage from the tie beam
    for i, hx in enumerate((-1.65, -1.45)):
        rod(bm, (hx, FY + 1.1, 2.44), (hx, FY + 1.1, 1.72), 0.004, seg=4, mat=WOOD)
        for j in range(9):
            z = 2.34 - j * 0.075
            a = j * 2.1 + i
            p = (hx + 0.03 * math.cos(a), FY + 1.1 + 0.03 * math.sin(a), z)
            q = (p[0] + 0.05 * math.cos(a), p[1] + 0.05 * math.sin(a), z - 0.08)
            rod(bm, p, q, 0.012, r1=0.003, seg=6, mat=BLOSSOM)
    bx, by, bz = 1.75, FY + 1.1, 1.92
    lathe(
        bm, [(0.004, 0.0), (0.16, 0.0), (0.16, 0.03), (0.004, 0.03)], (bx, by, bz), seg=16, mat=WOOD
    )
    for k in range(14):
        a = 2.0 * math.pi * k / 14.0
        arc = [
            (
                bx + 0.15 * math.cos(a) * math.cos(t),
                by + 0.15 * math.sin(a) * math.cos(t),
                bz + 0.03 + 0.2 * math.sin(t) + 0.1 * (t > 0),
            )
            for t in (0.0, 0.5, 1.0, 1.35, math.pi / 2)
        ]
        sweep(bm, 0.006, 0.006, arc, mat=WOOD)
    ring(bm, 0.155, 0.008, (bx, by, bz + 0.15), seg=16, tseg=2, mat=WOOD)
    rod(bm, (bx, by, bz + 0.33), (bx, by, 2.44), 0.004, seg=4, mat=IRON)
    ring(bm, 0.025, 0.005, (bx, by, bz + 0.35), axis=(1.0, 0.0, 0.0), seg=10, tseg=2, mat=IRON)


def _laundry(bm) -> None:
    py, pz = FY + 0.55, 2.48
    for bx in (-4.45, -2.75):  # wall brackets
        rod(bm, (bx, FY, 2.36), (bx, py, pz), 0.012, seg=6, mat=IRON)
        ring(bm, 0.025, 0.006, (bx, py, pz), axis=(1.0, 0.0, 0.0), seg=10, tseg=2, mat=IRON)
    rod(bm, (-4.85, py, pz), (-2.35, py, pz), 0.018, r1=0.016, seg=8, mat=WOOD)
    for k in range(6):  # bamboo nodes
        ring(
            bm,
            0.019,
            0.005,
            (-4.7 + k * 0.45, py, pz),
            axis=(1.0, 0.0, 0.0),
            seg=10,
            tseg=2,
            mat=WOOD,
        )

    def drape(x, w, front, back, mat, phase):
        """Cloth folded over the pole: a front fall, a round fold over the top, a back fall."""
        rr = 0.04
        path = [
            (x, py - rr - 0.012 * math.sin(phase + j), pz - front + j * front / 4.0)
            for j in range(4)
        ]
        for j in range(7):
            a = math.pi * j / 6.0
            path.append((x, py - rr * math.cos(a), pz + rr * math.sin(a)))
        path += [
            (x, py + rr + 0.012 * math.sin(phase + j), pz - (j + 1) * back / 4.0) for j in range(4)
        ]
        sweep(bm, 0.02, w, path, up=(1.0, 0.0, 0.0), mat=mat, r=0.008, ease=1.0)

    drape(-4.12, 0.86, 0.76, 1.0, CORAL, 0.3)
    for k in range(3):  # quilt trim bands and folds
        drape(-4.12 - 0.3 + k * 0.3, 0.06, 0.74, 0.98, CREAM, 0.3 + k)
    drape(-3.4, 0.46, 0.62, 0.62, SKY, 1.1)  # shirt body
    for d in (-1.0, 1.0):
        sl = (d * 0.11, -0.01, -0.42)
        n = math.sqrt(sum(c * c for c in sl))
        prof = [
            (0.004, 0.0),
            (0.04, 0.008),
            (0.05, 0.03),
            (0.042, n - 0.03),
            (0.034, n - 0.008),
            (0.004, n),
        ]
        lathe(
            bm,
            prof,
            (-3.4 + d * 0.2, py - 0.06, pz - 0.06),
            axis=tuple(c / n for c in sl),
            seg=10,
            mat=SKY,
        )  # sleeve
    ring(
        bm, 0.07, 0.016, (-3.4, py, pz + 0.01), axis=(0.0, 0.0, 1.0), seg=14, tseg=6, mat=SKY
    )  # collar
    for d in (-1.0, 1.0):  # trouser legs folded over the pole
        drape(-2.86 + d * 0.1, 0.18, 0.84, 0.5, GREEN, 0.7 + d)
    for x in (-4.5, -3.75, -3.15, -2.6):  # clothes pegs
        cbox(bm, (x, py, pz + 0.03), (0.02, 0.03, 0.08), r=0.006, mat=WOOD)


def _sideyard(bm) -> None:
    lx, ly = WX / 2 + 0.45, 1.4
    for s in (-1.0, 1.0):  # coal lean-to: low brick side walls and a plank roof
        for k in range(7):
            box(bm, lx, ly + s * 1.0, k * 0.14, 0.85, 0.24, 0.14, r=0.012, mat=BRICK)
    for k in range(4):
        box(bm, lx + 0.3, ly, k * 0.14, 0.24, 1.76, 0.14, r=0.012, mat=BRICK)
    ax = rot_axes(0.0, 14.0, 0.0)
    for k in range(8):
        cbox(bm, (lx, ly - 1.05 + k * 0.3, 1.12), (1.0, 0.28, 0.04), r=0.008, mat=WOOD, axes=ax)
    for row in range(3):
        for i in range(4):
            o = (lx - 0.12, 0.85 + i * 0.24, 0.02 + row * 0.105)
            lathe(
                bm,
                [
                    (0.004, 0.0),
                    (0.08, 0.0),
                    (0.085, 0.01),
                    (0.085, 0.095),
                    (0.08, 0.1),
                    (0.004, 0.1),
                ],
                o,
                seg=12,
                mat=IRON,
            )
    for row in range(2):  # spare roof tiles leaning on the west gable, two lapped rows
        for i in range(9):
            j = hash01(i, row)
            cbox(
                bm,
                (-WX / 2 - 0.12 - i * 0.035 - row * 0.02, -0.9 + row * 0.62 + i * 0.012, 0.15),
                (0.018, 0.2 - 0.02 * j, 0.28),
                r=0.006,
                mat=TILE,
                axes=rot_axes(0.0, -12.0 - 4.0 * j, 3.0 * (j - 0.5)),
            )


def build() -> bpy.types.Object:
    bm = bmesh.new()
    _vignette(bm)
    _laundry(bm)
    _sideyard(bm)
    recentre_on_origin(bm, street_life_spec(PARENT_ID)["origin"])
    return build_mesh_object(
        ASSET_ID,
        bm,
        SLOTS,
        uv_scale=1.0,
        smooth_shading=True,
        add_weighted_normals=True,
        auto_sharp_angle_deg=50.0,
    )


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
