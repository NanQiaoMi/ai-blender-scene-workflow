"""Standalone asset builder: env_alley_courtyard_house (wall shell).

Single-storey red-brick alley house with stepped brick gables (`平房`), rebuilt for D4/D7.
This asset is the **wall shell** only, the `town_shell` kit piece from
`blender_lib.kits.town_buildings`: 24 cm brick walls with real through-openings, plinth,
cornice and coped stepped gables. Windows, the plank door, porch, roof, gutters and the porch
life are their own sub-assets placed from the same spec. The shell is bottom-centred.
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

ASSET_ID = "env_alley_courtyard_house"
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
