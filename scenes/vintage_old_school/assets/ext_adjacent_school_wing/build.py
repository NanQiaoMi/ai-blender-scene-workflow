"""Standalone asset builder: ext_adjacent_school_wing (7.20 x 16.80 x 9.50 m).

Upgraded full-3D two-story red-brick & corrugated clay-tile adjacent L-wing with
proper multi-material architectural trim (brick walls, concrete plinth/cornices/sills,
vintage green window frames, glass panes, clay-tile roof ribs, and gable end windows)
so every side looks complete from any 360-degree camera or viewport angle.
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
    build_mesh_object,
    run_build_and_save,
)

ASSET_ID = "ext_adjacent_school_wing"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()
    wx, dy = 7.20, 16.80
    wall_h = 7.20
    roof_h = 2.30

    # 1. Main two-story red-brick volume (SLOT_BRICK_RED = 0)
    add_box_bottom(bm, 0.0, 0.0, 0.0, wx, dy, wall_h, mat_idx=0)

    # Concrete plinth, inter-story belt course & eaves cornice (SLOT_CONCRETE_AGED = 1)
    add_box_bottom(bm, 0.0, 0.0, 0.0, wx + 0.18, dy + 0.18, 0.42, bevel=0.01, mat_idx=1)
    add_box_bottom(bm, 0.0, 0.0, 3.48, wx + 0.14, dy + 0.14, 0.20, bevel=0.008, mat_idx=1)
    add_box_bottom(bm, 0.0, 0.0, wall_h - 0.22, wx + 0.18, dy + 0.18, 0.22, bevel=0.008, mat_idx=1)

    # 2. Both East (+X) and West (-X) 6-bay facades with brick pilasters & multi-pane windows
    num_bays = 6
    bay_w = dy / num_bays
    for sx in (-1.0, 1.0):
        fx = sx * (wx * 0.5)
        for i in range(num_bays + 1):
            py = -dy * 0.5 + i * bay_w
            add_box_bottom(bm, fx + sx * 0.04, py, 0.0, 0.08, 0.34, wall_h, bevel=0.006, mat_idx=0)
        for floor_idx in range(2):
            fz = floor_idx * 3.60
            for bay in range(num_bays):
                cy = -dy * 0.5 + (bay + 0.5) * bay_w
                if sx > 0 and floor_idx == 0 and bay == 0:
                    # East courtyard-facing unit doorway + stone steps at south bay 0
                    add_box_bottom(bm, fx + 0.48, cy, 0.0, 0.96, 1.80, 0.42, bevel=0.008, mat_idx=1)
                    add_box_bottom(
                        bm, fx + 0.04, cy, 0.42, 0.08, 1.24, 2.24, bevel=0.004, mat_idx=2
                    )
                    add_box_bottom(
                        bm, fx + 0.06, cy, 2.66, 0.16, 1.48, 0.14, bevel=0.005, mat_idx=1
                    )
                    continue
                ow, oh = 1.76, 1.76
                # Recessed interior dark/warm backing + curtains behind reflective glass
                room_m = 7 if (floor_idx == 1 and bay in (2, 4)) else 6
                add_box_bottom(bm, fx + sx * 0.006, cy, fz + 0.88, 0.006, ow, oh, mat_idx=room_m)
                if (floor_idx + bay) % 2 == 0:
                    for c_s in (-0.56, 0.56):
                        add_box_bottom(
                            bm,
                            fx + sx * 0.013,
                            cy + c_s,
                            fz + 0.91,
                            0.004,
                            0.44,
                            oh - 0.06,
                            mat_idx=8,
                        )
                # Reflective glazed pane (SLOT_GLASS_CLEAR -> HeroMat_ArchReflectiveGlass)
                add_box_bottom(bm, fx + sx * 0.022, cy, fz + 0.88, 0.006, ow, oh, mat_idx=3)
                # Concrete sill & lintel
                add_box_bottom(
                    bm, fx + sx * 0.06, cy, fz + 0.78, 0.12, ow + 0.16, 0.11, bevel=0.005, mat_idx=1
                )
                add_box_bottom(
                    bm, fx + sx * 0.04, cy, fz + 2.64, 0.08, ow + 0.20, 0.14, bevel=0.005, mat_idx=1
                )
                # Vintage green window mullions (SLOT_DADO_GREEN = 2)
                for dy_m in (-ow * 0.5 + 0.02, -0.44, 0.0, 0.44, ow * 0.5 - 0.02):
                    add_box_bottom(
                        bm, fx + sx * 0.036, cy + dy_m, fz + 0.88, 0.045, 0.042, oh, mat_idx=2
                    )
                for dz_m in (0.02, 0.45, 0.90, 1.32, oh - 0.04):
                    add_box_bottom(
                        bm, fx + sx * 0.036, cy, fz + 0.88 + dz_m, 0.045, ow, 0.042, mat_idx=2
                    )

    # 3. South (-Y) and North (+Y) gable end windows + triangular brick gable infill
    for sy in (-1.0, 1.0):
        fy = sy * (dy * 0.5)
        for floor_idx in range(2):
            fz = floor_idx * 3.60
            for cx in (-1.75, 1.75):
                ow, oh = 1.56, 1.72
                add_box_bottom(bm, cx, fy + sy * 0.006, fz + 0.88, ow, 0.006, oh, mat_idx=6)
                add_box_bottom(bm, cx, fy + sy * 0.020, fz + 0.88, ow, 0.006, oh, mat_idx=3)
                add_box_bottom(
                    bm, cx, fy + sy * 0.06, fz + 0.78, ow + 0.16, 0.12, 0.11, bevel=0.005, mat_idx=1
                )
                add_box_bottom(
                    bm, cx, fy + sy * 0.04, fz + 2.60, ow + 0.20, 0.08, 0.14, bevel=0.005, mat_idx=1
                )
                for dx_m in (-0.76, -0.38, 0.0, 0.38, 0.76):
                    add_box_bottom(
                        bm, cx + dx_m, fy + sy * 0.036, fz + 0.88, 0.042, 0.045, oh, mat_idx=2
                    )
                for dz_m in (0.02, 0.45, 0.90, 1.32, oh - 0.04):
                    add_box_bottom(
                        bm, cx, fy + sy * 0.036, fz + 0.88 + dz_m, ow, 0.045, 0.042, mat_idx=2
                    )
        # Stepped triangular brick gable infill sealing under the pitched roof
        for gi in range(6):
            frac = (gi + 0.5) / 6.0
            gw = wx * (1.0 - frac * 0.92)
            gz = wall_h + gi * (roof_h / 6.0)
            add_box_bottom(bm, 0.0, fy - sy * 0.12, gz, gw, 0.24, roof_h / 6.0 + 0.04, mat_idx=0)

    # 4. Double-pitched overhanging corrugated clay-tile roof (SLOT_ROOF_TILE = 4)
    roof_wx = wx + 1.10
    roof_dy = dy + 0.90
    half_x = roof_wx * 0.5
    slope_len = math.hypot(half_x, roof_h)
    pitch_deg = math.degrees(math.atan2(roof_h, half_x))
    for side in (-1.0, 1.0):
        add_box(
            bm,
            (side * half_x * 0.5, 0.0, wall_h + roof_h * 0.5),
            (slope_len + 0.15, roof_dy, 0.14),
            rot_deg=(0.0, side * pitch_deg, 0.0),
            bevel=0.01,
            mat_idx=4,
        )
        # Corrugated clay-tile roof ribs every 0.42 m along the length
        num_ribs = int(roof_dy / 0.42)
        for ri in range(num_ribs + 1):
            ry = -roof_dy * 0.5 + ri * (roof_dy / num_ribs)
            add_box(
                bm,
                (side * half_x * 0.5, ry, wall_h + roof_h * 0.5 + 0.075),
                (slope_len + 0.12, 0.065, 0.055),
                rot_deg=(0.0, side * pitch_deg, 0.0),
                mat_idx=4,
            )
    # Ridge beam
    add_box_bottom(
        bm, 0.0, 0.0, wall_h + roof_h - 0.06, 0.36, roof_dy + 0.08, 0.26, bevel=0.02, mat_idx=4
    )

    # 5. Galvanized corner rainwater downspouts, eaves gutters & 1980s PA loudspeaker horn (mat 5)
    for sx in (-1.0, 1.0):
        add_box_bottom(
            bm, sx * (wx * 0.5 + 0.50), 0.0, wall_h - 0.14, 0.12, roof_dy, 0.12, mat_idx=5
        )
        for sy in (-1.0, 1.0):
            add_cylinder(
                bm,
                (sx * (wx * 0.5 + 0.08), sy * (dy * 0.5 - 0.24), wall_h * 0.5),
                0.05,
                0.05,
                wall_h,
                segments=10,
                mat_idx=5,
            )
    # Wall-mounted PA loudspeaker horn near south-east 2nd-floor eaves (+X, -Y corner)
    hx, hy, hz = wx * 0.5 + 0.24, -dy * 0.5 + 0.45, wall_h - 0.52
    add_box_bottom(bm, wx * 0.5 + 0.12, hy, hz, 0.24, 0.04, 0.04, mat_idx=5)
    add_cylinder(
        bm,
        (hx + 0.10, hy, hz + 0.04),
        0.05,
        0.18,
        0.28,
        segments=14,
        rot_deg=(0.0, 82.0, 0.0),
        mat_idx=5,
    )

    return build_mesh_object(
        ASSET_ID,
        bm,
        [
            "SLOT_BRICK_RED",
            "SLOT_CONCRETE_AGED",
            "SLOT_DADO_GREEN",
            "SLOT_GLASS_CLEAR",
            "SLOT_ROOF_TILE",
            "SLOT_METAL_IRON",
            "SLOT_CHALKBOARD",
            "SLOT_WALL_PLASTER",
            "SLOT_WALL_PLASTER",
        ],
        uv_scale=0.45,
    )


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
