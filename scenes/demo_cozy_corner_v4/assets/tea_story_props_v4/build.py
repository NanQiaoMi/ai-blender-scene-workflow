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

    slots = ["SLOT_AGED_CEDAR", "SLOT_WEATHERED_PLASTER", "SLOT_WROUGHT_IRON"]
    created: list[Any] = []

    # 1. Upright A-frame sidewalk chalkboard menu board (`(1.85, -1.15)`):
    # front (-Y) panel tilts backward (`rot_x = -12`), rear (+Y) forward (`rot_x = +12`)
    bm_menu = bmesh.new()
    ax, ay = 1.85, -1.15
    ang = -28.0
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
    gp.add_box(
        bm_menu,
        (ax - off_f[0] * 1.15, ay - off_f[1] * 1.15, 0.40),
        (0.34, 0.014, 0.48),
        rot_deg=(-12.0, 0.0, ang),
        bevel=0.002,
        mat_idx=2,
    )
    gp.add_box(bm_menu, (ax, ay, 0.69), (0.40, 0.036, 0.03), rot_deg=(0.0, 0.0, ang), mat_idx=2)
    created.append(
        gp.build_mesh_object(
            "StoryProp_MenuBoard",
            bm_menu,
            slots,
            uv_scale=1.0,
            smooth_shading=True,
            add_weighted_normals=True,
        )
    )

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

    # 3. Slatted wooden tea crate + ceramic planter jug (`x = -1.65, y = -1.28`) clear of doorway
    bm_crate = bmesh.new()
    kx, ky = -1.65, -1.28
    gp.add_box_bottom(
        bm_crate, kx, ky, 0.0, 0.42, 0.30, 0.24, bevel=0.005, rot_deg=(0.0, 0.0, 14.0), mat_idx=0
    )
    gp.add_box_bottom(
        bm_crate, kx, ky, 0.03, 0.43, 0.31, 0.025, rot_deg=(0.0, 0.0, 14.0), mat_idx=2
    )
    gp.add_box_bottom(
        bm_crate, kx, ky, 0.19, 0.43, 0.31, 0.025, rot_deg=(0.0, 0.0, 14.0), mat_idx=2
    )
    gp.add_lathe(
        bm_crate,
        [(0.05, 0.24), (0.075, 0.31), (0.068, 0.38), (0.045, 0.40)],
        segments=16,
        center=(kx + 0.06, ky - 0.02, 0.0),
        close_bottom=True,
        close_top=True,
        mat_idx=1,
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
    import bpy

    from blender_lib import asset_qa
    from blender_lib.geo_primitives import save_asset_blend

    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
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
