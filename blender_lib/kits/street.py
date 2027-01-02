"""``street`` kit planner: a straight street — crowned carriageway with sett gutters and granite
kerbs, flag footways, zebra crossings with dropped kerbs, twin gooseneck lamps, street trees in
cast-iron grates, bollards flanking the crossings, gullies in the gutters.

Pure Python. The environment frame has its origin on the street centre line at footway level;
the street runs along X from ``-length/2`` to ``+length/2``, north is +Y. The carriageway is
split into equal bays (<= ``BAY_MAX`` m); bays without a crossing share one asset. Crossings and
``clear`` zones (gate entries, drives) keep lamps, trees, bollards and gullies away. See
``docs/ENV_KITS.md``.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from typing import Any

from blender_lib.kits.enclosure import _issue
from blender_lib.kits.grounds import DRAIN_SINK, _hash
from blender_lib.kits.model import ASSET_ID_MAX, KitIssue, KitPart, KitPlan, num
from blender_lib.kits.nature import grown_placement, grown_size
from blender_lib.kits.streetscape import (
    FOOTWAY_Z,
    GRATE_S,
    GUTTER_W,
    KERB_UP,
    KERB_W,
    bay_offset,
)
from blender_lib.kits.tree_forms import TREE_FORMS

BAY_MAX = 12.0
CROSS_RUN = 2.0  # crossing bay reaches this far past each crossing edge
MIN_BAY = 2.0
DEFAULT_SIDEWALK = 2.4
LAMP_SET = 0.45  # lamp post axis behind the kerb back (default; `lamps.set` moves it)
LAMP_SET_MARGIN = 0.3  # sidewalk left behind a post moved back with `lamps.set`
LAMP_ONE_ARM_DEPTH = 1.23  # base radius 0.19 + arm reach + lantern, one side only
TREE_SET = 0.80  # tree grate centre behind the kerb back
BOLLARD_SET = 0.35
BOLLARD_GAP = 0.40  # bollard beyond the crossing edge
LAMP_TREE_GAP = 1.5
CLEAR_PAD = 1.0  # lamps / trees / bollards keep this far from a clear zone or crossing
DRAIN_SIZE = 0.30
TREE_MIN_SIDEWALK = 2.0
SIDE_SIGN = {"north": 1, "south": -1}


def _sidewalks(p: Mapping[str, Any]) -> dict[str, float]:
    sw = p.get("sidewalks")
    if sw is None:
        sw = {"north": DEFAULT_SIDEWALK, "south": DEFAULT_SIDEWALK}
    out = {}
    for side in SIDE_SIGN:
        v = sw.get(side, DEFAULT_SIDEWALK) if isinstance(sw, Mapping) else DEFAULT_SIDEWALK
        out[side] = 0.0 if v is False or v is None else float(v)
    return out


def _verges(p: Mapping[str, Any], sw: Mapping[str, float]) -> dict[str, float]:
    """Paving carried past each footway to the building line (0 where there is no footway)."""
    v = p.get("verges")
    v = v if isinstance(v, Mapping) else {}
    return {side: float(v.get(side) or 0.0) if sw[side] else 0.0 for side in SIDE_SIGN}


def _zones(p: Mapping[str, Any], key: str, default_w: float) -> list[tuple[float, float]]:
    """``[{at, width}]`` → ``(x0, x1)`` intervals."""
    out = []
    for z in p.get(key) or []:
        at, w = float(z.get("at", 0.0)), float(z.get("width", default_w))
        out.append((at - w / 2, at + w / 2))
    return out


def _street_layout(env: Mapping[str, Any]) -> dict[str, Any]:
    p = env.get("params") or {}
    markings = p.get("markings") or {}
    return {
        "p": p,
        "L": num(p, "length", 40.0),
        "cw": num(p, "carriageway", 6.0),
        "sw": _sidewalks(p),
        "verges": _verges(p, _sidewalks(p)),
        "crossings": _zones(markings, "crossings", 3.0),
        "centre_line": bool(markings.get("centre_line", True)),
        "clear": _zones(p, "clear", 4.0),
    }


def _free(x: float, zones: list[tuple[float, float]], pad: float) -> bool:
    return not any(a - pad <= x <= b + pad for a, b in zones)


def _row(L: float, spacing: float, phase: float) -> list[float]:
    """Positions ``phase + k * spacing`` (k >= 0) inside the street, ends kept 1 m clear."""
    out, x = [], -L / 2 + phase
    while x <= L / 2 - 1.0 + 1e-9:
        if x >= -L / 2 + 1.0 - 1e-9:
            out.append(round(x, 4))
        x += spacing
    return out


def _bay_spans(L: float, crossings: list[tuple[float, float]]) -> list[tuple[float, float]]:
    """Bay intervals along the street: one per crossing (with ``CROSS_RUN`` m of kerb transition
    each side, clamped to the street), equal bays <= ``BAY_MAX`` filling the stretches between."""
    fixed: list[list[float]] = []
    for a, b in sorted(crossings):
        lo, hi = max(-L / 2, a - CROSS_RUN), min(L / 2, b + CROSS_RUN)
        if fixed and lo <= fixed[-1][1] + MIN_BAY:
            fixed[-1][1] = max(fixed[-1][1], hi)
        else:
            fixed.append([lo, hi])
    spans: list[tuple[float, float]] = []
    cur = -L / 2
    for lo, hi in [*fixed, [L / 2, L / 2]]:
        if lo - cur < MIN_BAY and spans and lo > cur:  # too short a gap: widen the last bay
            spans[-1] = (spans[-1][0], lo)
        elif lo - cur >= MIN_BAY:
            n = max(1, math.ceil((lo - cur) / BAY_MAX - 1e-9))
            spans += [(cur + (lo - cur) * k / n, cur + (lo - cur) * (k + 1) / n) for k in range(n)]
        elif lo > cur:  # short gap before the first crossing bay: widen it
            hi = hi if hi > lo else lo
            lo = cur
        if hi > lo:
            spans.append((lo, hi))
        cur = max(cur, hi)
    return [(round(a, 4), round(b, 4)) for a, b in spans]


def _sides_for(spec: Mapping[str, Any], sw: Mapping[str, float], default: str) -> str:
    side = str(spec.get("side", default))
    if side in ("both", "stagger") and not (sw["north"] and sw["south"]):
        side = "north" if sw["north"] else "south"
    return side


def plan_street(env: Mapping[str, Any]) -> KitPlan:
    env_id = str(env.get("id", ""))
    issues: list[KitIssue] = []
    lay = _street_layout(env)
    p, L, cw, sw = lay["p"], lay["L"], lay["cw"], lay["sw"]
    seed = int(p.get("seed", 3))
    if not isinstance(p.get("worn_flags", False), bool):
        _issue(issues, env_id, "KIT_PARAM", "worn_flags must be a boolean")
    if not 6.0 <= L <= 200.0:
        _issue(issues, env_id, "KIT_PARAM", f"street length {L} m outside 6..200")
    if not 3.0 <= cw <= 14.0:
        _issue(issues, env_id, "KIT_PARAM", f"carriageway {cw} m outside 3..14")
    for side, w in sw.items():
        if w and not 1.2 <= w <= 6.0:
            _issue(issues, env_id, "KIT_PARAM", f"{side} sidewalk {w} m outside 1.2..6")
    for side, w in lay["verges"].items():
        if not 0.0 <= w <= 1.5:
            _issue(issues, env_id, "KIT_PARAM", f"{side} verge {w} m outside 0..1.5")
    for x0, x1 in lay["crossings"]:
        if not 2.4 - 1e-9 <= x1 - x0 <= 8.0 + 1e-9:
            _issue(issues, env_id, "KIT_PARAM", f"crossing width {x1 - x0:g} m outside 2.4..8")
    for kind in ("crossings", "clear"):
        for x0, x1 in lay[kind]:
            if x0 < -L / 2 or x1 > L / 2:
                _issue(
                    issues,
                    env_id,
                    "KIT_STREET_CLEAR",
                    f"{kind[:-1] if kind == 'crossings' else 'clear zone'} "
                    f"[{x0:g}, {x1:g}] runs past the street ends (+-{L / 2:g})",
                )
    if issues:
        return KitPlan(env_id, "street", [], issues)

    parts: list[KitPart] = []
    north, south = (round(sw[s] + lay["verges"][s], 4) for s in ("north", "south"))
    dy = bay_offset(cw, north, south)
    crossings = lay["crossings"]
    blocked = crossings + lay["clear"]

    # Carriageway bays: every crossing (plus its kerb transitions) gets a bay of its own, the
    # stretches between are split into equal bays <= BAY_MAX; identical bays share one asset.
    bays: dict[tuple, KitPart] = {}
    for k, (b0, b1) in enumerate(_bay_spans(L, crossings)):
        bl = b1 - b0
        cx = (b0 + b1) / 2
        local = tuple(
            (round(max(a, cx - bl / 2) - cx, 4), round(min(b, cx + bl / 2) - cx, 4))
            for a, b in crossings
            if a < b1 and b > b0
        )
        loc = (round(cx, 4), round(dy, 4), -FOOTWAY_Z)
        key = (round(bl, 3), local)
        if key in bays:
            bays[key].extra.append((loc, 0.0))
            continue
        n_x = len([b for b in bays if b[1]])
        n_p = len([b for b in bays if not b[1]])
        name = f"bay_x{n_x + 1}" if local else ("bay" if n_p == 0 else f"bay_{n_p + 1}")
        prm: dict[str, Any] = {
            "length": round(bl, 3),
            "carriageway": cw,
            "north": north,
            "south": south,
            "centre_line": lay["centre_line"],
            "seed": seed + k,
        }
        if p.get("worn_flags"):
            prm["worn_flags"] = True
        if local:
            prm["crossings"] = [list(c) for c in local]
        y_n, y_s = cw / 2 + KERB_W + north, cw / 2 + KERB_W + south
        bays[key] = KitPart(
            part=name,
            piece="street_bay",
            name="street bay" + (" with zebra crossing" if local else ""),
            params=prm,
            roles=["asphalt", "kerb", "paving", "paint"],
            size=(round(bl, 3), round(y_n + y_s, 4), FOOTWAY_Z),
            location=loc,
        )
    parts.extend(bays.values())

    kerb_back = cw / 2 + KERB_W

    # Lamps.
    lamps_spec = p.get("lamps", {"spacing": 18.0})
    lamp_xy: list[tuple[float, float]] = []
    if lamps_spec:
        spacing = float(lamps_spec.get("spacing", 18.0))
        side = _sides_for(lamps_spec, sw, "stagger")
        if spacing < 3.0:
            _issue(issues, env_id, "KIT_PARAM", "lamp spacing must be >= 3 m")
        elif side in SIDE_SIGN and not sw[side]:
            _issue(issues, env_id, "KIT_PARAM", f"lamps on the {side} side need a sidewalk")
        else:
            phase = float(lamps_spec.get("phase", spacing / 2))
            lamp_set = float(lamps_spec.get("set", LAMP_SET))
            narrow = [s for s, w in sw.items() if w and lamp_set > w - LAMP_SET_MARGIN]
            if lamp_set < LAMP_SET or narrow:
                _issue(
                    issues,
                    env_id,
                    "KIT_PARAM",
                    f"lamps.set {lamp_set} m must be >= {LAMP_SET} and leave "
                    f"{LAMP_SET_MARGIN} m of sidewalk behind the post",
                )
                lamp_set = LAMP_SET
            for i, x in enumerate(_row(L, spacing, phase)):
                if not _free(x, blocked, CLEAR_PAD):
                    continue
                if side == "stagger":
                    sides = ["north" if i % 2 == 0 else "south"]
                elif side == "both":
                    sides = ["north", "south"]
                else:
                    sides = [side]
                for s in sides:
                    lamp_xy.append((x, SIDE_SIGN[s] * (kerb_back + lamp_set)))
    if lamp_xy:
        height = float((lamps_spec or {}).get("height", 4.6))
        arms = int((lamps_spec or {}).get("arms", 2))
        if arms not in (1, 2):
            _issue(issues, env_id, "KIT_PARAM", f"lamps.arms must be 1 or 2, got {arms}")
            arms = 2
        lprm: dict[str, Any] = {"height": height}
        if arms == 1:
            lprm["arms"] = 1

        def lamp_yaw(y: float) -> float:
            # A single arm reaches toward local +Y: turn the north-side lamps to face the road.
            return 180.0 if arms == 1 and y > 0 else 0.0

        lamp = KitPart(
            part="lamp",
            piece="street_lamp",
            name="gooseneck street lamp" if arms == 1 else "twin gooseneck street lamp",
            params=lprm,
            roles=["iron", "glass"],
            size=(0.379, 2.079, height) if arms == 2 else (0.379, LAMP_ONE_ARM_DEPTH, height),
            location=(lamp_xy[0][0], lamp_xy[0][1], 0.0),
            rot_z=lamp_yaw(lamp_xy[0][1]),
            collection="03_Props",
            tier_cap="mid",
        )
        lamp.extra = [((x, y, 0.0), lamp_yaw(y)) for x, y in lamp_xy[1:]]
        parts.append(lamp)

    # Street trees in grates, phase-shifted against the lamps.
    trees_spec = p.get("trees")
    tree_xy: list[tuple[float, float]] = []
    if trees_spec:
        spacing = float(trees_spec.get("spacing", 9.0))
        side = _sides_for(trees_spec, sw, "both")
        # `range`: [from, to] metres from the street's local -X end (as `lamps.phase`).
        t_range = trees_spec.get("range") or [0.0, L]
        if (
            not isinstance(t_range, (list, tuple))
            or len(t_range) != 2
            or not 0.0 <= float(t_range[0]) < float(t_range[1])
        ):
            _issue(issues, env_id, "KIT_PARAM", f"trees.range must be [from, to], got {t_range}")
            t_range = [0.0, L]
        r0, r1 = -L / 2 + float(t_range[0]), -L / 2 + float(t_range[1])
        sides = ["north", "south"] if side in ("both", "stagger") else [side]
        if spacing < 3.0:
            _issue(issues, env_id, "KIT_PARAM", "tree spacing must be >= 3 m")
            sides = []
        for s in sides:
            if sw[s] < TREE_MIN_SIDEWALK:
                _issue(
                    issues,
                    env_id,
                    "KIT_PARAM",
                    f"trees on the {s} side need a sidewalk >= {TREE_MIN_SIDEWALK} m",
                )
                continue
            y = SIDE_SIGN[s] * (kerb_back + TREE_SET)
            for x in _row(L, spacing, spacing / 4):
                if not r0 - 1e-9 <= x <= r1 + 1e-9:
                    continue
                if not _free(x, blocked, CLEAR_PAD + GRATE_S / 2):
                    continue
                if any(math.hypot(x - lx, y - ly) < LAMP_TREE_GAP for lx, ly in lamp_xy):
                    continue
                tree_xy.append((x, y))
    if tree_xy:
        grate = KitPart(
            part="tree_grate",
            piece="tree_grate",
            name="cast-iron tree grate and guard",
            params={"size": GRATE_S},
            roles=["iron"],
            size=(GRATE_S, GRATE_S, 1.41),
            location=(tree_xy[0][0], tree_xy[0][1], 0.0),
            collection="03_Props",
            tier_cap="mid",
        )
        grate.extra = [((x, y, 0.0), 0.0) for x, y in tree_xy[1:]]
        parts.append(grate)
        tprm = {"height": float(trees_spec.get("height", 7.0)), "seed": seed}
        form = trees_spec.get("form", "plain")
        if form not in TREE_FORMS:
            _issue(issues, env_id, "KIT_PARAM", f"trees.form must be one of {list(TREE_FORMS)}")
        elif form == "natural":
            tprm["form"] = form
        placements = []
        for i, (x, y) in enumerate(tree_xy):
            yaw = round(360.0 * _hash(i, seed, 11), 1)
            sc = 1.0 if i == 0 else round(0.9 + 0.2 * _hash(i, seed, 12), 3)
            loc = grown_placement("tree_broadleaf", tprm, x, y, 0.0, yaw, sc)
            placements.append((loc, yaw, sc))
        tree = KitPart(
            part="tree",
            piece="tree_broadleaf",
            name="street tree (broadleaf)",
            params=tprm,
            roles=["bark", "leaf"],
            size=grown_size("tree_broadleaf", tprm),
            location=placements[0][0],
            rot_z=placements[0][1],
            collection="04_Foliage",
        )
        tree.extra = list(placements[1:])
        parts.append(tree)

    # Bollards flanking every crossing.
    if p.get("bollards", True) and crossings:
        pts = []
        for x0, x1 in crossings:
            for s, w in sw.items():
                if not w:
                    continue
                y = SIDE_SIGN[s] * (kerb_back + BOLLARD_SET)
                pts += [(round(x0 - BOLLARD_GAP, 4), y), (round(x1 + BOLLARD_GAP, 4), y)]
        if pts:
            bol = KitPart(
                part="bollard",
                piece="bollard",
                name="cast-iron bollard",
                params={"height": 0.9},
                roles=["iron"],
                size=(0.3, 0.3, 0.9),
                location=(pts[0][0], round(pts[0][1], 4), 0.0),
                collection="03_Props",
                tier_cap="small",
            )
            bol.extra = [((x, round(y, 4), 0.0), 0.0) for x, y in pts[1:]]
            parts.append(bol)

    # Gullies in both gutters, against the kerb face.
    drains_spec = p.get("drains", {"spacing": 15.0})
    if drains_spec:
        spacing = max(3.0, float(drains_spec.get("spacing", 15.0)))
        yd = cw / 2 - (DRAIN_SIZE + 0.16) / 2
        z = round(-KERB_UP - DRAIN_SINK, 4)
        pts = [
            (x, sg * yd)
            for x in _row(L, spacing, spacing / 2)
            if _free(x, crossings, 0.6)
            for sg in (1, -1)
        ]
        if pts:
            dr = KitPart(
                part="gully",
                piece="drain",
                name="cast-iron gully grate",
                params={"size": DRAIN_SIZE},
                roles=["metal", "kerb"],
                size=(round(DRAIN_SIZE + 0.16, 3), round(DRAIN_SIZE + 0.16, 3), 0.061),
                location=(pts[0][0], round(pts[0][1], 4), z),
                collection="03_Props",
                tier_cap="small",
            )
            dr.extra = [((x, round(y, 4), z), 0.0) for x, y in pts[1:]]
            parts.append(dr)

    for part in parts:
        if len(f"{env_id}_{part.part}") > ASSET_ID_MAX:
            _issue(
                issues,
                env_id,
                "KIT_ID_LENGTH",
                f"asset id {env_id}_{part.part} is longer than {ASSET_ID_MAX} characters",
            )
    return KitPlan(environment=env_id, kit="street", parts=parts, issues=issues)


def street_rect(env: Mapping[str, Any]) -> tuple[float, float, float, float]:
    """The whole street (kerb to kerb plus footways), environment frame ``x0, y0, x1, y1``."""
    lay = _street_layout(env)
    L, cw, sw = lay["L"], lay["cw"], lay["sw"]
    return (-L / 2, -(cw / 2 + KERB_W + sw["south"]), L / 2, cw / 2 + KERB_W + sw["north"])


def street_footprints(env: Mapping[str, Any]) -> list[list[tuple[float, float]]]:
    """The full street rectangle for KIT_ENV_OVERLAP: kerbs, lamps and grates stand all over it,
    so nothing else may share its ground. ``verges`` are bare paving that runs under the shop
    steps and planters, so they stay out of it."""
    x0, y0, x1, y1 = street_rect(env)
    return [[(x0, y0), (x1, y0), (x1, y1), (x0, y1)]]


__all__ = ["GUTTER_W", "plan_street", "street_footprints", "street_rect"]
