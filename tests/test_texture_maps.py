"""Offline unit tests for `tools.texture_maps`."""

from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image

from tools.texture_maps import (
    derive_bump_map,
    derive_roughness_map,
    derive_texture_set,
    main,
    make_seamless_blend,
)


def _gradient_image(width: int = 64, height: int = 64) -> Image.Image:
    x = np.linspace(20, 235, width, dtype=np.uint8)
    row = np.stack([x, x, x], axis=-1)
    arr = np.tile(row[None, :, :], (height, 1, 1))
    return Image.fromarray(arr, mode="RGB")


def test_derive_bump_and_roughness_bounds_and_inversion() -> None:
    img = _gradient_image(64, 64)

    bump = derive_bump_map(img, strength=0.8, blur_radius=1.0)
    assert bump.mode == "L"
    assert bump.size == (64, 64)
    bump_arr = np.asarray(bump)
    assert 90 <= float(np.mean(bump_arr)) <= 165

    rough_inv = derive_roughness_map(
        img, min_roughness=0.4, max_roughness=0.8, invert_luminance=True
    )
    rough_arr = np.asarray(rough_inv, dtype=np.float32) / 255.0
    assert rough_inv.mode == "L"
    assert float(np.min(rough_arr)) >= 0.39
    assert float(np.max(rough_arr)) <= 0.81
    # Darker left side should be rougher when invert_luminance=True
    assert float(rough_arr[0, 0]) > float(rough_arr[0, -1])

    rough_direct = derive_roughness_map(
        img, min_roughness=0.4, max_roughness=0.8, invert_luminance=False
    )
    direct_arr = np.asarray(rough_direct, dtype=np.float32)
    assert float(direct_arr[0, 0]) < float(direct_arr[0, -1])


def test_make_seamless_blend_reduces_opposite_edge_seam() -> None:
    img = _gradient_image(64, 64)
    orig = np.asarray(img, dtype=np.float32)
    orig_edge_diff = float(np.mean(np.abs(orig[:, 0, :] - orig[:, -1, :])))

    seamless = make_seamless_blend(img, border_ratio=0.18)
    s_arr = np.asarray(seamless, dtype=np.float32)
    new_edge_diff = float(np.mean(np.abs(s_arr[:, 0, :] - s_arr[:, -1, :])))
    assert new_edge_diff < orig_edge_diff * 0.25


def test_derive_texture_set_and_cli_naming(tmp_path: Path) -> None:
    albedo_path = tmp_path / "wood_planks_albedo.png"
    _gradient_image(48, 48).save(albedo_path)

    out_dir = tmp_path / "out"
    paths = derive_texture_set(albedo_path, out_dir, make_seamless=True)
    assert paths.bump_path == out_dir / "wood_planks_bump.png"
    assert paths.roughness_path == out_dir / "wood_planks_roughness.png"
    assert paths.seamless_albedo_path == out_dir / "wood_planks_albedo_seamless.png"
    assert paths.bump_path.is_file()
    assert paths.roughness_path.is_file()
    assert paths.seamless_albedo_path.is_file()

    cli_out = tmp_path / "cli_out"
    rc = main(["derive", str(albedo_path), "--out-dir", str(cli_out)])
    assert rc == 0
    assert (cli_out / "wood_planks_bump.png").is_file()
