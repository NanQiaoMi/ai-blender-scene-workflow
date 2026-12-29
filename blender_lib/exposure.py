"""Which surface of an asset can be seen from outside it (pure numpy, no Blender).

Stone and tile kits are built as real solids: every unit has a back, sides inside the joint and
a core behind it. None of that is ever seen, yet it used to count as masonry area. This module
answers "how much of each face is exposed" with orthographic depth maps:

* every triangle is covered with a lattice of samples finer than one depth-map pixel, so the
  depth maps have no pinholes;
* a sample is exposed when at least one of ``VIEW_DIRS`` sees it, i.e. it faces that way and
  nothing of the asset lies in front of it;
* faces resting on the ground (pointing down, at the asset's lowest level) are never exposed.

Only the asset itself occludes: a wall's back counts as exposed even if the scene later puts
earth behind it, because the single-asset audit cannot know that.
"""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np

#: Finest depth-map pixel. Large assets use a coarser one to stay within ``MAX_SAMPLES``.
PIXEL_M = 0.012
MAX_SAMPLES = 800_000
#: Views flatter than this to the surface say nothing reliable about it.
MIN_FACING = 0.17
GROUND_EPS_M = 0.02
#: Anything further than this in front of a sample hides it.
CONTACT_M = 0.002


def _view_dirs() -> np.ndarray:
    """Unit vectors from the asset toward the viewer: 8 azimuths x 3 elevations, plus the top."""
    dirs = [(0.0, 0.0, 1.0)]
    for el in (-25.0, 12.0, 45.0):
        for az in np.arange(8) * 45.0 + 7.0:  # off-axis: avoids looking exactly along a joint
            e, a = np.radians(el), np.radians(az)
            dirs.append((np.cos(e) * np.cos(a), np.cos(e) * np.sin(a), np.sin(e)))
    return np.asarray(dirs)


VIEW_DIRS = _view_dirs()


def _triangles(faces: Sequence[Sequence[int]]) -> tuple[np.ndarray, np.ndarray]:
    tri, owner = [], []
    for i, f in enumerate(faces):
        for j in range(1, len(f) - 1):
            tri.append((f[0], f[j], f[j + 1]))
            owner.append(i)
    return np.asarray(tri, dtype=np.int64), np.asarray(owner, dtype=np.int64)


def _part_facing(p: np.ndarray, tri: np.ndarray, part: np.ndarray) -> np.ndarray:
    """Per triangle: +1 / -1 to turn its normal outward, 0 when its part has no outside.

    A closed, consistently wound part has every directed edge exactly once and its reverse once;
    the sign of its volume then tells which way it is wound. Open sheets stay two-sided.
    """
    n_parts = int(part.max()) + 1
    a = tri[:, [0, 1, 2]].ravel()
    b = tri[:, [1, 2, 0]].ravel()
    nv = int(tri.max()) + 1
    key, rev = a * nv + b, b * nv + a
    uniq, count = np.unique(key, return_counts=True)
    pos = np.clip(np.searchsorted(uniq, key), 0, len(uniq) - 1)
    rpos = np.clip(np.searchsorted(uniq, rev), 0, len(uniq) - 1)
    bad = (count[pos] != 1) | (uniq[rpos] != rev)
    is_open = np.bincount(np.repeat(part, 3), weights=bad, minlength=n_parts) > 0
    centre = np.zeros((n_parts, 3))
    np.add.at(centre, part, p.mean(axis=1))
    centre /= np.maximum(np.bincount(part, minlength=n_parts), 1)[:, None]
    q = p - centre[part][:, None, :]
    vol = np.einsum("ij,ij->i", q[:, 0], np.cross(q[:, 1], q[:, 2]))
    sign = np.sign(np.bincount(part, weights=vol, minlength=n_parts))
    return np.where(is_open, 0.0, sign)[part]


