"""D5 lighting: shot light plan, clay skylight calibration, sun picker, tone solver (no Blender)."""

from __future__ import annotations

import json
import math
from pathlib import Path

import pytest

from blender_lib.lighting_plan import sun_vector
from blender_lib.lighting_rig import (
    CLAY_HAZE_DENSITY_PER_STRENGTH,
    DEFAULT_RIG,
    clay_haze_params,
    configure_eevee_preview,
    parse_kelvin,
    pick_sun_candidate,
    rig_config,
    shot_light_plan,
    sun_search_grid,
    tree_asset_for,
    tree_shadow_origin,
)
from blender_lib.sky_clouds import (
    clay_sky_luminance,
    clay_sun_energy_for_sky,
    cloud_threshold,
    kelvin_color,
    kelvin_tint,
    lamp_color,
    skylight_irradiance,
)
from blender_lib.tone_solver import (
    AGX_LOOKS,
    look_index,
    param_bounds,
    solve_step,
    solver_config,
    tone_error,
)
from tools.manifest_tool import validate_manifest

ROOT = Path(__file__).resolve().parents[1]
VINTAGE = ROOT / "scenes" / "vintage_old_school"
SUN = {"elevation_deg": 16.5, "rotation_deg": 228.0, "size_deg": 1.15}
CARDS = [
    {"name": "Floor_Bounce", "location_m": [0, 0, 0], "target_m": [0, 0, 1], "energy": 30.0},
    {
        "name": "Sun_Bounce",
        "location_m": [0, 0, 0],
        "target_m": [0, 0, 1],
        "energy": 20.0,
        "sun_driven": True,
    },
]


def _rig(**extra: object) -> dict:
    return rig_config({"rig": {"bounce_cards": CARDS, **extra}})


def _cam(**targets: object) -> dict:
    return {"id": "Cam", "shot_spec": {"lighting_targets": dict(targets)}}


# ----------------------------------------------------------------------- shot light plan


def test_fills_are_off_by_default_and_need_a_written_reason() -> None:
    rig = _rig()
    assert shot_light_plan(None, rig, SUN)["fill_lights"] == []
    plan = shot_light_plan(
        _cam(
            fill_lights=[
                {"name": "Floor_Bounce", "reason": "ref shows warm floor bounce on the desks"},
                {"name": "Sun_Bounce", "reason": "short"},
                {"name": "Nope", "reason": "not a card in the rig at all"},
            ]
        ),
        rig,
        SUN,
    )
    assert plan["fill_lights"] == ["Floor_Bounce"]
    assert {r["name"] for r in plan["fill_rejected"]} == {"Sun_Bounce", "Nope"}


def test_sun_driven_fill_dies_without_sun() -> None:
    cam = _cam(fill_lights=[{"name": "Sun_Bounce", "reason": "sunlit floor kicks into ceiling"}])
    assert shot_light_plan(cam, _rig(), SUN)["fill_lights"] == ["Sun_Bounce"]
    dusk = {**SUN, "elevation_deg": -1.0}
    assert shot_light_plan(cam, _rig(), dusk, "dusk")["fill_lights"] == []


def test_practicals_auto_off_in_daylight_on_at_dusk() -> None:
    rig = _rig()
    day = shot_light_plan(None, rig, SUN, "day")
    assert not day["practicals_on"] and day["practical_scale"] == 0.0
    dusk = shot_light_plan(None, rig, {**SUN, "elevation_deg": -2.0}, "dusk")
    assert dusk["practicals_on"] and dusk["practical_scale"] == DEFAULT_RIG["practicals_dusk_scale"]
    # "on" in daylight only with a reason.
    assert not shot_light_plan(_cam(practicals={"mode": "on"}), rig, SUN)["practicals_on"]
    on = shot_light_plan(_cam(practicals={"mode": "on", "reason": "lamp lit in ref"}), rig, SUN)
    assert on["practicals_on"] and on["practical_scale"] == DEFAULT_RIG["practicals_day_scale"]
    assert not shot_light_plan(_cam(practicals={"mode": "off"}), rig, {**SUN}, "dusk")[
        "practicals_on"
    ]


