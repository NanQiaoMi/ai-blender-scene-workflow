"""Pure-Python shot lighting planner: sun-vs-camera geometry and exposure solving.

No `bpy` import, so it is unit-testable and usable from `tools.scene_qa plan-lighting`.

Sun convention (measured in Blender 4.5 with a shadow probe, Nishita sky texture):
``sun_rotation = 0`` puts the sun toward **+Y**, ``90`` toward **+X**; elevation lifts it off
the ground plane. So the unit vector pointing *at* the sun is::

    (sin(rot) * cos(elev), cos(rot) * cos(elev), sin(elev))

Why this matters: the single biggest cause of "flat, boxy" frames is a sun sitting behind the
camera (front light) — every face is lit evenly, no bevel/brick/moulding throws a shadow, and
only silhouettes read. Low raking side light or back light carves form. This module flags
front-lit shots and proposes a per-shot sun rotation (a standard film "cheat").
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from typing import Any

# Horizontal angle (deg) between camera forward and the direction toward the sun.
#   ~0   -> sun in front of the lens (back light / contre-jour)
#   ~90  -> side light (best texture rake)
#   ~180 -> sun behind the camera (front light, flattest)
SHOT_CLASSES: tuple[tuple[str, float, float], ...] = (
    ("back", 0.0, 60.0),
    ("side", 60.0, 110.0),
    ("three_quarter_front", 110.0, 145.0),
    ("front", 145.0, 180.0001),
)
INTENT_TARGET_ANGLE: dict[str, float] = {
    "back": 35.0,
    "side": 90.0,
    "three_quarter_front": 125.0,
    "front": 170.0,
}
# Which classes satisfy each declared camera intent.
INTENT_ALLOWED: dict[str, frozenset[str]] = {
    "any": frozenset({"back", "side", "three_quarter_front", "front"}),
    "not_front": frozenset({"back", "side", "three_quarter_front"}),
    "side": frozenset({"side"}),
    "back": frozenset({"back"}),
    "three_quarter_front": frozenset({"three_quarter_front", "side"}),
    "front": frozenset({"front", "three_quarter_front"}),
}
MAX_EXTERIOR_SUN_ELEVATION_DEG = 50.0
MIN_SUN_RECEIVE_DOT = 0.15


def sun_vector(elevation_deg: float, rotation_deg: float) -> tuple[float, float, float]:
    """Unit vector pointing toward the sun for a Nishita sky (see module docstring)."""
    e, r = math.radians(float(elevation_deg)), math.radians(float(rotation_deg))
    return (math.sin(r) * math.cos(e), math.cos(r) * math.cos(e), math.sin(e))


def rotation_for_direction(x: float, y: float) -> float:
    """Inverse of `sun_vector` in the ground plane: Nishita rotation (deg, 0..360)."""
    return math.degrees(math.atan2(float(x), float(y))) % 360.0


def _forward_xy(location: Sequence[float], target: Sequence[float]) -> tuple[float, float]:
    fx, fy = float(target[0]) - float(location[0]), float(target[1]) - float(location[1])
    n = math.hypot(fx, fy)
    if n < 1e-9:
        raise ValueError("Camera looks straight up/down; horizontal sun angle is undefined.")
    return fx / n, fy / n


def shot_sun_angle(
    location: Sequence[float], target: Sequence[float], sun_rotation_deg: float
) -> float:
    """Horizontal angle in degrees [0, 180] between camera forward and the sun azimuth."""
    fx, fy = _forward_xy(location, target)
    sx, sy, _ = sun_vector(0.0, sun_rotation_deg)
    dot = max(-1.0, min(1.0, fx * sx + fy * sy))
    return math.degrees(math.acos(dot))


def classify_sun_angle(angle_deg: float) -> str:
    """Map a camera/sun horizontal angle to back / side / three_quarter_front / front."""
    for name, lo, hi in SHOT_CLASSES:
        if lo <= angle_deg < hi:
            return name
    return "front"


def sun_reaches_surface(
    sun_receiving_normal: Sequence[float], elevation_deg: float, rotation_deg: float
) -> float:
    """Dot of a surface's outward normal (window, facade) with the sun vector (> 0 = lit)."""
    nx, ny, nz = (float(v) for v in sun_receiving_normal)
    n = math.sqrt(nx * nx + ny * ny + nz * nz) or 1.0
    sx, sy, sz = sun_vector(elevation_deg, rotation_deg)
    return (nx * sx + ny * sy + nz * sz) / n


def _rotations_for_angle(
    location: Sequence[float], target: Sequence[float], angle_deg: float
) -> list[float]:
    """Both sun rotations that place the sun ``angle_deg`` off the camera forward axis."""
    fx, fy = _forward_xy(location, target)
    base = rotation_for_direction(fx, fy)
    return sorted({(base + angle_deg) % 360.0, (base - angle_deg) % 360.0})


def _circular_distance(a: float, b: float) -> float:
    d = abs(a - b) % 360.0
    return min(d, 360.0 - d)


def suggest_sun_rotation(
    location: Sequence[float],
    target: Sequence[float],
    *,
    intent: str,
    current_rotation_deg: float,
    elevation_deg: float,
    sun_receiving_normal: Sequence[float] | None = None,
) -> float:
    """Sun rotation nearest the current one that meets ``intent`` (and lights the subject)."""
    goal = INTENT_TARGET_ANGLE.get(intent, INTENT_TARGET_ANGLE["side"])
    candidates = _rotations_for_angle(location, target, goal)
    if sun_receiving_normal is not None:

        def _lit(rot: float) -> bool:
            dot = sun_reaches_surface(sun_receiving_normal, elevation_deg, rot)
            return dot > MIN_SUN_RECEIVE_DOT

        entering = [c for c in candidates if _lit(c)]
        if not entering:
            # The ideal angle cannot reach the subject: widen to any rotation whose shot class
            # the intent still allows (1 deg sweep) and that puts sun on the surface.
            allowed = INTENT_ALLOWED.get(intent, INTENT_ALLOWED["not_front"])
            entering = [
                float(r)
                for r in range(360)
                if _lit(r) and classify_sun_angle(shot_sun_angle(location, target, r)) in allowed
            ]
        candidates = entering or candidates
    return round(min(candidates, key=lambda c: _circular_distance(c, current_rotation_deg)), 1)


