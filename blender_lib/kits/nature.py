"""Geometry for the outdoor ``terrain`` kit (and street trees): heightfield terrain with a skirt,
broadleaf tree, conifer, shrub, boulder.

Same contract as :mod:`blender_lib.kits.pieces`: ``build_<piece>(bm, params, mi)``, loft / lathe
helpers only, origin bottom-centre, centred on the bbox in X and Y.

Trees are grown from :func:`blender_lib.env_details.generate_tree_skeleton` (a pure planner) and
are naturally lopsided, so they are built into a :class:`RecordingBMesh` first and replayed
shifted onto the bbox centre; :func:`trunk_offset` tells the planner where the trunk ended up.

The heightfield (:func:`terrain_height`) is pure Python and shared with the planner, which needs
it for the terrain's bbox and to sit every tree on the ground.
"""

from __future__ import annotations

import json
import math
from collections.abc import Callable, Mapping, Sequence
from functools import lru_cache
from typing import Any

from blender_lib.craft_kit import add_loft, add_mesh, leaf_cluster_mesh, needle_spray_mesh
from blender_lib.env_details import generate_tree_skeleton
from blender_lib.kits.grounds import _hash
from blender_lib.kits.measure import RecordingBMesh
from blender_lib.kits.pieces import _idx
from blender_lib.kits.tree_forms import grow_broadleaf, grow_conifer, is_natural
from blender_lib.terrain_biome import sample_terrain_height

Pt3 = tuple[float, float, float]
Rect = tuple[float, float, float, float]

PAD_Z = -0.03  # flat pad, just under the surfaces of the other environments
CARVE_Z = -0.45  # under another environment's ground cover (never seen)
CARVE_BAND = 0.05  # carve starts this far inside a cover rect
SKIRT = 0.60  # skirt below the lowest terrain point
ROCK_SLOPE_DEG = 32.0  # steeper faces get the rock material
SIDES = ("north", "south", "east", "west")