def test_haze_only_when_shot_asks_for_aerial_perspective() -> None:
    rig = _rig()
    assert shot_light_plan(_cam(), rig, SUN)["aerial_perspective"] == 0.0
    assert shot_light_plan(_cam(aerial_perspective=True), rig, SUN)["aerial_perspective"] == 0.18
    asked = _cam(aerial_perspective={"strength": 0.4, "reason": "distant hills fade in ref"})
    assert shot_light_plan(asked, rig, SUN)["aerial_perspective"] == 0.4
    # No shot_spec at all: leave the configured mist untouched (None = do not override).
    assert shot_light_plan({"id": "Legacy"}, rig, SUN)["aerial_perspective"] is None


def test_shot_sun_targets_and_kelvin_from_key_color() -> None:
    cam = _cam(sun_elevation_deg=24.0, sun_size_deg=2.5, key_color="深琥珀 ~3000K")
    cam["sun_rotation_override_deg"] = 250.0
    plan = shot_light_plan(cam, _rig(), SUN)
    assert plan["sun_rotation_deg"] == 250.0
    assert plan["sun_elevation_deg"] == 24.0
    assert plan["sun_size_deg"] == 2.5
    assert plan["sun_kelvin"] == 3000.0
    assert shot_light_plan(None, _rig(), SUN)["sun_kelvin"] == DEFAULT_RIG["sun"]["kelvin"]


def test_parse_kelvin() -> None:
    assert parse_kelvin("暖金 ~3400K") == 3400.0
    assert parse_kelvin("6500 k daylight") == 6500.0
    assert parse_kelvin("warm") is None
    assert parse_kelvin("99999K") is None
    assert parse_kelvin(None) is None


def test_rig_config_rejects_unknown_foliage_mode() -> None:
    assert rig_config({})["foliage_shadows"] == "geometry"
    assert rig_config({"rig": {"foliage_shadows": "gobo"}})["foliage_shadows"] == "gobo"
    with pytest.raises(ValueError):
        rig_config({"rig": {"foliage_shadows": "ellipses"}})


# ----------------------------------------------------------------------- geometry helpers


def test_tree_shadow_origin_puts_canopy_on_sun_ray() -> None:
    sv = sun_vector(30.0, 90.0)
    origin = tree_shadow_origin((1.0, 2.0, 0.5), sv, 10.0, 4.0)
    canopy = (origin[0], origin[1], origin[2] + 4.0)
    expect = tuple(t + s * 10.0 for t, s in zip((1.0, 2.0, 0.5), sv, strict=True))
    assert canopy == pytest.approx(expect)


def test_tree_asset_for_prefers_explicit_then_first_tree() -> None:
    manifest = {"assets": [{"id": "ext_wall"}, {"id": "tree_oak"}, {"id": "tree_pine"}]}
    assert tree_asset_for({"tree_asset": "tree_pine"}, manifest) == "tree_pine"
    assert tree_asset_for({}, manifest) == "tree_oak"
    assert tree_asset_for({}, {"assets": []}) is None


def test_sun_search_grid_starts_with_plan_and_stays_in_window() -> None:
    grid = sun_search_grid(314.3, 16.5, 45.0)
    assert grid[0] == (314.3, 16.5)
    assert len(grid) == len(set(grid))
    for rot, elev in grid:
        d = abs((rot - 314.3 + 180.0) % 360.0 - 180.0)
        assert d <= 45.0 + 1e-6 and 16.5 <= elev <= 28.5


def test_pick_sun_candidate_prefers_closest_that_lights_the_frame() -> None:
    samples = [
        {"rotation_deg": 314.0, "elevation_deg": 16.5, "lit_share": 0.0},
        {"rotation_deg": 290.0, "elevation_deg": 25.0, "lit_share": 0.15},
        {"rotation_deg": 228.0, "elevation_deg": 35.0, "lit_share": 0.45},
    ]
    assert pick_sun_candidate(samples, 314.0, 16.5, 0.12)["rotation_deg"] == 290.0
    # Nobody reaches the minimum: brightest wins.
    assert pick_sun_candidate(samples, 314.0, 16.5, 0.9)["rotation_deg"] == 228.0
    with pytest.raises(ValueError):
        pick_sun_candidate([], 0.0, 10.0, 0.1)


# ----------------------------------------------------------------------- clay skylight


def test_uniform_sky_irradiance_is_pi_l() -> None:
    cfg = {
        "zenith_rgb": [0.5, 0.5, 0.5],
        "horizon_rgb": [0.5, 0.5, 0.5],
        "ground_rgb": [0.0, 0.0, 0.0],
        "strength": 1.0,
        "glow": 0.0,
    }
    e = skylight_irradiance((0.0, 0.0, 1.0), cfg)
    assert e == pytest.approx(math.pi * 0.5, rel=0.01)