def _lattice(p: np.ndarray, step: float) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Samples no further than ``step`` apart: points, triangle index, share of the triangle."""
    edge = np.linalg.norm(p - np.roll(p, 1, axis=1), axis=2).max(axis=1)
    n = np.maximum(1, np.ceil(edge / step)).astype(np.int64)
    pts, ids, share = [], [], []
    for k in np.unique(n):
        sel = np.where(n == k)[0]
        i, j = np.meshgrid(np.arange(k), np.arange(k), indexing="ij")
        up = (i + j) < k
        down = (i + j) < k - 1
        u = np.concatenate([i[up] + 1 / 3, i[down] + 2 / 3]) / k
        w = np.concatenate([j[up] + 1 / 3, j[down] + 2 / 3]) / k
        t = p[sel]
        q = (
            t[:, None, 0]
            + u[None, :, None] * (t[:, None, 1] - t[:, None, 0])
            + w[None, :, None] * (t[:, None, 2] - t[:, None, 0])
        )
        pts.append(q.reshape(-1, 3))
        ids.append(np.repeat(sel, len(u)))
        share.append(np.full(len(sel) * len(u), 1.0 / len(u)))
    return np.concatenate(pts), np.concatenate(ids), np.concatenate(share)


def exposed_face_fraction(
    verts: np.ndarray,
    faces: Sequence[Sequence[int]],
    face_part: np.ndarray,
    *,
    pixel_m: float = PIXEL_M,
) -> np.ndarray:
    """Share (0..1) of every face that is visible from outside the asset."""
    v = np.asarray(verts, dtype=float).reshape(-1, 3)
    out = np.zeros(len(faces))
    if not len(faces):
        return out
    tri, owner = _triangles(faces)
    p = v[tri]
    cross = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
    norm = np.linalg.norm(cross, axis=1)
    keep = norm > 1e-12
    tri, owner, p, cross, norm = tri[keep], owner[keep], p[keep], cross[keep], norm[keep]
    if not len(tri):
        return out
    area = 0.5 * norm
    facing = _part_facing(p, tri, np.asarray(face_part)[owner])
    normal = cross / norm[:, None] * np.where(facing == 0, 1.0, facing)[:, None]

    # Estimated sample count of the lattice at the finest pixel decides how coarse to go.
    edge = np.linalg.norm(p - np.roll(p, 1, axis=1), axis=2).max(axis=1)
    pixel = float(pixel_m)
    while (np.ceil(edge / (0.7 * pixel)) ** 2).sum() > MAX_SAMPLES:
        pixel *= 1.15
    pts, ids, share = _lattice(p, 0.7 * pixel)
    two_sided = facing[ids] == 0
    nrm = normal[ids]
    seen = np.zeros(len(pts), dtype=bool)
    for d in VIEW_DIRS:
        ref = np.array([0.0, 0.0, 1.0]) if abs(d[2]) < 0.9 else np.array([0.0, 1.0, 0.0])
        ax = np.cross(ref, d)
        ax /= np.linalg.norm(ax)
        ay = np.cross(d, ax)
        iu = np.floor(pts @ ax / pixel).astype(np.int64)
        iw = np.floor(pts @ ay / pixel).astype(np.int64)
        iu -= iu.min()
        iw -= iw.min()
        cell = iu * (int(iw.max()) + 1) + iw
        depth = pts @ d
        front = np.full((int(iu.max()) + 1) * (int(iw.max()) + 1), -np.inf)
        np.maximum.at(front, cell, depth)
        first = np.zeros(len(front), dtype=np.int64)
        top = np.where(depth == front[cell])[0]
        first[cell[top]] = top
        cos = nrm @ d
        cos = np.where(two_sided, np.abs(cos), cos)
        todo = np.where((cos > MIN_FACING) & ~seen)[0]
        # Compare against the sample's own plane, evaluated where the nearest sample of that
        # pixel sits: no slack is needed for tilted surfaces, however coarse the pixel.
        gap = pts[first[cell[todo]]] - pts[todo]
        in_front = np.einsum("ij,ij->i", gap, nrm[todo]) / (nrm[todo] @ d)
        seen[todo[in_front <= CONTACT_M]] = True
    down = np.where(facing == 0, np.abs(normal[:, 2]) > 0.9, normal[:, 2] < -0.9)
    on_ground = down & (p[:, :, 2].max(axis=1) < v[:, 2].min() + GROUND_EPS_M)
    seen &= ~on_ground[ids]

    tri_share = np.bincount(ids, weights=share * seen, minlength=len(tri))
    face_area = np.bincount(owner, weights=area, minlength=len(faces))
    got = np.bincount(owner, weights=area * tri_share, minlength=len(faces))
    np.divide(got, face_area, out=out, where=face_area > 0)
    return np.clip(out, 0.0, 1.0)
