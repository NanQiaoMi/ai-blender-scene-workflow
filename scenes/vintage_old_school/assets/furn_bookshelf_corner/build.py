"""Standalone asset builder: furn_bookshelf_corner (0.96 x 0.38 x 1.78 m)."""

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

ASSET_ID = "furn_bookshelf_corner"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()
    wx, dy, hz = 0.96, 0.38, 1.78
    side_t = 0.028

    # Side panels, back panel, toe-kick plinth & crown top
    for sx in (-1.0, 1.0):
        add_box_bottom(
            bm,
            sx * (wx * 0.5 - side_t * 0.5),
            0.0,
            0.0,
            side_t,
            dy - 0.02,
            hz - 0.03,
            bevel=0.003,
            mat_idx=0,
        )
    add_box_bottom(bm, 0.0, dy * 0.5 - 0.014, 0.06, wx - 0.02, 0.016, hz - 0.09, mat_idx=0)
    add_box_bottom(bm, 0.0, -dy * 0.5 + 0.04, 0.0, wx - 2 * side_t, 0.024, 0.08, mat_idx=0)
    add_box_bottom(bm, 0.0, 0.0, hz - 0.032, wx + 0.03, dy + 0.02, 0.032, bevel=0.004, mat_idx=0)

    # 5 interior horizontal shelves + rows of varied vintage books
    shelf_zs = (0.08, 0.42, 0.76, 1.10, 1.44)
    inner_w = wx - 2 * side_t
    for idx, sz in enumerate(shelf_zs):
        add_box_bottom(bm, 0.0, 0.0, sz, inner_w, dy - 0.04, 0.022, bevel=0.002, mat_idx=0)
        # Populate each shelf with varied-height books (with slight organic gaps/lean)
        cursor_x = -inner_w * 0.5 + 0.03
        for b_i in range(14):
            bw = 0.026 + ((b_i * 7 + idx * 3) % 4) * 0.007
            bh = 0.19 + ((b_i * 5 + idx * 2) % 5) * 0.022
            bd = 0.18 + ((b_i + idx) % 3) * 0.025
            if cursor_x + bw > inner_w * 0.5 - 0.04:
                break
            if (b_i + idx) % 7 == 6:
                cursor_x += 0.045  # natural gap
                continue
            lean = -7.0 if b_i == 11 else 0.0
            add_box_bottom(
                bm,
                cursor_x + bw * 0.5,
                0.02,
                sz + 0.022,
                bw - 0.003,
                bd,
                bh,
                rot_deg=(0.0, lean, 0.0),
                bevel=0.002,
                mat_idx=0,
            )
            cursor_x += bw + 0.004

    return build_mesh_object(ASSET_ID, bm, ["SLOT_WOOD_DESK"], uv_scale=1.1)


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