def test_clay_sky_is_directional_not_a_uniform_dome() -> None:
    sv = sun_vector(16.5, 228.0)
    toward = clay_sky_luminance(sv, sv)
    away = clay_sky_luminance((-sv[0], -sv[1], sv[2]), sv)
    zenith = clay_sky_luminance((0.0, 0.0, 1.0), sv)
    ground = clay_sky_luminance((0.0, 0.0, -1.0), sv)
    assert toward > 2.0 * away
    assert ground < 0.5 * min(away, zenith)
    # A wall facing the sun gets more sky than one facing away.
    n_sun = (sv[0], sv[1], 0.0)
    n_away = (-sv[0], -sv[1], 0.0)
    assert skylight_irradiance(sv, normal=n_sun) > 1.3 * skylight_irradiance(sv, normal=n_away)


def test_clay_sun_is_calibrated_against_sky() -> None:
    sv = sun_vector(16.5, 228.0)
    e_sky = skylight_irradiance(sv)
    assert clay_sun_energy_for_sky(sv) == pytest.approx(7.0 * e_sky)
    assert clay_sun_energy_for_sky(sv, {"strength": 0.7}) == pytest.approx(
        2.0 * clay_sun_energy_for_sky(sv), rel=1e-6
    )


def test_cloud_threshold_and_kelvin_helpers() -> None:
    assert cloud_threshold(0.5) == pytest.approx(0.5)
    assert cloud_threshold(0.0) > cloud_threshold(0.5) > cloud_threshold(1.0)
    warm, cool = kelvin_color(3000.0), kelvin_color(9000.0)
    assert warm[0] > warm[2] and cool[2] > cool[0]
    assert max(lamp_color(3000.0)) == pytest.approx(1.0)
    neutral = kelvin_tint(6500.0, 6500.0)
    assert neutral == pytest.approx((1.0, 1.0, 1.0), abs=1e-6)
    t = kelvin_tint(4000.0, 6500.0)
    assert t[0] > 1.0 > t[2]
    assert 0.2126 * t[0] + 0.7152 * t[1] + 0.0722 * t[2] == pytest.approx(1.0)


# ----------------------------------------------------------------------- tone solver

REF = {
    "p05": 0.02,
    "p50": 0.12,
    "p95": 0.6,
    "shadow_stops": math.log2(0.12 / 0.02),
    "highlight_stops": math.log2(0.6 / 0.12),
    "range_stops": math.log2(0.6 / 0.02),
    "lit_share": 0.25,
    "saturation": 0.4,
    "warmth": 0.15,
    "local_contrast": 0.5,
}
START = {
    "ev": 0.0,
    "sky_strength": 1.0,
    "sun_strength": 4.0,
    "sun_elevation_deg": 16.5,
    "sun_kelvin": 4800.0,
    "sky_kelvin": 6500.0,
    "look_index": float(look_index("AgX - Base Contrast")),
}


def _render(**over: float) -> dict:
    r = dict(REF)
    r.update(over)
    r["shadow_stops"] = math.log2(r["p50"] / r["p05"])
    r["highlight_stops"] = math.log2(r["p95"] / r["p50"])
    return r


def test_matching_render_converges_without_moves() -> None:
    step = solve_step(REF, dict(REF), START, param_bounds(START, solver_config(None)))
    assert step["converged"] and step["actions"] == []
    assert tone_error(REF, REF) == pytest.approx(0.0)


@pytest.mark.parametrize(
    ("render", "knob", "sign"),
    [
        (_render(p50=0.03, p05=0.005, p95=0.15), "ev", +1),  # 2 stops dark
        (_render(p05=0.004), "sky_strength", +1),  # crushed shadows -> more sky
        (_render(p05=0.07), "sky_strength", -1),  # lifted (flat) -> less sky
        (_render(lit_share=0.05), "sun_strength", +1),  # too few sun patches
        (_render(lit_share=0.5), "sun_strength", -1),
        (_render(warmth=0.0), "sun_kelvin", -1),  # too cool -> warmer
        (_render(warmth=0.35), "sun_kelvin", +1),
        (_render(local_contrast=0.25), "look_index", +1),  # flat -> more contrast
        (_render(local_contrast=0.9), "look_index", -1),
    ],
)
def test_each_gap_moves_its_knob(render: dict, knob: str, sign: int) -> None:
    step = solve_step(REF, render, START, param_bounds(START, solver_config(None)))
    moved = {a[0] for a in step["actions"]}
    assert knob in moved
    assert (step["params"][knob] - START[knob]) * sign > 0


