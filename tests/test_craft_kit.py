"""craft_kit pure geometry: profiles, mitred sweeps, lofts, legs and brick bonds (no Blender)."""

from __future__ import annotations

import math

import pytest

from blender_lib.craft_kit import (
    MOLDING_KINDS,
    brick_course_layout,
    dome_profile,
    ease_polygon_corners,
    lathe_rings,
    loft_mesh,
    molding_profile,
    profiled_slab_rings,
    rect_path,
    rounded_rect_loop,
    rounded_rect_profile,
    rr_lathe_rings,
    signed_area,
    subtract_rects,
    sweep_rings,
    tapered_leg_rings,
    turned_profile,
)
from blender_lib.detail_metrics import (
    compute_mesh_detail_metrics,
    evaluate_detail_budget,
    resolve_detail_budget,
)


def _merge(*meshes):
    verts, faces = [], []
    for v, f in meshes:
        off = len(verts)
        verts.extend(v)
        faces.extend([[i + off for i in face] for face in f])
    return verts, faces


def test_rounded_rect_profile_is_ccw_and_constant_count() -> None:
    big = rounded_rect_profile(0.05, 0.04, 0.006, segments=3)
    tiny = rounded_rect_profile(0.05, 0.04, 0.0, segments=3)
    assert len(big) == len(tiny) == 16
    assert signed_area(big) > 0
    assert signed_area(big) < 0.05 * 0.04
    assert abs(signed_area(tiny) - 0.05 * 0.04) < 1e-6


def test_ease_polygon_corners_removes_right_angles() -> None:
    sq = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
    eased = ease_polygon_corners(sq, 0.01)
    assert len(eased) == 8
    for i in range(len(eased)):
        p0, p1, p2 = eased[i - 1], eased[i], eased[(i + 1) % len(eased)]
        d1 = (p1[0] - p0[0], p1[1] - p0[1])
        d2 = (p2[0] - p1[0], p2[1] - p1[1])
        cos = (d1[0] * d2[0] + d1[1] * d2[1]) / (math.hypot(*d1) * math.hypot(*d2))
        assert math.degrees(math.acos(max(-1, min(1, cos)))) <= 45.0 + 1e-6


@pytest.mark.parametrize("kind", MOLDING_KINDS)
def test_molding_profiles_are_closed_ccw_and_within_bounds(kind: str) -> None:
    p = molding_profile(kind, 0.04, 0.06)
    assert len(p) >= 5
    assert signed_area(p) > 0
    assert all(-1e-9 <= s <= 0.04 + 1e-9 and -1e-9 <= t <= 0.06 + 1e-9 for s, t in p)


def test_molding_rejects_unknown_kind() -> None:
    with pytest.raises(ValueError):
        molding_profile("gothic", 0.04, 0.06)


def test_mitred_frame_corners_meet_and_keep_width() -> None:
    prof = [(0.0, 0.0), (0.05, 0.0), (0.05, 0.03), (0.0, 0.03)]  # 5 cm rail, 3 cm deep
    path = rect_path((0, 0, 0), (1, 0, 0), (0, 1, 0), 1.0, 0.8)
    rings = sweep_rings(prof, path, up=(0, 0, 1), closed_path=True)
    # Corner 0 is the outer corner (0,0); the inner corner of the mitre is at (+5cm, +5cm).
    inner = rings[0][1]
    assert inner[0] == pytest.approx(0.05) and inner[1] == pytest.approx(0.05)
    # Profile t maps to +Z (frame depth).
    assert rings[0][2][2] == pytest.approx(0.03)


def test_swept_frame_is_not_a_box_assembly() -> None:
    prof = molding_profile("ovolo", 0.05, 0.035)
    path = rect_path((0, 0, 0), (1, 0, 0), (0, 1, 0), 0.9, 1.3)
    verts, faces = loft_mesh(sweep_rings(prof, path, closed_path=True), closed_path=True)
    m = compute_mesh_detail_metrics(verts, faces)
    assert m["subparts"] == 1
    assert m["box_parts"] == 0
    assert m["cuboid_parts"] == 0
    assert m["sharp_edge_ratio"] < 0.25


