"""Offline unit tests for PR 2: Albedo Calibration, Geo/Botanical Math, Shaders & Optics."""

from __future__ import annotations

import json
import os
import time
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
from PIL import Image

from blender_lib import (
    env_details,
    geo_primitives,
    lighting_env,
    scene_assembler,
    stylized_shader,
)
from tools.texture_maps import calibrate_pbr_albedo, derive_texture_set
from tools.texture_maps import main as tex_main


def test_calibrate_pbr_albedo_and_cli(tmp_path: Path) -> None:
    # Extreme [0, 255] gradient -> must compress strictly into [30, 240]
    arr = np.zeros((32, 32, 3), dtype=np.uint8)
    arr[:10, :, :] = 0
    arr[10:22, :, :] = 128
    arr[22:, :, :] = 255
    img = Image.fromarray(arr, mode="RGB")

    cal, stats = calibrate_pbr_albedo(img, min_srgb=30, max_srgb=240, deshadow_strength=0.1)
    assert stats["pct_crushed_black"] > 20.0
    assert stats["pct_blown_white"] > 20.0
    assert stats["calibrated_min"] >= 30.0
    assert stats["calibrated_max"] <= 240.0

    cal_arr = np.asarray(cal)
    assert int(np.min(cal_arr)) >= 30
    assert int(np.max(cal_arr)) <= 240

    # Derive CLI + function integration
    albedo_path = tmp_path / "plaster_albedo.png"
    img.save(albedo_path)
    out_dir = tmp_path / "out"
    paths = derive_texture_set(albedo_path, out_dir, calibrate_albedo=True)
    assert paths.calibrated_albedo_path == out_dir / "plaster_albedo_calibrated.png"
    assert paths.calibrated_albedo_path.is_file()

    cli_dir = tmp_path / "cli_out"
    rc = tex_main(["derive", str(albedo_path), "--out-dir", str(cli_dir), "--calibrate-albedo"])
    assert rc == 0
    assert (cli_dir / "plaster_albedo_calibrated.png").is_file()


def test_geo_primitives_pure_math_and_roof_orientation() -> None:
    # Deterministic jitter within requested bounds
    j1 = geo_primitives.compute_micro_jitter_transform(
        42, 3, pos_m=0.004, rot_deg=1.5, scale_pct=0.02
    )
    j2 = geo_primitives.compute_micro_jitter_transform(
        42, 3, pos_m=0.004, rot_deg=1.5, scale_pct=0.02
    )
    assert j1 == j2
    assert all(abs(v) <= 0.004 for v in j1["loc_offset"])
    assert all(abs(v) <= 1.5 for v in j1["rot_offset_deg"])
    assert all(0.98 <= v <= 1.02 for v in j1["scale_mult"])

    # Catenary cable sags downward smoothly at midpoint
    pts = geo_primitives.compute_catenary_points(
        (0.0, 0.0, 4.0), (10.0, 0.0, 4.0), sag_m=0.5, segments=8
    )
    assert len(pts) == 9
    assert pts[0] == pytest.approx((0.0, 0.0, 4.0))
    assert pts[-1] == pytest.approx((10.0, 0.0, 4.0))
    assert pts[4] == pytest.approx((5.0, 0.0, 3.5))

    # Safe pitched roof normals always point upward (nz > 0) and laterally outward
    n_left = geo_primitives.compute_pitched_roof_slope_normal(-1, 28.0)
    n_right = geo_primitives.compute_pitched_roof_slope_normal(1, 28.0)
    assert n_left[2] > 0.8 and n_left[0] < 0.0
    assert n_right[2] > 0.8 and n_right[0] > 0.0
    with pytest.raises(ValueError):
        geo_primitives.validate_roof_pitch_orientation(0.0)
    with pytest.raises(ValueError):
        geo_primitives.validate_roof_pitch_orientation(85.0)


def test_env_details_leonardo_botanical_math() -> None:
    parent_r = 0.25
    child_radii = env_details.leonardo_child_radii(parent_r, [1.0, 2.0, 1.0])
    assert len(child_radii) == 3
    assert sum(r * r for r in child_radii) == pytest.approx(parent_r * parent_r, rel=1e-6)

    skel = env_details.generate_tree_skeleton(1988, trunk_height=4.5, trunk_radius=0.28, levels=3)
    assert len(skel) > 10
    assert skel[0]["level"] == 0
    assert skel[0]["radii"][0] > skel[0]["radii"][-1]
    assert any(br["level"] == 3 for br in skel)


def test_stylized_shader_presets_and_offline_exports() -> None:
    expected_presets = {
        "brick_masonry",
        "painted_wood",
        "bare_wood",
        "aged_plaster",
        "brushed_metal",
        "glazed_ceramic",
        "cotton_fabric",
        "concrete_aged",
        "wet_asphalt",
    }
    assert expected_presets.issubset(stylized_shader.PHYSICAL_MATERIAL_PRESETS.keys())
    for cfg in stylized_shader.PHYSICAL_MATERIAL_PRESETS.values():
        r_min, r_max = cfg["roughness_range"]
        assert 0.0 <= r_min < r_max <= 1.0

    for fn_name in (
        "add_directional_weathering_stack",
        "build_physical_pbr_material",
        "build_sheer_fabric_material",
        "build_decal_material",
        "build_terrain_slope_material",
    ):
        assert hasattr(stylized_shader, fn_name)


