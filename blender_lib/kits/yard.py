"""``yard`` kit planner: a walled front yard — lawn, paved walkways, raised flowerbeds, a
boundary wall with a wrought-iron double gate, drain grates.

Pure Python. The environment frame has its origin at the centre of the yard on the ground;
``width`` runs along X, ``depth`` along Y. Boundary walls stand inside the yard edge (their
end piers are flush with it) and are rotated like enclosure walls (local +Y outward). Walls are
symmetric front-to-back, so a wall is flipped by 180 deg whenever that lets two sides share one
asset. See ``docs/ENV_KITS.md``.
"""

from __future__ import annotations

import json
import math
from collections.abc import Mapping, Sequence
from typing import Any

from blender_lib.kits.enclosure import SIDE_ROT, SIDES, _add_repeat, _issue
from blender_lib.kits.grounds import (
    BED_SINK,
    DRAIN_SINK,
    GATE_GAP,
    GATE_LIFT,
    GATE_PIER_W,
    LAWN_T,
    PATH_KERB_W,
    PATH_SINK,
    WALL_PIER_PROUD,
)
from blender_lib.kits.model import ASSET_ID_MAX, KitIssue, KitPart, KitPlan, num, rot_z

Rect = tuple[float, float, float, float]  # x0, y0, x1, y1 (axis-aligned, environment frame)

DEFAULT_WALL = {"height": 1.6, "thickness": 0.30, "sides": ["south", "east", "west"]}
DEFAULT_GATE_W = 2.4
GATE_H_EXTRA = 0.20  # gate stands above the wall coping
EPS = 1e-6
PLANT_SPACING = (0.25, 0.80)  # beds[].plant_spacing, metres between bedding-plant clumps


def _overlap(a: Rect, b: Rect, eps: float = 0.005) -> bool:
    return a[0] < b[2] - eps and b[0] < a[2] - eps and a[1] < b[3] - eps and b[1] < a[3] - eps


def _rect(cx: float, cy: float, w: float, d: float) -> Rect:
    return (cx - w / 2, cy - d / 2, cx + w / 2, cy + d / 2)


def _wall_lines(W: float, D: float, pd: float, sides: Sequence[str]) -> dict[str, dict[str, Any]]:
    """Per present side: centre-line, run interval along its own axis (environment frame).
    ``pd`` is the square pier size; end piers sit flush with the yard edge."""
    c = pd / 2
    out: dict[str, dict[str, Any]] = {}
    for s in sides:
        if s in ("north", "south"):
            y = (D / 2 - c) * (1 if s == "north" else -1)
            out[s] = {"axis": "x", "fixed": y, "lo": -W / 2, "hi": W / 2, "piers": {"lo", "hi"}}
    for s in sides:
        if s in ("east", "west"):
            x = (W / 2 - c) * (1 if s == "east" else -1)
            lo, hi, piers = -D / 2, D / 2, set()
            if "south" in out:
                lo += pd
            else:
                piers.add("lo")
            if "north" in out:
                hi -= pd
            else:
                piers.add("hi")
            out[s] = {"axis": "y", "fixed": x, "lo": lo, "hi": hi, "piers": piers}
    return out


def _local_x(side: str, rot: float) -> tuple[float, float]:
    """World direction of a wall's local +X for rotation ``rot``."""
    x, y, _ = rot_z((1.0, 0.0, 0.0), rot)
    return round(x, 6), round(y, 6)


def _yard_layout(env: Mapping[str, Any]) -> dict[str, Any]:
    p = env.get("params") or {}
    W, D = num(p, "width", 20.0), num(p, "depth", 12.0)
    wall = p.get("wall", {})
    wall = None if wall is False else {**DEFAULT_WALL, **(wall or {})}
    sides = [s for s in (wall or {}).get("sides", []) if s in SIDES]
    pd = num(wall or {}, "thickness", 0.30) + 2 * WALL_PIER_PROUD
    lines = _wall_lines(W, D, pd, sides) if wall else {}
    gate = (wall or {}).get("gate")
    return {"p": p, "W": W, "D": D, "wall": wall, "lines": lines, "gate": gate, "pd": pd}


def _wall_runs(lay: Mapping[str, Any]) -> list[tuple[str, Rect]]:
    """Solid wall footprints (gate opening removed) for overlap / path checks."""
    out: list[tuple[str, Rect]] = []
    wall, gate = lay["wall"], lay["gate"]
    if not wall:
        return out
    pd = lay["pd"]
    for side, ln in lay["lines"].items():
        lo, hi = ln["lo"], ln["hi"]
        cuts = []
        if isinstance(gate, Mapping) and gate.get("side") == side:
            gw = num(gate, "width", DEFAULT_GATE_W)
            at = num(gate, "at", 0.0)
            cuts.append((at - gw / 2, at + gw / 2))
        a = lo
        for c0, c1 in [*sorted(cuts), (hi, hi)]:
            if c0 - a > EPS:
                if ln["axis"] == "x":
                    out.append((side, (a, ln["fixed"] - pd / 2, c0, ln["fixed"] + pd / 2)))
                else:
                    out.append((side, (ln["fixed"] - pd / 2, a, ln["fixed"] + pd / 2, c0)))
            a = c1
    return out


