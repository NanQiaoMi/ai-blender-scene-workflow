"""Standalone asset builder: prop_wall_speaker_pa (0.28 x 0.16 x 0.34 m)."""

from __future__ import annotations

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
    build_mesh_object,
    run_build_and_save,
)

ASSET_ID = "prop_wall_speaker_pa"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()
    wx, dy, hz = 0.28, 0.16, 0.34

    # Slots:
    # 0 = Varnished wooden enclosure & louver slats (SLOT_WOOD_DESK)
    # 1 = Woven acoustic cloth speaker baffle (remapped to acoustic_cloth_mat)
    # 2 = Brass front emblem & side volume knob (remapped to brass_gold_mat)
    # 3 = Wall mounting brackets & twin-lead audio cable (SLOT_METAL_IRON)

    # 1. Tilted wooden broadcast speaker cabinet
    tilt_x = 10.0
    add_box_bottom(
        bm, 0.0, 0.0, 0.0, wx, dy, hz, rot_deg=(tilt_x, 0.0, 0.0), bevel=0.006, mat_idx=0
    )

    # Outer front wooden picture frame border around recessed acoustic baffle (facing -Y)
    front_y = -dy * 0.5 - 0.008
    add_box_bottom(
        bm, 0.0, front_y, 0.025, wx - 0.04, 0.008, hz - 0.055, rot_deg=(tilt_x, 0.0, 0.0), mat_idx=1
    )
    for sx in (-wx * 0.5 + 0.018, wx * 0.5 - 0.018):
        add_box_bottom(
            bm,
            sx,
            front_y - 0.005,
            0.012,
            0.026,
            0.018,
            hz - 0.028,
            rot_deg=(tilt_x, 0.0, 0.0),
            bevel=0.002,
            mat_idx=0,
        )
    for zb in (0.012, hz - 0.036):
        add_box_bottom(
            bm,
            0.0,
            front_y - 0.005,
            zb,
            wx - 0.012,
            0.018,
            0.026,
            rot_deg=(tilt_x, 0.0, 0.0),
            bevel=0.002,
            mat_idx=0,
        )

    # 9 horizontal thin beveled wooden louver slats across front grille
    for i in range(9):
        sz = 0.050 + i * 0.029
        sy = front_y - 0.004 + (sz - hz * 0.5) * 0.176
        add_box_bottom(
            bm,
            0.0,
            sy,
            sz,
            wx - 0.052,
            0.010,
            0.011,
            rot_deg=(tilt_x, 0.0, 0.0),
            bevel=0.0015,
            mat_idx=0,
        )

    # Brass diamond emblem, rotary volume dial, rear iron L-brackets & broadcast wire
    add_box(
        bm,
        (0.0, front_y - 0.010, 0.17),
        (0.026, 0.006, 0.026),
        rot_deg=(tilt_x, 45.0, 0.0),
        mat_idx=2,
    )
    add_cylinder(
        bm,
        (wx * 0.5 + 0.008, 0.0, 0.11),
        0.014,
        0.012,
        0.014,
        segments=12,
        rot_deg=(0.0, 90.0, 0.0),
        mat_idx=2,
    )
    for sx in (-0.09, 0.09):
        add_box_bottom(bm, sx, dy * 0.5 + 0.008, 0.14, 0.024, 0.016, 0.085, mat_idx=3)
    add_cylinder(bm, (0.04, dy * 0.5 + 0.010, hz + 0.24), 0.004, 0.004, 0.52, segments=6, mat_idx=3)

    return build_mesh_object(
        ASSET_ID,
        bm,
        ["SLOT_WOOD_DESK", "SLOT_FABRIC_CURTAIN", "SLOT_CONCRETE_AGED", "SLOT_METAL_IRON"],
        uv_scale=2.5,
        smooth_angle_deg=35.0,
    )


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
