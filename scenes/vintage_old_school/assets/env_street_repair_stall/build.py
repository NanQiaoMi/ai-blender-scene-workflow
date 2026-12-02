"""Standalone asset builder: env_street_repair_stall (2.65 x 1.85 x 2.45 m).

Authentic 1980s Chinese county-town roadside bicycle repair & cobbler stall (街边修车补胎摊):
4 bamboo/timber corner posts with sloped blue-and-cream striped canvas tarpaulin awning,
weathered wooden workbench with vise & wooden tool crate, vintage upright cast-iron bicycle
hand air pump (老式打气筒), hanging spare rubber tires on the side post, white enamel water
basin for tube leak checks, two 4-legged wooden stools, & dedicated signboard
`env_street_repair_stall_Sign` mapped 1:1 to `repair_stall_sign_decal.png`.
"""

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
    add_sphere,
    build_mesh_object,
    run_build_and_save,
)

ASSET_ID = "env_street_repair_stall"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def _add_tire_ring(
    bm: bmesh.types.BMesh,
    center: tuple[float, float, float],
    radius: float,
    tube_r: float,
    *,
    mat_idx: int = 2,
) -> None:
    """Build a hanging spare rubber bicycle tire in the YZ plane."""
    cx, cy, cz = center
    segs = 20
    for i in range(segs):
        a0 = (2.0 * math.pi * i) / segs
        a1 = (2.0 * math.pi * (i + 1)) / segs
        am = 0.5 * (a0 + a1)
        seg_len = 2.0 * radius * math.sin(math.pi / segs) * 1.08
        add_box(
            bm,
            (cx, cy + radius * math.cos(am), cz + radius * math.sin(am)),
            (tube_r * 2.0, seg_len, tube_r * 2.0),
            rot_deg=(math.degrees(am) + 90.0, 0.0, 0.0),
            mat_idx=mat_idx,
        )


