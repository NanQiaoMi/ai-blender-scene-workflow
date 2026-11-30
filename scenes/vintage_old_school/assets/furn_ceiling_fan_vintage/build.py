"""Standalone asset builder: furn_ceiling_fan_vintage (1.36 x 1.36 x 0.58 m)."""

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
    add_cylinder,
    add_lathe,
    add_pivot_empty,
    build_mesh_object,
    run_build_and_save,
)

ASSET_ID = "furn_ceiling_fan_vintage"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    # 1. Static ceiling canopy + downrod (bottom of fan motor at z=0, ceiling mount at z=0.58)
    bm_mount = bmesh.new()
    # Upper ceiling canopy bell (z = 0.48 .. 0.58)
    add_lathe(
        bm_mount,
        [(0.022, 0.48), (0.042, 0.52), (0.068, 0.56), (0.072, 0.58)],
        segments=20,
        close_top=True,
        mat_idx=0,
    )
    # Vertical steel downrod (z = 0.16 .. 0.52)
    add_cylinder(bm_mount, (0.0, 0.0, 0.34), 0.012, 0.012, 0.36, segments=14, mat_idx=0)
    # Lower canopy collar just above motor
    add_lathe(
        bm_mount,
        [(0.050, 0.16), (0.036, 0.21), (0.018, 0.24)],
        segments=20,
        mat_idx=0,
    )
    mount_obj = build_mesh_object(ASSET_ID, bm_mount, ["SLOT_METAL_IRON"], uv_scale=2.0)

    # 2. Animated rotor pivot + motor housing + 3 swept vintage metal blades
    pivot = add_pivot_empty(
        "PIVOT_FAN_BLADES", (0.0, 0.0, 0.11), parent=mount_obj, axis_display_size=0.14
    )

    bm_rotor = bmesh.new()
    # Ribbed circular motor housing centered at pivot local origin (0, 0, 0)
    add_lathe(
        bm_rotor,
        [
            (0.035, -0.065),
            (0.095, -0.052),
            (0.118, -0.022),
            (0.122, 0.0),
            (0.118, 0.022),
            (0.092, 0.048),
            (0.032, 0.056),
        ],
        segments=28,
        close_bottom=True,
        close_top=True,
        mat_idx=0,
    )

    # 3 pitched metal blades with mounting brackets (total span = 1.36 m -> radius 0.68 m)
    for i in range(3):
        ang_deg = i * 120.0
        ang_rad = math.radians(ang_deg)
        ca, sa = math.cos(ang_rad), math.sin(ang_rad)
        # Blade mounting arm
        add_box(
            bm_rotor,
            (ca * 0.165, sa * 0.165, -0.010),
            (0.11, 0.055, 0.012),
            rot_deg=(6.0, 0.0, ang_deg),
            bevel=0.002,
            mat_idx=0,
        )
        # Main blade paddle (0.19 .. 0.68 m)
        add_box(
            bm_rotor,
            (ca * 0.435, sa * 0.435, -0.012),
            (0.49, 0.135, 0.007),
            rot_deg=(8.5, 0.0, ang_deg),
            bevel=0.002,
            mat_idx=0,
        )

    rotor_obj = build_mesh_object(f"{ASSET_ID}_Rotor", bm_rotor, ["SLOT_METAL_IRON"], uv_scale=2.0)
    rotor_obj.parent = pivot
    return mount_obj


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
