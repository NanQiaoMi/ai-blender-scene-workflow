"""Standalone asset builder: site_main_iron_gate (5.40 x 0.65 x 2.95 m)."""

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
    add_pivot_empty,
    add_sphere,
    build_mesh_object,
    run_build_and_save,
)

ASSET_ID = "site_main_iron_gate"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def _build_gate_leaf(name: str, sign: float) -> bpy.types.Object:
    """Build one hinged wrought-iron gate leaf with origin at its hinge pivot."""
    bm = bmesh.new()
    leaf_w = 2.15
    leaf_h = 2.25
    # Local X extends from 0 (hinge) toward center (-sign * leaf_w)
    dir_x = -sign
    cx = dir_x * leaf_w * 0.5

    # Perimeter steel frame & mid rail (SLOT_METAL_IRON = index 0)
    add_box_bottom(bm, 0.0, 0.0, -1.15, 0.055, 0.055, leaf_h, bevel=0.004, mat_idx=0)
    add_box_bottom(bm, dir_x * leaf_w, 0.0, -1.15, 0.055, 0.055, leaf_h, bevel=0.004, mat_idx=0)
    for rz in (-1.05, -0.30, 0.85, 1.05):
        add_box_bottom(bm, cx, 0.0, rz, leaf_w, 0.042, 0.042, mat_idx=0)

    # Lower kick-plate sheet & vertical spear-tip iron pickets
    add_box_bottom(bm, cx, 0.0, -1.05, leaf_w - 0.06, 0.016, 0.72, mat_idx=0)
    num_pickets = 14
    for i in range(1, num_pickets):
        px = dir_x * (i / num_pickets) * leaf_w
        add_box_bottom(bm, px, 0.0, -0.30, 0.020, 0.020, 1.48, mat_idx=0)
        # Decorative spear finial
        add_box_bottom(bm, px, 0.0, 1.18, 0.032, 0.016, 0.09, bevel=0.006, mat_idx=0)

    return build_mesh_object(name, bm, ["SLOT_METAL_IRON"], uv_scale=1.5)


def build() -> bpy.types.Object:
    bm = bmesh.new()
    # Twin tall red-brick gate piers flanking the 5.40 m entrance (SLOT_BRICK_RED = index 1)
    for sx in (-2.42, 2.42):
        add_box_bottom(bm, sx, 0.0, 0.0, 0.72, 0.72, 0.45, bevel=0.010, mat_idx=1)
        add_box_bottom(bm, sx, 0.0, 0.45, 0.62, 0.62, 2.25, bevel=0.008, mat_idx=1)
        add_box_bottom(bm, sx, 0.0, 2.70, 0.74, 0.74, 0.14, bevel=0.010, mat_idx=1)
        add_sphere(bm, (sx, 0.0, 2.90), 0.12, u_segments=16, v_segments=12, mat_idx=0)

    root_obj = build_mesh_object(ASSET_ID, bm, ["SLOT_METAL_IRON", "SLOT_BRICK_RED"], uv_scale=0.6)

    # Left & right animated gate pivots + slightly ajar wrought-iron gate leaves
    piv_l = add_pivot_empty("PIVOT_GATE_LEAF_L", (-2.12, 0.0, 1.15), parent=root_obj)
    leaf_l = _build_gate_leaf(f"{ASSET_ID}_LeafL", -1.0)
    leaf_l.parent = piv_l
    piv_l.rotation_euler = (0.0, 0.0, 0.42)  # welcoming slightly open angle

    piv_r = add_pivot_empty("PIVOT_GATE_LEAF_R", (2.12, 0.0, 1.15), parent=root_obj)
    leaf_r = _build_gate_leaf(f"{ASSET_ID}_LeafR", 1.0)
    leaf_r.parent = piv_r
    piv_r.rotation_euler = (0.0, 0.0, -0.35)

    return root_obj


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
