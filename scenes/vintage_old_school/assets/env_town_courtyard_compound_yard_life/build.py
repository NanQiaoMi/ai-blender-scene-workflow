"""Standalone asset builder: env_town_courtyard_compound_yard_life (D4/D7 rebuild).

The courtyard's household life, split off the wall shell so both stay bottom-centred: a timber
grape trellis with leafy vines, a glazed water vat with a wooden lid, a bamboo laundry pole on
two forked props with a quilt and towels, a geranium pot by the kitchen wing, and a red paper
lantern on a wall hook over the house door.

Laid out in the parent's building frame and moved by the spec's ``street_life.origin`` so the
asset is bottom-centred; the same origin places it in the parent (``tools/asset_split``), and the
build refuses to save if the two ever disagree.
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

from blender_lib.craft_kit import (  # noqa: E402
    add_lathe_axis,
    add_mesh,
    add_planks,
    add_rod,
    add_rounded_box,
    ease_polygon_corners,
    leaf_cluster_mesh,
)
from blender_lib.geo_primitives import build_mesh_object  # noqa: E402
from blender_lib.kits.pieces import AXES_XYZ  # noqa: E402
from blender_lib.kits.town_buildings import building_spec, street_life_spec  # noqa: E402
from scenes.vintage_old_school.assets._geo_utils import run_build_and_save  # noqa: E402
from scenes.vintage_old_school.assets._town_detail_utils import (  # noqa: E402
    add_botanical_flowerpot,
    add_draped_cloth,
    recentre_on_origin,
)

ASSET_ID = "env_town_courtyard_compound_yard_life"
PARENT_ID = "env_town_courtyard_compound"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"

SLOTS = list(street_life_spec(PARENT_ID)["slots"])
WOOD, METAL, CLOTH, LEAF, RED, PLASTER, GLAZE = range(7)


def _trellis(bm, x0: float, x1: float, y0: float, y1: float, h: float) -> None:
    """Grape trellis: four leaning posts, two beams, cross slats, vine stems and leaf clumps."""
    for x in (x0, x1):
        for y in (y0, y1):
            lean = 0.03 * math.sin(3.1 * x + y)
            add_rod(bm, (x, y, 0.0), (x + lean, y, h), 0.05, 0.042, segments=10, mat_idx=WOOD)
    for x in (x0, x1):
        add_rounded_box(
            bm,
            (x, (y0 + y1) / 2, h + 0.05),
            AXES_XYZ,
            (0.09, y1 - y0 + 0.4, 0.10),
            radius=0.012,
            mat_idx=WOOD,
        )
    n = max(3, round((y1 - y0) / 0.42))
    for k in range(n + 1):
        y = y0 - 0.1 + (y1 - y0 + 0.2) * k / n
        add_rod(
            bm,
            (x0 - 0.25, y, h + 0.13),
            (x1 + 0.25, y, h + 0.13 + 0.02 * math.sin(k)),
            0.022,
            segments=8,
            mat_idx=WOOD,
        )
    for x, y in ((x0, y0), (x1, y1)):  # vines twisting up two posts
        pts = [
            (x + 0.07 * math.cos(t * 1.7), y + 0.07 * math.sin(t * 1.7), h * t / 6)
            for t in range(7)
        ]
        for a, b in zip(pts, pts[1:], strict=False):
            add_rod(bm, a, b, 0.018, 0.014, segments=6, mat_idx=WOOD)
    for k in range(9):
        cx = x0 + (x1 - x0) * (0.12 + 0.76 * ((k * 0.37) % 1.0))
        cy = y0 + (y1 - y0) * (0.1 + 0.8 * ((k * 0.61) % 1.0))
        s = 0.32 + 0.12 * math.sin(2.3 * k)
        add_mesh(
            bm,
            leaf_cluster_mesh(
                (cx, cy, h + 0.22),
                (s * 1.3, s * 1.1, s * 0.45),
                17.0 + k,
                leaves=150,
                leaf_len=0.11,
                leaf_w=0.08,
            ),
            mat_idx=LEAF,
        )


def _water_vat(bm, x: float, y: float) -> None:
    prof = ease_polygon_corners(
        [
            (0.0, 0.0),
            (0.26, 0.0),
            (0.36, 0.12),
            (0.42, 0.40),
            (0.40, 0.62),
            (0.36, 0.70),
            (0.38, 0.74),
            (0.34, 0.76),
            (0.30, 0.20),
            (0.0, 0.20),
        ],
        0.008,
    )
    add_lathe_axis(bm, prof, origin=(x, y, 0.0), segments=28, mat_idx=GLAZE)
    add_planks(  # wooden lid, half pushed aside
        bm,
        origin=(x - 0.30, y - 0.42, 0.775),
        along=(1.0, 0.0, 0.0),
        length_dir=(0.0, 1.0, 0.0),
        width=0.60,
        length=0.64,
        thickness=0.025,
        radius=0.004,
        seed=5.0,
        plank_w=(0.13, 0.17),
        mat_idx=WOOD,
    )
    add_lathe_axis(  # gourd ladle on the lid
        bm,
        ease_polygon_corners(
            [(0.0, 0.0), (0.07, 0.0), (0.08, 0.05), (0.03, 0.08), (0.0, 0.08)], 0.004
        ),
        origin=(x + 0.12, y - 0.05, 0.80),
        segments=12,
        mat_idx=WOOD,
    )


def _laundry(bm, x0: float, x1: float, y: float, z: float) -> None:
    for x in (x0, x1):  # forked bamboo props
        add_rod(bm, (x, y + 0.06, 0.0), (x, y, z - 0.06), 0.022, 0.018, segments=8, mat_idx=WOOD)
        for s in (-1, 1):
            add_rod(
                bm, (x, y, z - 0.06), (x + 0.06 * s, y, z + 0.08), 0.014, segments=6, mat_idx=WOOD
            )
    add_rod(bm, (x0 - 0.2, y, z), (x1 + 0.2, y, z), 0.016, segments=8, mat_idx=WOOD)
    add_draped_cloth(bm, x0 + 0.3, 0.86, (y, z), (0.80, 0.52), 0.012, RED, 0.9, pole_r=0.016)
    add_draped_cloth(bm, x0 + 1.35, 0.42, (y, z), (0.55, 0.40), 0.004, CLOTH, 2.2, pole_r=0.016)
    add_draped_cloth(bm, x0 + 1.95, 0.34, (y, z), (0.46, 0.30), 0.004, CLOTH, 4.0, pole_r=0.016)


def _lantern(bm, x: float, y_wall: float, z: float) -> None:
    y = y_wall - 0.32
    add_rod(bm, (x, y_wall, z + 0.42), (x, y, z + 0.42), 0.008, mat_idx=METAL)
    add_rod(bm, (x, y, z + 0.42), (x, y, z + 0.30), 0.004, mat_idx=METAL)
    body = ease_polygon_corners(
        [
            (0.0, 0.0),
            (0.08, 0.0),
            (0.08, 0.02),
            (0.17, 0.08),
            (0.19, 0.15),
            (0.17, 0.22),
            (0.08, 0.28),
            (0.08, 0.30),
            (0.0, 0.30),
        ],
        0.004,
    )
    add_lathe_axis(bm, body, origin=(x, y, z), segments=20, mat_idx=RED)
    for k in range(6):  # tassel cords
        a = k * math.pi / 3
        add_rod(
            bm,
            (x + 0.03 * math.cos(a), y + 0.03 * math.sin(a), z),
            (x + 0.035 * math.cos(a), y + 0.035 * math.sin(a), z - 0.16),
            0.003,
            mat_idx=RED,
        )


def build() -> bpy.types.Object:
    main = building_spec(PARENT_ID)["shell"]["blocks"][0]
    front = float(main["cy"]) - float(main["y"]) / 2
    bm = bmesh.new()
    _trellis(bm, -5.6, -3.0, -2.6, -0.5, 2.25)
    _water_vat(bm, -5.85, -4.55)
    _laundry(bm, -4.6, -2.2, -4.25, 1.75)
    add_botanical_flowerpot(
        bm, (1.55, -1.2, 0.06), 0.16, 0.28, PLASTER, LEAF, mat_flower=RED, seed=4
    )
    _lantern(bm, 0.0, front, 2.48)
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
