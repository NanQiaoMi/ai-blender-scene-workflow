"""``hillside`` kit planner: a temple / shrine approach climbing out of a street — a granite stair
flight with cheek walls, a battered retaining wall holding a raised terrace, a stone paifang on
the terrace, a flagged walk and stone lanterns; optionally low granite planter walls flanking the
stair foot (``foot_planters``).

Pure Python. The environment frame has its origin at the foot of the stair (first nosing, on the
ground, stair centre line) and the stair climbs toward **+Y**. The retaining wall's battered face
runs along X so that its top edge meets the last tread; the stair opening in the wall is exactly
the stair's overall width. The terrace behind the wall is not geometry of this kit: it is a
``raise`` the terrain kit applies to its heightfield (see :func:`hillside_raise`), so grass,
embankments round the wall ends and the hill forest all stay one surface. See
``docs/ENV_KITS.md``.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from blender_lib.kits.approach import (
    FORECOURT_T,
    NOSING,
    WALL_COPING_H,
    buttress_spans,
    lantern_size,
    paifang_size,
    retaining_extent,
    retaining_size,
    stair_body_width,
    stair_layout,
    stair_size,
)
from blender_lib.kits.enclosure import _issue
from blender_lib.kits.facade import STEP_RISE
from blender_lib.kits.grounds import BED_SINK, PATH_KERB_W, PATH_SINK, _hash
from blender_lib.kits.model import ASSET_ID_MAX, KitIssue, KitPart, KitPlan, num
from blender_lib.kits.nature import grown_placement, grown_size

Rect = tuple[float, float, float, float]  # x0, y0, x1, y1 (environment frame)

DEFAULT_STAIRS = {
    "width": 3.2,
    "steps": 18,
    "rise": 0.16,
    "run": 0.36,
    "landing_every": 9,
    "landing_depth": 1.4,
    "cheek": 0.45,
    "cheek_h": 0.55,
}
DEFAULT_WALLS = {"left": 10.0, "right": 10.0, "thickness": 0.9, "batter": 0.08, "pier_spacing": 4.0}
# Opt-in: walls.buttress (two broad raking buttresses either side of the stair) and stairs.drum
# (large drum stones facing down the street), both off unless given; ``stairs.cheek_posts``.
DEFAULT_BUTTRESS = {"inset": 1.8, "width": 1.3, "flare": 0.5, "proud": 1.1}
DEFAULT_DRUM = {"radius": 0.47, "plinth_w": 0.98, "plinth_h": 0.6}
DEFAULT_TERRACE = {"depth": 14.0, "band": 7.0}
DEFAULT_PAIFANG = {"at": 4.5, "bays": 3, "span": 3.6, "side_span": 2.5, "height": 6.2}
DEFAULT_WALK = {"width": 2.4}
DEFAULT_LANTERNS = {"at": [2.0], "offset": 2.3, "height": 1.9}
# Low planter walls either side of the stair foot (山脚花池矮墙), off unless given: ``gap`` from
# the cheek's outer face, ``set`` back from the first nosing, ``shrubs`` per bed, ``ashlar`` =
# big coursed blocks under a coping slab (the stair cheeks' masonry) instead of the swept wall.
DEFAULT_FOOT_PLANTERS = {
    "length": 3.6,
    "depth": 1.6,
    "height": 0.95,
    "gap": 0.3,
    "set": 0.3,
    "shrub": 1.4,
    "shrubs": 2,
    "ashlar": True,
}
# Opt-in ``forecourt``: stone flags instead of turf round the stair foot, ``front`` m out from the
# first nosing, ``side`` m either side of the centre line and back to the wall.
DEFAULT_FORECOURT = {"front": 0.6, "side": 6.0}
FORECOURT_UP = 0.02  # flags stand this far above the ground
# Opt-in ``walls.greenery``: low tufts along the wall top (every ``spacing`` m) and ``face``
# clumps rooted in the joints of the wall face.
DEFAULT_GREENERY = {"size": 0.5, "spacing": 0.6, "face": 8}
GREENERY_RANGE = {"size": (0.4, 1.2), "spacing": (0.3, 5.0), "face": (0, 40)}
WALL_MIN_T = 0.25  # stone left at the wall top behind a battered face
TERRACE_SINK = 0.02  # terrace furniture beds this far into the turf


def _merge(p: Mapping[str, Any], key: str, default: Mapping[str, Any]) -> dict[str, Any] | None:
    v = p.get(key, {})
    if v is False:
        return None
    return {**default, **(v or {})}


def hillside_layout(env: Mapping[str, Any]) -> dict[str, Any]:
    """All placements (environment frame) the planner, the footprints and the terrace use."""
    p = env.get("params") or {}
    st = _merge(p, "stairs", DEFAULT_STAIRS) or dict(DEFAULT_STAIRS)
    walls = _merge(p, "walls", DEFAULT_WALLS)
    terrace = _merge(p, "terrace", DEFAULT_TERRACE) or dict(DEFAULT_TERRACE)
    pf = _merge(p, "paifang", DEFAULT_PAIFANG)
    walk = _merge(p, "walk", DEFAULT_WALK)
    lan = _merge(p, "lanterns", DEFAULT_LANTERNS)
    if st.get("drum"):
        d = st["drum"]
        st["drum"] = {**DEFAULT_DRUM, **(d if isinstance(d, Mapping) else {})}
    lay = stair_layout(st)
    Ls, H = lay["length"], lay["height"]
    sw, sl, _sh = stair_size(st)
    body = stair_body_width(st)
    out: dict[str, Any] = {
        "p": p,
        "stairs": st,
        "Ls": Ls,
        "H": H,
        "stair_rect": (-sw / 2, -NOSING, sw / 2, Ls),
        "stair_center": (0.0, round((Ls - NOSING) / 2, 4)),
        "stair_w": sw,
        "stair_body_rect": (-body / 2, -NOSING, body / 2, Ls),
        "walls": walls,
        "terrace": terrace,
        "paifang": pf,
        "walk": walk,
        "lanterns": lan,
        "seed": int(p.get("seed", 3)),
    }
    batter = num(walls or {}, "batter", 0.08)
    t = num(walls or {}, "thickness", 0.9)
    face0 = Ls - batter * H  # wall face at its foot: the top edge then meets the last tread
    top_face = Ls  # face line at the wall top
    out["face0"] = round(face0, 4)
    back = round(face0 + t, 4) if walls else Ls
    out["wall_back"] = back
    x_lo, x_hi = -sw / 2, sw / 2
    if walls:
        x_lo -= num(walls, "left", 10.0)
        x_hi += num(walls, "right", 10.0)
        wp = {
            "length": round(x_hi - x_lo, 4),
            "height": H,
            "thickness": t,
            "batter": batter,
            "pier_spacing": num(walls, "pier_spacing", 4.0),
            "opening": {"at": round(-(x_lo + x_hi) / 2, 4), "width": round(body, 4)},
            "seed": out["seed"] + 5,
        }
        if walls.get("buttress"):
            b = walls["buttress"]
            wp["buttress"] = {**DEFAULT_BUTTRESS, **(b if isinstance(b, Mapping) else {})}
        if walls.get("parapet_m"):
            wp["parapet_m"] = float(walls["parapet_m"])
        ext = retaining_extent(wp)
        out["wall_params"] = wp
        out["wall_center"] = (round((x_lo + x_hi) / 2, 4), round(face0 - ext["shift"], 4))
        out["wall_rect"] = (x_lo, face0 + ext["front"], x_hi, face0 + ext["back"])
    out["x_range"] = (round(x_lo, 4), round(x_hi, 4))
    # terrace: flat at H from just behind the wall top to `depth` behind the wall
    depth = num(terrace, "depth", 14.0)
    band = num(terrace, "band", 7.0)
    ty0 = round(top_face + 0.10, 4)
    ty1 = round(back + depth, 4)
    if walls:  # the embankment eases down inside the wall's length, so no earth spills past it
        inner = (
            round(x_lo + min(band, (x_hi - x_lo) / 4), 4),
            round(x_hi - min(band, (x_hi - x_lo) / 4), 4),
        )
    else:
        inner = (round(x_lo, 4), round(x_hi, 4))
    out["terrace_rect"] = (inner[0], ty0, inner[1], ty1)
    out["band"] = band
    # walk, paifang, lanterns on the terrace (z = H)
    if walk:
        wl = num(walk, "length", max(2.0, depth - 1.0))
        ww = num(walk, "width", 2.4)
        y0 = back - 0.02
        out["walk_params"] = {"length": round(wl, 4), "width": round(ww, 4), "seed": out["seed"]}
        out["walk_center"] = (0.0, round(y0 + wl / 2, 4))
        out["walk_rect"] = (-ww / 2 - PATH_KERB_W, y0, ww / 2 + PATH_KERB_W, y0 + wl)
    if pf:
        pp = {k: pf[k] for k in ("bays", "span", "side_span", "height", "style") if k in pf}
        pp["seed"] = out["seed"] + 9
        pw, pd, _ = paifang_size(pp)
        y = back + num(pf, "at", 4.5)
        out["paifang_params"] = pp
        out["paifang_center"] = (0.0, round(y, 4))
        out["paifang_rect"] = (-pw / 2, y - pd / 2, pw / 2, y + pd / 2)
        out["paifang_post_rect"] = (-pw / 2 + 0.6, y - 0.75, pw / 2 - 0.6, y + 0.75)
    lanterns = []
    if lan:
        lp = {"height": num(lan, "height", 1.9)}
        lw, ld, _ = lantern_size(lp)
        off = num(lan, "offset", 2.3)
        for a in lan.get("at") or []:
            y = back + float(a)
            for sx in (-1, 1):
                lanterns.append((round(sx * off, 4), round(y, 4)))
        out["lantern_params"] = lp
        out["lantern_rects"] = [
            (x - lw / 2, y - ld / 2, x + lw / 2, y + ld / 2) for x, y in lanterns
        ]
    out["lanterns_at"] = lanterns
    fp = p.get("foot_planters")
    if fp:
        fp = {**DEFAULT_FOOT_PLANTERS, **(fp if isinstance(fp, Mapping) else {})}
        out["foot_planters"] = fp
        try:
            plen, pdep = float(fp["length"]), float(fp["depth"])
            x_in = sw / 2 + float(fp["gap"])
            y0 = float(fp["set"])
        except (TypeError, ValueError):
            return out
        out["foot_planter_rects"] = [
            (x_in, y0, x_in + plen, y0 + pdep),
            (-x_in - plen, y0, -x_in, y0 + pdep),
        ]
    return out


def _forecourt_part(lay: Mapping[str, Any]) -> KitPart:
    """Flags before the first step and in the two bays between the cheeks and the planters."""
    fc = {**DEFAULT_FORECOURT, **(c if isinstance(c := lay["p"]["forecourt"], Mapping) else {})}
    front, side = -float(fc["front"]), float(fc["side"])
    back = lay["face0"] - 0.05 if lay["walls"] else lay["Ls"]
    if lay["walls"] and lay["walls"].get("buttress"):
        back -= lay["wall_params"]["buttress"]["proud"]
    cheek = lay["stair_body_rect"][2]
    rects = [(-side, front, side, -NOSING)]
    rects += [(-side, -NOSING, -cheek, back), (cheek, -NOSING, side, back)]
    yc = (front + back) / 2
    local = [[round(v, 4) for v in (a, b - yc, c, d - yc)] for a, b, c, d in rects]
    size = (round(2 * side, 4), round(back - front, 4))
    return KitPart(
        part="forecourt",
        piece="forecourt",
        name="stone flags at the stair foot",
        params={"width": size[0], "depth": size[1], "rects": local, "seed": lay["seed"] + 3},
        roles=["paving"],
        size=(*size, FORECOURT_T),
        location=(0.0, round(yc, 4), round(FORECOURT_UP - FORECOURT_T, 4)),
        collection="03_Props",
    )


def _poly(r: Rect) -> list[tuple[float, float]]:
    return [(r[0], r[1]), (r[2], r[1]), (r[2], r[3]), (r[0], r[3])]


def hillside_footprints(env: Mapping[str, Any]) -> list[list[tuple[float, float]]]:
    """Solid ground footprints (KIT_ENV_OVERLAP): stair, wall, paifang posts, lanterns."""
    lay = hillside_layout(env)
    rects = [lay["stair_rect"]]
    if "wall_rect" in lay:
        rects.append(lay["wall_rect"])
    if "paifang_post_rect" in lay:
        rects.append(lay["paifang_post_rect"])
    rects += lay.get("lantern_rects", [])
    rects += lay.get("foot_planter_rects", [])
    return [_poly(r) for r in rects]


def hillside_cover(env: Mapping[str, Any]) -> list[list[tuple[float, float]]]:
    """Ground the terrain is carved under: the stair only (the wall holds the terrace earth). Not
    beside the cheeks, where only the wider drum plinths stand."""
    return [_poly(hillside_layout(env)["stair_body_rect"])]


def hillside_raise(env: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The terrace (environment frame): flat at the stair top behind the wall, front edge held by
    the wall across its length; ``clear`` = rects the forest keeps off (wall, walk, paifang,
    lanterns, plus a margin)."""
    lay = hillside_layout(env)
    clear = [lay["terrace_rect"]]
    for k in ("wall_rect", "walk_rect", "paifang_rect"):
        if k in lay:
            r = lay[k]
            clear.append((r[0] - 1.0, r[1] - 1.0, r[2] + 1.0, r[3] + 1.0))
    return [
        {
            "rect": list(lay["terrace_rect"]),
            "z": lay["H"],
            "band": lay["band"],
            "front": "south",
            "hard": list(lay["x_range"]),
            "clear": [list(c) for c in clear],
        }
    ]


