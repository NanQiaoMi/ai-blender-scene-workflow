"""E1 feature checklist: measured on synthetic meshes, judged, and wired into the asset loop."""

from __future__ import annotations

import json
from pathlib import Path

from blender_lib.feature_check import (
    MeshFaces,
    check_features,
    features_hash,
    measure_levels,
    measure_relief,
    measure_roof_planes,
    validate_features,
)
from tools import asset_loop as al


class Soup:
    """Tiny mesh builder: separate boxes / quads appended to one vertex+face soup."""

    def __init__(self) -> None:
        self.verts: list[tuple[float, float, float]] = []
        self.faces: list[tuple[int, ...]] = []
        self.mats: list[str] = []

    def box(self, lo, hi, mat: str = "") -> Soup:
        (x0, y0, z0), (x1, y1, z1) = lo, hi
        b = len(self.verts)
        self.verts += [
            (x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
            (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1),
        ]  # fmt: skip
        quads = [
            (0, 3, 2, 1),  # bottom (-z)
            (4, 5, 6, 7),  # top (+z)
            (0, 1, 5, 4),  # -y
            (2, 3, 7, 6),  # +y
            (1, 2, 6, 5),  # +x
            (3, 0, 4, 7),  # -x
        ]
        for q in quads:
            self.faces.append(tuple(b + i for i in q))
            self.mats.append(mat)
        return self

    def poly(self, pts, mat: str = "") -> Soup:
        b = len(self.verts)
        self.verts += [tuple(p) for p in pts]
        self.faces.append(tuple(range(b, b + len(pts))))
        self.mats.append(mat)
        return self

    def check(self, features, family_map=None):
        return check_features(features, self.verts, self.faces, self.mats, family_map)


def _hip_roof(soup: Soup, L=10.0, W=6.0, z=6.0, h=2.0, ridge=4.0) -> Soup:
    x0, x1, y0, y1 = -L / 2, L / 2, -W / 2, W / 2
    r0, r1 = -ridge / 2, ridge / 2
    soup.poly([(x0, y0, z), (x1, y0, z), (r1, 0, z + h), (r0, 0, z + h)])  # front slope
    soup.poly([(x1, y1, z), (x0, y1, z), (r0, 0, z + h), (r1, 0, z + h)])  # back slope
    soup.poly([(x1, y0, z), (x1, y1, z), (r1, 0, z + h)])  # +x hip
    soup.poly([(x0, y1, z), (x0, y0, z), (r0, 0, z + h)])  # -x hip
    return soup


def _gable_roof(soup: Soup, L=10.0, W=6.0, z=6.0, h=2.0) -> Soup:
    x0, x1, y0, y1 = -L / 2, L / 2, -W / 2, W / 2
    soup.poly([(x0, y0, z), (x1, y0, z), (x1, 0, z + h), (x0, 0, z + h)])
    soup.poly([(x1, y1, z), (x0, y1, z), (x0, 0, z + h), (x1, 0, z + h)])
    soup.poly([(x1, y0, z), (x1, y1, z), (x1, 0, z + h)])  # vertical gable end walls
    soup.poly([(x0, y1, z), (x0, y0, z), (x0, 0, z + h)])
    return soup


def _stairs(n: int, width=3.0, rise=0.16, run=0.36, cheeks=True) -> Soup:
    s = Soup()
    for i in range(n):
        s.box((-width / 2, i * run, 0.0), (width / 2, (i + 1) * run, (i + 1) * rise))
    if cheeks:  # narrow cheek walls each side: their tops must not count as treads
        top = n * rise + 0.55
        s.box((-width / 2 - 0.45, 0.0, 0.0), (-width / 2, n * run, top))
        s.box((width / 2, 0.0, 0.0), (width / 2 + 0.45, n * run, top))
    return s


# ------------------------------------------------------------------ measures


def test_roof_planes_tells_hip_from_gable() -> None:
    hip = measure_roof_planes(MeshFaces(*_parts(_hip_roof(Soup()))), {})
    gable = measure_roof_planes(MeshFaces(*_parts(_gable_roof(Soup()))), {})
    assert hip["value"] == 4 and hip["directions"] == ["+x", "+y", "-x", "-y"]
    assert gable["value"] == 2 and gable["directions"] == ["+y", "-y"]


def _parts(s: Soup):
    return s.verts, s.faces, s.mats


def test_levels_counts_treads_not_cheek_walls() -> None:
    s = _stairs(28)
    feat = {"min_area_m2": 0.5, "min_span_m": 2.0}
    # the cheek-wall tops are long and wide enough to look like a level ...
    assert measure_levels(MeshFaces(*_parts(s)), feat)["value"] == 29
    # ... so a stair feature limits itself to the flight
    m = measure_levels(MeshFaces(*_parts(s)), {**feat, "where": {"x_m": [-1.4, 1.4]}})
    assert m["value"] == 28
    assert set(m["rises"]) == {0.16}


def test_relief_separates_flat_wall_from_wall_with_piers() -> None:
    flat = Soup().box((-5, -0.12, 0), (5, 0.12, 7))
    piers = Soup().box((-5, -0.12, 0), (5, 0.12, 7))
    for x in (-4.5, -1.5, 1.5, 4.5):
        piers.box((x - 0.25, -0.32, 0), (x + 0.25, -0.12, 7))  # 0.2 m proud of the wall
    piers.box((-5, -0.2, 0), (5, -0.12, 0.7))  # plinth band
    f = {"side": "-y"}
    m_flat = measure_relief(MeshFaces(*_parts(flat)), f)
    m_piers = measure_relief(MeshFaces(*_parts(piers)), f)
    assert m_flat["depth_m"] == 0.0 and m_flat["off_plane"] == 0.0
    assert m_piers["depth_m"] >= 0.19 and m_piers["off_plane"] > 0.15


# ------------------------------------------------------------------ check / judge


def test_check_features_judges_and_says_what_to_fix() -> None:
    s = Soup().box((-5, -0.12, 0), (5, 0.12, 7))
    s.box((-4.75, -0.32, 0), (-4.25, -0.12, 7))  # one pier only
    _gable_roof(s, z=7.0)
    feats = [
        {
            "name": "piers",
            "kind": "count",
            "priority": "P0",
            "dims_m": {"x": [0.3, 0.7], "y": [0.12, 0.4], "z": [6, 8]},
            "expect": {"min": 4, "max": 6},
        },
        {"name": "hip_roof", "kind": "roof_planes", "expect": {"min": 4, "max": 4}},
        {"name": "facade", "kind": "relief", "side": "-y", "expect": {"depth_min_m": 0.15}},
        {"name": "size", "kind": "bbox", "expect": {"x": [9.5, 10.5], "z": [8.5, 9.5]}},
    ]
    rows = {r["name"]: r for r in s.check(feats)}
    assert rows["piers"]["ok"] is False and rows["piers"]["measured"]["value"] == 1
    assert "add 3 more" in rows["piers"]["fix"]
    assert rows["hip_roof"]["ok"] is False and "add 2 more" in rows["hip_roof"]["fix"]
    # one pier is < 5% of the front: the facade still reads as a flat wall
    assert rows["facade"]["ok"] is False and "relief depth" in rows["facade"]["fix"]
    assert rows["size"]["ok"] is True


def test_count_free_xy_accepts_piers_on_side_walls() -> None:
    s = Soup().box((4.8, -0.25, 0), (5.0, 0.25, 7))  # 0.2 x 0.5: rotated pier
    feat = {"name": "p", "kind": "count", "dims_m": {"x": [0.4, 0.6], "y": [0.1, 0.3]}}
    assert s.check([{**feat, "expect": {"min": 1}}])[0]["ok"] is False
    assert s.check([{**feat, "free_xy": True, "expect": {"min": 1}}])[0]["ok"] is True


def test_where_filters_by_family_and_height() -> None:
    s = Soup().box((0, 0, 0), (1, 1, 0.6), mat="SLOT_Stone").box((0, 0, 0.6), (1, 1, 3), "SLOT_B")
    fam = {"SLOT_Stone": "stone", "SLOT_B": "brick"}
    feat = {
        "name": "plinth",
        "kind": "bbox",
        "where": {"family": "stone"},
        "expect": {"z": [0.5, 0.9]},
    }
    assert s.check([feat], fam)[0]["ok"] is True
    feat["where"] = {"z_m": [0.0, 3.0]}
    assert s.check([feat], fam)[0]["ok"] is False


def test_validate_features_reports_bad_entries() -> None:
    errs = validate_features(
        [
            {"name": "a", "kind": "count", "expect": {"min": 1}},
            {"name": "a", "kind": "levels", "expect": {"min": 1}},
            {"name": "b", "kind": "sparkle", "expect": {"min": 1}},
            {"name": "c", "kind": "relief", "side": "up", "expect": {"depth_min_m": 0.1}},
            {"name": "d", "kind": "bbox"},
        ]
    )
    assert any("count needs dims_m or size_m" in e for e in errs)
    assert any("duplicate" in e for e in errs)
    assert any("kind must be" in e for e in errs)
    assert any("side must be" in e for e in errs)
    assert any("missing expect" in e for e in errs)


# ------------------------------------------------------------------ asset loop


def _iter_dir(tmp_path: Path, rows, feats, issues=()) -> Path:
    d = tmp_path / "iter_001"
    d.mkdir()
    measure = {
        "status": "ok",
        "issues": list(issues),
        "parts": [],
        "bbox": {"dims": [1, 1, 1]},
        "features": rows,
        "features_hash": features_hash(feats),
    }
    (d / "measure.json").write_text(json.dumps(measure), encoding="utf-8")
    return d


def test_asset_without_any_target_never_passes(tmp_path: Path) -> None:
    asset = {"id": "x", "dimensions_m": {}}
    rep = al.score_iteration(asset, _iter_dir(tmp_path, [], []), None)
    assert rep["verdict"]["passed"] is False and rep["verdict"]["target"] == "none"


def test_features_alone_are_a_target_and_gate_the_verdict(tmp_path: Path) -> None:
    feats = [{"name": "steps", "kind": "levels", "expect": {"min": 28, "max": 32}}]
    asset = {"id": "x", "dimensions_m": {}, "breakdown": {"features": feats}}
    bad = [{"name": "steps", "kind": "levels", "ok": False, "measured": {"value": 18},
            "expect": {"min": 28}, "fix": "add 10 more", "priority": "P0"}]  # fmt: skip
    rep = al.score_iteration(asset, _iter_dir(tmp_path, bad, feats), None)
    v = rep["verdict"]
    assert v["target"] == "features" and v["features"] == "0/1" and v["passed"] is False
    assert rep["fixes"][0]["metric"] == "feature_levels"
    assert rep["fixes"][0]["target"] == "x:steps"

    good = [{**bad[0], "ok": True, "fix": ""}]
    (tmp_path / "iter_001" / "measure.json").unlink()
    (tmp_path / "iter_001").rmdir()
    rep = al.score_iteration(asset, _iter_dir(tmp_path, good, feats), None)
    assert rep["verdict"]["passed"] is True


def test_changed_feature_list_marks_the_measure_stale(tmp_path: Path) -> None:
    old = [{"name": "steps", "kind": "levels", "expect": {"min": 18}}]
    new = [{"name": "steps", "kind": "levels", "expect": {"min": 28}}]
    rows = [{"name": "steps", "kind": "levels", "ok": True, "measured": {"value": 18}}]
    asset = {"id": "x", "dimensions_m": {}, "breakdown": {"features": new}}
    rep = al.score_iteration(asset, _iter_dir(tmp_path, rows, old), None)
    assert rep["features"]["stale"] is True and rep["verdict"]["passed"] is False
    assert rep["fixes"][0]["metric"] == "feature_stale"


def test_shot_targets_lists_element_assets_and_their_target() -> None:
    manifest = {
        "assets": [
            {"id": "roof", "breakdown": {"features": [{"name": "hip"}]}},
            {"id": "tree"},
        ],
        "cameras": [
            {
                "id": "Cam_A",
                "shot_spec": {
                    "elements": [
                        {"id": "hip_roof", "priority": "P0", "assets": ["roof"]},
                        {"id": "trees", "priority": "P1", "assets": ["tree", "gone"]},
                    ]
                },
            }
        ],
    }
    rows = al.shot_targets(manifest, Path("/nonexistent"))
    assert [(r["asset"], r["features"]) for r in rows] == [("roof", 1), ("tree", 0)]


def _cylinder(soup: Soup, cx: float, r: float, h: float, n: int = 16) -> Soup:
    import math

    b = len(soup.verts)
    for i in range(n):
        a = 2 * math.pi * i / n
        soup.verts += [(cx + r * math.cos(a), r * math.sin(a), 0.0)]
        soup.verts += [(cx + r * math.cos(a), r * math.sin(a), h)]
    for i in range(n):
        j = (i + 1) % n
        soup.faces.append((b + 2 * i, b + 2 * j, b + 2 * j + 1, b + 2 * i + 1))
        soup.mats.append("")
    return soup


def test_count_shape_tells_square_pier_from_round_column() -> None:
    s = Soup().box((-2.2, -0.3, 0), (-1.6, 0.3, 3.2))  # square pier 0.6 x 0.6
    _cylinder(s, 2.0, 0.3, 3.2)  # round column, same bbox
    base = {"kind": "count", "dims_m": {"x": [0.5, 0.7], "y": [0.5, 0.7], "z": [3, 3.5]}}
    rows = s.check(
        [
            {**base, "name": "any", "expect": {"min": 2}},
            {**base, "name": "sq", "shape": "square", "expect": {"min": 2}},
            {**base, "name": "rd", "shape": "round", "expect": {"min": 1, "max": 1}},
        ]
    )
    by = {r["name"]: r for r in rows}
    assert by["any"]["ok"] and by["rd"]["ok"]
    assert not by["sq"]["ok"] and by["sq"]["measured"]["right_size_wrong_shape"] == 1


def test_count_size_m_is_orientation_free() -> None:
    s = Soup()
    for i in range(30):  # small leaves, tilted every which way
        x = i * 0.5
        s.poly([(x, 0, 0), (x + 0.12, 0, 0.05), (x + 0.12, 0.08, 0.1), (x, 0.08, 0.05)])
    s.poly([(0, 2, 0), (1.1, 2, 0), (1.1, 2.9, 0.3), (0, 2.9, 0.3)])  # one 1.1 m card
    feat = {"name": "leaves", "kind": "count", "size_m": [0.06, 0.35]}
    row = s.check([{**feat, "expect": {"min": 30}}])[0]
    assert row["ok"] and row["measured"]["value"] == 30 and row["measured"]["candidates"] == 31
