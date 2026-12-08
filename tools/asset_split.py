"""Split single-mesh box buildings into small sub-assets (manifest + scaffolding only).

The 13 buildings listed in :data:`SPLITS` were modelled as one mesh of boxes (or mostly boxes).
D3 splits each into the parts that need their own modelling and reference pack:

* the **old id stays** and becomes the wall shell (its current ``build.py`` is untouched until
  the D4/D7 rebuild strips the parts that moved out);
* **new ids** per part kind (window / door units, shopfront, roof, gutter, sign, balcony,
  awning, ...), each a normal asset with ``split_of: <parent>`` and ``status: "planned"``;
* every part is placed once per parent placement (the parent's own ``transform``, its
  ``instances`` and ``override_instances``): the first placement becomes the sub-asset's own
  ``transform``, the rest go to ``instances[]`` with ``split_of`` so a re-run replaces them;
* the parent gets ``breakdown.sub_assets`` (the parts / must-have / weathering lists of the
  breakdown are filled from the R23 reference packs, not here).

``status: "planned"`` keeps the sub-assets out of assembly and rebuilds
(:func:`blender_lib.scene_assembler.active_manifest`) until their geometry exists, so the
renders do not change before D4/D7. Local placements are measured from the parents' current
``build.py`` layout constants (front facade toward ``-Y``; ``rz`` 180 = rear / ``+Y``, 90 = ``+X``,
-90 = ``-X``) and are re-measured when the parts are rebuilt.

Pure Python: ``manifest_tool split-assets [--write]`` applies it.
"""

from __future__ import annotations

import copy
import math
from collections.abc import Iterable, Sequence
from pathlib import Path
from typing import Any

# --------------------------------------------------------------------------- spec helpers

Placement = tuple[float, float, float, float] | tuple[float, float, float, float, tuple]


def _row(
    xs: Iterable[float], y: float, z: float, rz: float = 0.0
) -> list[tuple[float, float, float, float]]:
    return [(float(x), float(y), float(z), float(rz)) for x in xs]


def _part(
    suffix: str,
    kind: str,
    name: str,
    description: str,
    dims: Sequence[float],
    slot_keys: Sequence[str],
    placements: Sequence[Placement],
) -> dict[str, Any]:
    return {
        "suffix": suffix,
        "kind": kind,
        "name": name,
        "description": description,
        "dims": tuple(float(v) for v in dims),
        "slot_keys": tuple(slot_keys),
        "placements": list(placements),
    }


def _eaves(length: float, half_y: float, z: float) -> list[tuple[float, float, float, float]]:
    """Front + rear eaves gutters of a roof whose ridge runs along X."""
    return [(0.0, -half_y, z, 0.0), (0.0, half_y, z, 180.0)]


def _town_roofs() -> dict[str, list[tuple]]:
    """Roof / awning / tank placements of the 24 blocks in context_distant_town_roofs_3d."""
    roofs: list[tuple] = []
    awnings: list[tuple] = []
    tanks: list[tuple] = []
    for i in range(24):
        col, row = i % 6, i // 6
        bx = -38.0 + col * 15.2 + (row % 2) * 3.2
        by = -23.0 + row * 15.2 + ((i * 5) % 3 - 1) * 1.6
        bw = 9.2 + (i % 4) * 1.9
        bd = 6.8 + ((i + 1) % 3) * 1.5
        floors = 2 + (i % 4)
        bh = floors * 2.95 + 0.35
        roofs.append(
            (bx, by, bh, 0.0, (round((bw + 0.6) / 11.0, 4), round((bd + 0.8) / 8.5, 4), 1.0))
        )
        if i % 2 == 0:
            awnings.append((round(bx - bw * 0.22, 3), round(by - bd * 0.5, 3), 2.3, 0.0))
        if floors >= 4:
            tanks.append((round(bx + bw * 0.25, 3), by, bh + 0.6, 0.0))
    return {"roof": roofs, "awning": awnings, "tank": tanks}


_TR = _town_roofs()

