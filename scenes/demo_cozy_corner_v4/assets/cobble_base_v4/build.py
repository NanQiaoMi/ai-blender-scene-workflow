"""Standalone v4 asset builder for `cobble_base_v4` (wet cobble deck + iron drain grate)."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[4]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def _create_subdivided_cobble_deck(
    name: str,
    width_x: float,
    depth_y: float,
    thickness_z: float,
    nx: int,
    ny: int,
    slot_name: str,
) -> Any:
    import bmesh
    import bpy

    from blender_lib.geo_primitives import apply_box_uv, ensure_slot_material

    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=nx, y_segments=ny, size=0.5)
    for v in bm.verts:
        v.co.x *= width_x
        v.co.y *= depth_y
        v.co.z = thickness_z

    # Extrude downward to create a clean watertight slab with dense top grid
    top_faces = list(bm.faces)
    res = bmesh.ops.extrude_face_region(bm, geom=top_faces)
    extruded_verts = [ele for ele in res["geom"] if isinstance(ele, bmesh.types.BMVert)]
    for v in extruded_verts:
        v.co.z = 0.0
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    apply_box_uv(bm, uv_scale=1.0, overwrite=True)

    mesh = bpy.data.meshes.new(f"{name}_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    obj.data.materials.append(ensure_slot_material(slot_name))
    for poly in obj.data.polygons:
        poly.use_smooth = True
    return obj


def build_asset() -> list[Any]:
    """Build `cobble_base_v4` bottom-centered at `(0, 0, 0)` with 1 UV = 1m."""
    import bmesh

    from blender_lib import geo_primitives as gp

    created: list[Any] = []

    # 1. Subdivided main cobble slab (`5.6m x 4.8m`, top z=0.145m) ready for micro-displacement
    deck = _create_subdivided_cobble_deck(
        "CobbleBase_Deck",
        width_x=5.60,
        depth_y=4.80,
        thickness_z=0.145,
        nx=64,
        ny=56,
        slot_name="SLOT_MOSSY_COBBLE",
    )
    created.append(deck)

    # 2. Raised granite curb stones + kiosk stone apron step (`z up to 0.18m`)
    bm_curb = bmesh.new()
    # Recessed back stone plinth under tea kiosk (`x: -1.35..1.35`, `y: -0.55..1.45`)
    gp.add_box_bottom(
        bm_curb,
        0.0,
        0.45,
        0.14,
        2.75,
        2.05,
        0.04,
        bevel=0.006,
        bevel_segments=2,
        mat_idx=0,
    )
    # Front (-Y) granite curb blocks with tiny physical shadow joints
    num_front = 11
    step_x = 5.48 / num_front
    for idx in range(num_front):
        cx = -2.74 + (idx + 0.5) * step_x
        gp.add_box_bottom(
            bm_curb,
            cx,
            -2.28,
            0.13,
            step_x - 0.008,
            0.18,
            0.05,
            bevel=0.008,
            bevel_segments=2,
            mat_idx=0,
        )
    # Left (-X) granite curb blocks
    num_left = 9
    step_y = 4.46 / num_left
    for idx in range(num_left):
        cy = -2.14 + (idx + 0.5) * step_y
        gp.add_box_bottom(
            bm_curb,
            -2.68,
            cy,
            0.13,
            0.18,
            step_y - 0.008,
            0.05,
            bevel=0.008,
            bevel_segments=2,
            mat_idx=0,
        )
    curb_obj = gp.build_mesh_object(
        "CobbleBase_Curb",
        bm_curb,
        ["SLOT_MOSSY_COBBLE"],
        uv_scale=1.0,
        smooth_shading=True,
        add_bevel=False,
    )
    created.append(curb_obj)

    # 3. Embedded cast-iron street storm-drain grate near front-left gutter
    bm_grate = bmesh.new()
    grate_cx, grate_cy, grate_z = -0.75, -1.96, 0.142
    grate_w, grate_d = 1.65, 0.20
    # Outer perimeter cast-iron frame
    gp.add_box_bottom(
        bm_grate,
        grate_cx,
        grate_cy - 0.088,
        grate_z,
        grate_w,
        0.024,
        0.014,
        bevel=0.003,
        mat_idx=0,
    )
    gp.add_box_bottom(
        bm_grate,
        grate_cx,
        grate_cy + 0.088,
        grate_z,
        grate_w,
        0.024,
        0.014,
        bevel=0.003,
        mat_idx=0,
    )
    for end_sx in (-1.0, 1.0):
        gp.add_box_bottom(
            bm_grate,
            grate_cx + end_sx * (grate_w * 0.5 - 0.015),
            grate_cy,
            grate_z,
            0.03,
            grate_d,
            0.014,
            bevel=0.003,
            mat_idx=0,
        )
    # 18 cross grate bars with clean physical water slots between them
    bar_count = 18
    for b_idx in range(bar_count):
        bx = grate_cx - grate_w * 0.46 + b_idx * (grate_w * 0.92 / (bar_count - 1))
        gp.add_box_bottom(
            bm_grate,
            bx,
            grate_cy,
            grate_z,
            0.022,
            grate_d - 0.03,
            0.012,
            bevel=0.002,
            mat_idx=0,
        )
    grate_obj = gp.build_mesh_object(
        "CobbleBase_DrainGrate",
        bm_grate,
        ["SLOT_WROUGHT_IRON"],
        uv_scale=1.0,
        smooth_shading=True,
        add_weighted_normals=True,
    )
    created.append(grate_obj)
    return created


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
        expected_dims={"width_x": 5.6, "depth_y": 4.8, "height_z": 0.18},
        min_poly_count=200,
    )
    if not qa["passed"]:
        raise RuntimeError(f"cobble_base_v4 failed Gate 3 QA: {qa['errors']}")
    save_asset_blend(Path(__file__).resolve().parent / "asset.blend")


if __name__ == "__main__":
    main()
