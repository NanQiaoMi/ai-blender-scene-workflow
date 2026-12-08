"""Room and corridor kits: an interior enclosure planned into wall/floor/ceiling/joinery parts.

Pure Python. ``plan_room`` and ``plan_corridor`` take one ``environments[]`` entry and return
a :class:`~blender_lib.kits.model.KitPlan`; the corridor is a room with corridor defaults
(open ends, window bays on the outer side, doors + transom lights on the inner side).

Room parameters (metres; sizes are wall centre-line dimensions, like the vintage classroom)::

    width, depth, height, wall_t
    walls: {north|south|east|west: {
        none: bool,                       # no wall here (open, or shared with a neighbour)
        windows: {count, width, sill, head, at: [x...]},
        openings: [{kind: window|door|opening, at, width, sill, head, hinge: left|right}],
        back_finish: plain|interior,      # dado + skirting on the far face too
        radiators: {at: [...], length, height} | true,   # cast-iron radiators (true: one
                                          # under every window)
        fixtures: {...}}}                 # per-wall override of the room-level fixtures
    min_pier                              # masonry kept between openings / to a corner (0.20)
    fixtures: {vents: n|[at], conduit: bool, switch: bool, sockets: n|[at]} | false
    dado: {height} | false
    trims: [skirting, chair_rail, picture_rail]
    picture_rail_z
    floor: {kind: plank|terrazzo|concrete|tile, ...} | false
    ceiling: {kind: flat|beamed, spacing, beam_depth, beam_w, cornice} | false
    joinery: {sashes: bool, doors: bool}

``at`` is measured along the wall from its centre, left → right as seen from inside the room.
A window opening may carry ``open_deg``: its casement leaves stand open by that angle, outward
by default or into the room with ``swing: "in"`` (0..90 deg: past that they hit the reveal).

Corridor parameters (frame runs along +Y)::

    length, width, height, wall_t
    outer_side: east|west
    outer: {bays, window: {width, sill, head}} | {windows | openings} | {none: true}
    inner: {doors: [{at, width, head, hinge}], transoms: {count, width, sill, head} | true,
            openings: [...], back_finish} | {none: true}    # ``at`` = corridor Y
    ends: {north|south: <wall spec>}                        # default: open
    + dado / trims / floor / ceiling / joinery as for a room
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from typing import Any

from blender_lib.kits.model import (
    ASSET_ID_MAX,
    KitIssue,
    KitPart,
    KitPlan,
    fmt_mm,
    num,
    rot_z,
)
from blender_lib.kits.pieces import radiator_size

SIDES = ("north", "south", "east", "west")
#: wall placement in the environment frame: (rotation so the asset's -Y room face looks in)
SIDE_ROT = {"north": 0.0, "south": 180.0, "west": 90.0, "east": -90.0}
FLOOR_KINDS = ("plank", "terrazzo", "concrete", "tile")
CEILING_KINDS = ("flat", "beamed")
OPENING_KINDS = ("window", "door", "opening")
TRIMS = ("skirting", "chair_rail", "picture_rail")

MIN_PIER = 0.20  # masonry between openings / to a wall end
MIN_LINTEL = 0.15  # wall left above the highest head
LINING = 0.030  # reveal lining thickness (pieces.LINING_T)
LEAF_GAP = 0.004
DOOR_T = 0.045
SASH_DEPTH = 0.05
CORBEL_H = 0.12  # pieces: moulded corbels under the beam ends

DEFAULT_WINDOW = {"width": 1.80, "sill": 0.85, "head": 2.65}
DEFAULT_DOOR = {"width": 0.96, "sill": 0.0, "head": 2.12}
DEFAULT_TRANSOM = {"width": 1.20, "sill": 2.30, "head": 2.90}


def _issue(issues: list[KitIssue], env_id: str, code: str, msg: str) -> None:
    issues.append(KitIssue(code, msg, env_id))


# ---------------------------------------------------------------------------
# Wall layout
# ---------------------------------------------------------------------------


def wall_spans(params: Mapping[str, Any], walls: Mapping[str, Any]) -> dict[str, dict]:
    """Length, centre, and inner (room-face) span of every present wall, in its own frame."""
    w, d, t = num(params, "width", 7.2), num(params, "depth", 9.6), num(params, "wall_t", 0.24)
    present = {s: not (walls.get(s) or {}).get("none", False) for s in SIDES}
    out: dict[str, dict] = {}
    for side in ("north", "south"):
        if present[side]:
            west = t / 2 if present["west"] else 0.0
            east = t / 2 if present["east"] else 0.0
            sign = 1.0 if side == "north" else -1.0
            # Runs past both corners (covers the corner block); trims stop at the inner faces.
            inner = (-w / 2 + west, w / 2 - east)
            if side == "south":  # rotated 180: local +X runs world -X
                inner = (-inner[1], -inner[0])
            out[side] = {
                "length": w + t,
                "center": (0.0, sign * d / 2),
                "inner": inner,
            }
    for side in ("east", "west"):
        if present[side]:
            south = t / 2 if present["south"] else 0.0
            north = t / 2 if present["north"] else 0.0
            y0, y1 = -d / 2 + south, d / 2 - north
            sign = 1.0 if side == "east" else -1.0
            # west (rot +90): local +X → world +Y; east (rot -90): local +X → world -Y
            cy = (y0 + y1) / 2
            half = (y1 - y0) / 2
            out[side] = {
                "length": y1 - y0,
                "center": (sign * w / 2, cy),
                "inner": (-half, half),
            }
    return out


def _expand_openings(spec: Mapping[str, Any], inner: tuple[float, float]) -> list[dict[str, Any]]:
    """``windows`` shorthand + explicit ``openings`` → sorted opening dicts."""
    ops: list[dict[str, Any]] = []
    win = spec.get("windows")
    if win:
        n = int(win.get("count", 1))
        span = inner[1] - inner[0]
        ats = win.get("at") or [inner[0] + span * (i + 0.5) / n for i in range(n)]
        for at in ats:
            ops.append(
                {
                    "kind": "window",
                    "at": float(at),
                    "width": num(win, "width", DEFAULT_WINDOW["width"]),
                    "sill": num(win, "sill", DEFAULT_WINDOW["sill"]),
                    "head": num(win, "head", DEFAULT_WINDOW["head"]),
                }
            )
    for op in spec.get("openings") or []:
        kind = str(op.get("kind", "window"))
        base = DEFAULT_DOOR if kind in ("door", "opening") else DEFAULT_WINDOW
        ops.append(
            {
                "kind": kind,
                "at": num(op, "at", 0.0),
                "width": num(op, "width", base["width"]),
                "sill": num(op, "sill", base["sill"]),
                "head": num(op, "head", base["head"]),
                "hinge": str(op.get("hinge", "left")),
                **({"open_deg": float(op["open_deg"])} if op.get("open_deg") else {}),
                **({"swing": str(op["swing"])} if op.get("swing") else {}),
            }
        )
    return sorted(ops, key=lambda o: o["at"])


def check_openings(
    ops: list[dict[str, Any]],
    inner: tuple[float, float],
    height: float,
    side: str,
    env_id: str,
    issues: list[KitIssue],
    min_pier: float = MIN_PIER,
) -> None:
    prev_right = None
    for op in ops:
        tag = f"{side} {op['kind']}@{op['at']:+.2f}"
        x0, x1 = op["at"] - op["width"] / 2, op["at"] + op["width"] / 2
        if op["kind"] not in OPENING_KINDS:
            _issue(issues, env_id, "KIT_PARAM", f"{tag}: kind must be one of {OPENING_KINDS}")
        if op["width"] < 0.30:
            _issue(issues, env_id, "KIT_OPENING_SIZE", f"{tag}: width {op['width']:.2f} < 0.30 m")
        if op["head"] - op["sill"] < 0.30:
            _issue(issues, env_id, "KIT_OPENING_SIZE", f"{tag}: head - sill < 0.30 m")
        if op["kind"] in ("door", "opening") and abs(op["sill"]) > 1e-6:
            _issue(issues, env_id, "KIT_DOOR_SILL", f"{tag}: a door must reach the floor (sill 0)")
        if op["sill"] < 0:
            _issue(issues, env_id, "KIT_OPENING_RANGE", f"{tag}: sill below the floor")
        if op["head"] > height - MIN_LINTEL + 1e-6:
            _issue(
                issues,
                env_id,
                "KIT_OPENING_RANGE",
                f"{tag}: head {op['head']:.2f} leaves < {MIN_LINTEL} m of wall under the "
                f"ceiling ({height:.2f} m)",
            )
        if x0 < inner[0] + min_pier - 1e-6 or x1 > inner[1] - min_pier + 1e-6:
            _issue(
                issues,
                env_id,
                "KIT_PIER",
                f"{tag}: needs {min_pier} m of wall to the corner (span "
                f"{inner[0]:+.2f}..{inner[1]:+.2f})",
            )
        if prev_right is not None and x0 - prev_right < min_pier - 1e-6:
            _issue(
                issues,
                env_id,
                "KIT_PIER" if x0 >= prev_right else "KIT_OPENING_OVERLAP",
                f"{tag}: {x0 - prev_right:.2f} m to the previous opening (< {min_pier} m)",
            )
        prev_right = x1


# ---------------------------------------------------------------------------
# Wall fixtures (ventilators, surface conduit, switches, sockets)
# ---------------------------------------------------------------------------

ARCH_W = 0.070  # pieces.ARCH_W
FIX_MARGIN = ARCH_W + 0.06


def _cut(
    a: float, b: float, holes: list[tuple[float, float]], min_len: float
) -> list[tuple[float, float]]:
    out, x = [], a
    for h0, h1 in sorted(holes):
        if h1 <= x or h0 >= b:
            continue
        if h0 - x >= min_len:
            out.append((x, h0))
        x = max(x, h1)
    if b - x >= min_len:
        out.append((x, b))
    return out


def _free(ops, inner, z_lo: float, z_hi: float, min_len: float, edge: float = 0.10):
    """Spans of the wall (inner, less ``edge`` at the corners) clear of openings in [z_lo, z_hi]."""
    holes = [
        (o["at"] - o["width"] / 2 - FIX_MARGIN, o["at"] + o["width"] / 2 + FIX_MARGIN)
        for o in ops
        if o["sill"] < z_hi and o["head"] + ARCH_W > z_lo
    ]
    return _cut(inner[0] + edge, inner[1] - edge, holes, min_len)


def _spread(spans: list[tuple[float, float]], n: int) -> list[float]:
    """``n`` positions: centres of the longest spans, doubling up in the longest if short."""
    if n <= 0 or not spans:
        return []
    ranked = sorted(spans, key=lambda s: s[1] - s[0], reverse=True)
    if len(ranked) >= n:
        return sorted(round((a + b) / 2, 3) for a, b in ranked[:n])
    a, b = ranked[0]
    out = [round(a + (b - a) * (k + 0.5) / n, 3) for k in range(n)]
    return sorted(out)


def plan_fixtures(
    cfg: Any, ops: list[dict[str, Any]], inner: tuple[float, float], h: float, pr_z: float
) -> dict[str, Any]:
    """Resolve ``fixtures`` config into literal positions for ``pieces._wall_fixtures``.

    cfg: false | {vents: n|[at], conduit: bool, switch: bool, sockets: n|[at]}. Defaults: one
    high-level ventilator per 6 m, a conduit run above the picture rail, a switch beside the
    first door (fed from the conduit), one socket on the longest low span.
    """
    if cfg is False:
        return {}
    cfg = dict(cfg or {})
    length = inner[1] - inner[0]
    out: dict[str, Any] = {}
    zv = round(min(h - 0.26, pr_z + 0.22), 3)
    vents = cfg.get("vents", max(1, round(length / 6.0)))
    if isinstance(vents, (list, tuple)):
        ats = [float(a) for a in vents]
    else:
        ats = _spread(_free(ops, inner, zv - 0.10, zv + 0.10, 0.36), int(vents))
    if ats:
        out["vents"] = [{"at": a, "z": zv} for a in ats]
    zc = round(min(h - 0.30, pr_z + 0.08), 3)
    runs: list[tuple[float, float]] = []
    if cfg.get("conduit", True):
        runs = [
            (round(a, 3), round(b, 3)) for a, b in _free(ops, inner, zc - 0.05, zc + 0.05, 0.40)
        ]
        if runs:
            out["conduit"] = {"z": zc, "runs": [list(r) for r in runs]}
    doors = [o for o in ops if o["kind"] in ("door", "opening")]
    sw = cfg.get("switch", bool(doors))
    if sw and doors:
        d = doors[0]
        right = d["at"] + d["width"] / 2 + ARCH_W + 0.12
        left = d["at"] - d["width"] / 2 - ARCH_W - 0.12
        x = right if right < inner[1] - 0.10 else left
        out["switches"] = [
            {"at": round(x, 3), "z": 1.40, "drop": any(a + 0.05 < x < b - 0.05 for a, b in runs)}
        ]
    sockets = cfg.get("sockets", 1)
    if isinstance(sockets, (list, tuple)):
        ats = [float(a) for a in sockets]
    else:
        ats = _spread(_free(ops, inner, 0.20, 0.45, 0.30), int(sockets))
    if ats:
        out["sockets"] = [{"at": a, "z": 0.32} for a in ats]
    return out


# ---------------------------------------------------------------------------
# Planners
# ---------------------------------------------------------------------------


def _trims(params: Mapping[str, Any], default: list[str]) -> list[str]:
    trims = params.get("trims")
    return list(default if trims is None else trims)


def plan_enclosure(
    env: Mapping[str, Any],
    params: Mapping[str, Any],
    *,
    kit: str,
    default_trims: list[str],
    default_floor: str,
    default_ceiling: str,
) -> KitPlan:
    env_id = str(env.get("id", "?"))
    issues: list[KitIssue] = []
    parts: list[KitPart] = []
    w, d = num(params, "width", 7.2), num(params, "depth", 9.6)
    h, t = num(params, "height", 3.6), num(params, "wall_t", 0.24)
    for key, v, lo in (
        ("width", w, 1.0),
        ("depth", d, 1.0),
        ("height", h, 2.2),
        ("wall_t", t, 0.08),
    ):
        if v < lo:
            _issue(issues, env_id, "KIT_PARAM", f"{key} {v:.2f} m < {lo} m")
    walls: Mapping[str, Any] = params.get("walls") or {}
    for side in walls:
        if side not in SIDES:
            _issue(issues, env_id, "KIT_PARAM", f"walls.{side}: unknown side (use {SIDES})")
    trims = _trims(params, default_trims)
    for name in trims:
        if name not in TRIMS:
            _issue(issues, env_id, "KIT_PARAM", f"trims: unknown trim {name!r} (use {TRIMS})")
    dado_cfg = params.get("dado", {})
    dado_h = None if dado_cfg is False else num(dado_cfg or {}, "height", 1.22)
    pr_z = num(params, "picture_rail_z", round(h - 0.55, 3))
    joinery = params.get("joinery") or {}
    min_pier = num(params, "min_pier", MIN_PIER)
    if not 0.10 <= min_pier <= 1.0:
        _issue(issues, env_id, "KIT_PARAM", f"min_pier {min_pier:.2f} m outside 0.10..1.00")

    sashes: dict[tuple, KitPart] = {}
    radiators: dict[tuple, KitPart] = {}
    leaves: dict[tuple, KitPart] = {}
    spans = wall_spans(params, walls)
    for side in SIDES:
        if side not in spans:
            continue
        spec = walls.get(side) or {}
        sp = spans[side]
        inner = sp["inner"]
        ops = _expand_openings(spec, inner)
        check_openings(ops, inner, h, side, env_id, issues, min_pier)
        back = str(spec.get("back_finish", "plain"))
        if back not in ("plain", "interior"):
            _issue(issues, env_id, "KIT_PARAM", f"walls.{side}.back_finish must be plain|interior")
        fixtures = plan_fixtures(spec.get("fixtures", params.get("fixtures")), ops, inner, h, pr_z)
        roles = (
            ["plaster"]
            + (["dado"] if dado_h else [])
            + (["trim"] if ops or trims else [])
            + (["metal"] if fixtures else [])
        )
        rot = SIDE_ROT[side]
        cx, cy = sp["center"]
        parts.append(
            KitPart(
                part=f"wall_{side}",
                piece="wall",
                name=f"{side} wall ({len(ops)} openings)",
                params={
                    "length": round(sp["length"], 4),
                    "height": h,
                    "thickness": t,
                    "inner": [round(inner[0], 4), round(inner[1], 4)],
                    "openings": ops,
                    "dado_h": dado_h,
                    "trims": trims,
                    "picture_rail_z": pr_z,
                    "back_finish": back,
                    "fixtures": fixtures,
                    "seed": SIDES.index(side) + 1,
                },
                roles=roles,
                size=(round(sp["length"], 4), t, h),
                location=(cx, cy, 0.0),
                rot_z=rot,
            )
        )
        for op in ops:
            # Opening centre in the environment frame: wall-local (at, y, z) rotated by `rot`.
            if op["kind"] == "window" and joinery.get("sashes", True):
                cw, ch = op["width"] - 2 * LINING, op["head"] - op["sill"] - 2 * LINING
                od = round(float(op.get("open_deg") or 0.0), 1)
                swing = str(op.get("swing") or "out")
                od_max = 90.0 if swing == "in" else 120.0
                if swing not in ("in", "out"):
                    _issue(issues, env_id, "KIT_PARAM", f"{side} window swing {swing!r} not in/out")
                elif not 0.0 <= od <= od_max:
                    _issue(
                        issues,
                        env_id,
                        "KIT_PARAM",
                        f"{side} window open_deg {od} not 0..{od_max:g} (swing {swing})",
                    )
                inward = swing == "in" and od > 0
                key = (round(cw, 3), round(ch, 3), od, inward)
                local = (op["at"], t / 2 - 0.02 - SASH_DEPTH / 2, op["sill"] + LINING)
                _add_repeat(
                    sashes,
                    key,
                    lambda cw=cw, ch=ch, od=od, inward=inward: KitPart(
                        part=f"sash_{fmt_mm(cw)}x{fmt_mm(ch)}"
                        + (f"_{'i' if inward else 'o'}{od:g}" if od else ""),
                        piece="sash",
                        name=f"casement window {cw:.2f} x {ch:.2f} m"
                        + (f", leaves open {od:g} deg{' inward' if inward else ''}" if od else ""),
                        params={"width": round(cw, 4), "height": round(ch, 4)}
                        | ({"open_deg": od} if od else {})
                        | ({"swing": "in"} if inward else {}),
                        roles=["trim", "glass", "metal"],
                        # open leaves stand out (or in) by about half the clear width x sin(angle)
                        size=(
                            round(cw, 4),
                            round(SASH_DEPTH + (cw - 0.072) / 2 * math.sin(math.radians(od)), 4),
                            round(ch, 4),
                        ),
                        location=(0.0, 0.0, 0.0),
                    ),
                    _place(sp["center"], rot, local),
                    rot,
                )
            if op["kind"] == "door" and joinery.get("doors", True):
                lw = op["width"] - 2 * LINING - 2 * LEAF_GAP
                lh = op["head"] - LINING - 2 * LEAF_GAP
                hinge = op.get("hinge", "left")
                key = (round(lw, 3), round(lh, 3), hinge)
                local = (op["at"], 0.0, LEAF_GAP)
                _add_repeat(
                    leaves,
                    key,
                    lambda lw=lw, lh=lh, hinge=hinge: KitPart(
                        part=f"door_{fmt_mm(lw)}x{fmt_mm(lh)}_{hinge[0]}",
                        piece="door_leaf",
                        name=f"panelled door leaf {lw:.2f} x {lh:.2f} m ({hinge} hinge)",
                        params={
                            "width": round(lw, 4),
                            "height": round(lh, 4),
                            "thickness": DOOR_T,
                            "hinge": hinge,
                            "glazed": bool((params.get("joinery") or {}).get("glazed_doors", True)),
                        },
                        roles=["door", "glass", "metal"],
                        size=(round(lw, 4), DOOR_T, round(lh, 4)),
                        location=(0.0, 0.0, 0.0),
                    ),
                    _place(sp["center"], rot, local),
                    rot,
                )
        for at, rl, rh in _radiator_spots(spec.get("radiators"), ops, side, env_id, issues):
            local = (at, -t / 2 - RAD_GAP - RAD_DEPTH / 2, 0.0)
            _add_repeat(
                radiators,
                (round(rl, 3), round(rh, 3)),
                lambda rl=rl, rh=rh: KitPart(
                    part=f"radiator_{fmt_mm(rl)}",
                    piece="radiator",
                    name=f"cast-iron column radiator {rl:.2f} x {rh:.2f} m",
                    params={"length": round(rl, 4), "height": round(rh, 4)},
                    roles=["metal"],
                    size=radiator_size(rl, rh),
                    location=(0.0, 0.0, 0.0),
                ),
                _place(sp["center"], rot, local),
                rot,
            )
    parts.extend(sashes.values())
    parts.extend(leaves.values())
    parts.extend(radiators.values())

    # Floor: wall centre lines, so it runs under every wall.
    floor = params.get("floor", {})
    if floor is not False:
        floor = dict(floor or {})
        kind = str(floor.get("kind", default_floor))
        if kind not in FLOOR_KINDS:
            _issue(issues, env_id, "KIT_PARAM", f"floor.kind {kind!r} not in {FLOOR_KINDS}")
            kind = default_floor
        ft = num(floor, "thickness", 0.12 if kind == "plank" else 0.14)
        role = f"floor_{kind}"
        roles = (
            [role]
            + (["grout"] if kind == "tile" else [])
            + (["strip"] if kind == "terrazzo" else [])
        )
        fp = {k: v for k, v in floor.items() if k not in ("kind", "thickness")}
        parts.append(
            KitPart(
                part="floor",
                piece="floor",
                name=f"{kind} floor",
                params={"kind": kind, "width": w, "depth": d, "thickness": ft, **fp},
                roles=roles,
                size=(w, d, ft),
                location=(0.0, 0.0, -ft),
            )
        )

    # Ceiling: inside the walls (open ends run to the centre line).
    ceiling = params.get("ceiling", {})
    if ceiling is not False:
        ceiling = dict(ceiling or {})
        kind = str(ceiling.get("kind", default_ceiling))
        if kind not in CEILING_KINDS:
            _issue(issues, env_id, "KIT_PARAM", f"ceiling.kind {kind!r} not in {CEILING_KINDS}")
            kind = default_ceiling
        has = {s: s in spans for s in SIDES}
        x0 = -w / 2 + (t / 2 if has["west"] else 0.0)
        x1 = w / 2 - (t / 2 if has["east"] else 0.0)
        y0 = -d / 2 + (t / 2 if has["south"] else 0.0)
        y1 = d / 2 - (t / 2 if has["north"] else 0.0)
        slab_t = num(ceiling, "slab_t", 0.12)
        beam_depth = num(ceiling, "beam_depth", 0.30) if kind == "beamed" else 0.0
        cornice = bool(ceiling.get("cornice", True))
        # z = 0 of the ceiling piece is its lowest point: cornice foot / pendant hooks (0.09 m)
        # or the corbels under the beams.
        drop = max(beam_depth + (CORBEL_H if kind == "beamed" else 0.0), 0.09)
        cp = {
            k: v for k, v in ceiling.items() if k not in ("kind", "slab_t", "beam_depth", "cornice")
        }
        parts.append(
            KitPart(
                part="ceiling",
                piece="ceiling",
                name=f"{kind} ceiling",
                params={
                    "kind": kind,
                    "width": round(x1 - x0, 4),
                    "depth": round(y1 - y0, 4),
                    "slab_t": slab_t,
                    "beam_depth": beam_depth,
                    "drop": drop,
                    "cornice_sides": [s for s in SIDES if has[s]] if cornice else [],
                    **cp,
                },
                roles=["ceiling"] + (["beam"] if kind == "beamed" else []),
                size=(round(x1 - x0, 4), round(y1 - y0, 4), round(drop + slab_t, 4)),
                location=(round((x0 + x1) / 2, 4), round((y0 + y1) / 2, 4), round(h - drop, 4)),
            )
        )

    for p in parts:
        if len(f"{env_id}_{p.part}") > ASSET_ID_MAX:
            _issue(
                issues,
                env_id,
                "KIT_ID_LENGTH",
                f"asset id {env_id}_{p.part} is longer than {ASSET_ID_MAX} characters",
            )
    return KitPlan(environment=env_id, kit=kit, parts=parts, issues=issues)


def _place(center: tuple[float, float], rot: float, local: tuple[float, float, float]):
    x, y, z = rot_z(local, rot)
    return (round(center[0] + x, 4), round(center[1] + y, 4), round(z, 4))


RAD_DEPTH = 0.16  # pieces.RAD_DEPTH
RAD_GAP = 0.07  # wall face to the back of the radiator (the wall stays)
DEFAULT_RADIATOR = {"length": 1.35, "height": 0.80}


def _radiator_spots(
    cfg: Any, ops: list[dict[str, Any]], side: str, env_id: str, issues: list[KitIssue]
) -> list[tuple[float, float, float]]:
    """``radiators`` config → (at, length, height) per radiator; under the windows by default."""
    if not cfg:
        return []
    cfg = dict(DEFAULT_RADIATOR) | (cfg if isinstance(cfg, dict) else {})
    rl, rh = float(cfg["length"]), float(cfg["height"])
    if not (0.4 <= rl <= 3.0 and 0.3 <= rh <= 1.2):
        _issue(issues, env_id, "KIT_PARAM", f"walls.{side}.radiators: size {rl}x{rh} m")
        return []
    ats = cfg.get("at")
    if ats is None:
        ats = [o["at"] for o in ops if o["kind"] == "window"]
    out = []
    for at in ats:
        at = float(at)
        under = [o for o in ops if abs(o["at"] - at) < o["width"] / 2 + rl / 2]
        if any(o["kind"] == "window" and o["sill"] < rh + 0.03 for o in under) or any(
            o["kind"] != "window" for o in under
        ):
            _issue(
                issues,
                env_id,
                "KIT_OPENING_OVERLAP",
                f"walls.{side}.radiators@{at:+.2f}: clashes with an opening above or beside it",
            )
            continue
        out.append((at, rl, rh))
    return out


def _add_repeat(store: dict, key: tuple, make, loc, rot: float) -> None:
    if key not in store:
        part = make()
        part.location = loc
        part.rot_z = rot
        store[key] = part
    else:
        store[key].extra.append((loc, rot))


def plan_room(env: Mapping[str, Any]) -> KitPlan:
    return plan_enclosure(
        env,
        env.get("params") or {},
        kit="room",
        default_trims=["skirting", "chair_rail", "picture_rail"],
        default_floor="plank",
        default_ceiling="flat",
    )


def corridor_params(params: Mapping[str, Any]) -> dict[str, Any]:
    """Corridor shorthand → room parameters (corridor frame runs along +Y)."""
    length, width = num(params, "length", 12.0), num(params, "width", 2.4)
    t = num(params, "wall_t", 0.24)
    outer = str(params.get("outer_side", "east"))
    inner = "west" if outer == "east" else "east"
    ends = params.get("ends") or {}
    walls: dict[str, Any] = {}
    for end in ("north", "south"):
        spec = ends.get(end, {"none": True})
        walls[end] = dict(spec)
    out_spec = dict(params.get("outer") or {})
    if not out_spec.get("none"):
        bays = out_spec.pop("bays", None)
        win = dict(DEFAULT_WINDOW)
        win.update(out_spec.pop("window", {}) or {})
        if "windows" not in out_spec and "openings" not in out_spec:
            n = int(bays or max(1, round(length / 2.4)))
            win["count"] = n
            out_spec["windows"] = win
    walls[outer] = out_spec
    in_spec = dict(params.get("inner") or {})
    if not in_spec.get("none"):
        # Inner-wall positions are given along the corridor (+Y, corridor frame) and turned
        # into the wall's own left→right axis here.
        y0 = -length / 2 + (0.0 if walls["south"].get("none") else t / 2)
        y1 = length / 2 - (0.0 if walls["north"].get("none") else t / 2)
        cy, sign = (y0 + y1) / 2, (1.0 if inner == "west" else -1.0)
        doors = in_spec.pop("doors", []) or []
        transoms = in_spec.pop("transoms", None)
        ops_y = list(in_spec.pop("openings", []) or [])
        ops_y += [{"kind": "door", **dd} for dd in doors]
        if transoms:
            tr = dict(DEFAULT_TRANSOM)
            tr.update(transoms if isinstance(transoms, dict) else {})
            n = int(tr.pop("count", max(1, round(length / 2.4))))
            for i in range(n):
                at = y0 + (y1 - y0) * (i + 0.5) / n
                # Drop a transom light that would crowd a door.
                if any(
                    abs(at - float(o.get("at", 0.0)))
                    < (tr["width"] + float(o.get("width", DEFAULT_DOOR["width"]))) / 2 + MIN_PIER
                    for o in ops_y
                    if o.get("kind", "door") in ("door", "opening")
                ):
                    continue
                ops_y.append({"kind": "window", "at": round(at, 4), **tr})
        in_spec["openings"] = [
            {**o, "at": round(sign * (float(o.get("at", 0.0)) - cy), 4)} for o in ops_y
        ]
    walls[inner] = in_spec
    out = {
        k: v
        for k, v in params.items()
        if k not in ("length", "outer_side", "ends", "outer", "inner")
    }
    out.update({"width": width, "depth": length, "walls": walls})
    return out


def plan_corridor(env: Mapping[str, Any]) -> KitPlan:
    return plan_enclosure(
        env,
        corridor_params(env.get("params") or {}),
        kit="corridor",
        default_trims=["skirting", "chair_rail"],
        default_floor="terrazzo",
        default_ceiling="flat",
    )
