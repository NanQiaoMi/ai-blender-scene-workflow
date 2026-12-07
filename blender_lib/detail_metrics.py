"""Pure-Python mesh detail metrics and per-tier / per-material detail budgets (no `bpy`).

Gate 3 used to accept any asset with >= 12 polygons, so assets assembled from a handful of
unbevelled cuboids passed. This module measures *how* a mesh is built rather than only how
many faces it has:

* ``box_area_ratio``   share of surface area belonging to parts that are plain boxes
                       (>= 85% of a part's area lies on its own bounding-box planes);
* ``sharp_edge_ratio`` share of feature-edge length that is a raw ~90 deg corner with no
                       chamfer/bevel/round-over (real objects almost never have these);
* ``subparts``         number of connected parts (stretchers, frames, sills, hinges...);
* per material slot    faces per m^2, used to require modelled relief on masonry/tile/roof
                       slots unless the object carries displacement.

Everything takes plain ``verts`` / ``faces`` lists so it can be unit-tested without Blender;
`blender_lib.asset_qa.audit_asset_detail_budget` and `tools/blender_detail_audit.py` feed it
real meshes.
"""

from __future__ import annotations

import copy
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

import numpy as np

from blender_lib.material_standards import GEOMETRY_GROUP_KEYWORDS, GEOMETRY_RULES, geometry_group

# --------------------------------------------------------------------------------------
# Budgets
# --------------------------------------------------------------------------------------

#: Default per-tier budgets. ``None`` disables a rule. Calibrated against the shipped
#: old-school assets (see docs/DETAIL_BUDGET.md): the box-stacked baseline fails them.
DEFAULT_TIER_BUDGETS: dict[str, dict[str, Any]] = {
    "hero": {
        "min_polys": 4000,
        "min_subparts": 12,
        "max_box_area_ratio": 0.35,
        "max_cuboid_part_ratio": 0.5,
        "max_sharp_edge_ratio": 0.25,
        "texel_density_px_per_m": 1024,
    },
    "mid": {
        "min_polys": 1200,
        "min_subparts": 6,
        "max_box_area_ratio": 0.55,
        "max_cuboid_part_ratio": 0.65,
        "max_sharp_edge_ratio": 0.4,
        "texel_density_px_per_m": 512,
    },
    "small": {
        "min_polys": 300,
        "min_subparts": 3,
        "max_box_area_ratio": 0.7,
        "max_cuboid_part_ratio": 0.8,
        "max_sharp_edge_ratio": 0.5,
        "texel_density_px_per_m": 512,
    },
    "foliage": {
        "min_polys": 600,
        "min_subparts": None,
        "max_box_area_ratio": 0.2,
        "max_cuboid_part_ratio": None,
        "max_sharp_edge_ratio": None,
        "texel_density_px_per_m": 256,
    },
}

#: Geometry groups keyed by keywords in `SLOT_*` names / material ids, and the per-group
#: rules merged on top of the tier budget. Both live in `material_standards` next to the
#: lookdev family each group belongs to; these names are kept for existing callers.
MATERIAL_FAMILY_KEYWORDS: dict[str, tuple[str, ...]] = GEOMETRY_GROUP_KEYWORDS
DEFAULT_MATERIAL_RULES: dict[str, dict[str, Any]] = GEOMETRY_RULES

# Collection-level adjustments (applied after the tier defaults and the scene `tiers` block,
# before per-asset overrides). Calibrated on vintage_old_school (see docs/DETAIL_BUDGET.md).
DEFAULT_COLLECTION_ADJUSTMENTS: dict[str, dict[str, Any]] = {
    # Walls/slabs are legitimately planar; still demand profiled/turned/arched parts.
    # Brick courses and wall slabs are cuboids by nature: masonry relief rules judge them instead.
    "01_Architecture": {"max_box_area_ratio": 0.85, "max_cuboid_part_ratio": None},
    # Foliage is judged on its own budget whatever tier it was given.
    "04_Foliage": {
        "min_polys": 300,
        "min_subparts": None,
        "max_box_area_ratio": DEFAULT_TIER_BUDGETS["foliage"]["max_box_area_ratio"],
        "max_cuboid_part_ratio": None,
        "max_sharp_edge_ratio": None,
    },
    # Seen from tens of metres: silhouette and texture matter, bevels and cuboids do not.
    # `material_rules: None` also drops the per-family relief/bevel rules.
    "07_Horizon": {
        "min_subparts": None,
        "max_box_area_ratio": None,
        "max_cuboid_part_ratio": None,
        "max_sharp_edge_ratio": None,
        "material_rules": None,
    },
}

