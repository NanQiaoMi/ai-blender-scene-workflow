"""Visual QA comparison sheet generators (side-by-side, alpha overlay, and multi-view grid)."""

from __future__ import annotations

import argparse
import math
import sys
from collections.abc import Sequence
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps


def _draw_header(
    canvas: Image.Image,
    x: int,
    y: int,
    width: int,
    height: int,
    text: str,
    *,
    bar_color: tuple[int, int, int] = (40, 42, 48),
    text_color: tuple[int, int, int] = (238, 240, 244),
) -> None:
    if height <= 0 or not text:
        return
    draw = ImageDraw.Draw(canvas)
    draw.rectangle([x, y, x + width - 1, y + height - 1], fill=bar_color)
    font = ImageFont.load_default()
    draw.text((x + 10, y + max(4, (height - 12) // 2)), text, fill=text_color, font=font)


def create_side_by_side(
    left_path: Path,
    right_path: Path,
    output_path: Path,
    *,
    left_label: str = "Reference",
    right_label: str = "Blender Render",
    gap: int = 16,
    header_h: int = 36,
    bg_color: tuple[int, int, int] = (24, 24, 28),
) -> Path:
    """Create a labeled side-by-side comparison PNG matching panel heights."""
    with Image.open(left_path) as l_img, Image.open(right_path) as r_img:
        left = l_img.convert("RGB")
        right = r_img.convert("RGB")

    target_h = left.height
    if right.height != target_h:
        scaled_w = max(1, round(right.width * (target_h / right.height)))
        right = right.resize((scaled_w, target_h), Image.Resampling.LANCZOS)

    total_w = left.width + gap + right.width
    total_h = header_h + target_h
    canvas = Image.new("RGB", (total_w, total_h), bg_color)

    _draw_header(canvas, 0, 0, left.width, header_h, left_label)
    _draw_header(canvas, left.width + gap, 0, right.width, header_h, right_label)
    canvas.paste(left, (0, header_h))
    canvas.paste(right, (left.width + gap, header_h))

    output_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(output_path, format="PNG")
    return output_path


def create_overlay(
    base_path: Path,
    overlay_path: Path,
    output_path: Path,
    *,
    alpha: float = 0.45,
    include_split: bool = True,
    base_label: str = "Master Concept",
    overlay_label: str = "Blender Blockout",
    gap: int = 12,
    header_h: int = 36,
    bg_color: tuple[int, int, int] = (24, 24, 28),
) -> Path:
    """Blend overlay onto base image for Gate 2 camera/perspective alignment checks."""
    if not (0.0 <= alpha <= 1.0):
        raise ValueError("`alpha` must be between 0.0 and 1.0")

    with Image.open(base_path) as b_img, Image.open(overlay_path) as o_img:
        base = b_img.convert("RGB")
        overlay = o_img.convert("RGB")

    if overlay.size != base.size:
        overlay = overlay.resize(base.size, Image.Resampling.LANCZOS)

    blended = Image.blend(base, overlay, alpha)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    if not include_split:
        blended.save(output_path, format="PNG")
        return output_path

    panel_w, panel_h = base.size
    total_w = panel_w * 3 + gap * 2
    total_h = header_h + panel_h
    canvas = Image.new("RGB", (total_w, total_h), bg_color)

    panels = [
        (base_label, base),
        (f"Overlay (alpha={alpha:.2f})", blended),
        (overlay_label, overlay),
    ]
    for idx, (label, panel) in enumerate(panels):
        x = idx * (panel_w + gap)
        _draw_header(canvas, x, 0, panel_w, header_h, label)
        canvas.paste(panel, (x, header_h))

    canvas.save(output_path, format="PNG")
    return output_path


def create_grid(
    image_paths: Sequence[Path],
    output_path: Path,
    *,
    cols: int = 2,
    labels: Sequence[str] | None = None,
    cell_size: tuple[int, int] | None = None,
    gap: int = 12,
    header_h: int = 32,
    bg_color: tuple[int, int, int] = (24, 24, 28),
) -> Path:
    """Assemble multiple images into a uniform labeled contact sheet grid."""
    if not image_paths:
        raise ValueError("`image_paths` cannot be empty.")
    if cols < 1:
        raise ValueError("`cols` must be >= 1.")

    loaded: list[Image.Image] = []
    for p in image_paths:
        with Image.open(p) as img:
            loaded.append(img.convert("RGB"))

    if cell_size is None:
        cell_w = max(img.width for img in loaded)
        cell_h = max(img.height for img in loaded)
    else:
        cell_w, cell_h = cell_size

    rows = math.ceil(len(loaded) / cols)
    eff_header_h = header_h if labels else 0
    slot_h = eff_header_h + cell_h

    total_w = cols * cell_w + (cols - 1) * gap
    total_h = rows * slot_h + (rows - 1) * gap
    canvas = Image.new("RGB", (total_w, total_h), bg_color)

    for idx, img in enumerate(loaded):
        r, c = divmod(idx, cols)
        x = c * (cell_w + gap)
        y = r * (slot_h + gap)
        if labels and idx < len(labels):
            _draw_header(canvas, x, y, cell_w, eff_header_h, labels[idx])
        fitted = ImageOps.pad(
            img, (cell_w, cell_h), method=Image.Resampling.LANCZOS, color=bg_color
        )
        canvas.paste(fitted, (x, y + eff_header_h))

    output_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(output_path, format="PNG")
    return output_path


def create_squint_value_sheet(
    image_path: Path,
    output_path: Path,
    *,
    blur_radius: float = 6.0,
    gap: int = 12,
    header_h: int = 32,
    bg_color: tuple[int, int, int] = (24, 24, 28),
) -> Path:
    """Create a 3-panel Value & Squint Test inspection sheet (Color | Grayscale | Squint Blur)."""
    if blur_radius < 0.0:
        raise ValueError("`blur_radius` must be >= 0.0")

    with Image.open(image_path) as src:
        color = src.convert("RGB")

    gray = ImageOps.grayscale(color).convert("RGB")
    squint = gray.filter(ImageFilter.GaussianBlur(radius=float(blur_radius)))

    panel_w, panel_h = color.size
    canvas = Image.new("RGB", (panel_w * 3 + gap * 2, header_h + panel_h), bg_color)
    panels = [
        ("Original Render", color),
        ("Grayscale Value", gray),
        (f"Squint Blur (r={blur_radius:.1f})", squint),
    ]
    for idx, (label, panel) in enumerate(panels):
        x = idx * (panel_w + gap)
        _draw_header(canvas, x, 0, panel_w, header_h, label)
        canvas.paste(panel, (x, header_h))

    output_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(output_path, format="PNG")
    return output_path


DEFAULT_GAME_CG_ROIS: tuple[tuple[str, tuple[float, float, float, float]], ...] = (
    ("1. Roof & Eave Tiles", (0.28, 0.02, 0.72, 0.28)),
    ("2. Window & Interior Parallax", (0.35, 0.25, 0.65, 0.56)),
    ("3. Lantern & Kiosk Signboard", (0.14, 0.12, 0.54, 0.44)),
    ("4. Bench & Facade Craft", (0.08, 0.44, 0.46, 0.78)),
    ("5. Cobblestone & Puddle Specular", (0.12, 0.70, 0.68, 0.98)),
    ("6. Foliage & Planter Detail", (0.56, 0.48, 0.88, 0.88)),
)


def create_roi_zoom_sheet(
    left_path: Path,
    right_path: Path,
    output_path: Path,
    *,
    rois: Sequence[tuple[str, tuple[float, float, float, float]]] | None = None,
    zoom_factor: float = 2.0,
    left_label: str = "Baseline",
    right_label: str = "v4 Game-CG",
    cols: int = 2,
    gap: int = 12,
    header_h: int = 30,
    bg_color: tuple[int, int, int] = (24, 24, 28),
) -> Path:
    """Create a 6-panel 2x zoomed ROI side-by-side detail comparison PNG."""
    if zoom_factor <= 0.0:
        raise ValueError("`zoom_factor` must be > 0.0")
    if cols < 1:
        raise ValueError("`cols` must be >= 1")

    roi_list = list(rois) if rois is not None else list(DEFAULT_GAME_CG_ROIS)
    if not roi_list:
        raise ValueError("`rois` cannot be empty.")

    with Image.open(left_path) as l_img, Image.open(right_path) as r_img:
        left = l_img.convert("RGB")
        right = r_img.convert("RGB")

    if right.size != left.size:
        right = right.resize(left.size, Image.Resampling.LANCZOS)

    w, h = left.size
    divider_w = 4
    pairs: list[tuple[str, Image.Image]] = []
    for label, (x0, y0, x1, y1) in roi_list:
        px0 = max(0, min(w - 2, round(float(x0) * w)))
        py0 = max(0, min(h - 2, round(float(y0) * h)))
        px1 = max(px0 + 2, min(w, round(float(x1) * w)))
        py1 = max(py0 + 2, min(h, round(float(y1) * h)))

        cw = max(2, round((px1 - px0) * float(zoom_factor)))
        ch = max(2, round((py1 - py0) * float(zoom_factor)))
        lc = left.crop((px0, py0, px1, py1)).resize((cw, ch), Image.Resampling.LANCZOS)
        rc = right.crop((px0, py0, px1, py1)).resize((cw, ch), Image.Resampling.LANCZOS)

        pair = Image.new("RGB", (cw * 2 + divider_w, ch), (195, 200, 210))
        pair.paste(lc, (0, 0))
        pair.paste(rc, (cw + divider_w, 0))
        pairs.append((f"{label}  [{left_label} | {right_label}]", pair))

    cell_w = max(p.width for _, p in pairs)
    cell_h = max(p.height for _, p in pairs)
    rows = math.ceil(len(pairs) / cols)
    slot_h = header_h + cell_h
    canvas = Image.new(
        "RGB",
        (cols * cell_w + (cols - 1) * gap, rows * slot_h + (rows - 1) * gap),
        bg_color,
    )

    for idx, (title, pair_img) in enumerate(pairs):
        r, c = divmod(idx, cols)
        x = c * (cell_w + gap)
        y = r * (slot_h + gap)
        _draw_header(canvas, x, y, cell_w, header_h, title)
        fitted = ImageOps.pad(
            pair_img, (cell_w, cell_h), method=Image.Resampling.LANCZOS, color=bg_color
        )
        canvas.paste(fitted, (x, y + header_h))

    output_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(output_path, format="PNG")
    return output_path


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m tools.compare_sheet",
        description="Generate visual QA comparison sheets for Gate 2, Gate 3, and Gate 4.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_sbs = sub.add_parser("side-by-side", help="Create labeled side-by-side comparison PNG.")
    p_sbs.add_argument("left", type=Path)
    p_sbs.add_argument("right", type=Path)
    p_sbs.add_argument("output", type=Path)
    p_sbs.add_argument("--left-label", type=str, default="Reference")
    p_sbs.add_argument("--right-label", type=str, default="Blender Render")

    p_ov = sub.add_parser("overlay", help="Create alpha-blended perspective overlay PNG.")
    p_ov.add_argument("base", type=Path)
    p_ov.add_argument("overlay", type=Path)
    p_ov.add_argument("output", type=Path)
    p_ov.add_argument("--alpha", type=float, default=0.45)
    p_ov.add_argument("--no-split", action="store_true", help="Output only the blended image.")
    p_ov.add_argument("--base-label", type=str, default="Master Concept")
    p_ov.add_argument("--overlay-label", type=str, default="Blender Blockout")

    p_grid = sub.add_parser("grid", help="Create a multi-image contact sheet grid.")
    p_grid.add_argument("output", type=Path)
    p_grid.add_argument("--images", type=Path, nargs="+", required=True)
    p_grid.add_argument("--cols", type=int, default=2)
    p_grid.add_argument("--labels", type=str, nargs="*", default=None)

    p_sq = sub.add_parser("squint", help="Create a 3-panel Value & Squint Blur inspection sheet.")
    p_sq.add_argument("image", type=Path)
    p_sq.add_argument("output", type=Path)
    p_sq.add_argument("--blur", type=float, default=6.0)

    p_roi = sub.add_parser(
        "roi-zoom", help="Create a 6-panel 2x zoomed ROI side-by-side detail comparison PNG."
    )
    p_roi.add_argument("left", type=Path)
    p_roi.add_argument("right", type=Path)
    p_roi.add_argument("output", type=Path)
    p_roi.add_argument("--zoom", type=float, default=2.0)
    p_roi.add_argument("--left-label", type=str, default="Baseline")
    p_roi.add_argument("--right-label", type=str, default="v4 Game-CG")
    return parser


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint for visual comparison sheet generation."""
    parser = _build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "side-by-side":
            out = create_side_by_side(
                args.left,
                args.right,
                args.output,
                left_label=args.left_label,
                right_label=args.right_label,
            )
        elif args.command == "overlay":
            out = create_overlay(
                args.base,
                args.overlay,
                args.output,
                alpha=args.alpha,
                include_split=not args.no_split,
                base_label=args.base_label,
                overlay_label=args.overlay_label,
            )
        elif args.command == "squint":
            out = create_squint_value_sheet(
                args.image,
                args.output,
                blur_radius=args.blur,
            )
        elif args.command == "roi-zoom":
            out = create_roi_zoom_sheet(
                args.left,
                args.right,
                args.output,
                zoom_factor=args.zoom,
                left_label=args.left_label,
                right_label=args.right_label,
            )
        else:
            out = create_grid(
                args.images,
                args.output,
                cols=args.cols,
                labels=args.labels,
            )
    except Exception as exc:  # noqa: BLE001
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 1

    print(f"[OK] Comparison sheet saved: {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
