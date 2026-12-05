"""Quantitative reference-vs-render fidelity metrics.

Every other automated gate measures craft hygiene (dimensions, UVs, exposure, sharpness).
This module measures *likeness*: how closely a Blender render reproduces its reference.

* ``compare_fidelity``   — Gate 2 / Gate 4: camera & edge alignment, per-region color ΔE
  (catches e.g. a wood floor rendered as pale tiles), and squint value-structure correlation.
* ``silhouette_*``       — Gate 3: clay/ortho silhouette IoU against the reference view and
  silhouette aspect ratio against the manifest ``dimensions_m``.
* ``audit_reference_image_content`` — Gate 2.5: generated asset refs must sit on a clean
  uniform background, not be cropped by the frame, and fill a sane share of the canvas.

All checks are pure NumPy/Pillow so they run in CI and on any machine without Blender.
Thresholds are calibrated on the repo's own ref/render pairs (see tests) and are reported as
warnings by default; pass ``strict=True`` / ``--strict`` to turn them into failures.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

WORK_LONG_EDGE = 512

# Warning thresholds for `compare_fidelity` (see tests/test_fidelity.py for calibration notes).
DEFAULT_THRESHOLDS: dict[str, float] = {
    # structural-line F1: matched shots 0.31-0.33, re-framed / unrelated shots 0.16-0.25
    "edge_f1_min": 0.28,
    # per-region ΔE after removing the frame-wide grade shift (wrong material/albedo)
    "region_local_delta_e_max": 20.0,
    # frame-wide mean Lab shift (exposure / white balance / grade)
    "global_shift_delta_e_max": 10.0,
    # squint luminance correlation: matched golden-hour shots 0.43-0.55
    "value_corr_min": 0.4,
    "aspect_rel_diff_max": 0.03,
}

_ROW_NAMES = {
    1: ("full",),
    2: ("top", "bottom"),
    3: ("top", "middle", "bottom"),
    4: ("top", "upper", "lower", "bottom"),
}
_COL_NAMES = {
    1: ("full",),
    2: ("left", "right"),
    3: ("left", "center", "right"),
    4: ("left", "center-left", "center-right", "right"),
}

# --------------------------------------------------------------------------------------
# Image helpers
# --------------------------------------------------------------------------------------


def _open_rgb(src: Path | Image.Image) -> Image.Image:
    if isinstance(src, Image.Image):
        img = src
    else:
        with Image.open(src) as im:
            img = im.copy()
    if img.mode in ("RGBA", "LA", "P"):
        rgba = img.convert("RGBA")
        bg = Image.new("RGBA", rgba.size, (255, 255, 255, 255))
        img = Image.alpha_composite(bg, rgba)
    return img.convert("RGB")


def _fit_long_edge(img: Image.Image, long_edge: int) -> Image.Image:
    w, h = img.size
    scale = long_edge / float(max(w, h))
    if abs(scale - 1.0) < 1e-6:
        return img
    size = (max(1, round(w * scale)), max(1, round(h * scale)))
    return img.resize(size, Image.Resampling.LANCZOS)


def _to_float(img: Image.Image) -> np.ndarray:
    return np.asarray(img, dtype=np.float32) / 255.0


def srgb_to_lab(rgb: np.ndarray) -> np.ndarray:
    """Convert an ``(..., 3)`` sRGB array in ``[0, 1]`` to CIE L*a*b* (D65)."""
    rgb = np.clip(np.asarray(rgb, dtype=np.float64), 0.0, 1.0)
    lin = np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)
    m = np.array(
        [
            [0.4124564, 0.3575761, 0.1804375],
            [0.2126729, 0.7151522, 0.0721750],
            [0.0193339, 0.1191920, 0.9503041],
        ]
    )
    xyz = lin @ m.T
    xyz = xyz / np.array([0.95047, 1.0, 1.08883])
    eps = 216.0 / 24389.0
    kappa = 24389.0 / 27.0
    f = np.where(xyz > eps, np.cbrt(xyz), (kappa * xyz + 16.0) / 116.0)
    lab = np.empty_like(f)
    lab[..., 0] = 116.0 * f[..., 1] - 16.0
    lab[..., 1] = 500.0 * (f[..., 0] - f[..., 1])
    lab[..., 2] = 200.0 * (f[..., 1] - f[..., 2])
    return lab


def _luma(rgb: np.ndarray) -> np.ndarray:
    return rgb[..., 0] * 0.2126 + rgb[..., 1] * 0.7152 + rgb[..., 2] * 0.0722


def _dilate(mask: np.ndarray, radius: int) -> np.ndarray:
    if radius <= 0:
        return mask
    img = Image.fromarray((mask.astype(np.uint8) * 255), mode="L")
    img = img.filter(ImageFilter.MaxFilter(2 * radius + 1))
    return np.asarray(img) > 127


def _erode(mask: np.ndarray, radius: int) -> np.ndarray:
    if radius <= 0:
        return mask
    img = Image.fromarray((mask.astype(np.uint8) * 255), mode="L")
    img = img.filter(ImageFilter.MinFilter(2 * radius + 1))
    return np.asarray(img) > 127


def _gradients(rgb: np.ndarray, blur: float) -> tuple[np.ndarray, np.ndarray]:
    gray = Image.fromarray((_luma(rgb) * 255).astype(np.uint8), mode="L")
    g = np.asarray(gray.filter(ImageFilter.GaussianBlur(blur)), dtype=np.float32) / 255.0
    p = np.pad(g, 1, mode="edge")
    gx = (p[:-2, 2:] + 2.0 * p[1:-1, 2:] + p[2:, 2:]) - (
        p[:-2, :-2] + 2.0 * p[1:-1, :-2] + p[2:, :-2]
    )
    gy = (p[2:, :-2] + 2.0 * p[2:, 1:-1] + p[2:, 2:]) - (
        p[:-2, :-2] + 2.0 * p[:-2, 1:-1] + p[:-2, 2:]
    )
    return np.hypot(gx, gy), np.mod(np.arctan2(gy, gx), np.pi)


def _strong_edges(mag: np.ndarray, edge_pct: float) -> np.ndarray:
    if float(mag.max()) < 1e-4:
        return np.zeros_like(mag, dtype=bool)
    return mag > max(float(np.quantile(mag, 1.0 - edge_pct)), 1e-4)


# --------------------------------------------------------------------------------------
# Gate 2 / Gate 4: full-frame fidelity
# --------------------------------------------------------------------------------------


def edge_alignment(
    ref_rgb: np.ndarray,
    ren_rgb: np.ndarray,
    *,
    work_long_edge: int = 192,
    edge_pct: float = 0.08,
    tol_frac: float = 0.015,
    blur: float = 1.5,
    orientation_bins: int = 6,
) -> dict[str, float]:
    """Orientation-aware, tolerance-banded edge precision/recall/F1.

    Both images are reduced to ``work_long_edge`` so only *structural* lines survive
    (window mullions, desk rows, door frames, roof lines) rather than texture noise. Edges
    are the strongest ``edge_pct`` share of gradient magnitude (exposure independent). An
    edge counts as matched only if the other image has an edge of similar orientation
    (same or neighbouring bin of ``orientation_bins`` over 180°) within ``tol_frac`` × width.
    Calibration on the repo's own pairs: matched shots ≈ 0.30–0.35, unrelated shots and
    visibly re-framed renders ≈ 0.12–0.26.
    """
    h, w = ref_rgb.shape[:2]
    scale = work_long_edge / float(max(h, w))
    size = (max(8, round(w * scale)), max(8, round(h * scale)))

    def _small(rgb: np.ndarray) -> np.ndarray:
        img = Image.fromarray((np.clip(rgb, 0, 1) * 255).astype(np.uint8), mode="RGB")
        return _to_float(img.resize(size, Image.Resampling.LANCZOS))

    mag_a, ori_a = _gradients(_small(ref_rgb), blur)
    mag_b, ori_b = _gradients(_small(ren_rgb), blur)
    ea = _strong_edges(mag_a, edge_pct)
    eb = _strong_edges(mag_b, edge_pct)
    radius = max(1, round(tol_frac * size[0]))
    n_ref, n_ren = int(ea.sum()), int(eb.sum())
    if n_ref == 0 or n_ren == 0:
        return {"precision": 0.0, "recall": 0.0, "f1": 0.0, "tolerance_px": float(radius)}
    nb = orientation_bins
    bin_a = (ori_a * nb / np.pi).astype(int) % nb
    bin_b = (ori_b * nb / np.pi).astype(int) % nb
    hit_b = np.zeros_like(eb)
    hit_a = np.zeros_like(ea)
    for k in range(nb):
        near = [(k - 1) % nb, k, (k + 1) % nb]
        zone_a = _dilate(ea & np.isin(bin_a, near), radius)
        zone_b = _dilate(eb & np.isin(bin_b, near), radius)
        hit_b |= eb & (bin_b == k) & zone_a
        hit_a |= ea & (bin_a == k) & zone_b
    precision = float(hit_b.sum()) / n_ren
    recall = float(hit_a.sum()) / n_ref
    f1 = 0.0 if precision + recall == 0 else 2 * precision * recall / (precision + recall)
    return {
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1": round(f1, 4),
        "tolerance_px": float(radius),
    }


def _cell_names(rows: int, cols: int) -> list[list[str]]:
    rn = _ROW_NAMES.get(rows) or tuple(f"r{i}" for i in range(rows))
    cn = _COL_NAMES.get(cols) or tuple(f"c{j}" for j in range(cols))
    return [[f"{rn[i]}-{cn[j]}" for j in range(cols)] for i in range(rows)]


def region_color_delta(
    ref_rgb: np.ndarray,
    ren_rgb: np.ndarray,
    *,
    grid: tuple[int, int] = (3, 3),
) -> list[dict[str, Any]]:
    """Per grid cell mean-color ΔE (CIE76) plus the lightness/chroma breakdown.

    The bottom row usually covers the floor/ground, the middle row the walls, and the top row
    the ceiling/sky, so a cell report like ``bottom-center ΔE=31 (render lighter, less warm)``
    points straight at the wrong material.

    ``local_delta_e`` removes the frame-wide mean Lab shift first, so an overall grade or
    exposure offset (reported separately) does not mask — or masquerade as — a local
    material error.
    """
    rows, cols = grid
    h, w = ref_rgb.shape[:2]
    ref_lab = srgb_to_lab(ref_rgb)
    ren_lab = srgb_to_lab(ren_rgb)
    global_shift = ren_lab.reshape(-1, 3).mean(axis=0) - ref_lab.reshape(-1, 3).mean(axis=0)
    names = _cell_names(rows, cols)
    out: list[dict[str, Any]] = []
    for i in range(rows):
        y0, y1 = round(i * h / rows), round((i + 1) * h / rows)
        for j in range(cols):
            x0, x1 = round(j * w / cols), round((j + 1) * w / cols)
            a = ref_lab[y0:y1, x0:x1].reshape(-1, 3).mean(axis=0)
            b = ren_lab[y0:y1, x0:x1].reshape(-1, 3).mean(axis=0)
            d = b - a
            de = float(np.sqrt((d**2).sum()))
            local = float(np.sqrt(((d - global_shift) ** 2).sum()))
            chroma_a = float(np.hypot(a[1], a[2]))
            chroma_b = float(np.hypot(b[1], b[2]))
            out.append(
                {
                    "cell": names[i][j],
                    "row": i,
                    "col": j,
                    "delta_e": round(de, 2),
                    "local_delta_e": round(local, 2),
                    "d_lightness": round(float(d[0]), 2),
                    "d_chroma": round(chroma_b - chroma_a, 2),
                    "d_warmth": round(float(d[2]), 2),
                    "ref_lab": [round(float(v), 2) for v in a],
                    "render_lab": [round(float(v), 2) for v in b],
                }
            )
    return out


def _describe_cell(cell: dict[str, Any]) -> str:
    parts: list[str] = []
    if abs(cell["d_lightness"]) >= 6:
        parts.append("render lighter" if cell["d_lightness"] > 0 else "render darker")
    if abs(cell["d_chroma"]) >= 6:
        parts.append("more saturated" if cell["d_chroma"] > 0 else "less saturated")
    if abs(cell["d_warmth"]) >= 6:
        parts.append("warmer/yellower" if cell["d_warmth"] > 0 else "cooler/bluer")
    return ", ".join(parts) if parts else "hue shift"


def value_structure_correlation(
    ref_rgb: np.ndarray,
    ren_rgb: np.ndarray,
    *,
    blur_frac: float = 0.025,
    sample_long_edge: int = 64,
) -> dict[str, float]:
    """Pearson correlation of heavily blurred luminance maps (the "squint test").

    Captures whether light pools, window glare, dark corners, and silhouette masses sit where
    the reference puts them, independently of fine detail.
    """
    h, w = ref_rgb.shape[:2]
    radius = max(1.0, blur_frac * max(h, w))
    scale = sample_long_edge / float(max(h, w))
    size = (max(2, round(w * scale)), max(2, round(h * scale)))

    def _squint(rgb: np.ndarray) -> np.ndarray:
        img = Image.fromarray((_luma(rgb) * 255).astype(np.uint8), mode="L")
        img = img.filter(ImageFilter.GaussianBlur(radius)).resize(size, Image.Resampling.BILINEAR)
        return np.asarray(img, dtype=np.float64) / 255.0

    a = _squint(ref_rgb).ravel()
    b = _squint(ren_rgb).ravel()
    flat = a.std() < 1e-6 or b.std() < 1e-6
    corr = 0.0 if flat else float(np.corrcoef(a, b)[0, 1])
    return {
        "correlation": round(corr, 4),
        "mean_luma_ref": round(float(a.mean()), 4),
        "mean_luma_render": round(float(b.mean()), 4),
        "mean_luma_diff": round(float(b.mean() - a.mean()), 4),
    }


def compare_fidelity(
    ref: Path | Image.Image,
    render: Path | Image.Image,
    *,
    grid: tuple[int, int] = (3, 3),
    thresholds: dict[str, float] | None = None,
    strict: bool = False,
    long_edge: int = WORK_LONG_EDGE,
) -> dict[str, Any]:
    """Score how faithfully ``render`` reproduces ``ref``.

    Returns ``{"passed", "strict", "score", "metrics", "regions", "issues", "thresholds"}``.
    ``passed`` is always ``True`` unless ``strict`` is set; issues are reported either way.
    """
    th = {**DEFAULT_THRESHOLDS, **(thresholds or {})}
    ref_img = _fit_long_edge(_open_rgb(ref), long_edge)
    ren_raw = _open_rgb(render)
    ref_aspect = ref_img.size[0] / ref_img.size[1]
    ren_aspect = ren_raw.size[0] / ren_raw.size[1]
    aspect_rel = abs(ren_aspect - ref_aspect) / ref_aspect
    ren_img = ren_raw.resize(ref_img.size, Image.Resampling.LANCZOS)

    a = _to_float(ref_img)
    b = _to_float(ren_img)
    edges = edge_alignment(a, b)
    regions = region_color_delta(a, b, grid=grid)
    value = value_structure_correlation(a, b)
    deltas = [c["delta_e"] for c in regions]
    mean_de = float(np.mean(deltas))
    worst = max(regions, key=lambda c: c["local_delta_e"])
    shift = np.mean([np.subtract(c["render_lab"], c["ref_lab"]) for c in regions], axis=0)
    shift_de = float(np.sqrt((shift**2).sum()))

    issues: list[str] = []
    if aspect_rel > th["aspect_rel_diff_max"]:
        issues.append(
            f"ASPECT_MISMATCH: render aspect {ren_aspect:.3f} vs reference {ref_aspect:.3f} "
            "(camera resolution/sensor fit differs from the concept)"
        )
    if edges["f1"] < th["edge_f1_min"]:
        issues.append(
            f"EDGE_MISALIGNED: structural edge F1={edges['f1']:.2f} < {th['edge_f1_min']:.2f} "
            f"(precision={edges['precision']:.2f}, recall={edges['recall']:.2f}); camera "
            "height/lens/target or major structural lines drift from the reference"
        )
    if shift_de > th["global_shift_delta_e_max"]:
        ref_mean = np.mean([c["ref_lab"] for c in regions], axis=0)
        ren_mean = np.mean([c["render_lab"] for c in regions], axis=0)
        shift_cell = {
            "d_lightness": float(shift[0]),
            "d_chroma": float(
                np.hypot(ren_mean[1], ren_mean[2]) - np.hypot(ref_mean[1], ref_mean[2])
            ),
            "d_warmth": float(shift[2]),
        }
        issues.append(
            f"GLOBAL_GRADE_DRIFT: frame-wide shift ΔE={shift_de:.1f} > "
            f"{th['global_shift_delta_e_max']:.1f} ({_describe_cell(shift_cell)}); check "
            "exposure, key-light color/energy, and the color-management look"
        )
    for cell in sorted(regions, key=lambda c: -c["local_delta_e"]):
        if cell["local_delta_e"] > th["region_local_delta_e_max"]:
            issues.append(
                f"REGION_COLOR_DRIFT[{cell['cell']}]: local ΔE={cell['local_delta_e']:.1f} > "
                f"{th['region_local_delta_e_max']:.1f} ({_describe_cell(cell)}); check the "
                "material/albedo of the surface in this part of the frame"
            )
    if value["correlation"] < th["value_corr_min"]:
        issues.append(
            f"VALUE_STRUCTURE_DRIFT: squint correlation={value['correlation']:.2f} < "
            f"{th['value_corr_min']:.2f}; light pools/dark masses are not where the "
            "reference puts them"
        )

    # 0..100 composite, purely informational: equal parts edges, color, value structure.
    color_score = max(0.0, 1.0 - mean_de / 40.0)
    value_score = max(0.0, value["correlation"])
    score = round(100.0 * (edges["f1"] + color_score + value_score) / 3.0, 1)

    return {
        "passed": not (strict and issues),
        "strict": strict,
        "score": score,
        "metrics": {
            "edge": edges,
            "mean_delta_e": round(mean_de, 2),
            "global_shift_delta_e": round(shift_de, 2),
            "max_local_delta_e": worst["local_delta_e"],
            "worst_region": worst["cell"],
            "value": value,
            "ref_aspect": round(ref_aspect, 4),
            "render_aspect": round(ren_aspect, 4),
        },
        "regions": regions,
        "issues": issues,
        "thresholds": th,
    }


def create_fidelity_heatmap(
    ref: Path | Image.Image,
    render: Path | Image.Image,
    report: dict[str, Any],
    output_path: Path,
    *,
    long_edge: int = 960,
) -> Path:
    """Side-by-side sheet with the ΔE grid drawn over the render (red = over threshold)."""
    ref_img = _fit_long_edge(_open_rgb(ref), long_edge)
    ren_img = _open_rgb(render).resize(ref_img.size, Image.Resampling.LANCZOS)
    w, h = ref_img.size
    gap, header = 12, 34
    canvas = Image.new("RGB", (w * 2 + gap, h + header), (24, 24, 28))
    canvas.paste(ref_img, (0, header))
    canvas.paste(ren_img, (w + gap, header))
    draw = ImageDraw.Draw(canvas)
    font = ImageFont.load_default()
    m = report["metrics"]
    draw.text((8, 10), "Reference", fill=(235, 235, 235), font=font)
    draw.text(
        (w + gap + 8, 10),
        f"Render  score={report['score']}  edgeF1={m['edge']['f1']:.2f}  "
        f"gradeDE={m['global_shift_delta_e']:.1f}  squint r={m['value']['correlation']:.2f}",
        fill=(235, 235, 235),
        font=font,
    )
    regions = report["regions"]
    rows = max(c["row"] for c in regions) + 1
    cols = max(c["col"] for c in regions) + 1
    limit = report["thresholds"]["region_local_delta_e_max"]
    for c in regions:
        x0 = w + gap + round(c["col"] * w / cols)
        x1 = w + gap + round((c["col"] + 1) * w / cols)
        y0 = header + round(c["row"] * h / rows)
        y1 = header + round((c["row"] + 1) * h / rows)
        bad = c["local_delta_e"] > limit
        color = (235, 70, 60) if bad else (90, 200, 120)
        draw.rectangle([x0, y0, x1 - 1, y1 - 1], outline=color, width=3 if bad else 1)
        label = f"dE {c['local_delta_e']:.1f}"
        draw.rectangle([x0 + 4, y0 + 4, x0 + 74, y0 + 20], fill=(0, 0, 0))
        draw.text((x0 + 8, y0 + 6), label, fill=color, font=font)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(output_path, format="PNG")
    return output_path


# --------------------------------------------------------------------------------------
# Gate 3: silhouettes
# --------------------------------------------------------------------------------------


def _border_pixels(rgb: np.ndarray, frac: float = 0.02) -> np.ndarray:
    h, w = rgb.shape[:2]
    bw = max(1, round(frac * min(h, w)))
    return np.concatenate(
        [
            rgb[:bw].reshape(-1, 3),
            rgb[-bw:].reshape(-1, 3),
            rgb[:, :bw].reshape(-1, 3),
            rgb[:, -bw:].reshape(-1, 3),
        ]
    )


def extract_silhouette(
    image: Path | Image.Image,
    *,
    bg_tol: float = 0.09,
    long_edge: int = WORK_LONG_EDGE,
) -> np.ndarray:
    """Foreground mask of an object rendered/painted on a plain background.

    Background color is the median of the outer 2% border; pixels farther than ``bg_tol``
    (RGB distance in ``[0, 1]`` units) are foreground. A small opening removes noise specks.
    Transparent PNGs use their alpha channel directly.
    """
    if not isinstance(image, Image.Image):
        with Image.open(image) as im:
            image = im.copy()
    if image.mode in ("RGBA", "LA") and image.getextrema()[-1][0] < 250:
        alpha = _fit_long_edge(image.getchannel("A"), long_edge)
        return np.asarray(alpha) > 127
    rgb = _to_float(_fit_long_edge(_open_rgb(image), long_edge))
    bg = np.median(_border_pixels(rgb), axis=0)
    mask = np.sqrt(((rgb - bg) ** 2).sum(axis=-1)) > bg_tol
    return _dilate(_erode(mask, 1), 1)


def silhouette_stats(mask: np.ndarray) -> dict[str, Any]:
    """Bounding box, aspect (w/h), fill fraction, and whether the subject touches the frame."""
    h, w = mask.shape
    ys, xs = np.nonzero(mask)
    if xs.size == 0:
        return {
            "empty": True,
            "bbox": None,
            "aspect": None,
            "fill_frac": 0.0,
            "touches_border": False,
        }
    x0, x1, y0, y1 = int(xs.min()), int(xs.max()), int(ys.min()), int(ys.max())
    margin = max(1, round(0.004 * max(h, w)))
    touches = x0 < margin or y0 < margin or x1 >= w - margin or y1 >= h - margin
    return {
        "empty": False,
        "bbox": [x0, y0, x1, y1],
        "aspect": round((x1 - x0 + 1) / float(y1 - y0 + 1), 4),
        "fill_frac": round(float(mask.mean()), 4),
        "touches_border": bool(touches),
    }


_VIEW_AXES: dict[str, tuple[str, str]] = {
    "front": ("width_x", "height_z"),
    "back": ("width_x", "height_z"),
    "left": ("depth_y", "height_z"),
    "right": ("depth_y", "height_z"),
    "top": ("width_x", "depth_y"),
}


def expected_view_aspect(dims: dict[str, float], view: str) -> float | None:
    """Expected silhouette width/height for an orthographic ``view`` of ``dimensions_m``."""
    axes = _VIEW_AXES.get(view)
    if axes is None:
        return None
    a, b = float(dims.get(axes[0], 0.0) or 0.0), float(dims.get(axes[1], 0.0) or 0.0)
    if a <= 0 or b <= 0:
        return None
    return a / b


def check_silhouette_aspect(
    image: Path | Image.Image,
    dims: dict[str, float],
    view: str,
    *,
    tol_ratio: float = 0.2,
) -> list[str]:
    """Compare an orthographic view's silhouette aspect against the manifest dimensions.

    Catches reference sheets (or clay renders) whose proportions disagree with the metric
    size the asset will actually be built at — the root of "it looks squat/stretched".
    """
    expected = expected_view_aspect(dims, view)
    if expected is None:
        return []
    stats = silhouette_stats(extract_silhouette(image))
    if stats["empty"]:
        return [f"SILHOUETTE_EMPTY({view}): no foreground found against the background"]
    actual = float(stats["aspect"])
    rel = abs(actual - expected) / expected
    if rel > tol_ratio:
        return [
            f"SILHOUETTE_ASPECT_MISMATCH({view}): w/h={actual:.3f} vs manifest "
            f"{expected:.3f} ({rel * 100:.0f}% off, tol {tol_ratio * 100:.0f}%)"
        ]
    return []


def silhouette_iou(
    ref: Path | Image.Image,
    render: Path | Image.Image,
    *,
    size: int = 256,
) -> dict[str, Any]:
    """IoU of the two silhouettes after cropping each to its bbox and fitting a common box.

    Position and scale are normalised away so the score reflects *shape* only (missing
    stretchers, wrong backrest curve, absent handles). Aspect is checked separately.
    """
    out: dict[str, Any] = {}
    masks = []
    for key, src in (("ref", ref), ("render", render)):
        mask = extract_silhouette(src)
        stats = silhouette_stats(mask)
        out[f"{key}_stats"] = stats
        if stats["empty"]:
            out["iou"] = 0.0
            return out
        x0, y0, x1, y1 = stats["bbox"]
        crop = Image.fromarray(mask[y0 : y1 + 1, x0 : x1 + 1].astype(np.uint8) * 255, mode="L")
        masks.append(np.asarray(crop.resize((size, size), Image.Resampling.BILINEAR)) > 127)
    inter = float((masks[0] & masks[1]).sum())
    union = float((masks[0] | masks[1]).sum())
    out["iou"] = round(inter / union, 4) if union else 0.0
    return out


# --------------------------------------------------------------------------------------
# Gate 2.5: content validity of generated asset references
# --------------------------------------------------------------------------------------


def audit_reference_image_content(
    image: Path,
    *,
    view: str | None = None,
    dims: dict[str, float] | None = None,
    multi_panel: bool = False,
    min_fill: float = 0.03,
    max_fill: float = 0.9,
    bg_uniform_min: float = 0.85,
    aspect_tol: float = 0.25,
) -> list[str]:
    """Return warnings for a generated isolated/ortho/clay asset reference image.

    * background must be a clean, uniform plate (else the model painted a scene);
    * a single-subject view must not touch the frame (cropped subject);
    * subject must fill a sane share of the canvas (not a speck, not full-bleed);
    * orthographic ``view`` silhouettes must match ``dims`` proportions.
    """
    warnings: list[str] = []
    try:
        with Image.open(image) as im:
            src = im.copy()
    except Exception as exc:  # noqa: BLE001
        return [f"UNREADABLE: {exc}"]
    rgb = _to_float(_fit_long_edge(_open_rgb(src), WORK_LONG_EDGE))
    border = _border_pixels(rgb)
    bg = np.median(border, axis=0)
    uniform = float((np.sqrt(((border - bg) ** 2).sum(axis=-1)) < 0.06).mean())
    has_alpha = src.mode in ("RGBA", "LA") and src.getextrema()[-1][0] < 250
    if not has_alpha and uniform < bg_uniform_min:
        warnings.append(
            f"BACKGROUND_NOT_CLEAN: only {uniform * 100:.0f}% of border pixels match the "
            "plate color; the image likely contains scene context instead of an isolated object"
        )
    mask = extract_silhouette(src)
    stats = silhouette_stats(mask)
    if stats["empty"]:
        warnings.append("SUBJECT_MISSING: no foreground subject detected")
        return warnings
    if not multi_panel and stats["touches_border"]:
        warnings.append("SUBJECT_CROPPED: subject touches the frame edge; regenerate with margin")
    if stats["fill_frac"] < min_fill:
        warnings.append(f"SUBJECT_TOO_SMALL: fills {stats['fill_frac'] * 100:.1f}% of the canvas")
    if stats["fill_frac"] > max_fill:
        warnings.append(f"SUBJECT_FULL_BLEED: fills {stats['fill_frac'] * 100:.1f}% of the canvas")
    if view and dims and not multi_panel:
        warnings.extend(check_silhouette_aspect(src, dims, view, tol_ratio=aspect_tol))
    return warnings


# --------------------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------------------


def _parse_grid(text: str) -> tuple[int, int]:
    try:
        r, c = (int(v) for v in text.lower().split("x"))
    except ValueError as exc:
        raise argparse.ArgumentTypeError("grid must look like 3x3") from exc
    if not (1 <= r <= 8 and 1 <= c <= 8):
        raise argparse.ArgumentTypeError("grid rows/cols must be within 1..8")
    return r, c


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m tools.fidelity",
        description="Quantitative reference-vs-render likeness checks (Gate 2/3/4).",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_cmp = sub.add_parser("compare", help="Full-frame ref vs render fidelity report.")
    p_cmp.add_argument("ref", type=Path)
    p_cmp.add_argument("render", type=Path)
    p_cmp.add_argument("--grid", type=_parse_grid, default=(3, 3), help="Region grid, e.g. 3x3.")
    p_cmp.add_argument("--heatmap", type=Path, default=None, help="Write ΔE heatmap sheet PNG.")
    p_cmp.add_argument("--json", type=Path, default=None, help="Write JSON report.")
    p_cmp.add_argument("--strict", action="store_true", help="Exit 1 when any issue is found.")

    p_sil = sub.add_parser("silhouette", help="Gate 3 clay/ortho silhouette IoU + aspect check.")
    p_sil.add_argument("ref", type=Path, help="Reference view (e.g. refs/assets/<id>/views/...).")
    p_sil.add_argument("render", type=Path, help="Clay render of the same view.")
    p_sil.add_argument("--view", choices=sorted(_VIEW_AXES), default=None)
    p_sil.add_argument(
        "--dims",
        type=float,
        nargs=3,
        metavar=("WIDTH_X", "DEPTH_Y", "HEIGHT_Z"),
        default=None,
        help="Manifest dimensions_m used for the aspect check (requires --view).",
    )
    p_sil.add_argument("--min-iou", type=float, default=0.75)
    p_sil.add_argument("--strict", action="store_true")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entrypoint for `tools.fidelity`."""
    args = _build_parser().parse_args(argv)

    if args.command == "compare":
        report = compare_fidelity(args.ref, args.render, grid=args.grid, strict=args.strict)
        m = report["metrics"]
        tag = "PASS" if not report["issues"] else ("FAIL" if args.strict else "WARN")
        print(
            f"[FIDELITY] {tag} | score={report['score']} edgeF1={m['edge']['f1']:.2f} "
            f"gradeΔE={m['global_shift_delta_e']:.1f} maxLocalΔE={m['max_local_delta_e']:.1f}"
            f"@{m['worst_region']} squint_r={m['value']['correlation']:.2f}"
        )
        for iss in report["issues"]:
            print(f"  [{'FAIL' if args.strict else 'WARN'}] {iss}", file=sys.stderr)
        if args.heatmap is not None:
            create_fidelity_heatmap(args.ref, args.render, report, args.heatmap)
            print(f"  heatmap -> {args.heatmap}")
        if args.json is not None:
            args.json.parent.mkdir(parents=True, exist_ok=True)
            args.json.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", "utf-8")
        return 0 if report["passed"] else 1

    if args.command == "silhouette":
        res = silhouette_iou(args.ref, args.render)
        issues: list[str] = []
        if res["iou"] < args.min_iou:
            issues.append(f"SILHOUETTE_SHAPE_DRIFT: IoU={res['iou']:.2f} < {args.min_iou:.2f}")
        if args.dims is not None:
            if args.view is None:
                print("--dims requires --view", file=sys.stderr)
                return 2
            dims = dict(zip(("width_x", "depth_y", "height_z"), args.dims, strict=True))
            issues.extend(check_silhouette_aspect(args.render, dims, args.view))
        tag = "PASS" if not issues else ("FAIL" if args.strict else "WARN")
        print(f"[SILHOUETTE] {tag} | IoU={res['iou']:.2f}")
        for iss in issues:
            print(f"  [{'FAIL' if args.strict else 'WARN'}] {iss}", file=sys.stderr)
        return 1 if (args.strict and issues) else 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
