"""P4a environment kits: planners, offline budgets, kit-expand ownership rules (no Blender)."""

from __future__ import annotations

import ast
import copy
import json
import shutil
from pathlib import Path

import pytest

from blender_lib.detail_metrics import evaluate_detail_budget, resolve_detail_budget
from blender_lib.kits import plan_environment, plan_environments
from blender_lib.kits.enclosure import plan_fixtures
from blender_lib.kits.expand import (
    HASH_PREFIX,
    build_py_state,
    expand_manifest,
    kit_stale_issues,
    py_literal,
    strip_hash_line,
    write_expansion,
)
from blender_lib.kits.measure import measure_piece
from blender_lib.kits.model import resolve_slots
from tests.detail_debt import check_debt
from tools.manifest_tool import main as manifest_main
from tools.manifest_tool import validate_manifest
from tools.replicate_stages import preflight

REPO = Path(__file__).resolve().parents[1]
DEMO = REPO / "scenes" / "kit_demo_classroom" / "scene_manifest.json"

ROOM = {
    "id": "cls",
    "kit": "room",
    "params": {
        "width": 7.2,
        "depth": 9.6,
        "height": 3.6,
        "walls": {
            "west": {"windows": {"count": 3}},
            "east": {
                "openings": [
                    {"kind": "door", "at": -3.0},
                    {"kind": "window", "at": 0.6, "sill": 2.3, "head": 2.9, "width": 1.2},
                ],
                "back_finish": "interior",
            },
        },
        "ceiling": {"kind": "beamed"},
    },
}
CORRIDOR = {
    "id": "cor",
    "kit": "corridor",
    "origin_m": [4.8, 0.0, 0.0],
    "params": {
        "length": 12,
        "width": 2.4,
        "height": 3.6,
        "inner": {"doors": [{"at": -2.4}], "transoms": True},
        "floor": {"kind": "terrazzo"},
    },
}


def _codes(plan) -> set[str]:
    return {i.code for i in plan.issues}


# ---------------------------------------------------------------- planners


def test_registry_unknown_and_duplicate_environments() -> None:
    assert _codes(plan_environment({"id": "x", "kit": "castle"})) == {"KIT_UNKNOWN"}
    plans = plan_environments({"environments": [ROOM, ROOM]})
    assert _codes(plans[0]) == set()
    assert _codes(plans[1]) == {"KIT_DUPLICATE_ENV"}


def test_room_plan_parts_and_placement() -> None:
    plan = plan_environment(ROOM)
    assert plan.issues == []
    parts = {p.part: p for p in plan.parts}
    for name in ("wall_north", "wall_south", "wall_east", "wall_west", "floor", "ceiling"):
        assert name in parts
    # Walls face the room: north wall at +Y, rotation 0; south wall turned 180°.
    assert parts["wall_north"].location[1] == pytest.approx(4.8)
    assert parts["wall_south"].rot_z == pytest.approx(180.0)
    # Three identical west windows → one sash asset plus two repeat placements.
    sash = [p for p in plan.parts if p.piece == "sash" and p.rot_z == pytest.approx(90.0)]
    assert len(sash) == 1 and len(sash[0].extra) == 2
    assert any(p.piece == "door_leaf" for p in plan.parts)


@pytest.mark.parametrize(
    ("opening", "code"),
    [
        ({"kind": "door", "at": 0.0, "sill": 0.3}, "KIT_DOOR_SILL"),
        ({"kind": "window", "at": 0.0, "width": 0.2}, "KIT_OPENING_SIZE"),
        ({"kind": "window", "at": 0.0, "head": 3.55}, "KIT_OPENING_RANGE"),
        ({"kind": "window", "at": 4.5}, "KIT_PIER"),
        ({"kind": "hatch", "at": 0.0}, "KIT_PARAM"),
    ],
)
def test_opening_validation_codes(opening: dict, code: str) -> None:
    env = copy.deepcopy(ROOM)
    env["params"]["walls"]["north"] = {"openings": [opening]}
    assert code in _codes(plan_environment(env))


