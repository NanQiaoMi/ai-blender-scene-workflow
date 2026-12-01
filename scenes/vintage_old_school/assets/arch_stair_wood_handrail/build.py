"""Standalone asset builder: arch_stair_wood_handrail (0.12 x 3.10 x 1.05 m)."""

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
    build_mesh_object,
    run_build_and_save,
)

ASSET_ID = "arch_stair_wood_handrail"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()
    dy = 3.10
    rise = 1.95
    slope_len = math.hypot(dy, rise)
    pitch_deg = math.degrees(math.atan2(rise, dy))

    # Evenly spaced vertical square wrought-iron balusters (SLOT_METAL_IRON = index 1)
    num_posts = 14
    for i in range(num_posts):
        t = i / (num_posts - 1)
        py = -dy * 0.5 + t * dy
        base_z = t * rise
        post_w = 0.036 if i in (0, num_posts - 1) else 0.018
        add_box_bottom(bm, 0.0, py, base_z, post_w, post_w, 0.96, bevel=0.002, mat_idx=1)

    # Sloped steel sub-rail & rounded vintage wooden top handrail (SLOT_WOOD_DESK = index 0)
    add_box(
        bm,
        (0.0, 0.0, 0.94 + rise * 0.5),
        (0.034, slope_len + 0.06, 0.022),
        rot_deg=(pitch_deg, 0.0, 0.0),
        mat_idx=1,
    )
    add_box(
        bm,
        (0.0, 0.0, 0.985 + rise * 0.5),
        (0.078, slope_len + 0.12, 0.048),
        rot_deg=(pitch_deg, 0.0, 0.0),
        bevel=0.014,
        bevel_segments=2,
        mat_idx=0,
    )

    return build_mesh_object(ASSET_ID, bm, ["SLOT_WOOD_DESK", "SLOT_METAL_IRON"], uv_scale=1.5)


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
