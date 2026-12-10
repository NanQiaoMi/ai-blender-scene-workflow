"""Standalone asset builder: env_county_smokestack_boiler (wall shell).

County boiler house (`锅炉房`), rebuilt for D4/D7. This asset is the **masonry shell** only, the
`town_shell` kit piece from `blender_lib.kits.town_buildings`: the boiler hall (pilastered
brick walls, real window and door openings, stepped gables), the capped stack pedestal with
its clean-out opening, and the capped flue box. Windows, the sliding works door, the clean-out
door, the tapered smokestack, the monitor roof, gutters and the coal yard are their own
sub-assets placed from the same spec. The shell is bottom-centred;
`town_buildings.shell_offset_of` says where the building frame (stack axis) sits in it.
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
from blender_lib.kits.town_buildings import building_spec  # noqa: E402
from scenes.vintage_old_school.assets._geo_utils import run_build_and_save  # noqa: E402

ASSET_ID = "env_county_smokestack_boiler"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"

SPEC = building_spec(ASSET_ID)
SLOTS = list(SPEC["shell_slots"])


def build() -> bpy.types.Object:
    bm = bmesh.new()
    build_piece(bm, "town_shell", dict(SPEC["shell"]), list(SPEC["shell_roles"]))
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
