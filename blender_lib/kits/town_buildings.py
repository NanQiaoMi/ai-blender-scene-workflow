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
        "shell_slots": ["SLOT_BRICK_RED", "SLOT_CONCRETE_AGED", "SLOT_STUCCO_EXTERIOR"],
        "parts": parts,
        "street_life": street_life,
    }


STREET_LIFE_ORIGIN = (-0.69, -4.644, 0.0)
STREET_LIFE_DIMS = (6.562, 1.692, 5.529)


# --------------------------------------------------------------------------- shared builders

WINDOW_SLOTS = [
    "SLOT_DADO_GREEN",
    "SLOT_GLASS_CLEAR",
    "SLOT_METAL_IRON",
    "SLOT_CONCRETE_AGED",
    "SLOT_CHALKBOARD",
    "SLOT_FABRIC_CURTAIN",
]
GLAZED_DOOR_ROLES = ["trim", "metal", "sill", "glass"]
GLAZED_DOOR_SLOTS = ["SLOT_WOOD_DESK", "SLOT_METAL_IRON", "SLOT_CONCRETE_AGED", "SLOT_GLASS_CLEAR"]
PLANK_DOOR_SLOTS = ["SLOT_WOOD_DESK", "SLOT_METAL_IRON", "SLOT_CONCRETE_AGED", "SLOT_CHALKBOARD"]
CANOPY_ROLES = ["slab", "metal", "bulb"]
CANOPY_SLOTS = ["SLOT_CONCRETE_AGED", "SLOT_METAL_IRON", "SLOT_WALL_PLASTER"]
POSTER_ROLES = ["trim", "glass", "poster", "metal"]
FIXTURE_ROOF_ROLES = ["roof_tile", "trim", "render", "brick", "metal", "glass"]
FIXTURE_ROOF_SLOTS = [
    "SLOT_ROOF_TILE",
    "SLOT_WOOD_DESK",
    "SLOT_CONCRETE_AGED",
    "SLOT_BRICK_RED",
    "SLOT_METAL_IRON",
    "SLOT_GLASS_CLEAR",
]
CIVIC_SHELL_ROLES = ["wall", "plinth", "trim", "render", "emblem"]


def _op(side: str, at: float, width: float, sill: float, height: float) -> dict[str, Any]:
    return {"side": side, "at": at, "width": width, "sill": sill, "head": round(sill + height, 4)}


def _face(cx: float, cy: float, x: float, y: float, side: str, at: float) -> tuple[float, float]:
    if side == "front":
        return cx + at, cy - y / 2
    if side == "back":
        return cx + at, cy + y / 2
    if side == "right":
        return cx + x / 2, cy + at
    return cx - x / 2, cy + at


SIDE_RZ = {"front": 0.0, "back": 180.0, "right": 90.0, "left": -90.0}


def _origins(blk: Mapping[str, Any], ops: list[dict[str, Any]]) -> list[tuple]:
    """Unit origins (building frame) for openings of one block: bottom centre on the face."""
    out = []
    for o in ops:
        x, y = _face(blk.get("cx", 0.0), blk.get("cy", 0.0), blk["x"], blk["y"], o["side"], o["at"])
        out.append((round(x, 4), round(y, 4), o["sill"], SIDE_RZ[o["side"]]))
    return out


