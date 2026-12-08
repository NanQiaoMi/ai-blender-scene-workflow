"""Building specs for the rebuilt box buildings: one source for the shell and its split parts.

Each spec lists the wall shell's openings once; every facade unit is placed **by the opening it
fills** (raw origin = opening bottom centre on the wall face, see ``building_parts``), so the
parent's holes and the sub-assets cannot drift apart. ``tools/asset_split`` turns the spec into
the manifest entries (dims measured from the real piece, placements solved from the raw
origin); each sub-asset's ``build.py`` and the parent's shell read their piece / params / slots
from here.

Pure Python: importing this module builds nothing; :func:`split_parts` measures offline.
"""

from __future__ import annotations

import functools
import math
from collections.abc import Mapping
from typing import Any

from blender_lib.kits.building_parts import raw_origin, turn_of
from blender_lib.kits.exterior import EAVES_DROP, FASCIA_H, GUTTER_R, STRAP_OUT, gutter_rim

PIPE_STANDOFF = 0.11

#: Material slots per part role layout (the order is the piece's ``roles``).
WINDOW_ROLES = ["trim", "glass", "metal", "sill", "interior", "curtain"]
DOOR_ROLES = ["trim", "metal", "sill", "couplet"]
SHOPFRONT_ROLES = ["trim", "glass", "interior", "metal"]
AWNING_ROLES = ["canvas", "canvas_alt", "metal", "bulb"]
BALCONY_ROLES = ["slab", "trim"]
SIGN_ROLES = ["board", "metal"]
ROOF_ROLES = ["roof_tile", "trim", "render"]
GUTTER_ROLES = ["metal", "stone"]
SHELL_ROLES = ["wall", "plinth", "trim"]


def _part(
    suffix: str,
    kind: str,
    name: str,
    description: str,
    piece: str,
    params: dict[str, Any],
    roles: list[str],
    slots: list[str],
    origins: list[tuple[float, float, float, float]],
) -> dict[str, Any]:
    return {
        "suffix": suffix,
        "kind": kind,
        "name": name,
        "description": description,
        "piece": piece,
        "params": params,
        "roles": roles,
        "slots": slots,
        "origins": origins,
    }


