"""Standalone asset builder: env_vintage_apartment_block (18.00 x 8.80 x 14.80 m).

Richly detailed 1980s-1990s Chinese county-town 4-story mixed residential-commercial
brick & stucco apartment block (老县城沿街红砖商住楼/家属楼):
- Ground-floor streetfront shops (corrugated awnings, hanging enamel lamps, shuttered
  shop doors, crates, stools, & commercial signboard `env_vintage_apartment_block_Sign`);
- Stairwell unit entrance with residents' multi-slot mailbox bank, steel meter cabinet,
  & concrete entrance canopy;
- Sculpted upper-floor concrete balconies with corbels, decorative wrought-iron railings,
  corrugated balcony rain awnings, sculpted 3D hanging shirts/trousers/quilts on bamboo
  poles, botanical flowerpots with blossoms, enamel washbasins, slatted crates, dried
  chili strings & hanging bamboo birdcages;
- Protruding window burglar flower racks (`防盗窗花架`) with sloped hoods & flowerpots,
  interior curtain hints behind mullioned glass, exhaust flues & downspouts;
- Rooftop clay-tile roof, terracotta chimney pots, steel-ladder concrete water tank,
  wooden rooftop pigeon coop (`鸽子笼`), & 4 fishbone Yagi TV antennas.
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

ASSET_ID = "env_vintage_apartment_block"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    # Material indices (keep 0..6 identical to prior contract so lookdev roof_tile_mat[6] works):
    # 0 = SLOT_BRICK_RED (red brick masonry & chimneys)
    # 1 = SLOT_WALL_PLASTER (balcony cream stucco, plaster trim)
    # 2 = SLOT_CONCRETE_AGED (belt courses, plinth, concrete sills, rooftop water tank)
    # 3 = SLOT_DADO_GREEN (green window mullions, shop shutters, green enamel lamps)
    # 4 = SLOT_CHALKBOARD (dark recessed window glass)
    # 5 = SLOT_METAL_IRON (balcony railings, burglar cages, meter boxes, downspouts, TV antennas)
    # 6 = SLOT_WOOD_DESK (rebound in lookdev -> HeroMat_ClayRoofTiles for pitched roof & ribs!)
    # 7..14 = Rich living-detail materials bound in lookdev:
    # 7 = laundry_sky_blue_mat, 8 = laundry_floral_coral_mat, 9 = laundry_cream_linen_mat,
    # 10 = laundry_indigo_mat, 11 = terracotta_pot_mat, 12 = balcony_foliage_mat,
    # 13 = blossom_gold_red_mat (flowers/chilis), 14 = real SLOT_WOOD_DESK (poles/crates/cages)
    bm = bmesh.new()
    wx, dy = 18.00, 8.80
    floor_h = 3.05
    wall_h = floor_h * 4  # 12.20 m

    # 1. Foundation plinth + 4-story red-brick body + floor belt courses + corner pilasters
    add_box_bottom(bm, 0.0, 0.0, 0.0, wx + 0.24, dy + 0.24, 0.45, bevel=0.01, mat_idx=2)
    add_box_bottom(bm, 0.0, 0.0, 0.45, wx, dy, wall_h - 0.45, mat_idx=0)
    for f_i in range(1, 5):
        add_box_bottom(
            bm, 0.0, 0.0, f_i * floor_h - 0.10, wx + 0.18, dy + 0.18, 0.18, bevel=0.008, mat_idx=2
        )
    for px in (-wx * 0.5, wx * 0.5):
        for py in (-dy * 0.5, dy * 0.5):
            add_box_bottom(bm, px, py, 0.45, 0.36, 0.36, wall_h - 0.45, mat_idx=0)

    # 2. Front (+Y) & Back (-Y) facades: 5 residential/commercial bays per floor
    bay_xs = (-6.8, -3.4, 0.0, 3.4, 6.8)
    for side_y in (-1.0, 1.0):
        fy = side_y * (dy * 0.5)
        for f_i in range(4):
            fz = f_i * floor_h
            for bi, bx in enumerate(bay_xs):
                if bi == 2 and f_i == 0:
                    # Stairwell entrance: canopy, steps, security door, meters & mailboxes
                    add_box_bottom(
                        bm, bx, fy + side_y * 0.55, 0.0, 2.35, 1.15, 0.22, bevel=0.008, mat_idx=2
                    )
                    for psx in (-0.98, 0.98):
                        add_box_bottom(
                            bm, bx + psx, fy + side_y * 0.92, 0.22, 0.34, 0.34, 2.48, mat_idx=0
                        )
                    add_box_bottom(
                        bm, bx, fy + side_y * 0.56, 2.70, 2.55, 1.18, 0.16, bevel=0.008, mat_idx=2
                    )
                    # Caged stairwell entrance porch lamp under concrete canopy soffit
                    add_cylinder(
                        bm, (bx, fy + side_y * 0.56, 2.66), 0.10, 0.04, 0.06, segments=10, mat_idx=5
                    )
                    add_sphere(
                        bm,
                        (bx, fy + side_y * 0.56, 2.58),
                        0.042,
                        u_segments=8,
                        v_segments=6,
                        mat_idx=17,
                    )
                    # Steel entry door + upper glazed peep-panel + warm-lit glazed transom window
                    add_box_bottom(bm, bx, fy + side_y * 0.03, 0.22, 1.32, 0.06, 1.88, mat_idx=5)
                    add_box_bottom(bm, bx, fy + side_y * 0.008, 1.38, 0.72, 0.008, 0.60, mat_idx=16)
                    add_box_bottom(bm, bx, fy + side_y * 0.035, 1.38, 0.72, 0.006, 0.60, mat_idx=4)
                    for g_x in (-0.22, 0.0, 0.22):
                        add_box_bottom(
                            bm, bx + g_x, fy + side_y * 0.055, 1.38, 0.02, 0.02, 0.60, mat_idx=5
                        )
                    add_box_bottom(bm, bx, fy + side_y * 0.008, 2.12, 1.32, 0.008, 0.36, mat_idx=16)
                    add_box_bottom(bm, bx, fy + side_y * 0.035, 2.12, 1.32, 0.006, 0.36, mat_idx=4)
                    for t_x in (-0.64, -0.22, 0.22, 0.64):
                        add_box_bottom(
                            bm, bx + t_x, fy + side_y * 0.045, 2.12, 0.035, 0.045, 0.36, mat_idx=3
                        )
                    # Blue/cream unit-number plaque beside left canopy pier
                    add_box_bottom(
                        bm, bx - 0.98, fy + side_y * 1.10, 2.34, 0.28, 0.02, 0.20, mat_idx=7
                    )
                    add_box_bottom(
                        bm, bx - 0.98, fy + side_y * 1.11, 2.36, 0.22, 0.015, 0.14, mat_idx=9
                    )
                    # Small brick curb & doorstep wooden stool beside stairwell steps
                    add_box_bottom(
                        bm,
                        bx + 1.42,
                        fy + side_y * 0.62,
                        0.0,
                        0.42,
                        0.34,
                        0.14,
                        bevel=0.006,
                        mat_idx=2,
                    )
                    add_box_bottom(
                        bm, bx + 1.42, fy + side_y * 0.62, 0.38, 0.30, 0.24, 0.03, mat_idx=14
                    )
                    for sx_l in (-0.10, 0.10):
                        for sy_l in (-0.08, 0.08):
                            add_box_bottom(
                                bm,
                                bx + 1.42 + sx_l,
                                fy + side_y * 0.62 + sy_l,
                                0.14,
                                0.028,
                                0.028,
                                0.24,
                                mat_idx=14,
                            )
                    # Steel multi-household electric meter box & divided green mailbox bank
                    add_box_bottom(
                        bm,
                        bx + 1.48,
                        fy + side_y * 0.09,
                        1.42,
                        0.38,
                        0.14,
                        0.48,
                        bevel=0.006,
                        mat_idx=5,
                    )
                    add_cylinder(
                        bm,
                        (bx + 1.48, fy + side_y * 0.07, 2.42),
                        0.016,
                        0.016,
                        1.55,
                        segments=8,
                        mat_idx=5,
                    )
                    add_box_bottom(
                        bm,
                        bx - 1.48,
                        fy + side_y * 0.08,
                        1.32,
                        0.42,
                        0.12,
                        0.52,
                        bevel=0.004,
                        mat_idx=3,
                    )
                    for mb_z in (1.49, 1.66):
                        add_box_bottom(
                            bm, bx - 1.48, fy + side_y * 0.14, mb_z, 0.36, 0.015, 0.02, mat_idx=5
                        )
                    continue

                if bi == 2:
                    # Central stairwell vertical glass bay + recessed backing + reflective glass
                    add_box_bottom(
                        bm,
                        bx,
                        fy + side_y * 0.06,
                        fz + 0.68,
                        1.52,
                        0.14,
                        0.09,
                        bevel=0.004,
                        mat_idx=2,
                    )
                    add_box_bottom(
                        bm,
                        bx,
                        fy + side_y * 0.06,
                        fz + 2.62,
                        1.56,
                        0.12,
                        0.10,
                        bevel=0.004,
                        mat_idx=2,
                    )
                    add_box_bottom(
                        bm,
                        bx,
                        fy + side_y * 0.008,
                        fz + 0.77,
                        1.35,
                        0.008,
                        1.85,
                        mat_idx=16 if f_i in (1, 2) else 15,
                    )
                    add_box_bottom(
                        bm, bx, fy + side_y * 0.028, fz + 0.77, 1.35, 0.006, 1.85, mat_idx=4
                    )
                    for dz_s in (0.77, 1.42, 2.02, 2.58):
                        add_box_bottom(
                            bm, bx, fy + side_y * 0.044, fz + dz_s, 1.35, 0.04, 0.05, mat_idx=3
                        )
                    continue

                if f_i == 0 and bi in (0, 4):
                    # Ground-floor streetfront commercial shopfronts (bays 0 & 4)
                    add_box_bottom(bm, bx, fy + side_y * 0.04, 0.22, 2.78, 0.09, 2.62, mat_idx=1)
                    add_box_bottom(bm, bx, fy + side_y * 0.008, 0.22, 2.28, 0.008, 2.15, mat_idx=16)
                    add_box_bottom(bm, bx, fy + side_y * 0.026, 0.22, 2.28, 0.006, 2.15, mat_idx=4)
                    for sx_d in (-1.08, -0.54, 0.0, 0.54, 1.08):
                        add_box_bottom(
                            bm, bx + sx_d, fy + side_y * 0.05, 0.22, 0.05, 0.06, 2.15, mat_idx=3
                        )
                    add_box_bottom(bm, bx, fy + side_y * 0.05, 1.12, 2.28, 0.06, 0.05, mat_idx=3)
                    add_box_bottom(
                        bm, bx, fy + side_y * 0.36, 0.0, 2.60, 0.68, 0.22, bevel=0.008, mat_idx=2
                    )
                    # Ribbed corrugated metal rain awning + struts + hanging green enamel porch lamp
                    add_box(
                        bm,
                        (bx, fy + side_y * 0.56, 2.50),
                        (2.86, 1.12, 0.045),
                        rot_deg=(side_y * 15.0, 0.0, 0.0),
                        bevel=0.005,
                        mat_idx=5,
                    )
                    for rib_i in range(-6, 7):
                        add_box(
                            bm,
                            (bx + rib_i * 0.22, fy + side_y * 0.56, 2.53),
                            (0.032, 1.10, 0.024),
                            rot_deg=(side_y * 15.0, 0.0, 0.0),
                            mat_idx=5,
                        )
                    for st_x in (-1.28, 1.28):
                        add_box(
                            bm,
                            (bx + st_x, fy + side_y * 0.44, 2.16),
                            (0.032, 0.85, 0.032),
                            rot_deg=(-side_y * 36.0, 0.0, 0.0),
                            mat_idx=5,
                        )
                    # Hanging enamel shopfront bulb & shade under awning
                    add_cylinder(
                        bm, (bx, fy + side_y * 0.52, 2.34), 0.01, 0.01, 0.18, segments=6, mat_idx=5
                    )
                    add_cylinder(
                        bm,
                        (bx, fy + side_y * 0.52, 2.24),
                        0.13,
                        0.03,
                        0.06,
                        segments=12,
                        mat_idx=3,
                    )
                    add_sphere(
                        bm,
                        (bx, fy + side_y * 0.52, 2.20),
                        0.042,
                        u_segments=8,
                        v_segments=6,
                        mat_idx=17,
                    )
                    # Shopfront sidewalk props: slatted produce crate & potted flower
                    add_slatted_wood_crate(
                        bm, (bx + 1.15, fy + side_y * 0.48, 0.22), (0.42, 0.32, 0.26), 14
                    )
                    add_botanical_flowerpot(
                        bm,
                        (bx - 1.42, fy + side_y * 0.42, 0.0),
                        0.16,
                        0.26,
                        11,
                        12,
                        mat_flower=13,
                        seed=bi + int(side_y + 2),
                    )
                    continue

                if bi in (0, 4) and f_i >= 1:
                    # Protruding balcony with corbels, decorative iron rail & rain awning
                    bal_y = fy + side_y * 0.52
                    add_box_bottom(bm, bx, bal_y, fz, 2.65, 1.10, 0.14, bevel=0.008, mat_idx=2)
                    # Underside concrete corbel brackets supporting balcony cantilever
                    for c_x in (-1.05, 1.05):
                        add_box_bottom(
                            bm,
                            bx + c_x,
                            fy + side_y * 0.34,
                            fz - 0.18,
                            0.14,
                            0.68,
                            0.18,
                            bevel=0.005,
                            mat_idx=2,
                        )
                    # Cream stucco low parapet + side wing walls + ornamental wrought-iron rail
                    add_box_bottom(
                        bm, bx, bal_y + side_y * 0.49, fz + 0.14, 2.65, 0.12, 0.56, mat_idx=1
                    )
                    add_box_bottom(
                        bm, bx, bal_y + side_y * 0.49, fz + 1.02, 2.65, 0.06, 0.05, mat_idx=5
                    )
                    for sx in (-1.26, 1.26):
                        add_box_bottom(bm, bx + sx, bal_y, fz + 0.14, 0.12, 1.06, 0.92, mat_idx=1)
                    for p in range(-5, 6):
                        add_box_bottom(
                            bm,
                            bx + p * 0.23,
                            bal_y + side_y * 0.49,
                            fz + 0.70,
                            0.022,
                            0.022,
                            0.32,
                            mat_idx=5,
                        )
                    # Ornamental diamond iron motifs between balusters
                    for ri in range(-2, 3):
                        add_box(
                            bm,
                            (bx + ri * 0.46, bal_y + side_y * 0.49, fz + 0.86),
                            (0.11, 0.018, 0.11),
                            rot_deg=(0.0, 45.0, 0.0),
                            mat_idx=5,
                        )

                    # Sloped corrugated balcony rain awning on top floor & alternate lower balconies
                    has_awning = (f_i == 3) or ((f_i + bi) % 2 == 0)
                    if has_awning:
                        add_box(
                            bm,
                            (bx, bal_y + side_y * 0.04, fz + 2.66),
                            (2.74, 1.18, 0.036),
                            rot_deg=(side_y * 14.0, 0.0, 0.0),
                            bevel=0.004,
                            mat_idx=5,
                        )
                        for st_x in (-1.20, 1.20):
                            add_box(
                                bm,
                                (bx + st_x, bal_y + side_y * 0.36, fz + 2.38),
                                (0.026, 0.64, 0.026),
                                rot_deg=(-side_y * 38.0, 0.0, 0.0),
                                mat_idx=5,
                            )

                    # Lived-in balcony props: botanical flowerpots in iron racks & on floor
                    pot_y_ledge = bal_y + side_y * 0.32
                    add_botanical_flowerpot(
                        bm,
                        (bx - 0.86, pot_y_ledge, fz + 0.82),
                        0.125,
                        0.21,
                        11,
                        12,
                        mat_flower=13 if (f_i % 2 == 0) else 9,
                        seed=f_i * 7 + bi,
                    )
                    add_botanical_flowerpot(
                        bm,
                        (bx - 0.50, pot_y_ledge, fz + 0.82),
                        0.095,
                        0.17,
                        11,
                        12,
                        mat_flower=13,
                        seed=f_i * 11 + bi + 3,
                    )
                    # Iron planter guard bracket holding railing pots
                    add_box_bottom(
                        bm, bx - 0.68, pot_y_ledge, fz + 0.80, 0.62, 0.24, 0.02, mat_idx=5
                    )
                    # Slatted wooden storage crate & enamel washbasin inside balcony corner
                    add_slatted_wood_crate(
                        bm, (bx + 0.84, bal_y + side_y * 0.16, fz + 0.14), (0.44, 0.34, 0.28), 14
                    )
                    add_enamel_washbasin(
                        bm,
                        (bx + 0.84, bal_y + side_y * 0.16, fz + 0.42),
                        0.16,
                        9,
                        8,
                        rot_deg=(0.0, 0.0, 15.0),
                    )
                    # Extra floor potted plant or stacked stool on opposite corner
                    add_botanical_flowerpot(
                        bm,
                        (bx - 0.92, bal_y + side_y * 0.10, fz + 0.14),
                        0.14,
                        0.24,
                        11,
                        12,
                        mat_flower=13,
                        seed=f_i * 5 + 1,
                    )

                    # Hanging dried red chili string or domed bamboo birdcage under soffit!
                    if (f_i + bi) % 2 == 1:
                        add_hanging_chili_or_corn_string(
                            bm,
                            (bx - 1.05, bal_y + side_y * 0.26, fz + 2.42),
                            7,
                            13,
                            14,
                            is_chili=True,
                        )
                    else:
                        add_bamboo_birdcage(
                            bm,
                            (bx + 0.96, bal_y + side_y * 0.28, fz + 2.46),
                            14,
                            5,
                        )

                    # Extending steel brackets + bamboo clothes-drying pole (slot 14 wood!)
                    for br_x in (-0.86, 0.86):
                        add_box(
                            bm,
                            (bx + br_x, bal_y + side_y * 0.68, fz + 1.54),
                            (0.024, 0.46, 0.024),
                            rot_deg=(side_y * 14.0, 0.0, 0.0),
                            mat_idx=5,
                        )
                    pole_y = bal_y + side_y * 0.86
                    pole_z = fz + 1.62
                    add_cylinder(
                        bm,
                        (bx + 0.04, pole_y, pole_z),
                        0.017,
                        0.015,
                        2.18,
                        segments=8,
                        rot_deg=(0.0, 90.0, 0.0),
                        mat_idx=14,
                    )
                    # Sculpted 3D hanging laundry (varied shirts, trousers & draped quilts!)
                    pat = (f_i + bi + (0 if side_y > 0 else 1)) % 3
                    if pat == 0:
                        add_sculpted_draped_quilt(
                            bm,
                            (bx - 0.38, pole_y, pole_z),
                            0.88,
                            0.74,
                            side_y,
                            8,
                            mat_trim=9,
                            phase=f_i * 1.1,
                        )
                        add_sculpted_shirt(
                            bm,
                            (bx + 0.48, pole_y, pole_z),
                            side_y,
                            7,
                            14,
                            scale=0.92,
                            phase=bi * 0.8,
                        )
                    elif pat == 1:
                        add_sculpted_shirt(
                            bm,
                            (bx - 0.56, pole_y, pole_z),
                            side_y,
                            9,
                            14,
                            scale=0.95,
                            phase=0.4,
                        )
                        add_sculpted_trousers(
                            bm,
                            (bx - 0.02, pole_y, pole_z),
                            side_y,
                            10,
                            14,
                            scale=0.94,
                            phase=1.2,
                        )
                        add_sculpted_shirt(
                            bm,
                            (bx + 0.52, pole_y, pole_z),
                            side_y,
                            8,
                            14,
                            scale=0.90,
                            phase=2.1,
                        )
                    else:
                        add_sculpted_draped_quilt(
                            bm,
                            (bx + 0.34, pole_y, pole_z),
                            0.82,
                            0.70,
                            side_y,
                            9,
                            mat_trim=7,
                            phase=f_i * 0.9,
                        )
                        add_sculpted_trousers(
                            bm,
                            (bx - 0.48, pole_y, pole_z),
                            side_y,
                            10,
                            14,
                            scale=0.90,
                            phase=0.5,
                        )

                # Recessed window: deep stone surround, dark/warm room interior, curtains & glass
                ow, oh = 1.65, 1.55
                add_box_bottom(
                    bm,
                    bx,
                    fy + side_y * 0.06,
                    fz + 0.85,
                    ow + 0.22,
                    0.16,
                    0.10,
                    bevel=0.005,
                    mat_idx=2,
                )
                add_box_bottom(
                    bm,
                    bx,
                    fy + side_y * 0.05,
                    fz + 2.50,
                    ow + 0.24,
                    0.12,
                    0.12,
                    bevel=0.005,
                    mat_idx=2,
                )
                for jx in (-ow * 0.5 - 0.05, ow * 0.5 + 0.05):
                    add_box_bottom(
                        bm,
                        bx + jx,
                        fy + side_y * 0.035,
                        fz + 0.95,
                        0.09,
                        0.07,
                        oh,
                        bevel=0.003,
                        mat_idx=2,
                    )
                room_mat = 16 if (f_i + bi) % 4 == 1 else 15
                add_box_bottom(
                    bm, bx, fy + side_y * 0.008, fz + 0.95, ow, 0.008, oh, mat_idx=room_mat
                )
                # Interior cream curtains hanging behind the transparent reflective glass
                if (f_i + bi) % 2 == 0:
                    for c_side in (-1.0, 1.0):
                        add_box_bottom(
                            bm,
                            bx + c_side * 0.54,
                            fy + side_y * 0.018,
                            fz + 0.98,
                            0.44,
                            0.006,
                            oh - 0.06,
                            mat_idx=9,
                        )
                # Reflective transparent window glass pane in front of curtains & room interior
                add_box_bottom(bm, bx, fy + side_y * 0.030, fz + 0.95, ow, 0.006, oh, mat_idx=4)
                for dx_m in (-0.80, -0.26, 0.26, 0.80):
                    add_box_bottom(
                        bm, bx + dx_m, fy + side_y * 0.044, fz + 0.95, 0.045, 0.042, oh, mat_idx=3
                    )
                for dz_m in (0.02, 0.76, oh - 0.04):
                    add_box_bottom(
                        bm, bx, fy + side_y * 0.044, fz + 0.95 + dz_m, ow, 0.042, 0.045, mat_idx=3
                    )

                # Classic 1980s-90s protruding steel window burglar cage & flower rack (`防盗窗`)
                if bi in (1, 3) and f_i in (0, 1, 2):
                    cage_d = 0.26
                    cy_f = fy + side_y * cage_d
                    for cz in (fz + 0.96, fz + 2.44):
                        add_box_bottom(bm, bx, cy_f, cz, ow + 0.06, 0.022, 0.022, mat_idx=5)
                        for sx_c in (-ow * 0.5 - 0.02, ow * 0.5 + 0.02):
                            add_box_bottom(
                                bm,
                                bx + sx_c,
                                fy + side_y * (cage_d * 0.5),
                                cz,
                                0.022,
                                cage_d,
                                0.022,
                                mat_idx=5,
                            )
                    # Sloped metal rain hood on top of burglar cage + bottom planter shelf bars
                    add_box(
                        bm,
                        (bx, fy + side_y * (cage_d * 0.55), fz + 2.50),
                        (ow + 0.14, cage_d + 0.08, 0.022),
                        rot_deg=(side_y * 12.0, 0.0, 0.0),
                        mat_idx=5,
                    )
                    for vi in range(-3, 4):
                        add_box_bottom(
                            bm, bx + vi * 0.25, cy_f, fz + 0.96, 0.016, 0.016, 1.48, mat_idx=5
                        )
                    # Botanical flowerpots sitting inside the protruding window flower rack!
                    if (f_i + bi) % 2 == 0:
                        add_botanical_flowerpot(
                            bm,
                            (bx - 0.34, fy + side_y * 0.14, fz + 0.97),
                            0.095,
                            0.16,
                            11,
                            12,
                            mat_flower=13,
                            seed=bi + f_i * 5,
                        )
                    if f_i == 1 and bi in (1, 3):
                        add_botanical_flowerpot(
                            bm,
                            (bx + 0.36, fy + side_y * 0.14, fz + 0.97),
                            0.080,
                            0.14,
                            11,
                            12,
                            mat_flower=9,
                            seed=bi * 3 + 11,
                        )
                    if bi == 1 and f_i in (1, 2):
                        add_cylinder(
                            bm,
                            (bx + 1.15, fy + side_y * 0.22, fz + 2.22),
                            0.055,
                            0.055,
                            0.42,
                            segments=10,
                            rot_deg=(90.0, 0.0, 0.0),
                            mat_idx=5,
                        )
                        add_cylinder(
                            bm,
                            (bx + 1.15, fy + side_y * 0.42, fz + 2.52),
                            0.055,
                            0.055,
                            0.62,
                            segments=10,
                            mat_idx=5,
                        )

    # 3. Overhanging double-pitched clay-tile roof (z = 12.20 .. 14.40, mat_idx=6 clay tiles)
    roof_h = 2.20
    half_y = (dy + 1.0) * 0.5
    slope_len = math.hypot(half_y, roof_h)
    pitch_deg = math.degrees(math.atan2(roof_h, half_y))
    for sx in (-1.0, 1.0):
        gx = sx * (wx * 0.5 - 0.14)
        for gi in range(6):
            frac = (gi + 0.5) / 6.0
            gd = dy * (1.0 - frac * 0.94)
            gz = wall_h + gi * (roof_h / 6.0)
            add_box_bottom(bm, gx, 0.0, gz, 0.28, gd, roof_h / 6.0 + 0.04, mat_idx=0)
    roof_wx = wx + 0.90
    for side in (-1.0, 1.0):
        add_box(
            bm,
            (0.0, side * half_y * 0.5, wall_h + roof_h * 0.5),
            (roof_wx, slope_len + 0.15, 0.16),
            rot_deg=(-side * pitch_deg, 0.0, 0.0),
            bevel=0.01,
            mat_idx=6,
        )
        num_ribs = int(roof_wx / 0.48)
        for ri in range(num_ribs + 1):
            rx = -roof_wx * 0.5 + ri * (roof_wx / num_ribs)
            add_box(
                bm,
                (rx, side * half_y * 0.5, wall_h + roof_h * 0.5 + 0.085),
                (0.065, slope_len + 0.12, 0.06),
                rot_deg=(-side * pitch_deg, 0.0, 0.0),
                mat_idx=6,
            )
        # Exposed under-eave wooden rafter tails + horizontal iron eaves gutter + hopper box
        num_rafters = int(wx / 0.85)
        for rfi in range(num_rafters + 1):
            rfx = -wx * 0.5 + 0.35 + rfi * ((wx - 0.70) / num_rafters)
            add_box(
                bm,
                (rfx, side * (dy * 0.5 + 0.25), wall_h - 0.06),
                (0.065, 0.56, 0.09),
                rot_deg=(-side * pitch_deg, 0.0, 0.0),
                mat_idx=14,
            )
        gutter_y = side * (dy * 0.5 + 0.46)
        add_box_bottom(
            bm, 0.0, gutter_y, wall_h - 0.15, roof_wx - 0.08, 0.12, 0.10, bevel=0.005, mat_idx=5
        )
        for hx in (-wx * 0.5 + 0.08, wx * 0.5 - 0.08):
            add_box_bottom(bm, hx, gutter_y * 0.96, wall_h - 0.26, 0.16, 0.16, 0.14, mat_idx=5)
    # Sloped concrete gable verge copings framing -X and +X roof ends
    for sx in (-1.0, 1.0):
        for side in (-1.0, 1.0):
            add_box(
                bm,
                (sx * (wx * 0.5 + 0.36), side * half_y * 0.5, wall_h + roof_h * 0.5 - 0.02),
                (0.18, slope_len + 0.18, 0.22),
                rot_deg=(-side * pitch_deg, 0.0, 0.0),
                bevel=0.008,
                mat_idx=2,
            )
    add_box_bottom(
        bm, 0.0, 0.0, wall_h + roof_h - 0.06, wx + 0.95, 0.30, 0.22, bevel=0.02, mat_idx=6
    )

    # End-wall (-X & +X) recessed gable windows & corner downspouts with wall clamps
    for sx in (-1.0, 1.0):
        fx = sx * (wx * 0.5)
        for f_i in (1, 2, 3):
            fz = f_i * floor_h
            for wy_c in (-2.05, 2.05):
                ow, oh = 1.32, 1.48
                add_box_bottom(
                    bm,
                    fx + sx * 0.05,
                    wy_c,
                    fz + 0.88,
                    0.12,
                    ow + 0.16,
                    0.10,
                    bevel=0.004,
                    mat_idx=2,
                )
                add_box_bottom(bm, fx + sx * 0.008, wy_c, fz + 0.98, 0.008, ow, oh, mat_idx=15)
                add_box_bottom(bm, fx + sx * 0.024, wy_c, fz + 0.98, 0.006, ow, oh, mat_idx=4)
                for dy_m in (-0.64, 0.0, 0.64):
                    add_box_bottom(
                        bm, fx + sx * 0.038, wy_c + dy_m, fz + 0.98, 0.04, 0.04, oh, mat_idx=3
                    )
                add_box_bottom(
                    bm, fx + sx * 0.038, wy_c, fz + 0.98 + oh * 0.5, 0.04, ow, 0.04, mat_idx=3
                )
        for dy_c in (-dy * 0.5 + 0.16, dy * 0.5 - 0.16):
            add_cylinder(
                bm,
                (fx + sx * 0.06, dy_c, wall_h * 0.5),
                0.050,
                0.050,
                wall_h,
                segments=10,
                mat_idx=5,
            )
            for clamp_z in (2.2, 5.2, 8.2, 11.2):
                add_box_bottom(bm, fx + sx * 0.05, dy_c, clamp_z, 0.14, 0.14, 0.04, mat_idx=5)

    # Rooftop water tank with iron hoops & steel ladder, pigeon coop, chimney pots & TV aerials
    wt_x, wt_y, wt_z = 4.5, 0.0, wall_h + roof_h
    add_cylinder(bm, (wt_x, wt_y, wt_z + 0.45), 0.80, 0.80, 1.25, segments=16, mat_idx=2)
    add_cylinder(bm, (wt_x, wt_y, wt_z + 1.12), 0.86, 0.25, 0.22, segments=16, mat_idx=2)
    for hz_t in (0.12, 0.58, 0.96):
        add_cylinder(bm, (wt_x, wt_y, wt_z + hz_t), 0.825, 0.825, 0.04, segments=16, mat_idx=5)
    add_cylinder(bm, (5.45, 0.0, wt_z + 0.25), 0.05, 0.05, 1.35, segments=8, mat_idx=5)
    for st_y in (-0.18, 0.18):
        add_cylinder(
            bm, (wt_x - 0.86, st_y, wt_z + 0.48), 0.018, 0.018, 1.35, segments=8, mat_idx=5
        )
    for rz_l in (0.05, 0.35, 0.65, 0.95):
        add_box_bottom(bm, wt_x - 0.86, 0.0, wt_z + rz_l, 0.022, 0.36, 0.022, mat_idx=5)

    # Rooftop 1980s-90s solar water heater (`太阳热水器`) on south roof slope (-0.8, -1.75)
    sw_x, sw_y, sw_z = -0.8, -1.75, wall_h + 1.55
    for leg_x in (-0.62, 0.62):
        add_box_bottom(bm, sw_x + leg_x, sw_y + 0.35, sw_z - 0.10, 0.045, 0.045, 0.92, mat_idx=5)
        add_box_bottom(bm, sw_x + leg_x, sw_y - 0.45, sw_z - 0.36, 0.045, 0.045, 0.36, mat_idx=5)
        add_box(
            bm,
            (sw_x + leg_x, sw_y - 0.05, sw_z + 0.38),
            (0.04, 1.32, 0.04),
            rot_deg=(38.0, 0.0, 0.0),
            mat_idx=5,
        )
    add_cylinder(
        bm,
        (sw_x, sw_y + 0.35, sw_z + 0.96),
        0.22,
        0.22,
        1.55,
        segments=14,
        rot_deg=(0.0, 90.0, 0.0),
        mat_idx=1,
    )
    for cap_x in (-0.78, 0.78):
        add_cylinder(
            bm,
            (sw_x + cap_x, sw_y + 0.35, sw_z + 0.96),
            0.228,
            0.228,
            0.03,
            segments=14,
            rot_deg=(0.0, 90.0, 0.0),
            mat_idx=5,
        )
    for ti in range(8):
        tx_t = sw_x - 0.56 + ti * 0.16
        add_cylinder(
            bm,
            (tx_t, sw_y - 0.06, sw_z + 0.46),
            0.026,
            0.026,
            1.28,
            segments=8,
            rot_deg=(52.0, 0.0, 0.0),
            mat_idx=4,
        )

    # Pitched timber & brick attic dormer vent (`老虎窗`) near (3.2, -1.65)
    dm_x, dm_y, dm_z = 3.2, -1.65, wall_h + 1.38
    add_box_bottom(bm, dm_x, dm_y + 0.12, dm_z - 0.25, 1.10, 0.96, 0.92, mat_idx=0)
    add_box_bottom(bm, dm_x, dm_y - 0.36, dm_z + 0.02, 0.86, 0.04, 0.56, mat_idx=14)
    for sl_i in range(4):
        add_box(
            bm,
            (dm_x, dm_y - 0.38, dm_z + 0.10 + sl_i * 0.12),
            (0.80, 0.04, 0.025),
            rot_deg=(-28.0, 0.0, 0.0),
            mat_idx=14,
        )
    for d_sx in (-1.0, 1.0):
        add_box(
            bm,
            (dm_x + d_sx * 0.32, dm_y + 0.08, dm_z + 0.78),
            (0.68, 1.12, 0.07),
            rot_deg=(0.0, d_sx * 24.0, 0.0),
            mat_idx=6,
        )

    # Wooden rooftop pigeon coop (`鸽子笼`) + perch rail near x = -3.8
    pc_x, pc_y, pc_z = -3.8, -1.6, wall_h + 1.40
    add_box_bottom(bm, pc_x, pc_y, pc_z - 0.45, 1.10, 0.85, 0.45, mat_idx=14)
    add_box_bottom(bm, pc_x, pc_y, pc_z, 1.25, 0.96, 0.72, bevel=0.01, mat_idx=14)
    add_box(bm, (pc_x, pc_y, pc_z + 0.76), (1.38, 1.12, 0.06), rot_deg=(-12.0, 0.0, 0.0), mat_idx=6)
    add_box_bottom(bm, pc_x, pc_y - 0.55, pc_z + 0.14, 1.05, 0.18, 0.03, mat_idx=14)

    for ch_x, ch_y in ((-5.2, 1.2), (1.8, -1.4)):
        add_box_bottom(bm, ch_x, ch_y, wall_h + 1.0, 0.66, 0.66, 1.90, bevel=0.01, mat_idx=0)
        add_box_bottom(bm, ch_x, ch_y, wall_h + 2.90, 0.78, 0.78, 0.10, bevel=0.01, mat_idx=2)
        add_cylinder(bm, (ch_x, ch_y, wall_h + 3.16), 0.14, 0.11, 0.34, segments=10, mat_idx=11)
    for ax, ay in ((-6.2, 0.25), (-2.2, -0.35), (1.6, 0.35), (6.4, -0.25)):
        az_base = wall_h + roof_h - 0.15
        add_cylinder(bm, (ax, ay, az_base + 1.15), 0.024, 0.018, 2.30, segments=8, mat_idx=5)
        add_cylinder(
            bm,
            (ax, ay, az_base + 2.15),
            0.014,
            0.014,
            1.45,
            segments=8,
            rot_deg=(0.0, 90.0, 0.0),
            mat_idx=5,
        )
        for ei, ex_off in enumerate((-0.55, -0.25, 0.05, 0.35, 0.60)):
            bar_len = 0.85 - ei * 0.11
            add_box_bottom(bm, ax + ex_off, ay, az_base + 2.14, 0.018, bar_len, 0.018, mat_idx=5)

    apt_obj = build_mesh_object(
        ASSET_ID,
        bm,
        [
            "SLOT_BRICK_RED",
            "SLOT_WALL_PLASTER",
            "SLOT_CONCRETE_AGED",
            "SLOT_DADO_GREEN",
            "SLOT_CHALKBOARD",
            "SLOT_METAL_IRON",
            "SLOT_WOOD_DESK",
            "SLOT_FABRIC_CURTAIN",
            "SLOT_BRICK_RED",
            "SLOT_WALL_PLASTER",
            "SLOT_DADO_GREEN",
            "SLOT_BRICK_RED",
            "SLOT_FOLIAGE_LEAF",
            "SLOT_BRICK_RED",
            "SLOT_WOOD_DESK",
            "SLOT_CHALKBOARD",
            "SLOT_WALL_PLASTER",
            "SLOT_WALL_PLASTER",
        ],
        uv_scale=0.45,
    )

    # Dedicated ground-floor signboard on front awning fascia (`shopfront_sign_decal.png`)
    bm_sign = bmesh.new()
    add_box_bottom(bm_sign, 6.8, dy * 0.5 + 1.10, 2.52, 2.88, 0.06, 0.48, bevel=0.005, mat_idx=0)
    sign_obj = build_mesh_object(f"{ASSET_ID}_Sign", bm_sign, ["SLOT_BRICK_RED"], uv_scale=1.0)
    sign_obj.parent = apt_obj
    return apt_obj


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