def _smooth(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return t * t * (3.0 - 2.0 * t)


def _rect_dist(x: float, y: float, r: Rect) -> float:
    dx = max(r[0] - x, 0.0, x - r[2])
    dy = max(r[1] - y, 0.0, y - r[3])
    return math.hypot(dx, dy)


def _inside(x: float, y: float, r: Rect, eps: float = 0.0) -> bool:
    return r[0] - eps <= x <= r[2] + eps and r[1] - eps <= y <= r[3] + eps


RAISE_EDGE = 0.05  # the hard front edge of a raised terrace drops to the base over this run


def _raise_at(x: float, y: float, r: Mapping[str, Any]) -> float | None:
    """Height of one raised terrace at ``(x, y)``: ``z`` on the rect, ``None`` off its influence.

    The ``front`` side is held by a retaining wall: in front of that edge, across ``hard``
    (the wall's extent along the edge), nothing is raised. Elsewhere the terrace eases down to
    the base ground over ``band`` metres (embankments round the wall ends and the back)."""
    x0, y0, x1, y1 = (float(v) for v in r["rect"])
    z, band = float(r["z"]), max(0.1, float(r.get("band", 6.0)))
    if x0 <= x <= x1 and y0 <= y <= y1:
        return z
    front = str(r.get("front", "south"))
    h0, h1 = (
        float(v) for v in r.get("hard") or ((x0, x1) if front in ("south", "north") else (y0, y1))
    )
    along, ahead = {
        "south": (x, y < y0),
        "north": (x, y > y1),
        "west": (y, x < x0),
        "east": (y, x > x1),
    }[front]
    if ahead and h0 <= along <= h1:
        return None
    d = _rect_dist(x, y, (x0, y0, x1, y1))
    if d >= band:
        return None
    return z * (1.0 - _smooth(d / band))


def terrain_height(x: float, y: float, p: Mapping[str, Any]) -> float:
    """Ground height (terrain frame) at ``(x, y)``: flat pad, smooth rise into ridged hills on the
    ``rise`` sides, raised terraces (``raise``: flat on their rect, embankments round it),
    carved below the other environments' ground cover."""
    for c in p.get("carve") or []:
        if _inside(x, y, tuple(c), -CARVE_BAND):
            return CARVE_Z
    h = _base_height(x, y, p)
    for r in p.get("raise") or []:
        rz = _raise_at(x, y, r)
        if rz is None:
            continue
        x0, y0, x1, y1 = (float(v) for v in r["rect"])
        h = rz if x0 <= x <= x1 and y0 <= y <= y1 else max(h, rz)
    return h


def _base_height(x: float, y: float, p: Mapping[str, Any]) -> float:
    pad: Rect = tuple(p["pad"])  # type: ignore[assignment]
    hills = p.get("hills") or {}
    amp = float(hills.get("amplitude", 12.0))
    trans = float(hills.get("transition", 14.0))
    rise = hills.get("rise") or list(SIDES)
    d = _rect_dist(x, y, pad)
    if d <= 0.0:
        return PAD_Z
    # How far "out" towards each rising side we are (0..1); other sides only roll gently.
    out = {
        "north": max(0.0, y - pad[3]),
        "south": max(0.0, pad[1] - y),
        "east": max(0.0, x - pad[2]),
        "west": max(0.0, pad[0] - x),
    }
    w = 0.18
    for s in rise:
        w = max(w, _smooth(out.get(s, 0.0) / (trans * 1.6)))
    raw = sample_terrain_height(
        x,
        y,
        flat_radius_m=0.0,
        hill_amp_m=amp,
        ridge_freq=float(hills.get("ridge_freq", 0.045)),
        seed=int(p.get("seed", 42)),
    )
    return PAD_Z + max(0.0, raw) * w * _smooth(d / trans) + _peaks(x, y, hills) * _smooth(d / 4.0)


def _peaks(x: float, y: float, hills: Mapping[str, Any]) -> float:
    """``hills.peaks``: [{at: [x, y], height, radius}] — round wooded knolls added on top of the
    ridged hills (a cosine bell, flat-topped enough to keep trees on it), e.g. the steep hill a
    shot frames behind a gate."""
    total = 0.0
    for pk in hills.get("peaks") or []:
        try:
            px, py = (float(v) for v in pk["at"])
            hgt, rad = float(pk["height"]), float(pk["radius"])
        except (KeyError, TypeError, ValueError):
            continue
        if rad <= 0.0:
            continue
        r = math.hypot(x - px, y - py) / rad
        if r < 1.0:
            total += hgt * 0.5 * (1.0 + math.cos(math.pi * r))
    return total


def terrain_grid(p: Mapping[str, Any]) -> tuple[list[float], list[float]]:
    """Grid lines: uniform ``step`` plus every pad / carve / terrace edge (and carve bands)."""
    W, D, step = float(p["width"]), float(p["depth"]), float(p.get("step", 1.0))

    def axis(lo: float, hi: float, extra: Sequence[float]) -> list[float]:
        n = max(2, math.ceil((hi - lo) / step))
        vals = {round(lo + (hi - lo) * k / n, 4) for k in range(n + 1)}
        vals |= {round(v, 4) for v in extra if lo < v < hi}
        out: list[float] = []
        for v in sorted(vals):
            if not out or v - out[-1] > 0.02:
                out.append(v)
        out[-1] = round(hi, 4)
        return out

    ex, ey = [], []
    for c in p.get("carve") or []:
        ex += [c[0], c[2], c[0] + CARVE_BAND, c[2] - CARVE_BAND]
        ey += [c[1], c[3], c[1] + CARVE_BAND, c[3] - CARVE_BAND]
    pad = p["pad"]
    ex += [pad[0], pad[2]]
    ey += [pad[1], pad[3]]
    for r in p.get("raise") or []:  # terrace edges + the run its hard front edge drops over
        x0, y0, x1, y1 = (float(v) for v in r["rect"])
        ex += [x0, x1]
        ey += [y0, y1]
        front = str(r.get("front", "south"))
        if front == "south":
            ey.append(y0 - RAISE_EDGE)
        elif front == "north":
            ey.append(y1 + RAISE_EDGE)
        elif front == "west":
            ex.append(x0 - RAISE_EDGE)
        else:
            ex.append(x1 + RAISE_EDGE)
        ex += [float(v) for v in r.get("hard") or ()] if front in ("south", "north") else []
        ey += [float(v) for v in r.get("hard") or ()] if front in ("west", "east") else []
    return axis(-W / 2, W / 2, ex), axis(-D / 2, D / 2, ey)


def terrain_range(p: Mapping[str, Any]) -> tuple[float, float]:
    """(lowest, highest) surface height of the terrain grid (terrain frame)."""
    xs, ys = terrain_grid(p)
    hs = [terrain_height(x, y, p) for x in xs for y in ys]
    return min(hs), max(hs)


def build_terrain(bm, p: Mapping[str, Any], mi: Mapping[str, int]) -> None:
    """Heightfield on a grid that honours the pad / carve edges, steep faces in rock, a skirt down
    to a flat bottom. The asset frame puts the skirt bottom at z = 0."""
    meadow = _idx(mi, "meadow", "grass")
    rock = _idx(mi, "rock", "meadow")
    xs, ys = terrain_grid(p)
    lo, _hi = terrain_range(p)
    base = lo - SKIRT
    h = [[terrain_height(x, y, p) - base for y in ys] for x in xs]
    nx, ny = len(xs), len(ys)
    grid = [[bm.verts.new((xs[i], ys[j], h[i][j])) for j in range(ny)] for i in range(nx)]
    for i in range(nx - 1):
        for j in range(ny - 1):
            f = bm.faces.new([grid[i][j], grid[i + 1][j], grid[i + 1][j + 1], grid[i][j + 1]])
            dzx = (h[i + 1][j] + h[i + 1][j + 1] - h[i][j] - h[i][j + 1]) / (
                2 * (xs[i + 1] - xs[i])
            )
            dzy = (h[i][j + 1] + h[i + 1][j + 1] - h[i][j] - h[i + 1][j]) / (
                2 * (ys[j + 1] - ys[j])
            )
            steep = math.degrees(math.atan(math.hypot(dzx, dzy))) > ROCK_SLOPE_DEG
            f.material_index = rock if steep else meadow
    # Skirt: walk the border (counter-clockwise seen from above), drop each edge to z = 0.
    border = (
        [grid[i][0] for i in range(nx)]
        + [grid[nx - 1][j] for j in range(1, ny)]
        + [grid[i][ny - 1] for i in range(nx - 2, -1, -1)]
        + [grid[0][j] for j in range(ny - 2, 0, -1)]
    )
    low = [bm.verts.new((v.co[0], v.co[1], 0.0)) for v in border]
    m = len(border)
    for k in range(m):
        k1 = (k + 1) % m
        f = bm.faces.new([border[k], low[k], low[k1], border[k1]])
        f.material_index = rock
    f = bm.faces.new(low[::-1])
    f.material_index = rock


# ---------------------------------------------------------------------------
# Shared organic helpers
# ---------------------------------------------------------------------------


def _blob(bm, c: Pt3, r: Pt3, seed: float, *, noise=0.18, lon=10, lat=7, flat=0.0, mat=0):
    """Lumpy spheroid (leaf clump, rock) as a loft of latitude rings; ``flat`` squashes the
    underside."""
    rings = []
    for i in range(lat + 1):
        phi = -math.pi / 2 + math.pi * (0.04 + 0.92 * i / lat)
        ring = []
        for k in range(lon):
            th = 2 * math.pi * (k + 0.5 * (i % 2)) / lon
            n = 1.0 + noise * (_hash(i, k, seed) - 0.5) * 2
            n *= 1.0 + 0.5 * noise * math.sin(3 * th + seed) * math.cos(2 * phi)
            z = math.sin(phi)
            if z < 0:
                z *= 1.0 - flat
            ring.append(
                (
                    c[0] + r[0] * n * math.cos(phi) * math.cos(th),
                    c[1] + r[1] * n * math.cos(phi) * math.sin(th),
                    c[2] + r[2] * n * z,
                )
            )
        rings.append(ring)
    add_loft(bm, rings, mat_idx=mat)


def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _norm(v):
    n = math.sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2]) or 1.0
    return (v[0] / n, v[1] / n, v[2] / n)


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _curve(pts: Sequence[Pt3], radii: Sequence[float], n: int) -> list[tuple[Pt3, float]]:
    """Quadratic-B-spline-ish resample through the control points (ends kept)."""
    out = []
    m = len(pts) - 1
    for k in range(n + 1):
        t = k / n * m
        i = min(int(t), m - 1)
        u = t - i
        a, b = pts[i], pts[i + 1]
        # Catmull-Rom tangents for a smooth limb
        p0 = pts[i - 1] if i > 0 else a
        p3 = pts[i + 2] if i + 2 <= m else b
        u2, u3 = u * u, u * u * u
        q = tuple(
            0.5
            * (
                2 * a[j]
                + (-p0[j] + b[j]) * u
                + (2 * p0[j] - 5 * a[j] + 4 * b[j] - p3[j]) * u2
                + (-p0[j] + 3 * a[j] - 3 * b[j] + p3[j]) * u3
            )
            for j in range(3)
        )
        r = radii[i] + (radii[i + 1] - radii[i]) * u
        out.append((q, r))
    return out