def _shophouse() -> dict[str, Any]:
    X, Y, H = 9.4, 7.6, 6.15
    fy, by = -Y / 2, Y / 2
    win = {"width": 1.38, "height": 1.35, "curtain": "both", "room_depth": 1.0}
    front_w = [(x, 4.18) for x in (-2.6, 0.0, 2.6)]
    back_w = [(x, z) for z in (1.05, 4.18) for x in (-2.6, 0.0, 2.6)]
    shop = {"at": -1.65, "width": 3.30, "sill": 0.85, "head": 2.70}
    door = {"at": 1.95, "width": 1.30, "sill": 0.35, "head": 2.60}
    openings = (
        [
            {"side": "front", "at": x, "width": win["width"], "sill": z, "head": z + win["height"]}
            for x, z in front_w
        ]
        + [
            {"side": "back", "at": x, "width": win["width"], "sill": z, "head": z + win["height"]}
            for x, z in back_w
        ]
        + [{"side": "front", **shop}, {"side": "front", **door}]
    )
    roof = {
        "eaves_x": 10.25,
        "eaves_y": 8.48,
        "wall_x": X,
        "wall_y": Y,
        "kind": "gable",
        "pitch_deg": 20.0,
        "chimney": {"x": 2.8, "y": 1.3, "w": 0.52, "d": 0.52, "top": 2.25},
    }
    roof_z = H - EAVES_DROP
    ex, ey = roof["eaves_x"], roof["eaves_y"]
    gy = GUTTER_R + STRAP_OUT
    gz = round(roof_z + FASCIA_H - 0.04 - gutter_rim(True), 4)
    pipe = {
        "x": round(ex / 2 - 0.55, 3),
        "offset": round(ey / 2 + gy - (Y / 2 + PIPE_STANDOFF), 4),
        "drop": gz,
    }
    balcony = {"length": 7.6, "projection": 0.96, "slab_t": 0.12, "rail_h": 0.85}
    rail_face = balcony["projection"] - 0.045 + 0.035
    parts = [
        _part(
            "window_unit",
            "window",
            "骑楼木格窗",
            "green casement window set back in a real reveal: glazed leaves, drip sill, "
            "precast lintel, pleated curtains and a dim room behind",
            "window_unit",
            win,
            WINDOW_ROLES,
            [
                "SLOT_DADO_GREEN",
                "SLOT_GLASS_CLEAR",
                "SLOT_METAL_IRON",
                "SLOT_CONCRETE_AGED",
                "SLOT_CHALKBOARD",
                "SLOT_FABRIC_CURTAIN",
            ],
            [(x, fy, z, 0.0) for x, z in front_w] + [(x, by, z, 180.0) for x, z in back_w],
        ),
        _part(
            "shopfront",
            "shopfront",
            "面馆铺面",
            "noodle-shop glazed screen: posts, sliding sashes with real panes, plank serving "
            "counter on knee brackets, lit kitchen with stock pots behind",
            "shopfront_unit",
            {"width": shop["width"], "height": shop["head"] - shop["sill"], "cols": 4},
            SHOPFRONT_ROLES,
            ["SLOT_WOOD_DESK", "SLOT_GLASS_CLEAR", "SLOT_WALL_PLASTER", "SLOT_METAL_IRON"],
            [(shop["at"], fy, shop["sill"], 0.0)],
        ),
        _part(
            "door_unit",
            "door",
            "木板门",
            "two-leaf plank door in a timber frame: iron straps, ring pulls, stone threshold "
            "and step, red couplets and lintel banner",
            "door_unit",
            {
                "width": door["width"],
                "height": door["head"] - door["sill"],
                "couplets": True,
                "step_drop": door["sill"],
            },
            DOOR_ROLES,
            ["SLOT_WOOD_DESK", "SLOT_METAL_IRON", "SLOT_CONCRETE_AGED", "SLOT_CHALKBOARD"],
            [(door["at"], fy, door["sill"], 0.0)],
        ),
        _part(
            "awning",
            "awning",
            "条纹雨棚",
            "green-and-cream striped canvas on iron ribs and braces, sagging between the ribs, "
            "scalloped valance, enamel-shade bulb",
            "awning_unit",
            {"width": 8.4, "projection": 1.1, "pitch_deg": 16.0, "bulb": True},
            AWNING_ROLES,
            ["SLOT_CURTAIN_FABRIC", "SLOT_FABRIC_CURTAIN", "SLOT_METAL_IRON", "SLOT_WALL_PLASTER"],
            [(0.0, fy, 3.02, 0.0)],
        ),
        _part(
            "balcony",
            "balcony",
            "二楼木栏挑台",
            "cantilevered concrete slab on tapered consoles with a drip nose; timber railing "
            "of posts, handrail, bottom rail and balusters (one missing)",
            "balcony_unit",
            balcony,
            BALCONY_ROLES,
            ["SLOT_CONCRETE_AGED", "SLOT_WOOD_DESK"],
            [(0.0, fy, 3.42, 0.0)],
        ),
        _part(
            "roof",
            "roof",
            "骑楼瓦屋顶",
            "gable roof of barrel clay-tile courses with ridge caps and finials, fascia, soffit, "
            "verges and brick gable infill; corbelled brick chimney with a clay pot",
            "town_roof",
            roof,
            ROOF_ROLES,
            ["SLOT_ROOF_TILE", "SLOT_WOOD_DESK", "SLOT_BRICK_RED"],
            [(0.0, 0.0, roof_z, 0.0)],
        ),
        _part(
            "gutter",
            "gutter",
            "檐口天沟",
            "half-round eaves gutter on strap hangers with stop ends and an outlet, cast-iron "
            "downpipe with sockets, wall clips and a splash stone",
            "eaves_gutter",
            {"length": ex, "downpipe": pipe},
            GUTTER_ROLES,
            ["SLOT_METAL_IRON", "SLOT_CONCRETE_AGED"],
            [(0.0, -(ey / 2 + gy), gz, 0.0), (0.0, ey / 2 + gy, gz, 180.0)],
        ),
        _part(
            "sign",
            "sign",
            "骑楼招牌",
            "painted timber signboard with a moulded frame on iron standoffs, hung on the "
            "balcony railing; painted face is the `_Face` decal child",
            "sign_unit",
            {"width": 5.2, "height": 0.82, "standoff": 0.04},
            SIGN_ROLES,
            ["SLOT_WOOD_DESK", "SLOT_METAL_IRON"],
            [(0.0, fy - rail_face, 3.50, 0.0)],
        ),
    ]
    shell = {
        "x": X,
        "y": Y,
        "wall_h": H,
        "wall_t": 0.24,
        "plinth_h": 0.35,
        "belts": [3.32],
        "belt_skip": ["front"],
        "openings": openings,
    }
    # Hand-built props (scene build.py, not a kit piece): bbox bottom centre in the parent frame
    # and size, both measured in Blender; the build refuses to save if the origin drifts.
    street_life = {
        "suffix": "street_life",
        "kind": "props",
        "name": "街边生活杂物",
        "description": "noodle table and two stools on the pavement, leaning shutter boards, a "
        "quilt and towels thrown over a bamboo pole, a birdcage on a wall hook, a geranium pot",
        "origin": STREET_LIFE_ORIGIN,
        "dims": STREET_LIFE_DIMS,
        "slots": [
            "SLOT_WOOD_DESK",
            "SLOT_METAL_IRON",
            "SLOT_FABRIC_CURTAIN",
            "SLOT_FOLIAGE_LEAF",
            "SLOT_CHALKBOARD",
            "SLOT_WALL_PLASTER",
        ],
    }
    return {
        "shell": shell,
        "shell_roles": SHELL_ROLES,
        "parts": parts,
        "street_life": street_life,
    }


