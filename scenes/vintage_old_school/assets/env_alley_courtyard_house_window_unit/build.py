"""Alley courtyard house part `env_alley_courtyard_house_window_unit` (D4/D7 rebuild).

Piece, params, roles and slots come from `blender_lib.kits.town_buildings`
(the alley courtyard house spec):
the same spec cuts the parent's openings and places this part in them, so edit it there.
"""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

MANIFEST = HERE.parents[1] / "scene_manifest.json"
ASSET_ID = "env_alley_courtyard_house_window_unit"


def _spec():
    from blender_lib.kits.town_buildings import part_spec

    return part_spec(ASSET_ID)


def build():
    from blender_lib.kits.harness import build_kit_asset

    s = _spec()
    return build_kit_asset(ASSET_ID, s["piece"], s["params"], s["roles"], s["slots"])


if __name__ == "__main__":
    from blender_lib.kits.harness import run_kit_build

    s = _spec()
    run_kit_build(
        ASSET_ID, s["piece"], s["params"], s["roles"], s["slots"], HERE / "asset.blend", MANIFEST
    )
