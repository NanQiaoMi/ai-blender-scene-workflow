"""Standalone asset builder: furn_chalkboard_framed (3.80 x 0.14 x 1.28 m)."""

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

ASSET_ID = "furn_chalkboard_framed"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()
    wx, _dy, hz = 3.80, 0.14, 1.28
    frame_w = 0.065
    frame_d = 0.065

    # Recessed slate chalkboard surface (SLOT_CHALKBOARD = index 1)
    add_box_bottom(
        bm,
        0.0,
        0.025,
        frame_w,
        wx - 2 * frame_w + 0.01,
        0.022,
        hz - 2 * frame_w + 0.01,
        mat_idx=1,
    )

    # Outer beveled wooden perimeter frame (SLOT_WOOD_DESK = index 0)
    add_box_bottom(bm, 0.0, 0.015, 0.0, wx, frame_d, frame_w, bevel=0.004, mat_idx=0)
    add_box_bottom(bm, 0.0, 0.015, hz - frame_w, wx, frame_d, frame_w, bevel=0.004, mat_idx=0)
    for sx in (-1.0, 1.0):
        add_box_bottom(
            bm,
            sx * (wx * 0.5 - frame_w * 0.5),
            0.015,
            frame_w,
            frame_w,
            frame_d,
            hz - 2 * frame_w,
            bevel=0.004,
            mat_idx=0,
        )

    # 4 beveled brass L-brackets reinforcing outer frame corners + 2 top mounting cleats (mat_idx=2)
    for sx in (-1.0, 1.0):
        for cz, dz_sign in ((0.0, 1.0), (hz, -1.0)):
            add_box_bottom(
                bm,
                sx * (wx * 0.5 - 0.070),
                0.015,
                cz if dz_sign > 0 else hz - 0.022,
                0.145,
                frame_d + 0.008,
                0.022,
                bevel=0.002,
                mat_idx=2,
            )
            add_box_bottom(
                bm,
                sx * (wx * 0.5 - 0.009),
                0.015,
                0.0 if dz_sign > 0 else hz - 0.145,
                0.022,
                frame_d + 0.008,
                0.145,
                bevel=0.002,
                mat_idx=2,
            )
    for hx in (-1.20, 1.20):
        add_box_bottom(bm, hx, 0.032, hz, 0.045, 0.025, 0.065, bevel=0.003, mat_idx=2)

    # Protruding full-width wooden chalk tray along bottom front (-Y)
    add_box_bottom(bm, 0.0, -0.032, 0.0, wx - 0.04, 0.095, 0.022, bevel=0.003, mat_idx=0)
    add_box_bottom(bm, 0.0, -0.072, 0.020, wx - 0.04, 0.016, 0.028, bevel=0.002, mat_idx=0)

    # Classic wooden-backed felt chalkboard eraser (`黑板擦`) at x = -0.78 on tray
    add_box_bottom(bm, -0.78, -0.042, 0.022, 0.140, 0.044, 0.018, bevel=0.002, mat_idx=6)
    add_box_bottom(bm, -0.78, -0.042, 0.040, 0.145, 0.048, 0.016, bevel=0.003, mat_idx=0)
    add_box_bottom(bm, -0.78, -0.042, 0.056, 0.095, 0.024, 0.014, bevel=0.004, mat_idx=0)

    # 7 cylindrical chalk sticks along tray (white=3, yellow=4, red=5)
    chalk_specs = (
        (-0.52, -0.040, 0.072, 12.0, 3),
        (-0.45, -0.046, 0.064, -8.0, 4),
        (-0.36, -0.038, 0.076, 5.0, 3),
        (0.35, -0.044, 0.068, -14.0, 3),
        (0.44, -0.039, 0.062, 18.0, 5),
        (0.88, -0.045, 0.078, -6.0, 4),
        (0.96, -0.040, 0.060, 9.0, 3),
    )
    for cx, cy, clen, yaw, cmat in chalk_specs:
        add_cylinder(
            bm,
            (cx, cy, 0.0275),
            0.0055,
            0.0055,
            clen,
            segments=10,
            rot_deg=(0.0, 90.0, yaw),
            mat_idx=cmat,
        )

    # Tapered teacher's wooden pointer rod (`教鞭`) resting gently on right tray end
    add_cylinder(
        bm,
        (1.28, -0.044, 0.030),
        0.0085,
        0.0038,
        0.78,
        segments=10,
        rot_deg=(0.0, 90.0, 2.5),
        mat_idx=0,
    )

    return build_mesh_object(
        ASSET_ID,
        bm,
        [
            "SLOT_WOOD_DESK",
            "SLOT_CHALKBOARD",
            "SLOT_METAL_IRON",
            "SLOT_WALL_PLASTER",
            "SLOT_WALL_PLASTER",
            "SLOT_BRICK_RED",
            "SLOT_CHALKBOARD",
        ],
        uv_scale=0.8,
    )


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
