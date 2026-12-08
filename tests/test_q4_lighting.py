"""Q4 lighting: sun/camera planner, tonal stats gate, rig config and gobo (no Blender)."""

from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from blender_lib.lighting_plan import (
    classify_sun_angle,
    evaluate_shot,
    exposure_step,
    plan_scene_lighting,
    resolve_sun,
    rotation_for_direction,
    shot_sun_angle,
    sun_reaches_surface,
    sun_vector,
)
from blender_lib.lighting_rig import (
    CLAY_DOME_RGB,
    CLAY_DOME_STRENGTH,
    DEFAULT_RIG,
    clay_sun_energy,
    dapple_gobo_alpha,
    rig_config,
)
from blender_lib.tone_stats import compare_lighting_stats, srgb_to_linear_array, tone_stats
from tools.manifest_tool import validate_manifest
from tools.scene_qa import analyze_lighting_match
from tools.scene_qa import main as scene_qa_main

ROOT = Path(__file__).resolve().parents[1]
VINTAGE = ROOT / "scenes" / "vintage_old_school"


# --------------------------------------------------------------------------------------
# Sun geometry + shot planner
# --------------------------------------------------------------------------------------


def test_sun_vector_matches_measured_nishita_convention() -> None:
    # Measured in Blender 4.5: rotation 0 -> sun toward +Y, 90 -> toward +X.
    assert sun_vector(0.0, 0.0) == pytest.approx((0.0, 1.0, 0.0), abs=1e-9)
    assert sun_vector(0.0, 90.0) == pytest.approx((1.0, 0.0, 0.0), abs=1e-9)
    assert sun_vector(90.0, 33.0)[2] == pytest.approx(1.0)
    x, y, _ = sun_vector(0.0, 228.0)
    assert rotation_for_direction(x, y) == pytest.approx(228.0)


@pytest.mark.parametrize(
    ("angle", "expected"),
    [(10, "back"), (90, "side"), (120, "three_quarter_front"), (170, "front"), (180, "front")],
)
def test_classify_sun_angle(angle: float, expected: str) -> None:
    assert classify_sun_angle(angle) == expected


def test_front_lit_exterior_is_flagged_and_suggestion_fixes_it() -> None:
    cam = {"id": "Cam_X", "location_m": [0, -10, 2], "target_m": [0, 0, 2]}  # looks +Y
    # Sun toward -Y = behind the camera.
    assert shot_sun_angle(cam["location_m"], cam["target_m"], 180.0) == pytest.approx(180.0)
    res = evaluate_shot(cam, elevation_deg=18.0, rotation_deg=180.0)
    assert not res["passed"]
    assert res["class"] == "front"
    assert any(i.startswith("FLAT_FRONT_LIGHT") for i in res["issues"])

    fixed = evaluate_shot(
        {**cam, "sun_rotation_override_deg": res["suggested_sun_rotation_deg"]},
        elevation_deg=18.0,
        rotation_deg=180.0,
    )
    assert fixed["passed"], fixed["issues"]
    assert fixed["class"] == "side"


def test_interior_defaults_to_any_intent_but_checks_sun_reaches_window() -> None:
    cam = {
        "id": "Cam_In",
        "location_m": [2, 0, 1.5],
        "target_m": [-2, 0, 1.2],
        "is_interior": True,
        "sun_receiving_normal": [-1, 0, 0],  # west window
    }
    lit = evaluate_shot(cam, elevation_deg=16.0, rotation_deg=270.0)  # sun in the west
    assert lit["passed"], lit["issues"]
    assert lit["sun_receive_dot"] > 0.9

    dark = evaluate_shot(cam, elevation_deg=16.0, rotation_deg=90.0)  # sun in the east
    assert any(i.startswith("NO_SUN_ON_SUBJECT") for i in dark["issues"])
    sug = dark["suggested_sun_rotation_deg"]
    assert sun_reaches_surface([-1, 0, 0], 16.0, sug) > 0.15


def test_high_sun_on_exterior_is_top_light() -> None:
    cam = {"id": "Ext", "location_m": [-10, 0, 2], "target_m": [0, 0, 2]}
    res = evaluate_shot(cam, elevation_deg=70.0, rotation_deg=0.0)
    assert any(i.startswith("TOP_LIGHT_FLAT") for i in res["issues"])


def test_resolve_sun_prefers_rig_then_nishita() -> None:
    assert resolve_sun({"nishita_sky": {"sun_elevation_deg": 30}})["elevation_deg"] == 30
    both = {"nishita_sky": {"sun_rotation_deg": 10}, "rig": {"sun": {"rotation_deg": 99}}}
    assert resolve_sun(both)["rotation_deg"] == 99


