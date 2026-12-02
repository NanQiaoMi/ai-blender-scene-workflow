"""Standalone asset builder: prop_town_bus_stop_kiosk (4.80 x 1.75 x 2.85 m).

Classic 1980s-90s Chinese town bus stop shelter (`红星小学站公交候车亭`):
- Tubular emerald-green painted steel uprights & sloped corrugated shelter roof;
- Glazed rear windscreen frame + warm illuminated route map board (`prop_town_bus_stop_kiosk_Sign`);
- Wooden slatted waiting bench, roadside green cylindrical trash bin & overhead bulb;
- Dedicated child `prop_town_bus_stop_kiosk_Sign` facing -Y (`town_bus_stop_decal.png`).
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
    add_box,
    add_box_bottom,
    add_cylinder,
    build_mesh_object,
    run_build_and_save,
)

ASSET_ID = "prop_town_bus_stop_kiosk"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"

TOWN_MATERIALS = [
    "SLOT_BRICK_RED",
    "SLOT_CONCRETE_AGED",
    "SLOT_DADO_GREEN",
    "SLOT_GLASS_CLEAR",
    "SLOT_ROOF_TILE",
    "SLOT_WOOD_DESK",
    "SLOT_METAL_IRON",
    "SLOT_STUCCO_EXTERIOR",
    "SLOT_CHALKBOARD",
    "SLOT_WALL_PLASTER",
    "SLOT_WALL_PLASTER",
    "SLOT_BRICK_RED",
    "SLOT_DADO_GREEN",
    "SLOT_FABRIC_CURTAIN",
    "SLOT_FOLIAGE_LEAF",
]


def build() -> bpy.types.Object:
    bm = bmesh.new()
    wx = 4.60

    # 1. Concrete curb base pad & 3 tubular emerald-green steel uprights (+Y rear)
    add_box_bottom(bm, 0.0, 0.0, 0.0, wx + 0.24, 1.65, 0.08, bevel=0.008, mat_idx=1)
    for px in (-2.05, 0.0, 2.05):
        add_cylinder(bm, (px, 0.56, 1.38), 0.055, 0.055, 2.62, segments=12, mat_idx=12)
        add_box_bottom(bm, px, 0.56, 0.08, 0.20, 0.20, 0.14, mat_idx=1)
        # Forward cantilever roof support arms
        add_box(bm, (px, -0.05, 2.66), (0.06, 1.52, 0.07), rot_deg=(-8.0, 0.0, 0.0), mat_idx=12)

    # Sloped corrugated steel shelter canopy + overhead glowing warm tube bulb
    add_box(bm, (0.0, -0.05, 2.74), (wx + 0.22, 1.68, 0.065), rot_deg=(-8.0, 0.0, 0.0), mat_idx=12)
    add_box_bottom(bm, 0.0, -0.05, 2.66, 2.20, 0.12, 0.04, mat_idx=10)

    # Rear windscreen glass bay (right side) & route-board steel cabinet (left side)
    add_box_bottom(bm, 1.02, 0.52, 0.35, 1.88, 0.02, 1.95, mat_idx=3)
    add_box_bottom(bm, 1.02, 0.52, 0.35, 1.96, 0.05, 0.06, mat_idx=12)
    add_box_bottom(bm, 1.02, 0.52, 2.26, 1.96, 0.05, 0.06, mat_idx=12)
    add_box_bottom(bm, -1.02, 0.50, 0.72, 1.96, 0.10, 1.56, bevel=0.005, mat_idx=12)

    # Wooden slatted waiting bench (mat_idx=5) + roadside trash bin (+X)
    for lx in (0.35, 1.75):
        add_box_bottom(bm, lx, 0.14, 0.08, 0.06, 0.36, 0.38, mat_idx=12)
    for sy_b in (-0.02, 0.12, 0.26):
        add_box_bottom(bm, 1.05, sy_b, 0.46, 1.68, 0.09, 0.032, bevel=0.003, mat_idx=5)
    add_cylinder(bm, (2.28, -0.25, 0.45), 0.16, 0.14, 0.74, segments=12, mat_idx=12)
    add_cylinder(bm, (2.28, -0.25, 0.84), 0.17, 0.06, 0.10, segments=12, mat_idx=12)

    root_obj = build_mesh_object(ASSET_ID, bm, TOWN_MATERIALS, uv_scale=1.0)

    bm_sign = bmesh.new()
    add_box_bottom(bm_sign, -1.02, 0.44, 0.96, 1.82, 0.025, 0.68, bevel=0.004, mat_idx=0)
    sign_obj = build_mesh_object(f"{ASSET_ID}_Sign", bm_sign, ["SLOT_WOOD_DESK"], uv_scale=1.0)
    sign_obj.parent = root_obj
    return root_obj


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
