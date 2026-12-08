"""Offline checks of the facade-part kit and the shophouse spec (D4/D7 pilot rebuild).

The spec (``blender_lib.kits.town_buildings``) is the one source for the shell's openings and the
units that fill them; these tests build every piece with the RecordingBMesh and hold it to the
project rules: bottom-centred assets, manifest entries that match what the spec measures, every
opening filled by exactly one unit (no overlaps, no gaps), and the camera-derived detail budget.
"""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

import pytest

from blender_lib.detail_metrics import (
    compute_mesh_detail_metrics,
    evaluate_detail_budget,
    resolve_detail_budget,
)
from blender_lib.kits.building_parts import (
    cloth_sheet,
    relief_wall_mesh,
    shell_openings,
)
from blender_lib.kits.measure import RecordingBMesh, measure_piece
from blender_lib.kits.town_buildings import (
    SHELL_ROLES,
    building_spec,
    shell_spec,
    split_parts,
    street_life_spec,
)
from blender_lib.lookdev_plan import slot_families

REPO = Path(__file__).resolve().parent.parent
SCENE = REPO / "scenes" / "vintage_old_school"
PARENT = "env_town_two_story_shophouse"
SHELL_SLOTS = ["SLOT_BRICK_RED", "SLOT_CONCRETE_AGED", "SLOT_STUCCO_EXTERIOR"]
FILLING_KINDS = {"window", "door", "shopfront"}


@pytest.fixture(scope="module")
def manifest() -> dict:
    return json.loads((SCENE / "scene_manifest.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def family_map(manifest) -> dict:
    return slot_families(manifest, SCENE)


@pytest.fixture(scope="module")
def measured(family_map) -> dict[str, dict]:
    out = {}
    for part in building_spec(PARENT)["parts"]:
        out[part["suffix"]] = measure_piece(
            part["piece"],
            dict(part["params"]),
            list(part["roles"]),
            list(part["slots"]),
            family_map,
        )
    out["shell"] = measure_piece(
        "town_shell", dict(shell_spec(PARENT)), list(SHELL_ROLES), SHELL_SLOTS, family_map
    )
    return out


def _assets(manifest) -> dict[str, dict]:
    return {a["id"]: a for a in manifest["assets"]}


# ------------------------------------------------------------------ geometry rules


def test_every_piece_is_bottom_centred(measured) -> None:
    for name, m in measured.items():
        cx, cy, z0 = m["bottom_center"]
        assert abs(cx) <= 0.02 and abs(cy) <= 0.02, name
        assert z0 == pytest.approx(0.0, abs=0.005), name


def test_manifest_matches_the_spec(manifest, measured) -> None:
    assets = _assets(manifest)
    parts = {p["suffix"]: p for p in split_parts(PARENT)}
    sl = street_life_spec(PARENT)
    expected = set(parts) | {sl["suffix"]}
    subs = [a for a in manifest["assets"] if a.get("split_of") == PARENT]
    assert {a["id"][len(PARENT) + 1 :] for a in subs} == expected
    for suffix, part in parts.items():
        a = assets[f"{PARENT}_{suffix}"]
        dims = a["dimensions_m"]
        assert (dims["width_x"], dims["depth_y"], dims["height_z"]) == pytest.approx(
            part["dims"], abs=1e-3
        ), suffix
        assert a["material_slots"] == part["slots"], suffix
        assert a["status"] != "planned", f"{suffix} is rebuilt: it must be active"
    # The parent is the shell alone: its size is what the shell piece measures.
    shell = measured["shell"]["size"]
    pd = assets[PARENT]["dimensions_m"]
    assert (pd["width_x"], pd["depth_y"], pd["height_z"]) == pytest.approx(shell, abs=0.03)
    sla = assets[f"{PARENT}_{sl['suffix']}"]
    assert sla["material_slots"] == list(sl["slots"])
    assert sla["status"] != "planned"


def test_every_opening_is_filled_by_exactly_one_unit() -> None:
    """Window / door / shopfront origins == the shell's openings, one to one."""
    spec = building_spec(PARENT)
    shell = spec["shell"]
    fy, by = -shell["y"] / 2, shell["y"] / 2
    holes = Counter(
        (o["side"], round(o["at"], 4), round(o["sill"], 4), round(o["width"], 4))
        for o in shell["openings"]
    )
    units: Counter = Counter()
    for part in spec["parts"]:
        if part["kind"] not in FILLING_KINDS:
            continue
        width = round(float(part["params"]["width"]), 4)
        for x, y, z, rz in part["origins"]:
            side = "front" if y == pytest.approx(fy) and rz == 0 else None
            if y == pytest.approx(by) and rz == 180:
                side = "back"
            assert side, (part["suffix"], (x, y, z, rz))
            units[(side, round(x, 4), round(z, 4), width)] += 1
    assert units == holes


def test_openings_fit_their_wall_and_never_overlap() -> None:
    shell = shell_spec(PARENT)
    X, Y, H, t = shell["x"], shell["y"], shell["wall_h"], shell["wall_t"]
    for side, length in (("front", X), ("back", X), ("left", Y - 2 * t), ("right", Y - 2 * t)):
        rects = shell_openings(shell, side)
        for u0, u1, z0, z1 in rects:
            assert 0.15 <= u0 < u1 <= length - 0.15, (side, u0, u1)
            assert 0.0 <= z0 < z1 <= H - 0.25, (side, z0, z1)
        for i, a in enumerate(rects):
            for b in rects[i + 1 :]:
                apart = a[1] + 0.1 <= b[0] or b[1] + 0.1 <= a[0]
                apart = apart or a[3] + 0.1 <= b[2] or b[3] + 0.1 <= a[2]
                assert apart, (side, a, b)


def test_relief_wall_is_closed_and_eased() -> None:
    verts, faces = relief_wall_mesh(
        4.0, 3.0, 0.24, [(0.8, 2.0, 0.9, 2.2), (2.6, 3.4, 0.0, 2.3)], relief=0.012, step=0.25
    )
    edges: Counter = Counter()
    for f in faces:
        for a, b in zip(f, f[1:] + f[:1], strict=True):
            edges[(min(a, b), max(a, b))] += 1
    assert set(edges.values()) == {2}, "wall mesh must be closed (every edge shared by 2 faces)"
    m = compute_mesh_detail_metrics(verts, faces)
    assert m["sharp_edge_ratio"] < 0.05  # reveals and wall ends meet the faces in 45 deg arrises
    assert max(abs(v[1]) for v in verts if 0.3 < v[0] < 0.6) > 0.003  # the face is not flat


def test_cloth_sheet_has_no_raw_edges() -> None:
    bm = RecordingBMesh()
    rows = [[(0.1 * k, 0.0, -0.1 * r) for k in range(11)] for r in range(6)]
    cloth_sheet(bm, rows, 0.006, 0)
    verts, faces, _ = bm.arrays()
    m = compute_mesh_detail_metrics(verts, faces)
    assert m["sharp_edge_ratio"] == 0.0


# ------------------------------------------------------------------ detail budget


def test_parts_and_shell_meet_their_camera_derived_budget(manifest, measured, family_map) -> None:
    assets = _assets(manifest)
    failures = []
    for name, m in measured.items():
        aid = PARENT if name == "shell" else f"{PARENT}_{name}"
        budget = resolve_detail_budget(assets[aid], manifest, family_map=family_map)
        failures += evaluate_detail_budget(m["metrics"], budget, label=aid)
    assert not failures, "\n".join(failures)
