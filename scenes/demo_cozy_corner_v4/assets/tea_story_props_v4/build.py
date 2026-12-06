"""Standalone v4 asset builder for `tea_story_props_v4` (A-frame chalk menu & umbrella stand)."""

from __future__ import annotations

import math
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[4]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def build_asset() -> list[Any]:
    """Build street-corner story cluster as separate collision-clean sub-props grounded at `z=0`."""
    import bmesh

    from blender_lib import geo_primitives as gp

    slots = [
        "SLOT_AGED_CEDAR",
        "SLOT_WEATHERED_PLASTER",
        "SLOT_WROUGHT_IRON",
        "SLOT_CHALKBOARD_MENU",
    ]
    created: list[Any] = []

    # 1. Upright A-frame sidewalk chalkboard menu board (`(1.16, -0.98)`), completely inside frame:
    # front (-Y) panel tilts backward (`rot_x = -12`), rear (+Y) forward (`rot_x = +12`)
    bm_menu = bmesh.new()
    ax, ay = 1.16, -0.98
    ang = 38.0
    ca, sa = math.cos(math.radians(ang)), math.sin(math.radians(ang))
    off_f = (-0.08 * sa, 0.08 * ca)  # local -Y rotated
    off_b = (0.08 * sa, -0.08 * ca)  # local +Y rotated
    gp.add_box(
        bm_menu,
        (ax - off_f[0], ay - off_f[1], 0.35),
        (0.42, 0.032, 0.72),
        rot_deg=(-12.0, 0.0, ang),
        bevel=0.004,
        mat_idx=0,
    )
    gp.add_box(
        bm_menu,
        (ax - off_b[0], ay - off_b[1], 0.35),
        (0.42, 0.032, 0.72),
        rot_deg=(12.0, 0.0, ang),
        bevel=0.004,
        mat_idx=0,
    )
    board_center = (ax - off_f[0] * 1.15, ay - off_f[1] * 1.15, 0.40)
    gp.add_box(
        bm_menu,
        board_center,
        (0.34, 0.014, 0.48),
        rot_deg=(-12.0, 0.0, ang),
        bevel=0.002,
        mat_idx=3,
    )
    gp.add_box(bm_menu, (ax, ay, 0.69), (0.40, 0.036, 0.03), rot_deg=(0.0, 0.0, ang), mat_idx=2)
    menu_obj = gp.build_mesh_object(
        "StoryProp_MenuBoard",
        bm_menu,
        slots,
        uv_scale=1.0,
        smooth_shading=True,
        add_weighted_normals=True,
    )
    # Planar [0,1] UV projection on front chalkboard faces (`mat_idx == 3`) so menu text is upright
    from mathutils import Euler, Vector

    inv_rot = Euler((math.radians(-12.0), 0.0, math.radians(ang)), "XYZ").to_matrix().inverted()
    origin_v = Vector(board_center)
    uv_layer = menu_obj.data.uv_layers.active or (
        menu_obj.data.uv_layers[0] if len(menu_obj.data.uv_layers) > 0 else None
    )
    if uv_layer is not None:
        uv_layer.name = "UVMap"
        for poly in menu_obj.data.polygons:
            if poly.material_index == 3:
                for loop_idx in poly.loop_indices:
                    v_co = menu_obj.data.vertices[menu_obj.data.loops[loop_idx].vertex_index].co
                    local = inv_rot @ (v_co - origin_v)
                    u = max(0.0, min(1.0, (float(local.x) + 0.17) / 0.34))
                    v = max(0.0, min(1.0, (float(local.z) + 0.24) / 0.48))
                    uv_layer.data[loop_idx].uv = (u, v)
        menu_obj.data.update()
    created.append(menu_obj)

    # 2. Right kiosk-corner glazed ceramic umbrella stand + folded umbrella (`x = 1.24, y = 0.32`)
    bm_umb = bmesh.new()
    ux, uy = 1.24, 0.32
    gp.add_lathe(
        bm_umb,
        [
            (0.11, 0.0),
            (0.13, 0.18),
            (0.12, 0.38),
            (0.135, 0.44),
            (0.105, 0.44),
            (0.095, 0.05),
        ],
        segments=20,
        center=(ux, uy, 0.0),
        close_bottom=True,
        close_top=True,
        mat_idx=1,
    )
    gp.add_welded_tube(
        bm_umb,
        [(ux - 0.02, uy - 0.01, 0.06), (ux + 0.02, uy + 0.01, 0.45), (ux + 0.05, uy + 0.03, 0.84)],
        radii=[0.018, 0.038, 0.012],
        segments=12,
        cap_ends=True,
        mat_idx=0,
    )
    gp.add_welded_tube(
        bm_umb,
        [
            (ux + 0.05, uy + 0.03, 0.84),
            (ux + 0.06, uy + 0.03, 0.92),
            (ux + 0.09, uy + 0.03, 0.94),
            (ux + 0.11, uy + 0.03, 0.90),
        ],
        radii=0.009,
        segments=8,
        cap_ends=True,
        mat_idx=0,
    )
    created.append(
        gp.build_mesh_object(
            "StoryProp_UmbrellaStand",
            bm_umb,
            slots,
            uv_scale=1.0,
            smooth_shading=True,
            add_weighted_normals=True,
        )
    )

    # 3. Slatted wooden tea crate (`x = -1.62, y = -1.28`) supporting `ceramic_tea_jar_hero`
    bm_crate = bmesh.new()
    kx, ky = -1.62, -1.28
    gp.add_box_bottom(
        bm_crate, kx, ky, 0.0, 0.44, 0.34, 0.24, bevel=0.005, rot_deg=(0.0, 0.0, 14.0), mat_idx=0
    )
    gp.add_box_bottom(
        bm_crate, kx, ky, 0.03, 0.45, 0.35, 0.025, rot_deg=(0.0, 0.0, 14.0), mat_idx=2
    )
    gp.add_box_bottom(
        bm_crate, kx, ky, 0.19, 0.45, 0.35, 0.025, rot_deg=(0.0, 0.0, 14.0), mat_idx=2
    )
    created.append(
        gp.build_mesh_object(
            "StoryProp_TeaCrate",
            bm_crate,
            slots,
            uv_scale=1.0,
            smooth_shading=True,
            add_weighted_normals=True,
        )
    )
    return created


def main() -> None:
    """Build standalone asset, run Gate 3 QA, and export `asset.blend`."""
    from blender_lib import asset_qa
    from blender_lib.geo_primitives import begin_clean_asset_scene, save_asset_blend

    begin_clean_asset_scene()
    objs = build_asset()
    qa = asset_qa.audit_standalone_asset(
        objs,
        min_poly_count=100,
    )
    if not qa["passed"]:
        raise RuntimeError(f"tea_story_props_v4 failed Gate 3 QA: {qa['errors']}")
    save_asset_blend(Path(__file__).resolve().parent / "asset.blend")


if __name__ == "__main__":
    main()
