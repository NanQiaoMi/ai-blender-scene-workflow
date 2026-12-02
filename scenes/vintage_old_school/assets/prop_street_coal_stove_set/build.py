"""Standalone asset builder: prop_street_coal_stove_set (1.85 x 1.05 x 1.52 m).

Classic 1980s Chinese county-town residential sidewalk living vignette (街边蜂窝煤炉杂物组):
galvanized sheet-iron cylindrical honeycomb coal stove (蜂窝煤炉) with sheet-metal chimney pipe,
handle kettle simmering on top, neatly stacked cylindrical honeycomb coal briquettes (蜂窝煤堆),
wooden washstand holding a white enamel washbasin, glazed brown ceramic pickle jar (咸菜坛),
aluminum bucket, and a leaning bamboo courtyard broom.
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
    add_lathe,
    build_mesh_object,
    run_build_and_save,
)

ASSET_ID = "prop_street_coal_stove_set"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    # Material indices:
    # 0 = SLOT_METAL_IRON (galvanized coal stove body, chimney pipe, aluminum kettle & bucket)
    # 1 = SLOT_CHALKBOARD (dark charcoal honeycomb coal briquettes)
    # 2 = SLOT_WOOD_DESK (washstand frame, bamboo broom handle & bristles)
    # 3 = SLOT_WALL_PLASTER (white enamel washbasin)
    # 4 = SLOT_BRICK_RED (glazed reddish-brown terracotta pickle jar & brick pavers)
    bm = bmesh.new()

    # 1. Galvanized sheet-iron cylindrical honeycomb coal stove (蜂窝煤炉, x = -0.52)
    sx, sy = -0.52, -0.05
    # 3 brick base pads under stove
    add_box_bottom(bm, sx, sy, 0.0, 0.36, 0.36, 0.055, bevel=0.004, mat_idx=4)
    # Stove drum + top collar rim + bottom ash-draft door + glowing embers (mat_idx=5)
    add_cylinder(bm, (sx, sy, 0.34), 0.17, 0.165, 0.56, segments=18, mat_idx=0)
    add_cylinder(bm, (sx, sy, 0.625), 0.18, 0.18, 0.032, segments=18, mat_idx=0)
    add_box_bottom(bm, sx, sy - 0.165, 0.10, 0.13, 0.03, 0.12, bevel=0.003, mat_idx=1)
    add_cylinder(
        bm,
        (sx, sy - 0.155, 0.155),
        0.042,
        0.042,
        0.022,
        segments=12,
        rot_deg=(90.0, 0.0, 0.0),
        mat_idx=5,
    )
    add_cylinder(bm, (sx, sy, 0.632), 0.105, 0.105, 0.018, segments=16, mat_idx=5)
    # Aluminum water kettle resting on stove burner + arched overhead bail handle & lid knob
    add_lathe(
        bm,
        [(0.095, 0.64), (0.115, 0.70), (0.105, 0.78), (0.068, 0.81), (0.020, 0.84)],
        segments=18,
        center=(sx, sy, 0.0),
        close_bottom=True,
        close_top=True,
        mat_idx=0,
    )
    add_cylinder(bm, (sx, sy, 0.855), 0.014, 0.010, 0.025, segments=10, mat_idx=1)
    from mathutils import Vector

    bail_pts = [
        Vector(
            (
                sx + 0.118 * math.cos(math.radians(15.0 + i * (150.0 / 12.0))),
                sy,
                0.78 + 0.118 * math.sin(math.radians(15.0 + i * (150.0 / 12.0))),
            )
        )
        for i in range(13)
    ]
    bail_rings = []
    for idx_b, pt in enumerate(bail_pts):
        prv = bail_pts[max(0, idx_b - 1)]
        nxt = bail_pts[min(12, idx_b + 1)]
        t_v = nxt - prv
        t_v.y = 0.0
        t_v = Vector((1.0, 0.0, 0.0)) if t_v.length < 1e-6 else t_v.normalized()
        out_v = Vector((t_v.z, 0.0, -t_v.x)).normalized() * 0.005
        up_v = Vector((0.0, 0.005, 0.0))
        bail_rings.append(
            [
                bm.verts.new(pt - up_v - out_v),
                bm.verts.new(pt + up_v - out_v),
                bm.verts.new(pt + up_v + out_v),
                bm.verts.new(pt - up_v + out_v),
            ]
        )
    for r_i in range(len(bail_rings) - 1):
        ra, rb = bail_rings[r_i], bail_rings[r_i + 1]
        for k_i in range(4):
            kn_i = (k_i + 1) % 4
            bm.faces.new((ra[k_i], ra[kn_i], rb[kn_i], rb[k_i])).material_index = 0
    bm.faces.new(
        (bail_rings[0][3], bail_rings[0][2], bail_rings[0][1], bail_rings[0][0])
    ).material_index = 0
    bm.faces.new(
        (bail_rings[-1][0], bail_rings[-1][1], bail_rings[-1][2], bail_rings[-1][3])
    ).material_index = 0
    # Leaning iron coal-briquette tongs (`火钳`) against stove side
    for tong_off in (-0.015, 0.015):
        add_cylinder(
            bm,
            (sx + 0.22 + tong_off, sy - 0.08, 0.28),
            0.005,
            0.005,
            0.58,
            segments=6,
            rot_deg=(6.0, -18.0 + tong_off * 180.0, 0.0),
            mat_idx=0,
        )
    add_cylinder(
        bm,
        (sx + 0.11, sy, 0.75),
        0.014,
        0.010,
        0.12,
        segments=8,
        rot_deg=(0.0, 52.0, 0.0),
        mat_idx=0,
    )
    # Sheet-metal stove chimney pipe rising behind stove
    add_cylinder(bm, (sx, sy + 0.19, 0.96), 0.048, 0.048, 1.05, segments=14, mat_idx=0)
    add_cylinder(
        bm,
        (sx, sy + 0.10, 0.48),
        0.045,
        0.045,
        0.18,
        segments=12,
        rot_deg=(90.0, 0.0, 0.0),
        mat_idx=0,
    )
    add_cylinder(bm, (sx, sy + 0.19, 1.50), 0.085, 0.025, 0.08, segments=14, mat_idx=0)

    # 2. Neatly stacked cylindrical honeycomb coal briquettes (蜂窝煤垛, 4x2x3 stack!)
    base_cx, base_cy = -0.02, 0.12
    for ix in range(4):
        for iy in range(2):
            max_z = 3 if ix < 3 else 2
            for iz in range(max_z):
                bx = base_cx + ix * 0.138
                by = base_cy + iy * 0.138
                bz = 0.048 + iz * 0.098
                add_cylinder(bm, (bx, by, bz), 0.064, 0.064, 0.094, segments=12, mat_idx=1)

    # 3. Glazed terracotta pickle jar (咸菜坛子) with lid & wooden washbasin stand
    jx, jy = 0.68, 0.16
    add_lathe(
        bm,
        [
            (0.115, 0.0),
            (0.165, 0.12),
            (0.185, 0.28),
            (0.155, 0.42),
            (0.105, 0.49),
            (0.125, 0.52),
            (0.085, 0.56),
        ],
        segments=18,
        center=(jx, jy, 0.0),
        close_bottom=True,
        close_top=True,
        mat_idx=4,
    )

    # Vintage wooden washstand holding a white enamel washbasin (x = 0.24, y = -0.26)
    wx, wy = 0.24, -0.26
    for lx in (-0.15, 0.15):
        for ly in (-0.15, 0.15):
            add_box_bottom(bm, wx + lx, wy + ly, 0.0, 0.032, 0.032, 0.58, mat_idx=2)
    add_box_bottom(bm, wx, wy, 0.55, 0.34, 0.34, 0.03, mat_idx=2)
    add_box_bottom(bm, wx, wy, 0.20, 0.30, 0.30, 0.024, mat_idx=2)
    add_lathe(
        bm,
        [(0.12, 0.58), (0.17, 0.65), (0.195, 0.68), (0.205, 0.685)],
        segments=20,
        center=(wx, wy, 0.0),
        close_bottom=True,
        mat_idx=3,
    )

    # Leaning bamboo broom against right side
    add_cylinder(
        bm,
        (0.86, 0.22, 0.64),
        0.013,
        0.012,
        1.18,
        segments=8,
        rot_deg=(0.0, -14.0, 12.0),
        mat_idx=2,
    )
    add_box(
        bm,
        (0.76, 0.20, 0.15),
        (0.26, 0.07, 0.32),
        rot_deg=(0.0, -14.0, 12.0),
        bevel=0.01,
        mat_idx=2,
    )

    return build_mesh_object(
        ASSET_ID,
        bm,
        [
            "SLOT_METAL_IRON",
            "SLOT_CHALKBOARD",
            "SLOT_WOOD_DESK",
            "SLOT_WALL_PLASTER",
            "SLOT_BRICK_RED",
            "SLOT_FABRIC_CURTAIN",
        ],
        uv_scale=1.4,
    )


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
