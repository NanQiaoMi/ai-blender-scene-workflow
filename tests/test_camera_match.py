from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pytest

from blender_lib._compat import compute_look_at_rotation_euler
from blender_lib.camera_match import (
    CameraParams,
    apply_to_config,
    camera_check,
    params_from_config,
    project,
    solve,
    solve_camera,
)
from tools.replicate import check_shot_specs, main

RES = (1536, 1024)
# A room-ish cloud of points: floor corners, window heads, a lectern top.
WORLD = np.array(
    [
        [-3.7, 4.2, 0.0],
        [3.7, 4.2, 0.0],
        [-3.7, 4.2, 3.3],
        [3.7, 4.2, 3.3],
        [-3.7, -2.0, 0.9],
        [-3.7, -2.0, 3.0],
        [0.8, 3.2, 1.05],
        [-1.5, 0.5, 0.75],
        [1.6, -0.5, 0.75],
    ]
)


def _euler_matrix(rx: float, ry: float, rz: float) -> np.ndarray:
    cx, sx = math.cos(rx), math.sin(rx)
    cy, sy = math.cos(ry), math.sin(ry)
    cz, sz = math.cos(rz), math.sin(rz)
    rot_x = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]])
    rot_y = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
    rot_z = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]])
    return rot_z @ rot_y @ rot_x


def _points(params: CameraParams) -> list[dict]:
    px, _ = project(WORLD, params, RES)
    return [
        {"label": f"p{i}", "world": w.tolist(), "image": [u / RES[0], v / RES[1]]}
        for i, (w, (u, v)) in enumerate(zip(WORLD, px, strict=True))
    ]


def test_projection_matches_blender_look_at_convention() -> None:
    loc, tgt = (2.05, -3.45, 1.42), (-0.55, 3.85, 0.9)
    params = params_from_config({"location_m": loc, "target_m": tgt, "lens_mm": 32.0})
    rot = _euler_matrix(*compute_look_at_rotation_euler(loc, tgt))
    # The target projects to the frame centre, and camera axes agree with the assembler's
    # rotation (local -Z forward, local +Y up, local +X right).
    px, z = project(np.array([tgt]), params, RES)
    assert px[0] == pytest.approx([RES[0] / 2, RES[1] / 2], abs=1e-6)
    assert z[0] > 0
    up_pt = np.asarray(tgt) + rot[:, 1] * 0.5
    right_pt = np.asarray(tgt) + rot[:, 0] * 0.5
    up_px, _ = project(np.array([up_pt]), params, RES)
    right_px, _ = project(np.array([right_pt]), params, RES)
    assert up_px[0][1] < RES[1] / 2  # image y grows downward
    assert up_px[0][0] == pytest.approx(RES[0] / 2, abs=1e-6)
    assert right_px[0][0] > RES[0] / 2
    assert right_px[0][1] == pytest.approx(RES[1] / 2, abs=1e-6)


def test_horizontal_fov_follows_36mm_sensor_on_long_side() -> None:
    params = CameraParams(np.zeros(3), 0.0, 0.0, 18.0)  # 18 mm on 36 mm sensor: 90 deg hfov
    px, _ = project(np.array([[1.0, -1.0, 0.0]]), params, RES)  # 45 deg to the right
    assert px[0][0] == pytest.approx(RES[0], abs=1e-6)


def test_solver_recovers_true_camera_from_a_wrong_start() -> None:
    truth = CameraParams(np.array([2.4, -4.1, 1.15]), math.radians(102), math.radians(-4), 28.0)
    start = CameraParams(np.array([2.05, -3.45, 1.42]), math.radians(110), 0.0, 32.0)
    res = solve(_points(truth), RES, start)
    assert res.rms_px < 0.05
    assert res.params.location == pytest.approx(truth.location, abs=1e-3)
    assert res.params.lens_mm == pytest.approx(28.0, abs=1e-2)
    assert math.degrees(res.params.yaw) == pytest.approx(102, abs=1e-3)
    assert not res.behind_camera


