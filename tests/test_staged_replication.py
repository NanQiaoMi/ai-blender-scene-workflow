"""P5 staged replication loop: stage pass lines, stage tracking, preflight and shot_spec drafts."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest
from PIL import Image
from test_replication_loop import _synthetic_scene

from blender_lib.shot_fidelity import (
    DEFAULT_ACCEPTANCE,
    STAGE_MODE,
    STAGES,
    next_stage,
    score_shot,
    stage_acceptance,
)
from tools.manifest_tool import validate_manifest
from tools.replicate import (
    GATE_VERSION,
    current_stage,
    judge_iteration,
    main,
    read_ledger,
    resolve_stage,
    score_and_record,
)
from tools.replicate_stages import draft_shot_spec, preflight

# --------------------------------------------------------------------------- stage lines


def test_stage_order_and_modes() -> None:
    assert STAGES == ("blockout", "primary", "secondary", "tertiary", "material", "light")
    assert [STAGE_MODE[s] for s in STAGES] == ["clay"] * 4 + ["lookdev"] * 2
    assert next_stage("blockout") == "primary" and next_stage("light") is None


def test_stage_acceptance_defaults_and_overrides() -> None:
    assert stage_acceptance("blockout") == {"structure": 0.30}
    assert stage_acceptance("secondary") == {
        "structure": 0.45,
        "detail": 0.55,
        "element_match": 0.55,
    }
    assert stage_acceptance("tertiary") == DEFAULT_ACCEPTANCE["clay"]
    assert stage_acceptance("light") == DEFAULT_ACCEPTANCE["lookdev"]
    spec = {"acceptance": {"clay": {"detail": 0.6}, "primary": {"structure": 0.35}}}
    # Whole-mode overrides feed the full-line stages only; stage overrides win.
    assert stage_acceptance("tertiary", spec)["detail"] == 0.6
    assert stage_acceptance("secondary", spec)["detail"] == 0.55
    assert stage_acceptance("primary", spec) == {"structure": 0.35, "element_match": 0.40}
    spec2 = {"acceptance": {"clay": {"detail": 0.6}, "tertiary": {"detail": 0.65}}}
    assert stage_acceptance("tertiary", spec2)["detail"] == 0.65
    with pytest.raises(ValueError):
        stage_acceptance("polish")


STAGE_SPEC = {
    "elements": [
        {"id": "roof", "priority": "P0", "assets": ["roof_a"]},
        {"id": "desks", "priority": "P1", "assets": ["desk"]},
    ]
}
PROXY_PROBE = {
    "assets": {
        "roof_a": {"visible_fraction": 0.2, "bbox": [0.1, 0.1, 0.9, 0.4], "proxy": True},
        "desk": {"visible_fraction": 0.0, "bbox": None, "in_frustum": False},
    }
}
REAL_PROBE = {
    "assets": {
        "roof_a": {"visible_fraction": 0.2, "bbox": [0.1, 0.1, 0.9, 0.4]},
        "desk": {"visible_fraction": 0.05, "bbox": [0.2, 0.5, 0.8, 0.9], "instances_visible": 3},
    }
}
IDS = {"roof_a", "desk"}


def test_blockout_accepts_proxies_and_ignores_p1() -> None:
    ref = _synthetic_scene()
    card = score_shot(
        ref, ref, STAGE_SPEC, mode="clay", probe=PROXY_PROBE, manifest_asset_ids=IDS,
        stage="blockout",
    )  # fmt: skip
    assert card["stage"] == "blockout"
    assert card["passed"], card["failures"]
    kinds = {f["kind"] for f in card["fixes"]}
    assert "element_blockout_proxy" not in kinds
    assert not kinds & {"detail_deficit", "detail_deficit_unassigned", "lighting", "color"}
    # The P1 element that is still missing stays on the fix list, it just does not block.
    assert "element_missing" in kinds


def test_primary_blocks_on_proxies_and_missing_p1() -> None:
    ref = _synthetic_scene()
    card = score_shot(
        ref, ref, STAGE_SPEC, mode="clay", probe=PROXY_PROBE, manifest_asset_ids=IDS,
        stage="primary",
    )  # fmt: skip
    assert not card["passed"]
    assert any("roof" in f and "desks" in f for f in card["failures"])
    ok = score_shot(
        ref, ref, STAGE_SPEC, mode="clay", probe=REAL_PROBE, manifest_asset_ids=IDS,
        stage="primary",
    )  # fmt: skip
    assert ok["passed"], ok["failures"]


def test_early_stage_drops_detail_fixes_that_late_stage_keeps() -> None:
    ref = _synthetic_scene()
    flat = ref.copy()
    h = flat.shape[0]
    flat[h // 3 : 2 * h // 3] = (0.78, 0.66, 0.52)
    flat[2 * h // 3 :] = (0.45, 0.42, 0.38)
    early = score_shot(ref, flat, mode="clay", stage="primary")
    late = score_shot(ref, flat, mode="clay", stage="secondary")
    assert not any(f["kind"].startswith("detail") for f in early["fixes"])
    assert any(f["kind"].startswith("detail") for f in late["fixes"])
    assert [f["rank"] for f in early["fixes"]] == list(range(1, len(early["fixes"]) + 1))


def test_material_stage_ignores_tone_but_light_does_not() -> None:
    ref = _synthetic_scene()
    dark = np.clip(ref * 0.35, 0, 1)
    mat = score_shot(ref, dark, mode="lookdev", stage="material")
    light = score_shot(ref, dark, mode="lookdev", stage="light")
    assert light["scores"]["tone"] < 1.0
    assert not any(f.startswith("tone:") for f in mat["failures"])
    assert any(f.startswith("tone:") for f in light["failures"])
    assert not any(f["kind"] == "lighting" for f in mat["fixes"])


def test_stage_mode_mismatch_and_unknown_stage() -> None:
    ref = _synthetic_scene()
    with pytest.raises(ValueError):
        score_shot(ref, ref, mode="clay", stage="material")
    with pytest.raises(ValueError):
        score_shot(ref, ref, mode="clay", stage="polish")


def test_without_stage_behaviour_is_unchanged() -> None:
    ref = _synthetic_scene()
    card = score_shot(ref, ref, mode="clay")
    assert card["stage"] is None
    assert card["acceptance"] == DEFAULT_ACCEPTANCE["clay"]


# --------------------------------------------------------------------------- stage tracking


def _h(i: int, stage: str | None, passed: bool, overall: float = 0.5) -> dict:
    mode = STAGE_MODE.get(stage or "", "clay")
    return {
        "iter": i,
        "stage": stage,
        "mode": mode,
        "passed": passed,
        "overall": overall,
        "gate_version": GATE_VERSION,
    }


def test_current_stage_advances_only_on_pass() -> None:
    assert current_stage([]) == "blockout"
    assert current_stage([_h(1, None, True)]) == "blockout"  # legacy entries are ignored
    assert current_stage([_h(1, "blockout", False)]) == "blockout"
    assert current_stage([_h(1, "blockout", True)]) == "primary"
    assert current_stage([_h(1, "blockout", True), _h(2, "primary", False)]) == "primary"
    assert current_stage([_h(1, "light", True)]) == "light"


def test_resolve_stage_rollback_free_skip_needs_force() -> None:
    hist = [_h(1, "blockout", True), _h(2, "primary", True)]  # at secondary
    assert resolve_stage(hist, None) == ("secondary", False)
    assert resolve_stage(hist, "blockout") == ("blockout", False)
    with pytest.raises(SystemExit):
        resolve_stage(hist, "material")
    assert resolve_stage(hist, "material", force=True) == ("material", True)


def test_judge_compares_within_the_same_stage_only() -> None:
    hist = [
        {**_h(1, "primary", True, 0.80), "instrument": "x"},
        {**_h(2, "secondary", False, 0.50), "instrument": "x"},
    ]
    entry = {**_h(3, "secondary", False, 0.56), "instrument": "x"}
    j = judge_iteration(hist, entry)
    assert j["verdict"] == "improved" and j["best_iter"] == 2
    first_tertiary = {**_h(4, "tertiary", False, 0.40), "instrument": "x"}
    assert judge_iteration(hist, first_tertiary)["verdict"] == "baseline"


def _scene(tmp_path: Path, *, spec: dict | None = None) -> Path:
    scene = tmp_path / "scene"
    (scene / "refs").mkdir(parents=True)
    ref = (_synthetic_scene() * 255).astype(np.uint8)
    Image.fromarray(ref).save(scene / "refs" / "ref.png")
    Image.fromarray(ref).save(tmp_path / "render.png")
    manifest = {
        "assets": [{"id": "roof_a"}, {"id": "desk"}],
        "cameras": [
            {
                "id": "Cam_A",
                "reference_image": "refs/ref.png",
                "shot_spec": spec if spec is not None else STAGE_SPEC,
            }
        ],
    }
    path = scene / "scene_manifest.json"
    path.write_text(json.dumps(manifest), encoding="utf-8")
    return path


def test_score_and_record_walks_the_stages(tmp_path: Path) -> None:
    mpath = _scene(tmp_path)
    probe = tmp_path / "probe.json"
    probe.write_text(json.dumps(REAL_PROBE), encoding="utf-8")
    render = tmp_path / "render.png"
    seen = []
    for _ in range(4):
        res = score_and_record(mpath, "Cam_A", render, probe_path=probe)
        seen.append((res["entry"]["stage"], res["entry"].get("advance_to")))
    assert seen == [
        ("blockout", "primary"),
        ("primary", "secondary"),
        ("secondary", "tertiary"),
        ("tertiary", "material"),
    ]
    # A lookdev stage cannot be scored as clay.
    with pytest.raises(SystemExit):
        score_and_record(mpath, "Cam_A", render, probe_path=probe, mode="clay")
    for stage in ("material", "light"):
        res = score_and_record(mpath, "Cam_A", render, probe_path=probe, stage=stage)
        assert res["entry"]["stage"] == stage
    last = res["entry"]
    if last["passed"]:
        assert last["status"] == "ready_for_human_review" and "advance_to" not in last
    hist = read_ledger(mpath.parent / "replication" / "Cam_A.ledger.jsonl")
    assert [h["stage"] for h in hist] == list(STAGES)
    assert all("status" not in h for h in hist[:-1])
    assert str(tmp_path) not in json.dumps(hist)


def test_one_off_score_with_other_mode_is_unstaged(tmp_path: Path) -> None:
    # `score --mode lookdev --no-record` on a camera still at blockout (R6d comparisons).
    mpath = _scene(tmp_path)
    render = tmp_path / "render.png"
    res = score_and_record(mpath, "Cam_A", render, mode="lookdev", record=False)
    assert res["entry"]["mode"] == "lookdev" and res["entry"]["stage"] is None
    assert "advance_to" not in res["entry"] and "status" not in res["entry"]
    assert not (mpath.parent / "replication" / "Cam_A.ledger.jsonl").exists()
    # Recording still refuses the mismatch.
    with pytest.raises(SystemExit):
        score_and_record(mpath, "Cam_A", render, mode="lookdev")


# --------------------------------------------------------------------------- preflight


def _pf_manifest(tmp_path: Path) -> tuple[dict, Path]:
    scene = tmp_path / "pf"
    (scene / "refs").mkdir(parents=True)
    (scene / "refs" / "ref.png").write_bytes(b"x")
    (scene / "assets" / "roof_a").mkdir(parents=True)
    (scene / "assets" / "roof_a" / "build.py").write_text("", encoding="utf-8")
    manifest = {
        "assets": [
            {
                "id": "roof_a",
                "tier": "small",
                "dimensions_m": {"width_x": 8, "depth_y": 6, "height_z": 4},
                "transform": {"location_m": [0, 0, 0]},
            },
            {
                "id": "desk",
                "tier": "auto",
                "dimensions_m": {"width_x": 1, "depth_y": 0.5, "height_z": 0.8},
                "transform": {"location_m": [2, -3, 0]},
            },
        ],
        "cameras": [
            {
                "id": "Cam_A",
                "resolution": [1280, 720],
                "lens_mm": 35,
                "location_m": [0, -14, 2],
                "target_m": [0, 0, 2],
                "reference_image": "refs/ref.png",
                "shot_spec": {
                    "elements": [
                        {"id": "roof", "priority": "P0", "assets": ["roof_a"]},
                        {"id": "desks", "priority": "P1", "assets": ["desk"]},
                        {"id": "door", "priority": "P1", "assets": ["door_missing"]},
                    ]
                },
            }
        ],
        "lighting": {"rig": {"sun": {"elevation_deg": 30, "rotation_deg": 0}}},
    }
    return manifest, scene


def _codes(res: dict, level: str = "error") -> set[str]:
    return {f["code"] for f in res["findings"] if f["level"] == level}


def test_preflight_is_cumulative_per_stage(tmp_path: Path) -> None:
    manifest, scene = _pf_manifest(tmp_path)
    empty_texel = {"rows": [], "findings": []}
    clean_plan = {"issues": []}

    blockout = preflight(manifest, scene, "Cam_A", "blockout")
    assert blockout["passed"], blockout["findings"]
    assert "ELEMENT_NO_ASSET" in _codes(blockout, "warn")  # P1 door: later stage

    primary = preflight(manifest, scene, "Cam_A", "primary")
    assert _codes(primary) == {"ELEMENT_NO_ASSET", "NOT_BUILT"}  # door + desk has no build.py

    (scene / "assets" / "desk").mkdir(parents=True)
    (scene / "assets" / "desk" / "build.py").write_text("", encoding="utf-8")
    manifest["cameras"][0]["shot_spec"]["elements"].pop()  # drop the door
    assert preflight(manifest, scene, "Cam_A", "primary")["passed"]

    secondary = preflight(manifest, scene, "Cam_A", "secondary", texel=empty_texel)
    assert _codes(secondary) == {"TIER_UNDER"}  # an 8 m roof filling the frame is not "small"
    manifest["assets"][0]["tier"] = "auto"
    assert preflight(manifest, scene, "Cam_A", "secondary", texel=empty_texel)["passed"]

    bad_plan = {"issues": [{"level": "error", "code": "unknown_material", "message": "m"}]}
    material = preflight(
        manifest, scene, "Cam_A", "material", texel=empty_texel, lookdev_plan=bad_plan
    )
    assert _codes(material) == {"LOOKDEV_unknown_material"}
    texel_low = {
        "rows": [{"texture": "t", "users": ["roof_a"]}],
        "findings": ["TEXEL_DENSITY_LOW[t]: 100 px/m"],
    }
    sec_low = preflight(manifest, scene, "Cam_A", "secondary", texel=texel_low)
    assert "TEXEL_DENSITY_LOW" in _codes(sec_low, "warn")
    mat_low = preflight(
        manifest, scene, "Cam_A", "material", texel=texel_low, lookdev_plan=clean_plan
    )
    assert "TEXEL_DENSITY_LOW" in _codes(mat_low)

    # A noon sun on an exterior shot is flat top light; a low sun is not.
    low = preflight(manifest, scene, "Cam_A", "light", texel=empty_texel, lookdev_plan=clean_plan)
    noon = preflight(
        {**manifest, "lighting": {"rig": {"sun": {"elevation_deg": 75, "rotation_deg": 0}}}},
        scene,
        "Cam_A",
        "light",
        texel=empty_texel,
        lookdev_plan=clean_plan,
    )
    assert "LIGHTING_PLAN" not in _codes(low)
    assert "LIGHTING_PLAN" in _codes(noon)


def test_preflight_needs_spec_and_reference(tmp_path: Path) -> None:
    manifest, scene = _pf_manifest(tmp_path)
    cam = manifest["cameras"][0]
    cam.pop("shot_spec")
    cam["reference_image"] = "refs/nope.png"
    res = preflight(manifest, scene, "Cam_A", "blockout")
    assert _codes(res) == {"NO_SHOT_SPEC", "REFERENCE_NOT_FOUND"}


# --------------------------------------------------------------------------- init (draft)


def _draft_manifest() -> dict:
    def asset(aid: str, w: float, d: float, h: float, loc: list[float], **kw) -> dict:
        return {
            "id": aid,
            "name": aid.title(),
            "dimensions_m": {"width_x": w, "depth_y": d, "height_z": h},
            "transform": {"location_m": loc},
            **kw,
        }

    return {
        "camera": {
            "resolution": [1280, 720],
            "lens_mm": 35,
            "location_m": [0, -10, 1.6],
            "target_m": [0, 0, 1.2],
        },
        "assets": [
            asset("kiosk", 4, 3, 3, [0, 0, 0]),
            asset("bench", 1.6, 0.5, 0.5, [1.5, -4, 0]),
            asset("cup", 0.02, 0.02, 0.03, [0, 8, 0.8]),
            asset("behind", 2, 2, 2, [0, -20, 0]),
            asset("hills", 400, 50, 60, [0, 200, 0], collection="07_Horizon"),
        ],
        "instances": [
            {"id": "bench_2", "asset_id": "bench", "transform": {"location_m": [-1.5, -4, 0]}},
        ],
    }


def test_draft_shot_spec_from_manifest_projection() -> None:
    draft = draft_shot_spec(_draft_manifest(), "camera")
    els = {e["id"]: e for e in draft["shot_spec"]["elements"]}
    assert set(els) == {"kiosk", "bench", "hills"}  # cup too small, "behind" off frame
    assert els["kiosk"]["priority"] == "P0"
    assert els["bench"]["min_count"] == 2 and els["bench"]["kind"] == "cluster"
    assert els["hills"]["priority"] == "P2" and els["hills"]["kind"] == "surface"
    for e in els.values():
        x0, y0, x1, y1 = e["region"]
        assert 0 <= x0 < x1 <= 1 and 0 <= y0 < y1 <= 1
        assert e["craft"] == []
    assert any("reference_image" in n for n in draft["notes"])
    assert any("1 visible asset" in n and "cup" in n for n in draft["notes"])
    capped = draft_shot_spec(_draft_manifest(), "camera", max_elements=1)
    assert [e["id"] for e in capped["shot_spec"]["elements"]] == ["hills"]


def test_init_cli_draft_then_write_keeps_hand_edits(tmp_path: Path) -> None:
    scene = tmp_path / "s"
    scene.mkdir()
    mpath = scene / "scene_manifest.json"
    mpath.write_text(json.dumps(_draft_manifest()), encoding="utf-8")
    assert main(["init", str(mpath), "--camera", "camera"]) == 0
    draft_file = scene / "replication" / "camera.shot_spec.draft.json"
    draft = json.loads(draft_file.read_text(encoding="utf-8"))
    assert str(tmp_path) not in draft_file.read_text(encoding="utf-8")
    draft["shot_spec"]["elements"][0]["craft"] = ["hand edit"]
    draft_file.write_text(json.dumps(draft), encoding="utf-8")

    assert main(["init", str(mpath), "--camera", "camera", "--write"]) == 0
    written = json.loads(mpath.read_text(encoding="utf-8"))["camera"]["shot_spec"]
    assert written["elements"][0]["craft"] == ["hand edit"]
    # A second --write refuses to replace the spec without --force.
    assert main(["init", str(mpath), "--camera", "camera", "--write"]) == 1


def test_draft_for_real_scene_is_schema_valid(tmp_path: Path) -> None:
    v4 = Path(__file__).resolve().parent.parent / "scenes" / "demo_cozy_corner_v4"
    manifest = json.loads((v4 / "scene_manifest.json").read_text(encoding="utf-8"))
    draft = draft_shot_spec(manifest, "Cam_01_Kiosk")
    p0 = [e for e in draft["shot_spec"]["elements"] if e["priority"] == "P0"]
    assert 1 <= len(p0) <= 5
    cam = next(c for c in manifest["cameras"] if c["id"] == "Cam_01_Kiosk")
    cam["shot_spec"] = draft["shot_spec"]
    path = tmp_path / "scene_manifest.json"
    path.write_text(json.dumps(manifest), encoding="utf-8")
    assert not validate_manifest(path)
