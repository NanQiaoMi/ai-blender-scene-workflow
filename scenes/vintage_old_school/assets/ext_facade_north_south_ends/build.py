"""Standalone asset builder: ext_facade_north_south_ends (10.00 x 0.24 x 7.20 m).

South end facade of the main two-story red-brick school building:
- Real open doorway at local x = +2.75 .. +4.45 (world X = 3.95 .. 5.65, centered on X = 4.80)
  so the corridor exit double doors open cleanly out to the entrance portico & stone steps.
- Recessed multi-pane architectural windows on classroom L1 bays and all three L2 bays.
- Concrete belt course, eaves cornice, sills, lintels, and brick pilasters.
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
    build_mesh_object,
    run_build_and_save,
)

ASSET_ID = "ext_facade_north_south_ends"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()
    wx, dy, hz = 10.00, 0.24, 7.20

    # Two-story red-brick south wall with a REAL open doorway at x = 2.75 .. 4.45, z = 0 .. 2.40
    # Left main section: x = -5.00 .. +2.75 (width 7.75, center -1.125)
    add_box_bottom(bm, -1.125, 0.0, 0.0, 7.75, dy, hz, mat_idx=0)
    # Right corner pier: x = +4.45 .. +5.00 (width 0.55, center +4.725)
    add_box_bottom(bm, 4.725, 0.0, 0.0, 0.55, dy, hz, mat_idx=0)
    # Header wall above doorway: x = +2.75 .. +4.45, z = 2.40 .. 7.20 (width 1.70, center +3.60)
    add_box_bottom(bm, 3.60, 0.0, 2.40, 1.70, dy, hz - 2.40, mat_idx=0)
    # Concrete doorway lintel & jamb trim framing the corridor exit doors
    add_box_bottom(bm, 3.60, -dy * 0.5 - 0.04, 2.38, 1.94, 0.10, 0.16, bevel=0.006, mat_idx=1)

    # Concrete belt course, eaves cornice & vertical brick pilasters (SLOT_CONCRETE_AGED = 1)
    add_box_bottom(bm, 0.0, -dy * 0.5 - 0.03, 3.48, wx + 0.10, 0.07, 0.20, bevel=0.006, mat_idx=1)
    add_box_bottom(
        bm, 0.0, -dy * 0.5 - 0.04, hz - 0.22, wx + 0.14, 0.09, 0.22, bevel=0.006, mat_idx=1
    )
    for px in (-4.82, -1.65, 1.65, 4.82):
        add_box_bottom(bm, px, -dy * 0.5 - 0.03, 0.0, 0.36, 0.06, hz, bevel=0.006, mat_idx=0)

    # Recessed windows: L1 has 2 bays (-3.22, 0.0); L2 has all 3 bays (-3.22, 0.0, +3.22)
    win_specs = [
        (0.95, (-3.22, 0.0)),
        (4.55, (-3.22, 0.0, 3.22)),
    ]
    for floor_idx, (floor_z, x_centers) in enumerate(win_specs):
        for w_idx, wx_c in enumerate(x_centers):
            ow, oh = 1.68, 1.72
            add_box_bottom(
                bm,
                wx_c,
                -dy * 0.5 - 0.06,
                floor_z - 0.10,
                ow + 0.16,
                0.13,
                0.11,
                bevel=0.005,
                mat_idx=1,
            )
            add_box_bottom(
                bm,
                wx_c,
                -dy * 0.5 - 0.03,
                floor_z + oh,
                ow + 0.20,
                0.07,
                0.14,
                bevel=0.005,
                mat_idx=1,
            )
            # Dark or subtle warm-lit interior backing + cream curtains behind reflective glass
            room_m = 5 if (floor_idx == 1 and w_idx == 1) else 4
            add_box_bottom(bm, wx_c, -dy * 0.5 - 0.005, floor_z, ow, 0.006, oh, mat_idx=room_m)
            for c_s in (-0.54, 0.54):
                add_box_bottom(
                    bm,
                    wx_c + c_s,
                    -dy * 0.5 - 0.012,
                    floor_z + 0.03,
                    0.46,
                    0.004,
                    oh - 0.06,
                    mat_idx=6,
                )
            add_box_bottom(bm, wx_c, -dy * 0.5 - 0.020, floor_z, ow, 0.006, oh, mat_idx=3)
            for dx_m in (-0.82, -0.41, 0.0, 0.41, 0.82):
                add_box_bottom(
                    bm, wx_c + dx_m, -dy * 0.5 - 0.032, floor_z, 0.042, 0.045, oh, mat_idx=2
                )
            for dz_m in (0.02, 0.45, 0.90, 1.32, oh - 0.04):
                add_box_bottom(
                    bm, wx_c, -dy * 0.5 - 0.032, floor_z + dz_m, ow, 0.045, 0.042, mat_idx=2
                )

    return build_mesh_object(
        ASSET_ID,
        bm,
        [
            "SLOT_BRICK_RED",
            "SLOT_CONCRETE_AGED",
            "SLOT_DADO_GREEN",
            "SLOT_CHALKBOARD",
            "SLOT_CHALKBOARD",
            "SLOT_WALL_PLASTER",
            "SLOT_WALL_PLASTER",
        ],
        uv_scale=0.5,
    )


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
