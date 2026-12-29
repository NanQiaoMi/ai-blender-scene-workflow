"""Gate 3 v3 detail matrix: bevel width, cuboid area, plain panels, outline, material x screen."""

from __future__ import annotations

import math

import pytest

from blender_lib.detail_metrics import (
    BEVEL_FAR_M,
    compute_mesh_detail_metrics,
    crisp_edge_ratio,
    detail_audit_strict,
    evaluate_detail_budget,
    resolve_detail_budget,
)
from blender_lib.material_standards import geometry_group
from tests.test_detail_budget import _box, _cylinder, _grid_wall, _merge


def _chamfer_box(size, bevel, center=(0.0, 0.0, 0.0)):
    """Box with every edge cut by a 1-segment 45 deg chamfer ``bevel`` wide:
    6 face quads + 12 edge strips + 8 corner triangles, all wound outward."""
    import numpy as np

    half = np.asarray(size, dtype=float) / 2
    b = bevel / math.sqrt(2.0)  # per-axis inset so the chamfer face is ``bevel`` wide
    verts, index = [], {}
    for sx in (-1, 1):
        for sy in (-1, 1):
            for sz in (-1, 1):
                sg = np.array([sx, sy, sz])
                for ax in range(3):  # the corner point lying on the face normal to ``ax``
                    p = sg * half
                    for k in range(3):
                        if k != ax:
                            p[k] -= sg[k] * b
                    index[(sx, sy, sz, ax)] = len(verts)
                    verts.append(tuple(p + np.asarray(center)))
    groups = []
    for key in {k[:3] for k in index}:  # corner triangles
        groups.append([index[(*key, a)] for a in range(3)])
    for ax in range(3):  # main faces
        for sgn in (-1, 1):
            groups.append([v for k, v in index.items() if k[3] == ax and k[ax] == sgn])
    for e in range(3):  # edge strips
        o0, o1 = (k for k in range(3) if k != e)
        for s1 in (-1, 1):
            for s2 in (-1, 1):
                ring = []
                for k, v in index.items():
                    if k[o0] == s1 and k[o1] == s2 and k[3] in (o0, o1):
                        ring.append(v)
                groups.append(ring)
    pts = np.asarray(verts)
    mid = np.asarray(center, dtype=float)
    faces = []
    for ring in groups:
        p = pts[ring]
        c = p.mean(axis=0)
        n = c - mid
        n /= np.linalg.norm(n)
        u = p[0] - c
        u -= n * np.dot(u, n)
        u /= np.linalg.norm(u)
        w = np.cross(n, u)
        ang = np.arctan2((p - c) @ w, (p - c) @ u)
        faces.append([ring[i] for i in np.argsort(ang)])  # CCW about the outward normal
    return verts, faces


def _codes(issues):
    return {i.split("[")[0] for i in issues}


# ------------------------------------------------------------------ bevel width


def test_bevel_profile_measures_chamfer_width_not_just_angle() -> None:
    tiny = compute_mesh_detail_metrics(*_chamfer_box((0.5, 0.5, 0.5), 0.0005))
    wide = compute_mesh_detail_metrics(*_chamfer_box((0.5, 0.5, 0.5), 0.01))
    # Both are "bevelled" to the old angle test (no 90 deg edge), so neither is a raw box ...
    assert tiny["box_parts"] == 0 and wide["box_parts"] == 0
    # ... but a 0.5 mm chamfer is crisp at any visible threshold, a 10 mm one is not.
    assert crisp_edge_ratio(tiny["bevel_profile"], 0.003) > 0.9
    assert crisp_edge_ratio(wide["bevel_profile"], 0.003) < 0.1
    assert crisp_edge_ratio(wide["bevel_profile"], 0.02) > 0.9


def test_raw_box_edges_count_as_crisp() -> None:
    raw = compute_mesh_detail_metrics(*_box((0, 0, 0), (0.5, 0.5, 0.5)))
    assert crisp_edge_ratio(raw["bevel_profile"], 0.003) == pytest.approx(1.0)


def test_thin_sheet_edges_are_not_asked_for_a_bevel() -> None:
    # A 4 mm plate: every edge borders the 4 mm rim, narrower than 2x a 3 mm bevel, so none
    # is judged crisp (a sheet cannot carry a 3 mm bevel) ...
    sheet = compute_mesh_detail_metrics(*_box((0, 0, 0), (0.6, 0.004, 0.6)))
    assert crisp_edge_ratio(sheet["bevel_profile"], 0.003) == pytest.approx(0.0)
    # ... while a 40 mm slab of the same size is.
    slab = compute_mesh_detail_metrics(*_box((0, 0, 0), (0.6, 0.04, 0.6)))
    assert crisp_edge_ratio(slab["bevel_profile"], 0.003) == pytest.approx(1.0)


