"""Element-level crop comparison for the shot loop (D6). Pure numpy, safe inside Blender.

The whole-frame scorecard (``shot_fidelity``) says *that* a frame is off; this module says
*which element* is off and *how*. For every ``shot_spec`` element it cuts the element out of
the reference (where it should be: ``region``) and out of the render (where it actually is:
the probe bbox), resamples both crops to the same box and compares four things:

* ``edges``  - correlation of blurred, orientation-split edge maps: is the element's line
               structure (outline, openings, mouldings) the same?
* ``orient`` - edge-orientation histogram overlap (8 bins, magnitude weighted): do its lines
               run the same way (a pitched roof vs a flat parapet, slats vs panels)?
* ``detail`` - render / reference edge-energy ratio inside the crop, divided by the same
               ratio over the whole frame: is this element as busy as the rest of the frame
               is? ``< 1`` is the box-world symptom (a plank wall rendered as one slab).
               Relative, because a hazy or low-contrast render lowers every crop alike (the
               whole-frame ``detail`` score already judges that); ``detail_abs`` keeps the raw
               ratio for the report.
* ``color``  - (lookdev only) median CIELAB delta-E inside the crop, mapped to 0..1.

Comparing the reference *region* with the render *bbox* separates "it looks wrong" from "it
is in the wrong place" - placement is already scored by ``evaluate_elements``.

The failing metrics pick the fix: ``detail`` -> add structure parts (first: a crop without
edges cannot be judged for shape), else ``edges``/``orient`` -> rework the element's shape in
the asset loop, ``color`` -> albedo / material. Shape fixes wait until framing passes.
"""

from __future__ import annotations

from typing import Any

import numpy as np

from blender_lib.shot_fidelity import (
    _EPS,
    _edge_energy,
    _gauss_like,
    _luma,
    _orientation_channels,
    _sobel,
    _srgb_to_lab,
    resize_area,
)

CROP_SIZE = 64
CROP_PAD = 0.01
# Elements smaller than this share of the frame (either crop) are too small to judge.
MIN_CROP_AREA = 0.002
ORIENT_BINS = 8

# Pass lines per metric, calibrated on the 93 regioned elements of the three scenes' refs
# (2026-12): a ref crop vs a blurred, brightened, 0.6%-shifted copy scores edges p5 0.50 /
# p50 0.93, orient p5 0.93, detail p5 0.84; crops of two *different* elements score edges
# p95 0.34 / p50 0.07 and orient p50 0.85. ``orient`` is the weaker signal (any facade is
# mostly verticals and horizontals), so it only flags clear direction changes. ``detail``
# follows the frame scorer: clay has no texture edges, so its line is lower.
ELEMENT_LINES: dict[str, float] = {"edges": 0.40, "orient": 0.85, "detail": 0.6, "color": 0.6}
DETAIL_LINE = {"clay": 0.45, "lookdev": 0.6}
DETAIL_CAP = 1.5
COLOR_DE_SCALE = 30.0

METRIC_FIX = {
    "edges": "element_shape",
    "orient": "element_shape",
    "detail": "element_detail",
    "color": "element_color",
}


def _crop(img: np.ndarray, box: list[float], pad: float = CROP_PAD) -> np.ndarray | None:
    """Crop normalised ``[x0, y0, x1, y1]`` (top-left origin) with padding; None if empty."""
    h, w = img.shape[:2]
    x0 = int(np.floor(max(0.0, box[0] - pad) * w))
    y0 = int(np.floor(max(0.0, box[1] - pad) * h))
    x1 = int(np.ceil(min(1.0, box[2] + pad) * w))
    y1 = int(np.ceil(min(1.0, box[3] + pad) * h))
    if x1 - x0 < 4 or y1 - y0 < 4:
        return None
    return img[y0:y1, x0:x1]


def _box_area(box: list[float]) -> float:
    return max(0.0, box[2] - box[0]) * max(0.0, box[3] - box[1])


def _corr(a: np.ndarray, b: np.ndarray) -> float:
    a = a.ravel() - a.mean()
    b = b.ravel() - b.mean()
    den = float(np.sqrt((a * a).sum() * (b * b).sum()))
    return float((a * b).sum() / den) if den > _EPS else 0.0


def _log_luma(rgb: np.ndarray) -> np.ndarray:
    return np.log2(_luma(rgb) + 0.01)


def _edge_channels(rgb: np.ndarray) -> np.ndarray:
    """Direction-split edge maps normalised by their overall mean (texture-contrast invariant,
    so a clay crop with the right geometry still matches a textured reference crop). Not per
    channel: a crop of pure verticals has empty diagonal channels whose noise would dominate."""
    ch = _orientation_channels(_gauss_like(_log_luma(rgb), 1), radius=2)
    return ch / max(float(ch.mean()), _EPS)


