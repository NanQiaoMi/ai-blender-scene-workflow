"""Standalone asset builder: env_vintage_apartment_block_street_life (D4/D7 rebuild).

The apartment block's street life, split off the wall shell so both stay bottom-centred: the
residents' mailbox bank and a steel meter cabinet either side of the stairwell door, slatted
crates and stools by the west shop, quilts and shirts on bamboo poles off the west balconies,
geraniums on the east balcony slab and a bamboo birdcage under its rain hood.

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

from blender_lib.craft_kit import add_rod, add_rounded_box, add_screw_head  # noqa: E402
from blender_lib.geo_primitives import build_mesh_object  # noqa: E402
from blender_lib.kits.pieces import AXES_XYZ  # noqa: E402
from blender_lib.kits.town_buildings import building_spec, street_life_spec  # noqa: E402
from scenes.vintage_old_school.assets._geo_utils import run_build_and_save  # noqa: E402
from scenes.vintage_old_school.assets._town_detail_utils import (  # noqa: E402
    add_bamboo_birdcage,
    add_botanical_flowerpot,
    add_draped_cloth,
    recentre_on_origin,
)

ASSET_ID = "env_vintage_apartment_block_street_life"
PARENT_ID = "env_vintage_apartment_block"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"

SLOTS = list(street_life_spec(PARENT_ID)["slots"])
WOOD, METAL, CLOTH, LEAF, RED, PLASTER, GREEN = range(7)
FH = 3.05  # floor height


def _part(suffix: str) -> dict:
    return next(p for p in building_spec(PARENT_ID)["parts"] if p["suffix"] == suffix)


def _mailboxes(bm, x: float, fy: float) -> None:
    """Green steel mailbox bank: a 4 x 3 grid of numbered doors with slots and hinges."""
    w, h, d = 0.66, 0.58, 0.18
    z0 = 1.05
    add_rounded_box(
        bm, (x, fy - d / 2, z0 + h / 2), AXES_XYZ, (w, d, h), radius=0.01, mat_idx=GREEN
    )
    add_rounded_box(  # sloped rain lid
        bm,
        (x, fy - d / 2 - 0.02, z0 + h + 0.02),
        AXES_XYZ,
        (w + 0.06, d + 0.06, 0.03),
        radius=0.008,
        mat_idx=GREEN,
    )
    for i in range(4):
        for j in range(3):
            cx = x - w / 2 + 0.03 + (w - 0.06) * (i + 0.5) / 4
            cz = z0 + 0.03 + (h - 0.06) * (j + 0.5) / 3
            add_rounded_box(
                bm,
                (cx, fy - d - 0.004, cz),
                AXES_XYZ,
                (0.14, 0.008, 0.16),
                radius=0.003,
                mat_idx=GREEN,
            )
            add_rounded_box(
                bm,
                (cx, fy - d - 0.009, cz + 0.045),
                AXES_XYZ,
                (0.09, 0.004, 0.012),
                radius=0.002,
                segments=1,
                mat_idx=METAL,
            )
            add_screw_head(
                bm, (cx + 0.05, fy - d - 0.008, cz - 0.03), (0.0, -1.0, 0.0), 0.006, mat_idx=METAL
            )


def _meter_cabinet(bm, x: float, fy: float) -> None:
    w, h, d = 0.5, 0.7, 0.2
    z0 = 1.55
    add_rounded_box(
        bm, (x, fy - d / 2, z0 + h / 2), AXES_XYZ, (w, d, h), radius=0.01, mat_idx=METAL
    )
    add_rounded_box(
        bm,
        (x, fy - d - 0.006, z0 + h / 2),
        AXES_XYZ,
        (w - 0.06, 0.012, h - 0.06),
        radius=0.004,
        mat_idx=METAL,
    )
    add_rounded_box(  # inspection window
        bm,
        (x, fy - d - 0.014, z0 + h * 0.66),
        AXES_XYZ,
        (0.16, 0.006, 0.1),
        radius=0.003,
        segments=1,
        mat_idx=PLASTER,
    )
    for dx in (-0.12, 0.0, 0.12):  # conduits up the wall
        add_rod(
            bm,
            (x + dx, fy - 0.03, z0 + h),
            (x + dx, fy - 0.03, FH - 0.1),
            0.014,
            segments=8,
            mat_idx=METAL,
        )


def _crate(bm, pos, size) -> None:
    """Open slatted crate: eased corner posts, a plank floor and gapped side slats."""
    cx, cy, zb = pos
    wx, dy, hz = size
    post = 0.03
    add_rounded_box(bm, (cx, cy, zb + 0.01), AXES_XYZ, (wx, dy, 0.02), radius=0.005, mat_idx=WOOD)
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            add_rounded_box(
                bm,
                (cx + sx * (wx - post) / 2, cy + sy * (dy - post) / 2, zb + hz / 2),
                AXES_XYZ,
                (post, post, hz),
                radius=0.006,
                mat_idx=WOOD,
            )
    sh = hz * 0.24
    for r in range(3):
        z = zb + 0.03 + r * hz * 0.32 + sh / 2
        for sy in (-1.0, 1.0):
            add_rounded_box(
                bm,
                (cx, cy + sy * (dy / 2 - 0.008), z),
                AXES_XYZ,
                (wx - 2 * post, 0.016, sh),
                radius=0.004,
                mat_idx=WOOD,
            )
        for sx in (-1.0, 1.0):
            add_rounded_box(
                bm,
                (cx + sx * (wx / 2 - 0.008), cy, z),
                AXES_XYZ,
                (0.016, dy - 2 * post, sh),
                radius=0.004,
                mat_idx=WOOD,
            )


def _shop_clutter(bm, fy: float) -> None:
    for k, (x, z, s) in enumerate(((-4.95, 0.0, 0.5), (-4.95, 0.34, 0.44), (-4.55, 0.0, 0.42))):
        _crate(bm, (x, fy - 0.35 - 0.04 * k, z), (s, 0.36, 0.34))
    for x in (-6.3, -7.3):
        add_rounded_box(
            bm, (x, fy - 1.25, 0.42), AXES_XYZ, (0.32, 0.26, 0.035), radius=0.008, mat_idx=WOOD
        )
        for lx in (-0.12, 0.12):
            for ly in (-0.09, 0.09):
                add_rod(
                    bm,
                    (x + lx * 1.15, fy - 1.25 + ly * 1.15, 0.0),
                    (x + lx, fy - 1.25 + ly, 0.405),
                    0.016,
                    0.013,
                    segments=8,
                    mat_idx=WOOD,
                )


def _balcony_life(bm, fy: float) -> None:
    bal = _part("balcony")["params"]
    top = bal["slab_t"]
    out = fy - bal["projection"] - 0.25  # poles stick out past the railing
    for f, (cloths) in (
        (1, ((0.9, RED, 0.6, 0.012), (0.42, CLOTH, 0.5, 0.004))),
        (2, ((0.5, CLOTH, 0.55, 0.004), (0.6, RED, 0.62, 0.008), (0.36, PLASTER, 0.4, 0.004))),
    ):
        z = f * FH + top + 1.55
        add_rod(bm, (-8.1, out, z), (-5.5, out, z), 0.015, segments=8, mat_idx=WOOD)
        for x in (-8.0, -5.6):  # brackets off the railing posts
            add_rod(
                bm,
                (x, fy - bal["projection"] + 0.04, z - 0.6),
                (x, out, z),
                0.008,
                segments=6,
                mat_idx=METAL,
            )
        x = -7.9
        for k, (w, mat, hang, th) in enumerate(cloths):
            add_draped_cloth(
                bm, x, w, (out, z), (hang, hang * 0.6), th, mat, 1.1 + 2.3 * k, peg_mat=WOOD
            )
            x += w + 0.12
    z1 = FH + top
    for k, x in enumerate((6.0, 6.55, 7.3)):
        add_botanical_flowerpot(
            bm, (x, fy - 0.35, z1), 0.13, 0.22, PLASTER, LEAF, mat_flower=RED, seed=21 + k
        )
    hood_z = 2 * FH + 2.75 - 0.05
    hook = (7.4, fy - 0.7, hood_z - 0.25)
    add_rod(bm, (7.4, fy - 0.7, hood_z), hook, 0.004, segments=6, mat_idx=METAL)
    add_bamboo_birdcage(bm, hook, WOOD, METAL)


def build() -> bpy.types.Object:
    blk = building_spec(PARENT_ID)["shell"]["blocks"][0]
    fy = float(blk.get("cy", 0.0)) - float(blk["y"]) / 2
    bm = bmesh.new()
    _mailboxes(bm, 1.55, fy)
    _meter_cabinet(bm, -1.5, fy)
    _shop_clutter(bm, fy)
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