def _tube(bm, pts: Sequence[Pt3], radii: Sequence[float], *, segs=8, n=8, mat=0, bark=0.0):
    """Tapered limb along a smooth curve (parallel-transport frames), capped."""
    samples = _curve(pts, radii, n)
    rings = []
    prev_u = None
    for k, (q, r) in enumerate(samples):
        a = samples[max(0, k - 1)][0]
        b = samples[min(len(samples) - 1, k + 1)][0]
        t = _norm(_sub(b, a))
        if prev_u is None:
            ref = (1.0, 0.0, 0.0) if abs(t[0]) < 0.9 else (0.0, 1.0, 0.0)
            u = _norm(_cross(t, ref))
        else:
            d = sum(prev_u[j] * t[j] for j in range(3))
            u = _norm(tuple(prev_u[j] - d * t[j] for j in range(3)))
        v = _cross(t, u)
        prev_u = u
        ring = []
        for s in range(segs):
            th = 2 * math.pi * s / segs
            rr = max(0.004, r) * (1.0 + bark * math.sin(5 * th + 2.3 * k))
            ring.append(
                tuple(q[j] + rr * (math.cos(th) * u[j] + math.sin(th) * v[j]) for j in range(3))
            )
        rings.append(ring)
    add_loft(bm, rings, mat_idx=mat)