def test_thin_bevel_finding_uses_the_screen_bevel() -> None:
    m = compute_mesh_detail_metrics(*_chamfer_box((0.5, 0.5, 0.5), 0.001))
    budget = {"tier": "hero", "min_bevel_m": 0.004, "max_crisp_edge_ratio": 0.4}
    assert "DETAIL_THIN_BEVEL" in _codes(evaluate_detail_budget(m, budget))
    near_ok = compute_mesh_detail_metrics(*_chamfer_box((0.5, 0.5, 0.5), 0.008))
    assert "DETAIL_THIN_BEVEL" not in _codes(evaluate_detail_budget(near_ok, budget))
    # Far away 1.5 px is wider than any real eased edge: the rule switches off.
    far = dict(budget, min_bevel_m=BEVEL_FAR_M * 2)
    assert "DETAIL_THIN_BEVEL" not in _codes(evaluate_detail_budget(m, far))


# ------------------------------------------------------------------ cuboid area


def test_cuboid_share_is_by_area_so_spokes_do_not_dilute_big_blocks() -> None:
    blocks = [_box((i * 3.0, 0, 1.5), (2.5, 2.5, 3.0)) for i in range(3)]
    spokes = [_cylinder(0.005, 0.4, seg=8, center=(10 + 0.02 * i, 0, 0.2)) for i in range(18)]
    m = compute_mesh_detail_metrics(*_merge(*blocks, *spokes))
    assert m["cuboid_part_ratio"] < 0.2  # by count: 3 of 21 parts
    assert m["cuboid_area_ratio"] > 0.95  # by area: the three blocks are the asset
    budget = {"tier": "mid", "max_cuboid_area_ratio": 0.6}
    assert "DETAIL_CUBOID_AREA" in _codes(evaluate_detail_budget(m, budget))


# ------------------------------------------------------------------ plain panels