def orientation_histogram(rgb: np.ndarray, bins: int = ORIENT_BINS) -> np.ndarray:
    """Magnitude-weighted histogram of edge orientation (0..pi), normalised to sum 1."""
    gx, gy = _sobel(_log_luma(rgb))
    mag = np.hypot(gx, gy)
    ang = np.mod(np.arctan2(gy, gx), np.pi)
    idx = np.minimum((ang / np.pi * bins).astype(int), bins - 1)
    hist = np.bincount(idx.ravel(), weights=mag.ravel(), minlength=bins).astype(float)
    total = hist.sum()
    return hist / total if total > _EPS else np.full(bins, 1.0 / bins)


def compare_crops(
    ref: np.ndarray, ren: np.ndarray, *, mode: str = "clay", frame_ratio: float = 1.0
) -> dict[str, float]:
    """Metrics for two crops of the same element (any sizes; both resampled to one box).
    ``frame_ratio`` = render / reference edge energy over the whole frame (see ``detail``)."""
    h = w = CROP_SIZE
    ar = ref.shape[1] / max(ref.shape[0], 1)
    if ar >= 1:
        h = max(16, int(round(CROP_SIZE / ar)))
    else:
        w = max(16, int(round(CROP_SIZE * ar)))
    a = resize_area(ref, h, w)
    b = resize_area(ren, h, w)
    edges = max(0.0, _corr(_edge_channels(a), _edge_channels(b)))
    ha, hb = orientation_histogram(a), orientation_histogram(b)
    orient = float(1.0 - 0.5 * np.abs(ha - hb).sum())
    ea, eb = float(_edge_energy(a).mean()), float(_edge_energy(b).mean())
    raw = eb / ea if ea > _EPS else 1.0
    detail = min(DETAIL_CAP, raw / max(frame_ratio, _EPS))
    out = {
        "edges": round(edges, 4),
        "orient": round(orient, 4),
        "detail": round(detail, 4),
        "detail_abs": round(min(DETAIL_CAP, raw), 4),
    }
    if mode == "lookdev":
        la, lb = _srgb_to_lab(a), _srgb_to_lab(b).copy()
        lb[..., 0] += float(np.median(la[..., 0]) - np.median(lb[..., 0]))  # exposure = tone
        de = np.linalg.norm(la - lb, axis=-1)
        out["color"] = round(max(0.0, 1.0 - float(np.median(de)) / COLOR_DE_SCALE), 4)
    return out


def _fix_kind(failing: list[str]) -> str | None:
    """Missing detail comes first: a crop with no edges cannot be compared for shape (its
    ``edges`` correlation is ~0 whatever the outline), so that is a detail fix."""
    if not failing:
        return None
    return METRIC_FIX["detail" if "detail" in failing else failing[0]]


def compare_elements(
    ref: np.ndarray,
    render: np.ndarray,
    shot_spec: dict[str, Any],
    element_results: list[dict[str, Any]],
    *,
    mode: str = "clay",
    lines: dict[str, float] | None = None,
) -> list[dict[str, Any]]:
    """One row per comparable element: metrics, failing metrics (worst first) and the fix kind.

    ``element_results`` are ``evaluate_elements`` rows (they carry the probe bbox). Only
    elements that are on screen where they belong (``ok`` / ``too_few``) with a ``region`` in
    the spec are compared; the rest already have a stronger fix that comes first (missing,
    proxy, occluded, misplaced: move it into place, then judge its shape).
    """
    lines = {**ELEMENT_LINES, "detail": DETAIL_LINE.get(mode, 0.6), **(lines or {})}
    ea, eb = float(_edge_energy(ref).mean()), float(_edge_energy(render).mean())
    frame_ratio = eb / ea if ea > _EPS else 1.0
    spec_els = {e["id"]: e for e in shot_spec.get("elements", [])}
    rows = []
    for rec in element_results:
        spec = spec_els.get(rec["id"], {})
        region, box = spec.get("region"), rec.get("bbox")
        if rec.get("status") not in ("ok", "too_few") or not region or not box:
            continue
        if min(_box_area(region), _box_area(box)) < MIN_CROP_AREA:
            continue
        a, b = _crop(ref, region), _crop(render, box)
        if a is None or b is None:
            continue
        m = compare_crops(a, b, mode=mode, frame_ratio=frame_ratio)
        failing = sorted(
            (k for k in lines if k in m and m[k] < lines[k]),
            key=lambda k: m[k] / max(lines[k], _EPS),
        )
        rows.append(
            {
                "id": rec["id"],
                "priority": rec.get("priority", "P1"),
                "assets": list(rec.get("assets", [])),
                "metrics": m,
                "failing": failing,
                "fix_kind": _fix_kind(failing),
                "ref_box": [round(v, 4) for v in region],
                "render_box": [round(v, 4) for v in box],
            }
        )
    return rows


def element_score(rows: list[dict[str, Any]]) -> float | None:
    """Priority-weighted share of compared elements with no failing metric."""
    if not rows:
        return None
    weights = {"P0": 3.0, "P1": 2.0, "P2": 1.0}
    den = sum(weights.get(r["priority"], 1.0) for r in rows)
    num = sum(weights.get(r["priority"], 1.0) for r in rows if not r["failing"])
    return round(num / den, 4)
