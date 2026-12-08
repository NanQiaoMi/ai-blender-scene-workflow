"""Every vintage camera is covered by the replication loop.

Every camera carries a hand-reviewed ``shot_spec`` in the manifest. The three street /
overview cameras got theirs in D7: R19 turned a clay layout frame from each camera into its
reference (``refs/shot_refs_jobs.json``), and the curated draft
(``replication/<cam>.shot_spec.draft.json``) went into the manifest with every region set where
the element appears *in that reference* (``regions_reviewed_for`` names it).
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
# References generated from a clay frame of the camera (R19), specs added in D7.
STREET = (
    "Cam_06_NeighborhoodStreet",
    "Cam_07_CountyBasinOverview",
    "Cam_08_StreetDetailsCloseup",
)
# Cameras whose AI reference cannot be framed in our layout: a new reference is generated from a
# clay frame at the solved pose (the original stays as the style anchor and is never overwritten).
REGEN_REF = ("Cam_02_WindowToCourtyard",)
# Solved poses: (camera, rms ceiling in px). Cam_05's AI reference is not metrically consistent
# (platform / piers ~1.5x too chunky for the mast), so its fit is looser (written with --force).
# Cam_03's reference puts the camera ~2.3 m off the left wall, wider than the corridor, so it is
# solved at 13 mm to keep the camera inside the corridor.
MATCHED = (
    # Cam_02: lens fixed at 22 mm so the sash corners pin the distance (~2 m from the window);
    # the AI ref's leaves do not fit one rigid window, so ~20 px (written with --force).
    ("Cam_02_WindowToCourtyard", 22.0),
    ("Cam_03_CorridorTracking", 12.0),
    ("Cam_05_CourtyardOrbit", 30.0),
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
    assert sorted(ids) == sorted(IN_MANIFEST + STREET)
    for cid in IN_MANIFEST + STREET:
        assert _cam(cid).get("shot_spec"), cid
    for cid in STREET:
        cam = _cam(cid)
        assert (SCENE / cam["reference_image"]).is_file(), cid
        assert cam["shot_spec"]["regions_reviewed_for"] == cam["reference_image"]
        # the curated draft it came from, element for element
        assert [e["id"] for e in cam["shot_spec"]["elements"]] == [
            e["id"] for e in _draft(cid)["elements"]
        ]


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


@pytest.mark.parametrize("cid", STREET)
def test_street_specs_are_schema_valid_and_reference_real_assets(cid: str) -> None:
    spec = _cam(cid)["shot_spec"]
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
    assert len(jobs) == len(STREET) + len(REGEN_REF)
    for cid, job in zip(STREET + REGEN_REF, jobs, strict=True):
        layout, style = job.ref_images
        assert layout.name == f"{cid}_clay.png" and layout.parent.name == "_layout"
        assert style.is_file()  # an existing reference anchors the look
        if cid in REGEN_REF:
            original = SCENE / _cam(cid)["reference_image"]
            assert style == original and job.output_path != original  # never overwrite it
        if cid in STREET:  # the generated image is the camera's reference now
            assert job.output_path == SCENE / _cam(cid)["reference_image"]
        assert job.mode == "edit" and job.input_fidelity == "high"
        assert not job.output_path.exists() or job.output_path.parent == SCENE / "refs"
        w, h = (int(v) for v in job.size.split("x"))
        cw, ch = _cam(cid)["resolution"]
        assert w / h == pytest.approx(cw / ch, rel=0.01)


@pytest.mark.parametrize(("cid", "max_rms"), MATCHED)
def test_solved_poses_reproduce_their_annotations(cid: str, max_rms: float) -> None:
    from blender_lib.camera_match import apply_to_config, solve_camera

    cam = _cam(cid)
    match = cam["shot_spec"]["camera_match"]
    assert match["fix_lens"] and len(match["points"]) >= 4
    result = solve_camera(cam)
    assert result.rms_px <= max_rms and not result.behind_camera
    solved = apply_to_config(cam, result)
    assert solved["location_m"] == pytest.approx(cam["location_m"], abs=0.02)
    assert solved["lens_mm"] == pytest.approx(cam["lens_mm"])


def test_cam_02_stands_in_the_classroom_aisle_facing_the_open_window() -> None:
    x, y, z = _cam("Cam_02_WindowToCourtyard")["location_m"]
    assert -3.48 < x < 3.6 and -4.8 < y < 4.8 and 1.0 < z < 1.8
    assert -1.73 < x < -1.02  # aisle between desk columns 1 and 2, ~2 m from the window
    assert _cam("Cam_02_WindowToCourtyard")["lens_mm"] <= 24.0  # wide enough to see the wing
    tx, ty, _ = _cam("Cam_02_WindowToCourtyard")["target_m"]
    assert tx < x and abs(ty - 1.2) < 1.0  # looks west at the open window (y = 1.2)


def _env(eid: str) -> dict:
    return next(e for e in _manifest()["environments"] if e["id"] == eid)


def _loc(aid: str) -> list[float]:
    return next(a for a in _manifest()["assets"] if a["id"] == aid)["transform"]["location_m"]


def test_corridor_runs_from_the_classroom_door_to_the_stairs_like_ref_03() -> None:
    """Ref 03: door near the camera, stairs ~12 m down the corridor (R20 re-layout)."""
    cor = _env("cor")
    oy, length = cor["origin_m"][1], cor["params"]["length"]
    assert length == pytest.approx(16.8) and oy - length / 2 == pytest.approx(-4.8)
    door_y = oy + cor["params"]["inner"]["doors"][0]["at"]
    assert door_y == pytest.approx(-3.6)  # the corner of the classroom nearest Cam_03
    ext = _env("ext")
    north_end = ext["origin_m"][1] + ext["params"]["length"] / 2
    assert north_end > oy + length / 2  # the facade still wraps the longer corridor
    stair_y = _loc("arch_staircase_flight")[1]
    assert _loc("arch_stair_wood_handrail")[1] == pytest.approx(stair_y)
    assert 10.0 < stair_y - door_y < 16.0
    # left wall, walking away from the door: bell, cabinet, trough (ref order)
    ys = [_loc(a)[1] for a in ("prop_vintage_school_bell", "prop_trophy_notice_cabinet")]
    ys.append(_loc("prop_ceramic_wash_trough")[1])
    assert door_y < ys[0] < ys[1] < ys[2] < stair_y
    railing = next(a for a in _manifest()["assets"] if a["id"] == "ext_balcony_railing_l2")
    assert railing["dimensions_m"]["depth_y"] == pytest.approx(length)
    assert railing["transform"]["location_m"][1] == pytest.approx(oy)


def test_cam_03_stays_inside_the_corridor() -> None:
    x, y, z = _cam("Cam_03_CorridorTracking")["location_m"]
    assert 3.77 < x < 5.82 and -4.8 < y < 12.0 and 0.9 < z < 1.7