def _stair_wall_problems(env: Mapping[str, Any]) -> list[str]:
    """Range checks of the opt-in ``stairs.drum`` / ``cheek_posts`` and ``walls.buttress``."""
    p = env.get("params") or {}
    st, walls = p.get("stairs") or {}, p.get("walls") or {}
    out: list[str] = []

    def check(name: str, raw: Any, default: Mapping[str, float], limits: Mapping) -> None:
        vals = {**default, **(raw if isinstance(raw, Mapping) else {})}
        for k, (lo, hi) in limits.items():
            try:
                ok = lo <= float(vals[k]) <= hi
            except (TypeError, ValueError):
                ok = False
            if not ok:
                out.append(f"{name}.{k} must be {lo:g}..{hi:g}")

    if isinstance(st, Mapping):
        if (st.get("drum") or st.get("cheek_posts")) and not p.get("masonry_v2"):
            out.append("stairs.drum / cheek_posts need masonry_v2")
        if st.get("drum"):
            lim = {"radius": (0.25, 0.7), "plinth_w": (0.4, 1.6), "plinth_h": (0.2, 1.0)}
            check("stairs.drum", st["drum"], DEFAULT_DRUM, lim)
        if st.get("cheek_posts"):
            check("stairs", st, {}, {"cheek_posts": (1, 4)})
    if st.get("cross_drains") and (
        st["cross_drains"] is not True
        or p.get("stonework") != "rustic"
        or num(st, "cheek", 0.45) < 0.38
        or int(st.get("steps", 18)) < 20
        or int(st.get("landing_every", 9)) != 0
    ):
        out.append(
            "stairs.cross_drains needs a single rustic flight of 20+ steps and cheeks >= 0.38 m"
        )
    if "parapet_m" in walls:
        check("walls", walls, {}, {"parapet_m": (0.6, 1.6)})
        if (
            p.get("stonework") != "rustic"
            or min(num(walls, "left", 10), num(walls, "right", 10)) < 3
        ):
            out.append("walls.parapet_m needs rustic walls extending >= 3 m each side")
    if p.get("forecourt"):
        lim = {
            "front": (0.2, 6.0),
            "side": (stair_body_width({**DEFAULT_STAIRS, **st}) / 2 + 0.3, 20),
        }
        check("forecourt", p["forecourt"], DEFAULT_FORECOURT, lim)
    if p.get("stonework") not in (None, "ashlar", "rustic"):
        out.append("stonework must be ashlar or rustic")
    pf = p.get("paifang")
    if isinstance(pf, Mapping) and pf.get("style") not in (None, "plain", "carved"):
        out.append("paifang.style must be plain or carved")
    if isinstance(walls, Mapping) and walls.get("greenery"):
        check("walls.greenery", walls["greenery"], DEFAULT_GREENERY, GREENERY_RANGE)
    if isinstance(walls, Mapping) and walls.get("buttress"):
        lim = {"inset": (0.0, 6.0), "width": (0.6, 3.0), "flare": (0.0, 1.5), "proud": (0.4, 2.5)}
        check("walls.buttress", walls["buttress"], DEFAULT_BUTTRESS, lim)
    return out