#: scene id -> parent asset id -> parts. Dims are (width_x, depth_y, height_z) in metres.
SPLITS: dict[str, dict[str, list[dict[str, Any]]]] = {
    "vintage_old_school": {
        "env_vintage_apartment_block": [
            _part(
                "window_unit",
                "window",
                "家属楼铁窗单元",
                "recessed green steel casement window with concrete sill and lintel, "
                "burglar flower rack and curtain",
                (1.9, 0.5, 1.75),
                ("DADO_GREEN", "CHALKBOARD", "CONCRETE", "IRON"),
                [
                    (x, sy * 4.4, f * 3.05 + 0.85, 0.0 if sy < 0 else 180.0)
                    for sy in (-1.0, 1.0)
                    for f in range(4)
                    for i, x in enumerate((-6.8, -3.4, 0.0, 3.4, 6.8))
                    if i not in (0, 4) and not (f == 0 and i == 2)
                ],
            ),
            _part(
                "door_unit",
                "door",
                "单元楼梯间入口",
                "stairwell entrance: steel security door with glazed transom, concrete canopy, "
                "steps, meter box and mailbox bank",
                (2.4, 1.2, 3.0),
                ("IRON", "CONCRETE", "DADO_GREEN"),
                [(0.0, -4.4, 0.0, 0.0), (0.0, 4.4, 0.0, 180.0)],
            ),
            _part(
                "shopfront",
                "shopfront",
                "底层临街铺面",
                "ground-floor street shopfront: glazed shop door and display window with "
                "green shutters and plaster surround",
                (2.8, 0.2, 2.85),
                ("PLASTER", "DADO_GREEN", "CHALKBOARD"),
                [
                    (x, sy * 4.4, 0.22, 0.0 if sy < 0 else 180.0)
                    for sy in (-1.0, 1.0)
                    for x in (-6.8, 6.8)
                ],
            ),
            _part(
                "awning",
                "awning",
                "铺面瓦楞雨棚",
                "ribbed corrugated metal shop rain awning on steel struts with an enamel lamp",
                (2.9, 1.1, 0.5),
                ("IRON",),
                [
                    (x, sy * 4.95, 2.6, 0.0 if sy < 0 else 180.0)
                    for sy in (-1.0, 1.0)
                    for x in (-6.8, 6.8)
                ],
            ),
            _part(
                "balcony",
                "balcony",
                "挑出阳台",
                "cantilevered concrete balcony on corbels with stucco parapet, wrought-iron rail "
                "and a corrugated rain hood",
                (2.65, 1.1, 2.6),
                ("CONCRETE", "PLASTER", "IRON"),
                [
                    (x, sy * 4.92, f * 3.05, 0.0 if sy < 0 else 180.0)
                    for sy in (-1.0, 1.0)
                    for f in (1, 2, 3)
                    for x in (-6.8, 6.8)
                ],
            ),
            _part(
                "roof",
                "roof",
                "家属楼坡屋顶",
                "double-pitched clay-tile roof with tile ribs, ridge roll, verge copings, "
                "chimney pots, water tank and TV aerials",
                (18.9, 9.9, 2.6),
                ("ROOF", "WOOD", "BRICK", "CONCRETE"),
                [(0.0, 0.0, 12.2, 0.0)],
            ),
            _part(
                "gutter",
                "gutter",
                "檐口天沟",
                "galvanised eaves gutter with brackets and a downpipe",
                (18.8, 0.2, 0.2),
                ("IRON",),
                _eaves(18.8, 4.95, 12.0),
            ),
            _part(
                "sign",
                "sign",
                "铺面招牌",
                "painted timber shop signboard on the awning fascia",
                (2.9, 0.08, 0.5),
                ("BRICK",),
                [(6.8, 5.5, 2.52, 180.0)],
            ),
        ],
        "env_town_two_story_shophouse": [
            _part(
                "window_unit",
                "window",
                "骑楼木格窗",
                "green-framed mullioned window with concrete sill on brick",
                (1.54, 0.16, 1.43),
                ("DADO_GREEN", "CHALKBOARD", "CONCRETE"),
                _row((-2.6, 0.0, 2.6), -3.8, 4.12)
                + _row((-2.6, 0.0, 2.6), 3.8, 0.99, 180.0)
                + _row((-2.6, 0.0, 2.6), 3.8, 4.12, 180.0),
            ),
            _part(
                "shopfront",
                "shopfront",
                "面馆铺面",
                "recessed noodle-shop counter front with glazing, mullions and a sill",
                (3.45, 0.2, 1.9),
                ("WOOD", "DADO_GREEN", "CHALKBOARD"),
                [(-1.65, -3.8, 0.82, 0.0)],
            ),
            _part(
                "door_unit",
                "door",
                "木板门",
                "timber plank shutter door with frame, couplets and threshold",
                (1.4, 0.2, 2.3),
                ("WOOD",),
                [(1.95, -3.8, 0.35, 0.0)],
            ),
            _part(
                "awning",
                "awning",
                "条纹雨棚",
                "sloped striped canvas awning with a hanging warm bulb",
                (8.4, 1.15, 0.4),
                ("FABRIC", "IRON"),
                [(0.0, -4.36, 2.66, 0.0)],
            ),
            _part(
                "balcony",
                "balcony",
                "二楼木栏挑台",
                "projecting timber-railed second-floor balcony slab with balusters",
                (7.6, 0.96, 1.0),
                ("PLASTER", "WOOD"),
                [(0.0, -4.28, 3.42, 0.0)],
            ),
            _part(
                "roof",
                "roof",
                "骑楼瓦屋顶",
                "double-pitched corrugated clay-tile roof with ribs, ridge and brick chimney",
                (10.25, 8.5, 1.75),
                ("ROOF", "BRICK"),
                [(0.0, 0.0, 6.15, 0.0)],
            ),
            _part(
                "gutter",
                "gutter",
                "檐口天沟",
                "galvanised eaves gutter with brackets and a downpipe",
                (10.25, 0.2, 0.2),
                ("IRON",),
                _eaves(10.25, 4.24, 6.0),
            ),
            _part(
                "sign",
                "sign",
                "骑楼招牌",
                "painted timber shop signboard above the shopfront",
                (5.2, 0.09, 0.82),
                ("WOOD",),
                [(0.0, -4.78, 3.48, 0.0)],
            ),
        ],
        "env_town_supply_coop": [
            _part(
                "window_unit",
                "window",
                "供销社钢窗",
                "green-framed triple-mullion window with concrete sill on brick",
                (1.94, 0.18, 1.77),
                ("DADO_GREEN", "CHALKBOARD", "CONCRETE"),
                _row((-6.3, -3.2, 0.0, 3.2, 6.3), -4.9, 4.78)
                + _row((-6.4, -3.2, 0.0, 3.2, 6.4), 4.9, 1.28, 180.0)
                + _row((-6.4, -3.2, 0.0, 3.2, 6.4), 4.9, 4.78, 180.0),
            ),
            _part(
                "shopfront",
                "shopfront",
                "供销社橱窗",
                "wide timber-mullioned display window with lit goods counter and shelves behind",
                (3.3, 0.3, 2.3),
                ("WOOD", "CHALKBOARD", "PLASTER"),
                _row((-6.3, 6.3), -4.9, 0.85),
            ),
            _part(
                "door_unit",
                "door",
                "供销社双开玻璃门",
                "double-leaf glazed entrance door with transom and frame",
                (2.4, 0.25, 3.0),
                ("WOOD", "CHALKBOARD"),
                [(0.0, -4.9, 0.45, 0.0)],
            ),
            _part(
                "awning",
                "awning",
                "入口混凝土雨篷",
                "projecting concrete entrance canopy with globe porch lamps",
                (6.0, 1.4, 0.35),
                ("CONCRETE",),
                [(0.0, -5.6, 3.2, 0.0)],
            ),
            _part(
                "roof",
                "roof",
                "供销社瓦屋顶",
                "double-pitched clay-tile roof with ribs, chimneys and a water tank",
                (18.45, 10.7, 2.35),
                ("ROOF", "BRICK", "CONCRETE"),
                [(0.0, 0.0, 7.25, 0.0)],
            ),
            _part(
                "gutter",
                "gutter",
                "檐口天沟",
                "galvanised eaves gutter with brackets and a downpipe",
                (18.45, 0.2, 0.2),
                ("IRON",),
                _eaves(18.45, 5.35, 7.1),
            ),
            _part(
                "sign",
                "sign",
                "供销社招牌",
                "painted marquee signboard above the entrance canopy",
                (7.2, 0.12, 1.05),
                ("WOOD",),
                [(0.0, -6.28, 3.36, 0.0)],
            ),
        ],
        "env_town_post_clinic": [
            _part(
                "window_unit",
                "window",
                "邮电卫生所窗",
                "green-framed mullioned window with concrete sill on stucco",
                (1.64, 0.16, 1.5),
                ("DADO_GREEN", "CHALKBOARD", "CONCRETE"),
                _row((-4.8, -1.6, 1.6, 4.8), -4.1, 4.36)
                + _row((-4.8, -1.6, 1.6, 4.8), 4.1, 4.36, 180.0),
            ),
            _part(
                "shopfront",
                "shopfront",
                "邮局柜台窗",
                "recessed post-office counter window with green mullions and sill",
                (4.6, 0.2, 1.85),
                ("DADO_GREEN", "CHALKBOARD", "PLASTER"),
                [(-3.5, -4.1, 0.96, 0.0)],
            ),
            _part(
                "door_unit",
                "door",
                "卫生所入口门",
                "clinic entrance door with glazed panel under a portico",
                (1.6, 0.1, 2.3),
                ("WOOD", "CHALKBOARD"),
                [(3.7, -4.1, 0.38, 0.0)],
            ),
            _part(
                "awning",
                "awning",
                "邮局绿雨棚",
                "sloped emerald metal awning with a hanging bulb",
                (5.4, 1.08, 0.45),
                ("DADO_GREEN", "IRON"),
                [(-3.5, -4.62, 2.75, 0.0)],
            ),
            _part(
                "balcony",
                "balcony",
                "二楼外廊",
                "second-floor gallery balcony slab with iron balusters and rail",
                (11.6, 1.05, 1.0),
                ("PLASTER", "IRON"),
                [(0.0, -4.62, 3.56, 0.0)],
            ),
            _part(
                "roof",
                "roof",
                "邮电卫生所瓦屋顶",
                "double-pitched clay-tile roof with chimney and a solar water heater",
                (14.85, 9.1, 1.95),
                ("ROOF", "BRICK", "IRON"),
                [(0.0, 0.0, 6.58, 0.0)],
            ),
            _part(
                "gutter",
                "gutter",
                "檐口天沟",
                "galvanised eaves gutter with brackets and a downpipe",
                (14.85, 0.2, 0.2),
                ("IRON",),
                _eaves(14.85, 4.55, 6.45),
            ),
            _part(
                "sign",
                "sign",
                "邮电所招牌",
                "painted signboard across the ground-floor front",
                (6.6, 0.1, 0.9),
                ("WOOD",),
                [(-0.3, -5.16, 3.6, 0.0)],
            ),
        ],
        "env_town_cinema_hall": [
            _part(
                "window_unit",
                "window",
                "影剧院门厅高窗",
                "tall triple-mullion foyer window with concrete sill and lintel",
                (1.96, 0.16, 2.44),
                ("DADO_GREEN", "CHALKBOARD", "CONCRETE"),
                _row((-6.8, -3.75, 0.0, 3.75, 6.8), -6.1, 5.08),
            ),
            _part(
                "clerestory_window",
                "window",
                "观众厅侧高窗",
                "auditorium side clerestory window between brick buttresses",
                (1.35, 0.1, 1.45),
                ("DADO_GREEN", "CHALKBOARD"),
                [(9.4, by + 1.3, 5.45, 90.0) for by in (-3.8, -1.2, 1.4, 4.0)]
                + [(-9.4, by + 1.3, 5.45, -90.0) for by in (-3.8, -1.2, 1.4, 4.0)],
            ),
            _part(
                "door_unit",
                "door",
                "影剧院门厅门",
                "glazed timber foyer door with frame",
                (1.24, 0.1, 2.55),
                ("WOOD", "CHALKBOARD"),
                _row((-1.45, 0.0, 1.45), -6.1, 0.55),
            ),
            _part(
                "poster_case",
                "showcase",
                "电影海报橱窗",
                "lit glass movie-poster showcase cabinet in a timber frame",
                (1.65, 0.15, 2.05),
                ("WOOD", "CHALKBOARD"),
                _row((-6.8, -3.75, 3.75, 6.8), -6.18, 1.2),
            ),
            _part(
                "awning",
                "awning",
                "影剧院悬挑雨篷",
                "cantilevered concrete marquee canopy with five warm underside bulbs",
                (11.2, 2.1, 0.35),
                ("CONCRETE",),
                [(0.0, -7.15, 3.2, 0.0)],
            ),
            _part(
                "roof",
                "roof",
                "影剧院瓦屋顶",
                "large double-pitched clay-tile roof with ribs and ridge",
                (19.6, 13.0, 2.6),
                ("ROOF",),
                [(0.0, 0.0, 8.4, 0.0)],
            ),
            _part(
                "gutter",
                "gutter",
                "檐口天沟",
                "galvanised eaves gutter with brackets and a downpipe",
                (19.6, 0.2, 0.2),
                ("IRON",),
                _eaves(19.6, 6.5, 8.25),
            ),
            _part(
                "sign",
                "sign",
                "影剧院招牌",
                "painted cinema name board above the marquee",
                (7.6, 0.12, 1.15),
                ("WOOD",),
                [(0.0, -6.95, 3.62, 0.0)],
            ),
        ],
        "env_town_courtyard_compound": [
            _part(
                "window_unit",
                "window",
                "院落正房木格窗",
                "green-framed mullioned window with concrete sill in a brick wing",
                (1.4, 0.12, 1.3),
                ("DADO_GREEN", "CHALKBOARD", "CONCRETE"),
                _row([-4.224 + i * 2.816 for i in range(4)], 0.25, 0.87)
                + _row((2.992, 5.808), -3.7, 0.87),
            ),
            _part(
                "door_unit",
                "door",
                "门楼木板双开门",
                "recessed timber double gate doors with stone threshold and couplets",
                (1.7, 0.6, 2.4),
                ("WOOD", "CONCRETE"),
                [(0.0, -5.76, 0.0, 0.0)],
            ),
            _part(
                "roof",
                "roof",
                "正房瓦屋顶",
                "single-storey pitched clay-tile wing roof with timber rafters",
                (13.6, 6.0, 1.75),
                ("ROOF", "WOOD"),
                [(0.0, 2.85, 3.25, 0.0)],
            ),
            _part(
                "gate_roof",
                "roof",
                "门楼瓦顶",
                "small pitched clay-tile gatehouse roof with ridge and verge",
                (4.1, 1.4, 1.0),
                ("ROOF", "CONCRETE"),
                [(0.0, -5.76, 2.76, 0.0)],
            ),
            _part(
                "gutter",
                "gutter",
                "檐口天沟",
                "galvanised eaves gutter with brackets and a downpipe",
                (13.6, 0.2, 0.2),
                ("IRON",),
                [(0.0, -0.15, 3.15, 0.0), (0.0, 5.85, 3.15, 180.0)],
            ),
        ],
        "context_distant_town_roofs_3d": [
            _part(
                "roof",
                "roof",
                "远景街区坡屋顶",
                "generic county-town double-pitched clay-tile block roof with gable ends and a "
                "brick chimney (scaled per block)",
                (11.0, 8.5, 2.4),
                ("BRICK",),
                _TR["roof"],
            ),
            _part(
                "awning",
                "awning",
                "远景铺面雨棚",
                "sloped metal ground-floor shop awning",
                (4.6, 0.9, 0.35),
                ("BRICK",),
                _TR["awning"],
            ),
            _part(
                "rooftop_tank",
                "fixture",
                "屋顶水箱",
                "legged concrete rooftop water tank with a TV aerial",
                (1.6, 1.6, 1.8),
                ("BRICK",),
                _TR["tank"],
            ),
        ],
        "prop_town_bus_stop_kiosk": [
            _part(
                "roof",
                "roof",
                "候车亭瓦楞顶",
                "sloped corrugated shelter roof on a steel frame",
                (4.8, 1.75, 0.3),
                ("IRON", "DADO_GREEN"),
                [(0.0, 0.0, 2.55, 0.0)],
            ),
            _part(
                "window_unit",
                "window",
                "候车亭挡风玻璃",
                "glazed rear windscreen panel in a green tubular steel frame",
                (1.45, 0.06, 1.6),
                ("GLASS", "DADO_GREEN"),
                _row((-1.5, 0.0, 1.5), 0.78, 0.55, 180.0),
            ),
            _part(
                "sign",
                "sign",
                "站牌线路图",
                "illuminated route map board with frame",
                (1.2, 0.06, 0.9),
                ("WOOD", "DADO_GREEN"),
                [(1.5, 0.7, 1.0, 0.0)],
            ),
            _part(
                "gutter",
                "gutter",
                "候车亭檐沟",
                "front eaves gutter of the shelter roof",
                (4.8, 0.12, 0.12),
                ("IRON",),
                [(0.0, -0.88, 2.5, 0.0)],
            ),
        ],
        "env_alley_courtyard_house": [
            _part(
                "window_unit",
                "window",
                "瓦房钢窗",
                "green steel casement window with glass, curtain, iron bars, opened timber "
                "shutters, concrete sill and lintel",
                (1.6, 0.4, 1.7),
                ("DADO_GREEN", "CHALKBOARD", "CONCRETE", "IRON", "FABRIC"),
                _row((-3.6, -1.35, 1.65, 3.85), 4.1, 0.9, 180.0),
            ),
            _part(
                "door_unit",
                "door",
                "瓦房板门",
                "stepped-jamb front door with panelled leaves, couplets, 福 diamond, ring "
                "knockers and a slide latch",
                (1.42, 0.3, 2.1),
                ("WOOD", "CONCRETE", "IRON"),
                [(0.15, 4.1, 0.42, 180.0)],
            ),
            _part(
                "roof",
                "roof",
                "瓦房屋顶",
                "clay-tile roof with tile ribs, ridge roll, verge boards, rafter tails, chimney, "
                "louvred dormer vent and TV aerial",
                (12.3, 9.4, 2.0),
                ("ROOF", "WOOD", "BRICK"),
                [(0.0, 0.0, 3.4, 0.0)],
            ),
            _part(
                "gutter",
                "gutter",
                "檐口天沟",
                "eaves gutter with brackets and a downpipe",
                (12.3, 0.2, 0.2),
                ("IRON",),
                _eaves(12.3, 4.6, 3.3),
            ),
            _part(
                "awning",
                "awning",
                "门廊瓦檐",
                "tile-roofed timber porch on turned posts with knee braces and a bulkhead lamp",
                (3.2, 1.6, 2.9),
                ("WOOD", "ROOF"),
                [(0.15, 4.9, 0.0, 180.0)],
            ),
        ],
        "env_county_smokestack_boiler": [
            _part(
                "window_unit",
                "window",
                "锅炉房钢窗",
                "steel-framed industrial window with concrete sill and lintel",
                (2.05, 0.16, 2.4),
                ("IRON", "CHALKBOARD", "CONCRETE"),
                _row((3.8, 6.6, 9.4, 12.2), -4.1, 2.32)
                + _row((3.8, 6.6, 9.4, 12.2), 4.1, 2.32, 180.0),
            ),
            _part(
                "door_unit",
                "door",
                "锅炉房推拉铁门",
                "sliding iron door on an overhead track at the gable",
                (3.0, 0.25, 3.6),
                ("IRON",),
                [(14.05, 0.6, 0.45, 90.0)],
            ),
            _part(
                "roof",
                "roof",
                "锅炉房瓦屋顶",
                "clay-tile pitched hall roof with tile ribs and a ridge clerestory monitor",
                (12.6, 9.2, 2.1),
                ("ROOF", "IRON"),
                [(8.0, 0.0, 5.4, 0.0)],
            ),
            _part(
                "gutter",
                "gutter",
                "檐口天沟",
                "eaves gutter with brackets and two downpipes",
                (12.6, 0.2, 0.2),
                ("IRON",),
                [(8.0, -4.6, 5.25, 0.0), (8.0, 4.6, 5.25, 180.0)],
            ),
        ],
        "env_street_newspaper_kiosk": [
            _part(
                "window_unit",
                "window",
                "报刊亭玻璃窗",
                "upper booth glazing between turned corner posts and mullions",
                (2.0, 0.1, 0.9),
                ("GLASS", "DADO_GREEN"),
                [(-0.28, 0.9, 1.1, 180.0)],
            ),
            _part(
                "roof",
                "roof",
                "报刊亭坡顶",
                "pitched kiosk roof with a moulded fascia",
                (2.5, 2.0, 0.5),
                ("DADO_GREEN", "WOOD"),
                [(-0.28, 0.0, 2.24, 0.0)],
            ),
            _part(
                "awning",
                "awning",
                "报刊亭雨檐",
                "striped rain visor on struts with a scalloped valance",
                (2.4, 0.7, 0.35),
                ("BRICK", "PLASTER", "IRON"),
                [(-0.28, 1.1, 1.85, 180.0)],
            ),
            _part(
                "sign",
                "sign",
                "报刊亭招牌",
                "painted fascia name board",
                (2.0, 0.05, 0.3),
                ("PLASTER",),
                [(-0.28, 0.98, 2.2, 180.0)],
            ),
        ],
        "yard_notice_kiosk": [
            _part(
                "roof",
                "roof",
                "宣传栏瓦顶",
                "little gabled barrel clay-tile roof over timber underlay with bargeboards and a "
                "ridge roll",
                (2.46, 1.07, 0.45),
                ("ROOF", "WOOD"),
                [(0.0, 0.0, 1.9, 0.0)],
            ),
            _part(
                "door_unit",
                "door",
                "宣传栏玻璃柜门",
                "glazed cabinet door with stiles, rails, glazing beads, brass knob and hinges",
                (0.95, 0.05, 1.15),
                ("WOOD", "GLASS", "IRON"),
                _row((-0.5, 0.5), -0.2, 0.7) + _row((-0.5, 0.5), 0.2, 0.7, 180.0),
            ),
            _part(
                "sign",
                "sign",
                "宣传栏告示板",
                "pinned-notice board panel carrying the decal",
                (1.9, 0.03, 1.05),
                ("CHALKBOARD",),
                [(0.0, -0.15, 0.75, 0.0), (0.0, 0.15, 0.75, 180.0)],
            ),
        ],
    },
    "demo_cozy_corner_v4": {
        "tea_kiosk_v4": [
            _part(
                "roof",
                "roof",
                "茶亭瓦屋顶",
                "3D interlocking clay-tile pitched kiosk roof with ridge and eaves",
                (2.8, 2.2, 0.65),
                ("ROOF", "TILE", "WOOD"),
                [(0.0, 0.0, 2.3, 0.0)],
            ),
            _part(
                "window_unit",
                "window",
                "茶亭视差暖窗",
                "timber window bay with a warm interior-mapped parallax pane",
                (0.9, 0.12, 1.0),
                ("WOOD", "GLASS"),
                [(0.6, -0.93, 0.95, 0.0)],
            ),
            _part(
                "shopfront",
                "shopfront",
                "茶亭售卖柜台",
                "open service counter with tea set and a noren cloth curtain",
                (1.2, 0.45, 1.25),
                ("WOOD", "FABRIC"),
                [(-0.45, -0.93, 0.8, 0.0)],
            ),
            _part(
                "sign",
                "sign",
                "茶亭双面招牌",
                "double-sided timber name signboard",
                (1.6, 0.06, 0.35),
                ("WOOD",),
                [(0.0, -1.0, 2.15, 0.0)],
            ),
            _part(
                "gutter",
                "gutter",
                "檐口天沟",
                "front eaves gutter with a chain downpipe",
                (2.8, 0.12, 0.12),
                ("IRON", "METAL"),
                [(0.0, -1.1, 2.25, 0.0)],
            ),
        ],
    },
}

