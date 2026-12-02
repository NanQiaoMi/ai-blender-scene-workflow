"""Standalone asset builder: prop_book_stack_set (0.28 x 0.20 x 0.16 m)."""

from __future__ import annotations

import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import bmesh  # noqa: E402
import bpy  # noqa: E402
from mathutils import Euler, Matrix, Vector  # noqa: E402

from scenes.vintage_old_school.assets._geo_utils import (  # noqa: E402
    add_box,
    add_box_bottom,
    add_cylinder,
    build_mesh_object,
    run_build_and_save,
)

ASSET_ID = "prop_book_stack_set"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def _add_hardcover_book(
    bm: bmesh.types.BMesh,
    cx: float,
    cy: float,
    z_bot: float,
    bw: float,
    bd: float,
    bh: float,
    yaw_deg: float,
    cover_mat: int,
) -> None:
    """Add a realistic textbook with bottom/top cloth covers, rounded spine & cream page block."""
    temp = bmesh.new()
    cov_t = 0.0038
    inset = 0.005
    # Bottom board, top board, left rounded cloth spine (-X), recessed cream page block (mat 0)
    add_box_bottom(temp, 0.0, 0.0, 0.0, bw, bd, cov_t, bevel=0.001, mat_idx=cover_mat)
    add_box_bottom(temp, 0.0, 0.0, bh - cov_t, bw, bd, cov_t, bevel=0.001, mat_idx=cover_mat)
    add_box_bottom(
        temp,
        -bw * 0.5 + cov_t * 1.1,
        0.0,
        cov_t * 0.5,
        cov_t * 2.2,
        bd,
        bh - cov_t,
        bevel=0.002,
        mat_idx=cover_mat,
    )
    add_box_bottom(
        temp,
        inset * 0.3,
        0.0,
        cov_t,
        bw - inset * 1.4,
        bd - inset * 1.8,
        bh - 2.0 * cov_t,
        bevel=0.001,
        mat_idx=0,
    )
    add_cylinder(
        temp,
        (-bw * 0.5 + 0.002, 0.0, bh * 0.5),
        bh * 0.48,
        bh * 0.48,
        bd - 0.002,
        segments=10,
        rot_deg=(90.0, 0.0, 0.0),
        mat_idx=cover_mat,
    )

    xform = (
        Matrix.Translation(Vector((cx, cy, z_bot)))
        @ Euler((0.0, 0.0, math.radians(yaw_deg)), "XYZ").to_matrix().to_4x4()
    )
    for v in temp.verts:
        v.co = xform @ v.co
    tmesh = bpy.data.meshes.new("_tmp_book")
    temp.to_mesh(tmesh)
    temp.free()
    bm.from_mesh(tmesh)
    bpy.data.meshes.remove(tmesh)


def build() -> bpy.types.Object:
    bm = bmesh.new()

    # Slots:
    # 0 = Cream paper page block & bookmark (remapped to paper_mat)
    # 1 = Crimson cloth textbook cover (remapped to book_red_mat)
    # 2 = Slate-navy cloth textbook cover (remapped to book_blue_mat)
    # 3 = Olive cloth notebook cover (remapped to satchel_mat)
    # 4 = Teacher's beveled wooden ruler / pointer (SLOT_WOOD_DESK)

    books = [
        (0.000, 0.000, 0.000, 0.275, 0.198, 0.036, 3.0, 2),
        (0.006, -0.005, 0.036, 0.258, 0.186, 0.033, -6.5, 1),
        (-0.007, 0.004, 0.069, 0.246, 0.180, 0.034, 5.0, 3),
        (0.004, 0.002, 0.103, 0.218, 0.162, 0.026, -11.0, 1),
    ]
    for cx, cy, zb, bw, bd, bh, yaw, cmat in books:
        _add_hardcover_book(bm, cx, cy, zb, bw, bd, bh, yaw, cmat)

    # Protruding cream paper bookmark tab sticking out of 3rd textbook
    add_box(bm, (0.105, -0.045, 0.086), (0.068, 0.028, 0.002), rot_deg=(0.0, 0.0, -18.0), mat_idx=0)

    # Teacher's 44 cm beveled wooden pointer / scale ruler resting diagonally across top book
    add_box_bottom(
        bm,
        0.015,
        -0.010,
        0.129,
        0.440,
        0.034,
        0.008,
        rot_deg=(0.0, 0.0, 16.0),
        bevel=0.002,
        mat_idx=4,
    )

    return build_mesh_object(
        ASSET_ID,
        bm,
        [
            "SLOT_WALL_PLASTER",
            "SLOT_BRICK_RED",
            "SLOT_DADO_GREEN",
            "SLOT_METAL_IRON",
            "SLOT_WOOD_DESK",
        ],
        uv_scale=3.0,
        smooth_angle_deg=35.0,
    )


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
