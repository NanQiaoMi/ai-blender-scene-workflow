"""Convert an environment's screen-space curve error into local mesh tolerances."""

from __future__ import annotations

import math
from collections.abc import Mapping
from typing import Any

from blender_lib.kits.model import KitIssue, KitPart, KitPlan, rot_z, to_world
from blender_lib.screen_budget import box_surface_samples, manifest_cameras, measure_points
from blender_lib.screen_budget import to_world as transform_points


def round_segments(radius: float, error_m: float | None, minimum: int) -> int:
    """Sides of a round section from sagitta r*(1-cos(pi/n)). Preserve designed facets."""
    if not error_m or radius <= error_m:
        return minimum
    angle = math.acos(max(0.0, 1 - error_m / radius))
    return max(minimum, min(64, math.ceil(math.pi / max(angle, 1e-8))))


def _footprint(part: KitPart, env, cameras) -> float | None:
    """Finest local metres per pixel across placements of the shared mesh."""
    local = box_surface_samples(part.size)
    best = math.inf
    for loc, yaw, *scales in [(part.location, part.rot_z), *part.extra]:
        position, turn = to_world(env, loc, yaw)
        scale = scales[0] if scales else 1.0
        pts = transform_points(local, position, (0, 0, turn), (scale,) * 3)
        for cam in cameras:
            metric = measure_points(pts, cam)
            if metric:
                best = min(best, metric["m_per_px"] / scale)
    return best if math.isfinite(best) else None


def _resample_tree(part: KitPart, error: float) -> None:
    """Finer rings can change bbox centring. Keep the old trunk anchors in place."""
    from blender_lib.kits.nature import grown_size, trunk_offset

    old = trunk_offset(part.piece, part.params)
    part.params["curve_error_m"] = error
    new = trunk_offset(part.piece, part.params)
    part.size = grown_size(part.piece, part.params)
    delta = tuple(a - b for a, b in zip(old, new, strict=True))

    def move(loc, yaw, scale=1.0):
        return tuple(round(x + scale * d, 4) for x, d in zip(loc, rot_z(delta, yaw), strict=True))

    part.location = move(part.location, part.rot_z)
    part.extra = [(move(loc, yaw, *s), yaw, *s) for loc, yaw, *s in part.extra]


def refine_profiles(plan: KitPlan, env: Mapping[str, Any], manifest: Mapping[str, Any]) -> None:
    """Refine only curved sections. No change to window count, tile pitch or branch topology."""
    px = (env.get("params") or {}).get("curve_error_px")
    if px is None:
        return
    if type(px) not in (float, int) or not 0.05 <= px <= 1.0:
        plan.issues.append(
            KitIssue("KIT_PARAM", "curve_error_px must be in 0.05..1", plan.environment)
        )
        return
    cams = manifest_cameras(manifest)
    if not cams:
        return
    for part in plan.parts:
        tree = (
            part.piece in ("tree_broadleaf", "tree_conifer")
            and part.params.get("form") == "natural"
        )
        tile = (part.piece == "roof" and part.params.get("tiles") == "barrel") or (
            part.piece == "portico" and part.params.get("roof") == "tile"
        )
        if not tree and not tile and part.piece != "street_lamp":
            continue
        footprint = _footprint(part, env, cams)
        if footprint is None:
            continue
        # Generated parameters are rounded to six decimal places by kit-expand.
        error = max(0.000001, math.floor(px * footprint * 1e6 + 1e-9) / 1e6)
        if tree:
            _resample_tree(part, error)
        else:
            part.params["curve_error_m"] = error
