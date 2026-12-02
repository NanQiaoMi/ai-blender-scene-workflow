"""Standalone asset builder: site_perimeter_brick_wall (36.00 x 0.36 x 2.35 m)."""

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
    build_mesh_object,
    run_build_and_save,
)

ASSET_ID = "site_perimeter_brick_wall"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()
    wx, dy, hz = 36.00, 0.36, 2.35
    gate_gap_x0, gate_gap_x1 = -4.2, 1.8  # clean 6.0 m opening flanking main iron gate piers

    # Left and right red-brick dwarf walls + iron spear-top fence rails (1980s school perimeter)
    segments = [(-wx * 0.5, gate_gap_x0), (gate_gap_x1, wx * 0.5)]
    for x0, x1 in segments:
        seg_w = x1 - x0
        cx = 0.5 * (x0 + x1)
        # Concrete foundation plinth (0.00..0.22) + lower brick wall (0.22..1.02) + concrete coping
        add_box_bottom(bm, cx, 0.0, 0.0, seg_w + 0.04, dy + 0.05, 0.22, bevel=0.008, mat_idx=2)
        add_box_bottom(bm, cx, 0.0, 0.22, seg_w, dy, 0.80, mat_idx=0)
        add_box_bottom(bm, cx, 0.0, 1.02, seg_w + 0.04, dy + 0.07, 0.08, bevel=0.008, mat_idx=2)

        # Brick piers every ~3.2 m topped with stepped precast concrete capitals (mat_idx=2)
        num_bays = max(1, int(round(seg_w / 3.2)))
        bay_w = seg_w / num_bays
        for i in range(num_bays + 1):
            px = x0 + i * bay_w
            add_box_bottom(bm, px, 0.0, 0.0, 0.48, 0.48, 0.22, bevel=0.008, mat_idx=2)
            add_box_bottom(bm, px, 0.0, 0.22, 0.46, 0.46, hz - 0.32, bevel=0.008, mat_idx=0)
            add_box_bottom(bm, px, 0.0, hz - 0.10, 0.54, 0.54, 0.08, bevel=0.010, mat_idx=2)
            add_box_bottom(bm, px, 0.0, hz - 0.02, 0.42, 0.42, 0.05, bevel=0.008, mat_idx=2)

        # Twin upper iron rails + ornamental top band & picket spearheads (SLOT_METAL_IRON = 1)
        add_box_bottom(bm, cx, 0.0, 1.18, seg_w, 0.036, 0.036, mat_idx=1)
        add_box_bottom(bm, cx, 0.0, hz - 0.36, seg_w, 0.032, 0.032, mat_idx=1)
        add_box_bottom(bm, cx, 0.0, hz - 0.24, seg_w, 0.036, 0.036, mat_idx=1)
        num_pickets = int(seg_w / 0.18)
        for i in range(num_pickets):
            px = x0 + (i + 0.5) * (seg_w / num_pickets)
            add_box_bottom(bm, px, 0.0, 1.10, 0.018, 0.018, hz - 1.18, mat_idx=1)
            add_box_bottom(bm, px, 0.0, hz - 0.08, 0.030, 0.016, 0.08, bevel=0.005, mat_idx=1)
            if i < num_pickets - 1 and i % 2 == 0:
                add_box_bottom(
                    bm,
                    px + 0.5 * (seg_w / num_pickets),
                    0.0,
                    hz - 0.36,
                    0.024,
                    0.014,
                    0.12,
                    mat_idx=1,
                )

    return build_mesh_object(
        ASSET_ID, bm, ["SLOT_BRICK_RED", "SLOT_METAL_IRON", "SLOT_CONCRETE_AGED"], uv_scale=0.5
    )


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