PART_KINDS = (
    "window",
    "door",
    "shopfront",
    "roof",
    "gutter",
    "sign",
    "balcony",
    "awning",
    "showcase",
    "fixture",
)


#: Default construction sub-parts per part kind (prompt hints + v3 `subparts` contract).
KIND_SUBPARTS: dict[str, tuple[str, ...]] = {
    "window": ("frame and mullions", "glazing / sash", "sill and lintel"),
    "door": ("frame and jambs", "door leaf / leaves", "threshold step"),
    "shopfront": ("frame and fascia", "glazing or shutters", "counter / stall riser"),
    "roof": ("tile field and ribs", "ridge roll", "eaves and verge trim"),
    "gutter": ("gutter channel", "brackets", "downpipe"),
    "sign": ("sign board", "frame and mounting"),
    "balcony": ("slab and corbels", "parapet / balusters", "hand rail"),
    "awning": ("canopy sheet", "struts and brackets"),
    "showcase": ("cabinet frame", "glass front", "poster panel"),
    "fixture": ("body", "legs and supports"),
}
SPLIT_VIEWS = ["isolated_color", "clay_turnaround_4view", "detail_closeup"]


def sub_asset_id(parent_id: str, suffix: str) -> str:
    return f"{parent_id}_{suffix}"