def test_lighting_env_kelvin_presets_and_exposure() -> None:
    warm = lighting_env.kelvin_to_rgb(2700.0)
    neutral = lighting_env.kelvin_to_rgb(6500.0)
    cool = lighting_env.kelvin_to_rgb(9500.0)
    assert warm[0] > warm[2]
    assert abs(neutral[0] - neutral[2]) < 0.25
    assert cool[2] > cool[0]

    assert set(lighting_env.LIGHTING_PRESETS) == {
        "golden_hour",
        "blue_hour_dusk",
        "backlit_cinema",
        "overcast_soft",
    }
    # Interior EV is physically higher (brighter gain) than sunlit exterior EV
    for preset_name in lighting_env.LIGHTING_PRESETS:
        ev_in = lighting_env.recommend_camera_exposure_ev(preset_name, is_interior=True)
        ev_out = lighting_env.recommend_camera_exposure_ev(preset_name, is_interior=False)
        assert ev_in > ev_out

    for fn_name in (
        "apply_lighting_preset",
        "add_window_light_portals",
        "apply_light_linking",
        "add_shadow_pocket_practicals",
        "add_radial_volume_fog",
    ):
        assert hasattr(lighting_env, fn_name)


def test_scene_assembler_stale_detection_and_unbound_slots(tmp_path: Path) -> None:
    scene_dir = tmp_path / "scene"
    manifest = {
        "schema_version": "2.0",
        "scene_id": "stale_test",
        "title": "Stale Check",
        "style": {
            "art_direction": "Stylized 3D",
            "palette": ["#223344", "#EEAA66"],
            "texture_strategy": "handpainted_ai_first",
        },
        "camera": {
            "resolution": [1280, 720],
            "lens_mm": 35.0,
            "location_m": [0.0, -5.0, 1.5],
            "target_m": [0.0, 0.0, 1.0],
        },
        "lighting": {
            "world_mood": "golden",
            "key_light": {
                "type": "SUN",
                "color_hex": "#FFD6A0",
                "energy": 3.0,
                "rotation_deg": [60.0, 0.0, 45.0],
            },
            "atmosphere": {"volume_fog_density": 0.0},
        },
        "assets": [
            {
                "id": "asset_missing_blend",
                "name": "Missing",
                "tier": "hero",
                "collection": "02_Hero",
                "source": "bpy_script",
                "dimensions_m": {"width_x": 1.0, "depth_y": 1.0, "height_z": 1.0},
                "transform": {
                    "location_m": [0.0, 0.0, 0.0],
                    "rotation_deg": [0.0, 0.0, 0.0],
                    "scale": [1.0, 1.0, 1.0],
                },
            },
            {
                "id": "asset_stale_blend",
                "name": "Stale",
                "tier": "mid",
                "collection": "02_Hero",
                "source": "bpy_script",
                "dimensions_m": {"width_x": 1.0, "depth_y": 1.0, "height_z": 1.0},
                "transform": {
                    "location_m": [2.0, 0.0, 0.0],
                    "rotation_deg": [0.0, 0.0, 0.0],
                    "scale": [1.0, 1.0, 1.0],
                },
            },
            {
                "id": "asset_fresh_blend",
                "name": "Fresh",
                "tier": "mid",
                "collection": "02_Hero",
                "source": "bpy_script",
                "dimensions_m": {"width_x": 1.0, "depth_y": 1.0, "height_z": 1.0},
                "transform": {
                    "location_m": [4.0, 0.0, 0.0],
                    "rotation_deg": [0.0, 0.0, 0.0],
                    "scale": [1.0, 1.0, 1.0],
                },
            },
        ],
    }
    manifest_path = scene_dir / "scene_manifest.json"
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

    # asset_stale_blend: build.py newer than asset.blend
    stale_dir = scene_dir / "assets" / "asset_stale_blend"
    stale_dir.mkdir(parents=True)
    stale_blend = stale_dir / "asset.blend"
    stale_py = stale_dir / "build.py"
    stale_blend.write_bytes(b"OLD")
    stale_py.write_text("def build(): pass\n", encoding="utf-8")
    now = time.time()
    os.utime(stale_blend, (now - 100.0, now - 100.0))
    os.utime(stale_py, (now, now))

    # asset_fresh_blend: asset.blend newer than build.py
    fresh_dir = scene_dir / "assets" / "asset_fresh_blend"
    fresh_dir.mkdir(parents=True)
    fresh_blend = fresh_dir / "asset.blend"
    fresh_py = fresh_dir / "build.py"
    fresh_py.write_text("def build(): pass\n", encoding="utf-8")
    fresh_blend.write_bytes(b"NEW")
    os.utime(fresh_py, (now - 100.0, now - 100.0))
    os.utime(fresh_blend, (now, now))

    stale = scene_assembler.find_stale_assets(manifest_path)
    stale_reasons = {item["id"]: item["reason"] for item in stale}
    assert stale_reasons == {
        "asset_missing_blend": "missing_blend",
        "asset_stale_blend": "build_py_newer",
    }

    # Unbound material slots detection
    mesh_a = SimpleNamespace(
        name="Wall",
        type="MESH",
        data=SimpleNamespace(materials=[None, SimpleNamespace(name="SLOT_BRICK_RED")]),
    )
    assert scene_assembler.find_unbound_material_slots([mesh_a]) == ["Wall[0]"]
    assert scene_assembler.find_unbound_material_slots([mesh_a], check_placeholders=True) == [
        "Wall[0]",
        "Wall[1](SLOT_BRICK_RED)",
    ]
