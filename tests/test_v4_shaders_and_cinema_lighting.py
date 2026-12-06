"""Offline unit tests for PR-C: HeightLerp, Interior Parallax, Cinema Grip & VFX Calibration."""

from __future__ import annotations

import pytest

from blender_lib import lighting_env, stylized_shader


def test_height_lerp_and_interior_parallax_math() -> None:
    # Low height + high overlay pops to 1.0; high stone peak pokes cleanly to 0.0
    assert stylized_shader.compute_height_lerp_weight(0.1, 0.8, 0.5, contrast=0.1) == pytest.approx(
        1.0
    )
    assert stylized_shader.compute_height_lerp_weight(
        0.95, 0.1, 0.3, contrast=0.1
    ) == pytest.approx(0.0)

    # Straight-on view gives zero parallax shift; oblique ray shifts within [0, 1]
    u0, v0 = stylized_shader.compute_interior_parallax_uv(
        (0.5, 0.5), (0.0, 0.0, 1.0), room_depth=1.4
    )
    assert (u0, v0) == pytest.approx((0.5, 0.5))

    u1, v1 = stylized_shader.compute_interior_parallax_uv(
        (0.5, 0.5), (0.5, -0.3, 0.8), room_depth=1.4
    )
    assert u1 > 0.5 and v1 < 0.5
    assert 0.0 <= u1 <= 1.0 and 0.0 <= v1 <= 1.0


def test_macbeth_colorchecker_and_diagnostic_aovs() -> None:
    assert len(lighting_env.MACBETH_COLORCHECKER_SRGB) == 24
    for r, g, b in lighting_env.MACBETH_COLORCHECKER_SRGB:
        assert 0 <= r <= 255 and 0 <= g <= 255 and 0 <= b <= 255

    assert "use_pass_diffuse_color" in lighting_env.DIAGNOSTIC_AOV_PASSES
    assert "use_pass_cryptomatte_object" in lighting_env.DIAGNOSTIC_AOV_PASSES


def test_negative_fill_placement_symmetry() -> None:
    left = lighting_env.compute_negative_fill_placement(
        (0.0, -6.0, 1.8), (0.0, 0.0, 1.5), side="left", distance_m=3.5
    )
    right = lighting_env.compute_negative_fill_placement(
        (0.0, -6.0, 1.8), (0.0, 0.0, 1.5), side="right", distance_m=3.5
    )
    assert left["location_m"][0] < -3.0
    assert right["location_m"][0] > 3.0
    assert left["location_m"][1] == pytest.approx(right["location_m"][1])
    assert len(left["rotation_euler"]) == 3


def test_pr_c_exports_present() -> None:
    for fn in (
        "build_height_lerp_puddle_material",
        "build_interior_mapping_window_material",
        "add_detail_normal_and_object_variation",
    ):
        assert hasattr(stylized_shader, fn)

    for fn in (
        "configure_diagnostic_aovs",
        "add_negative_fill_flag",
        "add_alpha_gobo_card",
        "attach_ies_profile",
        "create_vfx_lookdev_calibration_rig",
    ):
        assert hasattr(lighting_env, fn)
