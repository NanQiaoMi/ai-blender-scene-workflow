"""Standalone v4 asset builder for `twilight_backdrop_v4` (L2 brick garden wall & houses)."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[4]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def build_asset() -> list[Any]:
    """Build L2 street backdrop enclosure (`~11.0 x 4.5 x 4.2m`) bottom-centered at `(0,0,0)`."""
    import bmesh
    import bpy

    from blender_lib import geo_primitives as gp

    bm = bmesh.new()
    # Slots: 0 = BRICK_WALL, 1 = ROOF_TILE, 2 = CEDAR, 3 = PLASTER, 4 = INTERIOR_WINDOW
    slots = [
        "SLOT_BRICK_WALL",
        "SLOT_ROOF_TILE",
        "SLOT_AGED_CEDAR",
        "SLOT_WEATHERED_PLASTER",
        "SLOT_INTERIOR_WINDOW",
    ]

    # 0. Continuous rear wet street / garden ground skirt so walls NEVER float in mid-air
    gp.add_box_bottom(bm, -0.5, 0.2, 0.0, 17.5, 9.5, 0.14, mat_idx=0)

    # 1. Continuous mossy brick garden perimeter wall spanning left-to-right behind kiosk
    wall_w, wall_h, wall_y = 16.0, 1.95, -1.75
    gp.add_box_bottom(bm, -0.5, wall_y, 0.0, wall_w, 0.34, wall_h, bevel=0.008, mat_idx=0)
    # Left brick garden wall return closing off the left edge (`x = -7.4`)
    gp.add_box_bottom(bm, -7.4, -2.9, 0.0, 0.36, 2.6, wall_h, bevel=0.008, mat_idx=0)
    gp.add_box_bottom(bm, -7.4, -2.9, wall_h, 0.44, 2.68, 0.10, bevel=0.01, mat_idx=1)
    # Brick piers every ~2.4m
    for px in (-7.2, -4.8, -2.4, 0.0, 2.4, 4.8, 7.2):
        gp.add_box_bottom(bm, px, wall_y, 0.0, 0.44, 0.44, wall_h + 0.14, bevel=0.008, mat_idx=0)
        gp.add_box_bottom(bm, px, wall_y, wall_h + 0.14, 0.52, 0.52, 0.08, bevel=0.008, mat_idx=1)
    # Clay tile coping crest along garden wall
    gp.add_box_bottom(bm, -0.5, wall_y, wall_h, wall_w, 0.44, 0.10, bevel=0.01, mat_idx=1)

    # 2. Slatted cedar privacy fence topper (`y = -1.75m`, `z = 2.05..2.55m`)
    for bx_center in (-5.9, -3.5, 3.6):
        gp.add_box_bottom(bm, bx_center, wall_y, 2.14, 2.15, 0.06, 0.05, mat_idx=2)
        gp.add_box_bottom(bm, bx_center, wall_y, 2.44, 2.15, 0.06, 0.05, mat_idx=2)
        for s_idx in range(11):
            sx = bx_center - 1.0 + s_idx * 0.20
            gp.add_box_bottom(bm, sx, wall_y, 2.04, 0.09, 0.03, 0.48, bevel=0.003, mat_idx=2)

    # 3. Distant neighbor warm-lit street townhouse facades on left-rear & right-rear
    for nx, nw, nh in ((-4.8, 4.6, 3.85), (3.5, 3.8, 4.15)):
        gp.add_box_bottom(bm, nx, 0.95, 0.0, nw, 2.2, nh, bevel=0.01, mat_idx=3)
        # Molded lower stone apron
        gp.add_box_bottom(bm, nx, 0.95, 0.0, nw + 0.06, 2.26, 0.45, mat_idx=0)
        # Upper recessed timber window bay with warm interior glow (`SLOT_INTERIOR_WINDOW`)
        win_z = 2.55
        gp.add_box(bm, (nx, -0.17, win_z), (1.05, 0.08, 1.05), bevel=0.005, mat_idx=2)
        gp.add_box(bm, (nx, -0.18, win_z), (0.86, 0.03, 0.86), mat_idx=4)
        # Outward-sloped clay roof over neighbor house
        gp.add_safe_pitched_roof(
            bm,
            (nx, 0.95),
            span_x=nw,
            length_y=2.2,
            z_eave=nh - 0.55,
            pitch_deg=24.0,
            eave_overhang=0.22,
            thickness=0.10,
            ridge_cap_h=0.07,
            mat_roof=1,
            mat_trim=2,
            mat_gable=3,
        )

    backdrop_obj = gp.build_mesh_object(
        "TwilightBackdrop_V4",
        bm,
        slots,
        collection=bpy.context.scene.collection,
        uv_scale=1.0,
        smooth_shading=True,
        add_weighted_normals=True,
    )
    # Center XY footprint strictly at (0, 0, 0) for bottom-center asset contract
    xs = [v.co.x for v in backdrop_obj.data.vertices]
    ys = [v.co.y for v in backdrop_obj.data.vertices]
    cx = 0.5 * (min(xs) + max(xs))
    cy = 0.5 * (min(ys) + max(ys))
    for v in backdrop_obj.data.vertices:
        v.co.x -= cx
        v.co.y -= cy
    backdrop_obj.data.update()
    return [backdrop_obj]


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
        expected_dims={"width_x": 17.5, "depth_y": 9.5, "height_z": 4.2},
        min_poly_count=120,
    )
    if not qa["passed"]:
        raise RuntimeError(f"twilight_backdrop_v4 failed Gate 3 QA: {qa['errors']}")
    save_asset_blend(Path(__file__).resolve().parent / "asset.blend")


if __name__ == "__main__":
    main()
