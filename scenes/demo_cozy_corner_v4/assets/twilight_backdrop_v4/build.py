"""Standalone v7 asset builder for `twilight_backdrop_v4` (streets, walls, LOD0 houses)."""

from __future__ import annotations

import math
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[4]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def build_asset() -> list[Any]:
    """Build L1/L2 street-corner core centered at `(0, 0, 0)` with 4-sided LOD0 townhouses."""
    import bmesh
    import bpy

    from blender_lib import env_worldbuilding as ew
    from blender_lib import geo_primitives as gp
    from blender_lib import modular_arch_kit as mak

    col = bpy.context.scene.collection
    created: list[Any] = []

    # 1. Seamless 64m x 64m wet asphalt street intersection + opposite raised sidewalks & crosswalks
    created.extend(
        ew.build_seamless_street_intersection(
            "StreetCorner_V6",
            hero_sidewalk_xy=(-2.8, 2.8, -2.4, 2.4),
            sidewalk_z=0.145,
            road_z=0.0,
            extent_m=32.0,
            road_width_m=7.8,
            add_crosswalk=True,
            add_manhole=True,
            asphalt_slot="SLOT_WET_ASPHALT",
            curb_slot="SLOT_STONE_PLINTH",
            paint_slot="SLOT_ROAD_PAINT",
            iron_slot="SLOT_WROUGHT_IRON",
            collection=col,
        )
    )

    # 2. Articulated L2 garden brick walls with granite plinth, piers, tile coping & courtyard gate
    bm_walls = bmesh.new()
    wall_slots = [
        "SLOT_BRICK_WALL",
        "SLOT_STONE_PLINTH",
        "SLOT_ROOF_TILE",
        "SLOT_AGED_CEDAR",
        "SLOT_WROUGHT_IRON",
    ]
    ew.build_layered_garden_wall_segment(
        bm_walls,
        (-10.5, 1.55),
        (10.5, 1.55),
        z_bottom=0.145,
        wall_h=2.05,
        thickness=0.34,
        plinth_h=0.38,
        pier_spacing_m=2.6,
        include_timber_gate_at=0.27,
        add_tile_coping=True,
        add_weep_holes=True,
        mat_wall=0,
        mat_plinth=1,
        mat_coping=2,
        mat_wood=3,
        mat_iron=4,
    )
    ew.build_layered_garden_wall_segment(
        bm_walls,
        (-10.5, 1.55),
        (-10.5, -1.9),
        z_bottom=0.145,
        wall_h=2.05,
        thickness=0.34,
        plinth_h=0.38,
        pier_spacing_m=2.6,
        mat_wall=0,
        mat_plinth=1,
        mat_coping=2,
        mat_wood=3,
        mat_iron=4,
    )
    ew.build_layered_garden_wall_segment(
        bm_walls,
        (10.5, 1.55),
        (10.5, -2.2),
        z_bottom=0.145,
        wall_h=2.05,
        thickness=0.34,
        plinth_h=0.38,
        pier_spacing_m=2.6,
        mat_wall=0,
        mat_plinth=1,
        mat_coping=2,
        mat_wood=3,
        mat_iron=4,
    )
    created.append(
        gp.build_mesh_object(
            "GardenPerimeterWalls_V6",
            bm_walls,
            wall_slots,
            collection=col,
            uv_scale=1.0,
            smooth_shading=True,
            add_weighted_normals=True,
            auto_sharp_angle_deg=35.0,
        )
    )

    # 3. Three 4-facade articulated LOD0 modular townhouses around hero corner
    machiya_slots = (
        "SLOT_WEATHERED_PLASTER",
        "SLOT_AGED_CEDAR",
        "SLOT_STONE_PLINTH",
        "SLOT_ROOF_TILE",
        "SLOT_INTERIOR_WINDOW",
        "SLOT_WROUGHT_IRON",
        "SLOT_AWNING_STRIPE",
    )
    for m_name, m_loc, m_style, wx, dy, yaw, m_seed in (
        ("MachiyaHouse_LeftRear_V7", (-5.2, 5.2, 0.145), "machiya_townhouse", 4.8, 3.6, 0.0, 211),
        ("MachiyaHouse_RightRear_V7", (5.0, 5.5, 0.145), "timber_inn", 5.0, 3.8, 0.0, 217),
        (
            "MachiyaHouse_WestOpposite_V7",
            (-14.6, -1.6, 0.145),
            "corner_shopfront",
            5.4,
            3.8,
            90.0,
            223,
        ),
    ):
        bp = mak.generate_building_blueprint(
            m_seed,
            style=m_style,
            lod="LOD0",
            width_x=wx,
            depth_y=dy,
            floors=2,
            floor_h=2.55,
            foundation_skirt_h=0.25,
        )
        m_obj = mak.build_modular_building_mesh(m_name, bp, slots=machiya_slots, collection=col)
        m_obj.location = m_loc
        m_obj.rotation_euler = (0.0, 0.0, math.radians(yaw))
        created.append(m_obj)

    # 4. Utility poles & catenary overhead street power wires (clear of kiosk/lantern silhouette)
    created.extend(
        ew.build_utility_pole_and_wires(
            "UtilityPoles_V6",
            [(-5.8, -2.65), (5.2, -2.65), (-11.0, 4.2)],
            z_bottom=0.145,
            pole_height_m=7.4,
            wire_sag_m=0.40,
            add_transformer_on_first=True,
            wood_slot="SLOT_AGED_CEDAR",
            iron_slot="SLOT_WROUGHT_IRON",
            collection=col,
        )
    )

    return created


def main() -> None:
    """Build standalone asset, run Gate 3 QA, and export `asset.blend`."""
    from blender_lib import asset_qa
    from blender_lib.geo_primitives import begin_clean_asset_scene, save_asset_blend

    begin_clean_asset_scene()
    objs = build_asset()
    qa = asset_qa.audit_standalone_asset(
        objs,
        min_poly_count=200,
        check_factory_leaks=True,
    )
    if not qa["passed"]:
        raise RuntimeError(f"twilight_backdrop_v4 failed Gate 3 QA: {qa['errors']}")
    save_asset_blend(Path(__file__).resolve().parent / "asset.blend")


if __name__ == "__main__":
    main()
