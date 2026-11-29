"""Offline unit tests for `tools.compare_sheet`."""

from __future__ import annotations

from pathlib import Path

from PIL import Image

from tools.compare_sheet import create_grid, create_overlay, create_side_by_side, main


def _save_solid(path: Path, size: tuple[int, int], color: tuple[int, int, int]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", size, color).save(path, format="PNG")
    return path


def test_create_side_by_side_and_overlay(tmp_path: Path) -> None:
    left = _save_solid(tmp_path / "left.png", (120, 80), (200, 60, 60))
    right = _save_solid(tmp_path / "right.png", (240, 160), (60, 120, 200))

    sbs_out = tmp_path / "sbs.png"
    create_side_by_side(left, right, sbs_out, gap=10, header_h=24)
    with Image.open(sbs_out) as img:
        # Right resized to height 80 -> width 120; total = 120 + 10 + 120, height = 24 + 80
        assert img.size == (250, 104)

    ov_split = tmp_path / "ov_split.png"
    create_overlay(left, right, ov_split, alpha=0.5, include_split=True, gap=10, header_h=24)
    with Image.open(ov_split) as img:
        assert img.size == (120 * 3 + 20, 24 + 80)

    ov_single = tmp_path / "ov_single.png"
    create_overlay(left, right, ov_single, alpha=0.5, include_split=False)
    with Image.open(ov_single) as img:
        assert img.size == (120, 80)


def test_create_grid_and_cli(tmp_path: Path) -> None:
    imgs = [_save_solid(tmp_path / f"v{i}.png", (64, 64), (30 * i, 100, 180)) for i in range(1, 5)]
    grid_out = tmp_path / "grid.png"
    create_grid(imgs, grid_out, cols=2, labels=["Front", "Side", "Back", "3/4"], gap=8, header_h=20)
    with Image.open(grid_out) as img:
        assert img.size == (64 * 2 + 8, (64 + 20) * 2 + 8)

    cli_sbs = tmp_path / "cli_sbs.png"
    rc = main(["side-by-side", str(imgs[0]), str(imgs[1]), str(cli_sbs)])
    assert rc == 0
    assert cli_sbs.is_file()
