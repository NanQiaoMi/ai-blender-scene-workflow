"""E2: where is the sun in the reference? Solve it from cues instead of guessing (pure numpy).

The sun search (`lighting_rig.search_shot_sun`) only asks "does the sun reach the frame";
it accepts any direction within ``sun_search_deg`` of the plan. So a shot can be lit from the
wrong side and still pass, and the tone solver then chases the difference with exposure and
colour temperature (R25c: every final hit the 2000 K floor). This module reads the sun
direction *from the reference* with two kinds of cue, written under
``shot_spec.lighting_targets.sun_cues`` and solved with the matched camera
(`blender_lib.camera_match`):

``shadow``
    A point whose 3D position is known (a pier top, an eave corner) and where its shadow lands
    in the reference image, on a known plane::

        {"kind": "shadow", "caster": [x, y, z], "shadow": [u, v],
         "plane": {"axis": "z", "value": 0}}

    The shadow point is back-projected onto the plane; the sun lies along shadow -> caster.
``shading``
    Planar regions of one material with known outward normals (ground +Z, a facade -X, a side
    wall -Y). The brightest sunlit pixels of each region (85th percentile of linear luminance,
    so dappled shade does not count) follow Lambert: ``L = k * (max(n . s, 0) + ambient)``.
    Ratios between regions of the same ``group`` pin the sun on a grid of directions::

        {"kind": "shading", "group": "brick", "box": [u0, v0, u1, v1], "normal": [-1, 0, 0]}

``dapple``
    A box of sunlit ground broken up by leaves. Every sun spot is a pinhole image of the sun's
    disc: rectified onto its plane, it is an ellipse whose long axis lies along the sun's
    azimuth and whose short / long ratio is ``sin(elevation)``. Gives azimuth (up to 180 deg,
    resolved by the other cues or the shot's planned sun) and elevation::

        {"kind": "dapple", "box": [u0, v0, u1, v1], "plane": {"axis": "z", "value": 0}}

Image coordinates are normalised 0..1 from the top-left, as in ``camera_match``. The result is
a Nishita ``rotation_deg`` / ``elevation_deg`` (`lighting_plan.sun_vector` convention) and a
``spread_deg``: how far directions that explain the cues almost as well lie from the best one.
`tools/replicate.py sun-from-ref --write` stores it on the camera and narrows the sun search
to that spread, so the probe and the final keep the reference's key direction.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from typing import Any

import numpy as np

from blender_lib.camera_match import SENSOR_MM, _basis, backproject_to_plane, params_from_config
from blender_lib.lighting_plan import rotation_for_direction, sun_vector

AXES = {"x": 0, "y": 1, "z": 2}
AMBIENT = 0.15  # sky fill relative to a surface facing the sun
LIT_PERCENTILE = 85.0
ROT_STEP_DEG = 2.0
ELEV_RANGE_DEG = (2.0, 75.0)
ELEV_STEP_DEG = 1.0
SPREAD_TOL = 0.05  # cost within this (relative) of the best counts as "explains it as well"
MIN_SPREAD_DEG = 5.0


def _unit(v: Sequence[float]) -> np.ndarray:
    a = np.asarray(v, dtype=float)
    n = float(np.linalg.norm(a))
    if n == 0:
        raise ValueError("zero vector")
    return a / n


def _angle_deg(a: np.ndarray, b: np.ndarray) -> float:
    return math.degrees(math.acos(max(-1.0, min(1.0, float(np.dot(_unit(a), _unit(b)))))))


def sun_angles(vec: Sequence[float]) -> tuple[float, float]:
    """(Nishita rotation, elevation) in degrees of a unit vector pointing at the sun."""
    v = _unit(vec)
    return rotation_for_direction(float(v[0]), float(v[1])), math.degrees(math.asin(float(v[2])))


# --------------------------------------------------------------------------- cues


def shadow_cue_vector(cam_cfg: Mapping[str, Any], cue: Mapping[str, Any]) -> np.ndarray | None:
    """Unit vector towards the sun from one caster / shadow pair (None if it cannot be solved)."""
    params = params_from_config(dict(cam_cfg))
    res = tuple(int(v) for v in cam_cfg.get("resolution", (1920, 1080)))
    plane = dict(cue.get("plane") or {"axis": "z", "value": 0.0})
    hit = backproject_to_plane(
        params, res, cue["shadow"], AXES[str(plane["axis"])], float(plane["value"])
    )
    if hit is None:
        return None
    d = np.asarray(cue["caster"], dtype=float) - hit
    if float(np.linalg.norm(d)) < 1e-6 or d[2] <= 0:
        return None
    return _unit(d)


def linear_luminance(rgb: np.ndarray) -> np.ndarray:
    a = np.clip(np.asarray(rgb, dtype=float)[..., :3], 0.0, 1.0)
    lin = np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4)
    return lin @ np.array([0.2126, 0.7152, 0.0722])


def region_luminance(lum: np.ndarray, box: Sequence[float]) -> float:
    """Sunlit luminance of a normalised box: 85th percentile of linear luminance."""
    h, w = lum.shape
    u0, v0, u1, v1 = (float(c) for c in box)
    x0, x1 = sorted((int(round(u0 * w)), int(round(u1 * w))))
    y0, y1 = sorted((int(round(v0 * h)), int(round(v1 * h))))
    patch = lum[max(0, y0) : max(y0 + 1, y1), max(0, x0) : max(x0 + 1, x1)]
    return float(np.percentile(patch, LIT_PERCENTILE)) if patch.size else 0.0


def direction_grid() -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """``(rotations, elevations, vectors (R, E, 3))`` of the search grid."""
    rots = np.arange(0.0, 360.0, ROT_STEP_DEG)
    elevs = np.arange(ELEV_RANGE_DEG[0], ELEV_RANGE_DEG[1] + 1e-9, ELEV_STEP_DEG)
    r = np.radians(rots)[:, None]
    e = np.radians(elevs)[None, :]
    vec = np.stack(
        [
            np.sin(r) * np.cos(e),
            np.cos(r) * np.cos(e),
            np.broadcast_to(np.sin(e), (len(rots), len(elevs))),
        ],
        axis=-1,
    )
    return rots, elevs, vec


def shading_cost(
    regions: Sequence[Mapping[str, Any]], lum_values: Sequence[float], vec: np.ndarray
) -> np.ndarray:
    """Least-squares log-ratio misfit of the shading regions for every grid direction.

    Per group the albedo x sun factor ``k`` is solved in closed form (mean log residual), so
    only ratios between regions of the same group matter.
    """
    cost = np.zeros(vec.shape[:-1])
    groups: dict[str, list[int]] = {}
    for i, reg in enumerate(regions):
        groups.setdefault(str(reg.get("group", "default")), []).append(i)
    for ids in groups.values():
        if len(ids) < 2:
            continue
        logs = []
        for i in ids:
            n = _unit(regions[i]["normal"])
            model = np.maximum(vec @ n, 0.0) + AMBIENT
            logs.append(np.log(max(float(lum_values[i]), 1e-6)) - np.log(model))
        stack = np.stack(logs, axis=0)
        cost += ((stack - stack.mean(axis=0)) ** 2).sum(axis=0)
    return cost


def _label(mask: np.ndarray) -> np.ndarray:
    """4-connected component labels (0 = background) by min-label propagation."""
    h, w = mask.shape
    big = h * w + 1
    lab = np.where(mask, np.arange(1, h * w + 1).reshape(h, w), big)
    while True:
        p = np.pad(lab, 1, constant_values=big)
        nb = np.minimum.reduce(
            [p[1:-1, 1:-1], p[:-2, 1:-1], p[2:, 1:-1], p[1:-1, :-2], p[1:-1, 2:]]
        )
        nb = np.where(mask, nb, big)
        if np.array_equal(nb, lab):
            break
        lab = nb
    return np.where(mask, lab, 0)


DAPPLE_MIN_PX = 25
DAPPLE_LIT_FACTOR = 1.5


def plane_points(
    cam_cfg: Mapping[str, Any], uv: np.ndarray, axis: int, value: float
) -> tuple[np.ndarray, np.ndarray]:
    """Back-project normalised image points ``(N, 2)`` onto ``world[axis] == value``.

    Returns ``(points (N, 3), valid (N,))``; invalid = parallel to or behind the plane.
    """
    params = params_from_config(dict(cam_cfg))
    w, h = (float(v) for v in cam_cfg.get("resolution", (1920, 1080)))
    fwd, right, up = _basis(params)
    scale = params.lens_mm / SENSOR_MM * max(w, h)
    dx = (uv[:, 0] * w - w / 2) / scale
    dy = -(uv[:, 1] * h - h / 2) / scale
    d = fwd[None, :] + dx[:, None] * right[None, :] + dy[:, None] * up[None, :]
    den = d[:, axis]
    ok = np.abs(den) > 1e-9
    t = np.where(ok, (float(value) - params.location[axis]) / np.where(ok, den, 1.0), -1.0)
    ok &= t > 0
    return params.location[None, :] + t[:, None] * d, ok


def dapple_cue(
    cam_cfg: Mapping[str, Any], cue: Mapping[str, Any], lum: np.ndarray
) -> dict[str, Any] | None:
    """Sun azimuth (mod 180) and elevation from the sun spots inside ``cue["box"]``.

    Returns ``{"axis": unit in-plane vector, "elevation_deg", "spots",
    "elongation_spread_deg"}`` or None when fewer than 3 usable spots are found.
    """
    plane = dict(cue.get("plane") or {"axis": "z", "value": 0.0})
    ax = AXES[str(plane["axis"])]
    keep = [i for i in range(3) if i != ax]
    h, w = lum.shape
    u0, v0, u1, v1 = (float(c) for c in cue["box"])
    x0, x1 = sorted((int(u0 * w), int(u1 * w)))
    y0, y1 = sorted((int(v0 * h), int(v1 * h)))
    patch = lum[y0:y1, x0:x1]
    if patch.size == 0:
        return None
    lab = _label(patch > DAPPLE_LIT_FACTOR * float(np.median(patch)))
    yy, xx = np.mgrid[y0:y1, x0:x1]
    angles: list[float] = []
    ratios: list[float] = []
    weights: list[float] = []
    ids, counts = np.unique(lab[lab > 0], return_counts=True)
    for lid, n in zip(ids, counts, strict=True):
        if n < DAPPLE_MIN_PX:
            continue
        sel = lab == lid
        uv = np.stack([(xx[sel] + 0.5) / w, (yy[sel] + 0.5) / h], axis=1)
        pts, ok = plane_points(cam_cfg, uv, ax, float(plane["value"]))
        if int(ok.sum()) < DAPPLE_MIN_PX:
            continue
        q2 = pts[ok][:, keep]
        evals, evecs = np.linalg.eigh(np.cov((q2 - q2.mean(axis=0)).T))
        if evals[1] <= 0:
            continue
        major = evecs[:, 1]
        angles.append(math.atan2(float(major[1]), float(major[0])))
        ratios.append(math.sqrt(max(float(evals[0]), 0.0) / float(evals[1])))
        weights.append(float(ok.sum()))
    if len(angles) < 3:
        return None
    wts = np.asarray(weights)
    doubled = 2.0 * np.asarray(angles)
    mean = 0.5 * math.atan2(
        float((wts * np.sin(doubled)).sum()), float((wts * np.cos(doubled)).sum())
    )
    dev = np.degrees(np.abs((doubled - 2 * mean + np.pi) % (2 * np.pi) - np.pi) / 2.0)
    order = np.argsort(ratios)
    cum = np.cumsum(wts[order]) / wts.sum()
    ratio = float(np.asarray(ratios)[order][int(np.searchsorted(cum, 0.5))])
    axis3 = np.zeros(3)
    axis3[keep[0]], axis3[keep[1]] = math.cos(mean), math.sin(mean)
    return {
        "axis": axis3,
        "elevation_deg": math.degrees(math.asin(min(1.0, ratio))),
        "spots": len(angles),
        "elongation_spread_deg": float(np.average(dev, weights=wts)),
    }


# --------------------------------------------------------------------------- solve


def _solve_dapples(
    cam_cfg: Mapping[str, Any],
    dapples: Sequence[Mapping[str, Any]],
    lum: np.ndarray,
    out: dict[str, Any],
    notes: list[str],
) -> np.ndarray | None:
    """One sun vector (side still unresolved) from all dapple boxes, spot-weighted."""
    found = [d for c in dapples if (d := dapple_cue(cam_cfg, c, lum)) is not None]
    if not found:
        notes.append("dapple cues: fewer than 3 usable sun spots")
        return None
    wts = np.asarray([d["spots"] for d in found], dtype=float)
    dbl = np.asarray([2.0 * math.atan2(d["axis"][1], d["axis"][0]) for d in found])
    ang = 0.5 * math.atan2(float((wts * np.sin(dbl)).sum()), float((wts * np.cos(dbl)).sum()))
    elev = float(np.median([d["elevation_deg"] for d in found]))
    ce = math.cos(math.radians(elev))
    out["dapple"] = {
        "spots": int(sum(d["spots"] for d in found)),
        "elevation_deg": round(elev, 1),
        "elongation_spread_deg": round(
            float(np.average([d["elongation_spread_deg"] for d in found], weights=wts)), 1
        ),
    }
    return np.array([math.cos(ang) * ce, math.sin(ang) * ce, math.sin(math.radians(elev))])


def _pick_side(
    vec: np.ndarray,
    out: dict[str, Any],
    cost: np.ndarray | None,
    prior: Sequence[float] | None,
) -> np.ndarray:
    """Dapple ellipses give the azimuth only up to 180 deg: pick the side."""
    flip = np.array([-vec[0], -vec[1], vec[2]])
    if cost is not None:
        rots, elevs, _ = direction_grid()

        def c(v: np.ndarray) -> float:
            r, e = sun_angles(v)
            i = int(round(r / ROT_STEP_DEG)) % len(rots)
            return float(cost[i, int(np.argmin(np.abs(elevs - e)))])

        out["dapple"]["side_from"] = "shading"
        return vec if c(vec) <= c(flip) else flip
    if prior is not None:
        pv = _unit(prior)
        out["dapple"]["side_from"] = "planned sun"
        return vec if float(np.dot(vec, pv)) >= float(np.dot(flip, pv)) else flip
    out["dapple"]["side_from"] = "arbitrary: add a shading cue or a planned sun"
    return vec


def estimate_sun(
    cam_cfg: Mapping[str, Any],
    cues: Sequence[Mapping[str, Any]],
    ref_rgb: np.ndarray | None = None,
    prior: Sequence[float] | None = None,
) -> dict[str, Any]:
    """Combine the shot's cues into one sun direction.

    Priority: shadow pairs (their mean; spread = their disagreement), then dapple ellipses
    (azimuth up to 180 deg + elevation; the side is the one the shading cues explain better,
    else the one nearer `prior`, the shot's planned sun), then shading alone (grid optimum;
    spread = angular radius of directions within `SPREAD_TOL` of the best cost). Lower-priority
    cues report how far they disagree.
    """
    shadows = [c for c in cues if c.get("kind") == "shadow"]
    shading = [c for c in cues if c.get("kind") == "shading"]
    dapples = [c for c in cues if c.get("kind") == "dapple"]
    out: dict[str, Any] = {
        "cues": {"shadow": len(shadows), "shading": len(shading), "dapple": len(dapples)}
    }
    notes: list[str] = []

    vecs = []
    for c in shadows:
        v = shadow_cue_vector(cam_cfg, c)
        if v is None:
            notes.append(f"shadow cue {c.get('label', '?')!r}: shadow point not on its plane")
        else:
            vecs.append(v)
    lum_vals: list[float] = []
    lum = None
    if shading or dapples:
        if ref_rgb is None:
            raise ValueError("shading / dapple cues need the reference image")
        lum = linear_luminance(ref_rgb)
    if shading:
        lum_vals = [region_luminance(lum, c["box"]) for c in shading]
        out["region_luminance"] = [round(v, 5) for v in lum_vals]
    rots, elevs, grid = direction_grid()
    cost = shading_cost(shading, lum_vals, grid) if shading else None
    usable_shading = cost is not None and float(cost.max()) > 0
    dapple_vec = _solve_dapples(cam_cfg, dapples, lum, out, notes) if dapples else None
    if dapple_vec is not None:
        dapple_vec = _pick_side(dapple_vec, out, cost if usable_shading else None, prior)

    if vecs:
        mean = _unit(np.mean(vecs, axis=0))
        spread = max([_angle_deg(v, mean) for v in vecs] + [MIN_SPREAD_DEG])
        best = mean
        out["source"] = "shadow"
        if dapple_vec is not None:
            out["dapple_agrees_deg"] = round(_angle_deg(dapple_vec, mean), 1)
        if usable_shading:
            i, j = np.unravel_index(int(np.argmin(cost)), cost.shape)
            shade_best = grid[i, j]
            out["shading_agrees_deg"] = round(_angle_deg(shade_best, mean), 1)
    elif dapple_vec is not None:
        best = dapple_vec
        spread = max(MIN_SPREAD_DEG, float(out["dapple"]["elongation_spread_deg"]))
        out["source"] = "dapple"
        if usable_shading:
            i, j = np.unravel_index(int(np.argmin(cost)), cost.shape)
            out["shading_agrees_deg"] = round(_angle_deg(grid[i, j], best), 1)
    elif usable_shading:
        i, j = np.unravel_index(int(np.argmin(cost)), cost.shape)
        best = grid[i, j]
        c0 = float(cost[i, j])
        near = cost <= c0 + SPREAD_TOL * max(float(np.median(cost)) - c0, 1e-9)
        dots = np.clip(grid[near] @ best, -1.0, 1.0)
        spread = max(MIN_SPREAD_DEG, float(np.degrees(np.arccos(dots)).max()))
        out["source"] = "shading"
        out["shading_cost"] = round(c0, 5)
    else:
        raise ValueError(
            "no usable sun cue (need a shadow pair, a dappled ground box, or 2+ shading "
            "regions in one group)"
        )

    rot, elev = sun_angles(best)
    out.update(
        rotation_deg=round(rot, 1),
        elevation_deg=round(elev, 1),
        spread_deg=round(float(spread), 1),
        vector=[round(float(c), 4) for c in best],
    )
    if notes:
        out["notes"] = notes
    return out


def search_window_deg(spread_deg: float, current: float | None = None) -> float:
    """Sun search window after a reference solve: twice the spread, 15..45 deg, never wider
    than what the shot already allowed."""
    w = max(15.0, min(45.0, 2.0 * float(spread_deg)))
    return min(w, float(current)) if current else w


def check_vector_roundtrip(rotation_deg: float, elevation_deg: float) -> bool:
    """`sun_angles(sun_vector(...))` gives the angles back (guards the convention)."""
    r, e = sun_angles(sun_vector(elevation_deg, rotation_deg))
    return abs(((r - rotation_deg + 180) % 360) - 180) < 1e-6 and abs(e - elevation_deg) < 1e-6
