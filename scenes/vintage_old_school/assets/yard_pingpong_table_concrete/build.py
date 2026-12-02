"""Standalone asset builder: yard_pingpong_table_concrete (1.52 x 2.74 x 0.76 m).

Classic 1980s Chinese school courtyard brick-and-concrete outdoor ping-pong table
with crisp raised white court border/center lines, clamped net top tape, two wooden
paddles resting on the slab, and a ping-pong ball.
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
    add_cylinder,
    add_sphere,
    build_mesh_object,
    run_build_and_save,
)

ASSET_ID = "yard_pingpong_table_concrete"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()
    wx, dy, hz = 1.52, 2.74, 0.76

    # 1. Twin red-brick masonry support pedestal walls (SLOT_BRICK_RED = 1)
    for sy in (-0.82, 0.82):
        add_box_bottom(bm, 0.0, sy, 0.0, 1.05, 0.24, hz - 0.075, bevel=0.008, mat_idx=1)

    # 2. Smooth precast concrete ping-pong tabletop slab (SLOT_CONCRETE_AGED = 0)
    add_box_bottom(bm, 0.0, 0.0, hz - 0.075, wx, dy, 0.075, bevel=0.008, mat_idx=0)

    # Crisp white painted court boundary lines & center doubles line (SLOT_WALL_PLASTER = 2)
    add_box_bottom(bm, -wx * 0.5 + 0.025, 0.0, hz, 0.025, dy - 0.04, 0.004, mat_idx=2)
    add_box_bottom(bm, wx * 0.5 - 0.025, 0.0, hz, 0.025, dy - 0.04, 0.004, mat_idx=2)
    add_box_bottom(bm, 0.0, -dy * 0.5 + 0.025, hz, wx - 0.04, 0.025, 0.004, mat_idx=2)
    add_box_bottom(bm, 0.0, dy * 0.5 - 0.025, hz, wx - 0.04, 0.025, 0.004, mat_idx=2)
    add_box_bottom(bm, 0.0, 0.0, hz, 0.015, dy - 0.06, 0.004, mat_idx=2)

    # Central precast concrete net wall, clamped end posts & white top tape
    add_box_bottom(bm, 0.0, 0.0, hz, wx + 0.08, 0.030, 0.135, bevel=0.004, mat_idx=0)
    add_box_bottom(bm, 0.0, 0.0, hz + 0.135, wx + 0.10, 0.034, 0.022, mat_idx=2)
    for sx in (-wx * 0.5 - 0.04, wx * 0.5 + 0.04):
        add_box_bottom(bm, sx, 0.0, hz - 0.04, 0.04, 0.045, 0.21, bevel=0.003, mat_idx=3)

    # Two 3D wooden ping-pong paddles & a white ping-pong ball resting on the table (WOOD=4)
    for px, py, rot_z in ((-0.26, -0.78, 28.0), (0.32, 0.85, -140.0)):
        add_cylinder(bm, (px, py, hz + 0.008), 0.075, 0.075, 0.012, segments=16, mat_idx=4)
        add_box_bottom(
            bm,
            px + 0.05,
            py - 0.09,
            hz + 0.002,
            0.026,
            0.10,
            0.018,
            rot_deg=(0.0, 0.0, rot_z),
            mat_idx=4,
        )
    add_sphere(bm, (0.14, -0.45, hz + 0.020), 0.020, u_segments=10, v_segments=8, mat_idx=2)

    return build_mesh_object(
        ASSET_ID,
        bm,
        [
            "SLOT_CONCRETE_AGED",
            "SLOT_BRICK_RED",
            "SLOT_WALL_PLASTER",
            "SLOT_METAL_IRON",
            "SLOT_WOOD_DESK",
        ],
        uv_scale=0.8,
    )


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