def build() -> bpy.types.Object:
    # Material indices:
    # 0 = SLOT_WOOD_DESK (bamboo/timber posts, workbench, tool crate, low stools)
    # 1 = SLOT_METAL_IRON (hand air pump barrel, wrenches, vise, tin oil can)
    # 2 = SLOT_CHALKBOARD (black rubber spare bicycle tires, air pump hose)
    # 3 = SLOT_DADO_GREEN (rebound -> blue/teal striped canvas tarpaulin roof)
    # 4 = SLOT_WALL_PLASTER (cream tarpaulin stripes & white enamel leak-test washbasin)
    # 5 = SLOT_BRICK_RED (red tool box / brick post weights)
    bm = bmesh.new()

    # 1. 4 timber awning posts anchored with stacked red brick weights at base
    post_xy = ((-1.15, -0.78, 2.28), (1.15, -0.78, 2.28), (-1.15, 0.78, 1.98), (1.15, 0.78, 1.98))
    for px, py, ph in post_xy:
        add_cylinder(bm, (px, py, ph * 0.5), 0.034, 0.030, ph, segments=10, mat_idx=0)
        add_box_bottom(bm, px, py, 0.0, 0.24, 0.20, 0.12, bevel=0.004, mat_idx=5)
    # Overhead eaves & ridge purlins
    add_cylinder(
        bm, (0.0, -0.78, 2.26), 0.026, 0.026, 2.48, segments=10, rot_deg=(0.0, 90.0, 0.0), mat_idx=0
    )
    add_cylinder(
        bm, (0.0, 0.78, 1.96), 0.026, 0.026, 2.48, segments=10, rot_deg=(0.0, 90.0, 0.0), mat_idx=0
    )
    for sx in (-1.15, 1.15):
        add_box(bm, (sx, 0.0, 2.11), (0.045, 1.78, 0.045), rot_deg=(-10.5, 0.0, 0.0), mat_idx=0)

    # 2. Sloped striped canvas tarpaulin canopy (alternating blue/teal & cream strips)
    num_stripes = 10
    stripe_w = 2.56 / num_stripes
    for si in range(num_stripes):
        sx = -1.28 + (si + 0.5) * stripe_w
        add_box(
            bm,
            (sx, 0.0, 2.16),
            (stripe_w * 0.99, 1.88, 0.020),
            rot_deg=(-10.5, 0.0, 0.0),
            mat_idx=3 if si % 2 == 0 else 4,
        )
        # Front drooping valance flap (-Y)
        add_box_bottom(
            bm, sx, -0.92, 2.18, stripe_w * 0.98, 0.015, 0.14, mat_idx=3 if si % 2 == 0 else 4
        )

    # 3. Weathered wooden repair workbench + tools + red metal toolbox + vise
    add_box_bottom(bm, -0.32, 0.16, 0.68, 1.24, 0.62, 0.045, bevel=0.005, mat_idx=0)
    for lx in (-0.88, 0.24):
        for ly in (-0.10, 0.42):
            add_box_bottom(bm, lx, ly, 0.0, 0.055, 0.055, 0.68, mat_idx=0)
    add_box_bottom(bm, -0.32, 0.16, 0.22, 1.12, 0.50, 0.028, mat_idx=0)
    # Red metal tool box & wrenches & oil can on bench
    add_box_bottom(bm, -0.68, 0.18, 0.725, 0.38, 0.22, 0.17, bevel=0.005, mat_idx=5)
    add_box_bottom(bm, -0.68, 0.18, 0.895, 0.14, 0.025, 0.04, mat_idx=1)
    # Bench vise & steel wrenches
    add_box_bottom(bm, 0.16, -0.06, 0.725, 0.14, 0.18, 0.12, bevel=0.005, mat_idx=1)
    for wi, wx in enumerate((-0.30, -0.18, -0.06)):
        add_box_bottom(
            bm, wx, 0.10, 0.725, 0.032, 0.24, 0.012, rot_deg=(0.0, 0.0, wi * 16.0 - 12.0), mat_idx=1
        )
    add_cylinder(bm, (-0.36, 0.34, 0.79), 0.045, 0.038, 0.13, segments=12, mat_idx=1)

    # 4. Iconic 1980s upright cast-iron bicycle hand air pump (老式打气筒) standing beside bench
    px, py = 0.55, -0.22
    add_box_bottom(bm, px, py, 0.0, 0.22, 0.08, 0.025, bevel=0.003, mat_idx=1)
    add_cylinder(bm, (px, py, 0.30), 0.024, 0.024, 0.56, segments=14, mat_idx=1)
    add_cylinder(bm, (px, py, 0.66), 0.009, 0.009, 0.20, segments=10, mat_idx=1)
    add_cylinder(
        bm, (px, py, 0.76), 0.016, 0.016, 0.22, segments=10, rot_deg=(0.0, 90.0, 0.0), mat_idx=0
    )
    # Looped rubber inflation hose resting on ground
    add_box(
        bm,
        (px + 0.14, py - 0.08, 0.06),
        (0.28, 0.016, 0.016),
        rot_deg=(0.0, 12.0, -24.0),
        mat_idx=2,
    )

    # 5. White enamel leak-testing water basin on ground + 2 low wooden stools
    add_cylinder(bm, (0.78, 0.28, 0.09), 0.17, 0.22, 0.18, segments=18, mat_idx=4)
    for sx, sy, rz in ((-0.82, -0.45, 14.0), (0.34, 0.44, -18.0)):
        add_box_bottom(
            bm, sx, sy, 0.30, 0.28, 0.22, 0.028, rot_deg=(0.0, 0.0, rz), bevel=0.004, mat_idx=0
        )
        for lx in (-0.09, 0.09):
            for ly in (-0.07, 0.07):
                add_box_bottom(bm, sx + lx, sy + ly, 0.0, 0.030, 0.030, 0.30, mat_idx=0)

    # 6. 3 hanging spare black rubber bicycle tires on the right awning post!
    for ti, tx_off in enumerate((-0.06, 0.02, 0.10)):
        _add_tire_ring(bm, (1.20 + tx_off, 0.05 + ti * 0.06, 1.48), 0.31, 0.026, mat_idx=2)

    # 7. Hanging enamel work-lamp + propped spoked wheel & green parts crate
    add_cylinder(bm, (0.0, -0.10, 2.02), 0.010, 0.010, 0.20, segments=8, mat_idx=1)
    add_cylinder(bm, (0.0, -0.10, 1.92), 0.14, 0.04, 0.075, segments=14, mat_idx=3)
    add_sphere(bm, (0.0, -0.10, 1.87), 0.038, u_segments=10, v_segments=8, mat_idx=6)

    # Propped spare spoked wheel leaning against right end of workbench
    _add_tire_ring(bm, (0.42, 0.35, 0.34), 0.30, 0.022, mat_idx=2)
    _add_tire_ring(bm, (0.42, 0.35, 0.34), 0.28, 0.010, mat_idx=1)
    add_cylinder(
        bm, (0.42, 0.35, 0.34), 0.024, 0.024, 0.07, segments=10, rot_deg=(0.0, 90.0, 0.0), mat_idx=1
    )
    for sp_i in range(6):
        ang_sp = sp_i * 30.0
        add_box(bm, (0.42, 0.35, 0.34), (0.008, 0.54, 0.008), rot_deg=(ang_sp, 0.0, 0.0), mat_idx=1)
    # Green wooden parts crate tucked under workbench
    add_box_bottom(bm, -0.45, 0.16, 0.248, 0.44, 0.32, 0.20, bevel=0.005, mat_idx=3)

    stall_obj = build_mesh_object(
        ASSET_ID,
        bm,
        [
            "SLOT_WOOD_DESK",
            "SLOT_METAL_IRON",
            "SLOT_CHALKBOARD",
            "SLOT_DADO_GREEN",
            "SLOT_WALL_PLASTER",
            "SLOT_BRICK_RED",
            "SLOT_WALL_PLASTER",
        ],
        uv_scale=1.0,
    )

    # Dedicated hanging repair stall wooden signboard (`repair_stall_sign_decal.png`) facing -Y
    bm_sign = bmesh.new()
    add_box_bottom(bm_sign, 0.0, -0.82, 1.80, 1.45, 0.04, 0.42, bevel=0.004, mat_idx=0)
    sign_obj = build_mesh_object(f"{ASSET_ID}_Sign", bm_sign, ["SLOT_WALL_PLASTER"], uv_scale=1.0)
    sign_obj.parent = stall_obj
    return stall_obj


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