def plan_yard(env: Mapping[str, Any]) -> KitPlan:
    env_id = str(env.get("id", ""))
    issues: list[KitIssue] = []
    lay = _yard_layout(env)
    p, W, D, wall, gate = lay["p"], lay["W"], lay["D"], lay["wall"], lay["gate"]
    if W < 3.0 or D < 3.0:
        _issue(issues, env_id, "KIT_PARAM", "yard needs width/depth >= 3 m")
        return KitPlan(env_id, "yard", [], issues)
    seed = int(p.get("seed", 1))
    parts: list[KitPart] = []
    yard_rect = (-W / 2, -D / 2, W / 2, D / 2)

    # Lawn: one slab over the whole yard, its top at ground level.
    if p.get("ground", True):
        step = max(0.20, math.sqrt(W * D / 30000.0))
        parts.append(
            KitPart(
                part="lawn",
                piece="lawn",
                name="mown lawn",
                params={"width": W, "depth": D, "seed": seed, "step": round(step, 3)},
                roles=["grass"],
                size=(W, D, LAWN_T),
                location=(0.0, 0.0, -LAWN_T),
                collection="04_Foliage",
                tier_cap="mid",
            )
        )

    # Boundary walls (+ gate).
    if wall:
        h, t = num(wall, "height", 1.6), num(wall, "thickness", 0.30)
        if not 0.6 <= h <= 3.0:
            _issue(issues, env_id, "KIT_PARAM", f"wall.height {h} outside 0.6..3.0")
        if isinstance(gate, Mapping) and gate.get("side") not in lay["lines"]:
            _issue(issues, env_id, "KIT_PARAM", f"wall.gate.side {gate.get('side')!r} has no wall")
        walls: dict[str, KitPart] = {}
        for side, ln in lay["lines"].items():
            length = ln["hi"] - ln["lo"]
            mid = (ln["lo"] + ln["hi"]) / 2
            center = (mid, ln["fixed"]) if ln["axis"] == "x" else (ln["fixed"], mid)
            base_rot = SIDE_ROT[side]
            opening = None
            if isinstance(gate, Mapping) and gate.get("side") == side:
                gw = num(gate, "width", DEFAULT_GATE_W)
                at = num(gate, "at", 0.0)
                margin = GATE_PIER_W + lay["pd"] + 0.3
                if not (ln["lo"] + margin <= at - gw / 2 and at + gw / 2 <= ln["hi"] - margin):
                    _issue(
                        issues,
                        env_id,
                        "KIT_PARAM",
                        f"gate on {side} ({at:+.2f} m, {gw:.2f} m wide) does not fit the wall run "
                        "with its gate piers",
                    )
                opening = (at - mid, gw)  # along the world axis, relative to the wall centre
            best = None
            for rot in (base_rot, base_rot + 180.0):
                ux, uy = _local_x(side, rot)
                sgn = ux if ln["axis"] == "x" else uy  # +1: local +X along the world axis
                ends = sorted(
                    {"lo": "lo" if sgn > 0 else "hi", "hi": "hi" if sgn > 0 else "lo"}[e]
                    for e in ln["piers"]
                )
                prm: dict[str, Any] = {
                    "length": round(length, 4),
                    "height": h,
                    "thickness": t,
                    "end_piers": ends,
                    "seed": seed,
                }
                if opening:
                    prm["opening"] = {"at": round(sgn * opening[0], 4), "width": opening[1]}
                key = json.dumps(prm, sort_keys=True)
                cand = (key, prm, ((rot + 180.0) % 360.0) - 180.0)
                if best is None or cand[0] < best[0]:
                    best = cand
            key, prm, rot = best
            loc = (round(center[0], 4), round(center[1], 4), 0.0)
            tall = h + (0.45 + 0.16 + 0.33 if opening else 0.16)
            _add_repeat(
                walls,
                (key,),
                lambda side=side, prm=prm, length=length, tall=tall: KitPart(
                    part=f"wall_{side}",
                    piece="yard_wall",
                    name=f"boundary wall {length:.1f} m"
                    + (" with gate piers" if prm.get("opening") else ""),
                    params=prm,
                    roles=["render", "stone"],
                    size=(
                        round(length + 0.03 * len(prm["end_piers"]), 4),
                        round(lay["pd"] + 0.06, 4),
                        round(tall, 4),
                    ),
                    location=(0.0, 0.0, 0.0),
                ),
                loc,
                rot,
            )
            if opening:
                gw = opening[1]
                gc = (
                    (mid + opening[0], ln["fixed"])
                    if ln["axis"] == "x"
                    else (ln["fixed"], mid + opening[0])
                )
                gh = round(h + GATE_H_EXTRA, 4)
                gprm: dict[str, Any] = {"width": round(gw - 2 * GATE_GAP, 4), "height": gh}
                sign = gate.get("sign")
                if sign:
                    sign = {} if sign is True else dict(sign)
                    sw = num(sign, "width", round(0.62 * (gw - 2 * GATE_GAP), 3))
                    sh = num(sign, "height", 0.62)
                    rise = num(sign, "rise", 0.45)
                    if not (0.3 <= sw <= gw - 0.6 and 0.2 <= sh <= 1.5 and 0.0 <= rise <= 1.5):
                        _issue(
                            issues,
                            env_id,
                            "KIT_PARAM",
                            f"wall.gate.sign {sw:.2f} x {sh:.2f} m (rise {rise:.2f}) does not fit "
                            f"a {gw:.2f} m gate (width 0.3..{gw - 0.6:.2f}, height 0.2..1.5, "
                            "rise 0..1.5)",
                        )
                    gprm["sign"] = {"width": sw, "height": sh, "rise": rise}
                parts.append(
                    KitPart(
                        part="gate",
                        piece="gate",
                        name="wrought-iron double gate"
                        + (" with overhead sign arch" if sign else ""),
                        params=gprm,
                        roles=["iron"],
                        size=(
                            (round(gw - 2 * GATE_GAP, 4), 0.07, round(gh - 0.01, 4))
                            if not sign
                            else (
                                round(gw + 0.08, 4),
                                0.09,
                                round(
                                    gh
                                    + 0.07
                                    + gprm["sign"]["height"]
                                    + 0.12
                                    + gprm["sign"]["rise"]
                                    + 0.245,
                                    4,
                                ),
                            )
                        ),
                        location=(round(gc[0], 4), round(gc[1], 4), GATE_LIFT),
                        rot_z=base_rot,
                        collection="03_Props",
                    )
                )
        parts.extend(walls.values())

    # Raised flowerbeds.
    beds: dict[tuple, KitPart] = {}
    bed_rects: list[Rect] = []
    for k, b in enumerate(p.get("beds") or []):
        at = b.get("at", (0.0, 0.0))
        bw, bd = (float(v) for v in b.get("size", (3.0, 1.2)))
        if bw < 0.6 or bd < 0.6:
            _issue(issues, env_id, "KIT_PARAM", f"beds[{k}] smaller than 0.6 m")
            continue
        gap = b.get("plant_spacing")
        if gap is not None and not PLANT_SPACING[0] <= float(gap) <= PLANT_SPACING[1]:
            _issue(issues, env_id, "KIT_PARAM", f"beds[{k}].plant_spacing outside {PLANT_SPACING}")
            gap = None
        extra: dict[str, Any] = {} if gap is None else {"plant_spacing": float(gap)}
        bed_h = b.get("height")
        if bed_h is not None:
            if not 0.15 <= float(bed_h) <= 1.50:
                _issue(issues, env_id, "KIT_PARAM", f"beds[{k}].height outside (0.15, 1.50)")
                bed_h = None
            else:
                extra["height"] = round(float(bed_h), 4)
        r = _rect(float(at[0]), float(at[1]), bw, bd)
        bed_rects.append(r)
        if not (
            r[0] >= yard_rect[0] - EPS
            and r[2] <= yard_rect[2] + EPS
            and r[1] >= yard_rect[1] - EPS
            and r[3] <= yard_rect[3] + EPS
        ):
            _issue(issues, env_id, "KIT_PARAM", f"beds[{k}] leaves the yard")
        sz_h = round(float(bed_h) + 0.15, 4) if bed_h is not None else 0.40
        _add_repeat(
            beds,
            (bw, bd, gap, bed_h),
            lambda bw=bw, bd=bd, extra=extra, sz_h=sz_h: KitPart(
                part=f"bed_{round(bw * 100)}x{round(bd * 100)}",
                piece="flowerbed",
                name="raised flowerbed",
                params={"width": bw, "depth": bd, "seed": seed, **extra},
                roles=["kerb", "soil"],
                size=(bw, bd, sz_h),
                location=(0.0, 0.0, 0.0),
                collection="03_Props",
                tier_cap="mid",
            ),
            (float(at[0]), float(at[1]), -BED_SINK),
            0.0,
        )
    parts.extend(beds.values())

    # Paved walkways (axis-aligned; KIT_PATH when they leave the yard, hit a bed or a wall).
    runs = _wall_runs(lay)
    paths: dict[tuple, KitPart] = {}
    for k, w in enumerate(p.get("paths") or []):
        (x0, y0), (x1, y1) = (tuple(map(float, w["from"])), tuple(map(float, w["to"])))
        pw = float(w.get("width", 1.8))
        if abs(x0 - x1) > EPS and abs(y0 - y1) > EPS:
            _issue(issues, env_id, "KIT_PATH", f"paths[{k}] is not axis-aligned")
            continue
        length = math.hypot(x1 - x0, y1 - y0)
        if length < 0.9:
            _issue(issues, env_id, "KIT_PATH", f"paths[{k}] is shorter than 0.9 m")
            continue
        along_y = abs(x0 - x1) <= EPS
        full = pw + 2 * PATH_KERB_W
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        r = _rect(cx, cy, full, length) if along_y else _rect(cx, cy, length, full)
        if (
            r[0] < yard_rect[0] - EPS
            or r[2] > yard_rect[2] + EPS
            or r[1] < yard_rect[1] - EPS
            or r[3] > yard_rect[3] + EPS
        ):
            _issue(issues, env_id, "KIT_PATH", f"paths[{k}] leaves the yard")
        for j, br in enumerate(bed_rects):
            if _overlap(r, br):
                _issue(issues, env_id, "KIT_PATH", f"paths[{k}] runs into beds[{j}]")
        for side, wr in runs:
            if _overlap(r, wr):
                _issue(
                    issues,
                    env_id,
                    "KIT_PATH",
                    f"paths[{k}] crosses the {side} wall outside the gate",
                )
        _add_repeat(
            paths,
            (round(length, 4), pw),
            lambda length=length, pw=pw, full=full: KitPart(
                part=f"path_{round(length * 100)}x{round(pw * 100)}",
                piece="path",
                name="stone-flag walkway with kerbs",
                params={"length": round(length, 4), "width": pw, "seed": seed},
                roles=["paving", "kerb"],
                size=(round(full, 4), round(length, 4), 0.15),
                location=(0.0, 0.0, 0.0),
            ),
            (round(cx, 4), round(cy, 4), -PATH_SINK),
            0.0 if along_y else 90.0,
        )
    parts.extend(paths.values())

    # Drain grates.
    drains = [tuple(map(float, d)) for d in p.get("drains") or []]
    if drains:
        dr = KitPart(
            part="drain",
            piece="drain",
            name="cast-iron gully grate",
            params={"size": 0.40},
            roles=["metal", "stone"],
            size=(0.56, 0.56, 0.06),
            location=(round(drains[0][0], 4), round(drains[0][1], 4), -DRAIN_SINK),
            collection="03_Props",
            tier_cap="small",
        )
        dr.extra = [((round(x, 4), round(y, 4), -DRAIN_SINK), 0.0) for x, y in drains[1:]]
        parts.append(dr)

    for part in parts:
        if len(f"{env_id}_{part.part}") > ASSET_ID_MAX:
            _issue(
                issues,
                env_id,
                "KIT_ID_LENGTH",
                f"asset id {env_id}_{part.part} is longer than {ASSET_ID_MAX} characters",
            )
    return KitPlan(environment=env_id, kit="yard", parts=parts, issues=issues)