def test_sun_climbs_only_when_strength_is_capped() -> None:
    cfg = solver_config(None)
    bounds = param_bounds(START, cfg)
    capped = {**START, "sun_strength": bounds["sun_strength"][1]}
    step = solve_step(REF, _render(lit_share=0.02), capped, bounds, cfg)
    assert step["params"]["sun_elevation_deg"] > START["sun_elevation_deg"]
    free = solve_step(REF, _render(lit_share=0.02), START, bounds, cfg)
    assert free["params"]["sun_elevation_deg"] == START["sun_elevation_deg"]


def test_steps_are_damped_and_bounded() -> None:
    cfg = solver_config(None)
    bounds = param_bounds(START, cfg)
    step = solve_step(REF, _render(p50=0.001, p05=0.0002, p95=0.004), START, bounds, cfg)
    assert step["params"]["ev"] - START["ev"] <= cfg["max_ev_step"] + 1e-9
    lo, hi = bounds["look_index"]
    p = dict(START, look_index=hi)
    step = solve_step(REF, _render(local_contrast=0.1), p, bounds, cfg)
    assert step["params"]["look_index"] == hi
    assert lo == 0.0 and hi == len(AGX_LOOKS) - 1


def test_simulated_rig_converges() -> None:
    """Toy renderer: stats respond to knobs like a lit scene; the solver must close the gaps."""

    def render(p: dict) -> dict:
        gain = 2.0 ** p["ev"]
        sun, sky = p["sun_strength"], p["sky_strength"]
        p05 = 0.01 * sky * gain
        p50 = (0.03 * sky + 0.004 * sun) * gain
        p95 = (0.02 * sky + 0.05 * sun) * gain
        return _render(
            p05=p05,
            p50=p50,
            p95=p95,
            lit_share=min(0.6, 0.02 * sun / sky),
            warmth=0.15 + (4000.0 - p["sun_kelvin"]) / 7000.0,
            local_contrast=0.3 + 0.07 * p["look_index"],
        )

    cfg = solver_config({"iterations": 12})
    params = dict(START)
    bounds = param_bounds(params, cfg)
    first = tone_error(REF, render(params))
    for _ in range(12):
        step = solve_step(REF, render(params), params, bounds, cfg)
        if step["converged"]:
            break
        params = step["params"]
    assert tone_error(REF, render(params)) < 0.25 * first


def test_look_index_accepts_bare_5x_names() -> None:
    assert look_index("High Contrast") == AGX_LOOKS.index("AgX - High Contrast")
    assert look_index("Punchy") == AGX_LOOKS.index("AgX - Base Contrast")
    assert look_index(None) == AGX_LOOKS.index("AgX - Base Contrast")


# ----------------------------------------------------------------------- schema


def test_schema_accepts_d5_fields_and_requires_fill_reasons(tmp_path: Path) -> None:
    data = json.loads((VINTAGE / "scene_manifest.json").read_text(encoding="utf-8"))
    cam = data["cameras"][0]
    lt = cam["shot_spec"]["lighting_targets"]
    lt.update(
        {
            "sun_elevation_deg": 22.0,
            "sun_size_deg": 2.0,
            "cloud_coverage": 0.4,
            "fill_lights": [{"name": "Golden_Classroom_Bounce", "reason": "warm wall bounce"}],
            "practicals": {"mode": "on", "reason": "ceiling lamps lit in the ref"},
            "aerial_perspective": {"strength": 0.2, "reason": "far hills fade into haze"},
        }
    )
    data["lighting"]["rig"]["foliage_shadows"] = "gobo"
    data["lighting"]["rig"]["tone_solver"] = {"iterations": 5}
    out = tmp_path / "scene_manifest.json"
    out.write_text(json.dumps(data), encoding="utf-8")
    assert validate_manifest(out) == []

    lt["fill_lights"] = [{"name": "Golden_Classroom_Bounce"}]
    out.write_text(json.dumps(data), encoding="utf-8")
    assert validate_manifest(out)
    lt["fill_lights"] = []
    lt["practicals"] = {"mode": "on"}
    out.write_text(json.dumps(data), encoding="utf-8")
    assert validate_manifest(out)