def test_noisy_annotations_stay_close_and_report_rms() -> None:
    truth = CameraParams(np.array([2.4, -4.1, 1.15]), math.radians(102), math.radians(-4), 28.0)
    pts = _points(truth)
    rng = np.random.default_rng(3)
    for p in pts:  # ~3 px of hand-annotation noise
        p["image"] = [c + rng.normal(0, 3 / RES[0]) for c in p["image"]]
    start = {"location_m": [2, -3, 1.4], "target_m": [-0.5, 4, 1.4], "lens_mm": 32}
    res = solve(pts, RES, params_from_config(start))
    assert 1.0 < res.rms_px < 6.0
    assert np.linalg.norm(res.params.location - truth.location) < 0.25


def test_fixed_lens_and_too_few_points() -> None:
    truth = CameraParams(np.array([2.4, -4.1, 1.15]), math.radians(102), math.radians(-4), 28.0)
    res = solve(_points(truth), RES, truth, fit_lens=False)
    assert res.lens_fixed and res.params.lens_mm == 28.0
    with pytest.raises(ValueError):
        solve(_points(truth)[:3], RES, truth)


def test_fixed_height_holds_the_camera_z_and_fits_the_rest() -> None:
    truth = CameraParams(np.array([2.4, -4.1, 1.15]), math.radians(102), math.radians(-4), 28.0)
    start = CameraParams(np.array([2.05, -3.45, 1.9]), math.radians(110), 0.0, 28.0)
    # the true height: everything else is recovered
    res = solve(_points(truth), RES, start, fit_lens=False, fix_height=1.15)
    assert res.params.location[2] == 1.15
    assert res.rms_px < 0.05
    assert res.params.location == pytest.approx(truth.location, abs=1e-3)
    # a wrong height stays put and shows up as reprojection error instead
    off = solve(_points(truth), RES, start, fit_lens=False, fix_height=1.9)
    assert off.params.location[2] == 1.9
    assert off.rms_px > 1.0
    cfg = {
        "location_m": [2.05, -3.45, 1.9],
        "target_m": [-0.5, 4.0, 1.4],
        "lens_mm": 28.0,
        "resolution": list(RES),
        "shot_spec": {
            "camera_match": {"fix_lens": True, "fix_height_m": 1.15, "points": _points(truth)}
        },
    }
    assert solve_camera(cfg).params.location[2] == 1.15


def test_apply_to_config_keeps_aim_distance() -> None:
    cfg = {"location_m": [0, -3, 1], "target_m": [0, 3, 1], "lens_mm": 35.0}
    truth = CameraParams(np.array([1.0, -4.0, 1.5]), math.radians(90), 0.0, 30.0)
    out = apply_to_config(cfg, solve(_points(truth), RES, params_from_config(cfg)))
    loc, tgt = np.array(out["location_m"]), np.array(out["target_m"])
    assert np.linalg.norm(tgt - loc) == pytest.approx(6.0, abs=0.01)
    assert out["lens_mm"] == pytest.approx(30.0, abs=0.05)


def _manifest(points: list[dict]) -> dict:
    return {
        "cameras": [
            {
                "id": "Cam_T",
                "resolution": list(RES),
                "lens_mm": 32.0,
                "location_m": [2.05, -3.45, 1.42],
                "target_m": [-0.55, 3.85, 1.42],
                "reference_image": "ref.png",
                "shot_spec": {
                    "elements": [{"id": "a", "priority": "P0", "kind": "feature"}],
                    "camera_match": {"points": points},
                },
            }
        ]
    }


def test_spec_check_flags_camera_match_point_count(tmp_path: Path) -> None:
    (tmp_path / "ref.png").write_bytes(b"")
    truth = CameraParams(np.array([2.4, -4.1, 1.15]), math.radians(102), math.radians(-4), 28.0)
    codes = {f["code"] for f in check_shot_specs(_manifest(_points(truth)[:2]), tmp_path)}
    assert "CAMERA_MATCH_POINTS" in codes
    codes = {f["code"] for f in check_shot_specs(_manifest(_points(truth)), tmp_path)}
    assert "CAMERA_MATCH_POINTS" not in codes and "NO_CAMERA_MATCH" not in codes


def test_cli_write_round_trips_manifest(tmp_path: Path) -> None:
    truth = CameraParams(np.array([2.4, -4.1, 1.15]), math.radians(102), math.radians(-4), 28.0)
    mpath = tmp_path / "scene_manifest.json"
    mpath.write_text(json.dumps(_manifest(_points(truth)), indent=2) + "\n", encoding="utf-8")
    assert main(["match-camera", str(mpath), "--camera", "Cam_T"]) == 0
    assert json.loads(mpath.read_text())["cameras"][0]["lens_mm"] == 32.0  # dry run
    assert main(["match-camera", str(mpath), "--camera", "Cam_T", "--write"]) == 0
    cam = json.loads(mpath.read_text())["cameras"][0]
    assert cam["lens_mm"] == pytest.approx(28.0, abs=0.05)
    assert solve_camera(cam).rms_px < 0.5


