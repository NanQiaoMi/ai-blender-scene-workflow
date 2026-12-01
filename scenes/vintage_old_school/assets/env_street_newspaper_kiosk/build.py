"""Standalone asset builder: env_street_newspaper_kiosk (2.95 x 2.05 x 2.68 m).

Richly detailed 1980s Chinese sidewalk newsstand & book kiosk (`人民报刊亭`) paired with
an iconic cylindrical China Post green mailbox (`邮筒`): paneled green wooden wainscoting,
striped overhanging rain awning with steel struts, stepped front & side newspaper/magazine
display racks filled with folded newspapers & colorful magazines/comics (`连环画`),
interior counter with table radio, glowing ceiling lamp bulb, outside folding wooden stool,
& dedicated child signboard `env_street_newspaper_kiosk_Sign` for `newspaper_kiosk_decal.png`.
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
    add_lathe,
    add_sphere,
    build_mesh_object,
    run_build_and_save,
)

ASSET_ID = "env_street_newspaper_kiosk"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    # Material indices:
    # 0 = SLOT_DADO_GREEN (classic painted dark-green newsstand woodwork & China Post mailbox)
    # 1 = SLOT_WOOD_DESK (varnished counter shelf, stepped magazine racks, folding stool, radio)
    # 2 = SLOT_GLASS_CLEAR (wrap-around display glass windows)
    # 3 = SLOT_WALL_PLASTER (folded newspapers, cream awning stripes, warm bulb glow)
    # 4 = SLOT_BRICK_RED (red magazine covers, red awning stripes, China Post red stripe)
    # 5 = SLOT_METAL_IRON (awning brackets, brass press-bars, window tracks, mail-slot hood)
    bm = bmesh.new()

    # 1. Molded concrete curb pad + green paneled kiosk base (x centered at -0.28)
    kx = -0.28
    add_box_bottom(bm, kx, 0.0, 0.0, 2.26, 1.72, 0.07, bevel=0.006, mat_idx=5)
    add_box_bottom(bm, kx, 0.0, 0.07, 2.16, 1.62, 0.88, bevel=0.008, mat_idx=0)
    # Decorative recessed wainscoting panels on street-facing (+Y) & side (-X) walls
    for mx in (kx - 0.56, kx + 0.56):
        add_box_bottom(bm, mx, 0.815, 0.19, 0.86, 0.028, 0.62, bevel=0.004, mat_idx=0)
    add_box_bottom(bm, kx - 1.085, 0.0, 0.19, 0.028, 1.24, 0.62, bevel=0.004, mat_idx=0)
    # Iconic China Post red waist stripe wrapping kiosk base
    add_box_bottom(bm, kx, 0.0, 0.86, 2.19, 1.65, 0.06, mat_idx=4)

    # 2. Upper glazed booth, corner mullions, sliding pass-through window & warm interior bulb
    add_box_bottom(bm, kx, 0.0, 0.95, 2.08, 1.54, 1.26, mat_idx=2)
    for sx in (kx - 1.04, kx - 0.34, kx + 0.34, kx + 1.04):
        for sy in (-0.77, 0.77):
            add_box_bottom(bm, sx, sy, 0.95, 0.075, 0.075, 1.26, mat_idx=0)
    # Interior warm pendant bulb + vintage wooden table radio on inner counter
    add_cylinder(bm, (kx, 0.0, 2.08), 0.010, 0.010, 0.24, segments=8, mat_idx=5)
    add_sphere(bm, (kx, 0.0, 1.93), 0.048, u_segments=10, v_segments=8, mat_idx=3)
    add_box_bottom(bm, kx + 0.55, 0.22, 0.96, 0.32, 0.16, 0.20, bevel=0.005, mat_idx=1)
    add_box_bottom(bm, kx + 0.55, 0.305, 1.02, 0.24, 0.015, 0.09, mat_idx=3)

    # 3. Protruding wooden street counter shelf + stepped newspaper/magazine racks!
    add_box_bottom(bm, kx, 0.92, 0.91, 2.12, 0.34, 0.055, bevel=0.005, mat_idx=1)
    # Stepped wooden display rack on front lower wall & side (-X) holding magazines/comics
    for tier_i, (ty, tz) in enumerate(((0.94, 0.34), (0.88, 0.62))):
        add_box_bottom(bm, kx, ty, tz, 1.88, 0.14, 0.032, mat_idx=1)
        add_box_bottom(bm, kx, ty + 0.065, tz + 0.06, 1.88, 0.018, 0.06, mat_idx=5)
        # 6 colorful angled magazines/comics per tier!
        for mi in range(6):
            mx = kx - 0.76 + mi * 0.305
            m_mat = (3, 4, 1, 3, 4, 0)[(mi + tier_i) % 6]
            add_box(
                bm,
                (mx, ty - 0.01, tz + 0.15),
                (0.22, 0.018, 0.28),
                rot_deg=(-14.0, 0.0, 0.0),
                mat_idx=m_mat,
            )

    # Side (-X) hanging comic/magazine display wire rack (`连环画架`)
    for row_z in (1.18, 1.56):
        add_box_bottom(bm, kx - 1.12, 0.0, row_z, 0.03, 1.24, 0.02, mat_idx=5)
        for ci in range(4):
            cy = -0.44 + ci * 0.295
            add_box_bottom(
                bm, kx - 1.13, cy, row_z - 0.24, 0.018, 0.22, 0.26, mat_idx=4 if ci % 2 == 0 else 3
            )

    # Folded newspaper stacks + brass paperweight rods on the front counter shelf
    for nx, rot_z, m_top in (
        (kx - 0.66, 5.0, 3),
        (kx - 0.18, -4.0, 3),
        (kx + 0.32, 3.0, 4),
        (kx + 0.74, -7.0, 3),
    ):
        for stack_i in range(5):
            add_box_bottom(
                bm,
                nx,
                0.93,
                0.968 + stack_i * 0.017,
                0.34,
                0.24,
                0.014,
                rot_deg=(0.0, 0.0, rot_z + stack_i * 2.0),
                mat_idx=m_top if stack_i == 4 else 3,
            )

    # Interior display board + hanging magazines clipped behind glass
    add_box_bottom(bm, kx, -0.35, 1.32, 1.80, 0.04, 0.68, mat_idx=1)
    for mi in range(5):
        mx = kx - 0.72 + mi * 0.36
        add_box_bottom(bm, mx, -0.31, 1.42, 0.28, 0.022, 0.42, mat_idx=4 if mi % 2 == 0 else 3)

    # 4. Overhanging sloped kiosk roof + striped front sunshade awning + steel support struts
    add_box(
        bm, (kx, 0.08, 2.34), (2.56, 2.15, 0.09), rot_deg=(7.0, 0.0, 0.0), bevel=0.01, mat_idx=0
    )
    # Striped front rain-visor extension over the street counter (+Y = +0.85 .. +1.42)
    for si in range(9):
        sx = kx - 1.04 + si * 0.26
        add_box(
            bm,
            (sx, 1.16, 2.14),
            (0.258, 0.68, 0.022),
            rot_deg=(24.0, 0.0, 0.0),
            mat_idx=4 if si % 2 == 0 else 3,
        )
        add_box_bottom(bm, sx, 1.46, 1.92, 0.255, 0.014, 0.11, mat_idx=4 if si % 2 == 0 else 3)
    for bx in (kx - 0.98, kx + 0.98):
        add_box(bm, (bx, 1.06, 1.88), (0.024, 0.64, 0.024), rot_deg=(-32.0, 0.0, 0.0), mat_idx=5)

    # Small folding wooden stool sitting outside kiosk left corner
    stx, sty = kx - 1.38, 0.56
    add_box_bottom(
        bm, stx, sty, 0.36, 0.30, 0.24, 0.028, rot_deg=(0.0, 0.0, 18.0), bevel=0.004, mat_idx=1
    )
    for lx in (-0.10, 0.10):
        for ly in (-0.08, 0.08):
            add_box_bottom(bm, stx + lx, sty + ly, 0.0, 0.028, 0.028, 0.36, mat_idx=1)

    # 5. Upgraded vintage Chinese green cylindrical postbox (中国邮政 邮筒) at x = +1.18
    px, py = 1.18, 0.12
    add_cylinder(bm, (px, py, 0.06), 0.24, 0.23, 0.12, segments=20, mat_idx=0)
    add_cylinder(bm, (px, py, 0.64), 0.195, 0.195, 1.08, segments=20, mat_idx=0)
    for rz, m_band in ((0.44, 0), (0.88, 3), (1.16, 0)):
        add_cylinder(bm, (px, py, rz), 0.208, 0.208, 0.036, segments=20, mat_idx=m_band)
    # Angled rain-hood mail slot & hinged pickup door on street-facing (+Y) side
    add_box(bm, (px, py + 0.19, 1.01), (0.21, 0.07, 0.055), rot_deg=(-24.0, 0.0, 0.0), mat_idx=5)
    add_box_bottom(bm, px, py + 0.19, 0.50, 0.19, 0.032, 0.28, bevel=0.004, mat_idx=0)
    add_lathe(
        bm,
        [(0.23, 1.18), (0.22, 1.26), (0.145, 1.34), (0.04, 1.38)],
        segments=20,
        center=(px, py, 0.0),
        close_top=True,
        mat_idx=0,
    )

    kiosk_obj = build_mesh_object(
        ASSET_ID,
        bm,
        [
            "SLOT_DADO_GREEN",
            "SLOT_WOOD_DESK",
            "SLOT_GLASS_CLEAR",
            "SLOT_WALL_PLASTER",
            "SLOT_BRICK_RED",
            "SLOT_METAL_IRON",
        ],
        uv_scale=1.0,
    )

    # Dedicated child signboard plaque proud of front (+Y) roof fascia (`newspaper_kiosk_decal.png`)
    bm_sign = bmesh.new()
    add_box_bottom(bm_sign, kx, 1.18, 2.30, 2.28, 0.055, 0.44, bevel=0.005, mat_idx=0)
    sign_obj = build_mesh_object(f"{ASSET_ID}_Sign", bm_sign, ["SLOT_DADO_GREEN"], uv_scale=1.0)
    sign_obj.parent = kiosk_obj
    return kiosk_obj


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