def plan_hillside(env: Mapping[str, Any]) -> KitPlan:
    env_id = str(env.get("id", ""))
    issues: list[KitIssue] = []
    for msg in _stair_wall_problems(env):
        _issue(issues, env_id, "KIT_PARAM", msg)
    if issues:
        return KitPlan(env_id, "hillside", [], issues)
    lay = hillside_layout(env)
    st, walls, H = lay["stairs"], lay["walls"], lay["H"]
    rise = num(st, "rise", 0.16)
    if not STEP_RISE[0] - 1e-6 <= rise <= STEP_RISE[1] + 1e-6:
        _issue(
            issues,
            env_id,
            "KIT_STEP_RISE",
            f"stairs.rise {rise:.3f} m outside {STEP_RISE[0]}..{STEP_RISE[1]} m",
        )
    run = num(st, "run", 0.36)
    if not 0.26 <= run <= 0.60:
        _issue(issues, env_id, "KIT_PARAM", f"stairs.run {run} outside 0.26..0.60 m")
    if not 2 <= int(st.get("steps", 18)) <= 60:
        _issue(issues, env_id, "KIT_PARAM", "stairs.steps must be 2..60")
    if not 1.0 <= num(st, "width", 3.2) <= 12.0:
        _issue(issues, env_id, "KIT_PARAM", "stairs.width must be 1..12 m")
    if walls:
        for a, c, _ in buttress_spans(lay["wall_params"]):
            if max(abs(a), abs(c)) > lay["wall_params"]["length"] / 2:
                msg = "walls.buttress runs past the end of the wall"
                _issue(issues, env_id, "KIT_PARAM", msg)
                break
        t, batter = num(walls, "thickness", 0.9), num(walls, "batter", 0.08)
        if t < batter * H + WALL_MIN_T:
            _issue(
                issues,
                env_id,
                "KIT_PARAM",
                f"walls.thickness {t} m too thin for a {H:.2f} m wall with batter {batter}: "
                f"needs >= {batter * H + WALL_MIN_T:.2f} m",
            )
        if not 0.0 <= batter <= 0.25:
            _issue(issues, env_id, "KIT_PARAM", "walls.batter must be 0..0.25")
    if float(env.get("rotation_deg_z", 0.0)) % 90.0:
        _issue(
            issues,
            env_id,
            "KIT_PARAM",
            "hillside rotation_deg_z must be a multiple of 90 (the terrace is an axis-aligned "
            "terrain raise)",
        )
    fp = lay.get("foot_planters")
    if fp:
        try:
            plen, pdep, ph = float(fp["length"]), float(fp["depth"]), float(fp["height"])
            gap, sset = float(fp["gap"]), float(fp["set"])
            shrub, shrubs = float(fp.get("shrub") or 0.0), int(fp.get("shrubs", 2))
        except (TypeError, ValueError):
            _issue(issues, env_id, "KIT_PARAM", "foot_planters values must be numbers")
        else:
            face0 = lay["face0"]
            if walls and walls.get("buttress"):
                face0 -= lay["wall_params"]["buttress"]["proud"] - 0.1
            if not (
                0.6 <= plen <= 12.0
                and 0.6 <= pdep <= 12.0
                and 0.15 <= ph <= 1.5
                and 0.0 <= gap <= 4.0
                and sset >= -NOSING
                and sset + pdep <= face0 - 0.3
                and (shrub == 0.0 or 0.4 <= shrub <= 2.5)
                and 0 <= shrubs <= 8
            ):
                _issue(
                    issues,
                    env_id,
                    "KIT_PARAM",
                    "foot_planters: length 0.6..12, depth 0.6..12, height 0.15..1.5, gap 0..4 m, "
                    f"set >= {-NOSING} with set + depth <= {face0 - 0.3:.2f} m (clear of the "
                    "wall), shrub 0 or 0.4..2.5 m, shrubs 0..8",
                )
    if any(i.code == "KIT_PARAM" for i in issues):
        return KitPlan(env_id, "hillside", [], issues)

    masonry_v2 = bool(lay["p"].get("masonry_v2", False))
    stair_params = {k: st[k] for k in DEFAULT_STAIRS if k in st}
    stair_params["seed"] = lay["seed"]
    if masonry_v2:
        stair_params["masonry_v2"] = True
    style = {"stonework": "rustic"} if lay["p"].get("stonework") == "rustic" else {}
    stair_params |= style
    stair_params |= {k: st[k] for k in ("cheek_posts", "drum", "cross_drains") if st.get(k)}
    parts = [
        KitPart(
            part="stairs",
            piece="stair_flight",
            name="granite stair flight with cheek walls",
            params=stair_params,
            roles=["step", "stone"],
            size=stair_size(stair_params),
            location=(*lay["stair_center"], 0.0),
            collection="01_Architecture",
        )
    ]
    if walls:
        wp = dict(lay["wall_params"])
        if masonry_v2:
            wp["masonry_v2"] = True
        wp |= style
        parts.append(
            KitPart(
                part="wall",
                piece="retaining_wall",
                name="battered granite retaining wall",
                params=wp,
                roles=["stone", "coping", "core"],
                size=retaining_size(wp),
                location=(*lay["wall_center"], 0.0),
                collection="01_Architecture",
            )
        )
        if walls.get("greenery"):
            parts.append(_wall_greenery(lay))
    top = round(H - TERRACE_SINK, 4)
    if "walk_params" in lay:
        wp = lay["walk_params"]
        parts.append(
            KitPart(
                part="walk",
                piece="sando_walk",
                name="flagged walk to the gate",
                params=wp,
                roles=["paving", "kerb"],
                size=(round(wp["width"] + 2 * PATH_KERB_W, 4), wp["length"], 0.15),
                location=(*lay["walk_center"], round(H - PATH_SINK, 4)),
                collection="03_Props",
            )
        )
    if "paifang_params" in lay:
        pp = lay["paifang_params"]
        parts.append(
            KitPart(
                part="paifang",
                piece="paifang",
                name="three-bay stone paifang" if pp.get("bays", 3) == 3 else "stone paifang",
                params=pp,
                roles=["stone", "roof_tile", "plaque"],
                size=paifang_size(pp),
                location=(*lay["paifang_center"], top),
                collection="01_Architecture",
            )
        )
    if lay["lanterns_at"]:
        lp = lay["lantern_params"]
        first = lay["lanterns_at"][0]
        part = KitPart(
            part="lantern",
            piece="stone_lantern",
            name="hexagonal stone lantern",
            params=lp,
            roles=["stone"],
            size=lantern_size(lp),
            location=(*first, top),
            collection="03_Props",
        )
        part.extra = [((x, y, top), 0.0) for x, y in lay["lanterns_at"][1:]]
        parts.append(part)
    if lay.get("foot_planter_rects"):
        parts += _foot_planter_parts(lay)
    if lay["p"].get("forecourt"):
        parts.append(_forecourt_part(lay))
    for part in parts:
        if len(f"{env_id}_{part.part}") > ASSET_ID_MAX:
            _issue(
                issues,
                env_id,
                "KIT_ID_LENGTH",
                f"asset id {env_id}_{part.part} is longer than {ASSET_ID_MAX} characters",
            )
    return KitPlan(environment=env_id, kit="hillside", parts=parts, issues=issues)