def test_named_unknowns_are_solved_with_the_camera() -> None:
    truth = CameraParams(np.array([2.4, -4.1, 1.15]), math.radians(102), math.radians(-4), 28.0)
    pts = _points(truth)
    # Pretend we only know p2/p3 sit on the y=4.2 wall at a height, not where along it.
    pts[2]["world"] = ["x_a", 4.2, 3.3]
    pts[3]["world"] = ["x_b", 4.2, 3.3]
    pts[1]["world"] = ["x_b", 4.2, 0.0]  # shares x_b with p3 (same vertical edge)
    start = CameraParams(np.array([2.0, -3.4, 1.4]), math.radians(110), 0.0, 32.0)
    res = solve(pts, RES, start)
    assert res.rms_px < 0.05
    assert res.unknowns == pytest.approx({"x_a": -3.7, "x_b": 3.7}, abs=1e-3)
    assert res.params.location == pytest.approx(truth.location, abs=1e-3)


def test_backproject_to_plane_inverts_projection() -> None:
    from blender_lib.camera_match import backproject_to_plane

    cam = CameraParams(np.array([2.4, -4.1, 1.15]), math.radians(102), math.radians(-4), 28.0)
    pt = np.array([0.6, 4.55, 2.1])
    px, _ = project(np.array([pt]), cam, RES)
    hit = backproject_to_plane(cam, RES, px[0] / np.array(RES), axis=1, value=4.55)
    assert hit == pytest.approx(pt, abs=1e-6)
    assert backproject_to_plane(cam, RES, (0.5, 0.5), axis=1, value=-10.0) is None


def test_camera_check_measures_the_configured_camera_against_the_points() -> None:
    truth = CameraParams(np.array([2.4, -4.1, 1.15]), math.radians(102), math.radians(-4), 28.0)
    pts = _points(truth)
    pts[0]["world"] = [pts[0]["world"][0], pts[0]["world"][1], "z_floor"]  # a named unknown
    tgt = truth.target(5.0)
    cfg = {
        "location_m": truth.location.tolist(),
        "target_m": tgt.tolist(),
        "lens_mm": 28.0,
        "resolution": list(RES),
        "shot_spec": {"camera_match": {"fix_lens": True, "points": pts}},
    }
    good = camera_check(cfg)
    assert good is not None and good["points"] == len(pts)
    assert good["current_rms_px"] < 1.0 and good["fit_rms_px"] < 0.05
    moved = dict(cfg, location_m=[2.0, -3.4, 1.9])
    off = camera_check(moved)
    assert off["current_rms_px"] > 12.0 and off["fit_rms_px"] < 0.05
    assert camera_check(dict(cfg, shot_spec={})) is None


def test_fixed_y_with_fixed_height_pins_the_camera_to_a_spot() -> None:
    truth = CameraParams(np.array([2.4, -4.1, 1.15]), math.radians(102), math.radians(-4), 28.0)
    start = CameraParams(np.array([2.05, -3.45, 1.9]), math.radians(110), 0.0, 28.0)
    res = solve(_points(truth), RES, start, fit_lens=False, fix_height=1.15, fix_y=-4.1)
    assert res.params.location[1] == -4.1 and res.params.location[2] == 1.15
    assert res.rms_px < 0.05
    off = solve(_points(truth), RES, start, fit_lens=False, fix_height=1.15, fix_y=-3.0)
    assert off.params.location[1] == -3.0 and off.rms_px > 1.0
    cfg = {
        "location_m": [2.05, -3.45, 1.9],
        "target_m": [-0.5, 4.0, 1.4],
        "lens_mm": 28.0,
        "resolution": list(RES),
        "shot_spec": {
            "camera_match": {
                "fix_lens": True,
                "fix_height_m": 1.15,
                "fix_y_m": -4.1,
                "points": _points(truth),
            }
        },
    }
    loc = solve_camera(cfg).params.location
    assert loc[1] == -4.1 and loc[2] == 1.15
