"""Environment kits: parametric rooms / corridors expanded into ordinary standalone assets.

``plan_environments(manifest)`` is pure Python. ``blender_lib.kits.expand`` turns the plans into
manifest assets + ``build.py`` files; ``blender_lib.kits.harness`` is the bpy build entry those
generated scripts call. See ``docs/ENV_KITS.md``.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Any

from blender_lib.kits.enclosure import plan_corridor, plan_room
from blender_lib.kits.facade import facade_footprints, plan_facade
from blender_lib.kits.model import KitIssue, KitPlan, from_world, to_world
from blender_lib.kits.planting import plan_planting
from blender_lib.kits.street import plan_street, street_footprints
from blender_lib.kits.terrain import plan_terrain
from blender_lib.kits.yard import plan_yard, yard_cover, yard_footprints

KITS: dict[str, Callable[[Mapping[str, Any]], KitPlan]] = {
    "room": plan_room,
    "corridor": plan_corridor,
    "facade": plan_facade,
    "yard": plan_yard,
    "street": plan_street,
    "terrain": plan_terrain,
    "planting": plan_planting,
}
# Solid ground footprints (environment frame) of the outdoor kits, for KIT_ENV_OVERLAP.
FOOTPRINTS: dict[str, Callable[[Mapping[str, Any]], list[list[tuple[float, float]]]]] = {
    "facade": facade_footprints,
    "yard": yard_footprints,
    "street": street_footprints,
}
# Ground each outdoor kit covers (environment frame): a terrain is carved below it and keeps its
# forest away from it.
COVERS: dict[str, Callable[[Mapping[str, Any]], list[list[tuple[float, float]]]]] = {
    "facade": facade_footprints,
    "yard": yard_cover,
    "street": street_footprints,
}
OVERLAP_EPS = 0.01  # metres of interpenetration tolerated (touching is fine)


def _sat_overlap(a: list[tuple[float, float]], b: list[tuple[float, float]]) -> bool:
    """Convex polygons interpenetrate by more than OVERLAP_EPS (separating-axis test)."""
    for poly in (a, b):
        for i, (x0, y0) in enumerate(poly):
            x1, y1 = poly[(i + 1) % len(poly)]
            nx, ny = y0 - y1, x1 - x0
            n = (nx * nx + ny * ny) ** 0.5 or 1.0
            nx, ny = nx / n, ny / n
            pa = [x * nx + y * ny for x, y in a]
            pb = [x * nx + y * ny for x, y in b]
            if min(max(pa), max(pb)) - max(min(pa), min(pb)) <= OVERLAP_EPS:
                return False
    return True


def _world_footprints(env: Mapping[str, Any]) -> list[list[tuple[float, float]]]:
    fn = FOOTPRINTS.get(str(env.get("kit", "")))
    if fn is None:
        return []
    out = []
    for poly in fn(env):
        out.append([to_world(env, (x, y, 0.0), 0.0)[0][:2] for x, y in poly])
    return out


def env_overlap_issues(envs: list[Mapping[str, Any]]) -> list[KitIssue]:
    """KIT_ENV_OVERLAP: solid parts of two outdoor environments occupy the same ground."""
    issues: list[KitIssue] = []
    feet = [(e, _world_footprints(e)) for e in envs]
    for i, (ea, fa) in enumerate(feet):
        for eb, fb in feet[i + 1 :]:
            if any(_sat_overlap(a, b) for a in fa for b in fb):
                issues.append(
                    KitIssue(
                        "KIT_ENV_OVERLAP",
                        f"solid parts overlap environment {eb.get('id')!r} on the ground; "
                        "move origin_m or shrink one of them",
                        str(ea.get("id", "")),
                    )
                )
    return issues


def _covers_in(terrain: Mapping[str, Any], envs: list[Mapping[str, Any]]) -> list:
    """Bounding rectangles (terrain frame) of every other outdoor environment's cover."""
    rects = []
    for e in envs:
        fn = COVERS.get(str(e.get("kit", "")))
        if fn is None or e is terrain:
            continue
        for poly in fn(e):
            pts = [from_world(terrain, to_world(e, (x, y, 0.0), 0.0)[0]) for x, y in poly]
            xs, ys = [q[0] for q in pts], [q[1] for q in pts]
            rects.append(
                (round(min(xs), 4), round(min(ys), 4), round(max(xs), 4), round(max(ys), 4))
            )
    return rects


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
        if str(env.get("kit", "")) == "terrain":
            all_envs = list(manifest.get("environments") or [])
            plans.append(plan_terrain(env, _covers_in(env, all_envs)))
            continue
        plans.append(plan_environment(env))
    by_id = {p.environment: p for p in plans}
    envs, ids = [], set()
    for e in manifest.get("environments") or []:
        if str(e.get("kit", "")) in FOOTPRINTS and str(e.get("id", "")) not in ids:
            ids.add(str(e.get("id", "")))
            envs.append(e)
    for issue in env_overlap_issues(envs):
        if issue.environment in by_id:
            by_id[issue.environment].issues.append(issue)
    return plans


__all__ = [
    "COVERS",
    "FOOTPRINTS",
    "KITS",
    "KitIssue",
    "KitPlan",
    "env_overlap_issues",
    "plan_environment",
    "plan_environments",
]
