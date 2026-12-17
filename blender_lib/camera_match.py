"""Solve a manifest camera from reference-image point correspondences (pure numpy).

``camera.shot_spec.camera_match.points`` pairs a known world point (metres) with where that
point sits in the reference image (normalised 0..1, origin top-left)::

    {"label": "front wall / window wall floor corner", "world": [-3.72, 4.2, 0.0],
     "image": [0.473, 0.618]}

The solver fits location, yaw, pitch and (optionally) focal length with roll fixed at 0, the
same convention ``scene_assembler`` uses when it aims a camera from ``location_m`` at
``target_m`` (world +Z up, sensor 36 mm on the long side, Blender sensor fit AUTO). Residuals
are in pixels of the camera's own resolution.

A world coordinate may be a **named unknown** (a string) instead of a number: a point is often
known only up to a line (``[-3.48, "y_far_window_left", 2.65]``: on the window wall, at lintel
height, somewhere along the wall). Points sharing a name share the unknown, which is solved
together with the camera and reported back. That keeps the camera pinned by trustworthy
constraints (wall planes, sill/lintel heights) even where the reference's layout along a wall
differs from the model, and tells you where the reference actually puts those features.

Layout match is the cheapest score to win and the one every other metric depends on (a frame
that is 5 % off makes every element region "misplaced"), so solve it instead of nudging numbers.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any

import numpy as np

SENSOR_MM = 36.0
MIN_POINTS = 4
WORLD_UP = np.array([0.0, 0.0, 1.0])


@dataclass
class CameraParams:
    location: np.ndarray
    yaw: float  # radians, 0 = looking along +X, counter-clockwise seen from above
    pitch: float  # radians, + = looking up
    lens_mm: float

    def forward(self) -> np.ndarray:
        cp = math.cos(self.pitch)
        return np.array(
            [cp * math.cos(self.yaw), cp * math.sin(self.yaw), math.sin(self.pitch)], dtype=float
        )

    def target(self, distance: float) -> np.ndarray:
        return self.location + self.forward() * float(distance)


@dataclass
class MatchResult:
    params: CameraParams
    rms_px: float
    max_px: float
    residuals_px: list[float]
    labels: list[str]
    iterations: int
    lens_fixed: bool
    behind_camera: list[str] = field(default_factory=list)
    unknowns: dict[str, float] = field(default_factory=dict)


def params_from_config(cam_cfg: dict[str, Any]) -> CameraParams:
    loc = np.asarray(cam_cfg["location_m"], dtype=float)
    tgt = np.asarray(cam_cfg["target_m"], dtype=float)
    d = tgt - loc
    yaw = math.atan2(d[1], d[0])
    pitch = math.atan2(d[2], math.hypot(d[0], d[1]))
    return CameraParams(loc, yaw, pitch, float(cam_cfg.get("lens_mm", 50.0)))


def _basis(params: CameraParams) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    fwd = params.forward()
    right = np.cross(fwd, WORLD_UP)
    n = np.linalg.norm(right)
    if n < 1e-9:  # looking straight up/down: same fallback as _compat.compute_look_at
        right = np.cross(fwd, np.array([0.0, 1.0, 0.0]))
        n = np.linalg.norm(right)
    right = right / n
    up = np.cross(right, fwd)
    return fwd, right, up


def project(
    world: np.ndarray, params: CameraParams, resolution: tuple[int, int]
) -> tuple[np.ndarray, np.ndarray]:
    """Project ``(N, 3)`` world points to pixels ``(N, 2)``; also return depth along the view."""
    w, h = float(resolution[0]), float(resolution[1])
    fwd, right, up = _basis(params)
    rel = np.atleast_2d(np.asarray(world, dtype=float)) - params.location
    z = rel @ fwd
    x = rel @ right
    y = rel @ up
    # Blender sensor fit AUTO: the sensor width spans the longer image side.
    scale = params.lens_mm / SENSOR_MM * max(w, h)
    zs = np.where(np.abs(z) < 1e-9, 1e-9, z)
    px = np.stack([w / 2 + scale * x / zs, h / 2 - scale * y / zs], axis=1)
    return px, z


def ray(params: CameraParams, resolution: tuple[int, int], image_xy: Any) -> np.ndarray:
    """World-space unit direction of the camera ray through normalised image point ``image_xy``."""
    w, h = float(resolution[0]), float(resolution[1])
    fwd, right, up = _basis(params)
    scale = params.lens_mm / SENSOR_MM * max(w, h)
    dx = (float(image_xy[0]) * w - w / 2) / scale
    dy = -(float(image_xy[1]) * h - h / 2) / scale
    d = fwd + dx * right + dy * up
    return d / np.linalg.norm(d)


def backproject_to_plane(
    params: CameraParams, resolution: tuple[int, int], image_xy: Any, axis: int, value: float
) -> np.ndarray | None:
    """Where the ray through ``image_xy`` meets the plane ``world[axis] == value`` (or None)."""
    d = ray(params, resolution, image_xy)
    if abs(d[axis]) < 1e-9:
        return None
    s = (float(value) - params.location[axis]) / d[axis]
    return None if s <= 0 else params.location + s * d


def _template(points: list[dict[str, Any]]) -> tuple[np.ndarray, list[tuple[int, int, str]]]:
    """Known coordinates (NaN where unknown) and ``(point, axis, name)`` for each unknown."""
    known = np.full((len(points), 3), np.nan)
    slots: list[tuple[int, int, str]] = []
    for i, p in enumerate(points):
        world = p["world"]
        if len(world) != 3:
            raise ValueError(f"point {p.get('label', i)}: world needs 3 coordinates")
        for a, c in enumerate(world):
            if isinstance(c, str) or c is None:
                slots.append((i, a, c if isinstance(c, str) else f"_{i}_{'xyz'[a]}"))
            else:
                known[i, a] = float(c)
        if all(isinstance(c, str) or c is None for c in world):
            raise ValueError(f"point {p.get('label', i)}: at least one coordinate must be known")
    return known, slots


def _init_unknowns(
    points: list[dict[str, Any]],
    known: np.ndarray,
    slots: list[tuple[int, int, str]],
    params: CameraParams,
    resolution: tuple[int, int],
) -> dict[str, float]:
    """Seed each unknown from the initial camera ray: closest approach to the point's line, or
    intersection with its plane when two coordinates are unknown."""
    guesses: dict[str, list[float]] = {}
    for i, p in enumerate(points):
        axes = [a for (pi, a, _) in slots if pi == i]
        if not axes:
            continue
        d = ray(params, resolution, p["image"])
        c = params.location
        fixed = [a for a in range(3) if a not in axes]
        if len(axes) == 2:  # plane world[fixed] == value
            a0 = fixed[0]
            s = (known[i, a0] - c[a0]) / d[a0] if abs(d[a0]) > 1e-9 else 5.0
            hit = c + max(s, 0.5) * d
        else:  # line along axes[0]; closest point between ray and line
            e = np.zeros(3)
            e[axes[0]] = 1.0
            base = np.where(np.isnan(known[i]), 0.0, known[i])
            # minimise |c + s d - (base + t e)|^2 over s, t
            a_m = np.array([[d @ d, -(d @ e)], [d @ e, -(e @ e)]])
            b_v = np.array([(base - c) @ d, (base - c) @ e])
            try:
                s, t = np.linalg.solve(a_m, b_v)
            except np.linalg.LinAlgError:
                s, t = 5.0, 0.0
            hit = base + t * e
        for pi, a, name in slots:
            if pi == i:
                guesses.setdefault(name, []).append(float(hit[a]))
    return {k: float(np.mean(v)) for k, v in guesses.items()}


def _vec(params: CameraParams, fit_lens: bool) -> np.ndarray:
    v = [*params.location, params.yaw, params.pitch]
    if fit_lens:
        v.append(math.log(params.lens_mm))
    return np.asarray(v, dtype=float)


def _params(v: np.ndarray, lens_mm: float, fit_lens: bool) -> CameraParams:
    lens = math.exp(v[5]) if fit_lens else lens_mm
    return CameraParams(np.asarray(v[:3], dtype=float), float(v[3]), float(v[4]), lens)


def solve(
    points: list[dict[str, Any]],
    resolution: tuple[int, int],
    initial: CameraParams,
    *,
    fit_lens: bool = True,
    max_iter: int = 200,
    lens_range: tuple[float, float] = (12.0, 200.0),
    fix_height: float | None = None,
    fix_y: float | None = None,
) -> MatchResult:
    """Levenberg-Marquardt fit of the camera (and named unknowns) to ``points``. With
    ``fix_height`` the camera stays at that world z (e.g. eye level) and only its x / y, aim
    and the unknowns move: for references whose perspective is too loose to pin the height.
    ``fix_y`` likewise holds the world y (e.g. a standing spot on a stair the reference's
    proportions would otherwise push the camera off)."""
    if len(points) < MIN_POINTS:
        raise ValueError(f"camera match needs >= {MIN_POINTS} points, got {len(points)}")
    known, slots = _template(points)
    names = sorted({name for (_, _, name) in slots})
    w, h = resolution
    image = np.asarray([p["image"] for p in points], dtype=float) * np.array([w, h], dtype=float)
    labels = [str(p.get("label", f"p{i}")) for i, p in enumerate(points)]
    # A free focal length needs enough leverage: with few points it trades off against distance.
    n_cam = 6 if fit_lens else 5
    fit_lens = fit_lens and 2 * len(points) >= n_cam + len(names) + 2
    n_cam = 6 if fit_lens else 5
    if 2 * len(points) < n_cam + len(names):
        raise ValueError(
            f"{len(points)} points cannot pin {n_cam} camera + {len(names)} unknown coordinates"
        )
    seed = _init_unknowns(points, known, slots, initial, resolution)

    def world_of(v: np.ndarray) -> np.ndarray:
        world = known.copy()
        for pi, a, name in slots:
            world[pi, a] = v[n_cam + names.index(name)]
        return world

    def residual(v: np.ndarray) -> np.ndarray:
        px, z = project(world_of(v), _params(v, initial.lens_mm, fit_lens), resolution)
        r = (px - image).ravel()
        # Points behind the camera get a large, smooth penalty instead of a mirrored projection.
        behind = np.repeat(z <= 0.05, 2)
        return np.where(behind, 1e4 + np.abs(r), r)

    v = np.concatenate([_vec(initial, fit_lens), [seed[n] for n in names]])
    if fix_height is not None:
        v[2] = float(fix_height)
    if fix_y is not None:
        v[1] = float(fix_y)
    lam = 1e-2
    r = residual(v)
    cost = float(r @ r)
    iterations = 0
    for _ in range(max_iter):
        iterations += 1
        jac = np.empty((r.size, v.size))
        for k in range(v.size):
            step = 1e-6 * max(1.0, abs(v[k]))
            dv = v.copy()
            dv[k] += step
            jac[:, k] = (residual(dv) - r) / step
        jtj = jac.T @ jac
        g = jac.T @ r
        improved = False
        delta = np.zeros_like(v)
        for _ in range(20):
            a = jtj + lam * np.diag(np.maximum(np.diag(jtj), 1e-9))
            try:
                delta = -np.linalg.solve(a, g)
            except np.linalg.LinAlgError:
                lam *= 10
                continue
            if fix_height is not None:
                delta[2] = 0.0
            if fix_y is not None:
                delta[1] = 0.0
            cand = v + delta
            if fit_lens:
                cand[5] = float(np.clip(cand[5], math.log(lens_range[0]), math.log(lens_range[1])))
            rc = residual(cand)
            cc = float(rc @ rc)
            if cc < cost:
                v, r, cost = cand, rc, cc
                lam = max(lam / 3, 1e-9)
                improved = True
                break
            lam *= 4
        if not improved or float(np.linalg.norm(delta)) < 1e-10:
            break

    params = _params(v, initial.lens_mm, fit_lens)
    px, z = project(world_of(v), params, resolution)
    err = np.linalg.norm(px - image, axis=1)
    return MatchResult(
        params=params,
        rms_px=float(np.sqrt(np.mean(err**2))),
        max_px=float(err.max()),
        residuals_px=[round(float(e), 2) for e in err],
        labels=labels,
        iterations=iterations,
        lens_fixed=not fit_lens,
        behind_camera=[lab for lab, d in zip(labels, z, strict=True) if d <= 0.05],
        unknowns={
            n: round(float(v[n_cam + k]), 3) for k, n in enumerate(names) if not n.startswith("_")
        },
    )


def solved_world(points: list[dict[str, Any]], result: MatchResult) -> np.ndarray:
    """World coordinates of ``points`` with named unknowns filled in from ``result``."""
    out = np.zeros((len(points), 3))
    for i, p in enumerate(points):
        for a, c in enumerate(p["world"]):
            out[i, a] = result.unknowns.get(c, np.nan) if isinstance(c, str) or c is None else c
    return out


def solve_camera(cam_cfg: dict[str, Any], *, fit_lens: bool | None = None) -> MatchResult:
    """Solve from ``cam_cfg['shot_spec']['camera_match']`` starting at the configured camera."""
    cm = (cam_cfg.get("shot_spec") or {}).get("camera_match") or {}
    points = cm.get("points") or []
    res = tuple(int(v) for v in cam_cfg.get("resolution", (1920, 1080)))
    if fit_lens is None:
        fit_lens = not bool(cm.get("fix_lens", False))
    fix_h = cm.get("fix_height_m")
    fix_y = cm.get("fix_y_m")
    return solve(
        points,
        (res[0], res[1]),
        params_from_config(cam_cfg),
        fit_lens=fit_lens,
        fix_height=None if fix_h is None else float(fix_h),
        fix_y=None if fix_y is None else float(fix_y),
    )


def apply_to_config(cam_cfg: dict[str, Any], result: MatchResult) -> dict[str, Any]:
    """Return the manifest fields to write: location, target (same aim distance), lens."""
    old_loc = np.asarray(cam_cfg["location_m"], dtype=float)
    old_tgt = np.asarray(cam_cfg["target_m"], dtype=float)
    dist = float(np.linalg.norm(old_tgt - old_loc)) or 5.0
    p = result.params
    return {
        "location_m": [round(float(c), 3) for c in p.location],
        "target_m": [round(float(c), 3) for c in p.target(dist)],
        "lens_mm": round(float(p.lens_mm), 2),
    }


def camera_check(cam_cfg: dict[str, Any]) -> dict[str, Any] | None:
    """How far the *configured* camera is from the annotations: ``{current_rms_px, fit_rms_px,
    points}``, or ``None`` without enough ``camera_match`` points.

    Named unknowns come from a fresh solve (the annotations pin them, not the camera); points
    with an unnamed unknown are skipped. ``fit_rms_px`` is the best any camera can do, so a
    large ``current_rms_px`` with a small ``fit_rms_px`` means re-solving the camera will help.
    """
    cm = (cam_cfg.get("shot_spec") or {}).get("camera_match") or {}
    points = cm.get("points") or []
    if len(points) < MIN_POINTS:
        return None
    try:
        result = solve_camera(cam_cfg)
    except ValueError:
        return None
    res = tuple(int(v) for v in cam_cfg.get("resolution", (1920, 1080)))
    world = solved_world(points, result)
    keep = ~np.isnan(world).any(axis=1)
    if keep.sum() < MIN_POINTS:
        return None
    image = np.asarray([p["image"] for p in points], dtype=float)[keep] * np.array(res, float)
    px, z = project(world[keep], params_from_config(cam_cfg), (res[0], res[1]))
    err = np.linalg.norm(px - image, axis=1)
    err = np.where(z > 0.05, err, max(res))  # a point behind the camera is as wrong as it gets
    return {
        "current_rms_px": round(float(np.sqrt(np.mean(err**2))), 2),
        "fit_rms_px": round(result.rms_px, 2),
        "points": int(keep.sum()),
    }