def _replay_centred(bm, rec: RecordingBMesh) -> None:
    """Copy a recorded mesh into ``bm``, moved so its bbox is centred in XY with zmin = 0."""
    lo, hi = rec.bounds()
    dx, dy, dz = (lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2]
    vs = [bm.verts.new((v.co[0] - dx, v.co[1] - dy, v.co[2] - dz)) for v in rec.verts]
    for f in rec.faces:
        nf = bm.faces.new([vs[v.index] for v in f.verts])
        nf.material_index = f.material_index


def _leaf_clump(bm, c: Pt3, s: float, seed: float, *, leaf: float, mat: int, flat: float = 0.35):
    """Leaf-level clump (D2): separate V-folded leaves on a spheroid shell of radius ``s``,
    leaf count scaled with the shell area so density stays constant across sizes."""
    n = int(min(420, max(70, 210 * (s / 0.8) ** 2)))
    add_mesh(
        bm,
        leaf_cluster_mesh(
            (c[0], c[1], c[2]),
            (s, s, s * (1.0 - 0.4 * flat)),
            seed,
            leaves=n,
            leaf_len=leaf,
            leaf_w=leaf * 0.55,
        ),
        mat_idx=mat,
    )


# ---------------------------------------------------------------------------
# Broadleaf tree
# ---------------------------------------------------------------------------


