"""Offline unit tests for PR-B: projection, physics, decal, trim UV, GN craft, AI-3D & trees."""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from blender_lib import (
    decal_system,
    env_details,
    geonodes_craft,
    hero_projection,
    mesh_normalize,
    physics_bake,
    trim_uv,
)
from tools import mesh_3d_adapter


def test_hero_projection_dilation_mask_and_poses() -> None:
    # 32x32 sprite with dark/transparent margin around a 12x12 warm wood block
    rgba = np.zeros((32, 32, 4), dtype=np.uint8)
    rgba[10:22, 10:22] = (180, 120, 70, 255)
    src = Image.fromarray(rgba, mode="RGBA")

    dilated = hero_projection.dilate_foreground_rgba(src, erode_px=1, dilate_px=8)
    d_arr = np.asarray(dilated)
    # Alpha stays cleanly eroded inside [11..20] while RGB expands outward into alpha=0 border!
    assert int(d_arr[5, 5, 3]) == 0
    assert int(d_arr[7, 16, 3]) == 0
    assert int(d_arr[7, 16, 0]) > 100

    # Repaint mask marks already-painted pixels opaque (255) and unpainted pixels editable (0)
    mask = hero_projection.compute_unpainted_mask(src, alpha_threshold=12)
    m_alpha = np.asarray(mask)[..., 3]
    assert int(m_alpha[15, 15]) == 255
    assert int(m_alpha[2, 2]) == 0

    poses = hero_projection.compute_projection_view_poses(
        (-0.5, -0.5, 0.0), (0.5, 0.5, 1.4), num_azimuth=6, include_top=True
    )
    assert len(poses) == 7
    assert poses[-1]["id"] == "proj_view_top"
    assert poses[0]["cam_location"][1] < -1.0  # Starts facing -Y front


def test_physics_bake_presets_and_validation() -> None:
    assert {
        "curtain_linen",
        "awning_canvas",
        "fabric_bag",
        "laundry_cotton",
        "tablecloth",
    }.issubset(physics_bake.CLOTH_PRESETS)
    assert physics_bake.validate_physics_bake_params(36) == 36
    with pytest.raises(ValueError):
        physics_bake.validate_physics_bake_params(1)
    with pytest.raises(ValueError):
        physics_bake.validate_physics_bake_params(500)


def test_decal_transform_and_trim_uv_math() -> None:
    xf_front = decal_system.compute_decal_transform(
        (1.0, -2.0, 1.5), (0.0, -1.0, 0.0), offset_m=0.002
    )
    assert xf_front["location_m"] == pytest.approx((1.0, -2.002, 1.5))

    xf_top = decal_system.compute_decal_transform((0.0, 0.0, 3.0), (0.0, 0.0, 1.0), offset_m=0.005)
    assert xf_top["location_m"] == pytest.approx((0.0, 0.0, 3.005))

    v_min, v_max = trim_uv.compute_trim_uv_rect("plinth_stone", inset_v=0.006)
    assert v_min > 0.8 and v_max < 1.0
    u, v = trim_uv.map_world_to_trim_uv(2.5, 0.5, v_min, v_max, tile_u_m=1.0)
    assert u == pytest.approx(2.5)
    assert v == pytest.approx(0.5 * (v_min + v_max))


def test_geonodes_craft_vram_guard_and_roof_tile_grid() -> None:
    near = geonodes_craft.validate_vram_displacement_budget(
        4.0, dicing_rate=0.5, max_subdivisions=12
    )
    assert near["adaptive_allowed"] is True
    assert near["dicing_rate_px"] >= 1.5
    assert near["max_subdivisions"] <= 6

    far = geonodes_craft.validate_vram_displacement_budget(15.0)
    assert far["adaptive_allowed"] is False

    tiles = geonodes_craft.compute_roof_tile_grid(4.0, 6.0, 2.5, pitch_deg=26.0, seed=42)
    assert len(tiles) > 20
    # Left slope tiles retain +negative Y tilt (-26 deg), right tiles +26 deg, ridge near 0
    left_tiles = [t for t in tiles if not t["is_ridge"] and t["center"][0] < -0.5]
    right_tiles = [t for t in tiles if not t["is_ridge"] and t["center"][0] > 0.5]
    assert left_tiles and right_tiles
    assert all(t["rot_deg"][1] < -20.0 for t in left_tiles)
    assert all(t["rot_deg"][1] > 20.0 for t in right_tiles)


def test_mesh_3d_adapter_and_normalization_math(tmp_path: Path) -> None:
    paths = mesh_3d_adapter.resolve_ai_3d_asset_paths(tmp_path, "vintage_bicycle")
    assert (
        paths["blend_path"] == (tmp_path / "assets" / "vintage_bicycle" / "asset.blend").resolve()
    )

    src_dir = paths["source_dir"]
    src_dir.mkdir(parents=True)
    glb = src_dir / "bike_raw.glb"
    glb.write_bytes(b"glTF")
    assert mesh_3d_adapter.find_imported_mesh_file(paths["asset_dir"]) == glb

    spec = mesh_3d_adapter.build_mcp_generate_3d_spec(
        {
            "id": "vintage_bicycle",
            "name": "复古二八大杠单车",
            "dimensions_m": {"width_x": 1.8, "depth_y": 0.6, "height_z": 1.1},
        },
        multiview_paths=[tmp_path / "f.png", tmp_path / "r.png"],
    )
    assert spec["bbox_condition"] == [1.0, 0.333, 0.611]
    assert len(spec["views"]) == 2

    xf = mesh_normalize.compute_normalization_transform(
        (-2.0, -1.0, -5.0),
        (2.0, 1.0, -1.0),
        {"width_x": 2.0, "depth_y": 1.0, "height_z": 2.0},
        uniform_scale=True,
    )
    sx, sy, sz = xf["scale_xyz"]
    tx, ty, tz = xf["translate_xyz"]
    assert sx == pytest.approx(0.5) and sy == pytest.approx(0.5) and sz == pytest.approx(0.5)
    assert (-2.0 * sx + tx) + (2.0 * sx + tx) == pytest.approx(0.0)
    assert (-5.0 * sz + tz) == pytest.approx(0.0)


def test_env_details_catmull_rom_and_sky_holes() -> None:
    pts = [(0.0, 0.0, 0.0), (0.2, 0.1, 1.0), (0.6, -0.1, 2.0)]
    rads = [0.25, 0.18, 0.10]
    s_pts, s_rads = env_details.smooth_polyline_catmull_rom(pts, rads, subdivisions=2)
    assert len(s_pts) > len(pts)
    assert len(s_pts) == len(s_rads)
    assert all(r > 0.0 for r in s_rads)
    assert math.isfinite(s_pts[2][2])

    tips = [(float(i), 0.0, 3.0) for i in range(40)]
    pruned = env_details.compute_sky_hole_pruned_tips(tips, seed=42, sky_hole_ratio=0.28)
    assert 15 <= len(pruned) <= 36