def test_overlapping_openings_are_reported() -> None:
    env = copy.deepcopy(ROOM)
    env["params"]["walls"]["north"] = {
        "openings": [{"kind": "window", "at": -0.5}, {"kind": "window", "at": 0.5}]
    }
    assert "KIT_OPENING_OVERLAP" in _codes(plan_environment(env))


def test_corridor_inner_wall_gets_door_and_transoms() -> None:
    plan = plan_environment(CORRIDOR)
    assert plan.issues == []
    inner = next(p for p in plan.parts if p.part == "wall_west")
    kinds = sorted(o["kind"] for o in inner.params["openings"])
    assert kinds.count("door") == 1 and kinds.count("window") >= 3
    # Corridor ends are open by default: no north / south wall parts.
    assert not any(p.part in ("wall_north", "wall_south") for p in plan.parts)


def test_fixture_planning() -> None:
    assert plan_fixtures(False, [], (-4.0, 4.0), 3.6, 3.05) == {}
    door = {"kind": "door", "at": -2.0, "width": 0.96, "sill": 0.0, "head": 2.12}
    fx = plan_fixtures(None, [door], (-4.0, 4.0), 3.6, 3.05)
    assert fx["vents"] and fx["conduit"]["runs"] and fx["sockets"]
    sw = fx["switches"][0]
    assert sw["at"] > door["at"] + door["width"] / 2  # beside the door, on its right
    assert sw["drop"] is True  # fed down from the conduit run above
    # Explicit positions are taken literally.
    fx = plan_fixtures({"vents": [1.0], "sockets": [0.5, -0.5]}, [], (-4.0, 4.0), 3.6, 3.05)
    assert [v["at"] for v in fx["vents"]] == [1.0]
    assert [s["at"] for s in fx["sockets"]] == [0.5, -0.5]


# ---------------------------------------------------------------- offline geometry


@pytest.fixture(scope="module")
def measured() -> dict[str, tuple]:
    out = {}
    for env in (ROOM, CORRIDOR):
        for p in plan_environment(env).parts:
            slots = resolve_slots(env, p.roles)
            out[f"{env['id']}_{p.part}"] = (
                p,
                slots,
                measure_piece(p.piece, p.params, p.roles, slots),
            )
    return out


def test_pieces_are_bottom_centred(measured) -> None:
    for aid, (_p, _s, m) in measured.items():
        cx, cy, z0 = m["bottom_center"]
        assert abs(cx) <= 0.05 and abs(cy) <= 0.05, aid
        assert z0 == pytest.approx(0.0, abs=1e-6), aid


def test_piece_sizes_match_the_plan(measured) -> None:
    for aid, (p, _s, m) in measured.items():
        if p.piece in ("wall", "floor", "sash"):
            # Joinery and fixtures may stand proud of the wall plane (depth), never past its
            # length or height.
            assert m["size"][0] == pytest.approx(p.size[0], abs=0.01), aid
            assert m["size"][2] == pytest.approx(p.size[2], abs=0.01), aid


def test_pieces_meet_their_detail_budget(measured) -> None:
    failures = []
    for aid, (p, slots, m) in measured.items():
        # The small transom / hopper sash is a mid-tier part by design (docs/ENV_KITS.md).
        tier = "mid" if p.piece == "sash" and p.size[0] * p.size[2] < 1.0 else "hero"
        asset = {"tier": tier, "collection": p.collection, "material_slots": slots}
        issues = evaluate_detail_budget(m["metrics"], resolve_detail_budget(asset, {}), label=aid)
        check_debt("test_env_kits", aid, issues, failures, tier)
    assert not failures, "\n".join(failures)


# ---------------------------------------------------------------- build.py rendering


