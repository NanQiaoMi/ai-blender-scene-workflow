"""craft_kit v2 (D2): real openings, inset panels, deformation, damage, planks, leaf clusters."""

from __future__ import annotations

import math
from collections import Counter

import pytest

from blender_lib.craft_kit import (
    PANEL_TERRACE,
    RECESS_TERRACE,
    chipped_box_rings,
    drop_units,
    leaf_cluster_mesh,
    lean_points,
    loft_mesh,
    needle_spray_mesh,
    noise_points,
    plank_layout,
    rounded_box_rings,
    sag_points,
    slab_with_holes,
    wall_openings_grid,
)
from blender_lib.detail_metrics import (
    compute_mesh_detail_metrics,
    evaluate_detail_budget,
    resolve_detail_budget,
)


def _edge_use(faces):
    use: Counter = Counter()
    for f in faces:
        for a, b in zip(f, f[1:] + f[:1], strict=True):
            use[(min(a, b), max(a, b))] += 1
    return use


def _signed_volume(verts, faces):
    vol = 0.0
    for f in faces:
        a = verts[f[0]]
        for j in range(1, len(f) - 1):
            b, c = verts[f[j]], verts[f[j + 1]]
            vol += (
                a[0] * (b[1] * c[2] - b[2] * c[1])
                - a[1] * (b[0] * c[2] - b[2] * c[0])
                + a[2] * (b[0] * c[1] - b[1] * c[0])
            ) / 6.0
    return vol


# ------------------------------------------------------------------ openings


def test_wall_with_through_openings_is_closed_and_outward() -> None:
    ops = wall_openings_grid(8.0, 3.2, cols=4, open_w=1.1, sill_z=0.9, head_z=2.5)
    v, f = slab_with_holes(8.0, 3.2, 0.24, [(o, None) for o in ops])
    assert set(_edge_use(f).values()) == {2}  # watertight, edge-to-edge (no T-junctions)
    solid = 8.0 * 3.2 * 0.24 - sum((o[1] - o[0]) * (o[3] - o[2]) for o in ops) * 0.24
    assert _signed_volume(v, f) == pytest.approx(solid, rel=1e-6)  # positive = outward winding


def test_real_openings_break_the_plain_panel_and_pass_architecture() -> None:
    blank = compute_mesh_detail_metrics(*slab_with_holes(8.0, 3.2, 0.24))
    ops = wall_openings_grid(8.0, 3.2, cols=5, open_w=1.0, sill_z=0.6, head_z=2.6)
    cut = compute_mesh_detail_metrics(*slab_with_holes(8.0, 3.2, 0.24, [(o, None) for o in ops]))
    assert blank["plain_area_ratio"] > 0.9
    assert cut["plain_area_ratio"] < 0.6
    budget = resolve_detail_budget({"id": "w", "tier": "mid", "collection": "01_Architecture"})
    codes = {i.split("[")[0] for i in evaluate_detail_budget(cut, budget)}
    assert "DETAIL_PLAIN_PANELS" not in codes and "DETAIL_CUBOID_AREA" not in codes


def test_terraced_panels_are_closed_and_sunk() -> None:
    holes = [((0.09, 0.40, 0.09, 0.95), PANEL_TERRACE), ((0.49, 0.80, 0.09, 0.95), RECESS_TERRACE)]
    v, f = slab_with_holes(0.89, 2.0, 0.04, holes)
    assert set(_edge_use(f).values()) == {2}
    assert _signed_volume(v, f) > 0
    ys = {round(p[1], 4) for p in v}
    assert {0.0, 0.014, 0.006, 0.012, 0.04} <= ys


def test_slab_rejects_bad_holes() -> None:
    with pytest.raises(ValueError):
        slab_with_holes(1.0, 1.0, 0.1, [((0.5, 1.2, 0.1, 0.5), None)])
    with pytest.raises(ValueError):
        slab_with_holes(1.0, 1.0, 0.1, [((0.1, 0.5, 0.1, 0.5), None), ((0.4, 0.8, 0.2, 0.6), None)])
    with pytest.raises(ValueError):
        slab_with_holes(1.0, 1.0, 0.01, [((0.1, 0.5, 0.1, 0.5), PANEL_TERRACE)])


# ------------------------------------------------------------------ deformation


def test_sag_is_zero_at_supports_and_full_at_midspan() -> None:
    pts = [(x / 10, 0.0, 3.0) for x in range(11)]
    out = sag_points(pts, 0.04)
    assert out[0][2] == pytest.approx(3.0) and out[-1][2] == pytest.approx(3.0)
    assert out[5][2] == pytest.approx(2.96)


