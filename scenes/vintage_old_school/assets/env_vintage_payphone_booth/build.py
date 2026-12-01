"""Standalone asset builder: env_vintage_payphone_booth (1.12 x 1.06 x 2.38 m).

Iconic 1980s-1990s Chinese sidewalk public payphone booth (老式公用电话亭):
green-painted riveted steel corner posts & base wainscoting, three-sided tempered glass
windscreen panels with red-painted mid-rail bars, sloped weather canopy roof, interior
shelf with vintage wall-mounted public telephone handset + coiled cord + phone directory,
& dedicated child header signboard `env_vintage_payphone_booth_Sign` for `payphone_sign_decal.png`.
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

ASSET_ID = "env_vintage_payphone_booth"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    # Material indices:
    # 0 = SLOT_DADO_GREEN (painted green steel booth frame & lower panels)
    # 1 = SLOT_GLASS_CLEAR (tempered windscreen glazing)
    # 2 = SLOT_METAL_IRON (dark metal telephone body, steel base plinth, roof flashing)
    # 3 = SLOT_BRICK_RED (red accent stripe & handset cradle accent)
    # 4 = SLOT_WALL_PLASTER (warm ceiling diffuser light & phone directory pages)
    bm = bmesh.new()
    wx, dy = 1.02, 0.96

    # 1. Concrete sidewalk anchor pad + steel base frame
    add_box_bottom(bm, 0.0, 0.0, 0.0, wx + 0.12, dy + 0.12, 0.07, bevel=0.008, mat_idx=2)

    # 4 vertical green steel corner posts (z = 0.07 .. 2.18)
    for sx in (-wx * 0.5, wx * 0.5):
        for sy in (-dy * 0.5, dy * 0.5):
            add_box_bottom(bm, sx, sy, 0.07, 0.068, 0.068, 2.12, bevel=0.004, mat_idx=0)

    # Lower green kick-panels on left, right & back (+Y); front (-Y) is open entry
    add_box_bottom(bm, 0.0, dy * 0.5, 0.14, wx - 0.04, 0.04, 0.68, bevel=0.004, mat_idx=0)
    for sx in (-wx * 0.5, wx * 0.5):
        add_box_bottom(bm, sx, 0.0, 0.14, 0.04, dy - 0.04, 0.68, bevel=0.004, mat_idx=0)

    # Mid-height horizontal red-and-green transom rails + upper clear glass panels
    add_box_bottom(bm, 0.0, dy * 0.5, 0.82, wx, 0.05, 0.07, mat_idx=3)
    add_box_bottom(bm, 0.0, dy * 0.5, 1.48, wx, 0.045, 0.05, mat_idx=0)
    add_box_bottom(bm, 0.0, dy * 0.5, 0.89, wx - 0.08, 0.014, 1.18, mat_idx=1)
    for sx in (-wx * 0.5, wx * 0.5):
        add_box_bottom(bm, sx, 0.0, 0.82, 0.05, dy, 0.07, mat_idx=3)
        add_box_bottom(bm, sx, 0.0, 1.48, 0.045, dy, 0.05, mat_idx=0)
        add_box_bottom(bm, sx, 0.0, 0.89, 0.014, dy - 0.08, 1.18, mat_idx=1)

    # 2. Interior writing counter shelf + vintage wall-mounted public payphone + handset + cord
    add_box_bottom(bm, 0.0, dy * 0.5 - 0.18, 1.02, wx - 0.10, 0.30, 0.04, bevel=0.004, mat_idx=0)
    # Yellow/cream bound telephone directory resting on shelf
    add_box_bottom(
        bm, 0.24, dy * 0.5 - 0.18, 1.06, 0.20, 0.24, 0.036, rot_deg=(0.0, 0.0, -12.0), mat_idx=4
    )

    # Payphone metallic box mounted on rear panel (+Y wall facing -Y)
    py = dy * 0.5 - 0.10
    add_box_bottom(bm, -0.06, py, 1.24, 0.24, 0.14, 0.34, bevel=0.008, mat_idx=2)
    # Slanted dial faceplate & coin return pocket
    add_box_bottom(bm, -0.06, py - 0.072, 1.38, 0.16, 0.02, 0.14, mat_idx=4)
    add_box_bottom(bm, -0.06, py - 0.070, 1.27, 0.10, 0.025, 0.065, mat_idx=0)
    # Handset hooked on left cradle + coiled cord
    add_cylinder(bm, (-0.19, py - 0.02, 1.42), 0.022, 0.022, 0.18, segments=10, mat_idx=3)
    add_cylinder(
        bm,
        (-0.19, py - 0.05, 1.49),
        0.030,
        0.026,
        0.045,
        segments=10,
        rot_deg=(90.0, 0.0, 0.0),
        mat_idx=3,
    )
    add_cylinder(
        bm,
        (-0.19, py - 0.05, 1.35),
        0.030,
        0.026,
        0.045,
        segments=10,
        rot_deg=(90.0, 0.0, 0.0),
        mat_idx=3,
    )
    for ci in range(7):
        t = ci / 6.0
        cz = 1.32 - 0.22 * math.sin(t * math.pi)
        cx = -0.18 + t * 0.10
        add_cylinder(bm, (cx, py - 0.04, cz), 0.011, 0.011, 0.024, segments=8, mat_idx=2)

    # 3. Overhanging sloped green & red canopy roof + illuminated ceiling panel
    add_box(
        bm,
        (0.0, 0.0, 2.28),
        (wx + 0.22, dy + 0.26, 0.09),
        rot_deg=(-5.0, 0.0, 0.0),
        bevel=0.012,
        mat_idx=0,
    )
    add_box_bottom(bm, 0.0, 0.0, 2.17, wx + 0.14, dy + 0.16, 0.04, mat_idx=3)
    add_box_bottom(bm, 0.0, 0.0, 2.13, 0.42, 0.42, 0.035, mat_idx=4)

    booth_obj = build_mesh_object(
        ASSET_ID,
        bm,
        [
            "SLOT_DADO_GREEN",
            "SLOT_GLASS_CLEAR",
            "SLOT_METAL_IRON",
            "SLOT_BRICK_RED",
            "SLOT_WALL_PLASTER",
        ],
        uv_scale=1.0,
    )

    # Dedicated front & side header signboard plaque facing -Y (`payphone_sign_decal.png`)
    bm_sign = bmesh.new()
    add_box_bottom(
        bm_sign, 0.0, -dy * 0.5 - 0.04, 1.98, wx + 0.04, 0.05, 0.26, bevel=0.004, mat_idx=0
    )
    sign_obj = build_mesh_object(f"{ASSET_ID}_Sign", bm_sign, ["SLOT_DADO_GREEN"], uv_scale=1.0)
    sign_obj.parent = booth_obj
    return booth_obj


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