def test_py_literal_round_trips() -> None:
    value = {"a": [1, 2.5, -0.0, True, None], "b": {"c": '门 "x"'}, "d": [], "e": {}}
    back = ast.literal_eval(py_literal(value))
    assert back == {"a": [1, 2.5, 0.0, True, None], "b": {"c": '门 "x"'}, "d": [], "e": {}}


def _scene(tmp_path: Path, envs: list[dict], assets: list[dict] | None = None) -> Path:
    manifest = json.loads(DEMO.read_text(encoding="utf-8"))
    manifest["environments"] = envs
    manifest["assets"] = assets if assets is not None else []
    manifest.pop("instances", None)
    manifest.pop("zones", None)
    path = tmp_path / "scene" / "scene_manifest.json"
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps(manifest, ensure_ascii=False), encoding="utf-8")
    return path


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def test_expand_writes_assets_instances_and_hashed_build_files(tmp_path: Path) -> None:
    path = _scene(tmp_path, [ROOM])
    res = expand_manifest(_load(path), path.parent)
    assert res.errors() == [] and res.added
    write_expansion(res, path)
    manifest = _load(path)
    assets = {a["id"]: a for a in manifest["assets"]}
    wall = assets["cls_wall_north"]
    assert wall["generated_by"] == {
        "environment": "cls",
        "kit": "room",
        "part": "wall_north",
        "piece": "wall",
    }
    assert wall["views_required"] == ["none"] and len(wall["subparts"]) >= 2
    assert set(wall["dimensions_m"]) == {"width_x", "depth_y", "height_z"}
    inst = [i for i in manifest["instances"] if i["asset_id"].startswith("cls_sash")]
    assert len(inst) == 2 and all(i["generated_by"]["repeat"] >= 2 for i in inst)
    text = (path.parent / "assets" / "cls_wall_north" / "build.py").read_text(encoding="utf-8")
    assert HASH_PREFIX in text and "def build():" in text
    assert build_py_state(text, text) == "current"
    # Second run is a no-op.
    again = expand_manifest(manifest, path.parent)
    assert not again.changed and kit_stale_issues(manifest, path.parent) == []


def test_expand_keeps_user_fields_and_detects_stale(tmp_path: Path) -> None:
    path = _scene(tmp_path, [ROOM])
    write_expansion(expand_manifest(_load(path), path.parent), path)
    manifest = _load(path)
    wall = next(a for a in manifest["assets"] if a["id"] == "cls_wall_north")
    wall["tier"] = "mid"
    wall["status"] = "clay_verified"
    wall["transform"]["location_m"] = [9.0, 9.0, 9.0]  # kit-owned: will be restored
    manifest["environments"][0]["params"]["height"] = 3.8
    stale = kit_stale_issues(manifest, path.parent)
    assert stale and all(i.code == "KIT_STALE" for i in stale)
    res = expand_manifest(manifest, path.parent)
    merged = next(a for a in res.manifest["assets"] if a["id"] == "cls_wall_north")
    assert merged["tier"] == "mid" and merged["status"] == "clay_verified"
    assert merged["transform"]["location_m"] != [9.0, 9.0, 9.0]
    assert merged["dimensions_m"]["height_z"] == pytest.approx(3.8, abs=0.01)
    assert res.files["cls_wall_north"] == "write"


def test_hand_edited_and_user_owned_build_files_are_left_alone(tmp_path: Path) -> None:
    path = _scene(tmp_path, [ROOM])
    write_expansion(expand_manifest(_load(path), path.parent), path)
    edited = path.parent / "assets" / "cls_wall_north" / "build.py"
    edited.write_text(edited.read_text(encoding="utf-8") + "# my tweak\n", encoding="utf-8")
    owned = path.parent / "assets" / "cls_floor" / "build.py"
    _digest, body = strip_hash_line(owned.read_text(encoding="utf-8"))
    owned.write_text(body, encoding="utf-8")
    res = expand_manifest(_load(path), path.parent)
    assert res.files["cls_wall_north"] == "skip:hand_edited"
    assert res.files["cls_floor"] == "skip:user_owned"
    assert any("已手改" in w for w in res.warnings)
    before = edited.read_text(encoding="utf-8")
    write_expansion(res, path)
    assert edited.read_text(encoding="utf-8") == before