def _roof_gutter(
    *,
    name: str,
    wall: tuple[float, float],
    eaves: tuple[float, float],
    pitch: float,
    wall_h: float,
    centre: tuple[float, float] = (0.0, 0.0),
    gutter_sides: tuple[str, ...] = ("front", "back"),
    extra: Mapping[str, Any] | None = None,
    suffix: str = "roof",
    slots: list[str] | None = None,
    description: str = "",
) -> list[dict[str, Any]]:
    """Roof part (+ optional chimneys / tank / solar) and the gutter part hung on its eaves."""
    X, Y = wall
    ex, ey = eaves
    cx, cy = centre
    roof = {
        "eaves_x": ex,
        "eaves_y": ey,
        "wall_x": X,
        "wall_y": Y,
        "kind": "gable",
        "pitch_deg": pitch,
        **(extra or {}),
    }
    roof_z = round(wall_h - EAVES_DROP, 4)
    fixtures = bool(extra and ({"tank", "solar"} & set(extra)))
    parts = [
        _part(
            suffix,
            "roof",
            name,
            description
            or "gable roof of barrel clay-tile courses with ridge caps and finials, fascia, "
            "soffit, verges and brick gable infill",
            "town_roof",
            roof,
            FIXTURE_ROOF_ROLES if fixtures else ROOF_ROLES,
            slots
            or (
                FIXTURE_ROOF_SLOTS
                if fixtures
                else ["SLOT_ROOF_TILE", "SLOT_WOOD_DESK", "SLOT_BRICK_RED"]
            ),
            [(cx, cy, roof_z, 0.0)],
        )
    ]
    if gutter_sides:
        gy = GUTTER_R + STRAP_OUT
        gz = round(roof_z + FASCIA_H - 0.04 - gutter_rim(True), 4)
        pipe = {
            "x": round(ex / 2 - 0.55, 3),
            "offset": round(ey / 2 + gy - (Y / 2 + PIPE_STANDOFF), 4),
            "drop": gz,
        }
        origins = []
        if "front" in gutter_sides:
            origins.append((cx, round(cy - (ey / 2 + gy), 4), gz, 0.0))
        if "back" in gutter_sides:
            origins.append((cx, round(cy + ey / 2 + gy, 4), gz, 180.0))
        parts.append(
            _part(
                "gutter" if suffix == "roof" else f"{suffix}_gutter",
                "gutter",
                "檐口天沟",
                "half-round eaves gutter on strap hangers with stop ends and an outlet, cast-iron "
                "downpipe with sockets, wall clips and a splash stone",
                "eaves_gutter",
                {"length": ex, "downpipe": pipe},
                GUTTER_ROLES,
                ["SLOT_METAL_IRON", "SLOT_CONCRETE_AGED"],
                origins,
            )
        )
    return parts


def _window_part(suffix: str, name: str, desc: str, params: dict, origins: list) -> dict:
    return _part(
        suffix,
        "window",
        name,
        desc,
        "window_unit",
        params,
        WINDOW_ROLES,
        list(WINDOW_SLOTS),
        origins,
    )


# --------------------------------------------------------------------------- supply co-op


