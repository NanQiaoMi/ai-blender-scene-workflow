"""Positive and negative offline unit tests for v7 four-rule Anti-Box QA Gate."""

from __future__ import annotations

from pathlib import Path

from blender_lib import asset_qa

ROOT = Path(__file__).resolve().parent.parent


def test_anti_box_guard_blocks_cube_and_passes_articulated_building() -> None:
    # 6-face and 18-face lazy boxes must be rejected
    assert any(
        "LAZY_BOX_STRUCTURE" in e
        for e in asset_qa.check_anti_box_structure_complexity("BadCube", (6.0, 4.0, 7.0), 6)
    )
    assert any(
        "LAZY_BOX_STRUCTURE" in e
        for e in asset_qa.check_anti_box_structure_complexity("LowPolyBox", (6.0, 4.0, 7.0), 24)
    )

    # Small street prop (< 2m) is exempt from building structure threshold
    assert asset_qa.check_anti_box_structure_complexity("SmallCrate", (0.6, 0.4, 0.5), 6) == []

    # Real articulated modular building passes comfortably
    assert (
        asset_qa.check_anti_box_structure_complexity("ArticulatedHouse", (5.5, 4.2, 6.2), 680) == []
    )


def test_facade_relief_guard_catches_flat_side_walls_and_passes_4_sided_building() -> None:
    # Front (-Y) has depth relief, but +Y / +X / -X are bare flat boards
    only_front_coords = {
        "-Y": [-2.1, -2.14, -2.02, -2.25, -2.1],
        "+Y": [2.1, 2.1, 2.1, 2.1],
        "+X": [2.5, 2.5, 2.5, 2.5],
        "-X": [-2.5, -2.5, -2.5, -2.5],
    }
    errs = asset_qa.check_facade_geometric_relief("FrontOnlyFacade", only_front_coords)
    assert any("BARE_FLAT_FACADE" in e for e in errs)

    # 4-sided articulated facade passes
    four_sided_coords = {
        "-Y": [-2.1, -2.18, -2.04, -2.28],
        "+Y": [2.1, 2.17, 2.05, 2.22],
        "+X": [2.5, 2.56, 2.46, 2.61],
        "-X": [-2.5, -2.57, -2.45, -2.60],
    }
    assert asset_qa.check_facade_geometric_relief("FourSidedHouse", four_sided_coords) == []


def test_terrain_grounding_guard_catches_floating_slope_building_and_passes_skirted_base() -> None:
    corner_ground_zs = [1.85, 1.40, 0.60, 1.15]
    # Unskirted house perched at z=1.85 floats 1.25m over the low corner at 0.60
    errs = asset_qa.check_terrain_grounding_clearance("FloatingHillHouse", 1.85, corner_ground_zs)
    assert any("FLOATING_ON_TERRAIN" in e for e in errs)

    # House with foundation skirt reaching z=0.25 sits cleanly anchored into terrain
    assert (
        asset_qa.check_terrain_grounding_clearance("AnchoredHillHouse", 0.25, corner_ground_zs)
        == []
    )


def test_vram_instancing_budget_catches_unshared_bloat_and_passes_instanced_district() -> None:
    # 20 buildings each with its own unshared mesh -> LOW_INSTANCING_RATIO
    unshared_polys = {f"UniqueHouse_{i}": 800 for i in range(20)}
    unshared_insts = list(unshared_polys.keys())
    errs_ratio = asset_qa.check_vram_instancing_budget(unshared_polys, unshared_insts)
    assert any("LOW_INSTANCING_RATIO" in e for e in errs_ratio)

    # Poly budget overflow (> 1.2M unique polys)
    bloated_polys = {"MegaMesh_A": 750_000, "MegaMesh_B": 600_000}
    errs_vram = asset_qa.check_vram_instancing_budget(bloated_polys, ["MegaMesh_A", "MegaMesh_B"])
    assert any("VRAM_UNIQUE_POLY_BUDGET_EXCEEDED" in e for e in errs_vram)

    # Properly instanced district (24 buildings sharing 6 templates) passes
    shared_polys = {f"DistrictTpl_{i}": 950 for i in range(6)}
    shared_insts = [f"DistrictTpl_{i % 6}" for i in range(24)]
    assert asset_qa.check_vram_instancing_budget(shared_polys, shared_insts) == []


def test_v7_craft_guide_and_agents_docs_synced() -> None:
    craft = (ROOT / "docs" / "MODELING_CRAFT_GUIDE.md").read_text(encoding="utf-8")
    agents = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
    assert "audit_large_scene_fidelity" in craft
    assert "modular_arch_kit" in craft
    assert "modular_arch_kit.py" in agents
    assert "terrain_biome.py" in agents
    assert "street_dressing.py" in agents
    assert "audit_large_scene_fidelity" in agents
