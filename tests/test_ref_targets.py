"""Clay-conditioned shot targets: variants, drafting, prescreen, pick-ref (no API, no Blender)."""

from __future__ import annotations

import json
from pathlib import Path

import jsonschema
import numpy as np
import pytest
from PIL import Image, ImageFilter

from tools import ref_targets as rt
from tools.batch_image_gen import load_batch_jobs, variant_path
from tools.batch_image_gen import main as batch_main
from tools.replicate import check_shot_specs
from tools.replicate import main as replicate_main

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = json.loads((ROOT / "schemas" / "scene_manifest.schema.json").read_text(encoding="utf-8"))
CAM = "Cam_01_Test"


# --------------------------------------------------------------------------- fixtures


def _clay_array(w: int = 384, h: int = 256, seed: int = 3) -> np.ndarray:
    rng = np.random.default_rng(seed)
    img = np.full((h, w), 0.45, dtype=np.float32)
    for _ in range(14):
        x0, y0 = int(rng.integers(0, w - 40)), int(rng.integers(0, h - 40))
        x1, y1 = x0 + int(rng.integers(20, 140)), y0 + int(rng.integers(20, 120))
        img[y0:y1, x0:x1] = float(rng.uniform(0.1, 0.9))
    return np.repeat(img[..., None], 3, axis=2)