def _grow_broadleaf(bm, p: Mapping[str, Any], mi: Mapping[str, int]) -> None:
    if is_natural(p):
        grow_broadleaf(bm, p, mi, _tube)
        return
    H = float(p.get("height", 7.0))
    seed = int(p.get("seed", 1))
    levels = int(p.get("levels", 3))
    spread_deg = float(p.get("spread_deg", 34.0))
    target_leaves = p.get("leaf_count")
    bark = _idx(mi, "bark")
    leaf = _idx(mi, "leaf", "bark")
    trunk_h = H * float(p.get("trunk_ratio", 0.62))
    trunk_r = H * float(p.get("trunk_radius_ratio", 0.028))
    sk = generate_tree_skeleton(
        seed, trunk_height=trunk_h, trunk_radius=trunk_r, levels=levels, spread_deg=spread_deg
    )
    for b in sk:
        lvl = b["level"]
        pts, radii = b["points"], b["radii"]
        if lvl == 0:
            # Root flare: buried collar below z = 0 so the planner can sink it into slopes.
            pts = [(pts[0][0], pts[0][1], -0.25), *pts]
            radii = [radii[0] * 1.35, *radii]
        _tube(
            bm,
            pts,
            radii,
            segs=(14 if (levels >= 4 and lvl == 0) else 10 if lvl == 0 else 7 if lvl == 1 else 5),
            n=(12 if (levels >= 4 and lvl == 0) else 10 if lvl == 0 else 6 if lvl == 1 else 4),
            mat=bark,
            bark=0.06 if lvl == 0 else 0.0,
        )
    # Leaf clumps at the twig tips and along the upper limbs.
    crown_r = H * float(p.get("crown_ratio", 0.16))
    leaf_len = float(p.get("leaf_size", min(0.20, max(0.10, 0.017 * H))))
    spots: list[tuple[Pt3, float, float]] = []
    for k, b in enumerate(sk):
        if b["level"] < 2:
            continue
        tip = b["points"][-1]
        mid = b["points"][1]
        pts_c = (tip, mid) if b["level"] == levels else (tip,)
        for j, c in enumerate(pts_c):
            s = crown_r * (0.55 + 0.35 * _hash(k, j, seed))
            spots.append(((c[0], c[1], c[2] + 0.2 * s), s, seed + k * 7 + j))

    if target_leaves is None:
        for center, s, sseed in spots:
            _leaf_clump(bm, center, s, sseed, leaf=leaf_len, mat=leaf)
    else:
        per = max(1, math.ceil(int(target_leaves) / max(1, len(spots))))
        for center, s, sseed in spots:
            add_mesh(
                bm,
                leaf_cluster_mesh(
                    center,
                    (s, s, s * (1.0 - 0.4 * 0.35)),
                    sseed,
                    leaves=per,
                    leaf_len=leaf_len,
                    leaf_w=leaf_len * 0.62,
                ),
                mat_idx=leaf,
            )