BUDGET_KEYS = (
    "min_polys",
    "min_subparts",
    "max_box_area_ratio",
    "max_cuboid_part_ratio",
    "max_sharp_edge_ratio",
    "texel_density_px_per_m",
)


def material_family(name: str, family_map: Mapping[str, str] | None = None) -> str | None:
    """Geometry group of a slot/material (e.g. `SLOT_BRICK_RED` → masonry).

    ``family_map`` (slot → lookdev family, from `lookdev_plan.slot_families`) wins over the
    name keywords, so `SLOT_DADO_GREEN` declared `painted_wood` is judged as wood.
    """
    return geometry_group(name, family_map)


# 1 UV unit = 1 m (ARCH_GRID); a material's Mapping scale of 1/tile repeats the image every
# `tile` metres. Shared by the texel-density audit and render scripts so both read one number.
DEFAULT_TEXTURE_TILE_M = 1.0


def texture_tile_m(
    manifest: Mapping[str, Any], texture_id: str, default: float | None = DEFAULT_TEXTURE_TILE_M
) -> float | None:
    """Metres covered by one repeat of manifest texture ``texture_id``.

    Reads ``real_world_tile_m`` then ``tile_size_m``; returns ``default`` when the texture is
    unknown or declares neither.
    """
    for tex in manifest.get("textures") or []:
        if tex.get("id") == texture_id:
            tile = tex.get("real_world_tile_m") or tex.get("tile_size_m")
            return float(tile) if tile else default
    return default


def resolve_detail_budget(
    asset: Mapping[str, Any],
    manifest: Mapping[str, Any] | None = None,
    *,
    family_map: Mapping[str, str] | None = None,
    scene_dir: Path | None = None,
) -> dict[str, Any]:
    """Effective budget: tier defaults < scene `detail_budget.tiers` < collection < asset.

    Returns ``{"tier", <BUDGET_KEYS...>, "material_rules": {group: rules}, "family_map"}``.
    ``family_map`` (or ``scene_dir``, to derive it from the scene's lookdev config) makes each
    slot's declared material family pick its geometry rules instead of its name keywords.
    """
    if family_map is None and scene_dir is not None and manifest is not None:
        from blender_lib.lookdev_plan import slot_families

        family_map = slot_families(manifest, Path(scene_dir))
    tier = str(asset.get("tier", "mid"))
    screen: dict[str, Any] | None = None
    if tier == "auto":  # derive from the cameras (blender_lib/screen_budget.py)
        from blender_lib.screen_budget import (
            asset_screen_budget,
            effective_tier,
            manifest_cameras,
        )

        tier = effective_tier(asset, manifest)
        if manifest and manifest_cameras(manifest):
            screen = asset_screen_budget(asset, manifest)
    budget: dict[str, Any] = dict(DEFAULT_TIER_BUDGETS.get(tier, DEFAULT_TIER_BUDGETS["mid"]))
    rules = copy.deepcopy(DEFAULT_MATERIAL_RULES)
    scene_cfg = (manifest or {}).get("detail_budget") or {}
    budget.update((scene_cfg.get("tiers") or {}).get(tier) or {})
    coll_adj = dict(DEFAULT_COLLECTION_ADJUSTMENTS.get(str(asset.get("collection", "")), {}))
    drop_rules = "material_rules" in coll_adj and coll_adj.pop("material_rules") is None
    budget.update(coll_adj)
    if drop_rules:
        rules = {}
    else:
        for fam, extra in (scene_cfg.get("materials") or {}).items():
            rules.setdefault(fam, {}).update(extra)
    override = asset.get("detail_budget") or {}
    budget.update({k: v for k, v in override.items() if k in BUDGET_KEYS})
    for fam, extra in (override.get("materials") or {}).items():
        rules.setdefault(fam, {}).update(extra)
    if screen and screen.get("texel_px_per_m") and "texel_density_px_per_m" not in override:
        # One texel per screen pixel at the closest view, capped so a lens-hugging asset does
        # not demand more than a 1254 px texture over 0.5 m.
        budget["texel_density_px_per_m"] = min(int(screen["texel_px_per_m"]), 2 * 1254)
    budget["tier"] = tier
    if str(asset.get("tier")) == "auto":
        budget["tier_source"] = "auto"
        if screen and screen.get("min_bevel_m") is not None:
            budget["min_bevel_m"] = screen["min_bevel_m"]
            budget["relief_geometry_min_m"] = screen["relief_geometry_min_m"]
    budget["material_rules"] = rules
    budget["family_map"] = dict(family_map or {})
    return budget