def _save(arr: np.ndarray, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray((np.clip(arr, 0, 1) * 255).astype(np.uint8)).save(path)
    return path


def _tint(arr: np.ndarray) -> np.ndarray:
    return arr * np.array([1.0, 0.78, 0.5], dtype=np.float32) + np.array([0.08, 0.04, 0.0])


def _manifest(**cam_extra) -> dict:
    cam = {
        "id": CAM,
        "resolution": [1536, 1024],
        "reference_image": "refs/01_style.png",
        "shot_spec": {
            "summary": "old classroom at golden hour",
            "elements": [
                {"id": "desks", "label": "wooden desks", "priority": "P0", "assets": []},
                {"id": "fan", "label": "ceiling fan", "priority": "P2", "assets": []},
            ],
            "lighting_targets": {"key_direction": "low sun from the left"},
        },
        **cam_extra,
    }
    return {
        "scene_id": "t",
        "master_concept": "refs/00_master.png",
        "style": {"art_direction": "nostalgic 1990s", "time_of_day": "golden hour"},
        "assets": [],
        "cameras": [cam],
    }


@pytest.fixture
def scene(tmp_path: Path) -> Path:
    clay = _clay_array()
    _save(clay, tmp_path / rt.clay_path(CAM))
    _save(_tint(clay), tmp_path / "refs" / "01_style.png")
    return tmp_path


# --------------------------------------------------------------------------- batch variants


def _jobs_file(tmp_path: Path, jobs: list, defaults: dict | None = None) -> Path:
    p = tmp_path / "refs" / "jobs.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"defaults": defaults or {}, "jobs": jobs}), encoding="utf-8")
    return p


def test_variants_expand_into_candidate_files(tmp_path: Path) -> None:
    p = _jobs_file(tmp_path, [{"id": "a", "out": "t/a.png", "prompt": "x", "variants": 3}])
    jobs = load_batch_jobs(p)
    assert [j.job_id for j in jobs] == ["a__v1", "a__v2", "a__v3"]
    assert [j.output_path.name for j in jobs] == ["a__v1.png", "a__v2.png", "a__v3.png"]
    assert variant_path(Path("t/a.png"), 2) == Path("t/a__v2.png")


def test_variants_default_and_single(tmp_path: Path) -> None:
    p = _jobs_file(
        tmp_path,
        [
            {"id": "a", "out": "a.png", "prompt": "x"},
            {"id": "b", "out": "b.png", "prompt": "y", "variants": 1},
        ],
        defaults={"variants": 2},
    )
    ids = [j.job_id for j in load_batch_jobs(p)]
    assert ids == ["a__v1", "a__v2", "b"]
    p2 = _jobs_file(tmp_path, [{"id": "a", "out": "a.png", "prompt": "x"}])
    assert len(load_batch_jobs(p2, default_variants=4)) == 4


@pytest.mark.parametrize("bad", [0, 13, "3", 2.5])
def test_variants_validated(tmp_path: Path, bad) -> None:
    p = _jobs_file(tmp_path, [{"id": "a", "out": "a.png", "prompt": "x", "variants": bad}])
    with pytest.raises(ValueError):
        load_batch_jobs(p)


def test_variant_colliding_with_other_out_rejected(tmp_path: Path) -> None:
    p = _jobs_file(
        tmp_path,
        [
            {"id": "a", "out": "a.png", "prompt": "x", "variants": 2},
            {"id": "b", "out": "a__v2.png", "prompt": "y"},
        ],
    )
    with pytest.raises(ValueError):
        load_batch_jobs(p)


def test_dry_run_calls_nothing(tmp_path: Path, monkeypatch, capsys) -> None:
    p = _jobs_file(tmp_path, [{"id": "a", "out": "a.png", "prompt": "x", "variants": 3}])
    _save(np.zeros((8, 8, 3)), tmp_path / "refs" / "a__v2.png")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    assert batch_main(["run", str(p), "--dry-run"]) == 0
    out = capsys.readouterr().out
    assert "[exists] a__v2" in out and "[new] a__v1" in out
    assert "jobs=3 on_disk=1 to_call<=2" in out


# --------------------------------------------------------------------------- drafting


def test_size_follows_aspect() -> None:
    assert rt.size_for({"resolution": [1536, 1024]}) == "1536x1024"
    assert rt.size_for({"resolution": [1280, 720]}) == "1536x1024"
    assert rt.size_for({"resolution": [1024, 1536]}) == "1024x1536"
    assert rt.size_for({"resolution": [1000, 1000]}) == "1024x1024"


def test_draft_template_prompt_and_refs(scene: Path) -> None:
    res = rt.draft_target_jobs(_manifest(), scene)
    (job,) = res["doc"]["jobs"]
    assert job["id"] == f"{CAM}__t1" and job["variants"] == rt.DEFAULT_VARIANTS
    assert job["refs"] == [f"_layout/{CAM}_clay.png", "01_style.png"]
    assert job["out"] == f"targets/{CAM}__t1.png"
    assert "wooden desks" in job["prompt"] and "ceiling fan" not in job["prompt"]
    assert "low sun from the left" in job["prompt"] and "Zero people" in job["prompt"]
    assert res["cameras"][0]["prompt_source"] == "template"


def test_draft_skips_missing_clay(tmp_path: Path) -> None:
    res = rt.draft_target_jobs(_manifest(), tmp_path)
    assert res["doc"]["jobs"] == []
    assert res["cameras"][0]["status"] == "no_clay"
    assert any("clay frame missing" in line for line in rt.summarize(res["cameras"]))


def test_draft_reuses_hand_prompt_and_its_style(scene: Path) -> None:
    _save(np.zeros((8, 8, 3)) + 0.5, scene / "refs" / "05_gate.png")
    (scene / "refs" / "shot_refs_jobs.json").write_text(
        json.dumps(
            {
                "jobs": [
                    {
                        "id": "09",
                        "mode": "edit",
                        "refs": [f"_layout/{CAM}_clay.png", "05_gate.png"],
                        "out": "09.png",
                        "prompt": "HAND",
                    }
                ]
            }
        ),
        encoding="utf-8",
    )
    res = rt.draft_target_jobs(_manifest(), scene)
    (job,) = res["doc"]["jobs"]
    assert job["prompt"] == "HAND" and job["refs"][1] == "05_gate.png"
    assert res["cameras"][0]["prompt_source"] == "shot_refs_jobs.json:09"


def test_draft_keeps_edited_job_and_other_cameras(scene: Path) -> None:
    first = rt.draft_target_jobs(_manifest(), scene)["doc"]
    first["jobs"][0]["prompt"] = "EDITED"
    first["jobs"][0]["variants"] = 4
    first["jobs"].append(
        {"id": "Cam_99__t1", "mode": "edit", "refs": ["x"], "out": "y", "prompt": "p"}
    )
    again = rt.draft_target_jobs(_manifest(), scene, existing=first, cameras=[CAM])["doc"]
    by_id = {j["id"]: j for j in again["jobs"]}
    assert by_id[f"{CAM}__t1"]["prompt"] == "EDITED" and by_id[f"{CAM}__t1"]["variants"] == 4
    assert "Cam_99__t1" in by_id


def test_draft_picked_camera_needs_new_version(scene: Path) -> None:
    m = _manifest(reference_pick={"target_version": 1, "variant": 2})
    assert rt.draft_target_jobs(m, scene)["cameras"][0]["status"] == "picked"
    (job,) = rt.draft_target_jobs(m, scene, new_version=True)["doc"]["jobs"]
    assert job["id"] == f"{CAM}__t2"


def test_draft_jobs_file_loads_in_batch(scene: Path) -> None:
    doc = rt.draft_target_jobs(_manifest(), scene)["doc"]
    jf = scene / "refs" / rt.JOBS_NAME
    jf.write_text(json.dumps(doc), encoding="utf-8")
    jobs = load_batch_jobs(jf)
    assert len(jobs) == rt.DEFAULT_VARIANTS
    assert jobs[2].output_path == (scene / rt.candidate_path(CAM, 1, 3))
    assert jobs[0].mode == "edit" and len(jobs[0].ref_images) == 2


# --------------------------------------------------------------------------- prescreen


def _candidates(scene: Path) -> dict[int, str]:
    clay = _clay_array()
    good = _tint(clay)
    imgs = {
        1: good,
        2: _tint(clay[:, ::-1]),  # mirrored: wrong composition
        3: clay,  # still grey clay
        4: good * 0.95 + 0.02,
    }
    for i, arr in imgs.items():
        _save(arr, scene / rt.candidate_path(CAM, 1, i))
    blurry = scene / rt.candidate_path(CAM, 1, 5)
    _save(good, blurry)
    with Image.open(blurry) as im:
        im.filter(ImageFilter.GaussianBlur(10)).save(blurry)
    return {1: "good", 2: "mirrored", 3: "grey", 4: "good", 5: "blurry"}


def test_prescreen_ranks_and_rejects(scene: Path) -> None:
    _candidates(scene)
    res = rt.prescreen_candidates(scene, _manifest()["cameras"][0], _manifest(), version=1)
    assert "GREY" in res["rejected"]["3"]
    assert "BLURRY" in res["rejected"]["5"]
    assert set(res["kept"][:2]) == {1, 4}
    by_v = {r["variant"]: r for r in res["candidates"]}
    assert by_v[1]["structure"] > by_v[2]["structure"] + 0.2
    sheet = scene / res["sheet"]
    assert sheet.is_file() and sheet.parent == scene / rt.REVIEW_DIR
    assert (scene / rt.REVIEW_DIR / f"{CAM}__t1_prescreen.json").is_file()


def test_prescreen_crops_other_aspect(scene: Path) -> None:
    clay = _clay_array()
    wide = np.concatenate([np.zeros((256, 48, 3)), _tint(clay), np.zeros((256, 48, 3))], axis=1)
    _save(wide, scene / rt.candidate_path(CAM, 1, 1))
    res = rt.prescreen_candidates(scene, _manifest()["cameras"][0], _manifest(), version=1)
    assert "ASPECT" not in res["candidates"][0]["flags"]
    assert res["candidates"][0]["structure"] > 0.8


def test_latest_candidate_version(scene: Path) -> None:
    assert rt.latest_candidate_version(scene, CAM) is None
    _save(np.zeros((4, 4, 3)), scene / rt.candidate_path(CAM, 1, 1))
    _save(np.zeros((4, 4, 3)), scene / rt.candidate_path(CAM, 3, 2))
    assert rt.latest_candidate_version(scene, CAM) == 3


# --------------------------------------------------------------------------- pick


def test_pick_reference_updates_camera(scene: Path) -> None:
    _save(_tint(_clay_array(400, 256)), scene / rt.candidate_path(CAM, 1, 2))
    m = _manifest()
    m["cameras"][0]["shot_spec"]["camera_match"] = {"points": [{"label": "a"}]}
    res = rt.pick_reference(m, scene, CAM, variant=2, version=1)
    cam = m["cameras"][0]
    assert cam["reference_image"] == rt.target_path(CAM, 1)
    assert cam["style_reference_image"] == "refs/01_style.png"
    assert cam["reference_pick"]["variant"] == 2 and cam["reference_pick"]["cropped"] is True
    assert "camera_match" not in cam["shot_spec"]
    assert cam["shot_spec"]["camera_match_previous"]["points"][0]["label"] == "a"
    with Image.open(scene / res["target"]) as im:
        assert abs(im.width / im.height - 1.5) < 0.01
    findings = check_shot_specs(m, scene)
    assert any(f["code"] == "REGIONS_UNREVIEWED" for f in findings)
    cam["shot_spec"]["regions_reviewed_for"] = cam["reference_image"]
    assert not any(f["code"] == "REGIONS_UNREVIEWED" for f in check_shot_specs(m, scene))


def test_pick_reference_never_overwrites(scene: Path) -> None:
    _save(_tint(_clay_array()), scene / rt.candidate_path(CAM, 1, 1))
    _save(_clay_array(), scene / rt.candidate_path(CAM, 1, 2))
    m = _manifest()
    rt.pick_reference(m, scene, CAM, variant=1, version=1)
    before = (scene / rt.target_path(CAM, 1)).read_bytes()
    with pytest.raises(FileExistsError):
        rt.pick_reference(_manifest(), scene, CAM, variant=2, version=1)
    assert (scene / rt.target_path(CAM, 1)).read_bytes() == before
    rt.pick_reference(_manifest(), scene, CAM, variant=2, version=1, force=True)
    assert (scene / rt.target_path(CAM, 1)).read_bytes() != before


def test_second_pick_keeps_original_style_ref(scene: Path) -> None:
    for v in (1, 2):
        _save(_tint(_clay_array()), scene / rt.candidate_path(CAM, v, 1))
    m = _manifest()
    rt.pick_reference(m, scene, CAM, variant=1, version=1)
    rt.pick_reference(m, scene, CAM, variant=1, version=2)
    cam = m["cameras"][0]
    assert cam["style_reference_image"] == "refs/01_style.png"
    assert cam["reference_pick"]["previous_reference"] == rt.target_path(CAM, 1)
    assert rt.style_reference(m, cam) == "refs/01_style.png"


def test_picked_manifest_passes_schema(scene: Path) -> None:
    src = ROOT / "scenes" / "vintage_old_school" / "scene_manifest.json"
    m = json.loads(src.read_text(encoding="utf-8"))
    cam = next(c for c in m["cameras"] if c.get("shot_spec", {}).get("camera_match"))
    cid = cam["id"]
    _save(_clay_array(), scene / rt.candidate_path(cid, 1, 1))
    rt.pick_reference(m, scene, cid, variant=1, version=1)
    cam["shot_spec"]["regions_reviewed_for"] = cam["reference_image"]
    errors = list(jsonschema.Draft202012Validator(SCHEMA).iter_errors(m))
    assert errors == [], [e.message for e in errors[:3]]


def test_cli_candidates_and_pick(scene: Path, capsys) -> None:
    _candidates(scene)
    mp = scene / "scene_manifest.json"
    mp.write_text(json.dumps(_manifest()), encoding="utf-8")
    assert replicate_main(["candidates", str(mp), "--camera", CAM]) == 0
    assert "kept" in capsys.readouterr().out
    assert replicate_main(["pick-ref", str(mp), "--camera", CAM, "--variant", "1"]) == 0
    saved = json.loads(mp.read_text(encoding="utf-8"))["cameras"][0]
    assert saved["reference_image"] == rt.target_path(CAM, 1)
    assert saved["reference_pick"]["candidates"] == 5
    assert replicate_main(["pick-ref", str(mp), "--camera", CAM, "--variant", "4"]) == 1


def test_cli_target_jobs_dry_run_writes_nothing(scene: Path, capsys) -> None:
    mp = scene / "scene_manifest.json"
    mp.write_text(json.dumps(_manifest()), encoding="utf-8")
    assert replicate_main(["target-jobs", str(mp), "--variants", "4"]) == 0
    assert "image calls <= 4" in capsys.readouterr().out
    assert not (scene / "refs" / rt.JOBS_NAME).exists()
    assert replicate_main(["target-jobs", str(mp), "--write"]) == 0
    assert (scene / "refs" / rt.JOBS_NAME).is_file()
