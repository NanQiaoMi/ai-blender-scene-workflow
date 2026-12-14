"""E1 measurable feature checklist: does the built mesh have what the reference shows?

`breakdown.features[]` on a manifest asset lists features read from the reference (the shot
reference image or the asset's reference pack): how many piers, whether the roof is hipped,
how many steps, how deep the facade relief is. Each one is *measured* on the built geometry,
so an asset no longer "passes" a parts check with nothing to check (before E1, 78 asset-loop
ledgers had no target at all).

Pure numpy, safe to import inside Blender: `tools/blender_asset_views.py` evaluates the
features on the full world-space mesh and writes the rows into ``measure.json``;
`tools/asset_loop.py` turns failed rows into fixes and the verdict.

Feature kinds (asset frame: metres, +Z up, front faces -Y)::

    count        connected parts whose size matches `dims_m` ({"x": [lo, hi], ...});
                 `free_xy` accepts the X/Y extents swapped (piers on side walls);
                 `shape` "square" / "round" tells a box-section pier from a column;
                 `size_m` [lo, hi] bounds the largest extent, any orientation (leaves)
    levels       distinct up-facing horizontal levels (treads, landings, floors) with at
                 least `min_area_m2` and `min_span_m` across
    roof_planes  horizontal directions (+x/-x/+y/-y) that carry at least `min_share` of the
                 sloped area: hip roof = 4, gable = 2, shed = 1
    relief       faces looking towards `side`: depth range (p5..p95 of their plane positions)
                 and the area share off the main plane; a flat wall with punched openings
                 has almost none
    bbox         extent of the selected faces per axis

Every kind takes an optional `where` (face centroid / part centre filter: `x_m`, `y_m`,
`z_m` ranges, `family` = material family, `slot` = slot-name substring) and an `expect`
block. `count` / `levels` / `roof_planes` expect ``{"min": n, "max": m}``; `relief` expects
``{"depth_min_m": d, "off_plane_min": s}``; `bbox` expects ``{"x": [lo, hi], ...}``.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping, Sequence
from typing import Any

import numpy as np

KINDS = ("count", "levels", "roof_planes", "relief", "bbox")
AXES = {"x": 0, "y": 1, "z": 2}
SIDES = {"+x": (0, 1.0), "-x": (0, -1.0), "+y": (1, 1.0), "-y": (1, -1.0)}
FLAT_NZ = 0.97  # |n.z| at or above: horizontal face
WALL_NZ = 0.25  # |n.z| at or below: vertical face
FACING = 0.9  # n . side direction at or above: the face looks that way
AXIAL = 0.906  # cos 25 deg: a vertical face this close to +-X / +-Y counts as square-cut
SHAPES = {"square": (0.75, 1.01), "round": (0.0, 0.6)}


def features_hash(features: Sequence[Mapping[str, Any]] | None) -> str:
    """Short hash of the feature list, so a re-score can tell the measure is stale."""
    blob = json.dumps(list(features or []), sort_keys=True, ensure_ascii=False)
    return hashlib.sha1(blob.encode("utf-8")).hexdigest()[:10]


# --------------------------------------------------------------------------- geometry


class MeshFaces:
    """Per-face area, unit normal, centroid, family and slot of a triangle/ngon soup."""

    def __init__(
        self,
        verts: Sequence[Sequence[float]],
        faces: Sequence[Sequence[int]],
        face_materials: Sequence[str] | None = None,
        family_map: Mapping[str, str] | None = None,
    ) -> None:
        self.v = np.asarray(verts, dtype=float).reshape(-1, 3)
        self.faces = [tuple(int(i) for i in f) for f in faces if len(f) >= 3]
        n = len(self.faces)
        self.area = np.zeros(n)
        self.normal = np.zeros((n, 3))
        self.centroid = np.zeros((n, 3))
        by_len: dict[int, list[int]] = {}
        for k, f in enumerate(self.faces):
            by_len.setdefault(len(f), []).append(k)
        for ks in by_len.values():
            idx = np.array([self.faces[k] for k in ks], dtype=np.int64)
            p = self.v[idx]  # (m, size, 3)
            q = np.roll(p, -1, axis=1)
            # Newell normal: robust for ngons
            nv = np.stack(
                [
                    np.sum((p[..., 1] - q[..., 1]) * (p[..., 2] + q[..., 2]), axis=1),
                    np.sum((p[..., 2] - q[..., 2]) * (p[..., 0] + q[..., 0]), axis=1),
                    np.sum((p[..., 0] - q[..., 0]) * (p[..., 1] + q[..., 1]), axis=1),
                ],
                axis=1,
            )
            ln = np.linalg.norm(nv, axis=1)
            self.area[ks] = 0.5 * ln
            safe = np.where(ln > 0, ln, 1.0)[:, None]
            self.normal[ks] = np.where(ln[:, None] > 0, nv / safe, 0.0)
            self.centroid[ks] = p.mean(axis=1)
        mats = list(face_materials or [""] * n)
        mats += [""] * (n - len(mats))
        self.slot = np.array([str(m) for m in mats[:n]], dtype=object)
        fam = family_map or {}
        self.family = np.array([str(fam.get(m, "")) for m in self.slot], dtype=object)

    def select(self, where: Mapping[str, Any] | None) -> np.ndarray:
        """Boolean mask of faces whose centroid / material match `where`."""
        mask = self.area > 0
        for key, axis in (("x_m", 0), ("y_m", 1), ("z_m", 2)):
            rng = (where or {}).get(key)
            if rng:
                c = self.centroid[:, axis]
                mask &= (c >= float(rng[0])) & (c <= float(rng[1]))
        fam = (where or {}).get("family")
        if fam:
            mask &= self.family == str(fam)
        slot = (where or {}).get("slot")
        if slot:
            mask &= np.array([str(slot).lower() in s.lower() for s in self.slot], dtype=bool)
        return mask

    def parts(self, mask: np.ndarray) -> list[dict[str, Any]]:
        """Connected parts (shared vertices) among the selected faces: bbox + ``square`` =
        share of the part's vertical area facing +-X / +-Y within ~25 deg (box-section pier
        ~1.0, round column ~0.3)."""
        ids = np.nonzero(mask)[0]
        if not len(ids):
            return []
        parent: dict[int, int] = {}

        def find(i: int) -> int:
            parent.setdefault(i, i)
            root = i
            while parent[root] != root:
                root = parent[root]
            while parent[i] != root:
                parent[i], i = root, parent[i]
            return root

        for k in ids:
            f = self.faces[k]
            r0 = find(f[0])
            for j in f[1:]:
                rj = find(j)
                if rj != r0:
                    parent[rj] = r0
        groups: dict[int, list[int]] = {}
        for k in ids:
            groups.setdefault(find(self.faces[k][0]), []).append(k)
        out = []
        for members in groups.values():
            vids = sorted({i for k in members for i in self.faces[k]})
            pts = self.v[vids]
            lo, hi = pts.min(axis=0), pts.max(axis=0)
            fk = np.asarray(members)
            n = self.normal[fk]
            vert = np.abs(n[:, 2]) <= WALL_NZ
            va = float(self.area[fk][vert].sum())
            axial = vert & (np.maximum(np.abs(n[:, 0]), np.abs(n[:, 1])) >= AXIAL)
            out.append(
                {
                    "min": [round(float(c), 4) for c in lo],
                    "max": [round(float(c), 4) for c in hi],
                    "dims": [round(float(c), 4) for c in hi - lo],
                    "square": round(float(self.area[fk][axial].sum()) / va, 3) if va else 0.0,
                }
            )
        return out


# --------------------------------------------------------------------------- measures


def _in(value: float, rng: Sequence[float] | None) -> bool:
    return rng is None or float(rng[0]) <= value <= float(rng[1])


def _dims_ok(dims: Sequence[float], want: Mapping[str, Sequence[float]], free_xy: bool) -> bool:
    x, y, z = (float(d) for d in dims)
    straight = _in(x, want.get("x")) and _in(y, want.get("y")) and _in(z, want.get("z"))
    if straight or not free_xy:
        return straight
    return _in(y, want.get("x")) and _in(x, want.get("y")) and _in(z, want.get("z"))


def measure_count(mesh: MeshFaces, feat: Mapping[str, Any]) -> dict[str, Any]:
    want = feat.get("dims_m") or {}
    parts = mesh.parts(mesh.select(feat.get("where")))
    size = feat.get("size_m")
    sized = [
        p
        for p in parts
        if _dims_ok(p["dims"], want, bool(feat.get("free_xy"))) and _in(float(max(p["dims"])), size)
    ]
    shape = feat.get("shape")
    lo, hi = SHAPES.get(str(shape), (0.0, 1.01))
    hits = [p for p in sized if lo <= p["square"] < hi]
    out: dict[str, Any] = {
        "value": len(hits),
        "candidates": len(parts),
        "examples": [p["dims"] for p in hits[:3]],
    }
    if shape:
        out["right_size_wrong_shape"] = len(sized) - len(hits)
    if not hits:  # the nearest misses say what to change

        def miss(p: dict[str, Any]) -> float:
            d = 0.0
            for ax, i in AXES.items():
                rng = want.get(ax)
                if rng:
                    v = float(p["dims"][i])
                    d += max(0.0, float(rng[0]) - v, v - float(rng[1])) / max(float(rng[1]), 1e-3)
            return d

        out["nearest"] = [p["dims"] for p in sorted(parts, key=miss)[:3]]
    return out


def measure_levels(mesh: MeshFaces, feat: Mapping[str, Any]) -> dict[str, Any]:
    min_area = float(feat.get("min_area_m2", 0.2))
    min_span = float(feat.get("min_span_m", 0.0))
    merge = float(feat.get("merge_m", 0.03))
    mask = mesh.select(feat.get("where")) & (mesh.normal[:, 2] >= FLAT_NZ)
    ids = np.nonzero(mask)[0]
    if not len(ids):
        return {"value": 0, "heights": [], "rises": []}
    order = ids[np.argsort(mesh.centroid[ids, 2])]
    levels: list[dict[str, Any]] = []
    for k in order:
        z = float(mesh.centroid[k, 2])
        pts = mesh.v[list(mesh.faces[k])]
        if levels and z - levels[-1]["z_top"] <= merge:
            lv = levels[-1]
            lv["z_top"] = z
            lv["area"] += float(mesh.area[k])
            lv["lo"] = np.minimum(lv["lo"], pts.min(axis=0))
            lv["hi"] = np.maximum(lv["hi"], pts.max(axis=0))
        else:
            levels.append(
                {
                    "z": z,
                    "z_top": z,
                    "area": float(mesh.area[k]),
                    "lo": pts.min(axis=0),
                    "hi": pts.max(axis=0),
                }
            )
    kept = [
        lv
        for lv in levels
        if lv["area"] >= min_area and float(max((lv["hi"] - lv["lo"])[:2])) >= min_span
    ]
    zs = [round(lv["z"], 3) for lv in kept]
    rises = [round(b - a, 3) for a, b in zip(zs, zs[1:], strict=False)]
    return {"value": len(kept), "heights": zs[:80], "rises": rises[:80]}


def measure_roof_planes(mesh: MeshFaces, feat: Mapping[str, Any]) -> dict[str, Any]:
    min_share = float(feat.get("min_share", 0.08))
    nz = mesh.normal[:, 2]
    mask = mesh.select(feat.get("where")) & (nz > WALL_NZ) & (nz < FLAT_NZ)
    total = float(mesh.area[mask].sum())
    shares: dict[str, float] = {}
    if total > 0:
        n = mesh.normal[mask]
        a = mesh.area[mask]
        for name, (axis, sign) in SIDES.items():
            other = 1 - axis
            # dominant horizontal direction of the slope
            sel = (np.sign(n[:, axis]) == sign) & (np.abs(n[:, axis]) >= np.abs(n[:, other]))
            shares[name] = round(float(a[sel].sum()) / total, 4)
    planes = sorted(k for k, s in shares.items() if s >= min_share)
    return {"value": len(planes), "directions": planes, "shares": shares, "sloped_m2": total}


def measure_relief(mesh: MeshFaces, feat: Mapping[str, Any]) -> dict[str, Any]:
    side = str(feat.get("side", "-y"))
    axis, sign = SIDES[side]
    tol = float(feat.get("plane_tol_m", 0.02))
    facing = mesh.normal[:, axis] * sign >= FACING
    mask = mesh.select(feat.get("where")) & facing & (np.abs(mesh.normal[:, 2]) <= WALL_NZ)
    a = mesh.area[mask]
    if not len(a) or float(a.sum()) <= 0:
        return {"value": 0.0, "depth_m": 0.0, "off_plane": 0.0, "facing_m2": 0.0}
    # position along the outward direction: larger = further out
    pos = mesh.centroid[mask, axis] * sign
    order = np.argsort(pos)
    cum = np.cumsum(a[order]) / float(a.sum())
    p5 = float(pos[order][np.searchsorted(cum, 0.05)])
    p95 = float(pos[order][min(len(cum) - 1, np.searchsorted(cum, 0.95))])
    # the main plane = the 2 cm bin with the most area
    bins = np.round(pos / tol).astype(int)
    uniq, inv = np.unique(bins, return_inverse=True)
    per = np.bincount(inv, weights=a)
    main = uniq[int(np.argmax(per))]
    off = float(a[np.abs(bins - main) > 1].sum()) / float(a.sum())
    return {
        "value": round(p95 - p5, 4),
        "depth_m": round(p95 - p5, 4),
        "off_plane": round(off, 4),
        "facing_m2": round(float(a.sum()), 3),
    }


def measure_bbox(mesh: MeshFaces, feat: Mapping[str, Any]) -> dict[str, Any]:
    mask = mesh.select(feat.get("where"))
    ids = np.nonzero(mask)[0]
    if not len(ids):
        return {"value": None, "dims": [0.0, 0.0, 0.0]}
    vids = sorted({i for k in ids for i in mesh.faces[k]})
    pts = mesh.v[vids]
    dims = [round(float(c), 4) for c in pts.max(axis=0) - pts.min(axis=0)]
    return {"value": dims, "dims": dims}


MEASURES = {
    "count": measure_count,
    "levels": measure_levels,
    "roof_planes": measure_roof_planes,
    "relief": measure_relief,
    "bbox": measure_bbox,
}


# --------------------------------------------------------------------------- judging


def _judge(kind: str, measured: Mapping[str, Any], expect: Mapping[str, Any]) -> tuple[bool, str]:
    """(ok, fix direction) for one measured feature."""
    if kind in ("count", "levels", "roof_planes"):
        v = int(measured.get("value") or 0)
        lo, hi = expect.get("min"), expect.get("max")
        if lo is not None and v < int(lo):
            return False, f"add {int(lo) - v} more (have {v}, need {lo}..{hi if hi else 'any'})"
        if hi is not None and v > int(hi):
            return False, f"remove {v - int(hi)} (have {v}, need {lo}..{hi})"
        return True, ""
    if kind == "relief":
        need_d = float(expect.get("depth_min_m", 0.0))
        need_o = float(expect.get("off_plane_min", 0.0))
        d, o = float(measured.get("depth_m") or 0), float(measured.get("off_plane") or 0)
        bad = []
        if d < need_d:
            bad.append(f"relief depth {d:.2f} m < {need_d:.2f} m (project piers / recess openings)")
        if o < need_o:
            bad.append(
                f"only {o * 100:.0f}% of the facade is off the main plane (< {need_o * 100:.0f}%)"
            )
        return not bad, "; ".join(bad)
    if kind == "bbox":
        dims = measured.get("dims") or [0.0, 0.0, 0.0]
        bad = []
        for ax, i in AXES.items():
            rng = expect.get(ax)
            if rng and not _in(float(dims[i]), rng):
                verb = "grow" if float(dims[i]) < float(rng[0]) else "shrink"
                bad.append(f"{verb} {ax} to {rng[0]}..{rng[1]} m (have {dims[i]:.2f})")
        return not bad, "; ".join(bad)
    return False, f"unknown kind {kind!r}"


def validate_features(features: Sequence[Mapping[str, Any]] | None) -> list[str]:
    """Problems with a feature list (unknown kind, missing expect, bad side)."""
    errs = []
    seen: set[str] = set()
    for i, f in enumerate(features or []):
        name = str(f.get("name") or f"#{i}")
        if name in seen:
            errs.append(f"{name}: duplicate feature name")
        seen.add(name)
        kind = f.get("kind")
        if kind not in KINDS:
            errs.append(f"{name}: kind must be one of {', '.join(KINDS)}")
            continue
        if not f.get("expect"):
            errs.append(f"{name}: missing expect")
        if kind == "count" and not (f.get("dims_m") or f.get("size_m")):
            errs.append(f"{name}: count needs dims_m or size_m")
        if kind == "count" and f.get("shape") and f["shape"] not in SHAPES:
            errs.append(f"{name}: shape must be one of {', '.join(SHAPES)}")
        if kind == "relief" and str(f.get("side", "-y")) not in SIDES:
            errs.append(f"{name}: side must be one of {', '.join(SIDES)}")
    return errs


def check_features(
    features: Sequence[Mapping[str, Any]] | None,
    verts: Sequence[Sequence[float]],
    faces: Sequence[Sequence[int]],
    face_materials: Sequence[str] | None = None,
    family_map: Mapping[str, str] | None = None,
) -> list[dict[str, Any]]:
    """Measure and judge every feature: ``{name, kind, priority, ok, measured, expect, fix}``."""
    if not features:
        return []
    mesh = MeshFaces(verts, faces, face_materials, family_map)
    rows = []
    for f in features:
        kind = str(f.get("kind"))
        if kind not in MEASURES:
            rows.append({"name": f.get("name"), "kind": kind, "ok": False, "fix": "unknown kind"})
            continue
        measured = MEASURES[kind](mesh, f)
        ok, fix = _judge(kind, measured, f.get("expect") or {})
        rows.append(
            {
                "name": f.get("name"),
                "kind": kind,
                "priority": f.get("priority", "P1"),
                "ok": ok,
                "measured": measured,
                "expect": dict(f.get("expect") or {}),
                "fix": fix,
            }
        )
    return rows
