"""Pure-Python tone solver: `tone_stats` gaps vs a reference -> lighting rig parameter steps.

`lighting_rig.auto_expose_camera` used to solve exposure only (render median vs reference
median). A frame can match the median and still read flat: shadows lifted by fill, too few
sun patches, the wrong colour temperature or a soft tone curve. This module turns every gap
`tone_stats.compare_lighting_stats` measures into a bounded, damped step on one rig knob:

===================  ===========================  =========================================
gap (render - ref)   knob                         direction
===================  ===========================  =========================================
midtones + p95       ``ev`` (view exposure)        brighter when darker than the reference;
                                                   the p95 term keeps highlights from clipping
shadow depth         ``sky_strength`` (fill)       deeper shadows -> more sky, lifted -> less
sun-patch share      ``sun_strength`` then         fewer patches -> stronger sun; at the cap
                     ``sun_elevation_deg``         the sun climbs a little to clear occluders
warmth (R - B)       ``sun_kelvin``/``sky_kelvin``  too cool -> lower kelvin (warmer)
local contrast       ``look_index`` (AgX looks)    too flat -> next higher-contrast look
===================  ===========================  =========================================

No `bpy`: the Blender loop (render preview -> `tone_stats` -> `solve_step` -> apply) lives in
`lighting_rig.solve_camera_tone`; this file is unit tested offline.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from typing import Any

from blender_lib.tone_stats import DEFAULT_LIGHTING_TOLERANCES, compare_lighting_stats

# AgX looks from lowest to highest contrast. Blender 4.x prefixes them with "AgX - ";
# `lighting_rig.set_view_look` tries both spellings.
AGX_LOOKS: tuple[str, ...] = (
    "AgX - Very Low Contrast",
    "AgX - Low Contrast",
    "AgX - Medium Low Contrast",
    "AgX - Base Contrast",
    "AgX - Medium High Contrast",
    "AgX - High Contrast",
    "AgX - Very High Contrast",
)

PARAM_KEYS: tuple[str, ...] = (
    "ev",
    "sky_strength",
    "sun_strength",
    "sun_elevation_deg",
    "sun_kelvin",
    "sky_kelvin",
    "look_index",
)

DEFAULT_SOLVER: dict[str, Any] = {
    # The solver aims inside the gate, not at its edge: converge at this share of tolerance.
    "converge_fraction": 0.5,
    "iterations": 4,
    "preview_scale": 0.25,
    "preview_samples": 16,
    "gains": {
        "ev_mid": 0.8,
        "ev_highlight": 0.2,
        "shadow": 0.6,
        "lit_share": 1.2,
        "kelvin_per_warmth": 7000.0,
        "sky_kelvin_ratio": 0.5,
        "elevation_step_deg": 3.0,
    },
    # Per-step limits (damping) and absolute bounds (relative to the start for strengths).
    "max_ev_step": 2.0,
    "max_strength_factor": 2.0,
    "strength_range": [0.25, 4.0],
    "elevation_range_deg": 10.0,
    "kelvin_range": [2000.0, 9000.0],
    "max_kelvin_step": 900.0,
}


def solver_config(cfg: dict[str, Any] | None) -> dict[str, Any]:
    """Merge a ``lighting.rig.tone_solver`` block over `DEFAULT_SOLVER` (gains one level)."""
    user = dict(cfg or {})
    merged = {**DEFAULT_SOLVER, **user}
    merged["gains"] = {**DEFAULT_SOLVER["gains"], **dict(user.get("gains") or {})}
    return merged


def look_index(look: str | None) -> int:
    """Index of ``look`` in `AGX_LOOKS` (prefix optional); unknown looks map to Base."""
    if look:
        name = str(look)
        for i, cand in enumerate(AGX_LOOKS):
            if name in (cand, cand.removeprefix("AgX - ")):
                return i
    return AGX_LOOKS.index("AgX - Base Contrast")


def param_bounds(start: dict[str, float], cfg: dict[str, Any]) -> dict[str, tuple[float, float]]:
    """Absolute bounds for every knob, anchored on the starting parameters."""
    lo, hi = (float(v) for v in cfg["strength_range"])
    k_lo, k_hi = (float(v) for v in cfg["kelvin_range"])
    e_span = float(cfg["elevation_range_deg"])
    elev = float(start["sun_elevation_deg"])
    return {
        "ev": (-10.0, 10.0),
        "sky_strength": (start["sky_strength"] * lo, start["sky_strength"] * hi),
        "sun_strength": (start["sun_strength"] * lo, start["sun_strength"] * hi),
        "sun_elevation_deg": (max(1.0, elev - e_span), min(70.0, elev + e_span)),
        "sun_kelvin": (k_lo, k_hi),
        "sky_kelvin": (k_lo, max(k_hi, 15000.0)),
        "look_index": (0.0, float(len(AGX_LOOKS) - 1)),
    }


def _clamp(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


def converge_tolerances(cfg: dict[str, Any]) -> dict[str, float]:
    """Gate tolerances shrunk by ``converge_fraction`` (ratio bounds shrink toward 1)."""
    frac = float(cfg["converge_fraction"])
    tol = dict(DEFAULT_LIGHTING_TOLERANCES)
    out = {k: v * frac for k, v in tol.items() if not k.startswith("local_contrast")}
    out["local_contrast_ratio_low"] = 1.0 - (1.0 - tol["local_contrast_ratio_low"]) * frac
    out["local_contrast_ratio_high"] = 1.0 + (tol["local_contrast_ratio_high"] - 1.0) * frac
    return out


def solve_step(
    ref: dict[str, float],
    render: dict[str, float],
    params: dict[str, float],
    bounds: dict[str, tuple[float, float]],
    cfg: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """One damped solver step. Returns ``{"params", "actions", "converged", "deltas"}``.

    ``actions`` lists ``(knob, old, new, reason)`` for every knob that moved; an empty list
    means every gap is already inside the converge tolerances.
    """
    cfg = solver_config(cfg)
    g = cfg["gains"]
    tol = converge_tolerances(cfg)
    cmp = compare_lighting_stats(ref, render, tol)
    d = cmp["deltas"]
    new = {k: float(params[k]) for k in PARAM_KEYS}
    actions: list[tuple[str, float, float, str]] = []

    def move(key: str, value: float, reason: str) -> None:
        lo, hi = bounds[key]
        value = _clamp(value, lo, hi)
        if abs(value - new[key]) > 1e-6:
            actions.append((key, round(new[key], 4), round(value, 4), reason))
            new[key] = value

    # Midtones (+ highlight guard) -> exposure.
    mid = -float(d["exposure_stops"])
    hi_err = math.log2(max(ref["p95"], 1e-4) / max(render["p95"], 1e-4))
    if abs(mid) > tol["exposure_stops"] or abs(hi_err) > tol["highlight_stops"]:
        step = float(g["ev_mid"]) * mid + float(g["ev_highlight"]) * hi_err
        step = _clamp(step, -cfg["max_ev_step"], cfg["max_ev_step"])
        move("ev", new["ev"] + step, f"midtones {mid:+.2f} st, p95 {hi_err:+.2f} st")

    fmax = float(cfg["max_strength_factor"])
    # Shadow depth -> sky (fill) strength: deeper than the ref means not enough sky.
    sd = float(d["shadow_stops"])
    if abs(sd) > tol["shadow_stops"]:
        factor = _clamp(2.0 ** (float(g["shadow"]) * sd), 1.0 / fmax, fmax)
        move("sky_strength", new["sky_strength"] * factor, f"shadow depth {sd:+.2f} st vs ref")

    # Sun-patch share -> sun strength, then elevation once the strength is capped.
    lit_gap = -float(d["lit_share"])  # ref - render
    if abs(lit_gap) > tol["lit_share"]:
        rel = lit_gap / max(float(ref["lit_share"]), 0.05)
        factor = _clamp(2.0 ** (float(g["lit_share"]) * _clamp(rel, -1.0, 1.0)), 1 / fmax, fmax)
        before = new["sun_strength"]
        move("sun_strength", before * factor, f"sun-patch share {lit_gap:+.3f} vs ref")
        capped = new["sun_strength"] >= bounds["sun_strength"][1] - 1e-6
        if lit_gap > 0 and capped:
            move(
                "sun_elevation_deg",
                new["sun_elevation_deg"] + float(g["elevation_step_deg"]),
                "sun capped and still too few sun patches: raise it over occluders",
            )

    # Warmth -> colour temperature (lower kelvin = warmer).
    wd = float(d["warmth"])  # render - ref
    if abs(wd) > tol["warmth"]:
        kmax = float(cfg["max_kelvin_step"])
        kstep = _clamp(float(g["kelvin_per_warmth"]) * wd, -kmax, kmax)
        move("sun_kelvin", new["sun_kelvin"] + kstep, f"warmth {wd:+.3f} vs ref")
        move(
            "sky_kelvin",
            new["sky_kelvin"] + kstep * float(g["sky_kelvin_ratio"]),
            f"warmth {wd:+.3f} vs ref",
        )

    # Local contrast -> AgX look.
    ratio = float(d["local_contrast_ratio"])
    if ratio < tol["local_contrast_ratio_low"]:
        move("look_index", new["look_index"] + 1, f"local contrast x{ratio:.2f} of ref")
    elif ratio > tol["local_contrast_ratio_high"]:
        move("look_index", new["look_index"] - 1, f"local contrast x{ratio:.2f} of ref")

    return {
        "params": new,
        "actions": actions,
        "converged": not actions,
        "deltas": d,
    }


def tone_error(ref: dict[str, float], render: dict[str, float]) -> float:
    """Scalar distance (each gap / its gate tolerance, squared) used to keep the best preview."""
    tol = DEFAULT_LIGHTING_TOLERANCES
    d = compare_lighting_stats(ref, render)["deltas"]
    lc = math.log(max(float(d["local_contrast_ratio"]), 1e-3))
    lc_tol = math.log(tol["local_contrast_ratio_high"])
    terms: Sequence[float] = (
        d["exposure_stops"] / tol["exposure_stops"],
        d["shadow_stops"] / tol["shadow_stops"],
        d["highlight_stops"] / tol["highlight_stops"],
        d["lit_share"] / tol["lit_share"],
        d["warmth"] / tol["warmth"],
        lc / lc_tol,
    )
    return float(sum(t * t for t in terms))