def _supply_coop() -> dict[str, Any]:
    X, Y, H, PL = 17.6, 9.8, 7.25, 0.45
    blk: dict[str, Any] = {"cx": 0.0, "cy": 0.0, "x": X, "y": Y}
    win = {"width": 1.75, "height": 1.65, "curtain": "left", "room_depth": 1.0}
    front_w = [_op("front", x, 1.75, 4.85, 1.65) for x in (-6.3, -3.2, 0.0, 3.2, 6.3)]
    back_w = [
        _op("back", x, 1.75, z, 1.65) for z in (1.35, 4.85) for x in (-6.4, -3.2, 0.0, 3.2, 6.4)
    ]
    shops = [_op("front", x, 3.2, 1.0, 2.05) for x in (-6.3, 6.3)]
    door = [_op("front", 0.0, 2.35, PL, 2.55)]
    blk.update(
        wall_h=H,
        wall_t=0.24,
        plinth_h=PL,
        belts=[3.88],
        openings=front_w + back_w + shops + door,
        pilasters=[
            {"side": "front", "at": x, "w": 0.48, "proud": 0.26}
            for x in (-8.2, -4.4, -2.0, 2.0, 4.4, 8.2)
        ],
        parapet={
            "side": "front",
            "steps": [[X + 0.36, 0.62], [7.6, 0.58], [4.2, 0.48]],
            "proud": 0.14,
            "t": 0.36,
            "star": 0.3,
        },
        steps=[{"side": "front", "at": 0.0, "width": 3.4, "n": 3}],
    )
    fy = -Y / 2
    canopy = {"width": 6.2, "projection": 1.45, "thick_wall": 0.24, "thick_edge": 0.14, "lamps": 4}
    canopy_z = 3.25
    parts = [
        _window_part(
            "window_unit",
            "供销社钢窗",
            "green casement window set back in a real reveal: glazed leaves, drip sill, "
            "precast lintel, a curtain and a dim room behind",
            win,
            _origins(blk, front_w + back_w),
        ),
        _part(
            "shopfront",
            "shopfront",
            "供销社橱窗",
            "wide glazed display screen: timber posts, sashes with real panes, plank sill "
            "counter on brackets, lit goods room with stock behind",
            "shopfront_unit",
            {"width": 3.2, "height": 2.05, "cols": 4},
            SHOPFRONT_ROLES,
            ["SLOT_WOOD_DESK", "SLOT_GLASS_CLEAR", "SLOT_WALL_PLASTER", "SLOT_METAL_IRON"],
            _origins(blk, shops),
        ),
        _part(
            "door_unit",
            "door",
            "供销社双开玻璃门",
            "double-leaf glazed entrance door: stile-and-rail leaves with real glass, fielded "
            "bottom panels, push bars and kick plates, glazed transom",
            "door_unit",
            {"width": 2.35, "height": 2.55, "leaf": "glazed", "transom": 0.5, "step_drop": 0.0},
            GLAZED_DOOR_ROLES,
            list(GLAZED_DOOR_SLOTS),
            _origins(blk, door),
        ),
        _part(
            "awning",
            "awning",
            "入口混凝土雨篷",
            "cantilevered concrete entrance canopy, thicker at the wall, upstand lip and drip, "
            "four opal globe lamps underneath",
            "canopy_unit",
            canopy,
            CANOPY_ROLES,
            list(CANOPY_SLOTS),
            [(0.0, fy, canopy_z, 0.0)],
        ),
        _part(
            "sign",
            "sign",
            "供销社招牌",
            "plank name board standing on the canopy on iron posts and back braces; painted "
            "face is the `_Face` decal child",
            "sign_unit",
            {"width": 5.6, "height": 0.9, "standoff": 0.04, "legs": 0.22},
            SIGN_ROLES,
            ["SLOT_WOOD_DESK", "SLOT_METAL_IRON"],
            [(0.0, round(fy - canopy["projection"] + 0.3, 4), canopy_z + 0.24, 0.0)],
        ),
        *_roof_gutter(
            name="供销社瓦屋顶",
            wall=(X, Y),
            eaves=(X + 0.3, Y + 0.2),
            pitch=22.0,
            wall_h=H,
            gutter_sides=("back",),
            extra={
                "chimneys": [
                    {"x": -5.5, "y": 2.4, "w": 0.56, "d": 0.56, "top": 2.6},
                    {"x": 5.5, "y": 2.4, "w": 0.56, "d": 0.56, "top": 2.6},
                ],
                "tank": {"x": 2.6, "y": 0.0, "w": 1.6, "d": 1.4, "h": 1.0},
            },
            description="gable roof of barrel clay-tile courses behind the front pediment, ridge "
            "caps, brick gable infill, two corbelled chimneys, a legged concrete water tank with "
            "a TV aerial",
        ),
    ]
    return {
        "shell": {"blocks": [blk]},
        "shell_roles": CIVIC_SHELL_ROLES[:3] + ["render", "emblem"],
        "shell_slots": [
            "SLOT_BRICK_RED",
            "SLOT_CONCRETE_AGED",
            "SLOT_STUCCO_EXTERIOR",
            "SLOT_WALL_PLASTER",
            "SLOT_CHALKBOARD",
        ],
        "parts": parts,
    }


# --------------------------------------------------------------------------- post & clinic