def test_loft_winding_is_outward_regardless_of_ring_order() -> None:
    rings = tapered_leg_rings((0, 0), 0.0, 0.7, (0.045, 0.045), (0.03, 0.03))
    for rr in (rings, rings[::-1]):
        verts, faces = loft_mesh(rr)
        m = compute_mesh_detail_metrics(verts, faces)
        # A consistently wound closed solid: no feature edge measured as a fold-back.
        assert m["sharp_edge_ratio"] < 0.05
        assert m["cuboid_parts"] == 0


def test_tapered_leg_cant_moves_the_foot_not_the_top() -> None:
    straight = tapered_leg_rings((0, 0), 0.0, 0.7, (0.04, 0.04), (0.03, 0.03))
    canted = tapered_leg_rings((0, 0), 0.0, 0.7, (0.04, 0.04), (0.03, 0.03), cant_deg=(6, 0))

    def centre(ring):
        return tuple(sum(p[i] for p in ring) / len(ring) for i in range(3))

    assert centre(canted[-1]) == pytest.approx(centre(straight[-1]), abs=1e-9)
    foot_dy = centre(canted[0])[1] - centre(straight[0])[1]
    assert abs(foot_dy) > 0.05  # ~0.7 m * sin(6 deg)


def test_profiled_slab_and_turned_parts_have_round_edges() -> None:
    slab = loft_mesh(profiled_slab_rings((0, 0), 0.7, (1.1, 0.5)))
    knob = loft_mesh(lathe_rings(dome_profile(0.012, 0.01), origin=(0, -0.3, 0.6), axis=(0, -1, 0)))
    spindle = loft_mesh(lathe_rings(turned_profile(0.3, 0.015, 0.009), origin=(0.4, 0, 0)))
    for mesh in (slab, knob, spindle):
        m = compute_mesh_detail_metrics(*mesh)
        assert m["box_parts"] == 0
        assert m["sharp_edge_ratio"] < 0.35


def test_subtract_rects_preserves_area_and_avoids_holes() -> None:
    full = (0.0, 2.4, 0.0, 3.6)
    hole = (0.3, 2.1, 0.85, 2.65)
    rects = subtract_rects(full, [hole])
    area = sum((b - a) * (d - c) for a, b, c, d in rects)
    assert area == pytest.approx(2.4 * 3.6 - 1.8 * 1.8)
    for a, b, c, d in rects:
        assert (
            min(b, hole[1]) - max(a, hole[0]) <= 1e-9 or min(d, hole[3]) - max(c, hole[2]) <= 1e-9
        )


@pytest.mark.parametrize("bond", ["stretcher", "english", "flemish"])
def test_brick_layout_bounds_joints_and_openings(bond: str) -> None:
    hole = (0.30, 2.10, 0.85, 2.65)
    bricks = brick_course_layout(2.4, 3.6, bond=bond, openings=[hole])
    assert len(bricks) > 200
    courses = sorted({round(z0, 6) for _, _, z0, _, _ in bricks})
    assert courses[1] - courses[0] == pytest.approx(0.075)
    for u0, u1, z0, z1, _ in bricks:
        assert -1e-9 <= u0 < u1 <= 2.4 + 1e-9
        assert z1 <= 3.6 + 1e-9
        assert u1 - u0 >= 0.035 - 1e-9
        overlap_u = min(u1, hole[1]) - max(u0, hole[0])
        overlap_z = min(z1, hole[3]) - max(z0, hole[2])
        assert overlap_u <= 1e-9 or overlap_z <= 1e-9
    # Perpend joints are staggered: course 0 and 1 do not share their first vertical joint.
    first = [min(u1 for u0, u1, z0, _, _ in bricks if round(z0, 6) == c) for c in courses[:2]]
    assert abs(first[0] - first[1]) > 0.02
    # Within one course no two bricks overlap.
    row = sorted((u0, u1) for u0, u1, z0, _, _ in bricks if round(z0, 6) == courses[0])
    assert all(b0 >= a1 - 1e-9 for (_, a1), (b0, _) in zip(row[:-1], row[1:], strict=True))


