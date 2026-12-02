"""Standalone v4 asset builder for `wooden_planter_shrub_v4` (box + multi-branch shrub)."""

from __future__ import annotations

import math
import random
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[4]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def build_asset() -> list[Any]:
    """Build `wooden_planter_shrub_v4` (`0.78 x 0.50 x 1.05m`) bottom-centered at `(0,0,0)`."""
    import bmesh
    import bpy
    from mathutils import Vector

    from blender_lib import env_details as ed
    from blender_lib import geo_primitives as gp

    bm_box = bmesh.new()
    # Slots: 0 = CEDAR, 1 = IRON
    w, d, h = 0.78, 0.50, 0.44

    # 4 corner posts + corner iron brackets + slatted planks
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            cx = sx * (w * 0.5 - 0.032)
            cy = sy * (d * 0.5 - 0.032)
            gp.add_box_bottom(bm_box, cx, cy, 0.0, 0.056, 0.056, h, bevel=0.004, mat_idx=0)
            # Corner iron straps top & lower
            for bz in (0.09, h - 0.07):
                gp.add_box_bottom(bm_box, cx, cy, bz, 0.062, 0.062, 0.028, bevel=0.002, mat_idx=1)

    # 3 tiers of horizontal timber planks with tiny 3mm shadow gaps
    for row in range(3):
        pz = 0.065 + row * 0.118
        for sy in (-1.0, 1.0):
            gp.add_box_bottom(
                bm_box,
                0.0,
                sy * (d * 0.5 - 0.02),
                pz,
                w - 0.07,
                0.024,
                0.11,
                bevel=0.003,
                mat_idx=0,
            )
        for sx in (-1.0, 1.0):
            gp.add_box_bottom(
                bm_box,
                sx * (w * 0.5 - 0.02),
                0.0,
                pz,
                0.024,
                d - 0.07,
                0.11,
                bevel=0.003,
                mat_idx=0,
            )

    # Molded top cap rim around planter
    gp.add_box_bottom(
        bm_box, 0.0, d * 0.5 - 0.02, h - 0.025, w, 0.055, 0.03, bevel=0.004, mat_idx=0
    )
    gp.add_box_bottom(
        bm_box, 0.0, -d * 0.5 + 0.02, h - 0.025, w, 0.055, 0.03, bevel=0.004, mat_idx=0
    )
    gp.add_box_bottom(
        bm_box, w * 0.5 - 0.02, 0.0, h - 0.025, 0.055, d - 0.04, 0.03, bevel=0.004, mat_idx=0
    )
    gp.add_box_bottom(
        bm_box, -w * 0.5 + 0.02, 0.0, h - 0.025, 0.055, d - 0.04, 0.03, bevel=0.004, mat_idx=0
    )
    # Dark soil bed slab (`z=0.39`)
    gp.add_box_bottom(bm_box, 0.0, 0.0, 0.34, w - 0.08, d - 0.08, 0.05, mat_idx=0)

    box_obj = gp.build_mesh_object(
        "PlanterBox_V4",
        bm_box,
        ["SLOT_AGED_CEDAR", "SLOT_WROUGHT_IRON"],
        uv_scale=1.0,
        smooth_shading=True,
        add_weighted_normals=True,
    )

    # Multi-stem woody shrub branches + curved V-fold leaf sprigs (NO low-poly potato blobs!)
    bm_stems = bmesh.new()
    bm_leaves = bmesh.new()
    bm_leaves.loops.layers.uv.new("UVMap")
    rng = random.Random(404)

    stem_bases = [
        (-0.14, -0.04, 0.38, 0.54, (-0.06, -0.04)),
        (0.0, 0.01, 0.38, 0.62, (0.02, 0.03)),
        (0.14, -0.02, 0.38, 0.50, (0.06, -0.03)),
        (-0.06, 0.04, 0.38, 0.48, (-0.04, 0.05)),
        (0.08, 0.05, 0.38, 0.52, (0.04, 0.04)),
    ]
    tips: list[tuple[float, float, float]] = []
    for bx, by, bz, height, (dx, dy) in stem_bases:
        pts = [
            (bx, by, bz),
            (bx + dx * 0.45, by + dy * 0.45, bz + height * 0.5),
            (bx + dx, by + dy, bz + height),
        ]
        s_pts, s_rads = ed.smooth_polyline_catmull_rom(pts, [0.018, 0.012, 0.007], subdivisions=2)
        gp.add_welded_tube(bm_stems, s_pts, radii=s_rads, segments=7, cap_ends=True, mat_idx=0)
        tips.append(s_pts[-1])
        # Secondary fork twig
        mid = s_pts[len(s_pts) // 2]
        fx, fy = rng.uniform(-0.07, 0.07), rng.uniform(-0.05, 0.05)
        sub_pts = [mid, (mid[0] + fx, mid[1] + fy, mid[2] + 0.16)]
        gp.add_welded_tube(bm_stems, sub_pts, radii=[0.009, 0.004], segments=6, mat_idx=0)
        tips.append(sub_pts[-1])

    # Curved V-fold alpha leaf sprigs around every branch tip + mid crown
    for tip in tips:
        for _ in range(7):
            ox = rng.uniform(-0.05, 0.05)
            oy = rng.uniform(-0.04, 0.04)
            oz = rng.uniform(-0.06, 0.05)
            center = Vector(
                (
                    max(-0.30, min(0.30, tip[0] + ox)),
                    max(-0.18, min(0.18, tip[1] + oy)),
                    min(1.03, tip[2] + oz),
                )
            )
            out = (center - Vector((0.0, 0.0, 0.42))).normalized()
            yaw_deg = math.degrees(math.atan2(out.y, out.x)) + rng.uniform(-50.0, 50.0)
            pitch_deg = rng.uniform(-26.0, 32.0)
            roll_deg = rng.uniform(-28.0, 28.0)
            ed._add_curved_leaf_sprig(
                bm_leaves,
                (float(center.x), float(center.y), float(center.z)),
                rng.uniform(0.13, 0.18),
                (pitch_deg, roll_deg, yaw_deg),
                0,
            )

    stems_obj = gp.build_mesh_object(
        "PlanterShrub_Stems",
        bm_stems,
        ["SLOT_AGED_CEDAR"],
        uv_scale=1.0,
        smooth_shading=True,
    )
    leaf_mesh = bpy.data.meshes.new("PlanterShrub_Leaves_Mesh")
    bm_leaves.to_mesh(leaf_mesh)
    bm_leaves.free()
    leaf_obj = bpy.data.objects.new("PlanterShrub_Leaves", leaf_mesh)
    bpy.context.scene.collection.objects.link(leaf_obj)
    leaf_obj.data.materials.append(gp.ensure_slot_material("SLOT_FOLIAGE_LEAF"))
    for poly in leaf_obj.data.polygons:
        poly.use_smooth = True

    return [box_obj, stems_obj, leaf_obj]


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
        expected_dims={"width_x": 0.78, "depth_y": 0.50, "height_z": 1.05},
        min_poly_count=120,
    )
    if not qa["passed"]:
        raise RuntimeError(f"wooden_planter_shrub_v4 failed Gate 3 QA: {qa['errors']}")
    save_asset_blend(Path(__file__).resolve().parent / "asset.blend")


if __name__ == "__main__":
    main()