def _post_clinic() -> dict[str, Any]:
    X, Y, H, PL = 14.0, 8.2, 6.58, 0.38
    blk: dict[str, Any] = {"cx": 0.0, "cy": 0.0, "x": X, "y": Y}
    xs = (-4.8, -1.6, 1.6, 4.8)
    wins = [_op(side, x, 1.48, 4.42, 1.42) for side in ("front", "back") for x in xs]
    shop = [_op("front", -3.5, 4.4, 1.02, 1.75)]
    door = [_op("front", 3.7, 1.56, PL, 2.25)]
    blk.update(
        wall_h=H,
        wall_t=0.24,
        plinth_h=PL,
        upper_z=3.63,
        belts=[3.53],
        belt_skip=["front"],
        openings=wins + shop + door,
        portico={
            "side": "front",
            "at": 3.7,
            "width": 3.4,
            "depth": 1.2,
            "height": 2.95,
            "slab_t": 0.30,
            "emblem": "cross",
            "platform_h": PL,
        },
    )
    fy = -Y / 2
    balcony = {"length": 11.6, "projection": 1.05, "slab_t": 0.14, "rail_h": 0.85, "rail": "iron"}
    rail_face = balcony["projection"] - 0.04 + 0.022
    parts = [
        _window_part(
            "window_unit",
            "邮电卫生所窗",
            "green casement window set back in the rendered upper wall: glazed leaves, drip "
            "sill, lintel, pleated curtains, dim room behind",
            {"width": 1.48, "height": 1.42, "curtain": "both", "room_depth": 1.0},
            _origins(blk, wins),
        ),
        _part(
            "shopfront",
            "shopfront",
            "邮局柜台窗",
            "post-office counter screen: posts and sashes with real panes, plank counter on "
            "brackets, lit sorting room behind",
            "shopfront_unit",
            {"width": 4.4, "height": 1.75, "cols": 5},
            SHOPFRONT_ROLES,
            ["SLOT_DADO_GREEN", "SLOT_GLASS_CLEAR", "SLOT_WALL_PLASTER", "SLOT_METAL_IRON"],
            _origins(blk, shop),
        ),
        _part(
            "door_unit",
            "door",
            "卫生所入口门",
            "two-leaf glazed clinic door: stile-and-rail leaves with real glass, fielded "
            "bottom panels, push bars and kick plates",
            "door_unit",
            {"width": 1.56, "height": 2.25, "leaf": "glazed", "step_drop": 0.0},
            GLAZED_DOOR_ROLES,
            list(GLAZED_DOOR_SLOTS),
            _origins(blk, door),
        ),
        _part(
            "awning",
            "awning",
            "邮局绿雨棚",
            "green corrugated-metal awning on iron ribs and braces, rolled edges, an "
            "enamel-shade bulb",
            "awning_unit",
            {"width": 5.0, "projection": 1.0, "pitch_deg": 18.0, "bulb": True, "cover": "metal"},
            AWNING_ROLES,
            ["SLOT_DADO_GREEN", "SLOT_DADO_GREEN", "SLOT_METAL_IRON", "SLOT_WALL_PLASTER"],
            [(-3.5, fy, 3.0, 0.0)],
        ),
        _part(
            "balcony",
            "balcony",
            "二楼外廊",
            "second-floor gallery: cantilevered slab on tapered consoles with a drip nose, "
            "round iron balusters between a tube handrail and a flat bar (one missing)",
            "balcony_unit",
            balcony,
            BALCONY_ROLES,
            ["SLOT_CONCRETE_AGED", "SLOT_METAL_IRON"],
            [(0.0, fy, 3.56, 0.0)],
        ),
        _part(
            "sign",
            "sign",
            "邮电所招牌",
            "plank signboard with a moulded frame on iron standoffs, hung on the gallery "
            "railing; painted face is the `_Face` decal child",
            "sign_unit",
            {"width": 5.2, "height": 0.8, "standoff": 0.04},
            SIGN_ROLES,
            ["SLOT_WOOD_DESK", "SLOT_METAL_IRON"],
            [(-0.6, round(fy - rail_face, 4), 3.72, 0.0)],
        ),
        *_roof_gutter(
            name="邮电卫生所瓦屋顶",
            wall=(X, Y),
            eaves=(14.85, 9.1),
            pitch=21.0,
            wall_h=H,
            extra={
                "chimney": {"x": 4.5, "y": 2.0, "w": 0.52, "d": 0.52, "top": 2.2},
                "solar": {"x": -3.0, "y": -3.1, "tubes": 14, "length": 1.5, "tilt": 38.0},
            },
            description="gable roof of barrel clay-tile courses with ridge caps, brick gable "
            "infill, a corbelled chimney and an evacuated-tube solar water heater",
        ),
    ]
    street_life = {
        "suffix": "street_life",
        "kind": "props",
        "name": "邮局门前杂物",
        "description": "green pillar mailbox on the kerb, a quilt and towels over a bamboo pole on "
        "the gallery, geranium pots on the gallery slab",
        "origin": CLINIC_LIFE_ORIGIN,
        "dims": CLINIC_LIFE_DIMS,
        "slots": [
            "SLOT_WOOD_DESK",
            "SLOT_METAL_IRON",
            "SLOT_FABRIC_CURTAIN",
            "SLOT_FOLIAGE_LEAF",
            "SLOT_CHALKBOARD",
            "SLOT_WALL_PLASTER",
            "SLOT_DADO_GREEN",
        ],
    }
    return {
        "shell": {"blocks": [blk]},
        "shell_roles": CIVIC_SHELL_ROLES,
        "shell_slots": [
            "SLOT_BRICK_RED",
            "SLOT_CONCRETE_AGED",
            "SLOT_WALL_PLASTER",
            "SLOT_STUCCO_EXTERIOR",
            "SLOT_CHALKBOARD",
        ],
        "parts": parts,
        "street_life": street_life,
    }


