"""``facade`` kit planner: a rectangular masonry building seen from outside.

Pure Python. The environment frame has its origin at the centre of the building footprint on
the ground; ``length`` runs along X, ``depth`` along Y. Each side is a ``facade_wall`` rotated
like an enclosure wall (local +Y outward), with regular window bays on every floor, rusticated
corner piers and bay pilasters, a hip / gable tiled roof, eaves gutters with downspouts, and an
optional entrance (double door, portico, stone steps). See ``docs/ENV_KITS.md``.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from typing import Any

from blender_lib.kits.enclosure import (
    DOOR_T,
    LEAF_GAP,
    LINING,
    SASH_DEPTH,
    SIDE_ROT,
    SIDES,
    _add_repeat,
    _issue,
    _place,
    check_openings,
)
from blender_lib.kits.exterior import (
    EAVES_DROP,
    FASCIA_H,
    GUTTER_R,
    PIER_COVER,
    PIER_IN,
    PIER_PROUD,
    PIER_W,
    PILASTER_BACK,
    PILASTER_PROUD,
    PILASTER_W,
    PIPE_R,
    STRAP_OUT,
    gutter_rim,
)
from blender_lib.kits.grounds import BED_SINK
from blender_lib.kits.model import ASSET_ID_MAX, KitIssue, KitPart, KitPlan, fmt_mm, num, rot_z
from blender_lib.kits.nature import grown_placement, grown_size
from blender_lib.kits.pieces import ARCH_W
from blender_lib.kits.porch import COLUMN_RANGE, PITCH_RANGE, porch_size

DEFAULT_WINDOW = {"width": 1.50, "sill": 0.90, "head": 2.70}  # relative to each floor level
DEFAULT_ENTRANCE = {"width": 1.80, "head": 2.80}
ROOF_KINDS = ("hip", "gable")
STEP_RISE = (0.12, 0.20)  # comfortable outdoor riser range (KIT_STEP_RISE)
STEP_TREAD = 0.30
PILASTER_RANGE = (0.20, 0.60)  # pilasters.width
INNER_TOL = 0.05  # an inner_sash `at` must land this close to a window bay
PIPE_STANDOFF = 0.11  # downspout centre in front of the wall face (clears the plinth)


def _side_spec(params: Mapping[str, Any], side: str) -> dict[str, Any] | None:
    """Window bays of one side; ``"blank"`` / ``false`` = a plain wall."""
    spec = (params.get("sides") or {}).get(side, {})
    if spec in ("blank", False):
        return None
    return dict(spec or {})


def _inner_sash(
    spec: Mapping[str, Any], floors: int, env_id: str, side: str, issues: list[KitIssue]
) -> dict[int, list[float]]:
    """``inner_sash``: window bays whose sash an interior kit wall right behind supplies (the
    facade then leaves the opening unglazed). ``[{"floor": 1, "at": [..]}]``, ``at`` seen from
    outside like ``entrance.at``; no ``at`` = every window of that floor. Returns floor index ->
    wall-local x list (``None`` entries mean the whole floor)."""
    out: dict[int, list[Any]] = {}
    for item in spec.get("inner_sash") or []:
        f = int(item.get("floor", 1)) - 1
        if not 0 <= f < floors:
            _issue(issues, env_id, "KIT_PARAM", f"{side}: inner_sash floor {f + 1} out of range")
            continue
        ats = item.get("at")
        out.setdefault(f, []).extend([None] if ats is None else [-float(a) for a in ats])
    return out


def _take_inner(inner: dict[int, list[Any]], f: int, x: float) -> bool:
    """True if window bay ``x`` of floor ``f`` is listed in ``inner`` (consumes the match, so
    leftovers can be reported)."""
    ats = inner.get(f, [])
    if None in ats:
        return True
    for k, a in enumerate(ats):
        if abs(a - x) <= INNER_TOL:
            del ats[k]
            return True
    return False


def plan_facade(env: Mapping[str, Any]) -> KitPlan:
    env_id = str(env.get("id", ""))
    p = env.get("params") or {}
    issues: list[KitIssue] = []
    L, D = num(p, "length", 20.0), num(p, "depth", 10.0)
    t = num(p, "thickness", 0.40)
    floors = int(p.get("floors", 2))
    floor_h = num(p, "floor_h", 3.5)
    floor_z = num(p, "floor_z", 0.45)
    H = round(floor_z + floors * floor_h, 4)
    if L < 4.0 or D < 4.0 or floors < 1:
        _issue(issues, env_id, "KIT_PARAM", "facade needs length/depth >= 4 m and floors >= 1")
        return KitPlan(env_id, "facade", [], issues)
    win = {**DEFAULT_WINDOW, **(p.get("window") or {})}
    pil = p.get("pilasters", True)
    use_pilasters = bool(pil)
    pil_w = num(pil, "width", PILASTER_W) if isinstance(pil, Mapping) else PILASTER_W
    if not PILASTER_RANGE[0] - 1e-6 <= pil_w <= PILASTER_RANGE[1] + 1e-6:
        _issue(issues, env_id, "KIT_PARAM", f"pilasters.width {pil_w} outside {PILASTER_RANGE}")
        pil_w = PILASTER_W

    plinth_h: float | None = None
    if "plinth_h" in p and p["plinth_h"] is not None:
        plinth_h = float(p["plinth_h"])
        if not 0.15 - 1e-6 <= plinth_h <= 1.80 + 1e-6:
            _issue(issues, env_id, "KIT_PARAM", f"plinth_h {plinth_h} outside (0.15, 1.80)")
            plinth_h = None

    bay_piers_cfg: dict[str, float] | None = None
    if p.get("bay_piers"):
        bp = p["bay_piers"]
        if not isinstance(bp, Mapping):
            _issue(issues, env_id, "KIT_PARAM", "bay_piers must be a mapping")
        else:
            bp_w = float(bp.get("width", 0.50))
            bp_d = float(bp.get("depth", 0.34))
            bp_p = float(bp.get("project", 0.22))
            if not (0.25 <= bp_w <= 1.20 and 0.15 <= bp_d <= 0.80 and 0.04 <= bp_p <= bp_d):
                _issue(
                    issues,
                    env_id,
                    "KIT_PARAM",
                    f"bay_piers width={bp_w}/depth={bp_d}/project={bp_p} out of range",
                )
            else:
                bay_piers_cfg = {
                    "width": round(bp_w, 4),
                    "depth": round(bp_d, 4),
                    "project": round(bp_p, 4),
                }
    masonry_relief = bool(p.get("masonry_relief", False))

    ent = p.get("entrance")
    ent = {**DEFAULT_ENTRANCE, **ent} if isinstance(ent, Mapping) else None
    if ent is not None and ent.get("side", "south") not in SIDES:
        _issue(issues, env_id, "KIT_PARAM", f"entrance.side must be one of {SIDES}")
        ent = None

    parts: list[KitPart] = []
    sashes: dict[tuple, KitPart] = {}
    leaves: dict[tuple, KitPart] = {}
    pil_store: dict[tuple, KitPart] = {}
    strings = [round(floor_z + k * floor_h, 4) for k in range(1, floors)]

    for side in SIDES:
        spec = _side_spec(p, side)
        recess = num(spec or {}, "window_recess_m", 0.02)
        if recess != 0.02 and not 0.08 <= recess <= t - SASH_DEPTH - 0.05:
            _issue(
                issues,
                env_id,
                "KIT_PARAM",
                f"{side}: window_recess_m must leave space for sash, stop and interior lining",
            )
            recess = 0.02
        rot = SIDE_ROT[side]
        ns = side in ("north", "south")
        ext = L if ns else D  # exterior length of this side
        wall_len = L if ns else D - 2 * t
        sgn = 1.0 if side in ("north", "east") else -1.0
        center = (0.0, sgn * (D / 2 - t / 2)) if ns else (sgn * (L / 2 - t / 2), 0.0)
        half_span = ext / 2 - PIER_COVER
        ops_all: list[dict[str, Any]] = []
        inner_ops: set[tuple[float, float]] = set()  # (at, sill) glazed by an interior wall
        bay_pos: list[float] = []
        if spec is not None:
            sw = {**win, **(spec.get("window") or {})}
            n = int(spec.get("bays", max(1, round(2 * half_span / 3.0))))
            bay = 2 * half_span / max(1, n)
            bay_pos = [-half_span + bay * (k + 0.5) for k in range(n)]
            if spec.get("at") is not None:  # explicit bay positions, seen from outside
                bay_pos = sorted(round(-float(a), 4) for a in spec["at"])
                n = len(bay_pos)
                gaps = [b - a for a, b in zip(bay_pos, bay_pos[1:], strict=False)]
                bay = min([*gaps, *(2 * (half_span - abs(x)) for x in bay_pos)], default=bay)
            clear = bay / 2 - (pil_w / 2 + 0.05 if use_pilasters and n > 1 else 0.0)
            if sw["width"] / 2 + ARCH_W + 0.06 > clear + 1e-6:
                _issue(
                    issues,
                    env_id,
                    "KIT_PIER",
                    f"{side}: window {sw['width']:.2f} m does not fit a {bay:.2f} m bay "
                    "between its pilasters",
                )
            inner = _inner_sash(spec, floors, env_id, side, issues)
            door_x = None
            if ent is not None and ent.get("side", "south") == side:
                door_x = -float(ent.get("at", 0.0))  # `at` is seen from outside
            for f in range(floors):
                base = floor_z + f * floor_h
                rel: list[dict[str, Any]] = []
                for x in bay_pos:
                    if (
                        f == 0
                        and door_x is not None
                        and abs(x - door_x) < (ent["width"] / 2 + sw["width"] / 2 + 0.2)
                    ):
                        continue
                    rel.append(
                        {
                            "kind": "window",
                            "inner": _take_inner(inner, f, x),
                            "at": round(x, 4),
                            "width": sw["width"],
                            "sill": sw["sill"],
                            "head": sw["head"],
                        }
                    )
                if f == 0 and door_x is not None:
                    rel.append(
                        {
                            "kind": "door",
                            "at": round(door_x, 4),
                            "width": ent["width"],
                            "sill": 0.0,
                            "head": ent["head"],
                        }
                    )
                rel.sort(key=lambda o: o["at"])
                for at in (a for a in inner.get(f, []) if a is not None):
                    _issue(
                        issues,
                        env_id,
                        "KIT_PARAM",
                        f"{side} floor {f + 1}: inner_sash at {-at:g} matches no window bay",
                    )
                check_openings(
                    rel, (-half_span, half_span), floor_h, f"{side} floor {f + 1}", env_id, issues
                )
                for o in rel:
                    if o.pop("inner", False):
                        inner_ops.add((round(o["at"], 4), round(base + o["sill"], 4)))
                    o = dict(o, sill=round(base + o["sill"], 4), head=round(base + o["head"], 4))
                    if o["kind"] == "door":
                        o["portico"] = bool(ent.get("portico", True))
                    ops_all.append(o)
        wall_params: dict[str, Any] = {
            "length": round(wall_len, 4),
            "height": H,
            "thickness": t,
            "floor_z": floor_z,
            "openings": ops_all,
            "string_courses": strings,
            "frieze_z": round(H - 0.30, 4),
            "seed": SIDES.index(side) + 11,
            # a blank wall carries its detail in a finer render relief
            **({} if ops_all and wall_len * H > 100.0 else {"relief_step": 0.18}),
        }
        if spec and "render_course_m" in spec:
            course = num(spec, "render_course_m", 0)
            if masonry_relief or not 0.25 <= course <= 0.55:
                _issue(
                    issues,
                    env_id,
                    "KIT_PARAM",
                    f"{side}: render_course_m needs plaster and 0.25..0.55 m spacing",
                )
            else:
                wall_params["render_course_m"] = course
        if recess != 0.02:
            wall_params["window_recess_m"] = recess
        if plinth_h is not None:
            wall_params["plinth_h"] = round(plinth_h, 4)
        if masonry_relief:
            wall_params["masonry_relief"] = True
        if bay_piers_cfg is not None and len(bay_pos) > 1:
            bay = bay_pos[1] - bay_pos[0]
            bp_positions: list[float] = []
            for k in range(len(bay_pos) + 1):
                px = round(-half_span + bay * k, 4)
                half_bw = bay_piers_cfg["width"] / 2 - 0.02
                if any(abs(px - float(o["at"])) < float(o["width"]) / 2 + half_bw for o in ops_all):
                    continue
                bp_positions.append(px)
            if bp_positions:
                wall_params["bay_piers"] = {**bay_piers_cfg, "positions": bp_positions}
        parts.append(
            KitPart(
                part=f"wall_{side}",
                piece="facade_wall",
                name=f"{side} facade wall",
                params=wall_params,
                roles=["render", "stone", "trim"],
                size=(round(wall_len, 4), t, H),
                location=(round(center[0], 4), round(center[1], 4), 0.0),
                rot_z=rot,
            )
        )
        for o in ops_all:
            if o["kind"] == "window" and (o["at"], o["sill"]) in inner_ops:
                continue  # the interior kit wall behind this opening carries the sash
            if o["kind"] == "window":
                cw, ch = o["width"] - 2 * LINING, o["head"] - o["sill"] - 2 * LINING
                local = (o["at"], t / 2 - recess - SASH_DEPTH / 2, o["sill"] + LINING)
                _add_repeat(
                    sashes,
                    (round(cw, 3), round(ch, 3)),
                    lambda cw=cw, ch=ch: KitPart(
                        part=f"sash_{fmt_mm(cw)}x{fmt_mm(ch)}",
                        piece="sash",
                        name=f"casement window {cw:.2f} x {ch:.2f} m",
                        params={"width": round(cw, 4), "height": round(ch, 4)},
                        roles=["trim", "glass", "metal"],
                        size=(round(cw, 4), SASH_DEPTH, round(ch, 4)),
                        location=(0.0, 0.0, 0.0),
                    ),
                    _place(center, rot, local),
                    rot,
                )
            else:  # double door: two leaves hung on the outer jambs
                lw = (o["width"] - 2 * LINING - 3 * LEAF_GAP) / 2
                lh = o["head"] - o["sill"] - LINING - 2 * LEAF_GAP
                for hinge, sx in (("left", -1), ("right", 1)):
                    local = (o["at"] + sx * (lw / 2 + LEAF_GAP / 2), 0.0, o["sill"] + LEAF_GAP)
                    _add_repeat(
                        leaves,
                        (round(lw, 3), round(lh, 3), hinge),
                        lambda lw=lw, lh=lh, hinge=hinge: KitPart(
                            part=f"door_{fmt_mm(lw)}x{fmt_mm(lh)}_{hinge[0]}",
                            piece="door_leaf",
                            name=f"entrance door leaf {lw:.2f} x {lh:.2f} m ({hinge} hinge)",
                            params={
                                "width": round(lw, 4),
                                "height": round(lh, 4),
                                "thickness": DOOR_T,
                                "hinge": hinge,
                                "glazed": True,
                            },
                            roles=["door", "glass", "metal"],
                            size=(round(lw, 4), DOOR_T, round(lh, 4)),
                            location=(0.0, 0.0, 0.0),
                        ),
                        _place(center, rot, local),
                        rot,
                    )
        if use_pilasters and len(bay_pos) > 1:  # bay pilasters between the window bays
            bay = bay_pos[1] - bay_pos[0]
            d = PILASTER_BACK + PILASTER_PROUD
            y_loc = t / 2 - PILASTER_BACK + d / 2
            for k in range(1, len(bay_pos)):
                x = bay_pos[0] + bay * (k - 0.5)
                _add_repeat(
                    pil_store,
                    ("pilaster",),
                    lambda d=d: KitPart(
                        part="pilaster",
                        piece="pilaster",
                        name="rusticated bay pilaster",
                        params={"width": pil_w, "depth": d, "height": round(H - 0.10, 4)},
                        roles=["stone"],
                        size=(pil_w, d, round(H - 0.10, 4)),
                        location=(0.0, 0.0, 0.0),
                        tier_cap="mid",
                    ),
                    _place(center, rot, (round(x, 4), round(y_loc, 4), 0.0)),
                    rot,
                )
    parts.extend(sashes.values())
    parts.extend(leaves.values())
    parts.extend(pil_store.values())

    # Corner piers: square, standing PIER_PROUD proud of both faces.
    pier_params: dict[str, Any] = {
        "width": PIER_W,
        "depth": PIER_W,
        "height": round(H - 0.10, 4),
        "corner": True,
    }
    if p.get("pier_course_h") is not None:  # tall courses read as plain dressed corners
        ph = num(p, "pier_course_h", 0.45)
        if 0.25 <= ph <= 3.0:
            pier_params["course_h"] = round(ph, 4)
        else:
            _issue(issues, env_id, "KIT_PARAM", f"pier_course_h {ph} outside 0.25..3.0")
    pier = KitPart(
        part="corner_pier",
        piece="pilaster",
        name="rusticated corner pier",
        params=pier_params,
        roles=["stone"],
        size=(PIER_W, PIER_W, round(H - 0.10, 4)),
        location=(round(L / 2 - PIER_IN, 4), round(D / 2 - PIER_IN, 4), 0.0),
        tier_cap="mid",
    )
    for sx, sy in ((-1, 1), (-1, -1), (1, -1)):
        pier.extra.append(
            ((round(sx * (L / 2 - PIER_IN), 4), round(sy * (D / 2 - PIER_IN), 4), 0.0), 0.0)
        )
    parts.append(pier)

    # Roof.
    roof = dict(p.get("roof") or {})
    kind = str(roof.get("kind", "hip"))
    if kind not in ROOF_KINDS:
        _issue(issues, env_id, "KIT_PARAM", f"roof.kind {kind!r} not in {ROOF_KINDS}")
        kind = "hip"
    o = num(roof, "overhang", 0.6)
    pitch = num(roof, "pitch_deg", 28.0)
    if not 15.0 <= pitch <= 50.0:
        _issue(issues, env_id, "KIT_PARAM", f"roof.pitch_deg {pitch} outside 15..50")
    roof_style: dict[str, str] = {}
    for key, value in (("eaves", "rafters"), ("tiles", "barrel")):
        if roof.get(key) == value:
            roof_style[key] = value
        elif roof.get(key) is not None:
            _issue(issues, env_id, "KIT_PARAM", f"roof.{key} must be {value!r} or left out")
    ex, ey = round(L + 2 * o, 4), round(D + 2 * o, 4)
    roof_z = round(H - EAVES_DROP, 4)
    parts.append(
        KitPart(
            part="roof",
            piece="roof",
            name=f"{kind} roof, barrel tiles",
            params={
                "eaves_x": ex,
                "eaves_y": ey,
                "wall_x": L,
                "wall_y": D,
                "kind": kind,
                "pitch_deg": pitch,
                **roof_style,
            },
            # open eaves have no soffit and a boarded gable, so no render
            roles=["roof_tile", "trim", *([] if "eaves" in roof_style else ["render"])],
            size=(ex, ey, round(math.tan(math.radians(pitch)) * ey / 2, 4)),
            location=(0.0, 0.0, roof_z),
        )
    )

    # Gutters along the eaves (long sides; the hip ends too), downspouts near the corners.
    if p.get("gutters", True):
        down = bool(p.get("downspouts", True))
        xs = round(L / 2 - PIER_COVER - 0.12, 4)
        outlets = [-xs, xs] if down else []
        rim = gutter_rim(bool(outlets))
        gz = round(roof_z + FASCIA_H - 0.04 - rim, 4)
        gy = GUTTER_R + STRAP_OUT
        g = KitPart(
            part="gutter_long",
            piece="gutter",
            name="half-round eaves gutter",
            params={"length": ex, "outlets": outlets},
            roles=["metal"],
            size=(ex, 2 * gy, rim),
            location=(0.0, round(ey / 2 + gy, 4), gz),
            tier_cap="mid",
        )
        g.extra.append(((0.0, round(-ey / 2 - gy, 4), gz), 180.0))
        parts.append(g)
        if kind == "hip":
            ge = KitPart(
                part="gutter_end",
                piece="gutter",
                name="half-round eaves gutter (hip end)",
                params={"length": ey, "outlets": []},
                roles=["metal"],
                size=(ey, 2 * gy, gutter_rim(False)),
                location=(
                    round(ex / 2 + gy, 4),
                    0.0,
                    round(roof_z + FASCIA_H - 0.04 - gutter_rim(False), 4),
                ),
                rot_z=-90.0,
                tier_cap="mid",
            )
            ge.extra.append(((round(-ex / 2 - gy, 4), 0.0, ge.location[2]), 90.0))
            parts.append(ge)
        if down:
            y_pipe = D / 2 + PIPE_STANDOFF
            off = round(ey / 2 + gy - y_pipe, 4)
            hgt = round(gz + 0.03, 4)
            ds = KitPart(
                part="downspout",
                piece="downspout",
                name="cast-iron downspout",
                params={"height": hgt, "offset": off},
                roles=["metal", "stone"],
                size=(2 * PIPE_R, off + 2 * PIPE_R, hgt),
                location=(xs, round(y_pipe + off / 2, 4), 0.0),
                tier_cap="mid",
            )
            for sx, sy in ((-1, 1), (1, -1), (-1, -1)):
                ds.extra.append(
                    ((sx * xs, round(sy * (y_pipe + off / 2), 4), 0.0), 0.0 if sy > 0 else 180.0)
                )
            parts.append(ds)

    # Entrance: portico on the landing, stone steps down to the ground.
    if ent is not None:
        side = ent.get("side", "south")
        rot = SIDE_ROT[side]
        ns = side in ("north", "south")
        face = (D if ns else L) / 2  # exterior wall face from the centre
        at = -float(ent.get("at", 0.0))
        por = ent.get("portico", {})
        por = None if por is False else {"width": 3.2, "depth": 2.2, **(por or {})}
        landing = num(ent, "landing", (por["depth"] + 0.25) if por else 1.2)
        explicit_risers = "risers" in ent
        risers = int(ent.get("risers", max(1, round(floor_z / 0.15))))
        rise = floor_z / max(1, risers)
        min_rise = 0.07 if explicit_risers else STEP_RISE[0]
        if not min_rise - 1e-6 <= rise <= STEP_RISE[1] + 1e-6:
            _issue(
                issues,
                env_id,
                "KIT_STEP_RISE",
                f"entrance steps: riser {rise:.3f} m outside {min_rise}..{STEP_RISE[1]} m "
                f"({risers} risers for {floor_z:.2f} m)",
            )
        sw = round((por["width"] if por else ent["width"] + 0.8) + 0.4, 4)
        sdepth = round(landing + (risers - 1) * STEP_TREAD, 4)
        cen = (0.0, 0.0)
        steps_params: dict[str, Any] = {
            "width": sw,
            "rise": floor_z,
            "risers": risers,
            "landing": landing,
            "tread": STEP_TREAD,
        }
        if explicit_risers or masonry_relief:
            steps_params["sculpted"] = True
        cheeks = 0.48
        if ent.get("flight_width") is not None:
            fw = num(ent, "flight_width", 0.0)
            if 1.0 <= fw <= sw:
                steps_params["flight_w"] = round(fw, 4)
                cheeks = 0.0
            else:
                _issue(
                    issues, env_id, "KIT_PARAM", f"entrance.flight_width outside 1.0..{sw:.2f} m"
                )
        foot = (
            BED_SINK if ent.get("footing") and "flight_w" in steps_params else 0.0
        )  # founded below the paving, no gap
        if foot:
            steps_params["footing"] = foot
        parts.append(
            KitPart(
                part="steps",
                piece="steps",
                name="stone entrance steps",
                params=steps_params,
                roles=["stone"],
                size=(round(sw + cheeks, 4), sdepth, round(floor_z + foot, 4)),
                location=_place(cen, rot, (at, face + sdepth / 2, -foot)),
                rot_z=rot,
                tier_cap="mid",
            )
        )
        planters = ent.get("planters")
        if planters:
            _entrance_planters(
                parts,
                issues,
                env_id,
                planters,
                cen,
                rot,
                at,
                face,
                sw + cheeks,
                landing,
                seed=hash_seed(env_id),
            )
        if por:
            pw, pd = float(por["width"]), float(por["depth"])
            pier_style = por.get("pier_style")
            if pier_style is not None and pier_style not in ("tuscan", "square"):
                _issue(issues, env_id, "KIT_PARAM", "portico.pier_style must be tuscan or square")
                pier_style = None
            slab_h = por.get("slab_h")
            if slab_h is not None and not 0.20 <= float(slab_h) <= 0.90:
                _issue(issues, env_id, "KIT_PARAM", "portico.slab_h outside 0.20..0.90")
                slab_h = None
            pier_width = por.get("pier_width")
            if pier_width is not None and not 0.30 <= float(pier_width) <= 1.20:
                _issue(issues, env_id, "KIT_PARAM", "portico.pier_width outside 0.30..1.20")
                pier_width = None
            is_square = pier_style == "square"
            ch = round(ent["head"] + (0.20 if is_square else 0.40), 4)
            pparams: dict[str, Any] = {"width": pw, "depth": pd, "height": ch}
            if "ceiling" in por:
                if por["ceiling"] not in ("render", "stone"):
                    _issue(issues, env_id, "KIT_PARAM", "portico.ceiling must be render or stone")
                elif por["ceiling"] == "stone":
                    pparams["ceiling"] = "stone"
            if pier_style is not None:
                pparams["pier_style"] = pier_style
            if pier_width is not None:
                pparams["pier_width"] = round(float(pier_width), 4)
            if slab_h is not None:
                pparams["slab_h"] = round(float(slab_h), 4)
            tiled = por.get("roof") == "tile"
            if por.get("roof") not in (None, "flat", "tile"):
                _issue(issues, env_id, "KIT_PARAM", "portico.roof must be flat or tile")
            if tiled and is_square:
                _issue(issues, env_id, "KIT_PARAM", "portico.roof tile needs the round columns")
                tiled = False
            if tiled:
                pparams["roof"] = "tile"
                for key, (lo, hi) in (
                    ("column_d", COLUMN_RANGE),
                    ("overhang", (0.2, 1.0)),
                    ("pitch_deg", PITCH_RANGE),
                ):
                    if por.get(key) is None:
                        continue
                    if not lo <= float(por[key]) <= hi:
                        _issue(issues, env_id, "KIT_PARAM", f"portico.{key} outside {lo}..{hi}")
                    else:
                        pparams[key] = round(float(por[key]), 4)
            top_extra = float(slab_h) if slab_h is not None else (0.52 if is_square else 0.64)
            if ch + floor_z > floor_z + floor_h - 0.2:
                _issue(issues, env_id, "KIT_PARAM", "portico taller than the ground floor")
            psize = porch_size(pparams) if tiled else (pw, pd, round(ch + top_extra, 4))
            pname = "square-pier entrance portico" if is_square else "Tuscan entrance portico"
            parts.append(
                KitPart(
                    part="portico",
                    piece="portico",
                    name="tiled entrance porch" if tiled else pname,
                    params=pparams,
                    roles=["stone", "roof_tile", "trim"] if tiled else ["stone", "render"],
                    size=psize,
                    location=_place(cen, rot, (at, face + psize[1] / 2, floor_z)),
                    rot_z=rot,
                )
            )

    for part in parts:
        if len(f"{env_id}_{part.part}") > ASSET_ID_MAX:
            _issue(
                issues,
                env_id,
                "KIT_ID_LENGTH",
                f"asset id {env_id}_{part.part} is longer than {ASSET_ID_MAX} characters",
            )
    return KitPlan(environment=env_id, kit="facade", parts=parts, issues=issues)


PLANTER_DEFAULT = {"length": 2.2, "depth": 1.0, "height": 0.75, "gap": 0.3, "shrub": 1.1}


def hash_seed(text: str) -> int:
    """Small stable seed from an id (no Python hash randomisation)."""
    return sum((i + 1) * ord(c) for i, c in enumerate(text)) % 997


def _entrance_planters(
    parts: list[KitPart],
    issues: list[KitIssue],
    env_id: str,
    spec: Any,
    cen: tuple[float, float],
    rot: float,
    at: float,
    face: float,
    steps_w: float,
    landing: float,
    *,
    seed: int,
) -> None:
    """``entrance.planters``: a raised granite planter against the wall on each side of the
    entrance steps (町屋前花池), each with ``shrubs`` shrubs, so the shop front is not a bare
    pavement. ``flush`` fills the bed from the wall out to the landing edge, so its street face
    lines up with the porch front; ``ashlar`` builds it from coursed blocks; ``project``
    ``{"left" | "right": m}`` (seen from outside) pushes that bed further into the street."""
    pl = {**PLANTER_DEFAULT, **(spec if isinstance(spec, Mapping) else {})}
    try:
        plen, pdep, ph = float(pl["length"]), float(pl["depth"]), float(pl["height"])
        gap, shrub = float(pl["gap"]), float(pl.get("shrub") or 0.0)
        shrubs = int(pl.get("shrubs", 1))
    except (TypeError, ValueError):
        _issue(issues, env_id, "KIT_PARAM", "entrance.planters values must be numbers")
        return
    off = max(PIER_PROUD, PILASTER_PROUD) + 0.05  # clear of the piers / pilasters
    if pl.get("flush"):
        pdep = round(landing - off, 4)
    pdep_max = 4.0 if pl.get("flush") else 2.0
    if not (0.6 <= plen <= 6.0 and 0.6 <= pdep <= pdep_max and 0.15 <= ph <= 1.5 and gap >= 0.0):
        _issue(
            issues,
            env_id,
            "KIT_PARAM",
            "entrance.planters: length 0.6..6, depth 0.6..2, height 0.15..1.5 m, gap >= 0",
        )
        return
    project = pl.get("project") or {}
    if not isinstance(project, Mapping) or not set(project) <= {"left", "right"}:
        _issue(issues, env_id, "KIT_PARAM", "entrance.planters.project takes left / right")
        return
    extra = [float(project.get(k, 0.0)) for k in ("right", "left")]  # local -X is seen right
    if not all(0.0 <= e <= 1.5 for e in extra):
        _issue(issues, env_id, "KIT_PARAM", "entrance.planters.project outside 0..1.5 m")
        return
    xs = [at - (steps_w / 2 + gap + plen / 2), at + (steps_w / 2 + gap + plen / 2)]
    deps = [round(pdep + e, 4) for e in extra]
    beds: dict[float, KitPart] = {}
    for x, dep in zip(xs, deps, strict=True):
        place = _place(cen, rot, (x, face + off + dep / 2, -BED_SINK))
        if dep in beds:
            beds[dep].extra.append((place, rot))
            continue
        beds[dep] = KitPart(
            part=f"planter_{round(plen * 100)}x{round(dep * 100)}",
            piece="flowerbed",
            name="granite shop-front planter",
            params={
                "width": plen,
                "depth": dep,
                "height": round(ph, 4),
                "seed": seed,
                **({"ashlar": True} if pl.get("ashlar") else {}),
            },
            roles=["kerb", "soil"],
            size=(plen, dep, round(ph + 0.15, 4)),
            location=place,
            rot_z=rot,
            collection="03_Props",
            tier_cap="mid",
        )
    parts.extend(beds.values())
    if shrub > 0.0:
        if not 0.4 <= shrub <= 2.5:
            _issue(issues, env_id, "KIT_PARAM", "entrance.planters.shrub outside 0.4..2.5 m")
            return
        if not 1 <= shrubs <= 8:
            _issue(issues, env_id, "KIT_PARAM", "entrance.planters.shrubs must be 1..8")
            return
        prm = {"size": round(shrub, 4), "seed": seed + 5}
        top = ph - BED_SINK - 0.06
        # a deep bed keeps its hedge along the street face
        ys = [face + off + (dep / 2 if dep <= 2.0 else dep - 0.5 - 0.4 * shrub) for dep in deps]
        roots = [
            _place(cen, rot, (x + plen * ((k + 0.5) / shrubs - 0.5), y, 0.0))
            for x, y in zip(xs, ys, strict=True)
            for k in range(shrubs)
        ]
        spots = [
            grown_placement("shrub", prm, loc[0], loc[1], top, rot + 37.0 * k, 1.0, 0.04)
            for k, loc in enumerate(roots)
        ]
        sh = KitPart(
            part="planter_shrub",
            piece="shrub",
            name="planter shrub",
            params=prm,
            roles=["leaf", "bark"],
            size=grown_size("shrub", prm),
            location=spots[0],
            rot_z=rot,
            collection="04_Foliage",
            tier_cap="mid",
        )
        sh.extra = [(s, rot + 37.0 * k) for k, s in enumerate(spots) if k]
        parts.append(sh)


def facade_footprints(env: Mapping[str, Any]) -> list[list[tuple[float, float]]]:
    """Environment-frame ground rectangles (corner lists): the building incl. its piers, and the
    entrance steps. Used by KIT_ENV_OVERLAP."""
    p = env.get("params") or {}
    L, D = num(p, "length", 20.0), num(p, "depth", 10.0)
    g = PIER_PROUD
    rects = [
        [
            (-L / 2 - g, -D / 2 - g),
            (L / 2 + g, -D / 2 - g),
            (L / 2 + g, D / 2 + g),
            (-L / 2 - g, D / 2 + g),
        ]
    ]
    for part in plan_facade(env).parts:
        if part.piece in ("steps", "flowerbed"):
            w, d = part.size[0] / 2, part.size[1] / 2
            boxes = [(-w, -d, w, d)]
            flight = part.params.get("flight_w")
            if flight:  # full-width landing, then the narrower flight: paving runs up beside it
                edge = -d + float(part.params["landing"])
                boxes = [(-w, -d, w, edge), (-flight / 2, edge, flight / 2, d)]
            for x0, y0, x1, y1 in boxes:
                corners = [(x0, y0, 0.0), (x1, y0, 0.0), (x1, y1, 0.0), (x0, y1, 0.0)]
                for loc, deg in [(part.location, part.rot_z), *part.extra]:
                    rects.append(
                        [(loc[0] + c[0], loc[1] + c[1]) for c in (rot_z(q, deg) for q in corners)]
                    )
    return rects


__all__ = ["DEFAULT_WINDOW", "facade_footprints", "plan_facade"]