def test_vintage_manifest_lighting_plan_passes_and_uses_cheats() -> None:
    manifest = json.loads((VINTAGE / "scene_manifest.json").read_text(encoding="utf-8"))
    plan = plan_scene_lighting(manifest)
    assert plan["passed"], [s for s in plan["shots"] if not s["passed"]]
    by_id = {s["camera"]: s for s in plan["shots"]}
    # Without the per-shot cheat the facade camera is front-lit (diagnosed in Q4).
    facade = next(c for c in manifest["cameras"] if c["id"] == "Cam_04_ExteriorFacadeWide")
    raw = {k: v for k, v in facade.items() if k != "sun_rotation_override_deg"}
    sun = plan["sun"]
    before = evaluate_shot(raw, elevation_deg=sun["elevation_deg"], rotation_deg=228.0)
    assert before["class"] == "front"
    assert by_id["Cam_04_ExteriorFacadeWide"]["class"] == "side"


def test_exposure_step_converges_and_clamps() -> None:
    ev = 0.0
    measured = 0.03
    for _ in range(6):  # toy display: median scales as 2**(0.8 * ev)
        ev = exposure_step(measured, 0.12, ev)
        measured = 0.03 * 2 ** (0.8 * ev)
    assert math.log2(0.12 / measured) == pytest.approx(0.0, abs=0.2)
    assert exposure_step(1e-6, 1.0, 7.5) == 8.0
    assert exposure_step(0.1, 0.1, -1.25) == -1.25


# --------------------------------------------------------------------------------------
# Tone stats + compare gate
# --------------------------------------------------------------------------------------


def _scene_like(gain: float = 1.0, shadow_gain: float = 1.0, seed: int = 3) -> np.ndarray:
    """Synthetic frame: textured midtones, a sun patch and a shadow band (display sRGB)."""
    rng = np.random.default_rng(seed)
    lin = np.full((240, 320, 3), 0.12, dtype=np.float32)
    lin *= 1.0 + 0.25 * rng.standard_normal((240, 320, 1)).astype(np.float32)
    lin[40:120, 60:200] *= 4.0  # sun patch
    lin[160:, :] *= 0.25 * shadow_gain  # shadow band
    lin *= np.array([1.05, 1.0, 0.9], dtype=np.float32) * gain
    lin = np.clip(lin, 0.0, 1.0)
    return np.where(lin <= 0.0031308, lin * 12.92, 1.055 * lin ** (1 / 2.4) - 0.055)


def test_srgb_to_linear_round_trip_points() -> None:
    out = srgb_to_linear_array(np.array([0.0, 0.5, 1.0]))
    assert out == pytest.approx([0.0, 0.21404, 1.0], abs=1e-4)


def test_tone_stats_keys_and_monotonic_exposure() -> None:
    a, b = tone_stats(_scene_like()), tone_stats(_scene_like(gain=0.25))
    assert {"p50", "shadow_stops", "lit_share", "warmth", "local_contrast"} <= a.keys()
    assert a["p50"] > b["p50"]
    assert a["warmth"] > 0
    with pytest.raises(ValueError):
        tone_stats(np.zeros((4, 4)))


def test_identical_frames_pass_and_dark_crushed_frame_fails() -> None:
    ref = tone_stats(_scene_like())
    assert compare_lighting_stats(ref, ref)["passed"]

    bad = tone_stats(_scene_like(gain=0.3, shadow_gain=0.08))
    rep = compare_lighting_stats(ref, bad)
    assert not rep["passed"]
    codes = {i.split(":")[0] for i in rep["issues"]}
    assert {"EXPOSURE_MISMATCH", "SHADOWS_CRUSHED"} <= codes
    assert rep["deltas"]["exposure_stops"] < -0.6
    assert rep["hints"]


def test_tolerance_override_relaxes_gate() -> None:
    ref, ren = tone_stats(_scene_like()), tone_stats(_scene_like(gain=0.55))
    assert not compare_lighting_stats(ref, ren)["passed"]
    assert compare_lighting_stats(ref, ren, {"exposure_stops": 2.0, "shadow_stops": 3.0})["passed"]


# --------------------------------------------------------------------------------------
# Real refs vs the committed v1 finals (the acceptance criterion of Q4)
# --------------------------------------------------------------------------------------

_PAIRS = [
    ("01_classroom_golden_hour.png", "05_final_cam01_classroom_golden.png"),
    ("02_window_to_courtyard.png", "05_final_cam02_window_courtyard.png"),
    ("03_corridor_stairwell.png", "05_final_cam03_corridor_golden.png"),
    ("04_exterior_facade_wide.png", "05_final_cam04_exterior_facade.png"),
    ("05_courtyard_main_gate.png", "05_final_cam05_courtyard_orbit.png"),
]