def resolve_sun(lighting_cfg: dict[str, Any]) -> dict[str, float]:
    """Sun elevation/rotation/size from ``lighting.rig.sun`` falling back to ``nishita_sky``."""
    rig_sun = dict((lighting_cfg.get("rig") or {}).get("sun") or {})
    sky = dict(lighting_cfg.get("nishita_sky") or {})
    return {
        "elevation_deg": float(rig_sun.get("elevation_deg", sky.get("sun_elevation_deg", 22.0))),
        "rotation_deg": float(rig_sun.get("rotation_deg", sky.get("sun_rotation_deg", 35.0))),
        "size_deg": float(rig_sun.get("size_deg", sky.get("sun_size_deg", 0.545))),
    }


def evaluate_shot(
    camera: dict[str, Any],
    *,
    elevation_deg: float,
    rotation_deg: float,
) -> dict[str, Any]:
    """Grade one camera against the sun: class, issues, and a suggested rotation."""
    rot = float(camera.get("sun_rotation_override_deg", rotation_deg))
    loc, tgt = camera["location_m"], camera["target_m"]
    is_interior = bool(camera.get("is_interior", False))
    intent = str(camera.get("lighting_intent", "any" if is_interior else "not_front"))
    recv_n = camera.get("sun_receiving_normal")

    angle = shot_sun_angle(loc, tgt, rot)
    shot_class = classify_sun_angle(angle)
    issues: list[str] = []

    allowed = INTENT_ALLOWED.get(intent, INTENT_ALLOWED["not_front"])
    if shot_class not in allowed:
        if shot_class == "front":
            issues.append(
                f"FLAT_FRONT_LIGHT: 太阳在镜头身后（夹角 {angle:.0f}°），所有面被均匀照亮，"
                "倒角/砖缝/线脚投不出影子，画面会像方块"
            )
        else:
            issues.append(
                f"INTENT_MISMATCH: 镜头要求 {intent} 光，实际为 {shot_class}（夹角 {angle:.0f}°）"
            )

    entry_dot: float | None = None
    if recv_n is not None:
        entry_dot = sun_reaches_surface(recv_n, elevation_deg, rot)
        if entry_dot <= MIN_SUN_RECEIVE_DOT:
            issues.append(
                f"NO_SUN_ON_SUBJECT: 受光面法线与太阳点积 {entry_dot:.2f}，阳光照不到窗口/主立面，"
                "室内没有光斑、外立面整片落在阴影里"
            )

    if not is_interior and elevation_deg > MAX_EXTERIOR_SUN_ELEVATION_DEG:
        issues.append(
            f"TOP_LIGHT_FLAT: 太阳高度 {elevation_deg:.0f}° 过高，外立面缺少掠射光（建议 ≤ "
            f"{MAX_EXTERIOR_SUN_ELEVATION_DEG:.0f}°）"
        )

    suggestion: float | None = None
    if any(i.startswith(("FLAT_FRONT_LIGHT", "INTENT_MISMATCH", "NO_SUN")) for i in issues):
        suggestion = suggest_sun_rotation(
            loc,
            tgt,
            intent=intent,
            current_rotation_deg=rot,
            elevation_deg=elevation_deg,
            sun_receiving_normal=recv_n,
        )

    return {
        "camera": camera.get("id", "camera"),
        "sun_rotation_deg": round(rot, 1),
        "sun_angle_deg": round(angle, 1),
        "class": shot_class,
        "intent": intent,
        "sun_receive_dot": None if entry_dot is None else round(entry_dot, 3),
        "issues": issues,
        "suggested_sun_rotation_deg": suggestion,
        "passed": not issues,
    }


def plan_scene_lighting(manifest: dict[str, Any]) -> dict[str, Any]:
    """Evaluate every camera (``cameras`` list, else the single ``camera``) against the sun."""
    lighting = manifest.get("lighting") or {}
    sun = resolve_sun(lighting)
    cams = list(manifest.get("cameras") or [])
    if not cams and manifest.get("camera"):
        cams = [{"id": "camera", **manifest["camera"]}]
    shots = [
        evaluate_shot(c, elevation_deg=sun["elevation_deg"], rotation_deg=sun["rotation_deg"])
        for c in cams
    ]
    return {"sun": sun, "shots": shots, "passed": all(s["passed"] for s in shots)}


def exposure_step(
    measured_p50: float,
    target_p50: float,
    current_ev: float,
    *,
    damping: float = 0.85,
    max_step: float = 3.0,
    ev_limits: tuple[float, float] = (-8.0, 8.0),
) -> float:
    """One secant-free auto-exposure update: move EV by the (damped) stop difference.

    Display transforms such as AgX compress tones, so one EV does not move the display
    median by exactly one stop; damping < 1 plus 2-3 preview iterations converges reliably.
    """
    m, t = max(float(measured_p50), 1e-5), max(float(target_p50), 1e-5)
    step = max(-max_step, min(max_step, math.log2(t / m) * float(damping)))
    return round(max(ev_limits[0], min(ev_limits[1], float(current_ev) + step)), 3)