# --------------------------------------------------------------------------------------
# Mesh metrics
# --------------------------------------------------------------------------------------


class _FaceTable:
    """Faces grouped by vertex count so every per-face computation is vectorised."""

    def __init__(self, v: np.ndarray, faces: Sequence[Sequence[int]]) -> None:
        self.n = len(faces)
        self.groups: list[tuple[np.ndarray, np.ndarray]] = []  # (face ids, vertex index array)
        by_len: dict[int, list[int]] = {}
        for i, f in enumerate(faces):
            by_len.setdefault(len(f), []).append(i)
        for k, ids in by_len.items():
            idx = np.asarray([faces[i] for i in ids], dtype=np.int64).reshape(len(ids), k)
            self.groups.append((np.asarray(ids, dtype=np.int64), idx))
        self.areas = np.zeros(self.n)
        self.normals = np.zeros((self.n, 3))
        for ids, idx in self.groups:
            p = v[idx]  # (m, k, 3)
            acc = np.zeros((len(ids), 3))
            for j in range(1, idx.shape[1] - 1):
                acc += np.cross(p[:, j] - p[:, 0], p[:, j + 1] - p[:, 0])
            norm = np.linalg.norm(acc, axis=1)
            self.areas[ids] = 0.5 * norm
            safe = np.where(norm > 1e-15, norm, 1.0)
            self.normals[ids] = np.where(norm[:, None] > 1e-15, acc / safe[:, None], 0.0)

    def edges(self) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """All directed face edges as (a, b, face_id) arrays."""
        a_all, b_all, f_all = [], [], []
        for ids, idx in self.groups:
            k = idx.shape[1]
            a_all.append(idx.reshape(-1))
            b_all.append(np.roll(idx, -1, axis=1).reshape(-1))
            f_all.append(np.repeat(ids, k))
        return np.concatenate(a_all), np.concatenate(b_all), np.concatenate(f_all)


