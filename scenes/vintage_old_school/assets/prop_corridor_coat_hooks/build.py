"""Standalone asset builder: prop_corridor_coat_hooks (0.08 x 1.50 x 0.14 m)."""

from __future__ import annotations

import math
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
    build_mesh_object,
    run_build_and_save,
)

ASSET_ID = "prop_corridor_coat_hooks"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()
    dy = 1.50

    # Slots:
    # 0 = Wooden wall rail (SLOT_WOOD_DESK)
    # 1 = Brass coat hooks, screws & buckle (remapped to brass_gold_mat)
    # 2 = Olive canvas student satchel (remapped to satchel_mat)
    # 3 = Navy-blue cotton student jacket (remapped to navy_cloth_mat)
    # 4 = Crimson Young Pioneer scarf & ribbon band (remapped to flag_red_mat)
    # 5 = Woven straw student sunhat (remapped to straw_mat)

    # 1. Molded oak wall rail strip + top/bottom beveled trim + 4 brass screw heads
    add_box_bottom(bm, 0.000, 0.0, 0.0, 0.024, dy, 0.125, bevel=0.004, mat_idx=0)
    add_box_bottom(bm, 0.006, 0.0, 0.114, 0.028, dy - 0.02, 0.016, bevel=0.003, mat_idx=0)
    add_box_bottom(bm, 0.006, 0.0, -0.004, 0.028, dy - 0.02, 0.016, bevel=0.003, mat_idx=0)
    for sy in (-0.68, -0.22, 0.22, 0.68):
        add_cylinder(
            bm,
            (0.014, sy, 0.062),
            0.0055,
            0.0055,
            0.005,
            segments=10,
            rot_deg=(0.0, 90.0, 0.0),
            mat_idx=1,
        )

    # 2. Eight cast-brass double-prong coat & hat hooks along rail
    hook_ys = [-0.63 + i * 0.18 for i in range(8)]
    for py in hook_ys:
        add_box(bm, (0.015, py, 0.062), (0.006, 0.026, 0.068), bevel=0.002, mat_idx=1)
        # Upper curved hat prong + ball tip
        add_cylinder(
            bm,
            (0.040, py, 0.088),
            0.0045,
            0.0040,
            0.052,
            segments=8,
            rot_deg=(0.0, 56.0, 0.0),
            mat_idx=1,
        )
        add_cylinder(
            bm,
            (0.061, py, 0.104),
            0.0065,
            0.0065,
            0.010,
            segments=8,
            rot_deg=(0.0, 56.0, 0.0),
            mat_idx=1,
        )
        # Lower coat peg prong
        add_cylinder(
            bm,
            (0.034, py, 0.044),
            0.0045,
            0.0040,
            0.038,
            segments=8,
            rot_deg=(0.0, 72.0, 0.0),
            mat_idx=1,
        )

    # 3. Hook 2 (y = -0.45): Hanging 1980s olive canvas student satchel + brass buckle
    sy_bag = hook_ys[1]
    # Canvas strap loop draped from hook down to bag corners
    for side_y in (-0.085, 0.085):
        strap_len = math.hypot(0.235, abs(side_y))
        tilt_x = math.degrees(math.atan2(side_y, 0.235))
        add_box(
            bm,
            (0.056, sy_bag + side_y * 0.5, -0.042),
            (0.005, 0.022, strap_len),
            rot_deg=(tilt_x, -4.0, 0.0),
            mat_idx=2,
        )
    # Tilted canvas bag body + overlapped top flap + side pocket + brass buckle
    add_box(
        bm,
        (0.072, sy_bag, -0.230),
        (0.068, 0.250, 0.210),
        rot_deg=(3.0, -5.0, 4.0),
        bevel=0.010,
        bevel_segments=2,
        mat_idx=2,
    )
    add_box(
        bm,
        (0.098, sy_bag, -0.195),
        (0.018, 0.244, 0.120),
        rot_deg=(3.0, -7.0, 4.0),
        bevel=0.006,
        mat_idx=2,
    )
    add_box(bm, (0.112, sy_bag, -0.252), (0.006, 0.028, 0.022), rot_deg=(3.0, -5.0, 4.0), mat_idx=1)

    # 4. Hook 4 (y = -0.09): Draped vintage navy-blue student cotton jacket
    sy_coat = hook_ys[3]
    # Collar yoke hugging the upper hook
    add_box(bm, (0.054, sy_coat, 0.048), (0.036, 0.115, 0.060), bevel=0.010, mat_idx=3)
    # Three slightly draped vertical torso folds hanging down to z = -0.46
    for dx_f, dy_f, bw_f, bh_f, rot_y in (
        (0.058, -0.048, 0.054, 0.45, -3.5),
        (0.070, 0.002, 0.072, 0.48, -4.5),
        (0.058, 0.050, 0.052, 0.44, -2.5),
    ):
        add_box(
            bm,
            (dx_f, sy_coat + dy_f, -0.19),
            (0.042, bw_f, bh_f),
            rot_deg=(0.0, rot_y, 0.0),
            bevel=0.010,
            mat_idx=3,
        )
    # Hanging sleeve on front-right side + tiny brass jacket buttons
    add_box(
        bm,
        (0.088, sy_coat + 0.074, -0.18),
        (0.040, 0.055, 0.40),
        rot_deg=(6.0, -4.0, 0.0),
        bevel=0.010,
        mat_idx=3,
    )
    for bz in (-0.06, -0.16, -0.26):
        add_cylinder(
            bm,
            (0.094, sy_coat - 0.01, bz),
            0.006,
            0.006,
            0.005,
            segments=8,
            rot_deg=(0.0, 90.0, 0.0),
            mat_idx=1,
        )

    # 5. Hook 6 (y = +0.27): Crimson Young Pioneer scarf draped naturally in twin tails
    sy_scarf = hook_ys[5]
    add_box(bm, (0.052, sy_scarf, 0.045), (0.024, 0.055, 0.048), bevel=0.006, mat_idx=4)
    add_box(
        bm,
        (0.062, sy_scarf - 0.022, -0.12),
        (0.010, 0.042, 0.30),
        rot_deg=(-5.0, -4.0, 0.0),
        bevel=0.003,
        mat_idx=4,
    )
    add_box(
        bm,
        (0.066, sy_scarf + 0.020, -0.10),
        (0.010, 0.036, 0.26),
        rot_deg=(6.0, -5.0, 0.0),
        bevel=0.003,
        mat_idx=4,
    )

    # 6. Hook 7 (y = +0.45): Woven straw summer sunhat hung vertically by brim on upper prong
    hat_bm = bmesh.new()
    add_lathe(
        hat_bm,
        [
            (0.165, 0.000),
            (0.112, 0.014),
            (0.096, 0.030),
            (0.092, 0.095),
            (0.064, 0.112),
            (0.000, 0.116),
        ],
        segments=22,
        center=(0.0, 0.0, 0.0),
        close_bottom=False,
        close_top=True,
        mat_idx=5,
    )
    # Red ribbon hatband around crown base
    add_lathe(
        hat_bm,
        [(0.097, 0.028), (0.095, 0.046)],
        segments=22,
        center=(0.0, 0.0, 0.0),
        mat_idx=4,
    )
    # Rotate hat nearly vertical facing +X and hang on Hook 7
    from mathutils import Euler, Matrix, Vector  # noqa: E402

    xform = (
        Matrix.Translation(Vector((0.068, hook_ys[6], -0.025)))
        @ Euler((math.radians(-6.0), math.radians(82.0), math.radians(8.0)), "XYZ")
        .to_matrix()
        .to_4x4()
    )
    for v in hat_bm.verts:
        v.co = xform @ v.co
    hat_mesh = bpy.data.meshes.new("_tmp_hat")
    hat_bm.to_mesh(hat_mesh)
    hat_bm.free()
    bm.from_mesh(hat_mesh)
    bpy.data.meshes.remove(hat_mesh)

    return build_mesh_object(
        ASSET_ID,
        bm,
        [
            "SLOT_WOOD_DESK",
            "SLOT_METAL_IRON",
            "SLOT_FABRIC_CURTAIN",
            "SLOT_DADO_GREEN",
            "SLOT_BRICK_RED",
            "SLOT_WALL_PLASTER",
        ],
        uv_scale=2.2,
        smooth_angle_deg=35.0,
    )


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
