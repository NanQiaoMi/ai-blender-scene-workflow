"""Camera-driven detail budget: how big does each asset get on screen? (pure numpy)

Hand-assigned tiers drift: a "small" bracket that ends up 40 cm from the lens gets a box, and a
"hero" chimney 300 m away eats a day of modelling. This module projects every placement of
every asset (its own ``transform``, ``instances``, ``override_instances`` and ``scatter_systems``)
through every manifest camera at render resolution and derives what the asset needs:

* **screen share** – sqrt of its on-frame projected box area / frame height (max over cameras,
  capped at 1), so a frame-wide sliver or a thin pole does not count as a full-frame hero;
* **derived tier** – ``hero`` >= 25 %, ``mid`` 5–25 %, ``small`` 1–5 %, ``silhouette`` < 1 %;
* **metres per pixel** at its nearest on-frame point, and from that:

  - ``min_bevel_m`` – a bevel narrower than 1.5 px vanishes (and a sharper edge aliases), so
    every exposed edge needs at least this radius;
  - ``relief_geometry_min_m`` – relief deeper than 2 px reads in silhouette / parallax and must
    be modelled; shallower relief may live in the normal map;
  - ``texel_px_per_m`` – texture density for one texel per screen pixel, and ``max_tile_m``,
    the longest repeat a 1254 px texture (the gpt-image cap) may cover at that density.

Occlusion is ignored (an upper bound: the shot probe measures what is actually visible), and so
is depth of field. Works for any manifest with ``cameras`` (v2+) or a single ``camera`` (v1/v3).

Assets may declare ``"tier": "auto"``: :func:`effective_tier` then returns the derived tier
(``silhouette`` → ``small``; not seen by any camera → ``small``; no cameras at all → ``mid``).
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from typing import Any

import numpy as np

from blender_lib.camera_match import CameraParams, params_from_config, project

#: (tier, minimum share of frame height), checked in order.
TIER_THRESHOLDS: tuple[tuple[str, float], ...] = (("hero", 0.25), ("mid", 0.05), ("small", 0.01))
TIER_RANK = {"silhouette": 0, "small": 1, "mid": 2, "hero": 3}
MIN_BEVEL_PX = 1.5
RELIEF_GEOMETRY_PX = 2.0
MAX_TEXTURE_PX = 1254
DEFAULT_RESOLUTION = (1920, 1080)
DEFAULT_CLIP_START = 0.1
_MAX_SAMPLES_PER_EDGE = 17
_SAMPLE_SPACING_M = 0.5
_SCATTER_GRID = 7


# --------------------------------------------------------------------------- geometry


def euler_xyz_matrix(rotation_deg: Sequence[float]) -> np.ndarray:
    """Blender XYZ Euler (degrees) → 3x3 rotation matrix (``Rz @ Ry @ Rx``)."""
    rx, ry, rz = (math.radians(float(v)) for v in rotation_deg)
    cx, sx, cy, sy, cz, sz = (
        math.cos(rx),
        math.sin(rx),
        math.cos(ry),
        math.sin(ry),
        math.cos(rz),
        math.sin(rz),
    )
    mx = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]])
    my = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
    mz = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]])
    return mz @ my @ mx


def _dims(asset: Mapping[str, Any]) -> tuple[float, float, float]:
    d = asset.get("dimensions_m") or {}
    return (
        float(d.get("width_x", 1.0)),
        float(d.get("depth_y", 1.0)),
        float(d.get("height_z", 1.0)),
    )


def box_surface_samples(dims: Sequence[float]) -> np.ndarray:
    """Points on the surface of a bottom-centre box ``(w, d, h)`` in local metres.

    About one sample per 0.5 m (3..17 per edge) so a floor or long facade still has samples
    near the camera and across the frame.
    """
    w, d, h = (max(float(v), 1e-4) for v in dims)
    lo = np.array([-w / 2, -d / 2, 0.0])
    hi = np.array([w / 2, d / 2, h])
    n = [
        int(min(_MAX_SAMPLES_PER_EDGE, max(3, math.ceil(s / _SAMPLE_SPACING_M) + 1)))
        for s in (w, d, h)
    ]
    axes = [np.linspace(lo[i], hi[i], n[i]) for i in range(3)]
    pts = []
    for fixed in range(3):
        u, v = [i for i in range(3) if i != fixed]
        gu, gv = np.meshgrid(axes[u], axes[v], indexing="ij")
        for val in (lo[fixed], hi[fixed]):
            p = np.empty((gu.size, 3))
            p[:, fixed] = val
            p[:, u] = gu.ravel()
            p[:, v] = gv.ravel()
            pts.append(p)
    return np.unique(np.concatenate(pts), axis=0)


def to_world(
    local: np.ndarray,
    location: Sequence[float],
    rotation_deg: Sequence[float] = (0.0, 0.0, 0.0),
    scale: Sequence[float] = (1.0, 1.0, 1.0),
) -> np.ndarray:
    m = euler_xyz_matrix(rotation_deg)
    return (local * np.asarray(scale, dtype=float)) @ m.T + np.asarray(location, dtype=float)


# --------------------------------------------------------------------------- cameras


def manifest_cameras(manifest: Mapping[str, Any]) -> list[dict[str, Any]]:
    """``cameras`` (v2+) or the single ``camera`` (id ``"camera"``), each with an ``id``."""
    cams = [dict(c) for c in manifest.get("cameras") or [] if c.get("location_m")]
    if not cams and (manifest.get("camera") or {}).get("location_m"):
        cams = [{"id": "camera", **manifest["camera"]}]
    for i, c in enumerate(cams):
        c.setdefault("id", f"camera_{i}")
    return [c for c in cams if c.get("target_m")]


def _cam_setup(cam: Mapping[str, Any]) -> tuple[CameraParams, tuple[int, int], float, float]:
    params = params_from_config(dict(cam))
    res = tuple(int(v) for v in (cam.get("resolution") or DEFAULT_RESOLUTION))[:2]
    scale = params.lens_mm / 36.0 * max(res)  # px per unit of (lateral / depth)
    clip = float(cam.get("clip_start", DEFAULT_CLIP_START))
    return params, (res[0], res[1]), scale, clip


def measure_points(world: np.ndarray, cam: Mapping[str, Any]) -> dict[str, float] | None:
    """On-frame size of a point cloud seen from ``cam``; None when it is off frame / behind."""
    params, (w, h), scale, clip = _cam_setup(cam)
    px, z = project(world, params, (w, h))
    front = z > clip
    if not front.any():
        return None
    px, z = px[front], z[front]
    x0, y0 = px.min(axis=0)
    x1, y1 = px.max(axis=0)
    cx0, cy0, cx1, cy1 = max(x0, 0.0), max(y0, 0.0), min(x1, float(w)), min(y1, float(h))
    if cx1 < cx0 or cy1 < cy0 or (cx1 == cx0 and cy1 == cy0):
        return None  # projection misses the frame entirely
    # Nearest depth among samples that land on the frame; when the visible part falls between
    # samples (a floor showing as a sliver), use the sample whose projection is closest to it.
    off = np.maximum(np.maximum(-px[:, 0], px[:, 0] - w), 0.0) + np.maximum(
        np.maximum(-px[:, 1], px[:, 1] - h), 0.0
    )
    on = off <= 0.0
    near = float(z[on].min()) if on.any() else float(z[np.argmin(off)])
    bw, bh = cx1 - cx0, cy1 - cy0
    # Characteristic size: sqrt of the on-frame box area, so a frame-wide sliver or a thin pole
    # does not count as a full-frame hero; capped at the frame itself.
    size = float(min(math.sqrt(max(bw, 1.0) * max(bh, 1.0)), h))
    return {
        "screen_px": round(size, 1),
        "box_px": [round(bw, 1), round(bh, 1)],
        "share": round(size / h, 4),
        # On-frame bounding box in normalised image coords (x0, y0, x1, y1; y down).
        "box_norm": [round(cx0 / w, 4), round(cy0 / h, 4), round(cx1 / w, 4), round(cy1 / h, 4)],
        "near_m": round(near, 3),
        "m_per_px": near / scale,
    }


# --------------------------------------------------------------------------- placements


def asset_placements(manifest: Mapping[str, Any]) -> dict[str, list[dict[str, Any]]]:
    """Every fixed placement per asset id: own transform, instances, override instances."""
    out: dict[str, list[dict[str, Any]]] = {}
    for a in manifest.get("assets") or []:
        tf = a.get("transform") or {}
        out.setdefault(a["id"], []).append(
            {
                "source": a["id"],
                "location_m": tf.get("location_m", (0.0, 0.0, 0.0)),
                "rotation_deg": tf.get("rotation_deg", (0.0, 0.0, 0.0)),
                "scale": tf.get("scale", (1.0, 1.0, 1.0)),
            }
        )
    for key in ("instances", "override_instances"):
        for inst in manifest.get(key) or []:
            tf = inst.get("transform") or {}
            out.setdefault(inst["asset_id"], []).append(
                {
                    "source": inst["id"],
                    "location_m": tf.get("location_m", (0.0, 0.0, 0.0)),
                    "rotation_deg": tf.get("rotation_deg", (0.0, 0.0, 0.0)),
                    "scale": tf.get("scale", (1.0, 1.0, 1.0)),
                }
            )
    return out


def _scatter_candidates(system: Mapping[str, Any], cam: Mapping[str, Any]) -> np.ndarray:
    """Candidate scatter positions: a grid over the bounds plus the point nearest the camera."""
    lo = np.asarray(system.get("bounds_min_m", (0.0, 0.0, 0.0)), dtype=float)
    hi = np.asarray(system.get("bounds_max_m", (0.0, 0.0, 0.0)), dtype=float)
    gx, gy = np.meshgrid(
        np.linspace(lo[0], hi[0], _SCATTER_GRID), np.linspace(lo[1], hi[1], _SCATTER_GRID)
    )
    grid = np.stack([gx.ravel(), gy.ravel(), np.full(gx.size, lo[2])], axis=1)
    nearest = np.clip(np.asarray(cam["location_m"], dtype=float), lo, hi)
    nearest[2] = lo[2]
    return np.vstack([grid, nearest])


# --------------------------------------------------------------------------- budget


def derive_tier(share: float | None) -> str | None:
    if share is None:
        return None
    for tier, lo in TIER_THRESHOLDS:
        if share >= lo:
            return tier
    return "silhouette"


def _requirements(m_per_px: float) -> dict[str, float]:
    px_per_m = 1.0 / max(m_per_px, 1e-9)
    return {
        "min_bevel_m": round(MIN_BEVEL_PX * m_per_px, 4),
        "relief_geometry_min_m": round(RELIEF_GEOMETRY_PX * m_per_px, 4),
        "texel_px_per_m": round(px_per_m),
        "max_tile_m": round(MAX_TEXTURE_PX / px_per_m, 2),
    }


def asset_screen_budget(
    asset: Mapping[str, Any],
    manifest: Mapping[str, Any],
    *,
    cameras: list[dict[str, Any]] | None = None,
    placements: dict[str, list[dict[str, Any]]] | None = None,
) -> dict[str, Any]:
    """Screen-space measurements and derived requirements for one asset (max over cameras)."""
    cameras = manifest_cameras(manifest) if cameras is None else cameras
    placements = asset_placements(manifest) if placements is None else placements
    aid = asset["id"]
    local = box_surface_samples(_dims(asset))
    per_cam: dict[str, dict[str, Any]] = {}
    finest = {}
    for cam in cameras:
        views = []
        for pl in placements.get(aid, []):
            pts = to_world(local, pl["location_m"], pl["rotation_deg"], pl["scale"])
            m = measure_points(pts, cam)
            if m:
                views.append({**m, "placement": pl["source"]})
        for sysm in manifest.get("scatter_systems") or []:
            if aid not in (sysm.get("asset_ids") or []):
                continue
            s = float(max(sysm.get("scale_range") or [1.0]))
            for loc in _scatter_candidates(sysm, cam):
                m = measure_points(to_world(local, loc, scale=(s, s, s)), cam)
                if m:
                    views.append({**m, "placement": f"{sysm['id']} (scatter)"})
        if views:
            # A sliver at the frame edge may need finer detail than a whole copy far away.
            per_cam[cam["id"]] = max(views, key=lambda v: v["share"])
            finest[cam["id"]] = min(views, key=lambda v: v["m_per_px"])
    declared = str(asset.get("tier", "mid"))
    rec: dict[str, Any] = {
        "id": aid,
        "declared_tier": declared,
        "collection": asset.get("collection"),
        "cameras_seen": sorted(per_cam),
    }
    if max(_dims(asset)[:2]) > SPRAWL_M:
        rec["sprawl"] = True  # bbox-based share is an overestimate: split into instances
    if not per_cam:
        rec.update(derived_tier=None, max_share=None)
        return rec
    top_cam = max(per_cam, key=lambda c: per_cam[c]["share"])
    top = per_cam[top_cam]
    # Requirements follow the closest view (finest pixel footprint), not the biggest one.
    fine_cam = min(finest, key=lambda c: finest[c]["m_per_px"])
    rec.update(
        derived_tier=derive_tier(top["share"]),
        max_share=top["share"],
        max_screen_px=top["screen_px"],
        max_share_camera=top_cam,
        placement=top["placement"],
        nearest_camera=fine_cam,
        nearest_placement=finest[fine_cam]["placement"],
        near_m=finest[fine_cam]["near_m"],
        mm_per_px=round(finest[fine_cam]["m_per_px"] * 1000.0, 3),
        **_requirements(finest[fine_cam]["m_per_px"]),
        shares={c: v["share"] for c, v in sorted(per_cam.items())},
    )
    return rec


#: Collections whose detail is governed by silhouette / distance, not by the tier table.
NO_MISMATCH_COLLECTIONS = frozenset({"07_Horizon"})
#: Footprints longer than this are usually several objects in one asset (a row of poles, a
#: whole street): their bounding box overstates how big any one part gets on screen.
SPRAWL_M = 20.0


def mismatch(rec: Mapping[str, Any]) -> str | None:
    """``under`` / ``over`` when the declared tier disagrees with the derived one."""
    declared, derived = rec.get("declared_tier"), rec.get("derived_tier")
    if declared in ("auto", "foliage") or derived is None or declared not in TIER_RANK:
        return None
    if rec.get("collection") in NO_MISMATCH_COLLECTIONS:
        return None
    d, s = TIER_RANK[declared], TIER_RANK[derived]
    if s > d:
        return "under"
    if s < d:
        return "over"
    return None


def screen_budget_report(manifest: Mapping[str, Any]) -> dict[str, Any]:
    """Screen budget for every asset, plus declared-vs-derived tier mismatches."""
    cameras = manifest_cameras(manifest)
    placements = asset_placements(manifest)
    rows = [
        asset_screen_budget(a, manifest, cameras=cameras, placements=placements)
        for a in manifest.get("assets") or []
    ]
    for r in rows:
        r["mismatch"] = mismatch(r)
    return {
        "cameras": [c["id"] for c in cameras],
        "assets": rows,
        "under": [r["id"] for r in rows if r["mismatch"] == "under"],
        "over": [r["id"] for r in rows if r["mismatch"] == "over"],
        "unseen": [r["id"] for r in rows if cameras and r.get("derived_tier") is None],
    }


def effective_tier(asset: Mapping[str, Any], manifest: Mapping[str, Any] | None) -> str:
    """The tier budgets should use: declared, or derived from the cameras for ``"auto"``."""
    tier = str(asset.get("tier", "mid"))
    if tier != "auto":
        return tier
    if not manifest or not manifest_cameras(manifest):
        return "mid"
    derived = asset_screen_budget(asset, manifest).get("derived_tier")
    return "small" if derived in (None, "silhouette") else str(derived)
