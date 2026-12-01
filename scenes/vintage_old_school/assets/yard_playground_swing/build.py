"""Standalone asset builder: yard_playground_swing (2.90 x 1.80 x 2.65 m)."""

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
    add_pivot_empty,
    build_mesh_object,
    run_build_and_save,
)

ASSET_ID = "yard_playground_swing"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def _build_swing_seat(name: str) -> bpy.types.Object:
    """Build one hanging swing seat + twin iron chains with origin at top crossbar pivot."""
    bm = bmesh.new()
    # Twin vertical iron chains descending 2.02 m from pivot (z=0 down to z=-2.02)
    for sx in (-0.21, 0.21):
        add_cylinder(bm, (sx, 0.0, -1.01), 0.008, 0.008, 2.02, segments=8, mat_idx=0)
    # Wooden plank swing seat at z = -2.04 (SLOT_WOOD_DESK = index 1)
    add_box_bottom(bm, 0.0, 0.0, -2.06, 0.48, 0.18, 0.032, bevel=0.005, mat_idx=1)
    return build_mesh_object(name, bm, ["SLOT_METAL_IRON", "SLOT_WOOD_DESK"], uv_scale=1.5)


def build() -> bpy.types.Object:
    bm = bmesh.new()
    # Twin steel A-frame end supports + horizontal top crossbar (SLOT_METAL_IRON = index 0)
    for sx in (-1.38, 1.38):
        add_cylinder(
            bm,
            (sx, -0.44, 1.32),
            0.036,
            0.036,
            2.75,
            segments=10,
            rot_deg=(18.5, 0.0, 0.0),
            mat_idx=0,
        )
        add_cylinder(
            bm,
            (sx, 0.44, 1.32),
            0.036,
            0.036,
            2.75,
            segments=10,
            rot_deg=(-18.5, 0.0, 0.0),
            mat_idx=0,
        )
        add_cylinder(
            bm, (sx, 0.0, 1.45), 0.024, 0.024, 0.88, segments=8, rot_deg=(90.0, 0.0, 0.0), mat_idx=0
        )
    add_cylinder(
        bm, (0.0, 0.0, 2.58), 0.042, 0.042, 2.90, segments=12, rot_deg=(0.0, 90.0, 0.0), mat_idx=0
    )

    root_obj = build_mesh_object(ASSET_ID, bm, ["SLOT_METAL_IRON", "SLOT_WOOD_DESK"], uv_scale=1.2)

    for piv_name, px, tilt in (
        ("PIVOT_SWING_SEAT_L", -0.65, 0.08),
        ("PIVOT_SWING_SEAT_R", 0.65, -0.05),
    ):
        piv = add_pivot_empty(piv_name, (px, 0.0, 2.55), parent=root_obj)
        seat = _build_swing_seat(f"{ASSET_ID}_{piv_name}")
        seat.parent = piv
        piv.rotation_euler = (tilt, 0.0, 0.0)

    return root_obj


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
