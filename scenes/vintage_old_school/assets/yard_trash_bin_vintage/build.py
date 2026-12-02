"""Standalone asset builder: yard_trash_bin_vintage (0.42 x 0.42 x 0.78 m)."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import bmesh  # noqa: E402
import bpy  # noqa: E402

from scenes.vintage_old_school.assets._geo_utils import (  # noqa: E402
    add_box,
    add_box_bottom,
    add_cylinder,
    add_lathe,
    add_sphere,
    build_mesh_object,
    run_build_and_save,
)

ASSET_ID = "yard_trash_bin_vintage"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()

    # Slots:
    # 0 = Galvanized steel inner liner, uprights & hood rivets (SLOT_METAL_IRON)
    # 1 = Precast concrete ground plinth pad (SLOT_CONCRETE_AGED)
    # 2 = Forest-green painted iron drum & domed rain hood (remapped to enamel_lamp_mat)
    # 3 = Crumpled paper scraps inside open liner (remapped to paper_mat)

    # 1. Chamfered concrete base pad
    add_box_bottom(bm, 0.0, 0.0, 0.0, 0.46, 0.46, 0.048, bevel=0.008, mat_idx=1)

    # 2. Ribbed cylindrical painted steel drum + rolled rim beads
    add_lathe(
        bm,
        [
            (0.165, 0.048),
            (0.172, 0.180),
            (0.180, 0.192),
            (0.174, 0.205),
            (0.178, 0.360),
            (0.186, 0.372),
            (0.180, 0.385),
            (0.186, 0.560),
            (0.196, 0.576),
            (0.188, 0.590),
            (0.162, 0.585),
            (0.155, 0.062),
        ],
        segments=24,
        close_bottom=True,
        mat_idx=2,
    )

    # Galvanized inner sleeve collar + twin side support uprights + pivot bolt heads
    add_lathe(
        bm,
        [(0.152, 0.42), (0.158, 0.595), (0.148, 0.595), (0.145, 0.42)],
        segments=20,
        mat_idx=0,
    )
    for sx in (-0.182, 0.182):
        add_box_bottom(bm, sx, 0.0, 0.560, 0.022, 0.036, 0.165, bevel=0.003, mat_idx=0)
        add_cylinder(
            bm,
            (sx * 1.08, 0.0, 0.690),
            0.012,
            0.012,
            0.018,
            segments=10,
            rot_deg=(0.0, 90.0, 0.0),
            mat_idx=0,
        )

    # 3. Domed forest-green rain hood + top brass/iron finial knob
    add_lathe(
        bm,
        [(0.208, 0.678), (0.214, 0.692), (0.182, 0.742), (0.095, 0.775), (0.032, 0.785)],
        segments=24,
        close_top=True,
        mat_idx=2,
    )
    add_cylinder(bm, (0.0, 0.0, 0.794), 0.018, 0.014, 0.022, segments=12, mat_idx=0)

    # 4. A few faceted crumpled paper scraps resting inside the open bin
    for px, py, pz, pr in (
        (-0.05, 0.04, 0.48, 0.038),
        (0.06, -0.03, 0.49, 0.034),
        (0.0, 0.05, 0.51, 0.030),
    ):
        add_sphere(bm, (px, py, pz), pr, u_segments=7, v_segments=5, mat_idx=3)
    add_box(bm, (-0.02, -0.05, 0.495), (0.05, 0.04, 0.025), rot_deg=(22.0, -18.0, 35.0), mat_idx=3)

    return build_mesh_object(
        ASSET_ID,
        bm,
        ["SLOT_METAL_IRON", "SLOT_CONCRETE_AGED", "SLOT_DADO_GREEN", "SLOT_WALL_PLASTER"],
        uv_scale=2.5,
        smooth_angle_deg=35.0,
    )


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
