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
    add_box,
    add_box_bottom,
    add_cylinder,
    add_pivot_empty,
    build_mesh_object,
    run_build_and_save,
)

ASSET_ID = "yard_playground_swing"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def _add_chain_link(
    bm: bmesh.types.BMesh, cx: float, cy: float, cz: float, twist_z_deg: float, mat_idx: int = 0
) -> None:
    """Build one interlocking steel chain link at (cx, cy, cz)."""
    add_box(
        bm,
        (cx, cy, cz),
        (0.022, 0.009, 0.064),
        rot_deg=(0.0, 0.0, twist_z_deg),
        bevel=0.002,
        mat_idx=mat_idx,
    )


def _build_swing_seat(name: str) -> bpy.types.Object:
    """Build one hanging swing seat + twin linked iron chains with origin at top crossbar pivot."""
    bm = bmesh.new()
    # Twin articulated linked steel chains (36 links per chain from z = -0.02 down to z = -2.02)
    for sx in (-0.21, 0.21):
        add_cylinder(bm, (sx, 0.0, -0.015), 0.016, 0.016, 0.036, segments=10, mat_idx=0)
        for li in range(36):
            lz = -0.045 - li * 0.055
            _add_chain_link(bm, sx, 0.0, lz, 90.0 if (li % 2) else 0.0, mat_idx=0)
        # Triangular steel seat-hanger bracket & side pin
        add_box_bottom(bm, sx, 0.0, -2.065, 0.014, 0.16, 0.068, bevel=0.003, mat_idx=0)

    # Two-slat beveled timber swing seat + iron under-straps (SLOT_WOOD_DESK = index 1)
    for sy in (-0.046, 0.046):
        add_box_bottom(bm, 0.0, sy, -2.065, 0.49, 0.078, 0.030, bevel=0.004, mat_idx=1)
    for bx in (-0.19, 0.19):
        add_box_bottom(bm, bx, 0.0, -2.075, 0.028, 0.175, 0.010, mat_idx=0)

    return build_mesh_object(
        name, bm, ["SLOT_METAL_IRON", "SLOT_WOOD_DESK"], uv_scale=1.5, smooth_angle_deg=35.0
    )


def build() -> bpy.types.Object:
    bm = bmesh.new()
    # Slots:
    # 0 = Painted tubular steel A-frame, gusset brackets & clevis collars (SLOT_METAL_IRON)
    # 1 = Timber seats (SLOT_WOOD_DESK)
    # 2 = Precast concrete leg footing piers (SLOT_CONCRETE_AGED)

    for sx in (-1.38, 1.38):
        add_cylinder(
            bm,
            (sx, -0.44, 1.32),
            0.036,
            0.036,
            2.75,
            segments=12,
            rot_deg=(18.5, 0.0, 0.0),
            mat_idx=0,
        )
        add_cylinder(
            bm,
            (sx, 0.44, 1.32),
            0.036,
            0.036,
            2.75,
            segments=12,
            rot_deg=(-18.5, 0.0, 0.0),
            mat_idx=0,
        )
        add_cylinder(
            bm,
            (sx, 0.0, 1.45),
            0.024,
            0.024,
            0.88,
            segments=10,
            rot_deg=(90.0, 0.0, 0.0),
            mat_idx=0,
        )
        # Concrete cylindrical anchor piers around all 4 ground feet (legs land near +/-0.88 m)
        for fy in (-0.88, 0.88):
            add_cylinder(bm, (sx, fy, 0.055), 0.11, 0.095, 0.11, segments=12, mat_idx=2)
        # Welded steel apex gusset collar bracket
        add_box(bm, (sx, 0.0, 2.52), (0.09, 0.24, 0.14), bevel=0.005, mat_idx=0)

    # Top crossbar + end caps + 4 hanging clamp clevis collars for the two swing seats
    add_cylinder(
        bm, (0.0, 0.0, 2.58), 0.042, 0.042, 2.94, segments=14, rot_deg=(0.0, 90.0, 0.0), mat_idx=0
    )
    for sx_end in (-1.47, 1.47):
        add_cylinder(
            bm,
            (sx_end, 0.0, 2.58),
            0.050,
            0.050,
            0.022,
            segments=14,
            rot_deg=(0.0, 90.0, 0.0),
            mat_idx=0,
        )
    for px in (-0.65, 0.65):
        for dx in (-0.21, 0.21):
            add_cylinder(
                bm,
                (px + dx, 0.0, 2.58),
                0.052,
                0.052,
                0.036,
                segments=14,
                rot_deg=(0.0, 90.0, 0.0),
                mat_idx=0,
            )

    root_obj = build_mesh_object(
        ASSET_ID,
        bm,
        ["SLOT_METAL_IRON", "SLOT_WOOD_DESK", "SLOT_CONCRETE_AGED"],
        uv_scale=1.2,
        smooth_angle_deg=35.0,
    )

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