def test_toolkit_parts_pass_a_hero_budget_where_boxes_fail() -> None:
    """A leg+top+frame assembly from the kit beats the same silhouette made of boxes."""
    legs = [
        loft_mesh(tapered_leg_rings((x, y), 0.0, 0.72, (0.045, 0.045), (0.03, 0.03)))
        for x in (-0.5, 0.5)
        for y in (-0.2, 0.2)
    ]
    top = loft_mesh(profiled_slab_rings((0, 0), 0.72, (1.14, 0.5), corner_segments=4))
    apron_prof = molding_profile("bead", 0.02, 0.08)
    aprons = [
        loft_mesh(sweep_rings(apron_prof, [(-0.48, y, 0.62), (0.48, y, 0.62)]))
        for y in (-0.21, 0.21)
    ]
    knobs = [
        loft_mesh(
            lathe_rings(
                turned_profile(0.03, 0.012, 0.006),
                origin=(x, -0.22, 0.66),
                axis=(0, -1, 0),
                segments=16,
            )
        )
        for x in (-0.3, -0.1, 0.1, 0.3)
    ]
    rails = [
        loft_mesh(
            lathe_rings(
                turned_profile(0.96, 0.014, 0.010, beads=(0.2, 0.5, 0.8)),
                origin=(-0.48, y, 0.12),
                axis=(1, 0, 0),
                segments=12,
            )
        )
        for y in (-0.2, 0.2)
    ]
    m = compute_mesh_detail_metrics(*_merge(*legs, top, *aprons, *knobs, *rails))
    budget = resolve_detail_budget({"id": "desk", "tier": "mid"})
    assert evaluate_detail_budget(m, budget) == []
    assert m["box_parts"] == 0


def test_wide_stile_frame_with_high_fill_is_not_a_cuboid() -> None:
    """A frame covers most of its bbox (fill > 0.5) but has a hole: never a solid block."""
    prof = [(0.0, 0.0), (0.12, 0.0), (0.12, 0.02), (0.0, 0.02)]  # 12 cm stiles
    path = rect_path((0, 0, 0), (1, 0, 0), (0, 1, 0), 0.40, 0.45)
    verts, faces = loft_mesh(sweep_rings(prof, path, closed_path=True), closed_path=True)
    m = compute_mesh_detail_metrics(verts, faces)
    assert m["subparts"] == 1
    assert m["cuboid_parts"] == 0
    # The same outline as a solid slab is a cuboid.
    slab = loft_mesh(profiled_slab_rings((0, 0), 0.0, (0.40, 0.45), corner_segments=1))
    assert compute_mesh_detail_metrics(*slab)["cuboid_parts"] == 1


def test_rounded_box_rings_keep_size_and_ease_every_edge() -> None:
    from blender_lib.craft_kit import rounded_box_rings

    axes = ((1.0, 0.0, 0.0), (0.0, 0.0, 1.0), (0.0, -1.0, 0.0))  # a panel facing -Y
    rings = rounded_box_rings((0.0, 0.0, 0.5), axes, (0.4, 0.3, 0.02), radius=0.004)
    pts = [p for r in rings for p in r]
    xs, ys, zs = zip(*pts, strict=True)
    assert max(xs) - min(xs) == pytest.approx(0.4, abs=1e-6)
    assert max(ys) - min(ys) == pytest.approx(0.02, abs=1e-6)
    assert max(zs) - min(zs) == pytest.approx(0.3, abs=1e-6)
    met = compute_mesh_detail_metrics(*loft_mesh(rings))
    assert met["box_area_ratio"] == 0.0
    assert met["sharp_edge_ratio"] == 0.0


