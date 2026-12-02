"""Standalone asset builder: env_alley_courtyard_house (12.00 x 9.40 x 5.65 m).

Richly detailed 1980s Chinese mountain-county single-story red-brick courtyard house
(老县城瓦房平房院落): sealed brick gable ends, corrugated clay-tile pitched roof,
timber porch rafters & knee-braces, porch bulkhead lamp, glazed earthenware water/pickle
vats with wood lids, stacked honeycomb coal briquettes in the side lean-to, wrought-iron
window bars, bamboo laundry pole with sculpted 3D shirt & draped quilt, hanging dried
red chili & corn strings, domed bamboo birdcage, & botanical potted geraniums.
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
    add_sphere,
    build_mesh_object,
    run_build_and_save,
)
from scenes.vintage_old_school.assets._town_detail_utils import (  # noqa: E402
    add_bamboo_birdcage,
    add_botanical_flowerpot,
    add_enamel_washbasin,
    add_hanging_chili_or_corn_string,
    add_sculpted_draped_quilt,
    add_sculpted_shirt,
    add_sculpted_trousers,
    add_slatted_wood_crate,
)

ASSET_ID = "env_alley_courtyard_house"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    # Keep material slot 4 as SLOT_ROOF_TILE (rebound to HeroMat_ClayRoofTiles in lookdev!)
    # 0 = SLOT_BRICK_RED, 1 = SLOT_CONCRETE_AGED, 2 = SLOT_DADO_GREEN, 3 = SLOT_CHALKBOARD,
    # 4 = SLOT_ROOF_TILE, 5 = SLOT_WOOD_DESK, 6 = SLOT_WALL_PLASTER, 7 = SLOT_METAL_IRON
    # Appended living-detail slots 8..13:
    # 8 = laundry_sky_blue_mat, 9 = laundry_floral_coral_mat, 10 = laundry_cream_linen_mat,
    # 11 = terracotta_pot_mat, 12 = balcony_foliage_mat, 13 = blossom_gold_red_mat
    bm = bmesh.new()
    wx, dy = 11.50, 8.20
    wall_h = 3.40
    roof_h = 1.85

    # 1. Concrete plinth + red-brick house body + concrete eaves cornice + sealed gables
    add_box_bottom(bm, 0.0, 0.0, 0.0, wx + 0.18, dy + 0.18, 0.42, bevel=0.008, mat_idx=1)
    add_box_bottom(bm, 0.0, 0.0, 0.42, wx, dy, wall_h - 0.42, mat_idx=0)
    add_box_bottom(bm, 0.0, 0.0, wall_h - 0.18, wx + 0.14, dy + 0.14, 0.18, bevel=0.006, mat_idx=1)

    for sx in (-1.0, 1.0):
        gx = sx * (wx * 0.5 - 0.12)
        for gi in range(6):
            frac = (gi + 0.5) / 6.0
            gw = dy * (1.0 - frac * 0.94)
            gz = wall_h + gi * (roof_h / 6.0)
            add_box_bottom(bm, gx, 0.0, gz, 0.24, gw, roof_h / 6.0 + 0.04, mat_idx=0)

    # 2. Front & back windows: recessed interior + curtains behind reflective glass + shutters
    for side_y in (-1.0, 1.0):
        fy = side_y * (dy * 0.5)
        for idx_w, bx in enumerate((-3.6, -1.35, 1.65, 3.85)):
            add_box_bottom(
                bm, bx, fy + side_y * 0.06, 0.95, 1.46, 0.14, 0.09, bevel=0.004, mat_idx=1
            )
            add_box_bottom(
                bm, bx, fy + side_y * 0.05, 2.36, 1.50, 0.10, 0.11, bevel=0.004, mat_idx=1
            )
            room_m = 15 if (idx_w == 2 and side_y > 0) else 14
            add_box_bottom(bm, bx, fy + side_y * 0.008, 1.04, 1.26, 0.008, 1.32, mat_idx=room_m)
            # Subtle cream interior curtain edges behind reflective transparent glass
            if side_y > 0.0:
                for c_s in (-0.42, 0.42):
                    add_box_bottom(
                        bm, bx + c_s, fy + side_y * 0.016, 1.06, 0.34, 0.006, 1.26, mat_idx=10
                    )
            add_box_bottom(bm, bx, fy + side_y * 0.026, 1.04, 1.26, 0.006, 1.32, mat_idx=3)
            for dx_m in (-0.61, 0.0, 0.61):
                add_box_bottom(
                    bm, bx + dx_m, fy + side_y * 0.040, 1.04, 0.04, 0.04, 1.32, mat_idx=2
                )
            add_box_bottom(bm, bx, fy + side_y * 0.040, 1.68, 1.26, 0.04, 0.04, mat_idx=2)
            # Front (+Y) louvered wooden shutters & iron security window bars
            if side_y > 0.0:
                for bi in (-0.42, -0.14, 0.14, 0.42):
                    add_cylinder(
                        bm, (bx + bi, fy + 0.06, 1.70), 0.008, 0.008, 1.28, segments=6, mat_idx=7
                    )
                for sh_s in (-1.0, 1.0):
                    add_box_bottom(
                        bm,
                        bx + sh_s * 0.84,
                        fy + side_y * 0.06,
                        1.04,
                        0.36,
                        0.035,
                        1.30,
                        rot_deg=(0.0, 0.0, sh_s * -10.0),
                        bevel=0.003,
                        mat_idx=5,
                    )
        # Twin recessed-panel wooden doors with stepped brick jambs, Spring Festival couplets,
        # iron center slide-latch, brass ring knockers & glazed transom
        if side_y > 0.0:
            for d_sx in (-0.64, 0.64):
                add_box_bottom(
                    bm, 0.15 + d_sx, fy + 0.06, 0.18, 0.16, 0.14, 2.16, bevel=0.004, mat_idx=0
                )
                # Vivid crimson Spring Festival paper couplet strip (`春联`) along jamb face
                add_box_bottom(
                    bm, 0.15 + d_sx, fy + 0.132, 0.48, 0.105, 0.008, 1.48, bevel=0.002, mat_idx=18
                )
            add_box_bottom(bm, 0.15, fy + 0.07, 2.34, 1.48, 0.16, 0.12, bevel=0.005, mat_idx=1)
            # Horizontal New Year lintel scroll (`横批`)
            add_box_bottom(bm, 0.15, fy + 0.152, 2.36, 0.68, 0.008, 0.10, bevel=0.002, mat_idx=18)
            add_box_bottom(bm, 0.15, fy + 0.34, 0.0, 1.42, 0.62, 0.18, bevel=0.006, mat_idx=1)
            for leaf_x in (-0.13, 0.43):
                add_box_bottom(
                    bm, leaf_x, fy + 0.03, 0.18, 0.54, 0.050, 1.80, bevel=0.004, mat_idx=5
                )
                # Perimeter timber panel rails & stiles creating recessed carved-door relief
                for rz in (0.20, 0.88, 1.86):
                    add_box_bottom(bm, leaf_x, fy + 0.056, rz, 0.52, 0.016, 0.10, mat_idx=5)
                for sx_off in (-0.22, 0.22):
                    add_box_bottom(
                        bm, leaf_x + sx_off, fy + 0.056, 0.20, 0.075, 0.016, 1.76, mat_idx=5
                    )
                # Rotated crimson diamond "福" square plaque on upper door panel
                add_box(
                    bm,
                    (leaf_x, fy + 0.062, 1.54),
                    (0.15, 0.006, 0.15),
                    rot_deg=(0.0, 45.0, 0.0),
                    mat_idx=18,
                )
                # Brass backplate & ring knocker
                kx = leaf_x + (0.14 if leaf_x < 0.15 else -0.14)
                add_cylinder(
                    bm,
                    (kx, fy + 0.064, 1.08),
                    0.028,
                    0.028,
                    0.014,
                    segments=10,
                    rot_deg=(90.0, 0.0, 0.0),
                    mat_idx=17,
                )
                add_sphere(
                    bm, (kx, fy + 0.082, 1.05), 0.022, u_segments=8, v_segments=6, mat_idx=17
                )
            # Center wrought-iron vertical slide-latch & padlock staple between door leaves
            add_box_bottom(bm, 0.15, fy + 0.066, 0.96, 0.08, 0.024, 0.036, mat_idx=7)
            add_box_bottom(bm, 0.15, fy + 0.04, 1.98, 1.12, 0.06, 0.045, mat_idx=5)
            add_box_bottom(bm, 0.15, fy + 0.008, 2.025, 1.10, 0.008, 0.30, mat_idx=15)
            add_box_bottom(bm, 0.15, fy + 0.028, 2.025, 1.10, 0.006, 0.30, mat_idx=3)
            for tm_x in (-0.22, 0.15, 0.52):
                add_box_bottom(bm, tm_x, fy + 0.038, 2.025, 0.035, 0.04, 0.30, mat_idx=2)
        else:
            add_box_bottom(
                bm, 0.15, fy + side_y * 0.03, 0.14, 1.12, 0.06, 2.18, bevel=0.004, mat_idx=5
            )
            add_box_bottom(
                bm, 0.15, fy + side_y * 0.34, 0.0, 1.42, 0.62, 0.18, bevel=0.006, mat_idx=1
            )

    # Front (+Y) timber porch awning with rafters, knee-braces, porch lamp & living clutter
    fy_pos = dy * 0.5
    add_box(
        bm, (0.15, fy_pos + 0.62, 2.74), (4.60, 1.32, 0.07), rot_deg=(14.0, 0.0, 0.0), mat_idx=4
    )
    add_box_bottom(bm, 0.15, fy_pos + 1.16, 2.52, 4.46, 0.09, 0.10, mat_idx=5)
    for raf_x in (-1.95, -1.10, -0.25, 0.60, 1.45, 2.25):
        add_box(
            bm,
            (raf_x, fy_pos + 0.60, 2.68),
            (0.06, 1.26, 0.07),
            rot_deg=(14.0, 0.0, 0.0),
            mat_idx=5,
        )
    for post_x in (-1.95, 2.25):
        add_cylinder(bm, (post_x, fy_pos + 1.16, 1.32), 0.065, 0.058, 2.52, segments=10, mat_idx=5)
        add_box_bottom(bm, post_x, fy_pos + 1.16, 0.0, 0.24, 0.24, 0.18, bevel=0.005, mat_idx=1)
        # Angled timber knee-braces linking porch posts to tie beam
        add_box(
            bm,
            (post_x + (-0.24 if post_x > 0 else 0.24), fy_pos + 1.16, 2.34),
            (0.56, 0.06, 0.06),
            rot_deg=(0.0, 42.0 if post_x > 0 else -42.0, 0.0),
            mat_idx=5,
        )
    # Wall-mounted vintage porch bulkhead lamp above entry door + house number plaque
    add_cylinder(bm, (0.15, fy_pos + 0.06, 2.46), 0.11, 0.04, 0.05, segments=12, mat_idx=7)
    add_sphere(bm, (0.15, fy_pos + 0.07, 2.41), 0.045, u_segments=8, v_segments=6, mat_idx=16)
    add_box_bottom(bm, -0.58, fy_pos + 0.04, 1.92, 0.26, 0.02, 0.14, mat_idx=6)

    # Shaded porch living vignette: wooden folding stool, round tea table with teapot & red lantern
    st_x, st_y = 0.88, fy_pos + 0.72
    add_box_bottom(bm, st_x, st_y, 0.31, 0.30, 0.24, 0.030, rot_deg=(0.0, 0.0, -14.0), mat_idx=5)
    for lx_s in (-0.10, 0.10):
        for ly_s in (-0.08, 0.08):
            add_box_bottom(bm, st_x + lx_s, st_y + ly_s, 0.0, 0.028, 0.028, 0.31, mat_idx=5)
    tb_x, tb_y = 1.24, fy_pos + 0.72
    add_cylinder(bm, (tb_x, tb_y, 0.46), 0.24, 0.24, 0.032, segments=16, mat_idx=5)
    add_cylinder(bm, (tb_x, tb_y, 0.23), 0.032, 0.032, 0.45, segments=10, mat_idx=5)
    add_box_bottom(bm, tb_x, tb_y, 0.0, 0.34, 0.05, 0.035, mat_idx=5)
    add_box_bottom(bm, tb_x, tb_y, 0.0, 0.05, 0.34, 0.035, mat_idx=5)
    # Enamel teapot & teacup on round porch table
    add_lathe(
        bm,
        [(0.048, 0.476), (0.068, 0.525), (0.058, 0.585), (0.042, 0.595), (0.015, 0.610)],
        segments=12,
        center=(tb_x - 0.05, tb_y + 0.02, 0.0),
        close_bottom=True,
        close_top=True,
        mat_idx=10,
    )
    add_cylinder(
        bm, (tb_x + 0.08, tb_y - 0.04, 0.506), 0.028, 0.032, 0.060, segments=10, mat_idx=10
    )
    # Hanging red festive paper lantern suspended from front porch beam
    add_cylinder(bm, (0.95, fy_pos + 1.12, 2.46), 0.008, 0.008, 0.16, segments=6, mat_idx=7)
    add_sphere(bm, (0.95, fy_pos + 1.12, 2.28), 0.14, u_segments=14, v_segments=10, mat_idx=13)
    add_cylinder(bm, (0.95, fy_pos + 1.12, 2.40), 0.055, 0.055, 0.028, segments=12, mat_idx=5)
    add_cylinder(bm, (0.95, fy_pos + 1.12, 2.15), 0.055, 0.055, 0.028, segments=12, mat_idx=5)

    # Botanical flowerpots flanking doorstep + glazed earthenware water/pickle vats with lids!
    for idx_p, px in enumerate((-0.82, 1.05, 1.62)):
        add_botanical_flowerpot(
            bm,
            (px, fy_pos + 0.36, 0.0),
            0.13 if idx_p != 2 else 0.16,
            0.24 if idx_p != 2 else 0.28,
            11,
            12,
            mat_flower=13 if idx_p % 2 == 0 else 10,
            seed=idx_p * 7 + 3,
        )
    for vx, vr, vh in ((-1.45, 0.24, 0.56), (-1.92, 0.19, 0.44)):
        add_lathe(
            bm,
            [(vr * 0.78, 0.0), (vr, vh * 0.58), (vr * 0.88, vh), (vr * 0.72, vh)],
            segments=14,
            center=(vx, fy_pos + 0.40, 0.0),
            close_bottom=True,
            close_top=True,
            mat_idx=11,
        )
        add_cylinder(
            bm, (vx, fy_pos + 0.40, vh + 0.016), vr * 0.92, vr * 0.92, 0.028, segments=12, mat_idx=5
        )
    # Slatted wooden vegetable crate & enamel washbasin beside porch post
    add_slatted_wood_crate(bm, (1.88, fy_pos + 0.76, 0.0), (0.48, 0.36, 0.28), 5)
    add_enamel_washbasin(bm, (1.88, fy_pos + 0.76, 0.28), 0.17, 10, 9)

    # Dried red chili strings & domed bamboo birdcage suspended from front porch beam
    add_hanging_chili_or_corn_string(bm, (-1.65, fy_pos + 1.05, 2.52), 8, 13, 5, is_chili=True)
    add_hanging_chili_or_corn_string(bm, (-1.45, fy_pos + 1.05, 2.52), 7, 13, 5, is_chili=True)
    add_bamboo_birdcage(bm, (1.75, fy_pos + 1.08, 2.50), 5, 7)

    # Front-west bamboo laundry pole with sculpted 3D quilt, shirt & trousers
    pole_y = fy_pos + 0.52
    pole_z = 2.48
    for br_x in (-4.45, -2.75):
        add_box(
            bm,
            (br_x, fy_pos + 0.26, 2.42),
            (0.024, 0.54, 0.024),
            rot_deg=(12.0, 0.0, 0.0),
            mat_idx=7,
        )
    add_cylinder(
        bm,
        (-3.6, pole_y, pole_z),
        0.018,
        0.016,
        2.45,
        segments=8,
        rot_deg=(0.0, 90.0, 0.0),
        mat_idx=5,
    )
    add_sculpted_draped_quilt(
        bm, (-4.12, pole_y, pole_z), 0.86, 0.76, 1.0, 9, mat_trim=10, phase=0.3
    )
    add_sculpted_shirt(bm, (-3.40, pole_y, pole_z), 1.0, 8, 5, scale=0.94, phase=1.1)
    add_sculpted_trousers(bm, (-2.86, pole_y, pole_z), 1.0, 2, 5, scale=0.92, phase=0.7)

    # Small brick & plank coal-storage lean-to against right (+X) gable wall + briquette stack
    coal_x = wx * 0.5 + 0.42
    add_box_bottom(bm, coal_x, 1.4, 0.0, 0.85, 2.20, 0.96, bevel=0.006, mat_idx=0)
    add_box(
        bm, (wx * 0.5 + 0.46, 1.4, 1.14), (0.98, 2.30, 0.05), rot_deg=(0.0, 14.0, 0.0), mat_idx=5
    )
    for row_c in range(3):
        for ci in range(4):
            add_cylinder(
                bm,
                (coal_x + 0.12, 0.75 + ci * 0.24, 0.10 + row_c * 0.11),
                0.085,
                0.085,
                0.105,
                segments=10,
                mat_idx=3,
            )

    # 3. Double-pitched corrugated clay-tile roof + brick chimney + downspout + TV aerial
    roof_wx = wx + 0.85
    half_y = (dy + 1.0) * 0.5
    slope_len = math.hypot(half_y, roof_h)
    pitch_deg = math.degrees(math.atan2(roof_h, half_y))
    for side in (-1.0, 1.0):
        add_box(
            bm,
            (0.0, side * half_y * 0.5, wall_h + roof_h * 0.5),
            (roof_wx, slope_len + 0.12, 0.14),
            rot_deg=(-side * pitch_deg, 0.0, 0.0),
            bevel=0.01,
            mat_idx=4,
        )
        num_ribs = int(roof_wx / 0.42)
        for ri in range(num_ribs + 1):
            rx = -roof_wx * 0.5 + ri * (roof_wx / num_ribs)
            add_box(
                bm,
                (rx, side * half_y * 0.5, wall_h + roof_h * 0.5 + 0.075),
                (0.06, slope_len + 0.10, 0.055),
                rot_deg=(-side * pitch_deg, 0.0, 0.0),
                mat_idx=4,
            )
        # Exposed under-eave wooden rafter tails & galvanized eaves rainwater gutter
        for rfi in range(13):
            rfx = -wx * 0.5 + 0.35 + rfi * ((wx - 0.70) / 12)
            add_box(
                bm,
                (rfx, side * (dy * 0.5 + 0.24), wall_h - 0.04),
                (0.055, 0.50, 0.075),
                rot_deg=(-side * pitch_deg, 0.0, 0.0),
                mat_idx=5,
            )
        add_box_bottom(
            bm,
            0.0,
            side * (dy * 0.5 + 0.44),
            wall_h - 0.14,
            roof_wx - 0.08,
            0.10,
            0.09,
            bevel=0.004,
            mat_idx=7,
        )
    for sx_g in (-1.0, 1.0):
        for side in (-1.0, 1.0):
            add_box(
                bm,
                (sx_g * (wx * 0.5 + 0.32), side * half_y * 0.5, wall_h + roof_h * 0.5 - 0.02),
                (0.14, slope_len + 0.16, 0.18),
                rot_deg=(-side * pitch_deg, 0.0, 0.0),
                bevel=0.006,
                mat_idx=1,
            )
    add_box_bottom(
        bm, 0.0, 0.0, wall_h + roof_h - 0.05, roof_wx + 0.06, 0.24, 0.20, bevel=0.02, mat_idx=4
    )
    # Pitched brick-and-wood attic dormer vent (`阁楼气窗`) on rear/north slope + spare roof tiles
    dm_x, dm_y, dm_z = -0.8, 1.25, wall_h + 0.95
    add_box_bottom(bm, dm_x, dm_y - 0.10, dm_z - 0.15, 0.96, 0.88, 0.78, mat_idx=0)
    add_box_bottom(bm, dm_x, dm_y + 0.35, dm_z + 0.05, 0.76, 0.04, 0.50, mat_idx=5)
    for d_sl in range(4):
        add_box(
            bm,
            (dm_x, dm_y + 0.37, dm_z + 0.12 + d_sl * 0.10),
            (0.70, 0.04, 0.022),
            rot_deg=(28.0, 0.0, 0.0),
            mat_idx=5,
        )
    for d_sx in (-1.0, 1.0):
        add_box(
            bm,
            (dm_x + d_sx * 0.28, dm_y - 0.06, dm_z + 0.72),
            (0.60, 1.02, 0.065),
            rot_deg=(0.0, d_sx * 24.0, 0.0),
            mat_idx=4,
        )
    # Spare curved clay roof tiles stacked leaning against -X gable base
    for ti in range(5):
        add_box(
            bm,
            (-wx * 0.5 - 0.12 - ti * 0.045, -0.60, 0.22),
            (0.032, 0.36, 0.44),
            rot_deg=(0.0, -14.0, 0.0),
            mat_idx=4,
        )
    add_box_bottom(bm, 3.4, -1.2, wall_h + 0.5, 0.55, 0.55, 1.85, mat_idx=0)
    add_box_bottom(bm, 3.4, -1.2, wall_h + 2.35, 0.68, 0.68, 0.10, bevel=0.01, mat_idx=1)

    for sx in (-1.0, 1.0):
        add_cylinder(
            bm,
            (sx * (wx * 0.5 + 0.06), fy_pos - 0.14, wall_h * 0.5),
            0.042,
            0.042,
            wall_h,
            segments=8,
            mat_idx=7,
        )
    az_base = wall_h + roof_h - 0.10
    add_cylinder(bm, (-2.6, 0.25, az_base + 0.95), 0.020, 0.016, 1.90, segments=8, mat_idx=7)
    add_cylinder(
        bm,
        (-2.6, 0.25, az_base + 1.80),
        0.012,
        0.012,
        1.18,
        segments=8,
        rot_deg=(0.0, 90.0, 0.0),
        mat_idx=7,
    )
    for ex_off in (-0.42, -0.14, 0.14, 0.42):
        add_box_bottom(bm, -2.6 + ex_off, 0.25, az_base + 1.79, 0.015, 0.68, 0.015, mat_idx=7)

    return build_mesh_object(
        ASSET_ID,
        bm,
        [
            "SLOT_BRICK_RED",
            "SLOT_CONCRETE_AGED",
            "SLOT_DADO_GREEN",
            "SLOT_CHALKBOARD",
            "SLOT_ROOF_TILE",
            "SLOT_WOOD_DESK",
            "SLOT_WALL_PLASTER",
            "SLOT_METAL_IRON",
            "SLOT_FABRIC_CURTAIN",
            "SLOT_BRICK_RED",
            "SLOT_WALL_PLASTER",
            "SLOT_BRICK_RED",
            "SLOT_FOLIAGE_LEAF",
            "SLOT_BRICK_RED",
            "SLOT_CHALKBOARD",
            "SLOT_WALL_PLASTER",
            "SLOT_WALL_PLASTER",
            "SLOT_METAL_IRON",
            "SLOT_BRICK_RED",
        ],
        uv_scale=0.5,
    )


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