def _wall_with_holes(width=8.0, height=3.0, holes=()):
    """Flat wall in XZ as a grid of 0.5 m cells, minus the cells inside ``holes``."""
    nx, nz = int(width / 0.5), int(height / 0.5)
    v, f = _grid_wall(width, height, nx, nz)

    def inside(i, k):
        x, z = (i + 0.5) * 0.5, (k + 0.5) * 0.5
        return any(x0 <= x <= x1 and z0 <= z <= z1 for x0, z0, x1, z1 in holes)

    faces = [face for n, face in enumerate(f) if not inside(n % nx, n // nx)]
    return v, faces


def test_blank_wall_is_plain_and_cut_openings_break_it() -> None:
    blank = compute_mesh_detail_metrics(*_wall_with_holes())
    assert blank["plain_area_ratio"] > 0.95
    # A row of tall windows with 0.5 m piers (the typical old-school classroom wall).
    windows = [(0.5 + 1.5 * i, 0.5, 1.5 + 1.5 * i, 2.5) for i in range(5)]
    cut = compute_mesh_detail_metrics(*_wall_with_holes(holes=windows))
    assert cut["plain_area_ratio"] == 0.0
    budget = {"tier": "hero", "max_plain_area_ratio": 0.4}
    assert "DETAIL_PLAIN_PANELS" in _codes(evaluate_detail_budget(blank, budget))
    assert "DETAIL_PLAIN_PANELS" not in _codes(evaluate_detail_budget(cut, budget))


def test_floors_and_gentle_curves_are_not_plain_wall_panels() -> None:
    floor_v, floor_f = _grid_wall(6.0, 6.0, 12, 12)
    floor = [(x, z, 0.0) for x, _, z in floor_v]  # lay it flat
    assert compute_mesh_detail_metrics(floor, floor_f)["plain_area_ratio"] == 0.0
    # A vault: every step is under 2 deg but the panel turns 90 deg in total.
    n = 60
    verts = []
    for k in range(n + 1):
        a = math.pi / 2 * k / n
        for x in (0.0, 6.0):
            verts.append((x, 3 * math.cos(a), 3 * math.sin(a)))
    faces = [[2 * k, 2 * k + 1, 2 * k + 3, 2 * k + 2] for k in range(n)]
    assert compute_mesh_detail_metrics(verts, faces)["plain_area_ratio"] == 0.0


# ------------------------------------------------------------------ outline / spread / angles


def test_silhouette_complexity_rectangle_vs_gable() -> None:
    box = compute_mesh_detail_metrics(*_box((0, 0, 1.5), (6, 4, 3)))
    assert box["silhouette"]["front"] == pytest.approx(1.0, abs=0.05)
    # Add a gable roof prism on top.
    v, f = _box((0, 0, 1.5), (6, 4, 3))
    roof_v = [(-3, -2, 3), (3, -2, 3), (3, 2, 3), (-3, 2, 3), (-3, 0, 5), (3, 0, 5)]
    roof_f = [[0, 1, 5, 4], [2, 3, 4, 5], [0, 4, 3], [1, 2, 5], [0, 3, 2, 1]]
    gable = compute_mesh_detail_metrics(*_merge((v, f), (roof_v, roof_f)))
    assert gable["silhouette"]["side"] > 1.15
    budget = {"tier": "hero", "min_silhouette_complexity": 1.1}
    assert "DETAIL_FLAT_OUTLINE" in _codes(evaluate_detail_budget(box, budget))
    assert "DETAIL_FLAT_OUTLINE" not in _codes(evaluate_detail_budget(gable, budget))
    assert gable["non_orthogonal_ratio"] > 0.15 and box["non_orthogonal_ratio"] == 0.0


def test_uniform_parts_are_flagged() -> None:
    same = [_box((i * 0.5, 0, 0), (0.3, 0.3, 0.3)) for i in range(8)]
    m = compute_mesh_detail_metrics(*_merge(*same))
    assert m["part_size_spread"] == pytest.approx(0.0, abs=1e-6)
    assert "DETAIL_UNIFORM_PARTS" in _codes(
        evaluate_detail_budget(m, {"tier": "mid", "min_part_size_spread": 0.3})
    )
    mixed = same + [_box((0, 2, 0), (2.0, 0.1, 2.0)), _box((0, 3, 0), (0.02, 0.02, 0.02))]
    assert compute_mesh_detail_metrics(*_merge(*mixed))["part_size_spread"] > 0.3


# ------------------------------------------------------------------ material x screen matrix


def test_roof_tile_and_bark_get_their_own_groups() -> None:
    assert geometry_group("SLOT_ROOF_TILE") == "roof"
    assert geometry_group("SLOT_FLOOR_TILE") == "masonry"
    assert geometry_group("SLOT_TREE_BARK") == "bark"
    assert geometry_group("SLOT_FOLIAGE_LEAF") == "foliage"


def test_monolithic_masonry_flagged_near_but_left_to_normal_map_far() -> None:
    wall = _wall_with_holes(4.0, 3.0)
    m = compute_mesh_detail_metrics(*wall, face_materials=["SLOT_BRICK_RED"] * len(wall[1]))
    near = resolve_detail_budget({"id": "w", "tier": "hero"})
    near["relief_geometry_min_m"] = 0.004  # 2 px at the closest camera
    codes = _codes(evaluate_detail_budget(m, near, label="w"))
    assert "DETAIL_MONOLITHIC_MASONRY" in codes
    assert "DETAIL_PLAIN_MASONRY" in codes
    far = dict(near, relief_geometry_min_m=0.05)  # joints are sub-pixel: normal map is enough
    codes_far = _codes(evaluate_detail_budget(m, far, label="w"))
    relief = {"DETAIL_MONOLITHIC_MASONRY", "DETAIL_PLAIN_MASONRY", "DETAIL_FLAT_MASONRY"}
    assert not codes_far & relief
    # Displacement still stands in for modelled units.
    disp = _codes(evaluate_detail_budget(m, near, has_displacement=True, label="w"))
    assert "DETAIL_MONOLITHIC_MASONRY" not in disp


def test_individual_bricks_satisfy_the_masonry_units_rule() -> None:
    bricks = [
        _box((0.25 * i + (0.125 if k % 2 else 0), 0, 0.07 * k), (0.23, 0.11, 0.06))
        for k in range(14)
        for i in range(8)
    ]
    mesh = _merge(*bricks)
    m = compute_mesh_detail_metrics(*mesh, face_materials=["SLOT_BRICK_RED"] * len(mesh[1]))
    budget = resolve_detail_budget({"id": "b", "tier": "hero"})
    budget["relief_geometry_min_m"] = 0.004
    assert "DETAIL_MONOLITHIC_MASONRY" not in _codes(evaluate_detail_budget(m, budget))


def test_one_smooth_crown_is_a_foliage_blob() -> None:
    seg = 16
    verts, faces = [], []
    for i in range(seg + 1):
        th = math.pi * i / seg
        for j in range(seg):
            ph = 2 * math.pi * j / seg
            r = 2 * math.sin(th)
            verts.append((r * math.cos(ph), r * math.sin(ph), 2 * math.cos(th)))
    for i in range(seg):
        for j in range(seg):
            a, b = i * seg + j, i * seg + (j + 1) % seg
            faces.append([a, b, b + seg, a + seg])
    m = compute_mesh_detail_metrics(verts, faces, face_materials=["SLOT_FOLIAGE_LEAF"] * len(faces))
    budget = resolve_detail_budget({"id": "t", "tier": "hero", "collection": "04_Foliage"})
    assert "DETAIL_BLOB_FOLIAGE" in _codes(evaluate_detail_budget(m, budget))


def test_single_sided_glass_is_paper() -> None:
    pane = _grid_wall(1.0, 1.2)
    m = compute_mesh_detail_metrics(*pane, face_materials=["SLOT_GLASS_CLEAR"])
    budget = resolve_detail_budget({"id": "g", "tier": "mid"})
    assert "DETAIL_PAPER_GLASS" in _codes(evaluate_detail_budget(m, budget))
    thick = _box((0, 0, 0), (1.0, 0.006, 1.2))
    m2 = compute_mesh_detail_metrics(*thick, face_materials=["SLOT_GLASS_CLEAR"] * 6)
    assert "DETAIL_PAPER_GLASS" not in _codes(evaluate_detail_budget(m2, budget))


# ------------------------------------------------------------------ budgets / strict


def test_screen_bevel_applies_to_declared_tiers_too() -> None:
    manifest = {
        "cameras": [
            {
                "id": "Cam_A",
                "location_m": [0.0, -3.0, 1.2],
                "rotation_deg": [90.0, 0.0, 0.0],
                "focal_length_mm": 35.0,
                "resolution": [1920, 1080],
            }
        ],
        "assets": [],
        "placements": [],
    }
    asset = {
        "id": "a",
        "tier": "hero",
        "dimensions_m": {"width_x": 0.5, "depth_y": 0.5, "height_z": 0.5},
        "location_m": [0.0, 0.0, 1.0],
    }
    manifest["assets"].append(asset)
    b = resolve_detail_budget(asset, manifest)
    if b.get("bevel_source") == "screen":  # placement visible to the camera
        assert 0.0 < b["min_bevel_m"] < 0.02
    assert b["tier"] == "hero"


def test_architecture_is_no_longer_exempt_from_block_rules() -> None:
    arch = resolve_detail_budget({"id": "w", "tier": "hero", "collection": "01_Architecture"})
    assert arch["max_cuboid_area_ratio"] is not None
    assert arch["max_plain_area_ratio"] is not None
    assert arch["min_silhouette_complexity"] is not None


@pytest.mark.parametrize(
    ("value", "strict"),
    [(None, True), ("1", True), ("0", False), ("false", False), ("no", False), ("yes", True)],
)
def test_strict_is_the_default(monkeypatch, value, strict) -> None:
    if value is None:
        monkeypatch.delenv("DETAIL_AUDIT_STRICT", raising=False)
    else:
        monkeypatch.setenv("DETAIL_AUDIT_STRICT", value)
    assert detail_audit_strict() is strict


def test_outline_floor_skips_solid_stairs_and_retaining_walls_only() -> None:
    def floor(piece: str | None, **extra):
        asset = {"id": "a", "tier": "hero", "collection": "01_Architecture", **extra}
        if piece:
            asset["generated_by"] = {"kit": "hillside", "piece": piece}
        return resolve_detail_budget(asset)["min_silhouette_complexity"]

    assert floor("stair_flight") is None
    assert floor("retaining_wall") is None
    # Buildings keep the floor, and a manifest may still ask for one on a stair.
    assert floor(None) == floor("facade_wall") == pytest.approx(1.8)
    asked = floor("stair_flight", detail_budget={"min_silhouette_complexity": 1.4})
    assert asked == pytest.approx(1.4)
