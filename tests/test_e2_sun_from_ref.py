"""E2: sun direction from the reference, dapple index, and the tone-solver kelvin guards."""

from __future__ import annotations

import math

import numpy as np
import pytest

from blender_lib.camera_match import params_from_config, project
from blender_lib.lighting_plan import sun_vector
from blender_lib.lighting_rig import shot_light_plan, tone_solver_overrides
from blender_lib.sun_from_ref import (
    _label,
    check_vector_roundtrip,
    estimate_sun,
    plane_points,
    search_window_deg,
    sun_angles,
)
from blender_lib.tone_stats import compare_lighting_stats, dapple_index, tone_stats
from tools.replicate import sun_from_ref_update

CAM = {
    "id": "Cam_T",
    "resolution": [480, 320],
    "lens_mm": 28.0,
    "location_m": [0.0, -12.0, 1.7],
    "target_m": [0.0, 0.0, 0.4],
}


def _angle(a, b) -> float:
    return math.degrees(math.acos(max(-1.0, min(1.0, float(np.dot(a, b))))))


def _norm_uv(world) -> list[float]:
    px, _ = project(np.asarray([world]), params_from_config(CAM), tuple(CAM["resolution"]))
    w, h = CAM["resolution"]
    return [float(px[0, 0]) / w, float(px[0, 1]) / h]


@pytest.mark.parametrize("rot,elev", [(250.0, 25.0), (40.0, 55.0), (315.0, 12.0)])
def test_sun_angles_round_trip(rot: float, elev: float) -> None:
    assert check_vector_roundtrip(rot, elev)
    r, e = sun_angles(sun_vector(elev, rot))
    assert abs(r - rot) < 1e-6 and abs(e - elev) < 1e-6


def test_shadow_pairs_recover_the_sun() -> None:
    sun = np.asarray(sun_vector(30.0, 250.0))
    cues = []
    for caster in ([-2.0, 2.0, 3.0], [1.5, 4.0, 2.2], [0.5, 0.0, 1.0]):
        c = np.asarray(caster)
        tip = c - sun * (c[2] / sun[2])  # shadow of the point on z = 0
        cues.append({"kind": "shadow", "caster": caster, "shadow": _norm_uv(tip)})
    res = estimate_sun(CAM, cues)
    assert res["source"] == "shadow"
    assert abs(res["rotation_deg"] - 250.0) < 1.0 and abs(res["elevation_deg"] - 30.0) < 1.0
    assert res["spread_deg"] == 5.0  # agreeing pairs: the floor


def _dappled_ground(rot: float, elev: float) -> np.ndarray:
    """Synthetic reference: sun spots on z = 0 elongated along the sun azimuth."""
    w, h = CAM["resolution"]
    yy, xx = np.mgrid[0:h, 0:w]
    uv = np.stack([(xx.ravel() + 0.5) / w, (yy.ravel() + 0.5) / h], axis=1)
    pts, ok = plane_points(CAM, uv, 2, 0.0)
    s = np.asarray(sun_vector(elev, rot))
    major = s[:2] / np.linalg.norm(s[:2])
    minor = np.array([-major[1], major[0]])
    a = 0.45  # semi-major (m); semi-minor = a * sin(elev)
    b = a * math.sin(math.radians(elev))
    lit = np.zeros(len(uv), dtype=bool)
    for cx in np.arange(-6.0, 6.01, 1.6):
        for cy in np.arange(-6.0, 6.01, 1.6):
            d = pts[:, :2] - np.array([cx, cy])
            lit |= ok & ((d @ major) ** 2 / a**2 + (d @ minor) ** 2 / b**2 <= 1.0)
    lum = np.where(lit, 0.8, 0.15).reshape(h, w)
    return np.repeat(lum[..., None], 3, axis=2).astype(np.float32)


def test_dapple_spots_give_azimuth_and_elevation() -> None:
    rgb = _dappled_ground(250.0, 30.0)
    cue = {"kind": "dapple", "box": [0.0, 0.45, 1.0, 1.0]}
    # azimuth is only known up to 180 deg: the planned sun picks the side
    res = estimate_sun(CAM, [cue], rgb, prior=sun_vector(20.0, 230.0))
    assert res["source"] == "dapple" and res["dapple"]["side_from"] == "planned sun"
    assert abs(res["rotation_deg"] - 250.0) < 6.0
    assert abs(res["elevation_deg"] - 30.0) < 6.0
    flipped = estimate_sun(CAM, [cue], rgb, prior=sun_vector(20.0, 50.0))
    assert abs(flipped["rotation_deg"] - 70.0) < 6.0


def test_shading_regions_constrain_the_sun() -> None:
    sun = np.asarray(sun_vector(35.0, 240.0))
    normals = {"ground": [0, 0, 1], "west": [-1, 0, 0], "south": [0, -1, 0]}
    w, h = 300, 100
    rgb = np.zeros((h, w, 3), dtype=np.float32)
    cues = []
    for i, (name, n) in enumerate(normals.items()):
        lin = 0.5 * (max(float(np.dot(sun, n)), 0.0) + 0.15)
        srgb = 1.055 * lin ** (1 / 2.4) - 0.055
        rgb[:, i * 100 : (i + 1) * 100] = srgb
        cues.append(
            {
                "kind": "shading",
                "label": name,
                "group": "stone",
                "box": [i / 3 + 0.02, 0.1, (i + 1) / 3 - 0.02, 0.9],
                "normal": n,
            }
        )
    res = estimate_sun(CAM, cues, rgb)
    assert res["source"] == "shading"
    assert _angle(np.asarray(res["vector"]), sun) < 4.0