def test_lean_shears_with_height() -> None:
    out = lean_points([(0, 0, 0), (0, 0, 2.0)], 1.0)
    assert out[0][0] == pytest.approx(0.0)
    assert out[1][0] == pytest.approx(2.0 * math.tan(math.radians(1.0)))


def test_noise_is_bounded_smooth_and_deterministic() -> None:
    pts = [(x * 0.01, 0.0, 0.0) for x in range(200)]
    a = noise_points(pts, 0.005, wavelength=0.4, seed=3, normal=(0, 1, 0))
    b = noise_points(pts, 0.005, wavelength=0.4, seed=3, normal=(0, 1, 0))
    assert a == b
    ys = [p[1] for p in a]
    assert max(abs(y) for y in ys) <= 0.005 + 1e-9
    assert max(abs(y1 - y0) for y0, y1 in zip(ys, ys[1:], strict=False)) < 0.002  # smooth
    assert max(ys) - min(ys) > 0.003  # but visible


# ------------------------------------------------------------------ damage / planks


def test_chipped_box_loses_corners_but_keeps_topology() -> None:
    axes = ((1, 0, 0), (0, 1, 0), (0, 0, 1))
    clean = rounded_box_rings((0, 0, 0), axes, (0.4, 0.3, 0.2), radius=0.005)
    chipped = chipped_box_rings((0, 0, 0), axes, (0.4, 0.3, 0.2), radius=0.005, chip=0.04)
    assert [len(r) for r in clean] == [len(r) for r in chipped]
    vc = _signed_volume(*loft_mesh(clean))
    vx = _signed_volume(*loft_mesh(chipped))
    assert 0.85 * vc < vx < vc


def test_drop_units_is_deterministic_and_keeps_requested() -> None:
    units = list(range(400))
    kept = drop_units(units, 0.1, seed=4, keep=[0, 399])
    assert kept == drop_units(units, 0.1, seed=4, keep=[0, 399])
    assert 0 in kept and 399 in kept
    assert 320 < len(kept) < 390


def test_plank_layout_varies_and_fills_the_board() -> None:
    lay = plank_layout(1.2, seed=2)
    widths = [p["u1"] - p["u0"] for p in lay]
    assert lay[0]["u0"] == 0.0 and lay[-1]["u1"] == pytest.approx(1.2)
    assert len({round(w, 3) for w in widths}) == len(widths)  # no two planks alike
    assert min(widths) > 0.05
    gaps = [b["u0"] - a["u1"] for a, b in zip(lay, lay[1:], strict=False)]
    assert all(0.003 <= g <= 0.008 + 1e-9 for g in gaps)


# ------------------------------------------------------------------ foliage


def test_leaf_cluster_is_many_small_parts_not_a_blob() -> None:
    v, f = leaf_cluster_mesh((0, 0, 3), (0.9, 0.9, 0.7), 5, leaves=90)
    m = compute_mesh_detail_metrics(v, f, face_materials=["SLOT_FOLIAGE_LEAF"] * len(f))
    fam = m["families"]["foliage"]
    assert fam["parts"] == 90
    assert fam["max_part_area_m2"] < 0.05
    budget = resolve_detail_budget({"id": "t", "tier": "hero", "collection": "04_Foliage"})
    assert not any("BLOB" in i for i in evaluate_detail_budget(m, budget))


def test_needle_spray_droops_and_is_card_parts() -> None:
    v, f = needle_spray_mesh((0, 0, 4), (1.5, 0, 4), 2, droop=0.3, tufts=8, needles=5)
    assert len(f) == 8 * 5 * 2
    assert min(p[2] for p in v) < 4.0 - 0.2  # the tip hangs
    m = compute_mesh_detail_metrics(v, f, face_materials=["SLOT_FOLIAGE_NEEDLE"] * len(f))
    assert m["families"]["foliage"]["max_part_area_m2"] < 0.01


def test_flat_ground_cover_is_not_a_foliage_blob() -> None:
    n = 20
    verts = [(i * 0.3, j * 0.3, 0.0) for j in range(n + 1) for i in range(n + 1)]
    faces = [
        [j * (n + 1) + i, j * (n + 1) + i + 1, (j + 1) * (n + 1) + i + 1, (j + 1) * (n + 1) + i]
        for j in range(n)
        for i in range(n)
    ]
    m = compute_mesh_detail_metrics(verts, faces, face_materials=["SLOT_GRASS_LAWN"] * len(faces))
    assert m["families"]["foliage"]["max_part_area_m2"] == 0.0