STREET_LIFE_ORIGIN = (-0.69, -4.644, 0.0)
STREET_LIFE_DIMS = (6.562, 1.692, 5.529)


SPECS = {"env_town_two_story_shophouse": _shophouse}


@functools.cache
def building_spec(parent_id: str) -> dict[str, Any]:
    return SPECS[parent_id]()


def part_spec(asset_id: str) -> dict[str, Any]:
    """``{piece, params, roles, slots}`` of a sub-asset id ``<parent>_<suffix>``."""
    for parent in SPECS:
        if asset_id.startswith(parent + "_"):
            suffix = asset_id[len(parent) + 1 :]
            for part in building_spec(parent)["parts"]:
                if part["suffix"] == suffix:
                    return part
    raise KeyError(f"no building part spec for {asset_id!r}")


def _rot(rz: float, v: tuple[float, float, float]) -> tuple[float, float, float]:
    a = math.radians(rz)
    c, s = math.cos(a), math.sin(a)
    return (c * v[0] - s * v[1], s * v[0] + c * v[1], v[2])


@functools.cache
def split_parts(parent_id: str) -> tuple[dict[str, Any], ...]:
    """The spec's parts in ``tools.asset_split`` form: measured dims, solved placements."""
    from blender_lib.kits.measure import measure_piece

    out = []
    for part in building_spec(parent_id)["parts"]:
        slots = list(part["slots"])
        m = measure_piece(part["piece"], dict(part["params"]), list(part["roles"]), slots)
        off = raw_origin(part["piece"], part["params"], part["roles"])
        placements = []
        for ox, oy, oz, rz in part["origins"]:
            d = _rot(rz, off)
            placements.append((round(ox - d[0], 4), round(oy - d[1], 4), round(oz - d[2], 4), rz))
        out.append(
            {
                "suffix": part["suffix"],
                "kind": part["kind"],
                "name": part["name"],
                "description": part["description"],
                "dims": tuple(round(v, 3) for v in m["size"]),
                "slot_keys": (),
                "slots": slots,
                "placements": placements,
            }
        )
    return tuple(out)


def shell_spec(parent_id: str) -> Mapping[str, Any]:
    return building_spec(parent_id)["shell"]


def street_life_spec(parent_id: str) -> Mapping[str, Any]:
    return building_spec(parent_id)["street_life"]


def street_life_part(parent_id: str) -> dict[str, Any]:
    """The street-life props in ``tools.asset_split`` form (one placement at its origin)."""
    s = street_life_spec(parent_id)
    ox, oy, oz = s["origin"]
    return {
        "suffix": s["suffix"],
        "kind": s["kind"],
        "name": s["name"],
        "description": s["description"],
        "dims": tuple(s["dims"]),
        "slot_keys": (),
        "slots": list(s["slots"]),
        "placements": [(ox, oy, oz, 0.0)],
    }


__all__ = [
    "SPECS",
    "building_spec",
    "part_spec",
    "shell_spec",
    "split_parts",
    "street_life_part",
    "street_life_spec",
    "turn_of",
]