def _assign_leaf_and_bark_uvs(
    rec: RecordingBMesh, leaf_idx: int
) -> list[list[tuple[float, float]]]:
    """Compute [0..1] diamond leaf UVs per leaf face and metric UVs per bark face."""
    leaf_quad_uv = ((0.5, 0.0), (0.0, 0.5), (0.5, 1.0), (1.0, 0.5))
    out: list[list[tuple[float, float]]] = []
    # Every leaf from `leaf_cluster_mesh` is 4 consecutive verts -> 2 triangles (mod 4 local idx).
    leaf_v0: int | None = None
    for f in rec.faces:
        if f.material_index == leaf_idx and len(f.verts) == 3:
            vids = [v.index for v in f.verts]
            vmin = min(vids)
            if leaf_v0 is None:
                leaf_v0 = vmin
            local_base = leaf_v0 + ((vmin - leaf_v0) // 4) * 4
            if max(vids) - local_base < 4:
                out.append([leaf_quad_uv[vid - local_base] for vid in vids])
                continue
        # Bark / fallback: planar projection in Z / perimeter
        uvs = []
        for v in f.verts:
            uvs.append((round((v.co[0] + v.co[1]) * 0.5, 4), round(v.co[2] * 0.5, 4)))
        out.append(uvs)
    return out


def build_hero_broadleaf_data(p: Mapping[str, Any], mi: Mapping[str, int]) -> dict[str, Any]:
    """Pure-Python hero broadleaf mesh (bottom-centred, explicit per-leaf [0..1] UVs)."""
    rec = RecordingBMesh()
    prm = {
        "levels": 4,
        "leaf_count": 6800,
        "leaf_size": 0.22,
        "crown_ratio": 0.17,
        "spread_deg": 40.0,
        "trunk_ratio": 0.64,
        **p,
    }
    _grow_broadleaf(rec, prm, mi)
    lo, hi = rec.bounds()
    dx, dy, dz = (lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2]
    verts = [(v.co[0] - dx, v.co[1] - dy, v.co[2] - dz) for v in rec.verts]
    faces = [[v.index for v in f.verts] for f in rec.faces]
    face_mats = [f.material_index for f in rec.faces]
    leaf_idx = _idx(mi, "leaf", "bark")
    face_uvs = _assign_leaf_and_bark_uvs(rec, leaf_idx)
    return {"verts": verts, "faces": faces, "face_materials": face_mats, "face_uvs": face_uvs}


def build_hero_broadleaf_object(asset_id: str, p: Mapping[str, Any], slots: Sequence[str]) -> Any:
    """Build a standalone hero broadleaf object inside Blender with preserved [0..1] leaf UVs."""
    import bmesh
    import bpy

    from scenes.vintage_old_school.assets._geo_utils import ensure_slot_material

    mi = {"bark": 0, "leaf": 1}
    data = build_hero_broadleaf_data(p, mi)
    bm = bmesh.new()
    bv = [bm.verts.new(co) for co in data["verts"]]
    uv_layer = bm.loops.layers.uv.verify()
    for f_idx, uvs, mat_idx in zip(
        data["faces"], data["face_uvs"], data["face_materials"], strict=True
    ):
        face = bm.faces.new([bv[i] for i in f_idx])
        face.material_index = mat_idx
        for loop, uv in zip(face.loops, uvs, strict=True):
            loop[uv_layer].uv = uv
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(f"{asset_id}_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    for slot in slots:
        mesh.materials.append(ensure_slot_material(slot))
    mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    obj = bpy.data.objects.new(asset_id, mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def build_tree_broadleaf(bm, p: Mapping[str, Any], mi: Mapping[str, int]) -> None:
    """Broadleaf tree: Leonardo-rule skeleton (curved tapering limbs, root flare, bark ridges) and
    leaf-level clumps of separate folded leaves at the twig tips; recentred on its bbox."""
    rec = RecordingBMesh()
    _grow_broadleaf(rec, p, mi)
    _replay_centred(bm, rec)


# ---------------------------------------------------------------------------
# Conifer
# ---------------------------------------------------------------------------


def _grow_conifer(bm, p: Mapping[str, Any], mi: Mapping[str, int]) -> None:
    if is_natural(p):
        grow_conifer(bm, p, mi, _tube)
        return
    H = float(p.get("height", 9.0))
    seed = int(p.get("seed", 1))
    bark = _idx(mi, "bark")
    needle = _idx(mi, "needle", "leaf", "bark")
    r0 = H * 0.022
    lean = 0.06 * (_hash(seed, 1) - 0.5)
    _tube(
        bm,
        [(0.0, 0.0, -0.25), (0.0, 0.0, 0.0), (lean, 0.0, H * 0.5), (lean * 1.5, 0.0, H * 0.97)],
        [r0 * 1.5, r0 * 1.25, r0 * 0.7, r0 * 0.12],
        segs=10,
        n=10,
        mat=bark,
        bark=0.05,
    )
    tiers = max(8, round(H / 0.55))
    z_lo, z_hi = H * 0.18, H * 0.98
    for t in range(tiers):
        u = t / (tiers - 1)
        z = z_lo + (z_hi - z_lo) * u
        R = H * 0.23 * (1.0 - u) ** 0.9 + 0.12
        droop = 0.32 * R + 0.05
        rot = _hash(t, seed) * 2 * math.pi
        cx = lean * 1.5 * z / H

        # D2: a whorl of drooping branches with needle sprays instead of one solid skirt.
        nb = max(6, min(12, round(5 + 4 * R)))
        for b_i in range(nb):
            th = rot + 2 * math.pi * (b_i + 0.3 * (_hash(t, b_i, seed) - 0.5)) / nb
            reach = R * (0.85 + 0.3 * _hash(b_i, t, seed))
            root = (cx + 0.6 * r0 * math.cos(th), 0.6 * r0 * math.sin(th), z)
            tip = (cx + reach * math.cos(th), reach * math.sin(th), z - droop)
            mid = (
                cx + 0.55 * reach * math.cos(th),
                0.55 * reach * math.sin(th),
                z - 0.25 * droop + 0.05,
            )
            _tube(bm, [root, mid, tip], [0.018 + 0.01 * R, 0.012, 0.004], segs=4, n=3, mat=bark)
            add_mesh(
                bm,
                needle_spray_mesh(
                    (cx + 0.2 * reach * math.cos(th), 0.2 * reach * math.sin(th), z),
                    tip,
                    seed * 13 + t * 31 + b_i,
                    droop=0.0,
                    tufts=max(4, round(reach / 0.11)),
                    needles=4,
                    needle_len=0.26 + 0.12 * min(R, 1.5),
                    needle_w=0.11,
                ),
                mat_idx=needle,
            )


def build_tree_conifer(bm, p: Mapping[str, Any], mi: Mapping[str, int]) -> None:
    """Conifer: tapered trunk with a buried flare, whorls of drooping branches carrying needle
    sprays (separate cards, so light and sky come through between tiers)."""
    rec = RecordingBMesh()
    _grow_conifer(rec, p, mi)
    _replay_centred(bm, rec)


# ---------------------------------------------------------------------------
# Shrub / boulder
# ---------------------------------------------------------------------------


def _grow_shrub(bm, p: Mapping[str, Any], mi: Mapping[str, int]) -> None:
    s = float(p.get("size", 1.4))
    seed = int(p.get("seed", 1))
    leaf = _idx(mi, "leaf")
    bark = _idx(mi, "bark", "leaf")
    n = 7
    for k in range(n):
        a = 2 * math.pi * k / n + 0.6 * _hash(k, seed)
        d = s * (0.12 + 0.22 * _hash(seed, k))
        rr = s * (0.26 + 0.12 * _hash(k, seed, 3))
        c = (d * math.cos(a), d * math.sin(a), rr * 0.75 + s * 0.25 * _hash(k, 9, seed))
        _leaf_clump(bm, c, rr, seed + k, leaf=0.09, mat=leaf, flat=0.4)
        _tube(
            bm,
            [(c[0] * 0.2, c[1] * 0.2, -0.05), (c[0] * 0.7, c[1] * 0.7, c[2] * 0.5), c],
            [0.022, 0.016, 0.01],
            segs=5,
            n=3,
            mat=bark,
        )


def build_shrub(bm, p: Mapping[str, Any], mi: Mapping[str, int]) -> None:
    """Shrub: seven overlapping leaf-level clumps on short stems; recentred on its bbox."""
    rec = RecordingBMesh()
    _grow_shrub(rec, p, mi)
    _replay_centred(bm, rec)


def _grow_boulder(bm, p: Mapping[str, Any], mi: Mapping[str, int]) -> None:
    s = float(p.get("size", 1.2))
    seed = int(p.get("seed", 1))
    strata = bool(p.get("strata", False))
    rock = _idx(mi, "rock")
    if not strata:
        _blob(
            bm,
            (0.0, 0.0, s * 0.30),
            (s * 0.55, s * 0.42, s * 0.42),
            seed,
            noise=0.16,
            lon=36,
            lat=22,
            flat=0.55,
            mat=rock,
        )
    else:
        # Stratified rock: stepped geological cleavage beds across latitude rings
        rings = []
        lat, lon = 24, 36
        rx, ry, rz = s * 0.58, s * 0.45, s * 0.44
        cz = s * 0.30
        for i in range(lat + 1):
            phi = -math.pi / 2 + math.pi * (0.04 + 0.92 * i / lat)
            z = math.sin(phi)
            if z < 0:
                z *= 0.45
            shelf = 1.0 + 0.10 * math.sin(7.5 * phi + 0.4 * seed)
            ring = []
            for k in range(lon):
                th = 2 * math.pi * (k + 0.5 * (i % 2)) / lon
                cleave = 1.0 + 0.14 * (_hash(i, k, seed) - 0.5) * 2
                cleave *= 1.0 + 0.08 * math.cos(4 * th + 2.0 * z + seed)
                r = shelf * cleave
                ring.append(
                    (
                        rx * r * math.cos(phi) * math.cos(th),
                        ry * r * math.cos(phi) * math.sin(th),
                        cz + rz * z * (1.0 + 0.06 * math.sin(3 * th + seed)),
                    )
                )
            rings.append(ring)
        add_loft(bm, rings, mat_idx=rock)
    for k in range(6):
        a = 2 * math.pi * (k + _hash(k, seed)) / 6
        r = s * (0.10 + 0.08 * _hash(seed, k))
        d = s * 0.62 + r
        _blob(
            bm,
            (d * math.cos(a), d * 0.8 * math.sin(a), r * 0.55),
            (r, r * 0.85, r * 0.7),
            seed + 3 * k,
            noise=0.2,
            lon=12,
            lat=7,
            flat=0.5,
            mat=rock,
        )


def build_boulder(bm, p: Mapping[str, Any], mi: Mapping[str, int]) -> None:
    """Boulder: weathered, squat main rock with a few loose stones around its foot."""
    rec = RecordingBMesh()
    _grow_boulder(rec, p, mi)
    _replay_centred(bm, rec)


_GROWERS: dict[str, Callable[..., None]] = {
    "tree_broadleaf": _grow_broadleaf,
    "tree_conifer": _grow_conifer,
    "shrub": _grow_shrub,
    "boulder": _grow_boulder,
}


@lru_cache(maxsize=256)
def _offset_cached(piece: str, key: str) -> tuple[float, float, float]:
    rec = RecordingBMesh()
    _GROWERS[piece](rec, json.loads(key), {})
    lo, hi = rec.bounds()
    return (round((lo[0] + hi[0]) / 2, 4), round((lo[1] + hi[1]) / 2, 4), round(lo[2], 4))


def trunk_offset(piece: str, params: Mapping[str, Any]) -> tuple[float, float, float]:
    """Where the trunk base (grown origin) sits in the recentred asset frame: ``-(bbox centre)``
    in X / Y and ``-zmin`` in Z (roots and loose stones reach below the ground line). The planner
    subtracts the rotated, scaled offset so the trunk lands on the ground point."""
    cx, cy, lz = _offset_cached(piece, json.dumps(dict(params), sort_keys=True))
    return (-cx, -cy, -lz)


def grown_size(piece: str, params: Mapping[str, Any]) -> tuple[float, float, float]:
    rec = RecordingBMesh()
    _GROWERS[piece](rec, dict(params), {})
    lo, hi = rec.bounds()
    return tuple(round(hi[i] - lo[i], 3) for i in range(3))  # type: ignore[return-value]


PIECES = {
    "terrain": build_terrain,
    "tree_broadleaf": build_tree_broadleaf,
    "tree_conifer": build_tree_conifer,
    "shrub": build_shrub,
    "boulder": build_boulder,
}
UV_SCALE = {k: 1.0 for k in PIECES}


def grown_placement(
    piece: str,
    params: Mapping[str, Any],
    x: float,
    y: float,
    ground_z: float,
    yaw_deg: float,
    scale: float = 1.0,
    sink: float = 0.0,
) -> tuple[float, float, float]:
    """Asset origin that puts the trunk base (grown origin) of a ``yaw_deg`` / ``scale`` placed
    instance on ``(x, y, ground_z - sink)``."""
    ox, oy, oz = trunk_offset(piece, params)
    a = math.radians(yaw_deg)
    c, s = math.cos(a), math.sin(a)
    return (
        round(x - scale * (ox * c - oy * s), 4),
        round(y - scale * (ox * s + oy * c), 4),
        round(ground_z - sink - scale * oz, 4),
    )
