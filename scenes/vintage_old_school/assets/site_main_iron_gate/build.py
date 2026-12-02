"""Standalone asset builder: site_main_iron_gate (5.40 x 0.65 x 4.05 m).

Upgraded 1980s Chinese school main entrance gate:
- Twin red-brick gate piers topped with octagonal glass-and-iron pillar lanterns;
- Twin hinged wrought-iron spear-picket gate leaves (`PIVOT_GATE_LEAF_L` / `_R`);
- Overhead wrought-iron arched lattice truss spanning both piers + dual back-to-back
  school plaques: `site_main_iron_gate_Sign` ("红 星 小 学 · 1978" street-facing) &
  `site_main_iron_gate_SignBack` ("好 好 学 习 · 天 天 向 上" courtyard-facing).
"""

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
    add_box_bottom,
    add_cylinder,
    add_pivot_empty,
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
    dir_x = -sign
    cx = dir_x * leaf_w * 0.5

    add_box_bottom(bm, 0.0, 0.0, -1.15, 0.055, 0.055, leaf_h, bevel=0.004, mat_idx=0)
    add_box_bottom(bm, dir_x * leaf_w, 0.0, -1.15, 0.055, 0.055, leaf_h, bevel=0.004, mat_idx=0)
    for rz in (-1.05, -0.30, 0.85, 1.05):
        add_box_bottom(bm, cx, 0.0, rz, leaf_w, 0.042, 0.042, mat_idx=0)

    add_box_bottom(bm, cx, 0.0, -1.05, leaf_w - 0.06, 0.016, 0.72, mat_idx=0)
    num_pickets = 14
    for i in range(1, num_pickets):
        px = dir_x * (i / num_pickets) * leaf_w
        add_box_bottom(bm, px, 0.0, -0.30, 0.020, 0.020, 1.48, mat_idx=0)
        add_box_bottom(bm, px, 0.0, 1.18, 0.032, 0.016, 0.09, bevel=0.006, mat_idx=0)

    return build_mesh_object(name, bm, ["SLOT_METAL_IRON"], uv_scale=1.5)


def build() -> bpy.types.Object:
    bm = bmesh.new()

    # 1. Twin red-brick gate piers + octagonal glass-and-iron pillar lanterns (BRICK=1, GLASS=2)
    for sx in (-2.42, 2.42):
        add_box_bottom(bm, sx, 0.0, 0.0, 0.72, 0.72, 0.45, bevel=0.010, mat_idx=1)
        add_box_bottom(bm, sx, 0.0, 0.45, 0.62, 0.62, 2.25, bevel=0.008, mat_idx=1)
        add_box_bottom(bm, sx, 0.0, 2.70, 0.74, 0.74, 0.14, bevel=0.010, mat_idx=1)
        add_box_bottom(bm, sx, 0.0, 2.84, 0.34, 0.34, 0.06, bevel=0.006, mat_idx=0)
        add_cylinder(bm, (sx, 0.0, 3.06), 0.125, 0.145, 0.32, segments=8, mat_idx=2)
        for lx in (-0.11, 0.11):
            for ly in (-0.11, 0.11):
                add_box_bottom(bm, sx + lx, ly, 2.90, 0.022, 0.022, 0.32, mat_idx=0)
        add_cylinder(bm, (sx, 0.0, 3.28), 0.22, 0.04, 0.14, segments=8, mat_idx=0)

    # 2. Overhead wrought-iron arched gate truss spanning x = -2.42 .. +2.42 (z = 2.95 .. 4.05)
    segs = 18
    span_x = 4.84
    for i in range(segs):
        t0, t1 = i / segs, (i + 1) / segs
        x0, x1 = -2.42 + t0 * span_x, -2.42 + t1 * span_x
        xm = 0.5 * (x0 + x1)
        add_box_bottom(bm, xm, 0.0, 2.95, span_x / segs + 0.02, 0.055, 0.055, mat_idx=0)
        z_top0 = 3.55 + 0.48 * math.sin(t0 * math.pi)
        z_top1 = 3.55 + 0.48 * math.sin(t1 * math.pi)
        zm = 0.5 * (z_top0 + z_top1)
        pitch = math.degrees(math.atan2(z_top1 - z_top0, x1 - x0))
        seg_len = math.hypot(x1 - x0, z_top1 - z_top0) + 0.02
        add_box(bm, (xm, 0.0, zm), (seg_len, 0.055, 0.055), rot_deg=(0.0, -pitch, 0.0), mat_idx=0)
        if i > 0:
            zt = 3.55 + 0.48 * math.sin(t0 * math.pi)
            add_box_bottom(bm, x0, 0.0, 2.95, 0.024, 0.024, zt - 2.95, mat_idx=0)

    # Decorative center spear finial + steel perimeter frame surrounding the dual sign plaques
    add_box_bottom(bm, 0.0, 0.0, 4.03, 0.05, 0.04, 0.24, bevel=0.008, mat_idx=0)
    add_box_bottom(bm, 0.0, 0.0, 3.63, 3.46, 0.095, 0.036, mat_idx=0)
    add_box_bottom(bm, 0.0, 0.0, 2.94, 3.46, 0.095, 0.036, mat_idx=0)
    for sx in (-1.71, 1.71):
        add_box_bottom(bm, sx, 0.0, 2.95, 0.04, 0.095, 0.70, mat_idx=0)

    root_obj = build_mesh_object(
        ASSET_ID, bm, ["SLOT_METAL_IRON", "SLOT_BRICK_RED", "SLOT_GLASS_CLEAR"], uv_scale=0.6
    )

    # Dual back-to-back school plaques: front (-Y) street sign & back (+Y) courtyard motto sign
    bm_sign = bmesh.new()
    add_box_bottom(bm_sign, 0.0, -0.022, 2.96, 3.38, 0.034, 0.67, bevel=0.004, mat_idx=0)
    sign_obj = build_mesh_object(f"{ASSET_ID}_Sign", bm_sign, ["SLOT_WOOD_DESK"], uv_scale=1.0)
    sign_obj.parent = root_obj

    bm_sign_back = bmesh.new()
    add_box_bottom(bm_sign_back, 0.0, 0.022, 2.96, 3.38, 0.034, 0.67, bevel=0.004, mat_idx=0)
    sign_back_obj = build_mesh_object(
        f"{ASSET_ID}_SignBack", bm_sign_back, ["SLOT_WOOD_DESK"], uv_scale=1.0
    )
    sign_back_obj.parent = root_obj

    # Left & right animated gate pivots + slightly ajar wrought-iron gate leaves
    piv_l = add_pivot_empty("PIVOT_GATE_LEAF_L", (-2.12, 0.0, 1.15), parent=root_obj)
    leaf_l = _build_gate_leaf(f"{ASSET_ID}_LeafL", -1.0)
    leaf_l.parent = piv_l
    piv_l.rotation_euler = (0.0, 0.0, 0.42)

    piv_r = add_pivot_empty("PIVOT_GATE_LEAF_R", (2.12, 0.0, 1.15), parent=root_obj)
    leaf_r = _build_gate_leaf(f"{ASSET_ID}_LeafR", 1.0)
    leaf_r.parent = piv_r
    piv_r.rotation_euler = (0.0, 0.0, -0.35)

    return root_obj


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
