"""D7: all-camera board / auto-all, the three new shot_specs, and `new-scene` presets."""

from __future__ import annotations

import json
from argparse import Namespace
from pathlib import Path

import pytest

from tools import replicate as rp
from tools.manifest_tool import validate_manifest
from tools.new_scene import PRESETS, create_scene, new_manifest

REPO_ROOT = Path(__file__).resolve().parent.parent
SCHOOL = REPO_ROOT / "scenes" / "vintage_old_school" / "scene_manifest.json"


# ------------------------------------------------------------------ vintage Cam_06-08


def test_every_vintage_camera_is_runnable() -> None:
    rows = rp.camera_board(SCHOOL)
    assert len(rows) == 8
    assert all(r["spec"] and r["ref"] for r in rows), [r["camera"] for r in rows]
    findings = rp.check_shot_specs(rp.load_manifest(SCHOOL), SCHOOL.parent)
    assert not [f for f in findings if f["level"] in ("error", "design_gap")]


@pytest.mark.parametrize(
    "cam,ref",
    [
        ("Cam_06_NeighborhoodStreet", "refs/09_neighborhood_street.png"),
        ("Cam_07_CountyBasinOverview", "refs/10_county_basin_overview.png"),
        ("Cam_08_StreetDetailsCloseup", "refs/11_street_details_closeup.png"),
    ],
)
def test_street_cameras_use_their_r19_reference_with_calibrated_regions(cam, ref) -> None:
    c = rp.camera_cfg(rp.load_manifest(SCHOOL), cam)
    assert c["reference_image"] == ref
    els = c["shot_spec"]["elements"]
    assert sum(e["priority"] == "P0" for e in els) >= 4
    assert all(e.get("region") and len(e["region"]) == 4 for e in els if e["priority"] == "P0")
    assert any("参考图实际位置" in n for n in c["shot_spec"]["design_notes"])
    # visible-count calibration: nothing asks for more copies than a street shot can show
    assert max(e.get("min_count", 1) for e in els) <= 6


# ------------------------------------------------------------------ board / auto-all


def _scene(tmp: Path, cams: list[dict]) -> Path:
    (tmp / "refs").mkdir(parents=True, exist_ok=True)
    (tmp / "refs" / "a.png").write_bytes(b"png")
    m = {"scene_id": "t", "cameras": cams, "assets": []}
    path = tmp / "scene_manifest.json"
    path.write_text(json.dumps(m), encoding="utf-8")
    return path


SPEC = {"elements": [{"id": "e", "priority": "P0", "assets": ["a"]}]}


def test_board_names_the_next_blocker_per_camera(tmp_path: Path) -> None:
    path = _scene(
        tmp_path,
        [
            {"id": "NoSpec"},
            {"id": "NoRef", "shot_spec": SPEC, "reference_image": "refs/missing.png"},
            {"id": "Fresh", "shot_spec": SPEC, "reference_image": "refs/a.png"},
            {"id": "Going", "shot_spec": SPEC, "reference_image": "refs/a.png"},
            {"id": "Done", "shot_spec": SPEC, "reference_image": "refs/a.png"},
        ],
    )
    led = tmp_path / "replication"
    led.mkdir()
    going = {
        "iter": 1,
        "stage": "primary",
        "overall": 0.41,
        "passed": False,
        "judgement": {"verdict": "baseline"},
        "top_fixes": [{"kind": "framing", "target": ["camera"], "priority": "P0"}],
    }
    done = {"iter": 9, "stage": "light", "overall": 0.9, "passed": True}
    done["status"] = "ready_for_human_review"
    (led / "Going.ledger.jsonl").write_text(json.dumps(going) + "\n", encoding="utf-8")
    (led / "Done.ledger.jsonl").write_text(json.dumps(done) + "\n", encoding="utf-8")
    (led / "NoSpec.shot_spec.draft.json").write_text("{}", encoding="utf-8")
    rows = {r["camera"]: r for r in rp.camera_board(path)}
    assert "draft ready" in rows["NoSpec"]["next"]
    assert rows["NoRef"]["next"].startswith("no reference image")
    assert rows["Fresh"]["next"] == "not run yet: replicate auto"
    assert rows["Going"]["next"] == "framing -> camera" and rows["Going"]["best"] == 0.41
    assert rows["Going"]["stage"] == "primary"
    assert rows["Done"]["next"].startswith("ready")
    md = rp.board_markdown(list(rows.values()))
    assert "5 camera(s): 3 runnable, 1 ready for final review." in md