def test_id_conflict_with_a_hand_made_asset(tmp_path: Path) -> None:
    path = _scene(tmp_path, [ROOM])
    hand = json.loads(DEMO.read_text(encoding="utf-8"))["assets"][0]
    hand = {k: v for k, v in hand.items() if k != "generated_by"}
    hand["id"] = "cls_floor"
    manifest = _load(path)
    manifest["assets"] = [hand]
    res = expand_manifest(manifest, path.parent)
    assert "KIT_ID_CONFLICT" in {i.code for i in res.errors()}
    assert "cls_floor" not in res.files
    assert next(a for a in res.manifest["assets"] if a["id"] == "cls_floor") == hand


def test_orphans_are_reported_then_pruned(tmp_path: Path) -> None:
    path = _scene(tmp_path, [ROOM])
    write_expansion(expand_manifest(_load(path), path.parent), path)
    manifest = _load(path)
    manifest["environments"][0]["params"]["ceiling"] = False
    res = expand_manifest(manifest, path.parent)
    assert "cls_ceiling" in res.orphans and res.errors() == []
    assert any(a["id"] == "cls_ceiling" for a in res.manifest["assets"])
    pruned = expand_manifest(manifest, path.parent, prune=True)
    assert "cls_ceiling" in pruned.pruned
    assert not any(a["id"] == "cls_ceiling" for a in pruned.manifest["assets"])


def test_kit_expand_cli_dry_run_then_write(tmp_path: Path, capsys) -> None:
    path = _scene(tmp_path, [ROOM, CORRIDOR])
    assert manifest_main(["kit-expand", str(path)]) == 0
    assert "DRY-RUN" in capsys.readouterr().out
    assert _load(path)["assets"] == []  # dry-run writes nothing
    assert manifest_main(["kit-expand", str(path), "--write"]) == 0
    assert validate_manifest(path) == []
    assert manifest_main(["kit-expand", str(path)]) == 0
    assert "match the kits" in capsys.readouterr().out


def test_kit_expand_cli_fails_on_kit_errors(tmp_path: Path) -> None:
    env = copy.deepcopy(ROOM)
    env["params"]["walls"]["north"] = {"openings": [{"kind": "door", "at": 0.0, "sill": 0.4}]}
    path = _scene(tmp_path, [env])
    assert manifest_main(["kit-expand", str(path), "--write"]) == 1
    assert _load(path)["assets"] == []


# ---------------------------------------------------------------- demo scene + preflight


def test_demo_scene_is_valid_and_current() -> None:
    assert validate_manifest(DEMO) == []
    manifest = _load(DEMO)
    assert kit_stale_issues(manifest, DEMO.parent) == []
    gen = [a for a in manifest["assets"] if a.get("generated_by")]
    assert gen and all((DEMO.parent / "assets" / a["id"] / "build.py").is_file() for a in gen)


def test_preflight_flags_stale_kits(tmp_path: Path) -> None:
    scene = tmp_path / "kit_demo_classroom"
    shutil.copytree(DEMO.parent, scene, ignore=shutil.ignore_patterns("*.blend", "renders"))
    manifest = _load(scene / "scene_manifest.json")
    cam = manifest["cameras"][0]["id"]
    fresh = preflight(manifest, scene, cam, "blockout")
    assert not any(f["code"] == "KIT_STALE" for f in fresh["findings"])
    manifest["environments"][0]["params"]["height"] = 3.9
    stale = preflight(manifest, scene, cam, "blockout")
    assert any(f["code"] == "KIT_STALE" and f["level"] == "error" for f in stale["findings"])
