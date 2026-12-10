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

import bmesh  # noqa: E402
import bpy  # noqa: E402

from blender_lib.craft_kit import add_planks, add_rod, add_rounded_box  # noqa: E402
from blender_lib.geo_primitives import build_mesh_object  # noqa: E402
from blender_lib.kits.pieces import AXES_XYZ  # noqa: E402
from blender_lib.kits.town_buildings import shell_spec, street_life_spec  # noqa: E402
from scenes.vintage_old_school.assets._geo_utils import run_build_and_save  # noqa: E402
from scenes.vintage_old_school.assets._town_detail_utils import (  # noqa: E402
    add_bamboo_birdcage,
    add_botanical_flowerpot,
    add_draped_cloth,
    recentre_on_origin,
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
    add_draped_cloth(bm, -2.34, 0.78, (y_pole, z_pole), (0.66, 0.42), 0.012, RED, 0.7)
    add_draped_cloth(bm, -1.32, 0.44, (y_pole, z_pole), (0.52, 0.30), 0.004, CLOTH, 2.1)
    add_draped_cloth(bm, -0.66, 0.30, (y_pole, z_pole), (0.34, 0.26), 0.004, CLOTH, 4.4)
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
    bm = bmesh.new()
    _table_and_stools(bm, fy)
    _shutter_stack(bm, fy)
    _balcony_life(bm, fy)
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
