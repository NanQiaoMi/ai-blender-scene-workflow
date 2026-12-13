"""Offline checks of the facade-part kit and the rebuilt town buildings (D4/D7).

The spec (``blender_lib.kits.town_buildings``) is the one source for each shell's openings and the
units that fill them; these tests build every piece with the RecordingBMesh and hold it to the
project rules: bottom-centred assets, manifest entries that match what the spec measures, every
opening filled by exactly one unit (no overlaps, no gaps), the camera-derived detail budget, and
an assembled outline that is more than a box.
"""

from __future__ import annotations

import json
import math
from collections import Counter
from pathlib import Path

import pytest

from blender_lib.detail_metrics import (
    compute_mesh_detail_metrics,
    evaluate_detail_budget,
    resolve_detail_budget,
)
from blender_lib.kits.building_parts import (
    SIDE_TURN,
    cloth_sheet,
    relief_wall_mesh,
    shell_blocks,
    shell_openings,
)
from blender_lib.kits.measure import RecordingBMesh, measure_piece
from blender_lib.kits.pieces import build_piece
from blender_lib.kits.town_buildings import (
    SPECS,
    building_spec,
    shell_offset_of,
    spec_split_parts,
    split_parts,
)
from blender_lib.lookdev_plan import slot_families
from tests.detail_debt import check_debt

REPO = Path(__file__).resolve().parent.parent
SCENE = REPO / "scenes" / "vintage_old_school"
PARENTS = sorted(SPECS)
FILLING_KINDS = {"window", "door", "shopfront"}
#: Assembled building (shell + parts) outline floor. Filled openings make the outline more compact
#: than the holed shell, so the per-asset 1.8 does not apply: a plain box is 1.0, a plain gable
#: house ~1.2 (see test_outline_floor_rejects_a_plain_gable_box); eaves, chimneys, canopies,
#: balconies and pediments lift the rebuilt buildings to 1.45-1.65.
MIN_ASSEMBLED_OUTLINE = 1.4


