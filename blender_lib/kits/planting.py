"""``planting`` kit planner: individually placed hero plants — a courtyard tree, a pair of
shrubs by a door, a boulder by a path — grown with the same nature pieces as the ``terrain``
forest.

Pure Python. The environment frame has its origin on the ground the plants stand on; every item
is ``{piece, at: [x, y], height | size, seed, yaw_deg, scale, id}``. Items that share piece and
params become one asset plus ``instances[]`` repeats. Parts are named ``id`` (or
``<piece>_<n>``), so ``asset_ids`` can map them onto existing hand-made asset ids. See
``docs/ENV_KITS.md``.
"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping
from typing import Any

from blender_lib.kits.enclosure import _issue
from blender_lib.kits.model import ASSET_ID_MAX, KitIssue, KitPart, KitPlan
from blender_lib.kits.nature import grown_placement, grown_size

# piece → (roles, collection, size param, default size, allowed size range, default sink)
PLANTS: dict[str, tuple[list[str], str, str, float, tuple[float, float], float]] = {
    "tree_broadleaf": (["bark", "leaf"], "04_Foliage", "height", 7.0, (2.5, 20.0), 0.05),
    "tree_conifer": (["bark", "needle"], "04_Foliage", "height", 9.0, (2.5, 25.0), 0.05),
    "shrub": (["leaf", "bark"], "04_Foliage", "size", 1.4, (0.4, 4.0), 0.05),
    "boulder": (["rock"], "03_Props", "size", 1.2, (0.3, 5.0), 0.12),
}
PART_RE = re.compile(r"^[a-z][a-z0-9_]{0,23}$")


def plan_planting(env: Mapping[str, Any]) -> KitPlan:
    env_id = str(env.get("id", ""))
    issues: list[KitIssue] = []
    p = env.get("params") or {}
    items = p.get("items") or []
    if not items:
        _issue(issues, env_id, "KIT_PARAM", "planting needs params.items")
        return KitPlan(env_id, "planting", [], issues)

    groups: dict[tuple[str, str], KitPart] = {}
    order: list[tuple[str, str]] = []
    counters: dict[str, int] = {}
    for n, item in enumerate(items):
        piece = str(item.get("piece", ""))
        if piece not in PLANTS:
            _issue(
                issues,
                env_id,
                "KIT_PARAM",
                f"items[{n}].piece {piece!r} unknown; use one of {sorted(PLANTS)}",
            )
            continue
        roles, coll, key, default, (lo, hi), sink = PLANTS[piece]
        size = float(item.get(key, default))
        if not lo <= size <= hi:
            _issue(issues, env_id, "KIT_PARAM", f"items[{n}].{key} must be {lo:g}..{hi:g} m")
            continue
        at = item.get("at") or [0.0, 0.0]
        x, y = float(at[0]), float(at[1])
        yaw = float(item.get("yaw_deg", 0.0))
        scale = float(item.get("scale", 1.0))
        if not 0.3 <= scale <= 3.0:
            _issue(issues, env_id, "KIT_PARAM", f"items[{n}].scale must be 0.3..3")
            continue
        prm = {key: size, "seed": int(item.get("seed", 1))}
        loc = grown_placement(
            piece, prm, x, y, 0.0, yaw, scale, float(item.get("sink", sink)) * scale
        )
        gkey = (piece, json.dumps(prm, sort_keys=True))
        if gkey in groups:
            groups[gkey].extra.append((loc, yaw, round(scale, 3)))
            continue
        counters[piece] = counters.get(piece, 0) + 1
        name = str(item.get("id") or f"{piece}_{counters[piece]}")
        if not PART_RE.match(name) or any(g.part == name for g in groups.values()):
            _issue(issues, env_id, "KIT_PARAM", f"items[{n}].id {name!r} invalid or used twice")
            continue
        if scale != 1.0:
            _issue(
                issues,
                env_id,
                "KIT_PARAM",
                f"items[{n}]: the first {piece} with these params is the asset itself and "
                "cannot be scaled; change its height/size instead",
            )
            continue
        groups[gkey] = KitPart(
            part=name,
            piece=piece,
            name=str(item.get("name") or f"{piece} {name}"),
            params=prm,
            roles=list(roles),
            size=grown_size(piece, prm),
            location=loc,
            rot_z=yaw,
            collection=coll,
        )
        order.append(gkey)

    parts = [groups[k] for k in order]
    for part in parts:
        if len(f"{env_id}_{part.part}") > ASSET_ID_MAX and part.part not in (
            env.get("asset_ids") or {}
        ):
            _issue(
                issues,
                env_id,
                "KIT_ID_LENGTH",
                f"asset id {env_id}_{part.part} is longer than {ASSET_ID_MAX} characters",
            )
    return KitPlan(environment=env_id, kit="planting", parts=parts, issues=issues)


__all__ = ["PLANTS", "plan_planting"]
