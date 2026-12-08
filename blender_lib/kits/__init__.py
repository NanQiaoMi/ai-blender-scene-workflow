"""Environment kits: parametric rooms / corridors expanded into ordinary standalone assets.

``plan_environments(manifest)`` is pure Python. ``blender_lib.kits.expand`` turns the plans into
manifest assets + ``build.py`` files; ``blender_lib.kits.harness`` is the bpy build entry those
generated scripts call. See ``docs/ENV_KITS.md``.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Any

from blender_lib.kits.enclosure import plan_corridor, plan_room
from blender_lib.kits.model import KitIssue, KitPlan

KITS: dict[str, Callable[[Mapping[str, Any]], KitPlan]] = {
    "room": plan_room,
    "corridor": plan_corridor,
}


def plan_environment(env: Mapping[str, Any]) -> KitPlan:
    env_id = str(env.get("id", ""))
    kit = str(env.get("kit", ""))
    fn = KITS.get(kit)
    if fn is None:
        msg = f"unknown kit {kit!r}; available: {', '.join(sorted(KITS))}"
        return KitPlan(env_id, kit, [], [KitIssue("KIT_UNKNOWN", msg, env_id)])
    return fn(env)


def plan_environments(manifest: Mapping[str, Any]) -> list[KitPlan]:
    plans: list[KitPlan] = []
    seen: set[str] = set()
    for env in manifest.get("environments") or []:
        env_id = str(env.get("id", ""))
        if env_id in seen:
            plans.append(
                KitPlan(
                    env_id,
                    str(env.get("kit", "")),
                    [],
                    [KitIssue("KIT_DUPLICATE_ENV", "environment id used twice", env_id)],
                )
            )
            continue
        seen.add(env_id)
        plans.append(plan_environment(env))
    return plans


__all__ = ["KITS", "KitIssue", "KitPlan", "plan_environment", "plan_environments"]