# --------------------------------------------------------------------------- placement maths


def parent_placements(manifest: dict[str, Any], parent_id: str) -> list[dict[str, Any]]:
    """Parent's own transform first, then its instances / override instances (manifest order)."""
    parent = next(a for a in manifest["assets"] if a["id"] == parent_id)
    out = [{"id": parent_id, "transform": parent["transform"]}]
    for key in ("instances", "override_instances"):
        for inst in manifest.get(key) or []:
            if inst["asset_id"] == parent_id:
                out.append({"id": inst["id"], "transform": inst["transform"]})
    return out


def compose(parent_tf: dict[str, Any], local: Placement) -> dict[str, Any]:
    """World transform of a part at ``local`` = (x, y, z, rz[, scale]) inside ``parent_tf``."""
    px, py, pz = (float(v) for v in parent_tf.get("location_m", (0.0, 0.0, 0.0)))
    rx, ry, rz = (float(v) for v in parent_tf.get("rotation_deg", (0.0, 0.0, 0.0)))
    sx, sy, sz = (float(v) for v in parent_tf.get("scale", (1.0, 1.0, 1.0)))
    if abs(rx) > 1e-6 or abs(ry) > 1e-6:
        raise ValueError("split parents must only rotate about Z")
    lx, ly, lz, lrz = (float(v) for v in local[:4])
    lscale = tuple(float(v) for v in local[4]) if len(local) > 4 else (1.0, 1.0, 1.0)
    a = math.radians(rz)
    x, y = lx * sx, ly * sy
    wx = px + x * math.cos(a) - y * math.sin(a)
    wy = py + x * math.sin(a) + y * math.cos(a)
    wz = pz + lz * sz
    wrz = (rz + lrz + 180.0) % 360.0 - 180.0
    return {
        "location_m": [round(wx, 4), round(wy, 4), round(wz, 4)],
        "rotation_deg": [0.0, 0.0, round(wrz, 4) + 0.0],
        "scale": [round(sx * lscale[0], 4), round(sy * lscale[1], 4), round(sz * lscale[2], 4)],
    }


