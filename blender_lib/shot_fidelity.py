"""Shot fidelity scorecard: how close is a render to its reference frame, and what to fix next.

Pure numpy (no PIL, no bpy) so it runs inside Blender's bundled Python and in the regular
toolchain. Inputs are display-referred sRGB arrays in ``[0, 1]`` with shape ``(H, W, 3)``.

The scorecard answers four questions per camera, each with a 0..1 sub-score:

* ``layout``    – (lookdev only) does the big value pattern (squint view) line up? In clay
                  mode it is reported as ``layout_info`` but not scored: clay has no albedo,
                  so dark wood / bright plaster invert (Cam_01 clay -0.41 vs final +0.40 raw
                  correlation from the same camera). Catches wrong camera,
                  missing masses, a different building silhouette.
* ``structure`` – do the dominant lines sit in the same place and run the same way?
                  (correlation of blurred edge maps split into 4 orientation channels).
                  Catches perspective / framing drift and a different building outline.
* ``detail``    – where the reference is busy (mouldings, clutter, foliage), is the render
                  busy too? Flat cells are the "block world" symptom; they are mapped back to
                  the elements that cover them so the fix list names assets, not pixels.
* ``elements``  – are the required P0/P1/P2 elements of ``camera.shot_spec`` visible and in
                  the right part of the frame (needs a probe from ``tools/blender_shot_probe.py``)?

In ``lookdev`` mode two more apply: ``tone`` (``tone_stats.compare_lighting_stats``) and
``color`` (per-cell CIELAB ΔE). ``clay`` mode skips them because clay has no albedo.

``score_shot`` also returns a ranked, deduplicated fix list. The order is the order in which
fixes pay off: missing assets / elements first (nothing else matters if the porch is absent),
then framing, then detail deficits, then light, then colour. A low structure score is blamed on
the camera (``framing``) only when the camera is measurably off (``camera_check`` from the
``camera_match`` points, or a shift/zoom search that clearly helps); otherwise it becomes a
``structure_mismatch`` fix naming the worst grid cells and the assets that cover them.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np

from blender_lib.tone_stats import compare_lighting_stats, tone_stats

ANALYSIS_WIDTH = 256
# Element crops (D6) need more pixels than the whole-frame grid: a 5%-wide element is 13 px at
# 256 but 38 px here.
ELEMENT_ANALYSIS_WIDTH = 768
GRID_COLS = 8
_EPS = 1e-6

PRIORITY_WEIGHTS = {"P0": 3.0, "P1": 2.0, "P2": 1.0}
# Visible share of the frame (0..1) under which an element counts as absent.
DEFAULT_MIN_VISIBLE = {"P0": 0.004, "P1": 0.0008, "P2": 0.0003}

SUBSCORE_WEIGHTS = {
    "layout": 0.18,
    "structure": 0.17,
    "detail": 0.20,
    "elements": 0.15,
    "match": 0.25,
    "tone": 0.10,
    "color": 0.05,
}

# v1 calibration (vintage_old_school, see docs/REPLICATION_LOOP.md §Calibration): a reference
# vs. a cropped/rescaled/brightened copy of itself scores layout >= 0.96, structure >= 0.85;
# the shipped v10 finals score layout 0.11-0.43, structure 0.08-0.11; unrelated refs score
# structure <= 0.07. v2 (2026-12) raises every line so "roughly the same blocks in roughly the
# right place" no longer passes; the same-image ceiling (0.94-0.96 overall) still leaves room.
# ``element_match`` is the weighted share of elements whose crop matches the reference's (see
# element_compare). ``elements`` only says "the right thing is in the right place": without this
# line hillside Cam_01 passed ``primary`` at overall 0.818 with 1 of 11 elements matching.
# ``p2_ok_rate`` is the share of P2 elements whose status is ``ok`` (P0/P1 must all be ok).
DEFAULT_ACCEPTANCE: dict[str, dict[str, float]] = {
    "clay": {
        "structure": 0.50,
        "detail": 0.70,
        "overall": 0.75,
        "p2_ok_rate": 0.80,
        "element_match": 0.75,
    },
    "lookdev": {
        "layout": 0.80,
        "structure": 0.60,
        "detail": 0.80,
        "color": 0.70,
        "overall": 0.82,
        "p2_ok_rate": 0.80,
        "element_match": 0.80,
    },
}

# Sub-scores that count towards ``overall`` / acceptance in each mode (see module docstring).
MODE_SUBSCORES = {
    "clay": ("structure", "detail", "elements", "match"),
    "lookdev": ("layout", "structure", "detail", "elements", "match", "tone", "color"),
}

# --------------------------------------------------------------------------- stages (P5)
# A shot is built like a real modelling job: each stage has its own pass line and only the
# fixes that belong to it, so a blockout is not failed for missing mouldings and a material
# pass is not failed for light that has not been set yet. Clay has no albedo, so ``layout``
# is never scored before the lookdev stages; the blockout therefore gates on line structure
# plus every P0 element present (an untouched proxy box counts).
STAGES = ("blockout", "primary", "secondary", "tertiary", "material", "light")
STAGE_MODE = {
    "blockout": "clay",
    "primary": "clay",
    "secondary": "clay",
    "tertiary": "clay",
    "material": "lookdev",
    "light": "lookdev",
}
STAGE_ACCEPTANCE: dict[str, dict[str, float]] = {
    "blockout": {"structure": 0.30},
    "primary": {"structure": 0.40, "element_match": 0.40},
    "secondary": {"structure": 0.45, "detail": 0.55, "element_match": 0.55},
    "tertiary": dict(DEFAULT_ACCEPTANCE["clay"]),
    "material": {"color": 0.70, "detail": 0.80, "element_match": 0.75},
    "light": dict(DEFAULT_ACCEPTANCE["lookdev"]),
}
# Stages where every P0 element must match its reference crop: the main things in the picture
# cannot be outvoted by props that happen to match.
P0_MATCH_STAGES = ("tertiary", "material", "light")
# Stages whose defaults are the full mode lines: ``shot_spec.acceptance[<mode>]`` applies too.
_STAGE_INHERITS_MODE = {"tertiary": "clay", "light": "lookdev"}
_LATE_FIXES = (
    "detail_deficit",
    "detail_deficit_unassigned",
    "element_detail",
    "element_color",
    "lighting",
    "color",
)
STAGE_RULES: dict[str, dict[str, Any]] = {
    "blockout": {
        "blocking_priorities": ("P0",),
        "ok_statuses": ("ok", "blockout_proxy"),
        "drop_fixes": ("element_blockout_proxy", "element_shape", *_LATE_FIXES),
        "tone_gate": False,
    },
    "primary": {
        "blocking_priorities": ("P0", "P1"),
        "ok_statuses": ("ok",),
        # Elements must match from here on, so an element too plain to match stays on the list.
        "drop_fixes": tuple(k for k in _LATE_FIXES if k != "element_detail"),
        "tone_gate": False,
    },
    "secondary": {
        "blocking_priorities": ("P0", "P1"),
        "ok_statuses": ("ok",),
        "drop_fixes": ("lighting", "color", "element_color"),
        "tone_gate": False,
    },
    "tertiary": {
        "blocking_priorities": ("P0", "P1"),
        "ok_statuses": ("ok",),
        "drop_fixes": ("lighting", "color", "element_color"),
        "tone_gate": False,
    },
    "material": {
        "blocking_priorities": ("P0", "P1"),
        "ok_statuses": ("ok",),
        "drop_fixes": ("lighting",),
        "tone_gate": False,
    },
    "light": {
        "blocking_priorities": ("P0", "P1"),
        "ok_statuses": ("ok",),
        "drop_fixes": (),
        "tone_gate": True,
    },
}


def next_stage(stage: str) -> str | None:
    """The stage after ``stage`` (``None`` after ``light``)."""
    i = STAGES.index(stage)
    return STAGES[i + 1] if i + 1 < len(STAGES) else None


def stage_acceptance(stage: str, shot_spec: dict[str, Any] | None = None) -> dict[str, float]:
    """Stage defaults, then ``acceptance[<mode>]`` (tertiary/light only), then ``[<stage>]``."""
    if stage not in STAGE_ACCEPTANCE:
        raise ValueError(f"stage must be one of {list(STAGES)}, got {stage!r}")
    spec_acc = (shot_spec or {}).get("acceptance") or {}
    acc = dict(STAGE_ACCEPTANCE[stage])
    inherit = _STAGE_INHERITS_MODE.get(stage)
    if inherit:
        acc.update(spec_acc.get(inherit, {}))
    acc.update(spec_acc.get(stage, {}))
    return acc


# A reference cell counts as "detailed" above this quantile of reference cell energy, and as
# a deficit when the render reaches less than this share of it.
DETAIL_REF_QUANTILE = 0.5
DETAIL_DEFICIT_RATIO = {"clay": 0.45, "lookdev": 0.6}


# --------------------------------------------------------------------------- image helpers


def _as_rgb(arr: np.ndarray) -> np.ndarray:
    a = np.asarray(arr, dtype=np.float32)
    if a.ndim != 3 or a.shape[2] < 3:
        raise ValueError(f"Expected (H, W, 3) array, got shape {a.shape}")
    if a.max() > 1.5:  # 8-bit input
        a = a / 255.0
    return np.clip(a[..., :3], 0.0, 1.0)


def resize_area(arr: np.ndarray, out_h: int, out_w: int) -> np.ndarray:
    """Area-average resize (downsampling) / nearest (upsampling) without PIL."""
    h, w = arr.shape[:2]
    ys = np.linspace(0, h, out_h + 1)
    xs = np.linspace(0, w, out_w + 1)
    # Integral image makes every output pixel an exact box average of its source footprint.
    integ = np.zeros((h + 1, w + 1) + arr.shape[2:], dtype=np.float64)
    integ[1:, 1:] = np.cumsum(np.cumsum(arr, axis=0), axis=1)
    y0 = np.floor(ys[:-1]).astype(int)
    y1 = np.maximum(np.ceil(ys[1:]).astype(int), y0 + 1)
    x0 = np.floor(xs[:-1]).astype(int)
    x1 = np.maximum(np.ceil(xs[1:]).astype(int), x0 + 1)
    y1, x1 = np.minimum(y1, h), np.minimum(x1, w)
    tot = (
        integ[y1][:, x1] - integ[y0][:, x1] - integ[y1][:, x0] + integ[y0][:, x0]
    )  # (out_h, out_w, ...)
    area = ((y1 - y0)[:, None] * (x1 - x0)[None, :]).astype(np.float64)
    if tot.ndim == 3:
        area = area[..., None]
    return (tot / area).astype(np.float32)


def _luma(rgb: np.ndarray) -> np.ndarray:
    return rgb @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)


def _box_blur(img: np.ndarray, radius: int) -> np.ndarray:
    if radius <= 0:
        return img
    k = 2 * radius + 1
    pad = np.pad(img, radius, mode="edge")
    c = np.cumsum(np.cumsum(np.pad(pad, ((1, 0), (1, 0))), axis=0), axis=1)
    return ((c[k:, k:] - c[:-k, k:] - c[k:, :-k] + c[:-k, :-k]) / (k * k)).astype(np.float32)


def _gauss_like(img: np.ndarray, radius: int) -> np.ndarray:
    """Three stacked box blurs ≈ Gaussian with sigma ≈ radius."""
    out = img
    for _ in range(3):
        out = _box_blur(out, max(1, radius // 2))
    return out


def _sobel(img: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    p = np.pad(img, 1, mode="edge")
    gx = (
        (p[:-2, 2:] + 2 * p[1:-1, 2:] + p[2:, 2:]) - (p[:-2, :-2] + 2 * p[1:-1, :-2] + p[2:, :-2])
    ) / 8.0
    gy = (
        (p[2:, :-2] + 2 * p[2:, 1:-1] + p[2:, 2:]) - (p[:-2, :-2] + 2 * p[:-2, 1:-1] + p[:-2, 2:])
    ) / 8.0
    return gx.astype(np.float32), gy.astype(np.float32)


def _srgb_to_lab(rgb: np.ndarray) -> np.ndarray:
    lin = np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)
    m = np.array(
        [[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]],
        dtype=np.float32,
    )
    xyz = lin @ m.T / np.array([0.95047, 1.0, 1.08883], dtype=np.float32)
    f = np.where(xyz > 0.008856, np.cbrt(xyz), 7.787 * xyz + 16.0 / 116.0)
    return np.stack(
        [
            116.0 * f[..., 1] - 16.0,
            500.0 * (f[..., 0] - f[..., 1]),
            200.0 * (f[..., 1] - f[..., 2]),
        ],
        axis=-1,
    )


def grid_shape(aspect_w_over_h: float, cols: int = GRID_COLS) -> tuple[int, int]:
    rows = max(2, int(round(cols / max(aspect_w_over_h, 0.2))))
    return rows, cols


def _cell_slices(h: int, w: int, rows: int, cols: int):
    ys = np.linspace(0, h, rows + 1).astype(int)
    xs = np.linspace(0, w, cols + 1).astype(int)
    for r in range(rows):
        for c in range(cols):
            yield r, c, slice(ys[r], ys[r + 1]), slice(xs[c], xs[c + 1])


def prepare_pair(ref: np.ndarray, render: np.ndarray, width: int = ANALYSIS_WIDTH):
    """Resize both frames to the reference aspect at ``width`` px. Returns (ref, render, info)."""
    ref_a, ren_a = _as_rgb(ref), _as_rgb(render)
    rh, rw = ref_a.shape[:2]
    nh, nw = ren_a.shape[:2]
    ref_aspect, ren_aspect = rw / rh, nw / nh
    out_h = max(8, int(round(width / ref_aspect)))
    info = {
        "ref_size": [rw, rh],
        "render_size": [nw, nh],
        "aspect_mismatch": abs(ref_aspect - ren_aspect) / ref_aspect > 0.03,
        "analysis_size": [width, out_h],
    }
    return resize_area(ref_a, out_h, width), resize_area(ren_a, out_h, width), info


# --------------------------------------------------------------------------- sub-scores


def layout_similarity(ref: np.ndarray, render: np.ndarray) -> float:
    """Pearson correlation of heavily blurred (squint) log-luminance, clamped to 0..1."""
    w = ref.shape[1]
    radius = max(2, w // 32)
    a = _gauss_like(np.log2(_luma(ref) + 0.01), radius).ravel()
    b = _gauss_like(np.log2(_luma(render) + 0.01), radius).ravel()
    a, b = a - a.mean(), b - b.mean()
    den = float(np.sqrt((a * a).sum() * (b * b).sum()))
    if den < _EPS:
        return 0.0
    return max(0.0, float((a * b).sum() / den))


def _orientation_channels(lum: np.ndarray, bins: int = 4, radius: int = 4) -> np.ndarray:
    """Blurred edge-magnitude maps split by line direction (0/45/90/135 deg, soft binning)."""
    gx, gy = _sobel(lum)
    mag = np.hypot(gx, gy)
    ang = np.arctan2(gy, gx) % math.pi
    chans = []
    for k in range(bins):
        centre = k * math.pi / bins
        d = np.abs(((ang - centre + math.pi / 2) % math.pi) - math.pi / 2)
        w = np.clip(1.0 - d / (math.pi / bins), 0.0, 1.0)
        chans.append(_gauss_like(mag * w, radius))
    return np.stack(chans, axis=0)


def _structure_channels(rgb: np.ndarray) -> np.ndarray:
    """Direction-split edge maps, each normalised by its own mean (see structure_similarity)."""
    radius = max(2, rgb.shape[1] // 64)
    ch = _orientation_channels(_gauss_like(np.log2(_luma(rgb) + 0.01), 1), radius=radius)
    return ch / np.maximum(ch.mean(axis=(1, 2), keepdims=True), _EPS)


def _corr(a: np.ndarray, b: np.ndarray) -> float:
    a, b = a.ravel() - a.mean(), b.ravel() - b.mean()
    den = float(np.sqrt((a * a).sum() * (b * b).sum()))
    return 0.0 if den < _EPS else float((a * b).sum() / den)


def structure_similarity(ref: np.ndarray, render: np.ndarray, cols: int = GRID_COLS) -> dict:
    """Do lines of each direction sit in the same places? (perspective, framing, silhouettes)

    Pearson correlation of blurred, direction-split edge maps, overall and per grid cell.
    Normalising each channel by its own mean makes it insensitive to texture contrast, so a
    clay render with the right geometry still matches a textured reference.
    """
    h, w = ref.shape[:2]
    rows, cols = grid_shape(w / h, cols)
    ca, cb = _structure_channels(ref), _structure_channels(render)
    cells = np.zeros((rows, cols), dtype=np.float32)
    for r, c, ys, xs in _cell_slices(h, w, rows, cols):
        cells[r, c] = max(0.0, _corr(ca[:, ys, xs], cb[:, ys, xs]))
    score = max(0.0, _corr(ca, cb))
    return {"score": round(score, 4), "cells": cells.round(3).tolist()}


# Framing search: shift / zoom the render's structure maps over this grid and see how much
# the structure score can gain. A wrong camera (aim, lens, height) moves whole groups of lines
# together, so re-framing the render recovers most of the gap; wrong geometry does not.
# Calibration (2026-12): the synthetic scene tilted by 6% gains 0.86 (0.11 -> 0.97);
# hillside Cam_01 iter 7 (camera_match rms 4.7 px, geometry still off) gains 0.081 at best.
FRAMING_SHIFTS = tuple(round(0.02 * k, 2) for k in range(-4, 5))  # share of width / height
FRAMING_ZOOMS = (0.86, 0.93, 1.0, 1.08, 1.17)
FRAMING_MIN_GAIN = 0.10  # absolute structure gain that counts as "the camera is off"
FRAMING_MIN_RATIO = 1.3  # ... and the re-framed score must also be this much higher
FRAMING_MIN_OVERLAP = 0.6  # ignore framings that leave less of the frame than this
# Reprojection error (px, at the camera's own resolution) of shot_spec.camera_match points
# through the configured camera above which the camera counts as off (tools/replicate.py
# refuses to write solves above the same line).
CAMERA_OFF_RMS_PX = 12.0
# structure_mismatch evidence: grid cells under this correlation, worst first, at most this many.
STRUCTURE_CELL_POOR = 0.25
STRUCTURE_WORST_CELLS = 6
STRUCTURE_MAX_ELEMENTS = 3  # elements named by one structure_mismatch fix


def framing_search(ref: np.ndarray, render: np.ndarray) -> dict[str, float]:
    """Best structure score over small shifts / zooms of ``render`` (analysis-size arrays).

    Returns ``{identity, best, gain, dx, dy, zoom}``: ``dx`` / ``dy`` are how far the render's
    content must move (share of frame width / height, + = right / down) and ``zoom`` how much
    it must grow to line up best. Only the overlap of the two frames is compared; the search
    runs coarse-to-fine (every other grid step, then the full grid around the best hit).
    """
    # The maps are blurred by ~w/64 px, so half resolution loses nothing the search needs.
    ca = _structure_channels(ref)[:, ::2, ::2]
    cb = _structure_channels(render)[:, ::2, ::2]
    _, h, w = ca.shape
    cy, cx = (h - 1) / 2.0, (w - 1) / 2.0
    zoomed: dict[float, tuple[np.ndarray, tuple[int, int, int, int]]] = {}
    seen: dict[tuple[float, float, float], float] = {}

    def at(zoom: float, dx: float, dy: float) -> float:
        key = (zoom, dx, dy)
        if key in seen:
            return seen[key]
        if zoom not in zoomed:
            # Zoom once (nearest sample about the centre); shifts are then plain slices.
            ys = np.rint(cy + (np.arange(h) - cy) / zoom).astype(np.int64)
            xs = np.rint(cx + (np.arange(w) - cx) / zoom).astype(np.int64)
            vy, vx = np.nonzero((ys >= 0) & (ys < h))[0], np.nonzero((xs >= 0) & (xs < w))[0]
            zb = cb[:, np.clip(ys, 0, h - 1)][:, :, np.clip(xs, 0, w - 1)]
            zoomed[zoom] = (zb, (int(vy[0]), int(vy[-1]) + 1, int(vx[0]), int(vx[-1]) + 1))
        zb, (zy0, zy1, zx0, zx1) = zoomed[zoom]
        sy, sx = int(round(dy * h)), int(round(dx * w))
        y0, y1 = max(0, zy0 + sy), min(h, zy1 + sy)
        x0, x1 = max(0, zx0 + sx), min(w, zx1 + sx)
        if (y1 - y0) * (x1 - x0) < FRAMING_MIN_OVERLAP * h * w:
            score = -1.0
        else:
            a = ca[:, y0:y1, x0:x1]
            b = zb[:, y0 - sy : y1 - sy, x0 - sx : x1 - sx]
            score = max(0.0, _corr(a, b))
        seen[key] = score
        return score

    # Coarse pass on every other grid step, then the full grid around the best coarse hit.
    coarse = [
        (z, dx, dy)
        for z in FRAMING_ZOOMS[::2]
        for dy in FRAMING_SHIFTS[::2]
        for dx in FRAMING_SHIFTS[::2]
    ]
    bz, bx, by = max(coarse, key=lambda k: at(*k))
    zi, xi, yi = FRAMING_ZOOMS.index(bz), FRAMING_SHIFTS.index(bx), FRAMING_SHIFTS.index(by)
    near = [
        (FRAMING_ZOOMS[i], FRAMING_SHIFTS[j], FRAMING_SHIFTS[k])
        for i in range(max(0, zi - 1), min(len(FRAMING_ZOOMS), zi + 2))
        for j in range(max(0, xi - 1), min(len(FRAMING_SHIFTS), xi + 2))
        for k in range(max(0, yi - 1), min(len(FRAMING_SHIFTS), yi + 2))
    ]
    best = max(near + [(bz, bx, by)], key=lambda k: at(*k))
    out = {
        "identity": at(1.0, 0.0, 0.0),
        "best": at(*best),
        "gain": 0.0,
        "dx": best[1],
        "dy": best[2],
        "zoom": best[0],
    }
    out["gain"] = out["best"] - out["identity"]
    return {k: round(float(v), 4) for k, v in out.items()}


def framing_verdict(
    search: dict[str, float] | None, camera_check: dict[str, Any] | None
) -> dict[str, Any]:
    """Is a low structure score the camera's fault? ``{off, reason}``.

    ``camera_check`` (``{"current_rms_px", "fit_rms_px"}`` from ``tools/replicate.py``) wins
    when present: the annotated points are a direct measurement of the camera. Otherwise the
    framing search decides: the camera is off only if re-framing the render clearly helps.
    """
    if camera_check and camera_check.get("current_rms_px") is not None:
        cur = float(camera_check["current_rms_px"])
        return {
            "off": cur > CAMERA_OFF_RMS_PX,
            "reason": f"camera_match rms {cur:.1f}px (line {CAMERA_OFF_RMS_PX:.0f}px)",
        }
    if search:
        off = search["gain"] >= FRAMING_MIN_GAIN and search["best"] >= FRAMING_MIN_RATIO * max(
            search["identity"], _EPS
        )
        return {
            "off": bool(off),
            "reason": (
                f"re-framing {search['identity']:.3f}->{search['best']:.3f} "
                f"(dx={search['dx']:+.2f} dy={search['dy']:+.2f} zoom={search['zoom']:.2f})"
            ),
        }
    return {"off": True, "reason": "no camera check"}


def _edge_energy(rgb: np.ndarray) -> np.ndarray:
    gx, gy = _sobel(np.log2(_luma(rgb) + 0.01))
    return np.hypot(gx, gy)


def detail_coverage(
    ref: np.ndarray, render: np.ndarray, *, mode: str = "clay", cols: int = GRID_COLS
) -> dict:
    """Where the reference is busy, is the render busy too? Returns score + deficit cells."""
    h, w = ref.shape[:2]
    rows, cols = grid_shape(w / h, cols)
    ea, eb = _edge_energy(ref), _edge_energy(render)
    cell_ref = np.zeros((rows, cols), dtype=np.float32)
    cell_ren = np.zeros((rows, cols), dtype=np.float32)
    for r, c, ys, xs in _cell_slices(h, w, rows, cols):
        cell_ref[r, c] = float(ea[ys, xs].mean())
        cell_ren[r, c] = float(eb[ys, xs].mean())
    ratio = cell_ren / np.maximum(cell_ref, _EPS)
    busy = cell_ref >= np.quantile(cell_ref, DETAIL_REF_QUANTILE)
    limit = DETAIL_DEFICIT_RATIO.get(mode, 0.6)
    deficit = busy & (ratio < limit)
    # Partial credit: a cell at half the limit earns half.
    credit = np.clip(ratio / limit, 0.0, 1.0)
    score = float(credit[busy].mean()) if busy.any() else 1.0
    deficit_cells = [
        {
            "row": int(r),
            "col": int(c),
            "box": [c / cols, r / rows, (c + 1) / cols, (r + 1) / rows],
            "ratio": round(float(ratio[r, c]), 3),
        }
        for r, c in zip(*np.nonzero(deficit), strict=True)
    ]
    deficit_cells.sort(key=lambda d: d["ratio"])
    return {
        "score": round(score, 4),
        "grid": [rows, cols],
        "ratio_cells": ratio.round(3).tolist(),
        "deficit_cells": deficit_cells,
        "global_ratio": round(float(eb.mean() / max(ea.mean(), _EPS)), 3),
    }


def color_similarity(ref: np.ndarray, render: np.ndarray, cols: int = GRID_COLS) -> dict:
    h, w = ref.shape[:2]
    rows, cols = grid_shape(w / h, cols)
    la, lb = _srgb_to_lab(ref), _srgb_to_lab(render)
    # Exposure is judged by `tone`; colour compares hue/chroma layout, so drop the global L offset.
    lb = lb.copy()
    lb[..., 0] += float(np.median(la[..., 0]) - np.median(lb[..., 0]))
    des = []
    for _r, _c, ys, xs in _cell_slices(h, w, rows, cols):
        des.append(
            float(np.linalg.norm(la[ys, xs].mean(axis=(0, 1)) - lb[ys, xs].mean(axis=(0, 1))))
        )
    med = float(np.median(des))
    return {"score": round(max(0.0, 1.0 - med / 30.0), 4), "median_delta_e": round(med, 2)}


# --------------------------------------------------------------------------- elements


def _box_iou(a: list[float], b: list[float]) -> float:
    ix = max(0.0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    inter = ix * iy
    union = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / union if union > _EPS else 0.0


def _merge_boxes(boxes: list[list[float]]) -> list[float] | None:
    if not boxes:
        return None
    return [
        min(b[0] for b in boxes),
        min(b[1] for b in boxes),
        max(b[2] for b in boxes),
        max(b[3] for b in boxes),
    ]


def evaluate_elements(
    shot_spec: dict[str, Any],
    probe: dict[str, Any] | None,
    manifest_asset_ids: set[str] | None = None,
) -> dict[str, Any]:
    """Check each required element against the probe's per-asset visibility record."""
    elements = shot_spec.get("elements", [])
    probe_assets = (probe or {}).get("assets", {})
    results = []
    num = den = 0.0
    for el in elements:
        prio = el.get("priority", "P1")
        weight = PRIORITY_WEIGHTS.get(prio, 1.0)
        assets = list(el.get("assets", []))
        unknown = [
            a for a in assets if manifest_asset_ids is not None and a not in manifest_asset_ids
        ]
        rec: dict[str, Any] = {
            "id": el["id"],
            "priority": prio,
            "assets": assets,
            "label": el.get("label", el["id"]),
        }
        den += weight
        if not assets or (unknown and len(unknown) == len(assets)):
            rec.update(status="asset_missing", unknown_assets=unknown or ["<none listed>"])
            results.append(rec)
            continue
        if probe is None:
            rec["status"] = "unverified"
            results.append(rec)
            continue
        hits = [probe_assets[a] for a in assets if a in probe_assets]
        frac = float(sum(h.get("visible_fraction", 0.0) for h in hits))
        box = _merge_boxes([h["bbox"] for h in hits if h.get("bbox")])
        min_vis = float(el.get("min_visible", DEFAULT_MIN_VISIBLE.get(prio, 0.001)))
        rec["visible_fraction"] = round(frac, 5)
        rec["bbox"] = None if box is None else [round(v, 4) for v in box]
        if (
            hits
            and all(h.get("proxy") for h in hits if h.get("visible_fraction", 0) > 0)
            and (frac >= min_vis)
        ):
            rec["status"] = "blockout_proxy"
            results.append(rec)
            continue
        if frac < min_vis or box is None:
            in_frustum = any(h.get("in_frustum") for h in hits)
            rec["status"] = "occluded" if in_frustum else "missing"
            results.append(rec)
            continue
        rec["instances_visible"] = int(sum(h.get("instances_visible", 0) for h in hits))
        min_count = int(el.get("min_count", 0))
        if min_count and rec["instances_visible"] < min_count:
            rec["status"] = "too_few"
            rec["min_count"] = min_count
            num += weight * 0.7 * rec["instances_visible"] / min_count
            results.append(rec)
            continue
        credit = 0.7
        region = el.get("region")
        if region:
            iou = _box_iou(box, region)
            cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
            tol = float(el.get("region_tolerance", 0.08))
            centre_ok = (
                region[0] - tol <= cx <= region[2] + tol
                and region[1] - tol <= cy <= region[3] + tol
            )
            rec["region_iou"] = round(iou, 3)
            placed = centre_ok and iou >= float(el.get("min_iou", 0.25))
            rec["status"] = "ok" if placed else "misplaced"
            credit += 0.3 if placed else 0.3 * min(1.0, iou / 0.25) * 0.5
        else:
            rec["status"] = "ok"
            credit = 1.0
        num += weight * credit
        results.append(rec)

    verified = probe is not None
    score = num / den if (den > 0 and verified) else None
    blocking = [
        r["id"] for r in results if r["priority"] in ("P0", "P1") and r["status"] not in ("ok",)
    ]
    p2 = [r for r in results if r["priority"] == "P2"]
    p2_ok = [r for r in p2 if r["status"] == "ok"]
    p2_rate = (len(p2_ok) / len(p2)) if (p2 and verified) else None
    return {
        "score": None if score is None else round(score, 4),
        "elements": results,
        "blocking": blocking,
        "p2_ok_rate": None if p2_rate is None else round(p2_rate, 4),
        "p2_not_ok": [r["id"] for r in p2 if r["status"] != "ok"],
    }