def _wall_greenery(lay: Mapping[str, Any]) -> KitPart:
    """Tufts along the wall top, clear of the stair, and a few clumps growing from its face."""
    raw = lay["walls"]["greenery"]
    g = {**DEFAULT_GREENERY, **(raw if isinstance(raw, Mapping) else {})}
    wp, H, seed = lay["wall_params"], lay["H"], lay["seed"]
    x0, x1 = lay["x_range"]
    clear = lay["stair_w"] / 2 + 0.15
    prm = {"size": round(float(g["size"]), 4), "seed": seed + 31}
    spots = []
    n = max(1, round((x1 - x0) / float(g["spacing"])))
    y_top = lay["Ls"] + 0.10
    for k in range(n):
        x = x0 + (x1 - x0) * (k + 0.2 + 0.6 * _hash(seed, k, 2.0)) / n
        if abs(x) > clear and min(x - x0, x1 - x) > 0.4:
            scale = round(0.6 + 0.6 * _hash(seed, k, 5.0), 3)
            spots.append((x, y_top + 0.12 * _hash(seed, k, 9.0), H + WALL_COPING_H, scale))
    for k in range(int(g["face"])):
        side = 1 if k % 2 else -1
        x = side * (clear + (x1 - clear - 0.6) * _hash(seed, k, 11.0))
        z = H * (0.35 + 0.55 * _hash(seed, k, 13.0))
        scale = round(0.5 + 0.5 * _hash(seed, k, 17.0), 3)
        spots.append((x, lay["face0"] + wp["batter"] * z, z, scale))
    placed = []
    for k, (x, y, z, scale) in enumerate(spots):
        scale = scale if k else 1.0  # the asset's own placement carries no scale
        yaw = round(73.0 * k % 360, 1)
        placed.append((grown_placement("shrub", prm, x, y, z, yaw, scale, 0.05), yaw, scale))
    part = KitPart(
        part="wall_tuft",
        piece="shrub",
        name="grass and shrub tufts on the retaining wall",
        params=prm,
        roles=["leaf", "bark"],
        size=grown_size("shrub", prm),
        location=placed[0][0],
        rot_z=placed[0][1],
        collection="04_Foliage",
        tier_cap="small",
    )
    part.extra = placed[1:]
    return part


