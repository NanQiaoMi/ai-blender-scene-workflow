"""Standalone asset builder: ext_school_nameplate_sign (0.06 x 0.36 x 1.45 m)."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import bmesh  # noqa: E402
import bpy  # noqa: E402

from scenes.vintage_old_school.assets._geo_utils import (  # noqa: E402
    add_box_bottom,
    add_cylinder,
    build_mesh_object,
    run_build_and_save,
)

ASSET_ID = "ext_school_nameplate_sign"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()
    wx, dy, hz = 0.06, 0.36, 1.45

    # Slots on frame:
    # 0 = Molded dark hardwood outer backing plaque (SLOT_WOOD_DESK)
    # 1 = Corner brass mounting dome studs & top hanger ring (remapped to brass_gold_mat)

    # 1. Beveled wooden backing board + molded outer frame rails + 4 brass corner studs
    add_box_bottom(bm, 0.0, 0.0, 0.0, wx, dy, hz, bevel=0.008, mat_idx=0)
    for sy_r in (-dy * 0.5 + 0.014, dy * 0.5 - 0.014):
        add_box_bottom(
            bm, -wx * 0.5 - 0.005, sy_r, 0.015, 0.012, 0.024, hz - 0.030, bevel=0.003, mat_idx=0
        )
    for sz_r in (0.015, hz - 0.039):
        add_box_bottom(
            bm, -wx * 0.5 - 0.005, 0.0, sz_r, 0.012, dy - 0.012, 0.024, bevel=0.003, mat_idx=0
        )
    for sy_s in (-dy * 0.5 + 0.022, dy * 0.5 - 0.022):
        for sz_s in (0.028, hz - 0.028):
            add_cylinder(
                bm,
                (-wx * 0.5 - 0.012, sy_s, sz_s),
                0.008,
                0.006,
                0.008,
                segments=10,
                rot_deg=(0.0, 90.0, 0.0),
                mat_idx=1,
            )

    root_obj = build_mesh_object(
        ASSET_ID, bm, ["SLOT_WOOD_DESK", "SLOT_METAL_IRON"], uv_scale=1.5, smooth_angle_deg=35.0
    )

    # 2. Dedicated child decal face panel facing -X (bound in Lookdev to school_plaque_decal.png)
    face_bm = bmesh.new()
    add_box_bottom(face_bm, -wx * 0.5 - 0.004, 0.0, 0.042, 0.005, dy - 0.056, hz - 0.084, mat_idx=0)
    face_obj = build_mesh_object(f"{ASSET_ID}_Face", face_bm, ["SLOT_WALL_PLASTER"], uv_scale=1.0)
    face_obj.parent = root_obj
    return root_obj


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