@pytest.fixture(scope="module")
def manifest() -> dict:
    return json.loads((SCENE / "scene_manifest.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def family_map(manifest) -> dict:
    return slot_families(manifest, SCENE)


_MEASURED: dict[str, dict[str, dict]] = {}


def _measured(parent: str, family_map: dict) -> dict[str, dict]:
    if parent not in _MEASURED:
        spec = building_spec(parent)
        out = {}
        for part in spec["parts"]:
            out[part["suffix"]] = measure_piece(
                part["piece"],
                dict(part["params"]),
                list(part["roles"]),
                list(part["slots"]),
                family_map,
            )
        out["shell"] = measure_piece(
            "town_shell",
            dict(spec["shell"]),
            list(spec["shell_roles"]),
            list(spec["shell_slots"]),
            family_map,
        )
        _MEASURED[parent] = out
    return _MEASURED[parent]


def _assets(manifest) -> dict[str, dict]:
    return {a["id"]: a for a in manifest["assets"]}


# ------------------------------------------------------------------ geometry rules


@pytest.mark.parametrize("parent", PARENTS)
def test_every_piece_is_bottom_centred(parent, family_map) -> None:
    for name, m in _measured(parent, family_map).items():
        cx, cy, z0 = m["bottom_center"]
        assert abs(cx) <= 0.02 and abs(cy) <= 0.02, name
        assert z0 == pytest.approx(0.0, abs=0.005), name


@pytest.mark.parametrize("parent", PARENTS)
def test_manifest_matches_the_spec(parent, manifest, family_map) -> None:
    assets = _assets(manifest)
    spec = building_spec(parent)
    parts = {p["suffix"]: p for p in spec_split_parts(parent)}
    subs = [a for a in manifest["assets"] if a.get("split_of") == parent]
    assert {a["id"][len(parent) + 1 :] for a in subs} == set(parts)
    assert assets[parent]["breakdown"]["sub_assets"] == [f"{parent}_{s}" for s in parts]
    for suffix, part in parts.items():
        a = assets[f"{parent}_{suffix}"]
        dims = a["dimensions_m"]
        assert (dims["width_x"], dims["depth_y"], dims["height_z"]) == pytest.approx(
            part["dims"], abs=1e-3
        ), suffix
        assert a["material_slots"] == part["slots"], suffix
        assert a["status"] != "planned", f"{suffix} is rebuilt: it must be active"
    # The parent is the shell alone: its size is what the shell piece measures.
    shell = _measured(parent, family_map)["shell"]["size"]
    pd = assets[parent]["dimensions_m"]
    assert (pd["width_x"], pd["depth_y"], pd["height_z"]) == pytest.approx(shell, abs=0.03)
    assert assets[parent]["material_slots"] == list(spec["shell_slots"])


def _block_face_hit(blocks: list[dict], x: float, y: float, rz: float) -> tuple | None:
    """(block index, side, at) of a unit origin lying on a block face and facing out of it."""
    for i, blk in enumerate(blocks):
        cx, cy, hx, hy = blk["cx"], blk["cy"], blk["x"] / 2, blk["y"] / 2
        for side, on, at in (
            ("front", y - (cy - hy), x - cx),
            ("back", y - (cy + hy), x - cx),
            ("right", x - (cx + hx), y - cy),
            ("left", x - (cx - hx), y - cy),
        ):
            if abs(on) < 1e-4 and abs((rz - SIDE_TURN[side] + 180) % 360 - 180) < 1e-6:
                return (i, side, round(at, 4))
    return None


def _wall_hit(walls: list[dict], x: float, y: float, rz: float) -> tuple | None:
    """(wall index, along) of a unit origin on a yard wall's front face (right of a -> b)."""
    for i, w in enumerate(walls):
        (ax, ay), (bx, by) = w["a"], w["b"]
        ang = math.degrees(math.atan2(by - ay, bx - ax))
        if abs((rz - ang + 180) % 360 - 180) > 1e-6:
            continue
        L = math.hypot(bx - ax, by - ay)
        ux, uy = (bx - ax) / L, (by - ay) / L
        along = (x - ax) * ux + (y - ay) * uy
        off = (x - ax) * uy - (y - ay) * ux  # + = right of the walking direction
        if abs(off - w["t"] / 2) < 1e-4 and 0 < along < L:
            return (i, round(along, 4))
    return None


@pytest.mark.parametrize("parent", PARENTS)
def test_every_opening_is_filled_by_exactly_one_unit(parent) -> None:
    """Window / door / shopfront origins == the shell's openings (blocks and yard walls)."""
    spec = building_spec(parent)
    blocks = shell_blocks(spec["shell"])
    walls = list(spec["shell"].get("walls") or [])
    holes = Counter(
        (i, o["side"], round(o["at"], 4), round(o["sill"], 4), round(o["width"], 4))
        for i, blk in enumerate(blocks)
        for o in blk.get("openings") or []
    )
    holes += Counter(
        ("wall", i, round((h[0] + h[1]) / 2, 4), round(h[2], 4), round(h[1] - h[0], 4))
        for i, w in enumerate(walls)
        for h in w.get("holes") or []
    )
    units: Counter = Counter()
    for part in spec["parts"]:
        if part["kind"] not in FILLING_KINDS:
            continue
        width = round(float(part["params"]["width"]), 4)
        for x, y, z, rz in part["origins"]:
            hit = _block_face_hit(blocks, x, y, rz)
            if hit:
                units[(*hit, round(z, 4), width)] += 1
                continue
            hit = _wall_hit(walls, x, y, rz)
            assert hit, (part["suffix"], (x, y, z, rz))
            units[("wall", *hit, round(z, 4), width)] += 1
    assert units == holes


@pytest.mark.parametrize("parent", PARENTS)
def test_openings_fit_their_wall_and_never_overlap(parent) -> None:
    for blk in shell_blocks(building_spec(parent)["shell"]):
        X, Y, H, t = blk["x"], blk["y"], blk["wall_h"], blk.get("wall_t", 0.24)
        for side, length in (("front", X), ("back", X), ("left", Y - 2 * t), ("right", Y - 2 * t)):
            rects = shell_openings(blk, side)
            for u0, u1, z0, z1 in rects:
                assert 0.15 <= u0 < u1 <= length - 0.15, (side, u0, u1)
                assert 0.0 <= z0 < z1 <= H - 0.25, (side, z0, z1)
            for i, a in enumerate(rects):
                for b in rects[i + 1 :]:
                    apart = a[1] + 0.1 <= b[0] or b[1] + 0.1 <= a[0]
                    apart = apart or a[3] + 0.1 <= b[2] or b[3] + 0.1 <= a[2]
                    assert apart, (side, a, b)


def _piece_arrays(piece: str, params: dict, roles: list) -> tuple[list, list]:
    rec = RecordingBMesh()
    build_piece(rec, piece, params, roles)
    verts, faces, _ = rec.arrays()
    return verts, faces


def test_outline_floor_rejects_a_plain_gable_box() -> None:
    """Calibration: a bare gable house the size of the shophouse stays under the floor."""
    prof = [(-4.0, 0.0), (4.0, 0.0), (4.0, 6.0), (0.0, 8.0), (-4.0, 6.0)]
    verts = [(x, y, z) for x in (-5.0, 5.0) for y, z in prof]
    n = len(prof)
    faces = [list(range(n))[::-1], list(range(n, 2 * n))]
    faces += [[i, (i + 1) % n, n + (i + 1) % n, n + i] for i in range(n)]
    sil = compute_mesh_detail_metrics(verts, faces)["silhouette"]
    assert max(sil.values()) < MIN_ASSEMBLED_OUTLINE, sil


@pytest.mark.parametrize("parent", PARENTS)
def test_assembled_building_outline_is_not_a_box(parent) -> None:
    """Shell + every part at its solved placement (the parent frame): the outline the camera
    sees must clear the building silhouette floor the shell alone is exempt from."""
    spec = building_spec(parent)
    verts, faces = _piece_arrays("town_shell", dict(spec["shell"]), list(spec["shell_roles"]))
    verts = list(verts)
    faces = list(faces)
    by_suffix = {p["suffix"]: p for p in spec["parts"]}
    for sp in split_parts(parent):
        part = by_suffix[sp["suffix"]]
        pv, pf = _piece_arrays(part["piece"], dict(part["params"]), list(part["roles"]))
        for px, py, pz, rz in sp["placements"]:
            c, s_ = math.cos(math.radians(rz)), math.sin(math.radians(rz))
            base = len(verts)
            verts += [(px + c * x - s_ * y, py + s_ * x + c * y, pz + z) for x, y, z in pv]
            faces += [[base + i for i in f] for f in pf]
    sil = compute_mesh_detail_metrics(verts, faces)["silhouette"]
    assert max(sil.values()) >= MIN_ASSEMBLED_OUTLINE, (parent, sil, shell_offset_of(parent))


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


@pytest.mark.parametrize("parent", PARENTS)
def test_parts_and_shell_meet_their_camera_derived_budget(parent, manifest, family_map) -> None:
    assets = _assets(manifest)
    failures = []
    for name, m in _measured(parent, family_map).items():
        aid = parent if name == "shell" else f"{parent}_{name}"
        budget = resolve_detail_budget(assets[aid], manifest, family_map=family_map)
        issues = evaluate_detail_budget(m["metrics"], budget, label=aid)
        check_debt("test_town_buildings", aid, issues, failures, budget["tier"])
    assert not failures, "\n".join(failures)