# --------------------------------------------------------------------------- manifest edit


def _pick_slots(parent_slots: Sequence[str], keys: Sequence[str]) -> list[str]:
    """Parent slots matching ``keys`` (substring, in key order); parent's first slot as fallback."""
    out: list[str] = []
    for key in keys:
        for slot in parent_slots:
            if key in slot and slot not in out:
                out.append(slot)
                break
    return out or list(parent_slots[:1]) or ["SLOT_PRIMARY"]


def split_manifest(
    manifest: dict[str, Any], scene_id: str | None = None
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Return ``(new_manifest, report)`` with every :data:`SPLITS` entry applied (idempotent)."""
    scene_id = scene_id or manifest.get("scene_id")
    plan = SPLITS.get(str(scene_id), {})
    out = copy.deepcopy(manifest)
    if not plan:
        return out, {"scene": scene_id, "parents": [], "sub_assets": [], "instances": 0}
    by_id = {a["id"]: a for a in out["assets"]}
    missing = [p for p in plan if p not in by_id]
    if missing:
        raise KeyError(f"split parents not in manifest: {missing}")

    owned = {sub_asset_id(p, part["suffix"]) for p, parts in plan.items() for part in parts}
    # Drop what a previous run produced, then re-add in a stable order after each parent.
    out["instances"] = [
        i for i in out.get("instances") or [] if not (i.get("split_of") and i["asset_id"] in owned)
    ]
    previous = {a["id"]: a for a in out["assets"] if a["id"] in owned}
    out["assets"] = [a for a in out["assets"] if a["id"] not in owned]

    new_instances: list[dict[str, Any]] = []
    report_subs: list[dict[str, Any]] = []
    assets: list[dict[str, Any]] = []
    for asset in out["assets"]:
        assets.append(asset)
        parts = plan.get(asset["id"])
        if not parts:
            continue
        placements = parent_placements(out, asset["id"])
        slots = list(asset.get("material_slots") or [])
        sub_ids: list[str] = []
        for part in parts:
            sid = sub_asset_id(asset["id"], part["suffix"])
            if len(sid) > 49:
                raise ValueError(f"sub-asset id too long: {sid}")
            sub_ids.append(sid)
            world = [
                (j, k, compose(pl["transform"], local))
                for j, pl in enumerate(placements)
                for k, local in enumerate(part["placements"], start=1)
            ]
            w, d, h = part["dims"]
            sub: dict[str, Any] = {
                "id": sid,
                "name": f"{asset['name']} · {part['name']}",
                "description": f"{part['description']} (part of {asset['name']})",
                "zone": asset.get("zone"),
                "tier": "auto",
                "collection": asset["collection"],
                "source": "bpy_script",
                "dimensions_m": {"width_x": w, "depth_y": d, "height_z": h},
                "transform": world[0][2],
                "material_slots": _pick_slots(slots, part["slot_keys"]),
                "views_required": list(SPLIT_VIEWS),
                "subparts": [{"name": n} for n in KIND_SUBPARTS[part["kind"]]],
                "status": "planned",
                "split_of": asset["id"],
                "split_kind": part["kind"],
            }
            if sub["zone"] is None:
                sub.pop("zone")
            prev = previous.get(sid)
            if prev:  # keep hand-added fields (detail_regions, breakdown, status after rebuild)
                for key, val in prev.items():
                    if key not in ("transform", "split_of", "split_kind", "collection", "zone"):
                        sub[key] = val
            assets.append(sub)
            for pid, k, tf in world[1:]:
                inst: dict[str, Any] = {
                    "id": f"{sid}__p{pid}_{k}",
                    "asset_id": sid,
                    "collection": asset["collection"],
                    "transform": tf,
                    "split_of": asset["id"],
                }
                if asset.get("zone"):
                    inst["zone"] = asset["zone"]
                new_instances.append(inst)
            report_subs.append({"id": sid, "kind": part["kind"], "placements": len(world)})
        bd = dict(asset.get("breakdown") or {})
        bd["sub_assets"] = sub_ids
        asset["breakdown"] = bd
    out["assets"] = assets
    out["instances"] = list(out.get("instances") or []) + new_instances
    ids = [i["id"] for i in out["instances"]]
    if len(ids) != len(set(ids)):
        dup = sorted({i for i in ids if ids.count(i) > 1})[:5]
        raise ValueError(f"duplicate split instance ids: {dup}")
    return out, {
        "scene": scene_id,
        "parents": sorted(plan),
        "sub_assets": report_subs,
        "instances": len(new_instances),
    }


def scaffold_sub_assets(manifest: dict[str, Any], scene_dir: Path) -> list[Path]:
    """Write the starter ``build.py`` (manifest_tool template) for split parts that have none."""
    from tools.manifest_tool import _BUILD_SCRIPT_TEMPLATE

    created: list[Path] = []
    for asset in manifest["assets"]:
        if not asset.get("split_of"):
            continue
        path = scene_dir / "assets" / asset["id"] / "build.py"
        if path.exists():
            continue
        dims = asset["dimensions_m"]
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            _BUILD_SCRIPT_TEMPLATE.format(
                asset_id=asset["id"],
                asset_name=asset["name"],
                width_x=dims["width_x"],
                depth_y=dims["depth_y"],
                height_z=dims["height_z"],
                primary_slot=(asset.get("material_slots") or ["SLOT_PRIMARY"])[0],
            ),
            encoding="utf-8",
        )
        created.append(path)
    return created
