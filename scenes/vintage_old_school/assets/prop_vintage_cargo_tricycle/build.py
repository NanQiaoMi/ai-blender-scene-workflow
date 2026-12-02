"""Standalone asset builder: prop_vintage_cargo_tricycle (1.18 x 2.38 x 1.15 m).

Authentic 1980s Chinese human-powered 3-wheeled flatbed cargo tricycle (老式人力三轮板车):
front spoked wheel, swept chrome handlebars with bell & brake rods, leather spring saddle,
steel diamond frame & pedals, wide rear wooden-slat cargo tray over twin spoked rear wheels,
loaded with stacked honeycomb coal briquettes (蜂窝煤), strapped wooden crates & burlap sacks.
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
from scenes.vintage_old_school.assets.prop_street_vendor_pushcart.build import (  # noqa: E402
    _add_spoked_wheel,
)

ASSET_ID = "prop_vintage_cargo_tricycle"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    # Material indices:
    # 0 = SLOT_METAL_IRON (dark painted steel frame, rims, spokes, chain guard)
    # 1 = SLOT_WOOD_DESK (rear flatbed deck planks, side slats, wooden vegetable crates)
    # 2 = SLOT_CHALKBOARD (black rubber tires, handlebar grips, honeycomb coal briquettes)
    # 3 = SLOT_WALL_PLASTER (burlap grain/rice sacks)
    # 4 = SLOT_DADO_GREEN (painted metal fender / cargo crate)
    bm = bmesh.new()

    wheel_r = 0.34

    # 1. Front wheel (y = -0.82) & twin rear wheels (x = +-0.52, y = +0.52)
    _add_spoked_wheel(bm, 0.0, -0.82, wheel_r, wheel_r, tire_mat=2, rim_mat=0)
    for sx in (-0.52, 0.52):
        _add_spoked_wheel(bm, sx, 0.52, wheel_r, wheel_r, tire_mat=2, rim_mat=0)
    add_cylinder(
        bm,
        (0.0, 0.52, wheel_r),
        0.018,
        0.018,
        1.14,
        segments=10,
        rot_deg=(0.0, 90.0, 0.0),
        mat_idx=0,
    )

    # 2. Front fork, mudguard, head tube, swept handlebars, frame tubes, chainwheel & saddle
    for fx in (-0.048, 0.048):
        add_box(bm, (fx, -0.75, 0.54), (0.018, 0.024, 0.44), rot_deg=(-18.0, 0.0, 0.0), mat_idx=0)
    # Head tube & stem
    add_cylinder(
        bm,
        (0.0, -0.64, 0.84),
        0.018,
        0.018,
        0.34,
        segments=10,
        rot_deg=(-16.0, 0.0, 0.0),
        mat_idx=0,
    )
    # Swept wide vintage handlebars + black rubber grips + brass bell
    add_cylinder(
        bm, (0.0, -0.60, 1.00), 0.012, 0.012, 0.56, segments=10, rot_deg=(0.0, 90.0, 0.0), mat_idx=0
    )
    for hx in (-0.27, 0.27):
        add_cylinder(
            bm,
            (hx, -0.53, 1.00),
            0.015,
            0.015,
            0.14,
            segments=10,
            rot_deg=(78.0, 0.0, 0.0),
            mat_idx=2,
        )
    # Main down tube, top tube & seat tube
    add_cylinder(
        bm, (0.0, -0.44, 0.56), 0.018, 0.018, 0.54, segments=10, rot_deg=(48.0, 0.0, 0.0), mat_idx=0
    )
    add_cylinder(
        bm, (0.0, -0.44, 0.78), 0.015, 0.015, 0.46, segments=10, rot_deg=(88.0, 0.0, 0.0), mat_idx=0
    )
    add_cylinder(
        bm,
        (0.0, -0.22, 0.62),
        0.016,
        0.016,
        0.54,
        segments=10,
        rot_deg=(-12.0, 0.0, 0.0),
        mat_idx=0,
    )
    # Leather spring saddle + pedals/chainring
    add_box(bm, (0.0, -0.18, 0.90), (0.19, 0.26, 0.055), bevel=0.015, mat_idx=2)
    add_cylinder(
        bm,
        (0.04, -0.25, 0.35),
        0.095,
        0.095,
        0.014,
        segments=16,
        rot_deg=(0.0, 90.0, 0.0),
        mat_idx=0,
    )
    for px, pz in ((-0.12, 0.26), (0.12, 0.44)):
        add_box(bm, (px, -0.25, pz), (0.09, 0.05, 0.022), mat_idx=2)

    # Under-bed steel chassis rails linking seat tube to rear axle
    for rx in (-0.28, 0.28):
        add_box(bm, (rx, 0.35, 0.39), (0.036, 1.18, 0.042), mat_idx=0)
    add_box(bm, (0.0, -0.16, 0.42), (0.58, 0.042, 0.042), mat_idx=0)

    # 3. Wide wooden-slat flatbed cargo tray (x = -0.46..+0.46, y = -0.05..+1.10, z = 0.43)
    bed_z = 0.43
    for pi in range(6):
        px = -0.375 + pi * 0.15
        add_box_bottom(bm, px, 0.52, bed_z, 0.136, 1.16, 0.028, bevel=0.002, mat_idx=1)
    # Low slatted wooden sideboards & front headboard
    for sx in (-0.45, 0.45):
        for rz in (0.06, 0.18, 0.30):
            add_box_bottom(bm, sx, 0.52, bed_z + rz, 0.026, 1.16, 0.085, bevel=0.002, mat_idx=1)
        for py in (-0.02, 0.52, 1.06):
            add_box_bottom(bm, sx, py, bed_z, 0.038, 0.038, 0.40, mat_idx=0)
    add_box_bottom(bm, 0.0, -0.04, bed_z + 0.028, 0.90, 0.030, 0.36, bevel=0.003, mat_idx=1)

    # 4. Rich 1980s cargo load: stacked honeycomb coal briquettes + burlap rice sacks + wooden crate
    cargo_z = bed_z + 0.030
    # Stacked burlap grain sacks on left half
    for si, (sz, rz_deg) in enumerate(((0.0, 4.0), (0.17, -6.0), (0.33, 3.0))):
        add_box_bottom(
            bm,
            -0.19,
            0.34 + si * 0.02,
            cargo_z + sz,
            0.40,
            0.66,
            0.165,
            rot_deg=(0.0, 0.0, rz_deg),
            bevel=0.035,
            mat_idx=3,
        )
    # Slatted wooden produce/soda crate on right-front
    add_box_bottom(bm, 0.22, 0.24, cargo_z, 0.38, 0.44, 0.32, bevel=0.006, mat_idx=4)
    # Neatly stacked cylindrical honeycomb coal briquettes (蜂窝煤) on right-rear
    for cx_i in range(3):
        for cy_i in range(3):
            for cz_i in range(2):
                add_cylinder(
                    bm,
                    (0.08 + cx_i * 0.135, 0.62 + cy_i * 0.135, cargo_z + 0.048 + cz_i * 0.098),
                    0.062,
                    0.062,
                    0.094,
                    segments=12,
                    mat_idx=2,
                )

    return build_mesh_object(
        ASSET_ID,
        bm,
        [
            "SLOT_METAL_IRON",
            "SLOT_WOOD_DESK",
            "SLOT_CHALKBOARD",
            "SLOT_WALL_PLASTER",
            "SLOT_DADO_GREEN",
        ],
        uv_scale=1.2,
    )


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