def test_no_usable_cue_raises() -> None:
    with pytest.raises(ValueError, match="no usable sun cue"):
        estimate_sun(CAM, [{"kind": "shadow", "caster": [0, 0, 1], "shadow": [0.5, 0.05]}])


def test_label_finds_four_connected_components() -> None:
    m = np.zeros((6, 6), dtype=bool)
    m[0:2, 0:2] = True
    m[3:6, 4] = True
    m[5, 0] = True
    assert len(np.unique(_label(m))) - 1 == 3


def test_search_window_and_manifest_update() -> None:
    assert search_window_deg(3.0) == 15.0
    assert search_window_deg(40.0) == 45.0
    assert search_window_deg(14.7, 90.0) == pytest.approx(29.4)
    assert search_window_deg(30.0, 20.0) == 20.0  # never widens a narrower window
    cam = {"shot_spec": {"lighting_targets": {"sun_search_deg": 90.0, "key_color": "~3500K"}}}
    res = {"rotation_deg": 315.8, "elevation_deg": 27.3, "spread_deg": 14.7, "source": "dapple"}
    up = sun_from_ref_update({}, cam, res)
    assert up["sun_rotation_override_deg"] == 315.8
    lt = up["lighting_targets"]
    assert lt["sun_elevation_deg"] == 27.3 and lt["key_color"] == "~3500K"
    assert lt["sun_search_deg"] == pytest.approx(29.4)
    assert lt["sun_from_ref"]["source"] == "dapple"


# ------------------------------------------------------------------ dapple index


def _patches(dappled: bool) -> np.ndarray:
    rng = np.random.default_rng(3)
    y = np.full((200, 300), 0.05, dtype=np.float32)
    if dappled:
        for _ in range(140):
            r, c = rng.integers(0, 196), rng.integers(0, 296)
            y[r : r + 4, c : c + 6] = 0.6
    else:
        y[40:160, 60:240] = 0.6  # one big sun patch, same share of lit area
    return y


def test_dapple_index_separates_leafy_light_from_one_patch() -> None:
    assert dapple_index(_patches(True)) > 0.4
    assert dapple_index(_patches(False)) < 0.1
    assert dapple_index(np.full((50, 50), 0.2, dtype=np.float32)) == 0.0


def test_compare_flags_missing_dapple_only_when_the_reference_is_dappled() -> None:
    def rgb(y: np.ndarray) -> np.ndarray:
        s = np.where(y <= 0.0031308, 12.92 * y, 1.055 * y ** (1 / 2.4) - 0.055)
        return np.repeat(s[..., None], 3, axis=2)

    leafy, flat = tone_stats(rgb(_patches(True))), tone_stats(rgb(_patches(False)))
    assert leafy["dapple"] >= 0.3
    out = compare_lighting_stats(leafy, flat)
    assert any(i.startswith("DAPPLE_MISSING") for i in out["issues"])
    assert out["deltas"]["dapple_ratio"] < 0.65
    back = compare_lighting_stats(flat, leafy)  # reference not dappled: not judged
    assert not any(i.startswith("DAPPLE_MISSING") for i in back["issues"])
    assert back["deltas"]["dapple_ratio"] is None
    legacy = {k: v for k, v in leafy.items() if k != "dapple"}
    assert compare_lighting_stats(legacy, flat)["deltas"]["dapple_ratio"] is None


# ------------------------------------------------------------------ tone solver guards


def test_shot_plan_carries_the_written_key_kelvin() -> None:
    rig = {"sun": {"kelvin": 4800.0}, "sky": {}}
    sun = {"rotation_deg": 300.0, "elevation_deg": 20.0}
    cam = {"shot_spec": {"lighting_targets": {"key_color": "暖金 ~3500K"}}}
    assert shot_light_plan(cam, rig, sun)["key_kelvin"] == 3500.0
    assert shot_light_plan({}, rig, sun)["key_kelvin"] is None


def test_tone_solver_overrides() -> None:
    over, notes = tone_solver_overrides({"key_kelvin": 3500.0}, backend="cycles", sun_blocked=False)
    assert over == {"kelvin_range": [2500.0, 4500.0]} and notes
    over, notes = tone_solver_overrides({"key_kelvin": 2400.0}, backend="cycles", sun_blocked=True)
    assert over["gains"] == {"kelvin_per_warmth": 0.0}
    assert over["kelvin_range"] == [2000.0, 3400.0]
    assert any("SUN_BLOCKED" in n for n in notes)
    over, _ = tone_solver_overrides(None, backend="clay", sun_blocked=False)
    assert over == {"gains": {"kelvin_per_warmth": 0.0}}
