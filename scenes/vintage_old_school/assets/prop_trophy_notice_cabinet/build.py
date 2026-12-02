"""Standalone asset builder: prop_trophy_notice_cabinet (0.28 x 1.60 x 1.35 m).

Detailed corridor glass-front honor showcase cabinet with interior wooden shelves,
sculpted golden trophy chalices (`add_lathe`), crimson honor pennants (锦旗),
framed merit certificates, and brass pulls.
"""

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
    add_lathe,
    add_sphere,
    build_mesh_object,
    run_build_and_save,
)

ASSET_ID = "prop_trophy_notice_cabinet"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()
    wx, dy, hz = 0.28, 1.60, 1.35

    # 1. Wooden cabinet carcass + molded crown top & bottom rail (SLOT_WOOD_DESK = 0)
    add_box_bottom(bm, -wx * 0.42, 0.0, 0.04, 0.035, dy - 0.04, hz - 0.08, mat_idx=0)
    add_box_bottom(bm, 0.0, 0.0, 0.0, wx, dy, 0.055, bevel=0.004, mat_idx=0)
    add_box_bottom(bm, 0.0, 0.0, hz - 0.07, wx + 0.04, dy + 0.06, 0.07, bevel=0.005, mat_idx=0)
    for sy in (-1.0, 1.0):
        add_box_bottom(
            bm, 0.0, sy * (dy * 0.5 - 0.025), 0.05, wx, 0.05, hz - 0.12, bevel=0.004, mat_idx=0
        )

    # Two horizontal display shelves inside the cabinet
    for sz in (0.46, 0.88):
        add_box_bottom(bm, 0.0, 0.0, sz, wx - 0.05, dy - 0.08, 0.022, bevel=0.002, mat_idx=0)

    # 2. Three sculpted golden trophy cups on middle shelf (mat_idx=2 -> brass gold)
    for ty in (-0.42, 0.0, 0.44):
        scale = 1.15 if ty == 0.0 else 0.92
        add_box_bottom(bm, 0.0, ty, 0.482, 0.095 * scale, 0.095 * scale, 0.055 * scale, mat_idx=0)
        add_lathe(
            bm,
            [
                (0.038 * scale, 0.0),
                (0.036 * scale, 0.018 * scale),
                (0.012 * scale, 0.065 * scale),
                (0.012 * scale, 0.105 * scale),
                (0.052 * scale, 0.155 * scale),
                (0.068 * scale, 0.245 * scale),
                (0.058 * scale, 0.245 * scale),
                (0.044 * scale, 0.165 * scale),
                (0.0, 0.145 * scale),
            ],
            segments=16,
            center=(0.0, ty, 0.482 + 0.055 * scale),
            close_top=False,
            mat_idx=2,
        )

    # 3. Two hanging crimson honor pennants (锦旗, mat_idx=3) & merit certificates (mat_idx=4)
    for py in (-0.45, 0.45):
        add_box_bottom(bm, -wx * 0.22, py, 1.20, 0.018, 0.34, 0.020, mat_idx=2)
        add_box_bottom(bm, -wx * 0.22, py, 0.93, 0.010, 0.28, 0.27, mat_idx=3)
    for cy, cz, cw, ch in (
        (0.0, 0.94, 0.36, 0.26),
        (-0.24, 0.14, 0.30, 0.24),
        (0.28, 0.14, 0.32, 0.24),
    ):
        add_box_bottom(bm, -wx * 0.28, cy, cz, 0.012, cw + 0.04, ch + 0.04, mat_idx=0)
        add_box_bottom(bm, -wx * 0.25, cy, cz + 0.02, 0.008, cw, ch, mat_idx=4)

    # 4. Twin glazed front door frames, center stile, glass pane (idx 1) & brass knobs
    add_box_bottom(bm, wx * 0.5 - 0.02, 0.0, 0.06, 0.035, 0.05, hz - 0.13, bevel=0.003, mat_idx=0)
    add_box_bottom(bm, wx * 0.5 - 0.02, 0.0, 0.08, 0.008, dy - 0.12, hz - 0.18, mat_idx=1)
    for ky in (-0.06, 0.06):
        add_sphere(bm, (wx * 0.5 + 0.015, ky, 0.66), 0.016, u_segments=8, v_segments=6, mat_idx=2)

    return build_mesh_object(
        ASSET_ID,
        bm,
        [
            "SLOT_WOOD_DESK",
            "SLOT_GLASS_CLEAR",
            "SLOT_METAL_IRON",
            "SLOT_FABRIC_CURTAIN",
            "SLOT_WALL_PLASTER",
        ],
        uv_scale=1.2,
        smooth_angle_deg=45.0,
    )


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