CLINIC_LIFE_ORIGIN = (-1.096, -4.729, 0.0)
CLINIC_LIFE_DIMS = (10.927, 1.262, 5.806)


# --------------------------------------------------------------------------- cinema


def _cinema_hall() -> dict[str, Any]:
    X, Y, H, PL = 18.8, 12.2, 8.40, 0.55
    blk: dict[str, Any] = {"cx": 0.0, "cy": 0.0, "x": X, "y": Y}
    foyer = [_op("front", x, 1.68, 5.15, 2.25) for x in (-6.8, -3.75, 0.0, 3.75, 6.8)]
    ys = (-2.5, 0.1, 2.7, 5.0)
    clere = [_op(side, y, 1.35, 5.45, 1.45) for side in ("right", "left") for y in ys]
    doors = [_op("front", x, 1.24, PL, 2.55) for x in (-1.45, 0.0, 1.45)]
    blk.update(
        wall_h=H,
        wall_t=0.24,
        plinth_h=PL,
        belts=[4.35],
        openings=foyer + clere + doors,
        pilasters=[
            {"side": "front", "at": x, "w": 0.58, "proud": 0.34}
            for x in (-8.6, -5.0, -2.5, 2.5, 5.0, 8.6)
        ]
        + [
            {"side": side, "at": y, "w": 0.52, "proud": 0.34, "z1": H - 0.15}
            for side in ("right", "left")
            for y in (-3.8, -1.2, 1.4, 4.0)
        ],
        parapet={
            "side": "front",
            "steps": [[X + 0.36, 0.72], [8.8, 0.82], [4.4, 0.56]],
            "proud": 0.14,
            "t": 0.36,
            "star": 0.4,
            "alternate": True,
        },
        steps=[{"side": "front", "at": 0.0, "width": 6.0, "n": 4}],
    )
    fy = -Y / 2
    canopy = {"width": 11.2, "projection": 2.1, "thick_wall": 0.30, "thick_edge": 0.16, "lamps": 5}
    canopy_z = 3.35
    posters = [(x, fy, 1.05, 0.0) for x in (-6.8, -3.75, 3.75, 6.8)]
    parts = [
        _window_part(
            "window_unit",
            "影剧院门厅高窗",
            "tall foyer casement window set back in a real reveal: glazed leaves, drip "
            "sill, precast lintel, the dim foyer behind",
            {"width": 1.68, "height": 2.25, "room_depth": 1.2},
            _origins(blk, foyer),
        ),
        _window_part(
            "clerestory_window",
            "观众厅侧高窗",
            "auditorium clerestory casement between brick buttresses: glazed leaves, drip "
            "sill, lintel, dark hall behind",
            {"width": 1.35, "height": 1.45, "room_depth": 1.0},
            _origins(blk, clere),
        ),
        _part(
            "door_unit",
            "door",
            "影剧院门厅门",
            "glazed timber foyer door: stile-and-rail leaf with real glass, fielded bottom "
            "panel, push bar, kick plate, glazed transom",
            "door_unit",
            {
                "width": 1.24,
                "height": 2.55,
                "leaf": "glazed",
                "leaves": 1,
                "transom": 0.45,
                "step_drop": 0.0,
                "lintel": False,
            },
            GLAZED_DOOR_ROLES,
            list(GLAZED_DOOR_SLOTS),
            _origins(blk, doors),
        ),
        _part(
            "poster_case",
            "showcase",
            "电影海报橱窗",
            "wall-hung lit poster showcase: timber carcass, moulded glazed front frame, poster "
            "panel, hood with a strip lamp",
            "poster_case_unit",
            {"width": 1.65, "height": 2.05, "depth": 0.14},
            POSTER_ROLES,
            ["SLOT_WOOD_DESK", "SLOT_GLASS_CLEAR", "SLOT_CHALKBOARD", "SLOT_METAL_IRON"],
            posters,
        ),
        _part(
            "awning",
            "awning",
            "影剧院悬挑雨篷",
            "cantilevered concrete marquee canopy, thicker at the wall, upstand lip and drip, "
            "five opal globe lamps underneath",
            "canopy_unit",
            canopy,
            CANOPY_ROLES,
            list(CANOPY_SLOTS),
            [(0.0, fy, canopy_z, 0.0)],
        ),
        _part(
            "sign",
            "sign",
            "影剧院招牌",
            "plank cinema name board standing on the marquee on iron posts and back braces; "
            "painted face is the `_Face` decal child",
            "sign_unit",
            {"width": 7.0, "height": 1.1, "standoff": 0.04, "legs": 0.25, "lamps": 5},
            SIGN_ROLES,
            ["SLOT_WOOD_DESK", "SLOT_METAL_IRON"],
            [(0.0, round(fy - canopy["projection"] + 0.35, 4), canopy_z + 0.30, 0.0)],
        ),
        *_roof_gutter(
            name="影剧院瓦屋顶",
            wall=(X, Y),
            eaves=(X + 0.3, Y + 0.2),
            pitch=21.0,
            wall_h=H,
            gutter_sides=("back",),
            description="large gable roof of barrel clay-tile courses behind the front pediment, "
            "ridge caps and brick gable infill",
        ),
    ]
    return {
        "shell": {"blocks": [blk]},
        "shell_roles": CIVIC_SHELL_ROLES,
        "shell_slots": [
            "SLOT_BRICK_RED",
            "SLOT_CONCRETE_AGED",
            "SLOT_STUCCO_EXTERIOR",
            "SLOT_WALL_PLASTER",
            "SLOT_CHALKBOARD",
        ],
        "parts": parts,
    }


