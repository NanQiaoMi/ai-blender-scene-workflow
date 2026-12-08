"""Connected-part bounding boxes of a mesh (pure numpy, safe to import inside Blender).

The D4 asset loop (`tools/asset_loop.py`) checks the asset's construction ``breakdown``
(``parts[].dims_m`` / ``count``, read from its reference pack) against what was actually modelled:
every breakdown part needs that many connected mesh parts of about that size.
"""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np


def part_bboxes(
    verts: Sequence[Sequence[float]],
    faces: Sequence[Sequence[int]],
    *,
    min_extent_m: float = 0.002,
) -> list[dict[str, list[float]]]:
    """One ``{"min", "max", "dims"}`` per connected part (vertices joined by face edges);
    ``dims`` = axis-aligned extent in metres. Parts smaller than `min_extent_m` on every axis
    (stray vertices) are dropped."""
    v = np.asarray(verts, dtype=float).reshape(-1, 3)
    n = len(v)
    if n == 0 or not faces:
        return []
    parent = np.arange(n)

    def find(i: int) -> int:
        root = i
        while parent[root] != root:
            root = parent[root]
        while parent[i] != root:
            parent[i], i = root, parent[i]
        return root

    for f in faces:
        if len(f) < 2:
            continue
        r0 = find(int(f[0]))
        for k in f[1:]:
            rk = find(int(k))
            if rk != r0:
                parent[rk] = r0
    roots = np.fromiter((find(i) for i in range(n)), dtype=np.int64, count=n)
    used = np.zeros(n, dtype=bool)
    for f in faces:
        used[list(f)] = True
    out = []
    for r in np.unique(roots[used]):
        pts = v[(roots == r) & used]
        lo, hi = pts.min(axis=0), pts.max(axis=0)
        dims = hi - lo
        if float(dims.max()) < min_extent_m:
            continue
        out.append(
            {
                "min": [round(float(c), 4) for c in lo],
                "max": [round(float(c), 4) for c in hi],
                "dims": [round(float(c), 4) for c in dims],
            }
        )
    return out


def dims_match(
    want: Sequence[float], have: Sequence[float], *, rel: float = 0.25, abs_m: float = 0.01
) -> bool:
    """Orientation-free size match: sorted extents agree within `rel` (or `abs_m` for thin
    axes such as a 4 mm sheet)."""
    a = sorted(float(x) for x in want)
    b = sorted(float(x) for x in have)
    return all(abs(x - y) <= max(abs_m, rel * max(x, y)) for x, y in zip(a, b, strict=True))


def _part_labels(n_verts: int, faces: Sequence[Sequence[int]]) -> np.ndarray:
    parent = np.arange(n_verts)

    def find(i: int) -> int:
        root = i
        while parent[root] != root:
            root = parent[root]
        while parent[i] != root:
            parent[i], i = root, parent[i]
        return root

    for f in faces:
        r0 = find(int(f[0]))
        for k in f[1:]:
            rk = find(int(k))
            if rk != r0:
                parent[rk] = r0
    return np.fromiter((find(i) for i in range(n_verts)), dtype=np.int64, count=n_verts)


def bevel_hotspots(
    verts: Sequence[Sequence[float]],
    faces: Sequence[Sequence[int]],
    face_materials: Sequence[str],
    min_bevel_m: float,
    *,
    top: int = 5,
    max_parts: int = 200,
) -> list[dict[str, object]]:
    """The connected parts whose turning edges are most often narrower than `min_bevel_m`,
    weighted by area: ``{"slot", "dims", "center", "area_share", "crisp"}``. Tells the asset
    loop *which* piece (a panel, a stile, the top) to round over first."""
    from blender_lib.detail_metrics import compute_mesh_detail_metrics, crisp_edge_ratio

    v = np.asarray(verts, dtype=float).reshape(-1, 3)
    if not len(v) or not faces:
        return []
    label = _part_labels(len(v), faces)
    by_part: dict[int, list[int]] = {}
    for i, f in enumerate(faces):
        by_part.setdefault(int(label[f[0]]), []).append(i)
    rows = []
    total_area = 0.0
    for ids in sorted(by_part.values(), key=len, reverse=True)[:max_parts]:
        sub = [faces[i] for i in ids]
        used = sorted({k for f in sub for k in f})
        remap = {k: j for j, k in enumerate(used)}
        m = compute_mesh_detail_metrics(v[used], [[remap[k] for k in f] for f in sub])
        crisp = crisp_edge_ratio(m["bevel_profile"], min_bevel_m) if m["bevel_profile"] else 0.0
        pts = v[used]
        lo, hi = pts.min(axis=0), pts.max(axis=0)
        rows.append(
            {
                "slot": str(face_materials[ids[0]]) if face_materials else "",
                "dims": [round(float(c), 3) for c in hi - lo],
                "center": [round(float(c), 3) for c in (lo + hi) / 2],
                "area_m2": m["area_m2"],
                "crisp": round(crisp, 3),
            }
        )
        total_area += m["area_m2"]
    for r in rows:
        r["area_share"] = round(float(r["area_m2"]) / total_area, 3) if total_area else 0.0
    rows.sort(key=lambda r: -float(r["crisp"]) * float(r["area_share"]))
    return rows[:top]