def yard_footprints(env: Mapping[str, Any]) -> list[list[tuple[float, float]]]:
    """Environment-frame ground rectangles of solid things (walls incl. piers, beds, drains) for
    KIT_ENV_OVERLAP. Lawn and walkways are surfaces, so they may run under another environment."""
    lay = _yard_layout(env)
    p = lay["p"]
    rects: list[Rect] = [r for _, r in _wall_runs(lay)]
    for b in p.get("beds") or []:
        at = b.get("at", (0.0, 0.0))
        bw, bd = (float(v) for v in b.get("size", (3.0, 1.2)))
        rects.append(_rect(float(at[0]), float(at[1]), bw, bd))
    for d in p.get("drains") or []:
        rects.append(_rect(float(d[0]), float(d[1]), 0.56, 0.56))
    return [[(r[0], r[1]), (r[2], r[1]), (r[2], r[3]), (r[0], r[3])] for r in rects]


def yard_cover(env: Mapping[str, Any]) -> list[list[tuple[float, float]]]:
    """The whole yard (lawn edge to lawn edge): ground the terrain must not poke through."""
    lay = _yard_layout(env)
    W, D = lay["W"], lay["D"]
    return [[(-W / 2, -D / 2), (W / 2, -D / 2), (W / 2, D / 2), (-W / 2, D / 2)]]


__all__ = ["DEFAULT_WALL", "plan_yard", "yard_cover", "yard_footprints"]
