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

v3 (D1) adds construction metrics that the box-world baseline cannot fake:

* ``cuboid_area_ratio`` block share by *area* (spokes can no longer dilute big blocks);
* ``bevel_profile``     crisp-edge share at real bevel widths, judged against the 1.5 px
                        ``min_bevel_m`` of the closest camera;
* ``plain_area_ratio``  big unbroken vertical panels (openings/relief break them);
* ``silhouette``        front/side outline complexity (1.0 = a rectangle);
* ``part_size_spread`` / ``non_orthogonal_ratio`` and per-family units, plainness, blobs and
  single-sided sheets, with relief rules waived when the relief is under 2 px on screen.

Standalone builds fail on findings by default (`detail_audit_strict`).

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

from blender_lib.exposure import exposed_face_fraction
from blender_lib.material_standards import (
    GEOMETRY_GROUP_KEYWORDS,
    GEOMETRY_RULES,
    geometry_group,
    geometry_rules_for_tier,
)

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
        "max_cuboid_area_ratio": 0.85,
        "max_crisp_edge_ratio": 0.5,
        "max_plain_area_ratio": None,
        "min_silhouette_complexity": None,
        "min_part_size_spread": 0.15,
        "min_non_orthogonal_ratio": None,
    },
    "mid": {
        "min_polys": 1200,
        "min_subparts": 6,
        "max_box_area_ratio": 0.55,
        "max_cuboid_part_ratio": 0.65,
        "max_sharp_edge_ratio": 0.4,
        "texel_density_px_per_m": 512,
        "max_cuboid_area_ratio": 0.9,
        "max_crisp_edge_ratio": 0.7,
        "max_plain_area_ratio": None,
        "min_silhouette_complexity": None,
        "min_part_size_spread": None,
        "min_non_orthogonal_ratio": None,
    },
    "small": {
        "min_polys": 300,
        "min_subparts": 3,
        "max_box_area_ratio": 0.7,
        "max_cuboid_part_ratio": 0.8,
        "max_sharp_edge_ratio": 0.5,
        "texel_density_px_per_m": 512,
        "max_cuboid_area_ratio": None,
        "max_crisp_edge_ratio": None,
        "max_plain_area_ratio": None,
        "min_silhouette_complexity": None,
        "min_part_size_spread": None,
        "min_non_orthogonal_ratio": None,
    },
    "foliage": {
        "min_polys": 600,
        "min_subparts": None,
        "max_box_area_ratio": 0.2,
        "max_cuboid_part_ratio": None,
        "max_sharp_edge_ratio": None,
        "texel_density_px_per_m": 256,
        "max_cuboid_area_ratio": None,
        "max_crisp_edge_ratio": None,
        "max_plain_area_ratio": None,
        "min_silhouette_complexity": None,
        "min_part_size_spread": None,
        "min_non_orthogonal_ratio": None,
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
    # v3: architecture is no longer exempt. Wall slabs are cuboids by nature, so the part *count*
    # rule stays off, but a building whose whole surface is blocks (measured 0.98-1.00 on the 13
    # add_box buildings, 0.48-0.94 on craft_kit walls/sashes/doors) fails the *area* rule; big
    # blank wall panels must be broken by openings/relief; buildings (>= 5 m tall, >= 3 m wide)
    # need an outline with eaves, gables or setbacks (box buildings measured 1.39-1.76, craft_kit
    # facades 2.0-3.0).
    "01_Architecture": {
        "max_box_area_ratio": 0.85,
        "max_cuboid_part_ratio": None,
        "max_cuboid_area_ratio": 0.95,
        "max_plain_area_ratio": 0.6,
        "by_tier": {
            "hero": {"max_plain_area_ratio": 0.25},
            "mid": {"max_plain_area_ratio": 0.45},
            "small": {"max_plain_area_ratio": 0.60},
        },
        "min_silhouette_complexity": 1.8,
        "silhouette_min_height_m": 5.0,
        "silhouette_min_width_m": 3.0,
    },
    # Foliage is judged on its own budget whatever tier it was given.
    "04_Foliage": {
        "min_polys": 300,
        "min_subparts": None,
        "max_box_area_ratio": DEFAULT_TIER_BUDGETS["foliage"]["max_box_area_ratio"],
        "max_cuboid_part_ratio": None,
        "max_sharp_edge_ratio": None,
        "max_cuboid_area_ratio": None,
        "max_crisp_edge_ratio": None,
        "max_plain_area_ratio": None,
        "min_part_size_spread": None,
    },
    # Seen from tens of metres: silhouette and texture matter, bevels and cuboids do not.
    # `material_rules: None` also drops the per-family relief/bevel rules.
    "07_Horizon": {
        "min_subparts": None,
        "max_box_area_ratio": None,
        "max_cuboid_part_ratio": None,
        "max_sharp_edge_ratio": None,
        "max_cuboid_area_ratio": None,
        "max_crisp_edge_ratio": None,
        "max_plain_area_ratio": None,
        "min_part_size_spread": None,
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
    "max_cuboid_area_ratio",
    "min_bevel_m",
    "max_crisp_edge_ratio",
    "max_plain_area_ratio",
    "min_silhouette_complexity",
    "silhouette_min_height_m",
    "silhouette_min_width_m",
    "min_part_size_spread",
    "min_non_orthogonal_ratio",
)


def detail_audit_strict() -> bool:
    """Standalone ``build.py`` runs fail on a missed budget unless ``DETAIL_AUDIT_STRICT=0``.

    The asset is saved first either way; only the exit code changes. (v3: strict by default.)
    """
    import os

    return os.environ.get("DETAIL_AUDIT_STRICT", "1").strip().lower() not in ("0", "false", "no")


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
    from blender_lib.screen_budget import asset_screen_budget, effective_tier, manifest_cameras

    if tier == "auto":  # derive the tier from the cameras (blender_lib/screen_budget.py)
        tier = effective_tier(asset, manifest)
    if manifest and manifest_cameras(manifest) and asset.get("dimensions_m"):
        # v3: every asset a camera sees gets its bevel/relief requirement from screen pixels.
        screen = asset_screen_budget(asset, manifest)
    budget: dict[str, Any] = dict(DEFAULT_TIER_BUDGETS.get(tier, DEFAULT_TIER_BUDGETS["mid"]))
    rules = geometry_rules_for_tier(tier)
    scene_cfg = (manifest or {}).get("detail_budget") or {}
    budget.update((scene_cfg.get("tiers") or {}).get(tier) or {})
    coll_adj = copy.deepcopy(
        DEFAULT_COLLECTION_ADJUSTMENTS.get(str(asset.get("collection", "")), {})
    )
    coll_by_tier = coll_adj.pop("by_tier", None) or {}
    if tier in coll_by_tier:
        coll_adj.update(coll_by_tier[tier])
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
    if screen and screen.get("min_bevel_m") is not None and "min_bevel_m" not in override:
        budget["min_bevel_m"] = screen["min_bevel_m"]
        budget["relief_geometry_min_m"] = screen["relief_geometry_min_m"]
        budget["bevel_source"] = "screen"
    if "min_silhouette_complexity" not in override and _has_built_parts(asset, manifest):
        # A rebuilt split parent is only the wall shell: its outline is the assembled building
        # (shell + roof, canopies, balconies...), which tests/test_town_buildings.py measures.
        budget["min_silhouette_complexity"] = None
        budget["silhouette_source"] = "assembly"
    elif "min_silhouette_complexity" not in override and asset.get("split_kind") == "props":
        # A split-off prop group (street life: tables, laundry, pots) spans a facade but is not
        # a building: the outline floor is for building masses.
        budget["min_silhouette_complexity"] = None
        budget["silhouette_source"] = "props"
    piece = (asset.get("generated_by") or {}).get("piece")
    if "min_silhouette_complexity" not in override and piece in SOLID_MASS_PIECES:
        budget["min_silhouette_complexity"] = None
        budget["silhouette_source"] = "solid_mass"
    if piece:
        budget["piece"] = piece
    budget["material_rules"] = rules
    budget["family_map"] = dict(family_map or {})
    return budget


def _has_built_parts(asset: Mapping[str, Any], manifest: Mapping[str, Any] | None) -> bool:
    """True for a split parent whose sub-assets are built (status past ``planned``)."""
    if not manifest or not (asset.get("breakdown") or {}).get("sub_assets"):
        return False
    aid = asset.get("id")
    return any(
        a.get("split_of") == aid and a.get("status") not in (None, "planned")
        for a in manifest.get("assets") or []
    )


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


#: Bevel-width thresholds (m) at which the crisp-edge share is reported; the evaluator reads
#: the first one at or above the budget's ``min_bevel_m`` (conservative).
BEVEL_THRESHOLDS_M = (0.001, 0.002, 0.003, 0.005, 0.008, 0.012, 0.02, 0.03, 0.05)
#: Dihedral (deg) above which an edge turns the surface enough to need a bevel. Lower than the
#: 30 deg feature edge so a 2-segment (30 deg) or 3-segment (22.5 deg) micro-bevel is measured.
_TURN_DEG = 20.0
#: Faces closer than this (deg) to coplanar belong to one flat panel.
_PLANAR_DEG = 2.0


def _narrow_width(v: np.ndarray, table: _FaceTable) -> np.ndarray:
    """Per face: area / longest edge, i.e. the strip width of a bevel or chamfer face."""
    longest = np.zeros(table.n)
    for ids, idx in table.groups:
        p = v[idx]
        e = np.linalg.norm(np.roll(p, -1, axis=1) - p, axis=2).max(axis=1)
        longest[ids] = e
    return np.where(longest > 0, table.areas / np.where(longest > 0, longest, 1.0), 0.0)


def _bevel_profile(
    lengths: np.ndarray,
    angles: np.ndarray,
    pairs: np.ndarray,
    width: np.ndarray,
    skip: np.ndarray | None = None,
) -> dict[str, float]:
    """Length share of turning edges whose bevel is narrower than each threshold ``t``.

    An edge over 75 deg is an unbevelled corner (width 0). A 20–75 deg edge is one segment of a
    chamfer/round-over: its bevel is the narrower adjacent face times the segment count
    (90/angle - 1), so a 1-segment 45 deg chamfer, a 2-segment 30 deg and a 3-segment 22.5 deg
    bevel of the same size all measure the same width.

    A raw corner next to a strip narrower than ``2 t`` (the edge of a sheet, a thin rail) is left
    out at that threshold: the strip itself is the highlight, a bevel would be sub-pixel.
    ``skip`` drops edges outright (leaf cards, cloth folds).
    """
    turn = angles > _TURN_DEG
    if skip is not None and len(skip):
        turn &= ~skip
    if not turn.any():
        return {f"{t:g}": 0.0 for t in BEVEL_THRESHOLDS_M}
    ln, ang = lengths[turn], angles[turn]
    w = np.minimum(width[pairs[turn, 0]], width[pairs[turn, 1]])
    raw = ang > 75.0
    est = np.where(raw, 0.0, w * np.maximum(1.0, 90.0 / np.maximum(ang, 1e-6) - 1.0))
    out: dict[str, float] = {}
    for t in BEVEL_THRESHOLDS_M:
        keep = ~(raw & (w < 2.0 * t))
        total = float(ln[keep].sum())
        out[f"{t:g}"] = round(float(ln[keep & (est < t)].sum()) / total, 4) if total > 0 else 0.0
    return out


def crisp_edge_ratio(profile: Mapping[str, float], min_bevel_m: float) -> float:
    """Crisp-edge share at ``min_bevel_m``, interpolated on the measured ``bevel_profile``."""
    ts = np.asarray(BEVEL_THRESHOLDS_M)
    vals = np.asarray([float(profile.get(f"{t:g}", 0.0)) for t in BEVEL_THRESHOLDS_M])
    return float(np.interp(float(min_bevel_m), ts, vals))


def _planar_regions(v: np.ndarray, table: _FaceTable) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Flat panels: faces joined across edges flatter than ``_PLANAR_DEG``.

    Returns (region label per face, region area, region perimeter). A cut opening, a joint or a
    moulding ends a panel; a frame merely laid on top of a wall does not.
    """
    a, b, f = table.edges()
    nv1 = len(v) + 1
    key = np.minimum(a, b) * nv1 + np.maximum(a, b)
    order = np.argsort(key, kind="stable")
    key_s, f_s = key[order], f[order]
    uniq, start, counts = np.unique(key_s, return_index=True, return_counts=True)
    two = start[counts == 2]
    f0, f1 = f_s[two], f_s[two + 1]
    cos = np.einsum("ij,ij->i", table.normals[f0], table.normals[f1])
    flat = cos >= np.cos(np.radians(_PLANAR_DEG))
    label = _components(table.n, f0[flat], f1[flat]) if flat.any() else np.arange(table.n)
    _, region = np.unique(label, return_inverse=True)
    n_reg = int(region.max()) + 1 if len(region) else 0
    area = np.bincount(region, weights=table.areas, minlength=n_reg)
    # A gently curving surface (terrain, a vault) chains 2 deg steps into one "region": it is not
    # a flat panel. Keep only regions whose area-weighted normal stays within ~3 deg of its mean.
    acc = np.zeros((n_reg, 3))
    np.add.at(acc, region, table.normals * table.areas[:, None])
    flatness = np.linalg.norm(acc, axis=1) / np.where(area > 0, area, 1.0)
    area = np.where(flatness >= np.cos(np.radians(3.0)), area, 0.0)
    # Perimeter: every directed edge whose twin is missing or lies in another panel.
    elen = np.linalg.norm(v[a[order]] - v[b[order]], axis=1)
    same = np.zeros(len(key_s), dtype=bool)
    pair_same = region[f0] == region[f1]
    same[two[pair_same]] = True
    same[two[pair_same] + 1] = True
    perim = np.bincount(region[f_s[~same]], weights=elen[~same], minlength=n_reg)
    return region, area, perim


def _plain_area(
    region: np.ndarray, area: np.ndarray, perim: np.ndarray, width_m: float, min_area_m2: float
) -> np.ndarray:
    """Per face: True when its flat panel is big and unbroken (2 * area / perimeter wider than
    ``width_m``). An 8 x 3 m blank wall is 2.2 m wide; a row of 1 m windows with 0.5 m piers
    drops it to ~0.54 m."""
    char = np.where(perim > 0, 2.0 * area / np.where(perim > 0, perim, 1.0), 0.0)
    plain_reg = (area >= min_area_m2) & (char > width_m)
    return plain_reg[region]


#: Panel width (m) above which a flat region counts as an unbroken plain panel.
PLAIN_PANEL_WIDTH_M = 0.6
PLAIN_PANEL_MIN_AREA_M2 = 0.5
#: Above this, 1.5 px of bevel is wider than any real eased edge: the asset is far enough that
#: crisp edges alias away and the bevel rule is skipped.
BEVEL_FAR_M = 0.012


def _silhouette_complexity(v: np.ndarray, table: _FaceTable, res: int = 96) -> dict[str, float]:
    """Front (XZ) and side (YZ) outline: ``perimeter / bbox perimeter + (1 - fill)``.

    The 4-connected perimeter of any outline without notches (a gable, a cone) equals its bbox
    perimeter, so the empty share of the bbox is added: 1.0 is a plain rectangle; a gable house
    is ~1.2; setbacks, chimneys, eaves, awnings and balconies push it up further. The mask is
    splatted from area-weighted surface samples, then closed by one pixel.
    """
    out: dict[str, float] = {}
    if table.n == 0:
        return {"front": 0.0, "side": 0.0}
    rng = np.random.default_rng(0)
    total = float(table.areas.sum())
    if total <= 0:
        return {"front": 0.0, "side": 0.0}
    n_samp = 120_000
    tri_v: list[np.ndarray] = []
    tri_a: list[np.ndarray] = []
    for _ids, idx in table.groups:
        for j in range(1, idx.shape[1] - 1):
            tri = np.stack([idx[:, 0], idx[:, j], idx[:, j + 1]], axis=1)
            p = v[tri]
            tri_v.append(p)
            tri_a.append(
                0.5 * np.linalg.norm(np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]), axis=1)
            )
    tv = np.concatenate(tri_v)
    ta = np.concatenate(tri_a)
    if ta.sum() <= 0:
        return {"front": 0.0, "side": 0.0}
    pick = rng.choice(len(tv), size=n_samp, p=ta / ta.sum())
    r1, r2 = rng.random(n_samp), rng.random(n_samp)
    s = np.sqrt(r1)
    t = tv[pick]
    pts = (
        (1 - s)[:, None] * t[:, 0] + (s * (1 - r2))[:, None] * t[:, 1] + (s * r2)[:, None] * t[:, 2]
    )
    # Also splat the triangle vertices so thin rails and wires are never lost.
    pts = np.concatenate([pts, v])
    for name, (ax0, ax1) in (("front", (0, 2)), ("side", (1, 2))):
        u, w = pts[:, ax0], pts[:, ax1]
        lo_u, hi_u, lo_w, hi_w = u.min(), u.max(), w.min(), w.max()
        span = max(hi_u - lo_u, hi_w - lo_w, 1e-6)
        nu = max(2, int(round(res * (hi_u - lo_u) / span)))
        nw = max(2, int(round(res * (hi_w - lo_w) / span)))
        iu = np.clip(
            ((u - lo_u) / max(hi_u - lo_u, 1e-9) * (nu - 1)).round().astype(int), 0, nu - 1
        )
        iw = np.clip(
            ((w - lo_w) / max(hi_w - lo_w, 1e-9) * (nw - 1)).round().astype(int), 0, nw - 1
        )
        m = np.zeros((nw + 2, nu + 2), dtype=bool)
        m[iw + 1, iu + 1] = True
        # close: dilate then erode by one pixel
        d = m.copy()
        d[1:, :] |= m[:-1, :]
        d[:-1, :] |= m[1:, :]
        d[:, 1:] |= m[:, :-1]
        d[:, :-1] |= m[:, 1:]
        e = d.copy()
        e[1:, :] &= d[:-1, :]
        e[:-1, :] &= d[1:, :]
        e[:, 1:] &= d[:, :-1]
        e[:, :-1] &= d[:, 1:]
        e[0, :] = e[-1, :] = False
        e[:, 0] = e[:, -1] = False
        edges = int((e[1:, :] != e[:-1, :]).sum() + (e[:, 1:] != e[:, :-1]).sum())
        rows = np.where(e.any(axis=1))[0]
        cols = np.where(e.any(axis=0))[0]
        if len(rows) == 0:
            out[name] = 0.0
            continue
        bh, bw = rows[-1] - rows[0] + 1, cols[-1] - cols[0] + 1
        fill = float(e.sum()) / float(bh * bw)
        out[name] = round(edges / (2 * (bh + bw)) + (1.0 - fill), 4)
    return out


#: Kit pieces that are solid earthworks, not building masses. The outline score cannot tell good
#: ones from bare ones (an undetailed stepped block scores 1.46, the modelled stair 1.44), so the
#: building outline floor is not applied to them (ADR-031).
SOLID_MASS_PIECES = ("stair_flight", "retaining_wall")
#: Geometry groups whose ``min_parts_per_m2`` is judged on exposed surface (blender_lib/exposure).
UNIT_DENSITY_FAMILIES = ("masonry", "roof")
#: Below this much material the unit-density rule does not apply.
UNIT_DENSITY_MIN_AREA_M2 = 0.5
#: A unit counts once at least this share of its own surface can be seen.
UNIT_MIN_EXPOSED_SHARE = 0.05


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
            "cuboid_area_ratio": 0.0,
            "bevel_profile": {f"{t:g}": 0.0 for t in BEVEL_THRESHOLDS_M},
            "plain_area_ratio": 0.0,
            "non_orthogonal_ratio": 0.0,
            "part_size_spread": 0.0,
            "silhouette": {"front": 0.0, "side": 0.0},
            "height_m": 0.0,
            "width_m": 0.0,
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

    # v3 construction metrics (docs/DETAIL_BUDGET.md "v3 matrix").
    cuboid_area = float(part_area[is_cuboid].sum())
    width = _narrow_width(v, table)
    soft = None
    if face_materials is not None and len(pairs):
        groups = np.asarray([material_family(m, family_map) or "other" for m in face_materials])
        soft_face = np.isin(groups, ("foliage", "fabric"))
        soft = soft_face[pairs[:, 0]] | soft_face[pairs[:, 1]]
    bevel = _bevel_profile(lengths, angles, pairs, width, soft)
    region, reg_area, reg_perim = _planar_regions(v, table)
    # Walls and facades only: floors, ceilings and roofs are judged by their material rules.
    vertical = np.abs(table.normals[:, 2]) < 0.7
    plain = vertical & _plain_area(
        region, reg_area, reg_perim, PLAIN_PANEL_WIDTH_M, PLAIN_PANEL_MIN_AREA_M2
    )
    # Faces not aligned (within 10 deg) with a world axis: slopes, turned, swept, leaning parts.
    ax = np.abs(table.normals).max(axis=1)
    non_ortho = float(areas[ax < np.cos(np.radians(10.0))].sum())
    # Spread of part sizes (std of log10 of part area): a kit of bricks + one wall is narrow,
    # a real object mixes big panels with hinges, bolts, trims and sills.
    real_area = part_area[real]
    size_spread = float(np.log10(real_area).std()) if len(real_area) > 1 else 0.0
    # Boundary-loop vertices per part: open (single-sided) sheets have them.
    part_open = np.zeros(n_parts, dtype=bool)
    if len(bkey):
        part_open[np.unique(vert_part_all[np.concatenate([bkey // nv1, bkey % nv1])])] = True

    families: dict[str, dict[str, float]] = {}
    if face_materials is not None:
        fam_names = np.asarray([material_family(m, family_map) or "other" for m in face_materials])
        fam_list = sorted(set(fam_names.tolist()))
        fam_index = {f: i for i, f in enumerate(fam_list)}
        fam_id = np.asarray([fam_index[x] for x in fam_names.tolist()], dtype=np.int64)
        # Each part belongs to the family holding most of its area.
        part_fam_area = np.zeros((n_parts, len(fam_list)))
        np.add.at(part_fam_area, (face_part, fam_id), areas)
        part_fam = part_fam_area.argmax(axis=1)
        # Ground cover (a lawn slab, a soil/moss bed) is one big *flat* part by nature: it is
        # judged by texture, not as a foliage "blob". Parts whose area-weighted |n_z| > 0.85
        # stay out of ``max_part_area_m2``.
        part_up = np.bincount(
            face_part, weights=np.abs(table.normals[:, 2]) * areas, minlength=n_parts
        ) / np.where(part_area > 0, part_area, 1.0)
        massed = real & (part_up <= 0.85)
        # Unit density is judged on what can be seen: buried backs, joint sides and cores are
        # not area, and units nobody can see are not units.
        exposed_area = exposed_part_area = None
        dense = [f for f in UNIT_DENSITY_FAMILIES if f in fam_index]
        if any(float(areas[fam_names == f].sum()) >= UNIT_DENSITY_MIN_AREA_M2 for f in dense):
            exposed_area = areas * exposed_face_fraction(v, faces, face_part)
            exposed_part_area = np.bincount(face_part, weights=exposed_area, minlength=n_parts)
        for fam in fam_list:
            in_fam = fam_names == fam
            fam_area = float(areas[in_fam].sum())
            n_faces = int(in_fam.sum())
            mask = in_fam[pairs[:, 0]] & in_fam[pairs[:, 1]] if len(pairs) else np.zeros(0, bool)
            f_feat = float(lengths[feature & mask].sum()) if mask.size else 0.0
            f_sharp = float(lengths[sharp & mask].sum()) if mask.size else 0.0
            own = real & (part_fam == fam_index[fam])
            families[fam] = {
                "faces": n_faces,
                "area_m2": round(fam_area, 4),
                "faces_per_m2": round(n_faces / fam_area, 3) if fam_area > 0 else 0.0,
                "sharp_edge_ratio": round(f_sharp / f_feat, 4) if f_feat > 0 else 0.0,
                "parts": int(own.sum()),
                "parts_per_m2": round(int(own.sum()) / fam_area, 3) if fam_area > 0 else 0.0,
                "max_part_area_m2": (
                    round(float(part_area[own & massed].max()), 4) if (own & massed).any() else 0.0
                ),
                "plain_area_ratio": (
                    round(float(areas[in_fam & plain].sum()) / fam_area, 4) if fam_area > 0 else 0.0
                ),
                "open_area_ratio": (
                    round(float(areas[in_fam & part_open[face_part]].sum()) / fam_area, 4)
                    if fam_area > 0
                    else 0.0
                ),
            }
            if exposed_area is not None and fam in UNIT_DENSITY_FAMILIES:
                seen_area = float(exposed_area[in_fam].sum())
                shown = own & (
                    exposed_part_area
                    >= np.maximum(min_part_area_m2, UNIT_MIN_EXPOSED_SHARE * part_area)
                )
                families[fam]["exposed_area_m2"] = round(seen_area, 4)
                families[fam]["exposed_parts"] = int(shown.sum())
                families[fam]["exposed_parts_per_m2"] = (
                    round(int(shown.sum()) / seen_area, 3) if seen_area > 0 else 0.0
                )

    return {
        "polys": len(faces),
        "area_m2": round(total_area, 4),
        "subparts": subparts,
        "box_parts": box_parts,
        "box_area_ratio": round(box_area / total_area, 4) if total_area > 0 else 0.0,
        "cuboid_parts": cuboid_parts,
        "cuboid_part_ratio": round(cuboid_parts / subparts, 4) if subparts else 0.0,
        "sharp_edge_ratio": round(sharp_ratio, 4),
        "cuboid_area_ratio": round(cuboid_area / total_area, 4) if total_area > 0 else 0.0,
        "bevel_profile": bevel,
        "plain_area_ratio": round(float(areas[plain].sum()) / total_area, 4) if total_area else 0.0,
        "non_orthogonal_ratio": round(non_ortho / total_area, 4) if total_area > 0 else 0.0,
        "part_size_spread": round(size_spread, 4),
        "silhouette": _silhouette_complexity(v, table),
        "height_m": round(float(v[:, 2].max() - v[:, 2].min()), 4),
        "width_m": round(float(np.ptp(v[:, :2], axis=0).max()), 4),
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

    cub_area_lim = limit("max_cuboid_area_ratio")
    if cub_area_lim is not None and metrics.get("cuboid_area_ratio", 0.0) > float(cub_area_lim):
        issues.append(
            f"DETAIL_CUBOID_AREA[{label}]: {metrics['cuboid_area_ratio'] * 100:.0f}% of the "
            f"surface is plain blocks (bevelled or not) > {float(cub_area_lim) * 100:.0f}%; "
            "split the big blocks into framed, recessed, profiled or sloped sub-parts"
        )
    bevel_m = limit("min_bevel_m")
    crisp_lim = limit("max_crisp_edge_ratio")
    if (
        bevel_m is not None
        and crisp_lim is not None
        and float(bevel_m) <= BEVEL_FAR_M
        and metrics.get("bevel_profile")
    ):
        crisp = crisp_edge_ratio(metrics["bevel_profile"], float(bevel_m))
        if crisp > float(crisp_lim):
            issues.append(
                f"DETAIL_THIN_BEVEL[{label}]: {crisp * 100:.0f}% of turning edges have a bevel "
                f"under {float(bevel_m) * 1000:.1f} mm (1.5 px at the closest camera) > "
                f"{float(crisp_lim) * 100:.0f}%; widen the bevels/round-overs so edges catch light"
            )
    plain_lim = limit("max_plain_area_ratio")
    if (
        plain_lim is not None
        and not has_displacement
        and metrics.get("plain_area_ratio", 0.0) > float(plain_lim)
    ):
        issues.append(
            f"DETAIL_PLAIN_PANELS[{label}]: {metrics['plain_area_ratio'] * 100:.0f}% of the "
            f"surface is big unbroken flat wall panels > {float(plain_lim) * 100:.0f}%; cut real "
            "openings, add plinths, string courses, pilasters, panels or modelled relief"
        )
    sil_lim = limit("min_silhouette_complexity")
    sil = metrics.get("silhouette") or {}
    sil_h = limit("silhouette_min_height_m")
    sil_w = limit("silhouette_min_width_m")
    tall_enough = (sil_h is None or float(metrics.get("height_m", 0.0)) >= float(sil_h)) and (
        sil_w is None or float(metrics.get("width_m", 0.0)) >= float(sil_w)
    )
    if sil_lim is not None and sil and tall_enough and max(sil.values()) < float(sil_lim):
        remedy = {
            "stair_flight": "compare stepped cheeks, tread noses, landings and end posts",
            "retaining_wall": "compare wall batter, buttress spacing, coping and wing returns",
            "facade_wall": "compare the roof junction, end piers and facade setbacks",
        }.get(budget.get("piece"), "compare eaves, gables, parapets, awnings and setbacks")
        issues.append(
            f"DETAIL_FLAT_OUTLINE[{label}]: outline complexity {max(sil.values()):.2f} < "
            f"{float(sil_lim):.2f} (1.0 = a plain rectangle); {remedy} with the reference"
        )
    spread_lim = limit("min_part_size_spread")
    if (
        spread_lim is not None
        and metrics.get("subparts", 0) >= 3
        and metrics.get("part_size_spread", 0.0) < float(spread_lim)
    ):
        issues.append(
            f"DETAIL_UNIFORM_PARTS[{label}]: part sizes spread {metrics['part_size_spread']:.2f} "
            f"< {float(spread_lim):.2f} (std of log10 area); real objects mix big panels with "
            "small trims, fixings and hardware"
        )
    ortho_lim = limit("min_non_orthogonal_ratio")
    if ortho_lim is not None and metrics.get("non_orthogonal_ratio", 0.0) < float(ortho_lim):
        issues.append(
            f"DETAIL_ALL_RIGHT_ANGLES[{label}]: only {metrics['non_orthogonal_ratio'] * 100:.0f}% "
            f"of the surface is off-axis < {float(ortho_lim) * 100:.0f}%; add slopes, pitches, "
            "lean, sag, turned or swept parts"
        )

    rules = budget.get("material_rules") or {}
    for fam, fm in (metrics.get("families") or {}).items():
        rule = rules.get(fam) or {}
        if fm["area_m2"] < 0.05:
            continue
        hint = rule.get("requirement")
        hint_s = f" ({hint})" if hint else ""
        relief_ok = has_displacement and rule.get("displacement_satisfies", False)
        # Material x screen matrix: relief finer than 2 px at the closest camera may live in the
        # normal map, so the relief rules below only bind when the relief is visible.
        relief_px = budget.get("relief_geometry_min_m")
        relief_m = rule.get("relief_m")
        if relief_px is not None and relief_m is not None and float(relief_m) < float(relief_px):
            relief_ok = True
        min_parts = rule.get("min_parts_per_m2")
        units = fm.get("exposed_parts_per_m2", fm.get("parts_per_m2"))
        if (
            min_parts is not None
            and units is not None
            and fm["area_m2"] >= UNIT_DENSITY_MIN_AREA_M2
            and units < float(min_parts)
            and not relief_ok
        ):
            on = "exposed m^2" if "exposed_parts_per_m2" in fm else "m^2"
            issues.append(
                f"DETAIL_MONOLITHIC_{fam.upper()}[{label}]: {units:.1f} {fam} "
                f"parts/{on} < {float(min_parts):.1f}; build it from individual units{hint_s}"
            )
        max_plain = rule.get("max_plain_area_ratio")
        if (
            max_plain is not None
            and fm.get("plain_area_ratio", 0.0) > float(max_plain)
            and not relief_ok
        ):
            issues.append(
                f"DETAIL_PLAIN_{fam.upper()}[{label}]: {fm['plain_area_ratio'] * 100:.0f}% of "
                f"{fam} is big flat panels > {float(max_plain) * 100:.0f}%{hint_s}"
            )
        max_part = rule.get("max_part_area_m2")
        if max_part is not None and fm.get("max_part_area_m2", 0.0) > float(max_part):
            issues.append(
                f"DETAIL_BLOB_{fam.upper()}[{label}]: one {fam} part covers "
                f"{fm['max_part_area_m2']:.2f} m^2 > {float(max_part):.2f}{hint_s}"
            )
        max_open = rule.get("max_open_area_ratio")
        if max_open is not None and fm.get("open_area_ratio", 0.0) > float(max_open):
            issues.append(
                f"DETAIL_PAPER_{fam.upper()}[{label}]: {fm['open_area_ratio'] * 100:.0f}% of "
                f"{fam} is single-sided sheets > {float(max_open) * 100:.0f}%{hint_s}"
            )
        min_density = rule.get("min_faces_per_m2")
        if min_density is not None and fm["faces_per_m2"] < float(min_density) and not relief_ok:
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