def _components(n_verts: int, a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """Connected-component label per vertex (vectorised pointer jumping)."""
    label = np.arange(n_verts, dtype=np.int64)
    while True:
        la, lb = label[a], label[b]
        m = np.minimum(la, lb)
        new = label.copy()
        np.minimum.at(new, a, m)
        np.minimum.at(new, b, m)
        new = new[new]  # pointer jumping
        if np.array_equal(new, label):
            return label
        label = new


def _box_fraction_per_part(
    v: np.ndarray,
    table: _FaceTable,
    face_part: np.ndarray,
    vert_part: np.ndarray,
    n_parts: int,
    frames_per_part: np.ndarray,
) -> tuple[np.ndarray, np.ndarray]:
    """For every part and candidate frame: share of area lying on the part's bbox planes, and
    "fill" = part area / bbox surface area (1.0 for a solid box, low for frames and rings).

    ``frames_per_part``: (n_parts, F, 3, 3) orthonormal frames. Returns two (n_parts, F) arrays.
    """
    n_frames = frames_per_part.shape[1]
    out = np.zeros((n_parts, n_frames))
    fill = np.zeros((n_parts, n_frames))
    total = np.bincount(face_part, weights=table.areas, minlength=n_parts)
    for fr in range(n_frames):
        axes = frames_per_part[vert_part, fr]  # (nv, 3, 3)
        proj = np.einsum("vij,vj->vi", axes, v)  # (nv, 3)
        lo = np.full((n_parts, 3), np.inf)
        hi = np.full((n_parts, 3), -np.inf)
        np.minimum.at(lo, vert_part, proj)
        np.maximum.at(hi, vert_part, proj)
        ext = np.where(np.isfinite(hi - lo), hi - lo, 0.0)
        # Per-axis tolerance: 1% of the longest side, but never more than 5% of this axis, so a
        # long thin cylinder (rail, spindle) is not mistaken for a square bar.
        eps = np.maximum(1e-4, np.minimum(0.01 * ext.max(axis=1)[:, None], 0.05 * ext))
        on_area = np.zeros(n_parts)
        for ids, idx in table.groups:
            part = face_part[ids]
            q = proj[idx]  # (m, k, 3)
            e = eps[part][:, None, :]  # (m, 1, 3)
            on_lo = np.all(np.abs(q - lo[part][:, None, :]) <= e, axis=1)
            on_hi = np.all(np.abs(q - hi[part][:, None, :]) <= e, axis=1)
            on = np.any(on_lo | on_hi, axis=1)
            np.add.at(on_area, part[on], table.areas[ids][on])
        out[:, fr] = np.where(total > 0, on_area / np.where(total > 0, total, 1.0), 0.0)
        bbox_area = 2.0 * (ext[:, 0] * ext[:, 1] + ext[:, 1] * ext[:, 2] + ext[:, 2] * ext[:, 0])
        fill[:, fr] = np.where(bbox_area > 0, total / np.where(bbox_area > 0, bbox_area, 1.0), 0.0)
    return out, fill


def _part_frames(v: np.ndarray, vert_part: np.ndarray, n_parts: int) -> np.ndarray:
    """Identity frame plus a PCA frame per part (catches rotated boxes)."""
    frames = np.zeros((n_parts, 2, 3, 3))
    frames[:, 0] = np.eye(3)
    cnt = np.bincount(vert_part, minlength=n_parts).astype(float)
    mean = np.zeros((n_parts, 3))
    np.add.at(mean, vert_part, v)
    mean /= np.maximum(cnt, 1.0)[:, None]
    d = v - mean[vert_part]
    cov = np.zeros((n_parts, 3, 3))
    np.add.at(cov, vert_part, d[:, :, None] * d[:, None, :])
    _, vecs = np.linalg.eigh(cov)  # columns are eigenvectors
    frames[:, 1] = np.transpose(vecs, (0, 2, 1))
    return frames


def _edge_dihedrals(v: np.ndarray, table: _FaceTable) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Length, dihedral angle (deg) and the two faces of every manifold (2-face) edge."""
    a, b, f = table.edges()
    lo, hi = np.minimum(a, b), np.maximum(a, b)
    key = lo * (int(max(len(v), 1)) + 1) + hi
    order = np.argsort(key, kind="stable")
    key_s, f_s, lo_s, hi_s = key[order], f[order], lo[order], hi[order]
    uniq, start, counts = np.unique(key_s, return_index=True, return_counts=True)
    two = start[counts == 2]
    f0, f1 = f_s[two], f_s[two + 1]
    cos = np.clip(np.einsum("ij,ij->i", table.normals[f0], table.normals[f1]), -1.0, 1.0)
    angles = np.degrees(np.arccos(cos))
    lengths = np.linalg.norm(v[lo_s[two]] - v[hi_s[two]], axis=1)
    return lengths, angles, np.stack([f0, f1], axis=1)


def compute_mesh_detail_metrics(
    verts: Sequence[Sequence[float]],
    faces: Sequence[Sequence[int]],
    *,
    face_materials: Sequence[str] | None = None,
    family_map: Mapping[str, str] | None = None,
    min_part_area_m2: float = 1e-4,
) -> dict[str, Any]:
    """Measure construction detail of a mesh given in meters.

    ``face_materials`` (one slot/material name per face) enables per-family metrics;
    ``family_map`` (slot → lookdev family) decides each slot's geometry group.
    """
    v = np.asarray(verts, dtype=float).reshape(-1, 3)
    faces = [tuple(int(i) for i in f) for f in faces if len(f) >= 3]
    if not faces:
        return {
            "polys": 0,
            "area_m2": 0.0,
            "subparts": 0,
            "box_parts": 0,
            "box_area_ratio": 0.0,
            "cuboid_parts": 0,
            "cuboid_part_ratio": 0.0,
            "sharp_edge_ratio": 0.0,
            "families": {},
        }
    table = _FaceTable(v, faces)
    areas = table.areas
    total_area = float(areas.sum())
    ea, eb, _ = table.edges()
    vlabel = _components(len(v), ea, eb)
    first_vert = np.asarray([f[0] for f in faces], dtype=np.int64)
    used, vert_part_all = np.unique(vlabel, return_inverse=True)
    n_parts = len(used)
    face_part = vert_part_all[first_vert]
    part_area = np.bincount(face_part, weights=areas, minlength=n_parts)
    part_faces = np.bincount(face_part, minlength=n_parts)
    real = part_area >= min_part_area_m2

    box_frac, fill = _box_fraction_per_part(
        v, table, face_part, vert_part_all, n_parts, _part_frames(v, vert_part_all, n_parts)
    )
    best = box_frac.argmax(axis=1)
    best_fill = fill[np.arange(n_parts), best]
    # Genus per part, g = (2 - (V - E + F) - boundary_loops) / 2: 0 for a box (closed, open
    # sleeve or unwelded poles alike), >= 1 once the part has a hole through it (frame, ring).
    nv1 = len(v) + 1
    ukey, ucount = np.unique(np.minimum(ea, eb) * nv1 + np.maximum(ea, eb), return_counts=True)
    part_edges = np.bincount(vert_part_all[ukey // nv1], minlength=n_parts)
    part_verts = np.bincount(vert_part_all, minlength=n_parts)
    euler = part_verts - part_edges + part_faces
    bkey = ukey[ucount == 1]
    loops = np.zeros(n_parts, dtype=np.int64)
    if len(bkey):
        bl, bh = bkey // nv1, bkey % nv1
        blabel = _components(len(v), bl, bh)
        roots = np.unique(blabel[np.concatenate([bl, bh])])
        loops = np.bincount(vert_part_all[roots], minlength=n_parts)
    genus = (2 - euler - loops) / 2.0
    # Frames, rings and lattices also lie on their bbox planes but are not solid blocks.
    is_cuboid = (
        real
        & (part_faces >= 4)
        & (genus < 0.5)
        & (box_frac.max(axis=1) >= 0.85)
        & (best_fill >= 0.5)
    )

    lengths, angles, pairs = _edge_dihedrals(v, table)
    feature = angles > 30.0
    sharp = angles > 75.0
    # A cuboid is "raw" when most of its feature-edge length is an unbevelled 90 deg corner.
    edge_part = face_part[pairs[:, 0]] if len(pairs) else np.zeros(0, np.int64)
    part_feat = np.bincount(edge_part[feature], weights=lengths[feature], minlength=n_parts)
    part_sharp = np.bincount(edge_part[sharp], weights=lengths[sharp], minlength=n_parts)
    # No feature edge at all = every corner is rounded finer than 30 deg steps: not raw.
    safe_feat = np.where(part_feat > 0, part_feat, 1.0)
    part_sharp_ratio = np.where(part_feat > 0, part_sharp / safe_feat, 0.0)
    is_box = is_cuboid & (part_sharp_ratio > 0.5)
    subparts = int(real.sum())
    box_parts = int(is_box.sum())
    box_area = float(part_area[is_box].sum())
    cuboid_parts = int(is_cuboid.sum())
    feat_len = float(lengths[feature].sum()) if lengths.size else 0.0
    sharp_ratio = float(lengths[sharp].sum()) / feat_len if feat_len > 0 else 0.0

    families: dict[str, dict[str, float]] = {}
    if face_materials is not None:
        fam_names = np.asarray([material_family(m, family_map) or "other" for m in face_materials])
        for fam in sorted(set(fam_names.tolist())):
            in_fam = fam_names == fam
            fam_area = float(areas[in_fam].sum())
            n_faces = int(in_fam.sum())
            mask = in_fam[pairs[:, 0]] & in_fam[pairs[:, 1]] if len(pairs) else np.zeros(0, bool)
            f_feat = float(lengths[feature & mask].sum()) if mask.size else 0.0
            f_sharp = float(lengths[sharp & mask].sum()) if mask.size else 0.0
            families[fam] = {
                "faces": n_faces,
                "area_m2": round(fam_area, 4),
                "faces_per_m2": round(n_faces / fam_area, 3) if fam_area > 0 else 0.0,
                "sharp_edge_ratio": round(f_sharp / f_feat, 4) if f_feat > 0 else 0.0,
            }

    return {
        "polys": len(faces),
        "area_m2": round(total_area, 4),
        "subparts": subparts,
        "box_parts": box_parts,
        "box_area_ratio": round(box_area / total_area, 4) if total_area > 0 else 0.0,
        "cuboid_parts": cuboid_parts,
        "cuboid_part_ratio": round(cuboid_parts / subparts, 4) if subparts else 0.0,
        "sharp_edge_ratio": round(sharp_ratio, 4),
        "families": families,
    }


# --------------------------------------------------------------------------------------
# Evaluation
# --------------------------------------------------------------------------------------


def evaluate_detail_budget(
    metrics: Mapping[str, Any],
    budget: Mapping[str, Any],
    *,
    has_displacement: bool = False,
    label: str = "asset",
) -> list[str]:
    """Return `DETAIL_*` findings for ``metrics`` against a resolved ``budget``."""
    issues: list[str] = []
    tier = budget.get("tier", "?")

    def limit(key: str) -> Any:
        return budget.get(key)

    if limit("min_polys") is not None and metrics["polys"] < int(limit("min_polys")):
        issues.append(
            f"DETAIL_LOW_POLY[{label}]: {metrics['polys']} polys < {limit('min_polys')} "
            f"({tier} budget); model the secondary forms the reference shows"
        )
    if limit("min_subparts") is not None and metrics["subparts"] < int(limit("min_subparts")):
        issues.append(
            f"DETAIL_FEW_SUBPARTS[{label}]: {metrics['subparts']} parts < "
            f"{limit('min_subparts')} ({tier}); add frames, rails, trims, fixings, hardware"
        )
    if limit("max_box_area_ratio") is not None and metrics["box_area_ratio"] > float(
        limit("max_box_area_ratio")
    ):
        issues.append(
            f"DETAIL_BOX_ASSEMBLY[{label}]: {metrics['box_area_ratio'] * 100:.0f}% of the "
            f"surface is raw unbevelled cuboids ({metrics['box_parts']}/{metrics['subparts']} "
            f"parts) > {float(limit('max_box_area_ratio')) * 100:.0f}%; bevel them or replace "
            "with profiled, tapered, turned or swept parts"
        )
    cub_lim = limit("max_cuboid_part_ratio")
    if cub_lim is not None and metrics.get("cuboid_part_ratio", 0.0) > float(cub_lim):
        issues.append(
            f"DETAIL_CUBOID_PARTS[{label}]: {metrics['cuboid_parts']}/{metrics['subparts']} parts "
            f"are cuboids (bevelled or not) > {float(cub_lim) * 100:.0f}%; "
            "taper legs, turn rails, sweep moulding profiles, add real hardware"
        )
    if limit("max_sharp_edge_ratio") is not None and metrics["sharp_edge_ratio"] > float(
        limit("max_sharp_edge_ratio")
    ):
        issues.append(
            f"DETAIL_HARD_EDGES[{label}]: {metrics['sharp_edge_ratio'] * 100:.0f}% of feature "
            f"edges are raw 90 deg corners > {float(limit('max_sharp_edge_ratio')) * 100:.0f}%; "
            "bevel/chamfer edges so they catch light"
        )

    rules = budget.get("material_rules") or {}
    for fam, fm in (metrics.get("families") or {}).items():
        rule = rules.get(fam) or {}
        if fm["area_m2"] < 0.05:
            continue
        min_density = rule.get("min_faces_per_m2")
        if (
            min_density is not None
            and fm["faces_per_m2"] < float(min_density)
            and not (has_displacement and rule.get("displacement_satisfies", False))
        ):
            issues.append(
                f"DETAIL_FLAT_{fam.upper()}[{label}]: {fm['faces_per_m2']:.1f} faces/m^2 < "
                f"{float(min_density):.1f} and no displacement; model courses/joints or add a "
                "displacement/geometry-nodes relief"
            )
        max_sharp = rule.get("max_sharp_edge_ratio")
        if max_sharp is not None and fm["sharp_edge_ratio"] > float(max_sharp):
            issues.append(
                f"DETAIL_HARD_EDGES_{fam.upper()}[{label}]: {fm['sharp_edge_ratio'] * 100:.0f}% "
                f"of {fam} feature edges are unbevelled > {float(max_sharp) * 100:.0f}%"
            )
    return issues