def test_auto_all_runs_only_runnable_cameras(tmp_path: Path, monkeypatch, capsys) -> None:
    path = _scene(
        tmp_path,
        [
            {"id": "NoSpec"},
            {"id": "A", "shot_spec": SPEC, "reference_image": "refs/a.png"},
            {"id": "B", "shot_spec": SPEC, "reference_image": "refs/a.png"},
        ],
    )
    ran = []
    monkeypatch.setattr(
        rp, "cmd_auto", lambda ns: ran.append(ns.camera) or rp.AUTO_EXIT["needs_edits"]
    )
    args = Namespace(
        manifests=[path],
        cameras=None,
        max_iter=2,
        stop_before_lookdev=True,
        res=256,
        blender=None,
        timeout=60,
        note="",
    )
    assert rp.cmd_auto_all(args) == 0
    assert ran == ["A", "B"]
    out = capsys.readouterr().out
    assert "NoSpec" in out and "skipped" in out and "needs_edits" in out
    ran.clear()
    args.cameras = ["B"]
    rp.cmd_auto_all(args)
    assert ran == ["B"]


# ------------------------------------------------------------------ new-scene


def test_new_manifest_drops_the_presets_references_and_solves() -> None:
    src = {
        "style": {"art_direction": "x", "time_of_day": "noon"},
        "lighting": {"world_strength": 1.0},
        "zones": [],
        "environments": [{"id": "e", "kit": "room"}],
        "cameras": [
            {"id": "C", "lens_mm": 24, "reference_image": "r.png", "shot_spec": {"elements": []}}
        ],
        "assets": [{"id": "old"}],
    }
    m = new_manifest(src, "abc", "T", art_direction="new look", time_of_day="dusk")
    assert m["schema_version"] == "3.0" and m["assets"] == [] and m["instances"] == []
    assert m["cameras"] == [{"id": "C", "lens_mm": 24}]
    assert m["style"] == {"art_direction": "new look", "time_of_day": "dusk"}
    assert src["style"]["art_direction"] == "x"  # source untouched


@pytest.mark.parametrize("preset", sorted(PRESETS))
def test_new_scene_presets_expand_into_valid_scenes(preset: str, tmp_path: Path) -> None:
    res = create_scene(f"demo_{preset}", "试验", preset, scenes_root=tmp_path)
    scene = tmp_path / f"demo_{preset}"
    manifest = json.loads((scene / "scene_manifest.json").read_text(encoding="utf-8"))
    errors = validate_manifest(scene / "scene_manifest.json")
    assert not errors, errors[:5]
    assert res["assets"] == len(manifest["assets"]) > 0
    assert res["build_files"] == res["assets"]
    for a in manifest["assets"]:
        assert (scene / "assets" / a["id"] / "build.py").is_file()
    for cam in manifest["cameras"]:
        assert "reference_image" not in cam and "shot_spec" not in cam
        assert (scene / "replication" / f"{cam['id']}.shot_spec.draft.json").is_file()
        assert res["cameras"][cam["id"]] > 0
    steps = (scene / "NEXT_STEPS.md").read_text(encoding="utf-8")
    assert "tools.asset_loop" in steps and "tools.replicate auto" in steps


def test_new_scene_refuses_bad_ids_existing_folders_and_unknown_presets(tmp_path: Path) -> None:
    with pytest.raises(SystemExit):
        create_scene("Bad-Id", "t", "classroom", scenes_root=tmp_path)
    with pytest.raises(SystemExit):
        create_scene("ok_id", "t", "castle", scenes_root=tmp_path)
    (tmp_path / "taken").mkdir()
    with pytest.raises(SystemExit):
        create_scene("taken", "t", "classroom", scenes_root=tmp_path)
    assert sorted(p.name for p in tmp_path.iterdir()) == ["taken"]
