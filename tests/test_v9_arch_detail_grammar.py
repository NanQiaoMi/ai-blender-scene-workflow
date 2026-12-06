"""Pure-Python unit tests for v9 architectural detail grammar, atlas shaders, and QA gate."""

from __future__ import annotations

import inspect

from blender_lib import asset_qa, modular_arch_kit, stylized_shader


def test_v9_blueprint_details_slots_and_safe_balcony_sides() -> None:
    """v9 blueprints enforce 9 slots, front/wide-back balconies, hoods, lanterns, and tile ribs."""
    assert len(modular_arch_kit.DEFAULT_MODULAR_ARCH_SLOTS) == 9
    assert modular_arch_kit.DEFAULT_MODULAR_ARCH_SLOTS[8] == "SLOT_LANTERN_WASHI"

    for style in modular_arch_kit.BUILDING_STYLE_PRESETS:
        preset_slots = modular_arch_kit.BUILDING_STYLE_PRESETS[style]["slots"]
        assert len(preset_slots) == 9
        assert preset_slots[8] == "SLOT_LANTERN_WASHI"

    for s in range(1, 35):
        for style in modular_arch_kit.BUILDING_STYLE_PRESETS:
            bp = modular_arch_kit.generate_building_blueprint(seed=s, style=style, lod="LOD0")
            assert bp["roof"]["has_tile_ribs"] is (bp["roof"]["style"] != "flat_parapet")
            if bp["roof"]["style"] == "flat_parapet":
                assert bp["roof"]["has_antenna"] is True
            for side, f_spec in bp["facades"].items():
                if side in ("left", "right"):
                    assert f_spec["has_balcony"] is False, f"{style} seed={s} balcony on {side}"
                if side == "front":
                    assert f_spec["has_porch_lantern"] is True
                else:
                    assert f_spec["has_meter_box"] is True
                assert f_spec["has_window_hoods"] is True

    bp_lod1 = modular_arch_kit.generate_building_blueprint(seed=7, style="timber_inn", lod="LOD1")
    assert bp_lod1["roof"]["has_tile_ribs"] is False
    assert bp_lod1["facades"]["front"]["has_window_hoods"] is False


def test_v9_qa_guards_positive_and_negative() -> None:
    """Positive & negative checks for LOD0 poly/slot richness and explicit [0, 1] atlas UVs."""
    assert (
        asset_qa.check_lod0_architectural_richness(
            "V9_GoodHouse", poly_count=1650, material_slot_count=9
        )
        == []
    )
    bad_richness = asset_qa.check_lod0_architectural_richness(
        "LazyCubeHouse", poly_count=60, material_slot_count=3
    )
    assert len(bad_richness) == 1
    assert "UNDERDETAILED_LOD0_BUILDING" in bad_richness[0]

    assert (
        asset_qa.check_explicit_uv_range(
            "WindowAtlasOK", [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
        )
        == []
    )
    bad_uv = asset_qa.check_explicit_uv_range(
        "ClobberedWindow", [(0.0, 0.0), (4.5, 0.0), (4.5, 2.2), (0.0, 2.2)]
    )
    assert len(bad_uv) == 1
    assert "CLOBBERED_ATLAS_UV" in bad_uv[0]


def test_v9_shader_atlas_apis_present() -> None:
    """Verify multi-room atlas grid param and signbox atlas shader builder exist cleanly."""
    win_sig = inspect.signature(stylized_shader.build_multi_window_interior_material)
    assert "atlas_grid" in win_sig.parameters
    assert win_sig.parameters["atlas_grid"].default == (1, 1)

    assert hasattr(stylized_shader, "build_atlas_signbox_material")
    sb_sig = inspect.signature(stylized_shader.build_atlas_signbox_material)
    assert "atlas_grid" in sb_sig.parameters
    assert sb_sig.parameters["atlas_grid"].default == (2, 2)
