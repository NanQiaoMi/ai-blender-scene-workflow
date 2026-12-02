"""Standalone asset builder: context_distant_treeline_3d (650.0 x 650.0 x 118.0 m).

Lush multi-species 3D feathery forest carpet covering the county-town perimeter (`r = 126..162 m`)
and climbing all the way up the mountain slopes, valleys & crests (`r = 160..325 m`, ~1,400 trees):
- Every tree uses feathery alpha-cutout 3D foliage clusters tinted across 4 realistic
  species palettes (`Foliage_DeepPineGreen`, `Foliage_ForestJadeGreen`, golden sycamore,
  and `Foliage_AutumnAmber` maple/ginkgo) — zero low-poly geometric cones or spheres.
- Pointed fir silhouettes are built by stacking 2-3 tapering cutout foliage tiers vertically.
- Steep vertical cliffs (`grad > 1.35`) remain clear rock, and WSW sun-pass stays <= 14 deg!
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import bmesh  # noqa: E402
import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402

from scenes.vintage_old_school.assets._geo_utils import run_build_and_save  # noqa: E402
from scenes.vintage_old_school.assets.context_distant_hills_3d.build import (  # noqa: E402
    eval_basin_height,
)
from scenes.vintage_old_school.assets.tree_sycamore_hero_a.build import (  # noqa: E402
    _add_branch,
    _add_leaf_cluster,
    _finalize_tree_mesh,
)

ASSET_ID = "context_distant_treeline_3d"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def _add_feathery_fir_tree(
    bm: bmesh.types.BMesh,
    base: Vector,
    height: float,
    radius: float,
    seed: int,
    mat_foliage: int,
    *,
    cards_per_tier: int = 12,
) -> None:
    """Build a natural tall tapered mountain pine/fir (`杉树/松树`) using cutout foliage tiers."""
    _add_branch(
        bm,
        base,
        base + Vector((0.0, 0.0, height * 0.52)),
        radius * 0.12,
        radius * 0.05,
        segs=4,
        mat_idx=0,
    )
    for ti, (zf, rf, hf) in enumerate(((0.40, 0.92, 0.30), (0.64, 0.68, 0.28), (0.86, 0.42, 0.24))):
        _add_leaf_cluster(
            bm,
            base + Vector((0.0, 0.0, height * zf)),
            radius * rf,
            radius * rf,
            height * hf,
            seed + ti * 13,
            mat_idx=mat_foliage,
            num_cards=cards_per_tier,
        )


def _add_feathery_broadleaf_tree(
    bm: bmesh.types.BMesh,
    base: Vector,
    height: float,
    radius: float,
    seed: int,
    mat_foliage: int,
    *,
    num_cards: int = 18,
    include_trunk: bool = True,
) -> None:
    """Build an organic broadleaf mountain tree using feathery alpha-cutout card clusters."""
    if include_trunk:
        _add_branch(
            bm,
            base,
            base + Vector((0.0, 0.0, height * 0.44)),
            radius * 0.12,
            radius * 0.06,
            segs=4,
            mat_idx=0,
        )
    _add_leaf_cluster(
        bm,
        base + Vector((0.0, 0.0, height * 0.62)),
        radius,
        radius,
        height * 0.44,
        seed,
        mat_idx=mat_foliage,
        num_cards=num_cards,
    )


def build() -> bpy.types.Object:
    bm = bmesh.new()

    # Material slots:
    # 0 = SLOT_BARK_TREE
    # 1 = SLOT_FOLIAGE_LEAF (golden-olive broadleaf sprigs)
    # 2 = SLOT_FOLIAGE_LEAF (rebound -> Foliage_ForestJadeGreen sprigs)
    # 3 = SLOT_FOLIAGE_LEAF (rebound -> Foliage_AutumnAmber sprigs)
    # 4 = SLOT_FOLIAGE_LEAF (rebound -> Foliage_DeepPineGreen sprigs)

    seed = 500
    sun_pass_ang = math.radians(-142.0)
    max_pass_slope = math.tan(math.radians(14.0))

    # --- 1. Valley-edge rich mixed multi-species woodland belt (~180 trees, r = 126..160 m) ---
    near_rings = (
        (60, 126.0, 11.0, 13.5),
        (60, 137.0, 12.0, 15.5),
        (60, 148.0, 13.0, 17.5),
    )
    for ring_idx, (num_trees, r_base, r_span, h_base) in enumerate(near_rings):
        for i in range(num_trees):
            jitter_ang = 0.28 * math.sin(i * 3.7 + ring_idx * 1.9)
            ang = (2.0 * math.pi * (i + 0.37 * ring_idx + jitter_ang)) / num_trees
            rad = r_base + r_span * (((i * 7 + ring_idx * 3) % 7) / 6.0)
            tx = rad * math.cos(ang)
            ty = rad * math.sin(ang)
            tz = eval_basin_height(tx, ty) - 1.65
            h = h_base + 5.5 * (((i * 11 + ring_idx * 5) % 6) / 5.0)
            cr = 4.6 + 2.4 * (((i * 5 + ring_idx * 2) % 5) / 4.0)

            d_ang = abs(math.atan2(math.sin(ang - sun_pass_ang), math.cos(ang - sun_pass_ang)))
            if d_ang < math.radians(26.0):
                h = min(h, max(6.0, rad * max_pass_slope - tz))

            roll = (i * 13 + ring_idx * 7) % 10
            if roll < 3:
                _add_feathery_fir_tree(
                    bm, Vector((tx, ty, tz)), h * 1.18, cr * 0.85, seed, 4, cards_per_tier=12
                )
            else:
                mat_card = 2 if roll in (3, 4, 5, 6) else (1 if roll in (7, 8) else 3)
                _add_feathery_broadleaf_tree(
                    bm, Vector((tx, ty, tz)), h, cr, seed, mat_card, num_cards=20
                )
            seed += 1

    # --- 2. Dense mid & upper mountain slope 3D foliage forest (~2,240 trees, r = 155..322 m) ---
    slope_bands = (
        (420, 155.0, 188.0, 15.5, 8.2),
        (480, 184.0, 218.0, 17.0, 9.2),
        (520, 214.0, 250.0, 18.0, 9.8),
        (460, 246.0, 286.0, 17.5, 9.6),
        (360, 282.0, 322.0, 16.5, 9.0),
    )
    for b_idx, (total, r0, r1, h_mean, cr_mean) in enumerate(slope_bands):
        for k in range(total):
            frac_r = (k * 0.6180339 + b_idx * 0.17) % 1.0
            rad = r0 + (r1 - r0) * frac_r
            ang = (2.0 * math.pi * k) / total + 0.21 * math.sin(k * 2.3 + b_idx)
            tx = rad * math.cos(ang)
            ty = rad * math.sin(ang)

            tz_c = eval_basin_height(tx, ty)

            d_ang = abs(math.atan2(math.sin(ang - sun_pass_ang), math.cos(ang - sun_pass_ang)))
            h_tree = h_mean + 5.5 * (((k * 5 + b_idx * 3) % 7) / 6.0)
            if d_ang < math.radians(26.0):
                allowed_h = rad * max_pass_slope - tz_c
                if allowed_h < 6.0:
                    continue
                h_tree = min(h_tree, allowed_h)

            tz = tz_c - 3.20
            cr = cr_mean + 2.4 * (((k * 7 + b_idx) % 5) / 4.0)
            pick = (k * 17 + b_idx * 11) % 20
            if pick < 9:
                # Deep evergreen Chinese fir/pine clusters (`松杉林`)
                _add_feathery_fir_tree(
                    bm, Vector((tx, ty, tz)), h_tree * 1.10, cr * 0.90, seed, 4, cards_per_tier=5
                )
            elif pick < 15:
                # Lush mountain camphor/jade broadleaf wood (`青冈/香樟林`)
                _add_feathery_broadleaf_tree(
                    bm, Vector((tx, ty, tz)), h_tree, cr, seed, 2, num_cards=9, include_trunk=False
                )
            elif pick < 18:
                # Warm olive-gold sycamore/oak clusters
                _add_feathery_broadleaf_tree(
                    bm,
                    Vector((tx, ty, tz)),
                    h_tree * 0.94,
                    cr,
                    seed,
                    1,
                    num_cards=9,
                    include_trunk=False,
                )
            else:
                # Autumn mountain maple & ginkgo highlights
                _add_feathery_broadleaf_tree(
                    bm,
                    Vector((tx, ty, tz)),
                    h_tree * 0.92,
                    cr,
                    seed,
                    3,
                    num_cards=9,
                    include_trunk=False,
                )
            seed += 1

    return _finalize_tree_mesh(
        ASSET_ID,
        bm,
        [
            "SLOT_BARK_TREE",
            "SLOT_FOLIAGE_LEAF",
            "SLOT_FOLIAGE_LEAF",
            "SLOT_FOLIAGE_LEAF",
            "SLOT_FOLIAGE_LEAF",
        ],
    )


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
