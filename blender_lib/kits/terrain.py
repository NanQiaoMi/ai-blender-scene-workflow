"""``terrain`` kit planner: one heightfield under the whole site — a flat pad for the other
outdoor environments, rising into ridged hills on chosen sides — and a scattered forest of
broadleaf trees, conifers, shrubs and boulders.

Pure Python. The environment frame has its origin at the terrain centre; the heightfield is
``width`` x ``depth`` (X x Y). The other outdoor environments of the manifest are passed in as
``covers`` (terrain-frame rectangles): the heightfield is carved below them so no surface
z-fights, and the forest keeps ``COVER_PAD`` m away from them. Every forest species has a couple
of variants; each variant is one asset and every further tree is an ``instances[]`` entry
(yaw + uniform scale), capped by ``scatter.max_instances`` (KIT_SCATTER_LIMIT). See
``docs/ENV_KITS.md``.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from blender_lib.kits.enclosure import _issue
from blender_lib.kits.grounds import _hash
from blender_lib.kits.model import ASSET_ID_MAX, KitIssue, KitPart, KitPlan, num
from blender_lib.kits.nature import (
    SKIRT,
    grown_placement,
    grown_size,
    terrain_height,
    terrain_range,
)
from blender_lib.kits.tree_forms import TREE_FORMS
from blender_lib.terrain_biome import generate_biome_scatter_points

Rect = tuple[float, float, float, float]  # x0, y0, x1, y1 (terrain frame)

DEFAULT_MAX_INSTANCES = 80
# Every tree is an instance of one of the species variants (8 shared meshes), so the cap
# bounds placements, not geometry: 1000 closes the canopy of a hillside seen from 100 m away.
HARD_MAX_INSTANCES = 1000
COVER_PAD = 1.0  # forest keeps this far from another environment
PAD_MARGIN = 3.0  # default pad = covers' bounding box grown by this
STEEP_DEG = 27.0  # steeper scatter points become boulders
DEFAULT_MIX = {"broadleaf": 0.35, "conifer": 0.35, "shrub": 0.20, "boulder": 0.10}
# species → (piece, roles, collection, size param, variant values, sink per unit scale)
SPECIES: dict[str, tuple[str, list[str], str, str, tuple[float, float], float]] = {
    "broadleaf": ("tree_broadleaf", ["bark", "leaf"], "04_Foliage", "height", (7.5, 9.0), 0.05),
    "conifer": ("tree_conifer", ["bark", "needle"], "04_Foliage", "height", (9.0, 11.0), 0.05),
    "shrub": ("shrub", ["leaf", "bark"], "04_Foliage", "size", (1.3, 1.8), 0.05),
    "boulder": ("boulder", ["rock"], "03_Props", "size", (1.0, 1.6), 0.12),
}


def _inside(inner: Rect, outer: Rect, eps: float = 0.01) -> bool:
    return (
        inner[0] >= outer[0] - eps
        and inner[1] >= outer[1] - eps
        and inner[2] <= outer[2] + eps
        and inner[3] <= outer[3] + eps
    )


def _grow(r: Rect, d: float) -> Rect:
    return (r[0] - d, r[1] - d, r[2] + d, r[3] + d)


def terrain_params(
    env: Mapping[str, Any],
    covers: Sequence[Rect] = (),
    raises: Sequence[Mapping[str, Any]] = (),
) -> dict[str, Any]:
    """Heightfield params (as the ``terrain`` piece takes them) for this environment.

    ``raises``: terraces other environments stand on (terrain frame; see
    :func:`blender_lib.kits.nature.terrain_height`); their ``clear`` rects only steer the forest."""
    p = env.get("params") or {}
    W, D = num(p, "width", 100.0), num(p, "depth", 90.0)
    pad = p.get("pad")
    if pad is None:
        if covers:
            box = (
                min(c[0] for c in covers),
                min(c[1] for c in covers),
                max(c[2] for c in covers),
                max(c[3] for c in covers),
            )
            pad = _grow(box, PAD_MARGIN)
        else:
            pad = (-W / 8, -D / 8, W / 8, D / 8)
    out: dict[str, Any] = {
        "width": W,
        "depth": D,
        "step": num(p, "step", 1.25),
        "pad": [round(float(v), 4) for v in pad],
        "hills": dict(p.get("hills") or {}),
        "seed": int(p.get("seed", 42)),
    }
    if covers:
        out["carve"] = [[round(float(v), 4) for v in c] for c in covers]
    if raises:
        out["raise"] = [{k: v for k, v in r.items() if k != "clear"} for r in raises]
    return out


def _pick(mix: Mapping[str, float], u: float) -> str:
    total = sum(max(0.0, float(v)) for v in mix.values()) or 1.0
    acc = 0.0
    for name, w in mix.items():
        acc += max(0.0, float(w)) / total
        if u <= acc:
            return name
    return next(iter(mix))


TREE_SCALE = (0.85, 1.2)  # uniform scale range of the instances
SCALE_LIMITS = (0.3, 2.0)  # what scatter.dense[].scale may ask for
DENSE_MAX_SLOPE = 48.0  # dense patches climb steeper slopes than the sparse forest


def _dense_zones(sc: Mapping[str, Any]) -> list[Mapping[str, Any]]:
    """``scatter.dense``: extra, denser forest patches (e.g. the slope a camera looks at)."""
    zones = sc.get("dense") or []
    return [z for z in zones if isinstance(z, Mapping)]


def _dense_count(zone: Mapping[str, Any]) -> int:
    try:
        return max(0, int(zone.get("count", 0)))
    except (TypeError, ValueError):
        return 0


def _dense_rect(
    zone: Mapping[str, Any], n: int, env_id: str, issues: list[KitIssue]
) -> Rect | None:
    try:
        x0, y0, x1, y1 = (float(v) for v in zone.get("rect") or ())
    except (TypeError, ValueError):
        _issue(issues, env_id, "KIT_PARAM", f"scatter.dense[{n}].rect must be [x0, y0, x1, y1]")
        return None
    if x1 <= x0 or y1 <= y0:
        _issue(issues, env_id, "KIT_PARAM", f"scatter.dense[{n}].rect needs x0 < x1 and y0 < y1")
        return None
    return (x0, y0, x1, y1)


def _dense_scale(
    zone: Mapping[str, Any], n: int, env_id: str, issues: list[KitIssue]
) -> tuple[float, float]:
    """``scatter.dense[].scale``: [lo, hi] tree size of one patch (small trees on a far slope)."""
    if zone.get("scale") is None:
        return TREE_SCALE
    try:
        lo, hi = (float(v) for v in zone["scale"])
    except (TypeError, ValueError):
        lo, hi = 1.0, 0.0
    if not SCALE_LIMITS[0] <= lo <= hi <= SCALE_LIMITS[1]:
        _issue(
            issues,
            env_id,
            "KIT_PARAM",
            f"scatter.dense[{n}].scale must be [lo, hi] within "
            f"{SCALE_LIMITS[0]:g}..{SCALE_LIMITS[1]:g}",
        )
        return TREE_SCALE
    return lo, hi


def plan_terrain(
    env: Mapping[str, Any],
    covers: Sequence[Rect] = (),
    raises: Sequence[Mapping[str, Any]] = (),
) -> KitPlan:
    env_id = str(env.get("id", ""))
    issues: list[KitIssue] = []
    p = env.get("params") or {}
    tp = terrain_params(env, covers, raises)
    W, D, pad = tp["width"], tp["depth"], tuple(tp["pad"])
    if not (20.0 <= W <= 400.0 and 20.0 <= D <= 400.0):
        _issue(issues, env_id, "KIT_PARAM", "terrain width/depth must be 20..400 m")
    if not 0.5 <= tp["step"] <= 4.0:
        _issue(issues, env_id, "KIT_PARAM", "terrain step must be 0.5..4 m")
    bounds: Rect = (-W / 2, -D / 2, W / 2, D / 2)
    if not _inside(pad, bounds):  # type: ignore[arg-type]
        _issue(issues, env_id, "KIT_TERRAIN_PAD", f"pad {list(pad)} runs past the terrain edge")
    for c in covers:
        if not _inside(c, pad):  # type: ignore[arg-type]
            _issue(
                issues,
                env_id,
                "KIT_TERRAIN_PAD",
                f"an environment covering [{', '.join(f'{v:g}' for v in c)}] is not on the "
                f"flat pad {list(pad)}; widen params.pad",
            )
    if any(i.code == "KIT_PARAM" for i in issues):
        return KitPlan(env_id, "terrain", [], issues)

    lo, hi = terrain_range(tp)
    parts = [
        KitPart(
            part="ground",
            piece="terrain",
            name="terrain heightfield",
            params=tp,
            roles=["meadow", "rock"],
            size=(W, D, round(hi - lo + SKIRT, 4)),
            location=(0.0, 0.0, round(lo - SKIRT, 4)),
            collection="07_Horizon",
        )
    ]

    sc = p.get("scatter")
    if sc is None:
        sc = {}
    if sc is not False:
        cap = int(sc.get("max_instances", DEFAULT_MAX_INSTANCES))
        count = int(sc.get("count", cap))
        if cap > HARD_MAX_INSTANCES:
            _issue(
                issues,
                env_id,
                "KIT_SCATTER_LIMIT",
                f"scatter.max_instances {cap} > hard limit {HARD_MAX_INSTANCES}; clamped",
            )
            cap = HARD_MAX_INSTANCES
        if count > cap:
            _issue(
                issues,
                env_id,
                "KIT_SCATTER_LIMIT",
                f"scatter.count {count} > max_instances {cap}; clamped (raise max_instances "
                f"up to {HARD_MAX_INSTANCES} if the shots really need more)",
            )
            count = cap
        dense_total = sum(_dense_count(z) for z in _dense_zones(sc))
        if count + dense_total > cap and dense_total:
            _issue(
                issues,
                env_id,
                "KIT_SCATTER_LIMIT",
                f"scatter.count {count} + dense {dense_total} > max_instances {cap}; the dense "
                "patches are trimmed (raise max_instances or lower scatter.count)",
            )
        clear = [tuple(c) for r in raises for c in r.get("clear") or ()]
        parts += _forest(env_id, tp, sc, list(covers) + clear, count, issues, max(0, cap - count))

    for part in parts:
        if len(f"{env_id}_{part.part}") > ASSET_ID_MAX:
            _issue(
                issues,
                env_id,
                "KIT_ID_LENGTH",
                f"asset id {env_id}_{part.part} is longer than {ASSET_ID_MAX} characters",
            )
    return KitPlan(environment=env_id, kit="terrain", parts=parts, issues=issues)


def _forest(
    env_id: str,
    tp: Mapping[str, Any],
    sc: Mapping[str, Any],
    covers: Sequence[Rect],
    count: int,
    issues: list[KitIssue],
    dense_budget: int = 0,
) -> list[KitPart]:
    W, D, seed = tp["width"], tp["depth"], int(tp["seed"])
    edge = 2.0
    exclude = [_grow(c, COVER_PAD) for c in covers]
    for n, r in enumerate(sc.get("exclude") or []):
        try:
            x0, y0, x1, y1 = (float(v) for v in r)
        except (TypeError, ValueError):
            _issue(issues, env_id, "KIT_PARAM", f"scatter.exclude[{n}] must be [x0, y0, x1, y1]")
            continue
        if x1 <= x0 or y1 <= y0:
            _issue(issues, env_id, "KIT_PARAM", f"scatter.exclude[{n}] needs x0 < x1 and y0 < y1")
            continue
        exclude.append((x0, y0, x1, y1))
    spacing = float(sc.get("min_spacing", 3.5))
    pts = generate_biome_scatter_points(
        (-W / 2 + edge, W / 2 - edge, -D / 2 + edge, D / 2 - edge),
        height_fn=lambda x, y: terrain_height(x, y, tp),
        exclude_rects=[(r[0], r[2], r[1], r[3]) for r in exclude],
        count=count,
        min_spacing_m=spacing,
        min_altitude_m=float(sc.get("min_altitude", 0.3)),
        max_slope_deg=float(sc.get("max_slope", 34.0)),
        seed=int(sc.get("seed", seed + 7)),
    )
    mix = {k: float(v) for k, v in (sc.get("mix") or DEFAULT_MIX).items() if k in SPECIES}
    if not mix:
        _issue(issues, env_id, "KIT_PARAM", f"scatter.mix needs one of {sorted(SPECIES)}")
        return []
    # (point, mix, steep-slope limit above which a point becomes a boulder, scale range)
    tagged: list[tuple[Mapping[str, Any], Mapping[str, float], float, tuple[float, float]]] = [
        (pt, mix, STEEP_DEG, TREE_SCALE) for pt in pts
    ]
    for n, zone in enumerate(_dense_zones(sc)):
        if dense_budget <= 0:
            break
        rect = _dense_rect(zone, n, env_id, issues)
        if rect is None:
            continue
        zmix = {k: float(v) for k, v in (zone.get("mix") or mix).items() if k in SPECIES} or mix
        want = min(_dense_count(zone), dense_budget)
        zs = float(zone.get("min_spacing", spacing))
        zscale = _dense_scale(zone, n, env_id, issues)
        got = generate_biome_scatter_points(
            (rect[0], rect[2], rect[1], rect[3]),
            height_fn=lambda x, y: terrain_height(x, y, tp),
            exclude_rects=[(r[0], r[2], r[1], r[3]) for r in exclude],
            count=want,
            min_spacing_m=zs,
            min_altitude_m=float(zone.get("min_altitude", sc.get("min_altitude", 0.3))),
            max_slope_deg=float(zone.get("max_slope", DENSE_MAX_SLOPE)),
            seed=int(zone.get("seed", seed + 101 + 13 * n)),
        )
        near = min(zs, spacing) ** 2
        steep = float(zone.get("boulder_slope", DENSE_MAX_SLOPE))
        for pt in got:  # earlier points (the sparse forest, earlier patches) keep their places
            if dense_budget <= 0:
                break
            x, y = pt["x"], pt["y"]
            if any((x - q["x"]) ** 2 + (y - q["y"]) ** 2 < near for q, *_ in tagged):
                continue
            tagged.append((pt, zmix, steep, zscale))
            dense_budget -= 1
    groups: dict[tuple[str, int], list[tuple[Any, float, float]]] = {}
    broadleaf_levels = sc.get("broadleaf_levels")
    strata = bool(sc.get("strata", False))
    tree_form = sc.get("tree_form", "plain")
    if tree_form not in TREE_FORMS:
        _issue(issues, env_id, "KIT_PARAM", f"scatter.tree_form must be one of {list(TREE_FORMS)}")
    natural = tree_form == "natural"
    for i, (pt, pmix, steep, (s_lo, s_hi)) in enumerate(tagged):
        kind = "boulder" if pt["slope_deg"] > steep else _pick(pmix, _hash(i, seed, 21))
        if kind not in pmix:
            kind = _pick(pmix, _hash(i, seed, 21))
        var = 0 if _hash(i, seed, 22) < 0.5 else 1
        piece, _roles, _coll, key, values, sink = SPECIES[kind]
        prm: dict[str, Any] = {key: values[var], "seed": seed + 31 * var + len(kind)}
        if kind == "broadleaf" and broadleaf_levels is not None:
            prm["levels"] = int(broadleaf_levels)
        if kind == "boulder" and strata:
            prm["strata"] = True
        if natural and kind in ("broadleaf", "conifer"):
            prm["form"] = "natural"
        first = (kind, var) not in groups
        scale = 1.0 if first else round(s_lo + (s_hi - s_lo) * _hash(i, seed, 23), 3)
        yaw = round(float(pt["yaw_deg"]), 1)
        x, y = float(pt["x"]), float(pt["y"])
        loc = grown_placement(piece, prm, x, y, terrain_height(x, y, tp), yaw, scale, sink * scale)
        groups.setdefault((kind, var), []).append((loc, yaw, scale))
    parts = []
    for (kind, var), places in sorted(groups.items()):
        piece, roles, coll, key, values, _sink = SPECIES[kind]
        prm = {key: values[var], "seed": seed + 31 * var + len(kind)}
        if kind == "broadleaf" and broadleaf_levels is not None:
            prm["levels"] = int(broadleaf_levels)
        if kind == "boulder" and strata:
            prm["strata"] = True
        if natural and kind in ("broadleaf", "conifer"):
            prm["form"] = "natural"
        part = KitPart(
            part=f"{kind}_{var + 1}",
            piece=piece,
            name=f"{kind} variant {var + 1}",
            params=prm,
            roles=list(roles),
            size=grown_size(piece, prm),
            location=places[0][0],
            rot_z=places[0][1],
            collection=coll,
        )
        part.extra = list(places[1:])
        parts.append(part)
    return parts


__all__ = ["DEFAULT_MAX_INSTANCES", "HARD_MAX_INSTANCES", "plan_terrain", "terrain_params"]
