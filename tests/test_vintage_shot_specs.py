"""Every vintage camera is covered by the replication loop.

Cameras with a reference image carry a hand-reviewed ``shot_spec`` in the manifest. The three
street / overview cameras have no reference yet (scoring compares against one), so their
curated spec waits as ``replication/<cam>.shot_spec.draft.json`` next to a job in
``refs/shot_refs_jobs.json`` that turns a clay layout frame from that exact camera into the
reference. Once the image exists the draft goes in with ``replicate init --write``.
"""

from __future__ import annotations

import json
from functools import cache
from pathlib import Path

import jsonschema
import pytest

from tools.replicate import check_shot_specs
from tools.replicate_stages import preflight

REPO = Path(__file__).resolve().parents[1]
SCENE = REPO / "scenes" / "vintage_old_school"
MANIFEST = SCENE / "scene_manifest.json"
JOBS = SCENE / "refs" / "shot_refs_jobs.json"

IN_MANIFEST = (
    "Cam_01_ClassroomHero",
    "Cam_02_WindowToCourtyard",
    "Cam_03_CorridorTracking",
    "Cam_04_ExteriorFacadeWide",
    "Cam_05_CourtyardOrbit",
)
NEW = IN_MANIFEST[1:3] + IN_MANIFEST[4:]
AWAITING_REF = (
    "Cam_06_NeighborhoodStreet",
    "Cam_07_CountyBasinOverview",
    "Cam_08_StreetDetailsCloseup",
)


@cache
def _manifest() -> dict:
    return json.loads(MANIFEST.read_text(encoding="utf-8"))


def _cam(cid: str) -> dict:
    return next(c for c in _manifest()["cameras"] if c["id"] == cid)


def _draft(cid: str) -> dict:
    path = SCENE / "replication" / f"{cid}.shot_spec.draft.json"
    return json.loads(path.read_text(encoding="utf-8"))["shot_spec"]


@cache
def _spec_validator() -> jsonschema.Draft202012Validator:
    schema = json.loads((REPO / "schemas" / "scene_manifest.schema.json").read_text("utf-8"))
    return jsonschema.Draft202012Validator({"$defs": schema["$defs"], "$ref": "#/$defs/shot_spec"})


def test_every_camera_has_a_spec_or_a_pending_draft() -> None:
    ids = [c["id"] for c in _manifest()["cameras"]]
    assert sorted(ids) == sorted(IN_MANIFEST + AWAITING_REF)
    for cid in IN_MANIFEST:
        assert _cam(cid).get("shot_spec"), cid
    for cid in AWAITING_REF:
        assert not _cam(cid).get("shot_spec") and not _cam(cid).get("reference_image"), cid
        assert _draft(cid)["elements"], cid


def test_manifest_specs_have_no_errors_or_design_gaps() -> None:
    findings = check_shot_specs(_manifest(), SCENE)
    bad = [f for f in findings if f["level"] == "error" or f["code"] == "DESIGN_GAP"]
    assert not bad, bad
    assert not [f for f in findings if f["code"] in ("NO_CRAFT", "NO_P0")]


@pytest.mark.parametrize("cid", NEW)
def test_new_specs_are_reviewed_not_raw_drafts(cid: str) -> None:
    spec = _cam(cid)["shot_spec"]
    assert not spec["summary"].startswith("DRAFT")
    assert spec["design_notes"] and spec["lighting_targets"]["must_have"]
    p0 = [e for e in spec["elements"] if e["priority"] == "P0"]
    assert 3 <= len(p0) <= 6
    assert len(spec["elements"]) <= 16  # curated, not the 30-asset projection dump


@pytest.mark.parametrize("cid", NEW)
def test_new_specs_pass_offline_preflight(cid: str) -> None:
    for stage in ("blockout", "light"):
        report = preflight(_manifest(), SCENE, cid, stage)
        assert report["errors"] == 0, report["findings"]


@pytest.mark.parametrize("cid", AWAITING_REF)
def test_pending_drafts_are_schema_valid_and_reference_real_assets(cid: str) -> None:
    spec = _draft(cid)
    errors = sorted(_spec_validator().iter_errors(spec), key=lambda e: e.path)
    assert not errors, [e.message for e in errors]
    ids = {a["id"] for a in _manifest()["assets"]}
    for el in spec["elements"]:
        assert el["assets"] and set(el["assets"]) <= ids, el["id"]
        if el["priority"] in ("P0", "P1"):
            assert el["craft"], el["id"]
    assert any(e["priority"] == "P0" for e in spec["elements"])


def test_reference_jobs_start_from_a_clay_frame_of_each_pending_camera() -> None:
    from tools.batch_image_gen import load_batch_jobs

    jobs = load_batch_jobs(JOBS)
    assert len(jobs) == len(AWAITING_REF)
    for cid, job in zip(AWAITING_REF, jobs, strict=True):
        layout, style = job.ref_images
        assert layout.name == f"{cid}_clay.png" and layout.parent.name == "_layout"
        assert style.is_file()  # the existing courtyard reference anchors the look
        assert job.mode == "edit" and job.input_fidelity == "high"
        assert not job.output_path.exists() or job.output_path.parent == SCENE / "refs"
        w, h = (int(v) for v in job.size.split("x"))
        cw, ch = _cam(cid)["resolution"]
        assert w / h == pytest.approx(cw / ch, rel=0.01)