# --------------------------------------------------------------------------- courtyard


def _courtyard_compound() -> dict[str, Any]:
    main: dict[str, Any] = {"cx": 0.0, "cy": 2.85, "x": 13.2, "y": 5.2}
    east: dict[str, Any] = {"cx": 4.4, "cy": -1.8, "x": 4.4, "y": 3.8}
    main_w = [_op("front", x, 1.24, 0.87, 1.24) for x in (-4.224, -1.408, 1.408, 4.224)]
    house_door = [_op("front", 0.0, 1.0, 0.34, 2.05)]
    east_w = [_op("front", x, 1.24, 0.87, 1.24) for x in (-1.408, 1.408)]
    main.update(wall_h=3.25, wall_t=0.24, plinth_h=0.34, openings=main_w + house_door)
    east.update(wall_h=2.75, wall_t=0.24, plinth_h=0.34, openings=east_w)
    yg = -5.46
    gate_t, gate_w, gate_h = 0.56, 1.7, 2.4
    walls = [
        {"a": (-6.76, -5.6), "b": (-6.76, 0.25), "t": 0.28, "h": 2.25},
        {"a": (6.76, 0.25), "b": (6.76, -5.6), "t": 0.28, "h": 2.25},
        {"a": (-6.9, yg), "b": (-1.75, yg), "t": 0.28, "h": 2.25},
        {"a": (1.75, yg), "b": (6.9, yg), "t": 0.28, "h": 2.25},
        {
            "a": (-1.75, yg),
            "b": (1.75, yg),
            "t": gate_t,
            "h": 2.76,
            "coping": False,
            "holes": [(1.75 - gate_w / 2, 1.75 + gate_w / 2, 0.0, gate_h)],
        },
    ]
    shell = {
        "blocks": [main, east],
        "walls": walls,
        "paving": {"rect": (-6.62, 6.62, -5.18, 0.25), "h": 0.06, "slab": 0.6},
    }
    win = {"width": 1.24, "height": 1.24, "curtain": "both", "room_depth": 1.0}
    parts = [
        _window_part(
            "window_unit",
            "院落正房木格窗",
            "green casement window set back in a brick wing: glazed leaves, drip sill, "
            "lintel, pleated curtains, dim room behind",
            win,
            _origins(main, main_w) + _origins(east, east_w),
        ),
        _part(
            "door_unit",
            "door",
            "门楼木板双开门",
            "two-leaf plank gate in the gatehouse: iron straps, ring pulls, stone threshold, "
            "red couplets and lintel banner",
            "door_unit",
            {
                "width": gate_w,
                "height": gate_h,
                "couplets": True,
                "wall_t": gate_t,
                "lintel": False,
                "step_drop": 0.0,
            },
            DOOR_ROLES,
            list(PLANK_DOOR_SLOTS),
            [(0.0, round(yg - gate_t / 2, 4), 0.0, 0.0)],
        ),
        _part(
            "house_door",
            "door",
            "正房木板门",
            "single plank house door in a timber frame: iron straps, ring pull, stone threshold "
            "and step, red couplets",
            "door_unit",
            {"width": 1.0, "height": 2.05, "leaves": 1, "couplets": True, "step_drop": 0.34},
            DOOR_ROLES,
            list(PLANK_DOOR_SLOTS),
            _origins(main, house_door),
        ),
        *_roof_gutter(
            name="正房瓦屋顶",
            wall=(13.2, 5.2),
            eaves=(13.8, 6.0),
            pitch=30.0,
            wall_h=3.25,
            centre=(0.0, 2.85),
            gutter_sides=("back",),
            extra={"chimney": {"x": -3.4, "y": 0.95, "w": 0.52, "d": 0.52, "top": 2.3}},
            description="single-storey wing roof of barrel clay-tile courses, ridge caps, brick "
            "gable infill and a corbelled chimney",
        ),
        *_roof_gutter(
            name="厢房瓦屋顶",
            wall=(4.4, 3.8),
            eaves=(4.8, 4.0),
            pitch=26.0,
            wall_h=2.75,
            centre=(4.4, -1.8),
            gutter_sides=(),
            suffix="side_roof",
            description="kitchen-wing roof of barrel clay-tile courses with ridge caps and brick "
            "gable infill",
        ),
        *_roof_gutter(
            name="门楼瓦顶",
            wall=(3.5, gate_t),
            eaves=(4.1, 1.4),
            pitch=28.0,
            wall_h=2.76,
            centre=(0.0, yg),
            gutter_sides=(),
            suffix="gate_roof",
            description="small gatehouse roof of barrel clay-tile courses with ridge caps and "
            "verges",
        ),
    ]
    return {
        "shell": shell,
        "shell_roles": ["wall", "plinth", "trim", "coping"],
        "shell_slots": [
            "SLOT_BRICK_RED",
            "SLOT_CONCRETE_AGED",
            "SLOT_STUCCO_EXTERIOR",
            "SLOT_ROOF_TILE",
        ],
        "parts": parts,
        "street_life": {
            "suffix": "yard_life",
            "kind": "props",
            "name": "院内生活杂物",
            "description": "timber grape trellis with leafy vines, glazed water vat with a wooden "
            "lid and gourd ladle, quilt and towels on a bamboo pole on forked props, a geranium "
            "pot and a red paper lantern over the house door",
            "origin": YARD_LIFE_ORIGIN,
            "dims": YARD_LIFE_DIMS,
            "slots": [
                "SLOT_WOOD_DESK",
                "SLOT_METAL_IRON",
                "SLOT_FABRIC_CURTAIN",
                "SLOT_FOLIAGE_LEAF",
                "SLOT_CHALKBOARD",
                "SLOT_WALL_PLASTER",
                "SLOT_CONCRETE_AGED",
            ],
        },
    }


