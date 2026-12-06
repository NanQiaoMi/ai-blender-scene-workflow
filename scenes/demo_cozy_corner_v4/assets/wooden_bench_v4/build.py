"""Standalone v4 asset builder for `wooden_bench_v4` (contoured cedar bench + iron scroll arms)."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[4]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def build_asset() -> list[Any]:
    """Build `wooden_bench_v4` (`1.38 x 0.56 x 0.84m`) bottom-centered at `(0,0,0)`."""
    import bmesh

    from blender_lib import env_details as ed
    from blender_lib import geo_primitives as gp

    bm = bmesh.new()
    # Slots: 0 = SLOT_AGED_CEDAR, 1 = SLOT_WROUGHT_IRON
    slots = ["SLOT_AGED_CEDAR", "SLOT_WROUGHT_IRON"]

    seat_w = 1.36
    seat_h = 0.43
    leg_x = 0.54
    front_y = -0.20
    back_y = 0.18

    # 1. Four chamfered timber legs + side stretchers + diagonal knee braces
    for sx in (-1.0, 1.0):
        lx = sx * leg_x
        # Front leg
        gp.add_box_bottom(bm, lx, front_y, 0.0, 0.065, 0.065, seat_h, bevel=0.005, mat_idx=0)
        # Rear leg (rises continuously as backrest post)
        gp.add_box(
            bm,
            (lx, back_y + 0.03, 0.42),
            (0.065, 0.065, 0.84),
            rot_deg=(-8.0, 0.0, 0.0),
            bevel=0.005,
            mat_idx=0,
        )
        # Lower side rail & upper seat apron
        gp.add_box(bm, (lx, -0.01, 0.16), (0.045, 0.40, 0.055), bevel=0.004, mat_idx=0)
        gp.add_box(bm, (lx, -0.01, seat_h - 0.04), (0.055, 0.42, 0.065), bevel=0.004, mat_idx=0)
        # Iron foot shoes grounded at z=0
        gp.add_box_bottom(bm, lx, front_y, 0.0, 0.072, 0.072, 0.045, bevel=0.003, mat_idx=1)

    # Rear longitudinal stretcher rail
    gp.add_box(bm, (0.0, 0.12, 0.16), (seat_w - 0.14, 0.045, 0.055), bevel=0.004, mat_idx=0)
    # Center seat support batten
    gp.add_box(bm, (0.0, -0.02, seat_h - 0.035), (0.055, 0.40, 0.055), bevel=0.004, mat_idx=0)

    # 2. Five ergonomic contoured cedar seat slats with subtle human micro-jitter
    slat_ys = (-0.21, -0.115, -0.02, 0.075, 0.165)
    slat_zs = (seat_h + 0.006, seat_h - 0.002, seat_h - 0.006, seat_h - 0.002, seat_h + 0.005)
    for idx, (sy, sz) in enumerate(zip(slat_ys, slat_zs, strict=True)):
        jitter = gp.compute_micro_jitter_transform(108, idx, pos_m=0.0015, rot_deg=0.4)
        gp.add_box(
            bm,
            (jitter["loc_offset"][0], sy + jitter["loc_offset"][1], sz),
            (seat_w, 0.076, 0.026),
            rot_deg=(
                jitter["rot_offset_deg"][0],
                jitter["rot_offset_deg"][1],
                jitter["rot_offset_deg"][2],
            ),
            bevel=0.005,
            bevel_segments=2,
            mat_idx=0,
        )
        # Tiny iron carriage bolt heads above left & right frames
        for sx in (-1.0, 1.0):
            gp.add_cylinder(
                bm,
                (sx * leg_x, sy, sz + 0.014),
                0.008,
                0.006,
                0.006,
                segments=8,
                mat_idx=1,
            )

    # 3. Three backrest cedar slats tilted backward with slight vertical spacing
    for idx, (bz, by) in enumerate(((0.56, 0.195), (0.67, 0.212), (0.785, 0.230))):
        jitter = gp.compute_micro_jitter_transform(214, idx, pos_m=0.0015, rot_deg=0.35)
        gp.add_box(
            bm,
            (0.0, by, bz),
            (seat_w, 0.026, 0.082),
            rot_deg=(
                -9.0 + jitter["rot_offset_deg"][0],
                jitter["rot_offset_deg"][1],
                jitter["rot_offset_deg"][2],
            ),
            bevel=0.005,
            bevel_segments=2,
            mat_idx=0,
        )

    # 4. Sculpted wrought-iron scroll armrests on both sides
    for sx in (-1.0, 1.0):
        ax = sx * (leg_x + 0.04)
        scroll_pts = [
            (ax, back_y + 0.01, 0.62),
            (ax, 0.02, 0.61),
            (ax, -0.14, 0.60),
            (ax, -0.23, 0.56),
            (ax, -0.21, 0.49),
            (ax, -0.18, 0.45),
        ]
        smooth_scroll, smooth_rads = ed.smooth_polyline_catmull_rom(
            scroll_pts, [0.014] * len(scroll_pts), subdivisions=3
        )
        gp.add_welded_tube(
            bm, smooth_scroll, radii=smooth_rads, segments=12, cap_ends=True, mat_idx=1
        )
        # Top wooden armrest pad
        gp.add_box(bm, (ax, -0.06, 0.625), (0.055, 0.34, 0.022), bevel=0.006, mat_idx=0)
        # Vertical support stanchion into seat rail
        gp.add_cylinder(bm, (ax, -0.14, 0.515), 0.012, 0.014, 0.18, segments=10, mat_idx=1)

    bench_obj = gp.build_mesh_object(
        "WoodenBench_V4",
        bm,
        slots,
        uv_scale=1.0,
        smooth_shading=True,
        add_bevel=True,
        bevel_width=0.003,
        bevel_segments=2,
        add_weighted_normals=True,
    )
    return [bench_obj]


def main() -> None:
    """Build standalone asset, run Gate 3 QA, and export `asset.blend`."""
    from blender_lib import asset_qa
    from blender_lib.geo_primitives import begin_clean_asset_scene, save_asset_blend

    begin_clean_asset_scene()
    objs = build_asset()
    qa = asset_qa.audit_standalone_asset(
        objs,
        expected_dims={"width_x": 1.38, "depth_y": 0.56, "height_z": 0.84},
        min_poly_count=120,
    )
    if not qa["passed"]:
        raise RuntimeError(f"wooden_bench_v4 failed Gate 3 QA: {qa['errors']}")
    save_asset_blend(Path(__file__).resolve().parent / "asset.blend")


if __name__ == "__main__":
    main()