def _foot_planter_parts(lay: Mapping[str, Any]) -> list[KitPart]:
    """Two granite flowerbeds (the yard / shop-front ``flowerbed`` piece) either side of the stair
    foot (``length`` across the street, ``depth`` along it), each planted with ``shrubs`` shrubs
    along its longer side."""
    fp = lay["foot_planters"]
    plen, pdep, ph = float(fp["length"]), float(fp["depth"]), float(fp["height"])
    seed = lay["seed"] + 21
    centres = [((r[0] + r[2]) / 2, (r[1] + r[3]) / 2) for r in lay["foot_planter_rects"]]
    bed = KitPart(
        part="foot_planter",
        piece="flowerbed",
        name="granite planter wall at the stair foot",
        params={
            "width": plen,
            "depth": pdep,
            "height": round(ph, 4),
            "seed": seed,
            **({"ashlar": True} if fp.get("ashlar", True) else {}),
            **({"stonework": "rustic"} if lay["p"].get("stonework") == "rustic" else {}),
        },
        roles=["kerb", "soil"],
        size=(plen, pdep, round(ph + 0.15, 4)),
        location=(round(centres[0][0], 4), round(centres[0][1], 4), -BED_SINK),
        collection="03_Props",
        tier_cap="mid",
    )
    bed.extra = [((round(x, 4), round(y, 4), -BED_SINK), 0.0) for x, y in centres[1:]]
    out = [bed]
    shrub, n = float(fp.get("shrub") or 0.0), int(fp.get("shrubs", 2))
    if shrub > 0.0 and n > 0:
        prm = {"size": round(shrub, 4), "seed": seed + 5}
        top = ph - BED_SINK - 0.06
        spots = []
        for cx, cy in centres:
            for k in range(n):
                t = (k + 0.5) / n - 0.5
                x, y = (cx + plen * t, cy) if plen >= pdep else (cx, cy + pdep * t)
                yaw = 37.0 * (len(spots) + 1)
                spots.append((grown_placement("shrub", prm, x, y, top, yaw, 1.0, 0.04), yaw))
        sh = KitPart(
            part="foot_shrub",
            piece="shrub",
            name="planter shrub",
            params=prm,
            roles=["leaf", "bark"],
            size=grown_size("shrub", prm),
            location=spots[0][0],
            rot_z=spots[0][1],
            collection="04_Foliage",
            tier_cap="mid",
        )
        sh.extra = list(spots[1:])
        out.append(sh)
    return out


__all__ = [
    "hillside_cover",
    "hillside_footprints",
    "hillside_layout",
    "hillside_raise",
    "plan_hillside",
]