def test_zero_kelvin_gain_keeps_colour_temperature() -> None:
    """Clay backend: grey clay cannot match colour, so warmth gaps must not move kelvin."""
    cfg = solver_config({"gains": {"kelvin_per_warmth": 0.0}})
    step = solve_step(REF, _render(warmth=-0.2), START, param_bounds(START, cfg), cfg)
    assert step["params"]["sun_kelvin"] == START["sun_kelvin"]
    assert "sun_kelvin" not in {a[0] for a in step["actions"]}


def test_clay_haze_is_a_bounded_volume_not_a_world_volume() -> None:
    """EEVEE Next treats a world volume as infinite (sun + sky fully absorbed = black frame)."""
    off = clay_haze_params(0.0)
    assert off["density"] == 0.0
    p = clay_haze_params(0.3)
    assert p["density"] == pytest.approx(CLAY_HAZE_DENSITY_PER_STRENGTH * 0.3)
    assert p["radius_m"] > 100.0
    # froxels must reach the far corner of the cube or the haze stops short
    assert p["volumetric_end_m"] >= p["radius_m"] * math.sqrt(3.0) - 1e-6
    assert clay_haze_params(5.0)["strength"] == 1.0
    assert clay_haze_params(-1.0)["density"] == 0.0
    import inspect

    from blender_lib import lighting_rig

    src = inspect.getsource(lighting_rig._set_clay_haze)
    assert 'inputs["Volume"]' not in src.replace("out.inputs", "")


def test_clay_preview_turns_volumetric_shadows_off() -> None:
    """Blender 4.5 EEVEE drew object volumes as absent with volumetric shadows on."""

    class _Eevee:
        use_volumetric_shadows = True

    class _Scene:
        eevee = _Eevee()

    applied = configure_eevee_preview(_Scene())
    assert applied["use_volumetric_shadows"] is False
    assert _Scene.eevee.use_volumetric_shadows is False


# --- R25 fix: the lookdev final uses the same sun search as the clay probe ----------------------


def test_sun_reach_summary_uses_chosen_sun_and_flags_blocked() -> None:
    from blender_lib.lighting_rig import SUN_BLOCKED_SHARE, sun_reach_summary

    reach = {
        "planned": {"rotation_deg": 198.7, "elevation_deg": 16.5, "lit_share": 0.0035},
        "chosen": {"rotation_deg": 213.7, "elevation_deg": 28.5, "lit_share": 0.1502},
    }
    got = sun_reach_summary(reach, 198.7)
    assert (got["sun_rotation_deg"], got["sun_elevation_deg"]) == (213.7, 28.5)
    assert got["lit_share"] == 0.1502 and got["blocked"] is False
    blocked = {"chosen": {"rotation_deg": 228.0, "elevation_deg": 16.5, "lit_share": 0.0}}
    assert sun_reach_summary(blocked, 228.0)["blocked"] is True
    assert pytest.approx(0.02) == SUN_BLOCKED_SHARE
    none = sun_reach_summary(None, 314.3)
    assert none["sun_rotation_deg"] == 314.3 and none["blocked"] is False


def test_apply_shot_sun_searched_returns_the_searched_sun(monkeypatch) -> None:
    from blender_lib import lighting_rig

    calls: list[str] = []

    def fake_apply(scene, rig_info, camera_cfg):
        calls.append("apply")
        return {"sun_rotation_deg": 314.3, "sun_elevation_deg": 16.5}

    def fake_search(scene, camera_obj, rig_info, camera_cfg):
        calls.append("search")
        return {"chosen": {"rotation_deg": 314.3, "elevation_deg": 28.5, "lit_share": 0.1719}}

    monkeypatch.setattr(lighting_rig, "apply_shot_lighting", fake_apply)
    monkeypatch.setattr(lighting_rig, "search_shot_sun", fake_search)
    got = lighting_rig.apply_shot_sun_searched(None, None, {}, {"id": "Cam_04"})
    assert calls == ["apply", "search"]
    assert got["sun_elevation_deg"] == 28.5 and got["lit_share"] == 0.1719


def test_probe_and_lookdev_both_run_the_sun_search() -> None:
    """R25: the final rendered Cam_04/Cam_05 with the planned (blocked) sun the probe had moved."""
    repo = Path(__file__).resolve().parents[1]
    runtime = (repo / "blender_lib" / "lookdev_runtime.py").read_text(encoding="utf-8")
    probe = (repo / "tools" / "blender_shot_probe.py").read_text(encoding="utf-8")
    assert "apply_shot_sun_searched(" in runtime
    assert "apply_shot_sun(" not in runtime
    assert "search_shot_sun(" in probe