YARD_LIFE_ORIGIN = (-2.228, -2.36, -0.004)
YARD_LIFE_DIMS = (8.085, 5.22, 2.912)


SPECS = {
    "env_town_two_story_shophouse": _shophouse,
    "env_town_supply_coop": _supply_coop,
    "env_town_post_clinic": _post_clinic,
    "env_town_cinema_hall": _cinema_hall,
    "env_town_courtyard_compound": _courtyard_compound,
}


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

    so = shell_offset_of(parent_id)
    out = []
    for part in building_spec(parent_id)["parts"]:
        slots = list(part["slots"])
        m = measure_piece(part["piece"], dict(part["params"]), list(part["roles"]), slots)
        off = raw_origin(part["piece"], part["params"], part["roles"])
        placements = []
        for ox, oy, oz, rz in part["origins"]:
            d = _rot(rz, off)
            placements.append(
                (
                    round(ox + so[0] - d[0], 4),
                    round(oy + so[1] - d[1], 4),
                    round(oz + so[2] - d[2], 4),
                    rz,
                )
            )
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


@functools.cache
def shell_offset_of(parent_id: str) -> tuple[float, float, float]:
    """Building-frame origin in the parent's (bottom-centred) asset frame."""
    from blender_lib.kits.building_parts import shell_offset

    spec = building_spec(parent_id)
    mi = {r: i for i, r in enumerate(spec["shell_roles"])}
    return shell_offset(spec["shell"], mi)


def street_life_spec(parent_id: str) -> Mapping[str, Any]:
    return building_spec(parent_id)["street_life"]


def spec_split_parts(parent_id: str) -> list[dict[str, Any]]:
    """Every sub-asset of a spec-built parent in ``tools.asset_split`` form."""
    parts = list(split_parts(parent_id))
    if building_spec(parent_id).get("street_life"):
        parts.append(street_life_part(parent_id))
    return parts


def street_life_part(parent_id: str) -> dict[str, Any]:
    """The street-life props in ``tools.asset_split`` form (one placement at its origin)."""
    s = street_life_spec(parent_id)
    so = shell_offset_of(parent_id)
    ox, oy, oz = (o + d for o, d in zip(s["origin"], so, strict=True))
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
    "shell_offset_of",
    "shell_spec",
    "spec_split_parts",
    "split_parts",
    "street_life_part",
    "street_life_spec",
    "turn_of",
]