def test_rod_profile_has_eased_ends_and_spans_length() -> None:
    from blender_lib.craft_kit import rod_profile

    prof = rod_profile(0.08, 0.006, 0.004)
    assert prof[0][1] == pytest.approx(0.0)
    assert prof[-1][1] == pytest.approx(0.08)
    assert prof[0][0] < 0.006 and prof[-1][0] < 0.004  # shoulders curl toward the axis
    assert all(b[1] >= a[1] - 1e-12 for a, b in zip(prof, prof[1:], strict=False))
    met = compute_mesh_detail_metrics(*loft_mesh(lathe_rings(prof, segments=12)))
    assert met["sharp_edge_ratio"] <= 0.25


def test_blade_rings_taper_and_stay_unboxy() -> None:
    from blender_lib.craft_kit import blade_rings

    rings = blade_rings(
        (0.0, 0.0, 0.0), (0.0, 0.0, 0.12), [0.004, 0.012, 0.010, 0.002], 0.002, (0.0, -1.0, 0.0)
    )
    assert len(rings) == 4
    zs = [p[2] for r in rings for p in r]
    assert min(zs) == pytest.approx(0.0) and max(zs) == pytest.approx(0.12)
    xs = [p[0] for p in rings[1]]
    assert max(xs) - min(xs) == pytest.approx(0.012, abs=1e-6)
    ys = [p[1] for p in rings[1]]
    assert max(ys) - min(ys) == pytest.approx(0.002, abs=1e-6)
    met = compute_mesh_detail_metrics(*loft_mesh(rings))
    assert met["cuboid_parts"] == 0


def test_add_ring_builds_a_closed_torus_with_a_hole() -> None:
    from blender_lib.craft_kit import add_ring, rounded_rect_profile

    class _BM:
        def __init__(self) -> None:
            self.verts = _Seq()
            self.faces = _Seq()

    class _Seq(list):
        def new(self, arg):  # noqa: ANN001
            item = type("E", (), {"verts": arg, "co": arg, "material_index": 0})()
            self.append(item)
            return item

    bm = _BM()
    sec = rounded_rect_profile(0.01, 0.006, 0.002, segments=2, center=(0.2, 0.0))
    add_ring(bm, sec, origin=(0.0, 0.0, 0.0), axis=(0.0, -1.0, 0.0), segments=24)
    index = {id(v): i for i, v in enumerate(bm.verts)}
    verts = [v.co for v in bm.verts]
    faces = [[index[id(v)] for v in f.verts] for f in bm.faces]
    assert len(faces) == 24 * len(sec)  # closed both ways: no caps
    met = compute_mesh_detail_metrics(verts, faces)
    assert met["subparts"] == 1 and met["cuboid_parts"] == 0


def test_rr_lathe_morphs_tin_corner_into_round_neck_and_stays_unboxy():
    tight = rounded_rect_loop(0.02, 0.02, 0.003, corner_segments=4)
    round_ = rounded_rect_loop(0.008, 0.008, 0.05, corner_segments=4)
    assert len(tight) == len(round_) == 20
    assert all(abs(math.hypot(x, y) - 0.008) < 1e-9 for x, y in round_)
    profile = [
        (0.010, 0.0),
        (0.0, 0.002),
        (0.0, 0.040),
        (0.004, 0.046),
        (0.012, 0.050),
        (0.012, 0.060),
        (0.014, 0.060),
    ]
    rings = rr_lathe_rings(profile, 0.021, 0.021, 0.004)
    assert len(rings) == len(profile)
    assert all(
        abs(p[2] - z) < 1e-12 for ring, (_, z) in zip(rings, profile, strict=True) for p in ring
    )
    verts, faces = loft_mesh(rings)
    met = compute_mesh_detail_metrics(verts, faces)
    assert met["subparts"] == 1 and met["cuboid_parts"] == 0
