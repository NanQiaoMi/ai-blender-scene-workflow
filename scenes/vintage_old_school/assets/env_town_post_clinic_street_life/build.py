"""Standalone asset builder: env_town_post_clinic_street_life (D4/D7 rebuild).

The post office & clinic's street life, split off the wall shell so both stay bottom-centred: a
green cast-iron pillar mailbox on the pavement, a quilt thrown over the gallery railing, towels on
a bamboo pole on wall brackets, and geranium pots on the gallery slab.

Laid out in the parent's building frame (front facade at ``y = -block.y / 2``) and moved by the
spec's ``street_life.origin`` so the asset is bottom-centred; the same origin places it in the
parent (``tools/asset_split``), and the build refuses to save if the two ever disagree.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import bmesh  # noqa: E402
import bpy  # noqa: E402

from blender_lib.craft_kit import (  # noqa: E402
    add_lathe_axis,
    add_rod,
    add_rounded_box,
    ease_polygon_corners,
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

ASSET_ID = "env_town_post_clinic_street_life"
PARENT_ID = "env_town_post_clinic"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"

SLOTS = list(street_life_spec(PARENT_ID)["slots"])
WOOD, METAL, CLOTH, LEAF, RED, PLASTER, GREEN = range(7)


def _part(suffix: str) -> dict:
    return next(p for p in building_spec(PARENT_ID)["parts"] if p["suffix"] == suffix)


def _mailbox(bm, x: float, y: float) -> None:
    """Green cast-iron pillar box: plinth, fluted base, body with a hooded posting slot, domed
    cap with a finial, a collection plate and a small door outline."""
    body = ease_polygon_corners(
        [
            (0.0, 0.0),
            (0.26, 0.0),
            (0.26, 0.06),
            (0.23, 0.10),
            (0.215, 0.16),
            (0.215, 1.06),
            (0.245, 1.10),
            (0.245, 1.15),
            (0.20, 1.24),
            (0.12, 1.30),
            (0.035, 1.33),
            (0.035, 1.38),
            (0.0, 1.40),
        ],
        0.006,
    )
    add_rounded_box(bm, (x, y, 0.04), AXES_XYZ, (0.62, 0.62, 0.08), radius=0.012, mat_idx=PLASTER)
    add_lathe_axis(bm, body, origin=(x, y, 0.08), segments=28, mat_idx=GREEN)
    face = y - 0.215
    add_rounded_box(  # hood over the posting slot
        bm, (x, face - 0.03, 1.00), AXES_XYZ, (0.24, 0.07, 0.025), radius=0.008, mat_idx=GREEN
    )
    add_rounded_box(  # slot lips
        bm, (x, face - 0.004, 0.955), AXES_XYZ, (0.20, 0.012, 0.012), radius=0.003, mat_idx=METAL
    )
    add_rounded_box(  # collection-times plate
        bm, (x, face - 0.006, 0.78), AXES_XYZ, (0.13, 0.008, 0.09), radius=0.003, mat_idx=PLASTER
    )
    for dz in (0.30, 0.66):  # door outline beads and a keyhole
        add_rod(
            bm, (x - 0.12, face - 0.004, dz), (x + 0.12, face - 0.004, dz), 0.006, mat_idx=GREEN
        )
    add_rounded_box(
        bm,
        (x + 0.08, face - 0.008, 0.48),
        AXES_XYZ,
        (0.02, 0.012, 0.035),
        radius=0.004,
        mat_idx=METAL,
    )


def _gallery_life(bm, fy: float) -> None:
    bal = _part("balcony")
    slab_z = bal["origins"][0][2]
    p = bal["params"]
    rail_y = fy - (p["projection"] - 0.04)
    rail_z = slab_z + p["slab_t"] + p["rail_h"]
    # A red quilt and a striped sheet over the gallery handrail.
    add_draped_cloth(bm, -4.4, 0.92, (rail_y, rail_z), (0.70, 0.36), 0.012, RED, 1.3, pole_r=0.03)
    add_draped_cloth(
        bm, -3.25, 0.64, (rail_y, rail_z), (0.58, 0.30), 0.006, CLOTH, 2.7, pole_r=0.03
    )
    # Towels on a bamboo pole on two wall brackets above the gallery, clear of the windows.
    y_pole, z_pole = fy - 0.62, rail_z + 0.95
    add_rod(bm, (0.25, y_pole, z_pole), (3.15, y_pole, z_pole), 0.015, segments=8, mat_idx=WOOD)
    for x in (0.35, 3.05):
        add_rod(bm, (x, fy, z_pole + 0.30), (x, y_pole, z_pole + 0.02), 0.008, mat_idx=METAL)
    add_draped_cloth(bm, 0.95, 0.42, (y_pole, z_pole), (0.50, 0.30), 0.004, CLOTH, 0.4)
    add_draped_cloth(bm, 1.55, 0.36, (y_pole, z_pole), (0.40, 0.28), 0.004, CLOTH, 3.3)
    add_draped_cloth(bm, 2.20, 0.56, (y_pole, z_pole), (0.62, 0.34), 0.008, RED, 5.1)
    # Geraniums along the gallery slab, behind the balusters.
    top = slab_z + p["slab_t"]
    for k, x in enumerate((-1.6, 0.9, 4.2)):
        add_botanical_flowerpot(
            bm, (x, fy - 0.38, top), 0.13, 0.22, PLASTER, LEAF, mat_flower=RED, seed=11 + k
        )


def build() -> bpy.types.Object:
    blk = building_spec(PARENT_ID)["shell"]["blocks"][0]
    fy = float(blk.get("cy", 0.0)) - float(blk["y"]) / 2
    bm = bmesh.new()
    _mailbox(bm, -6.25, fy - 0.95)
    _gallery_life(bm, fy)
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
