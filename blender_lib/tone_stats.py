"""Pure-numpy tonal statistics shared by the Blender auto-exposure loop and `scene_qa`.

Runs both inside Blender (bundled numpy, no PIL) and in the regular toolchain, so it only
takes display-referred sRGB arrays in ``[0, 1]`` with shape ``(H, W, 3)``.

All luminance figures are *linearised* sRGB (Rec.709 Y), which makes "stops" meaningful:
``log2(a / b)`` is the exposure difference between two medians.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np

# Downsample target: tonal stats should not depend on render resolution or film grain.
ANALYSIS_LONG_EDGE = 384
_EPS = 1e-4


def srgb_to_linear_array(rgb: np.ndarray) -> np.ndarray:
    """Vectorised IEC 61966-2-1 sRGB -> linear transfer."""
    a = np.clip(np.asarray(rgb, dtype=np.float32), 0.0, 1.0)
    return np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4)


def _box_downsample(rgb: np.ndarray, long_edge: int = ANALYSIS_LONG_EDGE) -> np.ndarray:
    """Integer-factor box filter so stats are resolution independent (no PIL needed)."""
    h, w = rgb.shape[:2]
    factor = max(1, int(math.ceil(max(h, w) / float(long_edge))))
    if factor == 1:
        return rgb
    hh, ww = (h // factor) * factor, (w // factor) * factor
    cropped = rgb[:hh, :ww]
    return cropped.reshape(hh // factor, factor, ww // factor, factor, -1).mean(axis=(1, 3))


def _local_contrast(log_y: np.ndarray, block: int = 16) -> float:
    """Mean std-dev of log2 luminance inside ``block``-pixel tiles (texture/shape modelling)."""
    h, w = log_y.shape
    hh, ww = (h // block) * block, (w // block) * block
    if hh == 0 or ww == 0:
        return float(np.std(log_y))
    tiles = log_y[:hh, :ww].reshape(hh // block, block, ww // block, block)
    return float(tiles.std(axis=(1, 3)).mean())


def dapple_index(y: np.ndarray, lit_factor: float = 2.0) -> float:
    """Edge pixels of the sunlit mask per sunlit pixel (after a 3x3 blur against noise).

    One big sun patch scores low (~0.1-0.2: only its outline); light broken up by leaves
    scores high (golden-hour references with tree dapple: 0.36-0.40). 0 when < 1 % is lit.
    """
    p = np.pad(y, 1, mode="edge")
    h, w = y.shape
    yb = sum(p[i : i + h, j : j + w] for i in range(3) for j in range(3)) / 9.0
    m = yb > lit_factor * float(np.percentile(yb, 50.0))
    lit = int(m.sum())
    if lit < 0.01 * m.size:
        return 0.0
    inner = m.copy()
    inner[1:, :] &= m[:-1, :]
    inner[:-1, :] &= m[1:, :]
    inner[:, 1:] &= m[:, :-1]
    inner[:, :-1] &= m[:, 1:]
    return float((m & ~inner).sum()) / lit


def tone_stats(rgb: np.ndarray) -> dict[str, float]:
    """Return the lighting fingerprint of a display-referred sRGB frame.

    Keys:
      * ``p05`` / ``p50`` / ``p95`` – linear luminance percentiles.
      * ``shadow_stops``   – ``log2(p50 / p05)``: how far the shadows sit below the midtones.
        Large values mean crushed, detail-less shadows.
      * ``highlight_stops`` – ``log2(p95 / p50)``: highlight headroom above the midtones.
      * ``range_stops``    – total ``log2(p95 / p05)``.
      * ``lit_share``      – fraction of pixels brighter than 2x the median (sun patches).
      * ``saturation``     – mean HSV saturation.
      * ``warmth``         – mean ``R - B`` in display space (positive = warm).
      * ``local_contrast`` – mean per-tile std of log2 luminance.
      * ``dapple``         – `dapple_index`: how broken up the sunlit areas are (tree dapple).
    """
    arr = np.asarray(rgb, dtype=np.float32)
    if arr.ndim != 3 or arr.shape[2] < 3:
        raise ValueError(f"Expected (H, W, 3) array, got shape {arr.shape}")
    arr = _box_downsample(np.clip(arr[..., :3], 0.0, 1.0))
    lin = srgb_to_linear_array(arr)
    y = lin @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
    p05, p50, p95 = (float(v) for v in np.percentile(y, (5.0, 50.0, 95.0)))
    p05_s, p50_s, p95_s = max(p05, _EPS), max(p50, _EPS), max(p95, _EPS)

    mx, mn = arr.max(axis=2), arr.min(axis=2)
    sat = np.where(mx > 1e-6, (mx - mn) / np.maximum(mx, 1e-6), 0.0)

    return {
        "p05": round(p05, 5),
        "p50": round(p50, 5),
        "p95": round(p95, 5),
        "shadow_stops": round(math.log2(p50_s / p05_s), 3),
        "highlight_stops": round(math.log2(p95_s / p50_s), 3),
        "range_stops": round(math.log2(p95_s / p05_s), 3),
        "lit_share": round(float(np.mean(y > 2.0 * p50)), 4),
        "saturation": round(float(sat.mean()), 4),
        "warmth": round(float((arr[..., 0] - arr[..., 2]).mean()), 4),
        "local_contrast": round(_local_contrast(np.log2(y + 1e-3)), 4),
        "dapple": round(dapple_index(y), 4),
    }


# Tolerances for render-vs-reference lighting comparison. Calibrated so that matching
# frames pass comfortably while the v1 vintage-school finals (1-2 stops dark with crushed
# shadows) fail. Override per call when a shot is intentionally stylised.
DEFAULT_LIGHTING_TOLERANCES: dict[str, float] = {
    "exposure_stops": 0.6,  # |log2(render_p50 / ref_p50)|
    "shadow_stops": 1.0,  # render shadow depth - ref shadow depth
    "highlight_stops": 1.0,  # |render highlight headroom - ref|
    "lit_share": 0.12,  # |delta| of sun-patch share
    "saturation": 0.15,
    "warmth": 0.08,
    "local_contrast_ratio_low": 0.65,
    "local_contrast_ratio_high": 1.45,
    # E2: only judged when the reference itself is dappled (>= dapple_ref_min)
    "dapple_ref_min": 0.3,
    "dapple_ratio_low": 0.65,
}


def compare_lighting_stats(
    ref: dict[str, float],
    render: dict[str, float],
    tolerances: dict[str, float] | None = None,
) -> dict[str, Any]:
    """Compare two `tone_stats` fingerprints and explain every mismatch in plain Chinese."""
    tol = dict(DEFAULT_LIGHTING_TOLERANCES)
    if tolerances:
        tol.update(tolerances)

    issues: list[str] = []
    hints: list[str] = []

    exp_delta = math.log2(max(render["p50"], _EPS) / max(ref["p50"], _EPS))
    if abs(exp_delta) > tol["exposure_stops"]:
        darker = exp_delta < 0
        issues.append(
            f"EXPOSURE_MISMATCH: 中间调比参考{'暗' if darker else '亮'} {abs(exp_delta):.2f} 档"
            f"（容差 {tol['exposure_stops']:.2f}）"
        )
        hints.append(
            "用 lighting_rig.auto_expose_camera 按参考图自动测光，不要手写曝光值"
            if darker
            else "降低曝光或天空强度"
        )

    shadow_delta = render["shadow_stops"] - ref["shadow_stops"]
    if shadow_delta > tol["shadow_stops"]:
        issues.append(
            f"SHADOWS_CRUSHED: 暗部比参考深 {shadow_delta:.2f} 档，阴影里的倒角/线脚会丢失"
        )
        hints.append("提高天空补光（调低 rig.sky.sun_intensity）、加暖色反光板或换低对比 Look")
    elif shadow_delta < -tol["shadow_stops"]:
        issues.append(f"SHADOWS_LIFTED_FLAT: 暗部比参考浅 {-shadow_delta:.2f} 档，画面发灰发平")
        hints.append("减少补光板/实用灯，让主光投影更实")

    hi_delta = render["highlight_stops"] - ref["highlight_stops"]
    if abs(hi_delta) > tol["highlight_stops"]:
        issues.append(
            f"HIGHLIGHT_MISMATCH: 高光余量{'多' if hi_delta > 0 else '少'} {abs(hi_delta):.2f} 档"
        )
        hints.append("检查太阳强度与窗口高光是否过曝/不足")

    lit_delta = render["lit_share"] - ref["lit_share"]
    if abs(lit_delta) > tol["lit_share"]:
        issues.append(
            f"LIGHT_PATTERN_MISMATCH: 受光面积占比 {render['lit_share']:.2f} vs 参考 "
            f"{ref['lit_share']:.2f}"
        )
        hints.append("用 plan-lighting 检查太阳与镜头夹角；考虑树叶斑驳 gobo")

    sat_delta = render["saturation"] - ref["saturation"]
    if abs(sat_delta) > tol["saturation"]:
        issues.append(
            f"SATURATION_MISMATCH: 饱和度{'高' if sat_delta > 0 else '低'} {abs(sat_delta):.2f}"
        )
        hints.append("调整 Look / Color Balance，而不是改材质颜色")

    warm_delta = render["warmth"] - ref["warmth"]
    if abs(warm_delta) > tol["warmth"]:
        issues.append(
            f"COLOR_TEMPERATURE_MISMATCH: 色温比参考{'暖' if warm_delta > 0 else '冷'} "
            f"{abs(warm_delta):.2f}"
        )
        hints.append("调整太阳色温/天空 ozone 与 color_balance 增益")

    ratio = render["local_contrast"] / max(ref["local_contrast"], _EPS)
    if ratio < tol["local_contrast_ratio_low"]:
        issues.append(f"LOCAL_CONTRAST_FLAT: 局部明暗起伏只有参考的 {ratio:.2f} 倍，体积感弱")
        hints.append("让主光掠射表面（侧光），减少均匀补光")
    elif ratio > tol["local_contrast_ratio_high"]:
        issues.append(
            f"LOCAL_CONTRAST_HARSH: 局部明暗起伏是参考的 {ratio:.2f} 倍，硬光+死黑阴影交错"
        )
        hints.append("抬起阴影（天空补光/反光板），软化太阳角直径")

    dapple_ratio = None
    if "dapple" in ref and "dapple" in render and ref["dapple"] >= tol["dapple_ref_min"]:
        dapple_ratio = render["dapple"] / max(ref["dapple"], _EPS)
        if dapple_ratio < tol["dapple_ratio_low"]:
            issues.append(
                f"DAPPLE_MISSING: 树叶斑驳只有参考的 {dapple_ratio:.2f} 倍"
                f"（{render['dapple']:.2f} vs {ref['dapple']:.2f}），受光面是整块的"
            )
            hints.append(
                "让树冠真的挡在太阳路径上（foliage_shadows: geometry，太阳方向按 sun-from-ref），"
                "或在 lighting.rig.gobos 加树叶 gobo"
            )

    return {
        "passed": not issues,
        "issues": issues,
        "hints": list(dict.fromkeys(hints)),
        "deltas": {
            "exposure_stops": round(exp_delta, 3),
            "shadow_stops": round(shadow_delta, 3),
            "highlight_stops": round(hi_delta, 3),
            "lit_share": round(lit_delta, 4),
            "saturation": round(sat_delta, 4),
            "warmth": round(warm_delta, 4),
            "local_contrast_ratio": round(ratio, 3),
            "dapple_ratio": None if dapple_ratio is None else round(dapple_ratio, 3),
        },
    }