@pytest.mark.parametrize(("ref", "render"), _PAIRS)
def test_v1_finals_fail_lighting_gate(ref: str, render: str) -> None:
    ref_p, ren_p = VINTAGE / "refs" / ref, VINTAGE / "renders" / render
    if not (ref_p.is_file() and ren_p.is_file()):
        pytest.skip("reference/render images not present")
    rep = analyze_lighting_match(ref_p, ren_p)
    assert not rep["passed"]
    codes = {i.split(":")[0] for i in rep["issues"]}
    assert codes & {"EXPOSURE_MISMATCH", "SHADOWS_CRUSHED"}, rep["issues"]


def test_compare_lighting_cli_exit_codes(tmp_path: Path) -> None:
    good = tmp_path / "ref.png"
    dark = tmp_path / "dark.png"
    Image.fromarray((_scene_like() * 255).astype(np.uint8)).save(good)
    Image.fromarray((_scene_like(gain=0.2, shadow_gain=0.1) * 255).astype(np.uint8)).save(dark)
    out_json = tmp_path / "report.json"
    assert scene_qa_main(["compare-lighting", str(good), str(good)]) == 0
    assert scene_qa_main(["compare-lighting", str(good), str(dark), "--json", str(out_json)]) == 1
    assert out_json.is_file()


def test_plan_lighting_cli_on_vintage_manifest() -> None:
    assert scene_qa_main(["plan-lighting", str(VINTAGE / "scene_manifest.json")]) == 0


# --------------------------------------------------------------------------------------
# Rig config + gobo + schema
# --------------------------------------------------------------------------------------


def test_rig_config_merges_defaults_one_level() -> None:
    cfg = rig_config({"rig": {"sky": {"strength": 2.0}, "exposure": {"mode": "fixed"}}})
    assert cfg["sky"]["strength"] == 2.0
    assert cfg["sky"]["sun_intensity"] == DEFAULT_RIG["sky"]["sun_intensity"]
    assert cfg["exposure"]["mode"] == "fixed"
    assert cfg["exposure"]["iterations"] == DEFAULT_RIG["exposure"]["iterations"]
    assert rig_config({})["look"] == "AgX - Base Contrast"


def test_dapple_gobo_density_range_and_feathered_border() -> None:
    a = dapple_gobo_alpha(128, seed=5, density=0.45)
    assert a.shape == (128, 128) and a.dtype == np.float32
    assert float(a.min()) >= 0.0 and float(a.max()) <= 1.0
    assert 0.25 < float(a.mean()) < 0.6
    assert float(a[0].max()) == 0.0 and float(a[:, -1].max()) == 0.0
    assert np.array_equal(a, dapple_gobo_alpha(128, seed=5, density=0.45))
    with pytest.raises(ValueError):
        dapple_gobo_alpha(64, density=1.5)


def test_schema_accepts_q4_fields_and_rejects_bad_intent(tmp_path: Path) -> None:
    for path in sorted((ROOT / "scenes").glob("*/scene_manifest.json")):
        assert validate_manifest(path) == [], path
    data = json.loads((VINTAGE / "scene_manifest.json").read_text(encoding="utf-8"))
    data["cameras"][0]["lighting_intent"] = "sideways"
    out = tmp_path / "scene_manifest.json"
    out.write_text(json.dumps(data), encoding="utf-8")
    assert validate_manifest(out)


def test_clay_sun_energy_matches_zone1_setup_and_scales_with_dome() -> None:
    # Defaults reproduce build_zone1.py's proven clay balance (dome 0.22, sun lamp 5.5).
    assert clay_sun_energy() == pytest.approx(5.5, abs=0.1)
    e = clay_sun_energy(CLAY_DOME_RGB, CLAY_DOME_STRENGTH, 10.0)
    assert clay_sun_energy(CLAY_DOME_RGB, CLAY_DOME_STRENGTH * 2, 10.0) == pytest.approx(2 * e)
    assert clay_sun_energy((1.0, 1.0, 1.0), 1.0, 1.0) == pytest.approx(math.pi)


def test_shadow_cheat_targets_match_name_prefixes() -> None:
    from blender_lib.lighting_rig import shadow_cheat_targets

    names = ["ext_adjacent_school_wing", "inst_wing_north_annex", "ext_facade_wall_bay_l1", "Sun"]
    assert shadow_cheat_targets(names, ["ext_adjacent_school_wing", "inst_wing_"]) == [
        "ext_adjacent_school_wing",
        "inst_wing_north_annex",
    ]
    assert shadow_cheat_targets(names, None) == []
    assert shadow_cheat_targets(names, [""]) == []
