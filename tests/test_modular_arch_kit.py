"""Offline pure-Python unit tests for `blender_lib.modular_arch_kit`."""

from __future__ import annotations

import pytest

from blender_lib import modular_arch_kit as mak


def test_generate_building_blueprint_covers_all_four_facades_and_styles() -> None:
    for style in mak.BUILDING_STYLE_PRESETS:
        for lod in ("LOD0", "LOD1"):
            bp = mak.generate_building_blueprint(123, style=style, lod=lod, foundation_skirt_h=0.8)
            assert bp["style"] == style
            assert bp["lod"] == lod
            assert bp["foundation_skirt_h"] == pytest.approx(0.8)
            assert set(bp["facades"].keys()) == {"front", "back", "left", "right"}
            for side, f_spec in bp["facades"].items():
                assert f_spec["bays"] >= 1, f"{style}/{lod}/{side} must have opening bays"
                assert len(f_spec["floors"]) == bp["floors"]
                for fl_bays in f_spec["floors"]:
                    assert len(fl_bays) == f_spec["bays"]
            assert bp["roof"]["pitch_deg"] > 10.0
            assert len(bp["roof"]["clutter"]) >= 1

    # Determinism check
    bp_a = mak.generate_building_blueprint(99, style="corner_shopfront", lod="LOD0")
    bp_b = mak.generate_building_blueprint(99, style="corner_shopfront", lod="LOD0")
    assert bp_a == bp_b


def test_generate_building_blueprint_rejects_invalid_inputs() -> None:
    with pytest.raises(ValueError, match="Unknown building style"):
        mak.generate_building_blueprint(1, style="invalid_style")
    with pytest.raises(ValueError, match="Unknown LOD"):
        mak.generate_building_blueprint(1, lod="LOD99")


def test_plan_district_block_layout_assigns_lod_and_prevents_overlaps() -> None:
    clear_rect = (-6.0, 6.0, -5.5, 5.5)
    corridors = [
        (-90.0, 90.0, -10.5, -2.2),
        (-11.0, -2.6, -90.0, 90.0),
    ]
    plots = mak.plan_district_block_layout(
        inner_clear_rect=clear_rect,
        road_corridors=corridors,
        ring_radii=((15.0, 26.0, 12), (38.0, 62.0, 14)),
        lod0_max_dist_m=32.0,
        seed=42,
    )
    assert len(plots) >= 14
    assert any(p["lod"] == "LOD0" for p in plots)
    assert any(p["lod"] == "LOD1" for p in plots)

    for p in plots:
        if p["dist_m"] <= 32.0:
            assert p["lod"] == "LOD0"
        else:
            assert p["lod"] == "LOD1"
        # Center stays outside hero courtyard and street corridors
        cx, cy = p["cx"], p["cy"]
        assert not (clear_rect[0] <= cx <= clear_rect[1] and clear_rect[2] <= cy <= clear_rect[3])
        for x0, x1, y0, y1 in corridors:
            assert not (x0 <= cx <= x1 and y0 <= cy <= y1)
