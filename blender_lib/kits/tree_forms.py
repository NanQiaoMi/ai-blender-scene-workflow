"""Natural tree forms (F3c), opt-in through ``form: "natural"`` on the tree pieces.

* conifer: boughs spiral up the trunk (golden angle, no visible whorls), sweep down low on the
  tree and up near the leader, and carry flat fans of side twigs, so the tree reads as a full
  ragged spire instead of a pole with spikes.
* broadleaf: leaf pads fill a lobed crown envelope from its skirt to its top, and every pad hangs
  on a limb that leaves the trunk below it, so the crown is layered masses with sky between them
  instead of one umbrella at the twig tips.

Pure Python, deterministic; grown at the trunk base like the plain forms in ``nature``.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from typing import Any

from blender_lib.craft_kit import _leaf, add_mesh, leaf_cluster_mesh
from blender_lib.kits.grounds import _hash
from blender_lib.kits.pieces import _idx
from blender_lib.kits.profile_resolution import round_segments

TREE_FORMS = ("plain", "natural")
GOLDEN = 2.39996323


def is_natural(p: Mapping[str, Any]) -> bool:
    return p.get("form") == "natural"


def _lerp(a, b, t):
    return tuple(a[i] + (b[i] - a[i]) * t for i in range(3))


def _bezier(a, b, c, t):
    return _lerp(_lerp(a, b, t), _lerp(b, c, t), t)


def _unit(v):
    n = math.sqrt(sum(c * c for c in v)) or 1.0
    return tuple(c / n for c in v)


# --------------------------------------------------------------------------- conifer


def _bough_cards(root, mid, tip, seed: float, *, card: float):
    """Flat fan of foliage cards on both sides of a bough, widest at 40% of its length."""
    verts: list = []
    faces: list[list[int]] = []
    length = math.dist(root, tip)
    steps = max(3, round(length / (0.42 * card)))
    for i in range(steps + 1):
        t = 0.12 + 0.88 * i / steps
        p = _bezier(root, mid, tip, t)
        q = _bezier(root, mid, tip, min(1.0, t + 0.05))
        r = _bezier(root, mid, tip, t - 0.05)
        d = _unit(tuple(q[j] - r[j] for j in range(3)))
        side = _unit((-d[1], d[0], 0.0))
        fan = 0.34 * length * min(1.0, t / 0.35) * (1.0 - t) ** 0.7 + 0.35 * card
        for s in (-1.0, 1.0):
            n = max(1, math.ceil(fan / (0.62 * card)))
            for k in range(n):
                h = _hash(seed, i, 7 * k + s)
                out = fan * (k + 0.15) / n
                along = 0.55 * out  # side twigs sweep forward
                base = tuple(p[j] + side[j] * s * out + d[j] * along for j in range(3))
                base = (base[0], base[1], base[2] - 0.12 * out + 0.10 * card * (h - 0.5))
                aim = _unit(
                    tuple(0.75 * d[j] + s * (0.75 + 0.4 * (h - 0.5)) * side[j] for j in range(3))
                )
                # every other card hangs: gives the bough depth when it is seen edge-on
                hang = 0.95 if (i + k) % 2 else 0.05
                aim = _unit((aim[0], aim[1], aim[2] - hang + 0.35 * _hash(k, seed, i)))
                size = card * (0.8 + 0.45 * h)
                face = (0.5 * d[0], 0.5 * d[1], 1.0) if hang < 0.5 else (d[0], d[1], 0.35)
                lv, lf = _leaf(base, aim, face, size, 0.46 * size, 0.3)
                off = len(verts)
                verts.extend(lv)
                faces.extend([[off + v for v in f] for f in lf])
    return verts, faces


def grow_conifer(bm, p: Mapping[str, Any], mi: Mapping[str, int], tube) -> None:
    H = float(p.get("height", 9.0))
    seed = int(p.get("seed", 1))
    bark = _idx(mi, "bark")
    needle = _idx(mi, "needle", "leaf", "bark")
    r0 = H * 0.020
    lean = 0.05 * H * (_hash(seed, 1) - 0.5)
    tube(
        bm,
        [(0, 0, -0.25), (0, 0, 0), (lean * 0.4, 0, H * 0.5), (lean, 0, H * 0.985)],
        [r0 * 1.5, r0 * 1.2, r0 * 0.7, r0 * 0.1],
        segs=round_segments(r0 * 1.5, p.get("curve_error_m"), 10),
        n=10,
        mat=bark,
        bark=0.05,
    )
    boughs = round(15.0 * H)
    z_lo, z_hi = 0.09 * H, 0.985 * H
    card = 0.034 * H + 0.05
    for i in range(boughs):
        # denser towards the top, where boughs are short
        u = (i / (boughs - 1)) ** 0.86
        z = z_lo + (z_hi - z_lo) * u
        lump = 1.0 + 0.16 * math.sin(5.1 * u * math.pi + seed) * (1.0 - u)
        reach = 0.235 * H * (1.0 - u) ** 0.92 * lump * (0.72 + 0.42 * _hash(i, seed, 5))
        reach = reach * min(1.0, 0.72 + 3.0 * u) + 0.006 * H
        th = i * GOLDEN + 0.5 * (_hash(seed, i) - 0.5)
        slope = -0.50 + 1.15 * u**1.8 + 0.16 * (_hash(i, 3, seed) - 0.5)
        cx = lean * u * u
        c, s = math.cos(th), math.sin(th)
        root = (cx, 0.0, z)
        mid = (cx + 0.55 * reach * c, 0.55 * reach * s, z + 0.62 * slope * reach)
        tip = (cx + reach * c, reach * s, z + (0.75 * slope + 0.10) * reach)
        if reach > 0.09 * H:
            tube(bm, [root, mid, tip], [0.012 + 0.012 * reach, 0.012, 0.004], segs=4, n=3, mat=bark)
        add_mesh(
            bm, _bough_cards(root, mid, tip, seed + i, card=card * (1.0 - 0.45 * u)), mat_idx=needle
        )
    # leader
    top = (lean, 0.0, H * 0.94)
    add_mesh(
        bm,
        _bough_cards(top, (lean, 0.0, H * 0.97), (lean + 0.01, 0.0, H), seed, card=0.45 * card),
        mat_idx=needle,
    )


# --------------------------------------------------------------------------- broadleaf


def crown_pads(H: float, seed: int, *, pads: int, spread: float) -> list[tuple]:
    """``(centre, radius)`` of the leaf pads: a golden-angle shell over a lobed crown plus a few
    pads inside it (so the crown is not hollow when seen from below)."""
    out = []
    cz, rz, rxy = 0.62 * H, 0.35 * H, spread * H
    inner = max(4, pads // 5)
    for k in range(pads + inner):
        core = k >= pads
        n, i = (inner, k - pads) if core else (pads, k)
        zu = 1.0 - 1.78 * (i + 0.5) / n  # stop short of the bottom pole: the crown is open there
        a = i * GOLDEN + seed
        lobe = 1.0 + 0.17 * math.sin(3 * a + seed) + 0.12 * math.sin(2 * a + 5.0 * zu)
        w = math.sqrt(max(0.0, 1.0 - zu * zu))
        f = (0.45 if core else 0.72 + 0.34 * _hash(k, seed, 11)) * lobe
        r = H * (0.050 + 0.052 * _hash(seed, k, 12) ** 1.5)
        top = 1.0 if zu > 0 else 0.86
        c = (
            rxy * f * w * math.cos(a),
            rxy * f * w * math.sin(a),
            cz + rz * top * zu * min(f, 1.05),
        )
        out.append((c, r))
    return out


def grow_broadleaf(bm, p: Mapping[str, Any], mi: Mapping[str, int], tube) -> None:
    H = float(p.get("height", 7.0))
    seed = int(p.get("seed", 1))
    bark = _idx(mi, "bark")
    leaf = _idx(mi, "leaf", "bark")
    r0 = H * float(p.get("trunk_radius_ratio", 0.026))
    bend = 0.05 * H
    axis = [
        (0.0, 0.0, 0.0),
        (bend * (_hash(seed, 1) - 0.5), bend * (_hash(seed, 2) - 0.5), 0.30 * H),
        (bend * 2 * (_hash(seed, 3) - 0.5), bend * 2 * (_hash(seed, 4) - 0.5), 0.58 * H),
        (bend * 2 * (_hash(seed, 5) - 0.5), bend * 2 * (_hash(seed, 6) - 0.5), 0.86 * H),
    ]
    tube(
        bm,
        [(0.0, 0.0, -0.25), *axis],
        [r0 * 1.5, r0 * 1.25, r0 * 0.9, r0 * 0.5, r0 * 0.12],
        segs=round_segments(r0 * 1.5, p.get("curve_error_m"), 12),
        n=14,
        mat=bark,
        bark=0.06,
    )

    def trunk_at(z: float):
        for a, b in zip(axis, axis[1:], strict=False):
            if z <= b[2]:
                return _lerp(a, b, (z - a[2]) / (b[2] - a[2]))
        return axis[-1]

    pads = crown_pads(
        H, seed, pads=int(p.get("pads", 46)), spread=float(p.get("crown_spread", 0.34))
    )
    # Limbs: pads are grouped by bearing and level; each group shares one limb, each pad a branch.
    sectors = 6
    groups: dict[tuple[int, int], list] = {}
    for c, r in pads:
        lvl = 0 if c[2] < 0.56 * H else 1 if c[2] < 0.78 * H else 2
        turn = math.atan2(c[1], c[0]) / (2 * math.pi) + 0.17 * lvl
        n = sectors if lvl < 2 else 3
        groups.setdefault((lvl, int((turn % 1.0) * n)), []).append((c, r))
    for (lvl, sec), items in sorted(groups.items()):
        mean = tuple(sum(c[j] for c, _ in items) / len(items) for j in range(3))
        z0 = (0.30, 0.42, 0.60)[lvl] * H + 0.05 * H * _hash(sec, lvl, seed)
        root = trunk_at(z0)
        fork = _lerp(root, mean, 0.62)
        fork = (fork[0], fork[1], fork[2] - 0.02 * H)
        elbow = _lerp(root, fork, 0.5)
        elbow = (elbow[0], elbow[1], elbow[2] - 0.025 * H)
        rl = r0 * (0.50, 0.42, 0.30)[lvl]
        tube(
            bm,
            [root, elbow, fork],
            [rl, rl * 0.75, rl * 0.5],
            segs=round_segments(rl, p.get("curve_error_m"), 7),
            n=6,
            mat=bark,
        )
        for c, _r in items:
            knee = _lerp(fork, c, 0.55)
            knee = (knee[0], knee[1], knee[2] - 0.012 * H)
            tube(
                bm,
                [fork, knee, c],
                [rl * 0.42, rl * 0.26, 0.008],
                segs=round_segments(rl * 0.42, p.get("curve_error_m"), 5),
                n=4,
                mat=bark,
            )
    leaf_len = float(p.get("leaf_size", 0.06 + 0.007 * H))
    for k, (c, r) in enumerate(pads):
        n = int(min(750, max(70, 1.35 * 4 * math.pi * r * r / (leaf_len * leaf_len * 0.55))))
        # flattened pads: leaf layers with shade under each one
        add_mesh(
            bm,
            leaf_cluster_mesh(
                c,
                (1.3 * r, 1.3 * r, 0.75 * r),
                seed + 7 * k,
                leaves=n,
                leaf_len=leaf_len,
                leaf_w=0.58 * leaf_len,
                shell=0.2,
            ),
            mat_idx=leaf,
        )