# --------------------------------------------------------------------------- fix list


_STATUS_ORDER = {
    "asset_missing": 0,
    "blockout_proxy": 1,
    "missing": 2,
    "occluded": 3,
    "misplaced": 4,
    "too_few": 5,
    "unverified": 6,
}


def _box_area(b: list[float]) -> float:
    return max(0.0, b[2] - b[0]) * max(0.0, b[3] - b[1])


def _cell_owner(cell: list[float], boxes: dict[str, list[float]]) -> str | None:
    """The smallest element box holding the cell centre (else the smallest overlapping it)."""
    cx, cy = (cell[0] + cell[2]) / 2, (cell[1] + cell[3]) / 2
    inside = [k for k, b in boxes.items() if b[0] <= cx <= b[2] and b[1] <= cy <= b[3]]
    pool = inside or [k for k, b in boxes.items() if _box_iou(cell, b) > 0]
    return min(pool, key=lambda k: (_box_area(boxes[k]), k)) if pool else None


def _element_by_id(shot_spec: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {e["id"]: e for e in shot_spec.get("elements", [])}


def build_fix_list(
    shot_spec: dict[str, Any],
    sub: dict[str, Any],
    acceptance: dict[str, float],
    mode: str,
) -> list[dict[str, Any]]:
    fixes: list[dict[str, Any]] = []
    spec_els = _element_by_id(shot_spec)
    lay, stru = sub.get("layout"), sub.get("structure")
    structure_low = (lay is not None and lay < acceptance.get("layout", 0)) or (
        stru is not None and stru < acceptance.get("structure", 0)
    )
    # A low structure score blames the camera only when the camera is measurably off
    # (camera_match reprojection, or re-framing the render clearly helps); otherwise the lines
    # differ because the geometry does, and the fix names the cells and assets instead.
    verdict = sub.get("framing_verdict") or {"off": True, "reason": ""}
    gated = f"structure={stru}" + (f" layout={lay}" if "layout" in acceptance else "")
    framing_bad = structure_low and bool(verdict["off"])
    el_res = (sub.get("elements_detail") or {}).get("elements", [])
    probe_boxes = {
        r["id"]: r.get("bbox")
        for r in el_res
        if r.get("bbox") and r["status"] in ("ok", "misplaced")
    }

    def cell_elements(box: list[float]) -> list[str]:
        cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
        return [
            el_id
            for el_id, eb in probe_boxes.items()
            if _box_iou(box, eb) > 0 or (eb[0] <= cx <= eb[2] and eb[1] <= cy <= eb[3])
        ]

    for rec in sorted(
        el_res,
        key=lambda r: (r["priority"], _STATUS_ORDER.get(r["status"], 9)),
    ):
        st = rec["status"]
        if st == "ok":
            continue
        spec = spec_els.get(rec["id"], {})
        craft = spec.get("craft", [])
        if st == "asset_missing":
            action = (
                "清单里还没有这个元素对应的资产：先在 scene_manifest.json 增加资产（尺寸、"
                "SLOT_*、位置），再按 craft 要求建模"
            )
        elif st == "blockout_proxy":
            action = "资产还没建（画面里只有占位方块）：运行该资产的 build.py，按 craft 要求建模"
        elif st == "missing":
            action = "资产存在但不在画面内：检查摆放坐标/朝向，或机位是否与参考图一致"
        elif st == "occluded":
            action = "在视锥内但被遮挡：检查前景遮挡物、墙体穿插或摆放深度"
        elif st == "too_few":
            action = (
                f"画面里只看到 {rec.get('instances_visible')} 个，"
                f"参考图约 {rec.get('min_count')} 个："
                "在清单 instances 里补齐摆放（不是放大单个模型），保持参考图的排布密度与节奏"
            )
        elif st == "misplaced":
            action = (
                f"画面位置偏离参考区域（IoU={rec.get('region_iou')}）："
                "优先对齐机位（overlay 对比卡），其次微调资产坐标"
            )
        else:
            action = "缺少探针数据，先运行 tools/blender_shot_probe.py"
        fixes.append(
            {
                "kind": f"element_{st}",
                "priority": rec["priority"],
                "target": rec["assets"] or [rec["id"]],
                "element": rec["id"],
                "evidence": rec.get("label", rec["id"]),
                "action": action,
                "craft": craft,
            }
        )

    if framing_bad:
        fixes.append(
            {
                "kind": "framing",
                "priority": "P0",
                "target": ["camera"],
                "evidence": f"{gated}; {verdict['reason']}".rstrip("; "),
                "action": (
                    "构图/主线方向与参考不一致：先用 compare_sheet overlay 叠图核对机位、焦距、"
                    "目标点和地平线高度，再改模型。机位不对时其他分数都不可信"
                ),
                "metrics": sub.get("framing_search"),
            }
        )
    elif structure_low:
        cells = sub.get("structure_cells") or []
        rows = len(cells)
        cols = len(cells[0]) if rows else 0
        worst = sorted(
            (
                (float(v), r, c)
                for r, row in enumerate(cells)
                for c, v in enumerate(row)
                if v < STRUCTURE_CELL_POOR
            ),
        )[:STRUCTURE_WORST_CELLS]
        # Blame each bad cell on the smallest element covering it: frame-filling elements
        # (ground, forest backdrop) overlap every cell and would otherwise name everything.
        hit: dict[str, int] = {}
        for _v, r, c in worst:
            owner = _cell_owner([c / cols, r / rows, (c + 1) / cols, (r + 1) / rows], probe_boxes)
            if owner:
                hit[owner] = hit.get(owner, 0) + 1
        ranked = sorted(hit, key=lambda k: (-hit[k], _box_area(probe_boxes[k])))
        ranked = ranked[:STRUCTURE_MAX_ELEMENTS]
        targets = [a for k in ranked for a in (spec_els.get(k, {}).get("assets") or [k])]
        fixes.append(
            {
                "kind": "structure_mismatch",
                "priority": "P0",
                "target": targets or ["shot_spec"],
                "elements": ranked,
                "evidence": (
                    f"{gated}; 机位没问题（{verdict['reason']}）；"
                    f"最差 {len(worst)} 格（行,列）："
                    + ", ".join(f"({r},{c})={v:.2f}" for v, r, c in worst)
                ),
                "action": (
                    "机位已对上，主线仍不一致：对照 overlay 与结构热力图看这些格子里的外形、"
                    "高度、进深与轮廓（台阶/墙/屋檐/树冠线），改模型或摆放，不要再动机位"
                ),
                "cells": [{"row": r, "col": c, "score": round(v, 3)} for v, r, c in worst],
            }
        )

    for row in sub.get("element_match") or []:
        # While the camera is off, crops cannot line up: shape verdicts wait for framing.
        if not row["failing"] or (framing_bad and row["fix_kind"] == "element_shape"):
            continue
        spec = spec_els.get(row["id"], {})
        worst = row["failing"][0]
        m = row["metrics"]
        if row["fix_kind"] == "element_shape":
            action = (
                "元素轮廓/主线与参考不符（"
                + ", ".join(f"{k}={m[k]}" for k in row["failing"])
                + "）：对照 diagnostic 裁切图改外形、开洞、坡度，到资产闭环里验收"
            )
        elif row["fix_kind"] == "element_detail":
            action = (
                f"元素内部细节只有参考的 {m['detail']:.0%}：按 craft 清单补分件/线脚/倒角，"
                "到资产闭环里验收"
            )
        else:
            action = (
                f"元素颜色差 (color={m.get('color')})：先校该资产 SLOT_* 的 Albedo，再看主光色温"
            )
        fixes.append(
            {
                "kind": row["fix_kind"],
                "priority": row["priority"],
                "target": row["assets"] or [row["id"]],
                "element": row["id"],
                "evidence": f"crop {worst}={m[worst]} ({', '.join(row['failing'])} below line)",
                "action": action,
                "craft": spec.get("craft", []),
                "metrics": m,
            }
        )

    det = sub.get("detail_detail") or {}
    flagged: dict[str, list[float]] = {}
    unassigned = 0
    for cell in det.get("deficit_cells", []):
        hit = False
        for el_id, box in probe_boxes.items():
            if _box_iou(cell["box"], box) > 0 or (
                box[0] <= (cell["box"][0] + cell["box"][2]) / 2 <= box[2]
                and box[1] <= (cell["box"][1] + cell["box"][3]) / 2 <= box[3]
            ):
                flagged.setdefault(el_id, []).append(cell["ratio"])
                hit = True
        unassigned += 0 if hit else 1
    for el_id, ratios in sorted(flagged.items(), key=lambda kv: (-len(kv[1]), min(kv[1]))):
        spec = spec_els.get(el_id, {})
        fixes.append(
            {
                "kind": "detail_deficit",
                "priority": spec.get("priority", "P1"),
                "target": spec.get("assets", [el_id]),
                "element": el_id,
                "evidence": (
                    f"{len(ratios)} 个画面格细节只有参考的 {min(ratios):.0%}~{max(ratios):.0%}"
                ),
                "action": "按 craft 清单补结构件（线脚/倒角/分件/浮雕），而不是加贴图",
                "craft": spec.get("craft", []),
            }
        )
    if unassigned:
        fixes.append(
            {
                "kind": "detail_deficit_unassigned",
                "priority": "P2",
                "target": ["shot_spec"],
                "evidence": f"{unassigned} 个细节不足的画面格不属于任何已登记元素",
                "action": (
                    "在诊断图上看这些格子是什么，补进 shot_spec.elements（多半是漏拆的杂物/植被）"
                ),
            }
        )

    for issue, hint in zip(
        sub.get("tone_issues", []), sub.get("tone_hints", []) + [""] * 10, strict=False
    ):
        fixes.append(
            {
                "kind": "lighting",
                "priority": "P1",
                "target": ["lighting"],
                "evidence": issue,
                "action": hint or "按 lighting_targets 调整灯光",
            }
        )
    col = sub.get("color")
    if mode == "lookdev" and col is not None and col < acceptance.get("color", 0):
        fixes.append(
            {
                "kind": "color",
                "priority": "P2",
                "target": ["materials", "look"],
                "evidence": f"color={col}",
                "action": "先校 Albedo（sRGB 30–240）与主光色温，再调 Look；不要直接改贴图色相",
            }
        )

    prio_rank = {"P0": 0, "P1": 1, "P2": 2}
    kind_rank = {
        "element_asset_missing": 0,
        "element_blockout_proxy": 1,
        "element_missing": 1,
        "framing": 2,
        "structure_mismatch": 2,
        "element_occluded": 3,
        "element_misplaced": 4,
        "element_too_few": 4,
        "element_shape": 5,
        "element_detail": 5,
        "detail_deficit": 6,
        "element_color": 7,
        "lighting": 7,
        "element_unverified": 8,
        "color": 9,
        "detail_deficit_unassigned": 10,
    }
    fixes.sort(key=lambda f: (prio_rank.get(f["priority"], 3), kind_rank.get(f["kind"], 11)))
    el_by_id = {r["id"]: r for r in el_res}
    for i, f in enumerate(fixes, 1):
        f["rank"] = i
        f.update(structured_fix(f, el_by_id.get(f.get("element", "")), shot_spec))
    return fixes


# --------------------------------------------------------------------------- structured fixes

# Fix kinds a driver may apply without touching geometry (see ``tools/replicate.py auto``):
# ``camera`` = re-solve from ``shot_spec.camera_match``; ``lighting`` = the probe's exposure /
# tone solve, re-run every render. Everything else needs a ``build.py`` / manifest edit.
AUTO_FIX_KINDS = {"framing": "camera", "lighting": "lighting"}
ASSET_LOOP_CMD = "uv run python -m tools.asset_loop run <manifest> --asset {aid}"


def _screen_shift(box: list[float], region: list[float]) -> dict[str, float]:
    """Where the element must move on screen, as a share of frame width/height."""
    dx = (region[0] + region[2]) / 2 - (box[0] + box[2]) / 2
    dy = (region[1] + region[3]) / 2 - (box[1] + box[3]) / 2
    scale = math.sqrt(
        max(_EPS, (region[2] - region[0]) * (region[3] - region[1]))
        / max(_EPS, (box[2] - box[0]) * (box[3] - box[1]))
    )
    return {"dx": round(dx, 3), "dy": round(dy, 3), "scale": round(scale, 3)}


def structured_fix(
    fix: dict[str, Any], el_rec: dict[str, Any] | None, shot_spec: dict[str, Any]
) -> dict[str, Any]:
    """Machine-readable form of one fix: ``{fix_target: {type, ids}, param, direction, amount,
    auto, handoff}``. ``auto`` names the solver that can apply it (``camera`` / ``lighting``)
    or is ``None`` (a person edits ``build.py`` or the manifest); ``handoff`` is the command
    that verifies a geometry fix on its own (the D4 asset loop) before the next shot round."""
    kind = fix["kind"]
    ids = [t for t in fix.get("target", []) if isinstance(t, str)]
    rec = el_rec or {}
    spec_el = _element_by_id(shot_spec).get(fix.get("element", ""), {})
    out: dict[str, Any] = {"auto": AUTO_FIX_KINDS.get(kind), "handoff": None, "amount": None}

    def asset_handoff() -> str | None:
        return ASSET_LOOP_CMD.format(aid=ids[0]) if ids else None

    if kind == "element_asset_missing":
        out.update(
            fix_target={"type": "manifest", "ids": ids},
            param="assets[]",
            direction="add the asset (dimensions, SLOT_*, placement) and its build.py",
        )
    elif kind == "element_blockout_proxy":
        out.update(
            fix_target={"type": "asset", "ids": ids},
            param="build.py",
            direction="model the asset (the frame shows its proxy box)",
            handoff=asset_handoff(),
        )
    elif kind in ("element_missing", "element_occluded"):
        out.update(
            fix_target={"type": "asset", "ids": ids},
            param="instances[].location",
            direction="move into frame"
            if kind == "element_missing"
            else "clear the line of sight (occluder or depth)",
        )
    elif kind == "element_misplaced":
        shift = (
            _screen_shift(rec["bbox"], spec_el["region"])
            if rec.get("bbox") and spec_el.get("region")
            else None
        )
        horiz = "right" if shift and shift["dx"] > 0 else "left"
        vert = "down" if shift and shift["dy"] > 0 else "up"
        out.update(
            fix_target={"type": "asset", "ids": ids},
            param="instances[].location (or the camera, if framing also fails)",
            direction=f"shift on screen {horiz}/{vert}" if shift else "align with the region",
            amount=shift,
        )
    elif kind == "element_too_few":
        need = int(rec.get("min_count") or 0) - int(rec.get("instances_visible") or 0)
        out.update(
            fix_target={"type": "manifest", "ids": ids},
            param="instances[]",
            direction="add instances at the reference spacing",
            amount={"instances": max(need, 1)},
        )
    elif kind == "framing":
        has_match = bool((shot_spec.get("camera_match") or {}).get("points"))
        out.update(
            fix_target={"type": "camera", "ids": ["camera"]},
            param="location / rotation / lens",
            direction="re-solve from camera_match points"
            if has_match
            else "annotate shot_spec.camera_match points, then re-solve",
            auto="camera" if has_match else None,
        )
    elif kind == "structure_mismatch":
        out.update(
            fix_target={"type": "asset", "ids": ids},
            param="build.py geometry / instances[].location",
            direction="match outlines, heights and depth in the worst structure cells",
            amount={"cells": fix.get("cells", [])},
            handoff=asset_handoff(),
        )
    elif kind in ("element_shape", "element_detail", "detail_deficit"):
        m = fix.get("metrics") or {}
        out.update(
            fix_target={"type": "asset", "ids": ids},
            param="build.py geometry",
            direction={
                "element_shape": "rework outline / openings / roof pitch",
                "element_detail": "add structure parts (mouldings, bevels, split pieces)",
                "detail_deficit": "add structure parts (mouldings, bevels, split pieces)",
            }[kind],
            amount={k: v for k, v in m.items()} or None,
            handoff=asset_handoff(),
        )
    elif kind in ("element_color", "color"):
        out.update(
            fix_target={"type": "material", "ids": ids},
            param="SLOT_* albedo",
            direction="calibrate albedo to the reference, then the key light colour",
        )
    elif kind == "lighting":
        out.update(
            fix_target={"type": "light", "ids": ["lighting"]},
            param="exposure / sun / sky / look",
            direction=fix.get("action", ""),
        )
    else:
        out.update(
            fix_target={"type": "shot_spec", "ids": ids},
            param="elements[]",
            direction="register the uncovered busy cells as elements",
        )
    return out


# --------------------------------------------------------------------------- entry point


def score_shot(
    ref: np.ndarray,
    render: np.ndarray,
    shot_spec: dict[str, Any] | None = None,
    *,
    mode: str = "clay",
    probe: dict[str, Any] | None = None,
    manifest_asset_ids: set[str] | None = None,
    stage: str | None = None,
    camera_check: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Score ``render`` against ``ref`` and return sub-scores, verdict and a ranked fix list.

    ``camera_check`` (``{"current_rms_px", "fit_rms_px"}``, see ``tools/replicate.py``) tells
    the fix list whether the camera itself is off; without it a shift/zoom search decides.

    With ``stage`` (one of :data:`STAGES`) the pass line, the blocking elements and the fix
    list follow that stage, and ``mode`` must match :data:`STAGE_MODE`. Without it the
    behaviour is the original whole-shot check for ``mode``.
    """
    if mode not in DEFAULT_ACCEPTANCE:
        raise ValueError(f"mode must be one of {sorted(DEFAULT_ACCEPTANCE)}, got {mode!r}")
    spec = shot_spec or {}
    rules: dict[str, Any] | None = None
    if stage is not None:
        if stage not in STAGE_MODE:
            raise ValueError(f"stage must be one of {list(STAGES)}, got {stage!r}")
        if STAGE_MODE[stage] != mode:
            raise ValueError(
                f"stage {stage!r} is scored in {STAGE_MODE[stage]!r} mode, not {mode!r}"
            )
        rules = STAGE_RULES[stage]
        acceptance = stage_acceptance(stage, spec)
    else:
        acceptance = dict(DEFAULT_ACCEPTANCE[mode])
        acceptance.update((spec.get("acceptance") or {}).get(mode, {}))

    ref_s, ren_s, info = prepare_pair(ref, render)
    sub: dict[str, Any] = {}
    sub["layout"] = round(layout_similarity(ref_s, ren_s), 4)
    st = structure_similarity(ref_s, ren_s)
    sub["structure"] = st["score"]
    sub["structure_cells"] = st["cells"]
    sub["framing_search"] = framing_search(ref_s, ren_s)
    sub["framing_verdict"] = framing_verdict(sub["framing_search"], camera_check)
    det = detail_coverage(ref_s, ren_s, mode=mode)
    sub["detail"] = det["score"]
    sub["detail_detail"] = det
    el = evaluate_elements(spec, probe, manifest_asset_ids)
    if rules is not None:
        el["blocking"] = [
            r["id"]
            for r in el["elements"]
            if r["priority"] in rules["blocking_priorities"]
            and r["status"] not in rules["ok_statuses"]
        ]
    sub["elements"] = el["score"]
    sub["elements_detail"] = el
    from blender_lib.element_compare import compare_elements, element_score, match_score

    ref_e, ren_e, _ = prepare_pair(ref, render, width=ELEMENT_ANALYSIS_WIDTH)
    sub["element_match"] = compare_elements(ref_e, ren_e, spec, el["elements"], mode=mode)
    # Elements without a region have nothing in the reference to be compared with.
    regioned = {e["id"] for e in spec.get("elements", []) if e.get("region")}
    expected = [r for r in el["elements"] if r["id"] in regioned]
    sub["match"] = match_score(sub["element_match"], expected)
    matched = element_score(sub["element_match"], expected)

    if mode == "lookdev":
        cmp = compare_lighting_stats(
            tone_stats(_as_rgb(ref)), tone_stats(_as_rgb(render)), spec.get("tone_tolerances")
        )
        sub["tone"] = round(max(0.0, 1.0 - len(cmp["issues"]) / 7.0), 4)
        sub["tone_issues"] = cmp["issues"]
        sub["tone_hints"] = cmp["hints"]
        sub["tone_deltas"] = cmp["deltas"]
        col = color_similarity(ref_s, ren_s)
        sub["color"] = col["score"]
        sub["color_median_delta_e"] = col["median_delta_e"]

    present = {k: sub[k] for k in MODE_SUBSCORES[mode] if isinstance(sub.get(k), (int, float))}
    wsum = sum(SUBSCORE_WEIGHTS[k] for k in present)
    overall = sum(SUBSCORE_WEIGHTS[k] * v for k, v in present.items()) / max(wsum, _EPS)

    failures = [
        f"{k}={present[k]:.3f} < {acceptance[k]:.2f}"
        for k in present
        if k in acceptance and present[k] < acceptance[k]
    ]
    if overall < acceptance.get("overall", 0):
        failures.append(f"overall={overall:.3f} < {acceptance['overall']:.2f}")
    if el["blocking"]:
        prios = "/".join(rules["blocking_priorities"]) if rules else "P0/P1"
        failures.append(f"{prios} elements not ok: {', '.join(el['blocking'])}")
    p2_rate, p2_min = el.get("p2_ok_rate"), acceptance.get("p2_ok_rate", 0)
    if p2_rate is not None and p2_rate < p2_min:
        failures.append(
            f"P2 elements ok {p2_rate:.0%} < {p2_min:.0%}: {', '.join(el['p2_not_ok'])}"
        )
    match_min = acceptance.get("element_match", 0)
    if matched is not None and matched < match_min:
        bad = [r["id"] for r in sub["element_match"] if r["failing"]]
        failures.append(
            f"elements matching the reference {matched:.0%} < {match_min:.0%}: {', '.join(bad)}"
        )
    if stage is None or stage in P0_MATCH_STAGES:
        bad_p0 = [r["id"] for r in sub["element_match"] if r["failing"] and r["priority"] == "P0"]
        if bad_p0:
            failures.append(f"P0 elements do not match the reference: {', '.join(bad_p0)}")
    if probe is None and spec.get("elements"):
        failures.append("no probe: element checks unverified")
    tone_gate = rules["tone_gate"] if rules else mode == "lookdev"
    if tone_gate and sub.get("tone_issues"):
        failures.append(f"tone: {len(sub['tone_issues'])} issue(s)")
    if info["aspect_mismatch"]:
        failures.append(f"aspect mismatch ref={info['ref_size']} render={info['render_size']}")

    fixes = build_fix_list(spec, sub, acceptance, mode)
    if rules is not None:
        drop = set(rules["drop_fixes"])
        ok_statuses = set(rules["ok_statuses"])
        fixes = [
            f
            for f in fixes
            if f["kind"] not in drop and f["kind"].removeprefix("element_") not in ok_statuses
        ]
        for i, f in enumerate(fixes, 1):
            f["rank"] = i
    return {
        "mode": mode,
        "stage": stage,
        "overall": round(overall, 4),
        "scores": {k: sub.get(k) for k in MODE_SUBSCORES[mode] if k in sub},
        "p2_ok_rate": el.get("p2_ok_rate"),
        "info": {"layout": sub["layout"]} if mode == "clay" else {},
        "acceptance": acceptance,
        "passed": not failures,
        "failures": failures,
        "fixes": fixes,
        "detail": det,
        "structure_cells": st["cells"],
        "framing": {"search": sub["framing_search"], **sub["framing_verdict"]},
        "elements": el["elements"],
        "element_match": sub["element_match"],
        "element_match_score": matched,
        "tone": {k: sub[k] for k in ("tone_issues", "tone_deltas") if k in sub},
        "image_info": info,
    }
