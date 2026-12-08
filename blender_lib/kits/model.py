"""Shared data model for environment kits (pure Python, no ``bpy``).

An environment (``scene_manifest.json`` → ``environments[]``) names a kit and its parameters.
The kit's planner turns it into :class:`KitPart` records — one standalone asset each, with
its own piece type, parameters, material slots, size and placement in the environment frame.
``blender_lib.kits.expand`` turns parts into ordinary manifest assets + ``build.py`` files.

Frames
------
* Environment frame: origin = floor centre, +Z up; the environment is placed in the scene by
  ``origin_m`` + ``rotation_deg_z``.
* Every piece builds in its own asset frame, origin bottom-centre. Walls run along X with the
  room face toward -Y (the asset's front), so "left/right" along a wall is as seen from inside
  the room looking at it.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

Vec3 = tuple[float, float, float]

#: Default material slot for each role. Environments override per role via ``slots``.
DEFAULT_SLOTS: dict[str, str] = {
    "plaster": "SLOT_WALL_PLASTER",
    "dado": "SLOT_DADO_PAINT",
    "trim": "SLOT_WOOD_TRIM",
    "glass": "SLOT_GLASS_CLEAR",
    "metal": "SLOT_METAL_IRON",
    "ceiling": "SLOT_CEILING_PLASTER",
    "beam": "SLOT_CEILING_PLASTER",
    "floor_plank": "SLOT_WOOD_FLOOR",
    "floor_terrazzo": "SLOT_TERRAZZO_FLOOR",
    "floor_concrete": "SLOT_CONCRETE_FLOOR",
    "floor_tile": "SLOT_FLOOR_TILE",
    "grout": "SLOT_TILE_GROUT",
    "strip": "SLOT_METAL_BRASS",
    "door": "SLOT_WOOD_DOOR",
    # outdoor kits (facade / yard)
    "render": "SLOT_EXT_RENDER",
    "stone": "SLOT_STONE_DRESSED",
    "roof_tile": "SLOT_ROOF_TILE",
    "iron": "SLOT_METAL_WROUGHT_IRON",
    "paving": "SLOT_STONE_PAVING",
    "kerb": "SLOT_STONE_KERB",
    "soil": "SLOT_SOIL_BED",
    "grass": "SLOT_GRASS_LAWN",
    "brick": "SLOT_BRICK_WALL",
    # outdoor kits (street / terrain)
    "asphalt": "SLOT_ROAD_ASPHALT",
    "paint": "SLOT_ROAD_PAINT",
    "bark": "SLOT_TREE_BARK",
    "leaf": "SLOT_TREE_LEAF",
    "needle": "SLOT_CONIFER_FOLIAGE",
    "meadow": "SLOT_GRASS_MEADOW",
    "rock": "SLOT_STONE_OUTCROP",
    # outdoor kits (hillside)
    "step": "SLOT_STONE_STEP",
    "coping": "SLOT_STONE_COPING",
    "core": "SLOT_STONE_RUBBLE",
    "plaque": "SLOT_WOOD_PLAQUE",
}

TIER_RANK = {"small": 0, "mid": 1, "hero": 2}


def capped_tier(tier: str, cap: str | None) -> str:
    """Environment tier, lowered to a part's ``tier_cap`` (gutters, pilasters: ``mid``).

    ``"auto"`` is never capped: the cameras derive the tier (``blender_lib/screen_budget.py``),
    and a part seen up close must carry the detail of that tier. The cap only stops an explicit
    ``"hero"`` environment from forcing hero budgets on small repeated parts."""
    if tier in TIER_RANK and cap in TIER_RANK and TIER_RANK[cap] < TIER_RANK[tier]:
        return cap
    return tier


ASSET_ID_MAX = 48  # schemas/scene_manifest.schema.json: ^[a-z][a-z0-9_]{1,48}$


@dataclass(frozen=True)
class KitIssue:
    code: str  # KIT_*
    message: str
    environment: str = ""

    def __str__(self) -> str:
        where = f"[{self.environment}]" if self.environment else ""
        return f"{self.code}{where}: {self.message}"


@dataclass
class KitPart:
    """One standalone asset produced by a kit."""

    part: str  # unique within the environment, e.g. "wall_north", "sash_1800x1800"
    piece: str  # geometry builder: wall | floor | ceiling | sash | door_leaf
    name: str
    params: dict[str, Any]
    roles: list[str]  # material roles, in slot order
    size: Vec3  # width_x, depth_y, height_z in the asset frame
    location: Vec3  # placement of the asset origin in the environment frame
    rot_z: float = 0.0  # degrees, environment frame
    collection: str = "01_Architecture"
    # repeat placements: (location, rot_z) or (location, rot_z, uniform scale)
    extra: list[tuple] = field(default_factory=list)
    tier_cap: str | None = None  # small parts never exceed this tier (e.g. "mid")


@dataclass
class KitPlan:
    environment: str
    kit: str
    parts: list[KitPart]
    issues: list[KitIssue]


def rot_z(p: Sequence[float], deg: float) -> Vec3:
    a = math.radians(deg)
    c, s = math.cos(a), math.sin(a)
    return (p[0] * c - p[1] * s, p[0] * s + p[1] * c, p[2])


def to_world(env: Mapping[str, Any], loc: Sequence[float], deg: float) -> tuple[Vec3, float]:
    """Environment-frame placement → scene placement (Z rotation only)."""
    env_deg = float(env.get("rotation_deg_z", 0.0))
    ox, oy, oz = (float(c) for c in env.get("origin_m", (0.0, 0.0, 0.0)))
    x, y, z = rot_z(loc, env_deg)
    return (_r(x + ox), _r(y + oy), _r(z + oz)), _norm_deg(env_deg + deg)


def from_world(env: Mapping[str, Any], p: Sequence[float]) -> Vec3:
    """Scene point → environment frame (inverse of :func:`to_world`)."""
    ox, oy, oz = (float(c) for c in env.get("origin_m", (0.0, 0.0, 0.0)))
    z = float(p[2]) if len(p) > 2 else oz
    return rot_z(
        (float(p[0]) - ox, float(p[1]) - oy, z - oz), -float(env.get("rotation_deg_z", 0.0))
    )


def _r(v: float, nd: int = 4) -> float:
    out = round(float(v), nd)
    return 0.0 if out == 0 else out


def _norm_deg(d: float) -> float:
    d = (d + 180.0) % 360.0 - 180.0
    return 180.0 if math.isclose(d, -180.0) else _r(d, 3)


def resolve_slots(env: Mapping[str, Any], roles: Sequence[str]) -> list[str]:
    custom = env.get("slots") or {}
    return [str(custom.get(r, DEFAULT_SLOTS.get(r, f"SLOT_{r.upper()}"))) for r in roles]


def num(params: Mapping[str, Any], key: str, default: float) -> float:
    v = params.get(key, default)
    return float(default if v is None else v)


def fmt_mm(v: float) -> str:
    return str(round(v * 1000))
