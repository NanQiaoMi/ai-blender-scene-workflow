"""Standalone asset builder: env_county_smokestack_boiler_coal_yard (D4/D7 rebuild).

The boiler house's coal yard, split off the wall shell so both stay bottom-centred: the
concrete coal bunker heaped with lump coal and a shovel (ported from the old one-mesh boiler),
plus a stack of honeycomb briquettes on a pallet and a hand barrow.

Laid out in the boiler's building frame (stack axis at the origin, hall running +X, ``HD`` the
hall depth) and moved by the spec's ``street_life.origin`` so the asset is bottom-centred; the
same origin places it in the parent (``tools/asset_split``).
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
from blender_lib.kits.town_buildings import building_spec, street_life_spec  # noqa: E402
from scenes.vintage_old_school.assets._craft_prop import blob, box, cbox, lathe, rod  # noqa: E402
from scenes.vintage_old_school.assets._geo_utils import run_build_and_save  # noqa: E402
from scenes.vintage_old_school.assets._town_detail_utils import recentre_on_origin  # noqa: E402

ASSET_ID = "env_county_smokestack_boiler_coal_yard"
PARENT_ID = "env_county_smokestack_boiler"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"

SLOTS = list(street_life_spec(PARENT_ID)["slots"])
CONC, IRON, DARK, WOOD = range(4)

_HALL = building_spec(PARENT_ID)["shell"]["blocks"][0]
HX, HD = float(_HALL["cx"]), float(_HALL["y"])


def _coal(bm) -> None:
    bx, by = HX - 2.4, -(HD / 2.0 + 1.0)
    box(bm, bx, by, 0.0, 4.2, 0.2, 1.05, r=0.015, mat=CONC)
    for sx in (-1.0, 1.0):
        box(bm, bx + sx * 2.0, by + 0.45, 0.0, 0.2, 1.1, 1.05, r=0.015, mat=CONC)
    for k in range(4):
        blob(
            bm,
            (bx - 1.35 + k * 0.9, by + 0.5, 0.48),
            (0.62, 0.5, 0.42),
            700 + k,
            noise=0.3,
            lon=10,
            lat=6,
            flat=0.7,
            mat=DARK,
        )
    rod(bm, (bx + 1.4, by - 0.3, 0.03), (bx + 1.7, by + 0.2, 1.3), 0.02, seg=6, mat=IRON)  # shovel
    cbox(bm, (bx + 1.38, by - 0.33, 0.14), (0.22, 0.04, 0.26), r=0.01, mat=IRON)


def _briquettes(bm) -> None:
    """Honeycomb coal briquettes stacked on a plank pallet, and a two-wheeled hand barrow."""
    px, py = HX + 0.6, -(HD / 2.0 + 0.9)
    for k in range(4):
        box(bm, px - 0.5 + k * 0.33, py, 0.0, 0.08, 0.9, 0.08, r=0.01, mat=WOOD)
    for k in range(5):
        box(bm, px, py - 0.4 + k * 0.2, 0.08, 1.12, 0.12, 0.025, r=0.006, mat=WOOD)
    for i in range(5):
        for j in range(4):
            for lvl in range(3 - (i + j) % 2):
                lathe(
                    bm,
                    [
                        (0.004, 0.0),
                        (0.06, 0.0),
                        (0.062, 0.004),
                        (0.062, 0.076),
                        (0.06, 0.08),
                        (0.004, 0.08),
                    ],
                    (px - 0.42 + i * 0.21, py - 0.31 + j * 0.21, 0.105 + lvl * 0.082),
                    seg=12,
                    mat=DARK,
                )
    bx, by = px + 1.4, py + 0.1
    for sx in (-0.25, 0.25):  # barrow handles / frame
        rod(bm, (bx + sx, by - 0.7, 0.75), (bx + sx, by + 0.45, 0.32), 0.016, seg=6, mat=IRON)
    cbox(bm, (bx, by + 0.15, 0.42), (0.56, 0.6, 0.03), r=0.01, mat=WOOD)
    for sx in (-0.29, 0.29):
        cbox(bm, (bx + sx, by + 0.15, 0.55), (0.03, 0.6, 0.25), r=0.008, mat=WOOD)
        lathe(
            bm,
            [(0.004, -0.02), (0.18, -0.02), (0.2, 0.0), (0.18, 0.02), (0.004, 0.02)],
            (bx + sx * 1.15, by + 0.4, 0.2),
            axis=(1.0, 0.0, 0.0),
            seg=16,
            mat=IRON,
        )


def build() -> bpy.types.Object:
    bm = bmesh.new()
    _coal(bm)
    _briquettes(bm)
    recentre_on_origin(bm, street_life_spec(PARENT_ID)["origin"])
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
