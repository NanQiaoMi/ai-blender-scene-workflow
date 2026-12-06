"""Offline unit tests for v5 PR-1 engine hardening, shaders, QA safeguards, and tools."""

from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image

from blender_lib import asset_qa, geonodes_craft, stylized_shader
from tools import batch_image_gen, texture_maps

ROOT = Path(__file__).resolve().parent.parent


def test_compute_interior_box_uv_stays_inside_bounds_at_steep_angles() -> None:
    for u in (0.1, 0.5, 0.9):
        for v in (0.1, 0.5, 0.9):
            for vx, vy, vz in (
                (0.0, 1.0, 0.0),
                (0.92, 0.35, 0.15),
                (-0.92, 0.35, -0.25),
                (0.3, -0.4, 0.85),
            ):
                au, av = stylized_shader.compute_interior_box_uv(
                    (u, v), (vx, vy, vz), room_depth=1.4
                )
                assert 0.01 <= au <= 0.99
                assert 0.01 <= av <= 0.99


def test_find_factory_default_leaks() -> None:
    assert asset_qa.find_factory_default_leaks(["TeaKiosk_Shell", "CobbleBase_Deck"]) == []
    leaks = asset_qa.find_factory_default_leaks(["TeaKiosk_Shell", "Cube", "Camera"])
    assert leaks == ["Cube", "Camera"]


def test_texture_maps_decal_and_gobo_helpers_and_cli(tmp_path: Path) -> None:
    # 1. White-background dark stain decal gets feathered transparency
    arr = np.full((64, 64, 3), 255, dtype=np.uint8)
    arr[20:44, 24:40] = (55, 65, 35)
    stain_in = tmp_path / "stain_in.png"
    Image.fromarray(arr, mode="RGB").save(stain_in)

    stain_rgba = texture_maps.ensure_transparent_decal(Image.open(stain_in), mode="stain")
    s_arr = np.asarray(stain_rgba)
    assert s_arr.shape == (64, 64, 4)
    assert s_arr[0, 0, 3] == 0
    assert s_arr[32, 32, 3] > 200

    # Cutout mode CLI
    cut_out = tmp_path / "cutout.png"
    assert texture_maps.main(["prep-decal", str(stain_in), str(cut_out), "--mode", "cutout"]) == 0
    with Image.open(cut_out) as im:
        assert im.mode == "RGBA"
        assert np.asarray(im)[0, 0, 3] == 0

    # True RGBA decal passes through unchanged
    already_rgba = Image.new("RGBA", (32, 32), (10, 20, 30, 50))
    passed = texture_maps.ensure_transparent_decal(already_rgba)
    assert int(np.asarray(passed)[16, 16, 3]) == 50

    # 2. Black-on-white gobo silhouette becomes opaque-shadow alpha RGBA via CLI
    g_arr = np.full((64, 64, 3), 255, dtype=np.uint8)
    g_arr[16:48, 16:48] = 10
    gobo_in = tmp_path / "gobo_in.png"
    gobo_out = tmp_path / "gobo_out.png"
    Image.fromarray(g_arr, mode="RGB").save(gobo_in)
    assert texture_maps.main(["prep-gobo", str(gobo_in), str(gobo_out)]) == 0
    with Image.open(gobo_out) as gim:
        ga = np.asarray(gim)
        assert ga.shape == (64, 64, 4)
        assert ga[0, 0, 3] == 0
        assert ga[32, 32, 3] == 255


def test_batch_image_gen_resolve_path_prevents_double_nested_scenes(tmp_path: Path) -> None:
    fake_repo = tmp_path / "repo"
    refs_dir = fake_repo / "scenes" / "my_scene" / "refs"
    refs_dir.mkdir(parents=True)

    # Repo-prefixed path inside a `scenes/...` base dir resolves cleanly from repo root
    resolved = batch_image_gen._resolve_path("scenes/my_scene/refs/textures/brick.png", refs_dir)
    assert resolved == fake_repo / "scenes" / "my_scene" / "refs" / "textures" / "brick.png"

    # Normal relative path stays relative to jobs_path.parent
    rel = batch_image_gen._resolve_path("textures/brick.png", refs_dir)
    assert rel == refs_dir / "textures" / "brick.png"


def test_ci_workflow_has_workflow_dispatch_and_v5_docs_synced() -> None:
    ci_text = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    assert "workflow_dispatch" in ci_text

    assert geonodes_craft.compute_roof_tile_grid(2.4, 2.0, 2.2)
    assert "ADR-014" in (ROOT / "docs" / "DECISIONS.md").read_text(encoding="utf-8")
    assert "begin_clean_asset_scene" in (ROOT / "AGENTS.md").read_text(encoding="utf-8")
