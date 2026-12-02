"""Standalone v4 asset builder for `hanging_lantern_post_v4` (stone plinth + octagonal lantern)."""

from __future__ import annotations

import math
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[4]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def build_asset() -> list[Any]:
    """Build `hanging_lantern_post_v4` (`0.62 x 0.58 x 2.38m`) bottom-centered at `(0,0,0)`."""
    import bmesh

    from blender_lib import geo_primitives as gp

    # Keep horizontal footprint balanced around (0,0) with lantern forward-left (-X/-Y).
    # Shift post center slightly (+X/+Y) so overall bbox stays centered at (0, 0, 0).
    px, py = 0.06, 0.08
    bm = bmesh.new()
    # Slots: 0 = CEDAR, 1 = IRON, 2 = WASHI, 3 = STONE
    slots = [
        "SLOT_AGED_CEDAR",
        "SLOT_WROUGHT_IRON",
        "SLOT_LANTERN_WASHI",
        "SLOT_MOSSY_COBBLE",
    ]

    # 1. Carved octagonal granite base plinth (`z: 0.0..0.34m`)
    gp.add_lathe(
        bm,
        [
            (0.20, 0.0),
            (0.20, 0.08),
            (0.16, 0.13),
            (0.145, 0.28),
            (0.115, 0.34),
        ],
        segments=8,
        center=(px, py, 0.0),
        close_bottom=True,
        close_top=True,
        mat_idx=3,
    )
    # Iron base collar band
    gp.add_cylinder(bm, (px, py, 0.35), 0.112, 0.105, 0.04, segments=8, mat_idx=1)

    # 2. Chamfered timber post (`z: 0.34..2.30m`) + stepped finial cap (`2.38m`)
    gp.add_box_bottom(bm, px, py, 0.34, 0.13, 0.13, 1.94, bevel=0.012, bevel_segments=2, mat_idx=0)
    gp.add_box_bottom(bm, px, py, 2.26, 0.18, 0.18, 0.045, bevel=0.006, mat_idx=0)
    gp.add_lathe(
        bm,
        [(0.075, 2.305), (0.04, 2.34), (0.012, 2.38)],
        segments=8,
        center=(px, py, 0.0),
        close_bottom=True,
        close_top=True,
        mat_idx=1,
    )

    # 3. Wrought-iron bracket arm extending forward-left toward `(-0.14, -0.14, 2.16)`
    lx, ly = -0.15, -0.12
    gp.add_welded_tube(
        bm,
        [(px, py, 2.18), (0.0, 0.02, 2.21), (lx, ly, 2.19)],
        radii=0.018,
        segments=10,
        cap_ends=True,
        mat_idx=1,
    )
    # Lower scroll knee brace + inner spiral ring
    gp.add_welded_tube(
        bm,
        [(px, py, 1.78), (0.02, 0.02, 1.96), (-0.06, -0.04, 2.11), (lx + 0.02, ly + 0.02, 2.19)],
        radii=0.013,
        segments=10,
        cap_ends=True,
        mat_idx=1,
    )
    # Collar clamp around timber post
    gp.add_box(bm, (px, py, 2.18), (0.15, 0.15, 0.045), bevel=0.004, mat_idx=1)
    gp.add_box(bm, (px, py, 1.78), (0.15, 0.15, 0.045), bevel=0.004, mat_idx=1)

    # 4. Hanging octagonal Japanese/vintage wood-lattice lantern (`z: 1.66..2.12m`)
    # Short iron suspension hook + ring
    gp.add_cylinder(bm, (lx, ly, 2.15), 0.008, 0.008, 0.08, segments=8, mat_idx=1)
    # Lantern pagoda cap & bottom base
    gp.add_lathe(
        bm,
        [
            (0.025, 2.115),
            (0.06, 2.085),
            (0.165, 2.035),
            (0.165, 2.015),
        ],
        segments=8,
        center=(lx, ly, 0.0),
        close_bottom=True,
        close_top=True,
        mat_idx=0,
    )
    gp.add_lathe(
        bm,
        [
            (0.145, 1.745),
            (0.145, 1.720),
            (0.055, 1.695),
            (0.014, 1.660),
        ],
        segments=8,
        center=(lx, ly, 0.0),
        close_bottom=True,
        close_top=True,
        mat_idx=0,
    )
    # 8 carved wooden corner ribs around glowing washi core
    rib_r = 0.132
    for idx in range(8):
        ang = idx * (2.0 * math.pi / 8.0) + math.pi / 8.0
        rx = lx + math.cos(ang) * rib_r
        ry = ly + math.sin(ang) * rib_r
        gp.add_box(
            bm,
            (rx, ry, 1.88),
            (0.018, 0.018, 0.275),
            rot_deg=(0.0, 0.0, math.degrees(ang)),
            bevel=0.002,
            mat_idx=0,
        )
    # Mid horizontal timber muntin ring
    gp.add_lathe(
        bm,
        [(0.128, 1.872), (0.140, 1.872), (0.140, 1.890), (0.128, 1.890)],
        segments=8,
        center=(lx, ly, 0.0),
        close_bottom=False,
        close_top=False,
        mat_idx=0,
    )

    # Inner glowing washi paper diffuser core (`SLOT_LANTERN_WASHI`)
    gp.add_lathe(
        bm,
        [
            (0.095, 1.750),
            (0.122, 1.820),
            (0.124, 1.945),
            (0.100, 2.015),
        ],
        segments=16,
        center=(lx, ly, 0.0),
        close_bottom=True,
        close_top=True,
        mat_idx=2,
    )

    lantern_obj = gp.build_mesh_object(
        "HangingLanternPost_V4",
        bm,
        slots,
        uv_scale=1.0,
        smooth_shading=True,
        add_bevel=False,
        add_weighted_normals=True,
    )
    return [lantern_obj]


def main() -> None:
    """Build standalone asset, run Gate 3 QA, and export `asset.blend`."""
    import bpy

    from blender_lib import asset_qa
    from blender_lib.geo_primitives import save_asset_blend

    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    objs = build_asset()
    qa = asset_qa.audit_standalone_asset(
        objs,
        expected_dims={"width_x": 0.62, "depth_y": 0.58, "height_z": 2.38},
        min_poly_count=120,
    )
    if not qa["passed"]:
        raise RuntimeError(f"hanging_lantern_post_v4 failed Gate 3 QA: {qa['errors']}")
    save_asset_blend(Path(__file__).resolve().parent / "asset.blend")


if __name__ == "__main__":
    main()
