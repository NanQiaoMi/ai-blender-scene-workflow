"""Standalone asset builder: env_town_two_story_shophouse_street_life (D4/D7 rebuild).

The shophouse's street life, split off the wall shell so both stay bottom-centred: a noodle
table and two stools on the pavement, a leaning stack of loose shopfront boards, a quilt and
towels thrown over a bamboo pole on wall brackets, a birdcage on a wall hook and a geranium pot
on the balcony slab.

Laid out in the parent's frame (front facade at ``y = -shell.y / 2``) and moved by the spec's
``street_life.origin`` so the asset is bottom-centred; the same origin places it in the parent
(``tools/asset_split``), and the build refuses to save if the two ever disagree.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import math  # noqa: E402

import bmesh  # noqa: E402
import bpy  # noqa: E402

from blender_lib.craft_kit import add_planks, add_rod, add_rounded_box  # noqa: E402
from blender_lib.geo_primitives import build_mesh_object  # noqa: E402
from blender_lib.kits.building_parts import cloth_sheet  # noqa: E402
from blender_lib.kits.pieces import AXES_XYZ  # noqa: E402
from blender_lib.kits.town_buildings import shell_spec, street_life_spec  # noqa: E402
from scenes.vintage_old_school.assets._geo_utils import run_build_and_save  # noqa: E402
from scenes.vintage_old_school.assets._town_detail_utils import (  # noqa: E402
    add_bamboo_birdcage,
    add_botanical_flowerpot,
)

ASSET_ID = "env_town_two_story_shophouse_street_life"
PARENT_ID = "env_town_two_story_shophouse"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"

SLOTS = [
    "SLOT_WOOD_DESK",  # 0 table, stools, shutters, bamboo, pegs
    "SLOT_METAL_IRON",  # 1 brackets, hook, cage wire
    "SLOT_FABRIC_CURTAIN",  # 2 towels (lookdev: sky-blue cotton)
    "SLOT_FOLIAGE_LEAF",  # 3 geranium leaves
    "SLOT_CHALKBOARD",  # 4 red quilt / blossoms (lookdev: couplet red)
    "SLOT_WALL_PLASTER",  # 5 flowerpot
]
WOOD, METAL, CLOTH, LEAF, RED, PLASTER = range(6)


def _table_and_stools(bm, fy: float) -> None:
    tx, ty = -1.65, fy - 1.35
    add_rounded_box(bm, (tx, ty, 0.70), AXES_XYZ, (0.92, 0.68, 0.04), radius=0.008, mat_idx=WOOD)
    add_rounded_box(bm, (tx, ty, 0.62), AXES_XYZ, (0.80, 0.56, 0.06), radius=0.006, mat_idx=WOOD)
    for lx in (-0.38, 0.38):
        for ly in (-0.26, 0.26):
            add_rod(
                bm,
                (tx + lx, ty + ly, 0.0),
                (tx + lx * 0.96, ty + ly * 0.96, 0.68),
                0.022,
                0.017,
                segments=8,
                mat_idx=WOOD,
            )
    for sx in (tx - 0.68, tx + 0.68):
        add_rounded_box(
            bm, (sx, ty, 0.40), AXES_XYZ, (0.34, 0.28, 0.035), radius=0.008, mat_idx=WOOD
        )
        for lx in (-0.12, 0.12):
            for ly in (-0.09, 0.09):
                add_rod(
                    bm,
                    (sx + lx * 1.15, ty + ly * 1.15, 0.0),
                    (sx + lx, ty + ly, 0.385),
                    0.016,
                    0.013,
                    segments=8,
                    mat_idx=WOOD,
                )


def _shutter_stack(bm, fy: float) -> None:
    """Loose shopfront boards leaning against the wall beside the counter."""
    for k in range(3):
        lean = 0.10 + 0.03 * k
        add_planks(
            bm,
            origin=(-3.97 + 0.02 * k, fy - 0.05 - 0.04 * k - lean, 0.0),
            along=(1.0, 0.0, 0.0),
            length_dir=(0.0, lean / 2.3, 1.0),
            width=0.48,
            length=2.3,
            thickness=0.028,
            radius=0.004,
            seed=21.0 + k,
            plank_w=(0.14, 0.18),
            mat_idx=WOOD,
        )


POLE_R = 0.015


def _draped_cloth(
    bm,
    x0: float,
    width: float,
    pole: tuple[float, float],
    hang: tuple[float, float],
    th: float,
    mat: int,
    seed: float,
) -> None:
    """A quilt / towel thrown over the bamboo pole: front and back flaps of different length
    wrapped round the pole, with hanging folds that grow toward the hems; two wooden pegs."""
    y_pole, z_pole = pole
    R = POLE_R + th + 0.002
    section: list[tuple[float, float, float]] = []  # (y, z, fold weight) street side first
    n_hang = 8
    hf, hb = hang
    for k in range(n_hang + 1):
        f = 1.0 - k / n_hang  # 1 at the front hem .. 0 at the pole
        section.append((y_pole - R - 0.03 * f * f, z_pole - hf * f, f))
    for k in range(1, 6):
        a = math.pi * (1.0 - k / 6)
        section.append((y_pole + R * math.cos(a), z_pole + R * math.sin(a), 0.0))
    for k in range(n_hang + 1):
        f = k / n_hang
        section.append((y_pole + R + 0.02 * f * f, z_pole - hb * f, f))
    n_x = max(12, round(width / 0.022))
    rows = []
    for idx, (y, z, f) in enumerate(section):
        side = -1.0 if idx <= n_hang else 1.0
        row = []
        for j in range(n_x + 1):
            x = x0 + width * j / n_x
            fold = 0.018 * f * math.sin(2 * math.pi * (x - x0) / 0.19 + seed)
            row.append((x, y + side * fold, z - 0.01 * f * math.sin(3.1 * x + seed)))
        rows.append(row)
    cloth_sheet(bm, rows, th, mat)
    for x in (x0 + 0.06, x0 + width - 0.06):
        add_rounded_box(
            bm,
            (x, y_pole, z_pole + R + 0.012),
            AXES_XYZ,
            (0.012, 0.022, 0.05),
            radius=0.004,
            mat_idx=WOOD,
        )


def _balcony_life(bm, fy: float) -> None:
    # Bamboo laundry pole on two wall brackets, quilt and shirt drying on it.
    y_pole, z_pole = fy - 0.80, 5.10
    add_rod(bm, (-3.0, y_pole, z_pole), (0.2, y_pole, z_pole), 0.015, segments=8, mat_idx=WOOD)
    for x in (-2.9, 0.1):
        add_rod(
            bm,
            (x, fy, z_pole + 0.32),
            (x, y_pole, z_pole + 0.02),
            0.008,
            segments=6,
            mat_idx=METAL,
        )
    _draped_cloth(bm, -2.34, 0.78, (y_pole, z_pole), (0.66, 0.42), 0.012, RED, 0.7)
    _draped_cloth(bm, -1.32, 0.44, (y_pole, z_pole), (0.52, 0.30), 0.004, CLOTH, 2.1)
    _draped_cloth(bm, -0.66, 0.30, (y_pole, z_pole), (0.34, 0.26), 0.004, CLOTH, 4.4)
    # Birdcage hung from a wall hook, geraniums on the balcony slab.
    hook = (2.45, fy - 0.72, 5.38)
    add_rod(bm, (2.45, fy, 5.52), (2.45, hook[1], 5.52), 0.007, segments=6, mat_idx=METAL)
    add_rod(bm, (2.45, hook[1], 5.52), hook, 0.004, segments=6, mat_idx=METAL)
    add_bamboo_birdcage(bm, hook, WOOD, METAL)
    add_botanical_flowerpot(
        bm, (1.45, fy - 0.74, 3.54), 0.14, 0.24, PLASTER, LEAF, mat_flower=RED, seed=9
    )


def build() -> bpy.types.Object:
    fy = -float(shell_spec(PARENT_ID)["y"]) / 2
    ox, oy, oz = street_life_spec(PARENT_ID)["origin"]
    bm = bmesh.new()
    _table_and_stools(bm, fy)
    _shutter_stack(bm, fy)
    _balcony_life(bm, fy)
    for v in bm.verts:
        v.co.x -= ox
        v.co.y -= oy
        v.co.z -= oz
    lo = [min(v.co[i] for v in bm.verts) for i in range(3)]
    hi = [max(v.co[i] for v in bm.verts) for i in range(3)]
    off = ((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2])
    if max(abs(c) for c in off) > 0.02:
        raise RuntimeError(
            f"street_life origin drifted: bbox bottom centre {off} in the asset frame; set "
            f"town_buildings street_life origin to {(ox + off[0], oy + off[1], oz + off[2])}"
        )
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
