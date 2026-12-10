"""Standalone asset builder: env_town_two_story_shophouse (wall shell).

1980s county-town two-story shophouse (`临街二层骑楼商住老屋`), rebuilt for D4/D7. This asset is
the **wall shell** only, the `town_shell` kit piece from `blender_lib.kits.town_buildings`: 24 cm
brick walls with real through-openings, eased arrises and an uneven hand-laid face, a proud
concrete plinth, a belt course and a cornice. Every opening is filled by its own sub-asset placed
from the same spec (window units, shopfront, plank door, awning, balcony, roof + chimney,
gutters + downpipes, signboard), and the street life (noodle table, laundry, birdcage) is the
`_street_life` sub-asset, so the shell carries no slabs pretending to be windows.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import bmesh  # noqa: E402
import bpy  # noqa: E402

from blender_lib.geo_primitives import build_mesh_object  # noqa: E402
from blender_lib.kits.pieces import build_piece  # noqa: E402
from blender_lib.kits.town_buildings import SHELL_ROLES, shell_spec  # noqa: E402
from scenes.vintage_old_school.assets._geo_utils import run_build_and_save  # noqa: E402

ASSET_ID = "env_town_two_story_shophouse"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"

SLOTS = ["SLOT_BRICK_RED", "SLOT_CONCRETE_AGED", "SLOT_STUCCO_EXTERIOR"]  # wall, plinth, trim


def build() -> bpy.types.Object:
    bm = bmesh.new()
    build_piece(bm, "town_shell", dict(shell_spec(ASSET_ID)), list(SHELL_ROLES))
    return build_mesh_object(
        ASSET_ID,
        bm,
        SLOTS,
        uv_scale=1.0,
        smooth_shading=True,
        add_weighted_normals=True,
        auto_sharp_angle_deg=50.0,
    )


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
