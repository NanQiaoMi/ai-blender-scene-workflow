"""Standalone asset builder: furn_student_desk_double (1.14 x 0.50 x 0.75 m).

Gate 3 exemplar (docs/DETAIL_BUDGET.md): built from joinery parts, not boxes —
three glued top boards with thumbnail edges, tapered legs with chamfered feet, beaded aprons,
a pencil-stop ovolo rail, frame-and-panel cubby sides, turned stretchers and footrest, brass
inkwell rims, domed iron bolt heads and forged satchel hooks.
Student sits on the -Y side; the book cubby opens towards them.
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
    add_loft,
    add_profiled_frame,
    add_sweep,
    dome_profile,
    molding_profile,
    profiled_slab_rings,
    rounded_rect_profile,
    tapered_leg_rings,
    turned_profile,
)
from blender_lib.geo_primitives import add_box, build_mesh_object  # noqa: E402
from scenes.vintage_old_school.assets._geo_utils import run_build_and_save  # noqa: E402

ASSET_ID = "furn_student_desk_double"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"

WOOD, IRON = 0, 1
WX, DY, HZ = 1.14, 0.50, 0.75
TOP_T = 0.026
BOARD_EDGE = 0.0025  # eased arris on every sawn board


def _board(bm, center, size, *, mat=WOOD) -> None:
    """Sawn board with eased (2-segment rounded) arrises — never a raw box."""
    add_box(bm, center, size, bevel=BOARD_EDGE, bevel_segments=2, mat_idx=mat)


def build() -> bpy.types.Object:
    bm = bmesh.new()
    top_z = HZ - TOP_T

    # --- Top: three glued boards, thumbnail edge on the outside, hairline glue joints ------
    widths = (0.17, 0.17, DY - 0.34)
    y = -DY * 0.5
    for i, w in enumerate(widths):
        edge = ((0.004, 0.0), (0.0, 0.008), (0.0, TOP_T - 0.005), (0.0025, TOP_T))
        add_loft(
            bm,
            profiled_slab_rings(
                (0.0, y + w * 0.5),
                top_z,
                (WX, w - 0.0012),
                edge=edge,
                corner_r=0.010 if i in (0, 2) else 0.003,
                corner_segments=4,
            ),
            mat_idx=WOOD,
        )
        y += w

    # Pencil-stop: ovolo rail along the far (+Y) edge, eased ends.
    stop = molding_profile("ovolo", 0.016, 0.012, samples=6)
    add_sweep(
        bm,
        stop,
        [(-WX * 0.5 + 0.03, DY * 0.5 - 0.002, HZ), (WX * 0.5 - 0.03, DY * 0.5 - 0.002, HZ)],
        end_ease=0.003,
        mat_idx=WOOD,
    )
    # Brass inkwell rims flush in the top (one per seat).
    for sx in (-1.0, 1.0):
        rim = [(0.024, -0.004), (0.026, 0.0), (0.026, 0.002), (0.022, 0.004), (0.016, 0.003)]
        add_lathe_axis(bm, rim, origin=(sx * 0.30, DY * 0.5 - 0.06, HZ), segments=24, mat_idx=IRON)

    # --- Legs: square, tapered below the apron, chamfered feet ------------------------------
    leg_x, leg_y = WX * 0.5 - 0.06, DY * 0.5 - 0.05
    apron_h = 0.09
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            add_loft(
                bm,
                tapered_leg_rings(
                    (sx * leg_x, sy * leg_y),
                    0.0,
                    top_z,
                    (0.046, 0.046),
                    (0.034, 0.034),
                    corner_r=0.005,
                    corner_segments=3,
                    end_chamfer=0.004,
                    straight_top=apron_h + 0.10,
                ),
                mat_idx=WOOD,
            )

    # --- Aprons with a bead moulding run under the visible edges ---------------------------
    apron_z = top_z - apron_h * 0.5
    for sy in (-1.0, 1.0):
        _board(bm, (0.0, sy * leg_y, apron_z), (leg_x * 2 - 0.04, 0.020, apron_h))
        bead = molding_profile("bead", 0.008, 0.012, samples=6)
        add_sweep(
            bm,
            bead,
            [
                (-leg_x + 0.024, sy * (leg_y + 0.010), top_z - apron_h),
                (leg_x - 0.024, sy * (leg_y + 0.010), top_z - apron_h),
            ][:: -int(sy)],
            end_ease=0.002,
            mat_idx=WOOD,
        )
    for sx in (-1.0, 1.0):
        _board(bm, (sx * leg_x, 0.0, apron_z), (0.020, leg_y * 2 - 0.04, apron_h))

    # --- Book cubby: shelf, far panel, centre divider, frame-and-panel ends ----------------
    cub_bot = top_z - apron_h - 0.11
    _board(bm, (0.0, 0.01, cub_bot), (leg_x * 2 - 0.05, leg_y * 2 - 0.04, 0.014))
    # Far side (modesty) panel: mitred frame + inset fielded board, like the ends.
    rail = rounded_rect_profile(0.028, 0.016, 0.003, segments=2, center=(0.014, 0.0))
    add_profiled_frame(
        bm,
        (leg_x - 0.024, leg_y - 0.012, cub_bot - 0.007),
        (-1.0, 0.0, 0.0),
        (0.0, 0.0, 1.0),
        leg_x * 2 - 0.048,
        0.124,
        rail,
        mat_idx=WOOD,
    )
    _board(bm, (0.0, leg_y - 0.012, cub_bot + 0.055), (leg_x * 2 - 0.09, 0.008, 0.07))
    _board(bm, (0.0, 0.01, cub_bot + 0.055), (0.012, leg_y * 2 - 0.06, 0.10))
    for sx in (-1.0, 1.0):
        x = sx * (leg_x - 0.004)
        add_profiled_frame(
            bm,
            (x, -leg_y + 0.024, cub_bot - 0.007),
            (0.0, 1.0, 0.0),
            (0.0, 0.0, 1.0),
            leg_y * 2 - 0.048,
            0.124,
            rail,
            mat_idx=WOOD,
        )
        _board(bm, (x, 0.0, cub_bot + 0.055), (0.008, leg_y * 2 - 0.09, 0.07))

    # --- Turned side stretchers and a turned footrest bar --------------------------------
    spindle = turned_profile(leg_y * 2 - 0.03, 0.014, 0.010, beads=(0.18, 0.5, 0.82), samples=32)
    for sx in (-1.0, 1.0):
        add_lathe_axis(
            bm, spindle, origin=(sx * leg_x, -leg_y + 0.015, 0.13), axis=(0, 1, 0), segments=16
        )
    foot = turned_profile(leg_x * 2 - 0.03, 0.016, 0.013, beads=(0.08, 0.5, 0.92), samples=40)
    add_lathe_axis(
        bm, foot, origin=(-leg_x + 0.015, -leg_y + 0.02, 0.10), axis=(1, 0, 0), segments=16
    )
    # Long back stretcher (square, eased) ties the frame together.
    _board(bm, (0.0, leg_y, 0.20), (leg_x * 2 - 0.03, 0.022, 0.032))

    # --- Iron: domed bolt heads at every leg/apron joint, forged satchel hooks ------------
    bolt = dome_profile(0.0065, 0.0045)
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            for dz in (-0.025, 0.025):
                add_lathe_axis(
                    bm,
                    bolt,
                    origin=(sx * leg_x, sy * (leg_y + 0.023), apron_z + dz),
                    axis=(0.0, sy, 0.0),
                    segments=10,
                    mat_idx=IRON,
                )
    hook_prof = rounded_rect_profile(0.007, 0.007, 0.0034, segments=3)
    for sx in (-1.0, 1.0):
        x0 = sx * (leg_x + 0.014)  # on the side apron's outer face
        path = [
            (x0, 0.0, apron_z + 0.02),
            (x0 + sx * 0.022, 0.0, apron_z + 0.012),
            (x0 + sx * 0.032, 0.0, apron_z - 0.010),
            (x0 + sx * 0.030, 0.0, apron_z - 0.030),
            (x0 + sx * 0.018, 0.0, apron_z - 0.040),
            (x0 + sx * 0.008, 0.0, apron_z - 0.030),
        ]
        add_sweep(bm, hook_prof, path, up=(0.0, 1.0, 0.0), end_ease=0.0015, mat_idx=IRON)
        # Back plate the hook is riveted to.
        add_box(
            bm,
            (x0 - sx * 0.002, 0.0, apron_z + 0.012),
            (0.004, 0.022, 0.045),
            bevel=0.0012,
            bevel_segments=2,
            mat_idx=IRON,
        )

    return build_mesh_object(
        ASSET_ID,
        bm,
        ["SLOT_WOOD_DESK", "SLOT_METAL_IRON"],
        uv_scale=1.2,
        smooth_shading=True,
        add_weighted_normals=True,
        auto_sharp_angle_deg=50.0,
    )


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
