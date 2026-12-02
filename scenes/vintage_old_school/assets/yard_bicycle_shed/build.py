"""Standalone asset builder: yard_bicycle_shed (2.60 x 6.40 x 2.45 m)."""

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
    add_sphere,
    build_mesh_object,
    run_build_and_save,
)

ASSET_ID = "yard_bicycle_shed"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()
    wx, dy, _hz = 2.60, 6.40, 2.45

    # Low concrete pad (SLOT_CONCRETE_AGED = 2) + rear red-brick half-wall, piers & coping along -X
    add_box_bottom(bm, 0.0, 0.0, 0.0, wx, dy, 0.08, bevel=0.008, mat_idx=2)
    add_box_bottom(bm, -wx * 0.5 + 0.12, 0.0, 0.08, 0.24, dy, 1.35, mat_idx=1)
    add_box_bottom(bm, -wx * 0.5 + 0.12, 0.0, 1.43, 0.32, dy + 0.08, 0.06, bevel=0.008, mat_idx=2)
    for py in (-3.04, 0.0, 3.04):
        add_box_bottom(bm, -wx * 0.5 + 0.12, py, 0.08, 0.34, 0.34, 1.40, bevel=0.006, mat_idx=1)
        add_box_bottom(bm, -wx * 0.5 + 0.12, py, 1.48, 0.40, 0.40, 0.06, bevel=0.008, mat_idx=2)

    # Tubular steel support posts, diagonal knee-braces & roof purlins (SLOT_METAL_IRON = index 0)
    for py in (-2.95, -0.98, 0.98, 2.95):
        add_cylinder(bm, (-wx * 0.5 + 0.14, py, 1.05), 0.036, 0.036, 1.98, segments=10, mat_idx=0)
        add_cylinder(bm, (wx * 0.5 - 0.14, py, 1.20), 0.036, 0.036, 2.28, segments=10, mat_idx=0)
        # Sloped roof rafter truss bar & knee-braces
        add_box(bm, (0.0, py, 2.18), (wx + 0.18, 0.045, 0.055), rot_deg=(0.0, -7.5, 0.0), mat_idx=0)
        add_box(
            bm,
            (wx * 0.5 - 0.32, py, 2.02),
            (0.46, 0.030, 0.030),
            rot_deg=(0.0, -45.0, 0.0),
            mat_idx=0,
        )
        add_box(
            bm,
            (-wx * 0.5 + 0.32, py, 1.88),
            (0.44, 0.030, 0.030),
            rot_deg=(0.0, 45.0, 0.0),
            mat_idx=0,
        )

    # Corrugated metal mono-pitch canopy roof tilted down toward -X + fascia trims & gutter
    add_box(
        bm,
        (0.0, 0.0, 2.26),
        (wx + 0.30, dy + 0.25, 0.05),
        rot_deg=(0.0, -7.5, 0.0),
        bevel=0.006,
        mat_idx=0,
    )
    for i in range(18):
        ry = -dy * 0.5 + (i + 0.5) * (dy / 18.0)
        add_box(bm, (0.0, ry, 2.295), (wx + 0.28, 0.05, 0.025), rot_deg=(0.0, -7.5, 0.0), mat_idx=0)

    # Front (+X) & rear (-X) C-channel fascia trims + low-eave gutter + corner downspout
    add_box_bottom(bm, wx * 0.5 + 0.13, 0.0, 2.34, 0.045, dy + 0.26, 0.12, mat_idx=0)
    add_box_bottom(bm, -wx * 0.5 - 0.13, 0.0, 2.00, 0.045, dy + 0.26, 0.10, mat_idx=0)
    add_box_bottom(bm, -wx * 0.5 - 0.20, 0.0, 1.94, 0.10, dy + 0.28, 0.08, bevel=0.005, mat_idx=0)
    add_cylinder(bm, (-wx * 0.5 - 0.18, -3.06, 1.02), 0.035, 0.035, 1.88, segments=10, mat_idx=0)

    # 6 tubular painted-green steel bicycle wheel-rack hoops anchored on concrete pad (mat_idx=3)
    add_box_bottom(bm, -0.68, 0.0, 0.08, 0.04, 4.65, 0.03, mat_idx=3)
    for bi in range(6):
        by = -2.20 + bi * 0.88
        for sy_bar in (-0.06, 0.06):
            add_box_bottom(bm, -0.68, by + sy_bar, 0.11, 0.46, 0.022, 0.022, mat_idx=3)
            add_box_bottom(bm, -0.45, by + sy_bar, 0.11, 0.022, 0.022, 0.34, mat_idx=3)
        add_box_bottom(bm, -0.45, by, 0.43, 0.024, 0.142, 0.024, mat_idx=3)

    # Horizontal white-and-red enamel bicycle shed header sign strip along +X fascia (mat 4 & 1)
    add_box_bottom(bm, wx * 0.5 + 0.15, 0.0, 2.34, 0.025, 2.26, 0.26, mat_idx=1)
    add_box_bottom(bm, wx * 0.5 + 0.16, 0.0, 2.36, 0.022, 2.16, 0.22, mat_idx=4)

    # Two suspended green enamel shed work-lamps with glowing bulbs under roof canopy
    for ly in (-1.50, 1.50):
        add_cylinder(bm, (-0.05, ly, 2.14), 0.010, 0.010, 0.20, segments=8, mat_idx=0)
        add_cylinder(bm, (-0.05, ly, 2.04), 0.16, 0.04, 0.08, segments=14, mat_idx=3)
        add_sphere(bm, (-0.05, ly, 1.98), 0.042, u_segments=10, v_segments=8, mat_idx=5)

    return build_mesh_object(
        ASSET_ID,
        bm,
        [
            "SLOT_METAL_IRON",
            "SLOT_BRICK_RED",
            "SLOT_CONCRETE_AGED",
            "SLOT_DADO_GREEN",
            "SLOT_WALL_PLASTER",
            "SLOT_WALL_PLASTER",
        ],
        uv_scale=0.6,
    )


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
