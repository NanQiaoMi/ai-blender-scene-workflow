"""Procedural cloud layer + directional clay skylight for the lighting rig (D5).

Two world setups share one node chain ``sky colour -> clouds -> tint -> Background``:

* **Lookdev (Cycles)**: the Nishita/multiple-scattering sky keeps its physical sun disc; a
  procedural cloud layer is mixed over it (kept off the sun disc so clouds never eat the key).
* **Clay probe (EEVEE)**: EEVEE does not cast shadows from the sky texture's disc, so the sky
  is an analytic *directional* skylight (blue zenith, pale horizon, glow around the sun, dark
  ground) plus a SUN lamp calibrated against the sky's own horizontal irradiance. This replaces
  the old uniform dome, which lit every face the same and made shaded clay read as fog.

The pure functions (`clay_sky_luminance`, `skylight_irradiance`, `clay_sun_energy_for_sky`,
`cloud_threshold`, `kelvin_tint`) import no `bpy` and are unit tested; node builders mirror the
same formula so the calibration holds inside Blender.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from typing import Any

# Linear Rec.709 colours of the clay skylight (luminance-normalised in `clay_sky_luminance`).
DEFAULT_CLAY_SKY: dict[str, Any] = {
    "zenith_rgb": [0.26, 0.42, 0.82],
    "horizon_rgb": [0.78, 0.82, 0.88],
    "ground_rgb": [0.16, 0.15, 0.13],
    "strength": 0.35,
    # Forward-scatter glow around the sun: (1 + glow * max(0, cos)^glow_power).
    "glow": 2.0,
    "glow_power": 6.0,
    # Gradient exponent: horizon colour holds near the horizon, zenith colour overhead.
    "gradient_power": 0.5,
    # Direct-normal sun irradiance / sky irradiance on a horizontal plane. Clear golden-hour
    # days measure ~6-10; the old dome used 10 on a much flatter sky.
    "sun_to_sky_ratio": 7.0,
}

DEFAULT_CLOUDS: dict[str, Any] = {
    "coverage": 0.35,  # 0 = clear, 1 = overcast
    "scale": 1.6,  # noise frequency on the projected cloud plane
    "softness": 0.07,
    "detail": 6.0,
    "opacity": 0.9,
    "brightness": 1.5,  # cloud radiance relative to the sky luminance behind it
    "tint_rgb": [1.0, 0.94, 0.86],
    "seed": 3.0,
    "sun_clear_deg": 7.0,  # keep this cone around the sun cloud-free
}

_LUMA = (0.2126, 0.7152, 0.0722)


def _luma(rgb: Sequence[float]) -> float:
    return sum(float(c) * w for c, w in zip(rgb, _LUMA, strict=False))


def _lerp(a: Sequence[float], b: Sequence[float], t: float) -> list[float]:
    return [float(x) + (float(y) - float(x)) * t for x, y in zip(a, b, strict=True)]


def clay_sky_config(cfg: dict[str, Any] | None) -> dict[str, Any]:
    return {**DEFAULT_CLAY_SKY, **dict(cfg or {})}


def cloud_config(cfg: dict[str, Any] | None) -> dict[str, Any]:
    return {**DEFAULT_CLOUDS, **dict(cfg or {})}


def clay_sky_rgb(
    direction: Sequence[float], sun_vec: Sequence[float], cfg: dict[str, Any] | None = None
) -> list[float]:
    """Linear RGB radiance of the clay skylight in ``direction`` (unit vector, +Z up)."""
    c = clay_sky_config(cfg)
    x, y, z = (float(v) for v in direction)
    s = float(c["strength"])
    if z < 0.0:
        return [s * float(v) for v in c["ground_rgb"]]
    t = z ** float(c["gradient_power"])
    base = _lerp(c["horizon_rgb"], c["zenith_rgb"], t)
    cos_sun = max(0.0, x * sun_vec[0] + y * sun_vec[1] + z * sun_vec[2])
    glow = 1.0 + float(c["glow"]) * cos_sun ** float(c["glow_power"])
    return [s * v * glow for v in base]


def clay_sky_luminance(
    direction: Sequence[float], sun_vec: Sequence[float], cfg: dict[str, Any] | None = None
) -> float:
    return _luma(clay_sky_rgb(direction, sun_vec, cfg))


def skylight_irradiance(
    sun_vec: Sequence[float],
    cfg: dict[str, Any] | None = None,
    *,
    normal: Sequence[float] = (0.0, 0.0, 1.0),
    steps: int = 48,
) -> float:
    """Cosine-weighted irradiance (luminance) of the clay sky on a plane with ``normal``.

    Midpoint quadrature over the full sphere; a uniform sky of radiance ``L`` gives ``pi*L``
    on an unoccluded horizontal plane.
    """
    n = [float(v) for v in normal]
    total = 0.0
    d_theta = math.pi / steps
    d_phi = 2.0 * math.pi / (2 * steps)
    for i in range(steps):
        theta = (i + 0.5) * d_theta  # 0 = +Z
        st, ct = math.sin(theta), math.cos(theta)
        for j in range(2 * steps):
            phi = (j + 0.5) * d_phi
            d = (st * math.cos(phi), st * math.sin(phi), ct)
            cos_n = d[0] * n[0] + d[1] * n[1] + d[2] * n[2]
            if cos_n <= 0.0:
                continue
            total += clay_sky_luminance(d, sun_vec, cfg) * cos_n * st * d_theta * d_phi
    return total


def clay_sun_energy_for_sky(sun_vec: Sequence[float], cfg: dict[str, Any] | None = None) -> float:
    """SUN lamp strength (direct-normal irradiance) = ratio x sky irradiance on the ground."""
    c = clay_sky_config(cfg)
    return float(c["sun_to_sky_ratio"]) * skylight_irradiance(sun_vec, c)


def cloud_threshold(coverage: float) -> float:
    """Noise level above which a cloud forms; Blender noise sits around 0.5 +/- ~0.1."""
    cov = max(0.0, min(1.0, float(coverage)))
    return 0.5 + 0.36 * (0.5 - cov)


def kelvin_tint(kelvin: float, reference_kelvin: float = 6500.0) -> tuple[float, float, float]:
    """Luminance-neutral RGB multiplier moving white from ``reference_kelvin`` to ``kelvin``."""
    from blender_lib.lighting_env import kelvin_to_rgb

    a = kelvin_to_rgb(kelvin)
    b = kelvin_to_rgb(reference_kelvin)
    ratio = [x / max(y, 1e-6) for x, y in zip(a, b, strict=True)]
    lum = _luma(ratio)
    return (ratio[0] / lum, ratio[1] / lum, ratio[2] / lum)


def kelvin_color(kelvin: float) -> tuple[float, float, float]:
    """Luminance-1 blackbody colour (lamp colour that does not change lamp brightness)."""
    from blender_lib.lighting_env import kelvin_to_rgb

    rgb = kelvin_to_rgb(kelvin)
    lum = _luma(rgb)
    return (rgb[0] / lum, rgb[1] / lum, rgb[2] / lum)


def lamp_color(kelvin: float) -> tuple[float, float, float]:
    """`kelvin_color` scaled so its largest channel is 1 (Blender light colours are 0..1)."""
    rgb = kelvin_color(kelvin)
    m = max(rgb)
    return (rgb[0] / m, rgb[1] / m, rgb[2] / m)


# --------------------------------------------------------------------------------------
# Blender node builders (lazy bpy)
# --------------------------------------------------------------------------------------

NODE_SKY_OUT = "RigSkyColor"
NODE_CLOUD_MIX = "RigClouds"
NODE_CLOUD_THRESH = "RigCloudThreshold"
NODE_TINT = "RigSkyTint"
NODE_BG = "RigBackground"
NODE_SUN_DIR = "RigSunDirection"
NODE_CLAY_STRENGTH = "RigClayStrength"


def _mix_rgba(nt: Any, blend: str = "MIX") -> tuple[Any, Any, Any, Any, Any]:
    from blender_lib._compat import get_socket

    node = nt.nodes.new("ShaderNodeMix")
    node.data_type = "RGBA"
    node.blend_type = blend
    return (
        node,
        get_socket(node.inputs, "Factor_Float", "Factor"),
        get_socket(node.inputs, "A_Color", "A"),
        get_socket(node.inputs, "B_Color", "B"),
        get_socket(node.outputs, "Result_Color", "Result"),
    )


def _math(nt: Any, op: str, a: Any = None, b: Any = None, *, clamp: bool = False) -> Any:
    node = nt.nodes.new("ShaderNodeMath")
    node.operation = op
    node.use_clamp = clamp
    for i, v in enumerate((a, b)):
        if v is None:
            continue
        if isinstance(v, (int, float)):
            node.inputs[i].default_value = float(v)
        else:
            nt.links.new(v, node.inputs[i])
    return node


def _map_range(nt: Any, value: Any, f0: float, f1: float, t0: float = 0.0, t1: float = 1.0) -> Any:
    node = nt.nodes.new("ShaderNodeMapRange")
    node.clamp = True
    nt.links.new(value, node.inputs["Value"])
    node.inputs["From Min"].default_value = float(f0)
    node.inputs["From Max"].default_value = float(f1)
    node.inputs["To Min"].default_value = float(t0)
    node.inputs["To Max"].default_value = float(t1)
    return node


def _direction(nt: Any) -> Any:
    """World-space view direction socket (Texture Coordinate > Generated in a world tree)."""
    tc = nt.nodes.new("ShaderNodeTexCoord")
    norm = nt.nodes.new("ShaderNodeVectorMath")
    norm.operation = "NORMALIZE"
    nt.links.new(tc.outputs["Generated"], norm.inputs[0])
    return norm.outputs["Vector"]


def _sun_dot(nt: Any, direction: Any, sun_vec: Sequence[float]) -> Any:
    sun = nt.nodes.new("ShaderNodeCombineXYZ")
    sun.name = NODE_SUN_DIR
    sun.label = NODE_SUN_DIR
    for key, v in zip(("X", "Y", "Z"), sun_vec, strict=True):
        sun.inputs[key].default_value = float(v)
    dot = nt.nodes.new("ShaderNodeVectorMath")
    dot.operation = "DOT_PRODUCT"
    nt.links.new(direction, dot.inputs[0])
    nt.links.new(sun.outputs["Vector"], dot.inputs[1])
    return dot.outputs["Value"]


def build_clay_sky_color(nt: Any, sun_vec: Sequence[float], cfg: dict[str, Any] | None) -> Any:
    """Node version of `clay_sky_rgb`; returns the colour output socket."""
    c = clay_sky_config(cfg)
    d = _direction(nt)
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(d, sep.inputs[0])
    z = sep.outputs["Z"]
    z_pos = _math(nt, "MAXIMUM", z, 0.0)
    t = _math(nt, "POWER", z_pos.outputs[0], float(c["gradient_power"]))
    grad, fac, a, b, res = _mix_rgba(nt)
    nt.links.new(t.outputs[0], fac)
    a.default_value = (*[float(v) for v in c["horizon_rgb"]], 1.0)
    b.default_value = (*[float(v) for v in c["zenith_rgb"]], 1.0)
    # Sun glow multiplier.
    cos_sun = _math(nt, "MAXIMUM", _sun_dot(nt, d, sun_vec), 0.0)
    powr = _math(nt, "POWER", cos_sun.outputs[0], float(c["glow_power"]))
    glow = _math(nt, "MULTIPLY_ADD", powr.outputs[0], float(c["glow"]))
    glow.inputs[2].default_value = 1.0
    glowed, gfac, ga, gb, gres = _mix_rgba(nt, "MULTIPLY")
    gfac.default_value = 1.0
    nt.links.new(res, ga)
    nt.links.new(glow.outputs[0], gb)
    # Ground below the horizon (hard step at z = 0, like `clay_sky_rgb`).
    above = _math(nt, "GREATER_THAN", z, 0.0)
    final, ffac, fa, fb, fres = _mix_rgba(nt)
    nt.links.new(above.outputs[0], ffac)
    fa.default_value = (*[float(v) for v in c["ground_rgb"]], 1.0)
    nt.links.new(gres, fb)
    strength, sfac, sa, sb, sres = _mix_rgba(nt, "MULTIPLY")
    strength.name = NODE_CLAY_STRENGTH
    sfac.default_value = 1.0
    nt.links.new(fres, sa)
    s = float(c["strength"])
    sb.default_value = (s, s, s, 1.0)
    return sres


def insert_clouds(
    nt: Any, sky_color: Any, sun_vec: Sequence[float], cfg: dict[str, Any] | None
) -> Any:
    """Mix a projected-plane cloud layer over ``sky_color``; returns the new colour socket."""
    c = cloud_config(cfg)
    d = _direction(nt)
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(d, sep.inputs[0])
    zc = _math(nt, "MAXIMUM", sep.outputs["Z"], 0.04)
    u = _math(nt, "DIVIDE", sep.outputs["X"], zc.outputs[0])
    v = _math(nt, "DIVIDE", sep.outputs["Y"], zc.outputs[0])
    uv = nt.nodes.new("ShaderNodeCombineXYZ")
    nt.links.new(u.outputs[0], uv.inputs["X"])
    nt.links.new(v.outputs[0], uv.inputs["Y"])
    uv.inputs["Z"].default_value = float(c["seed"])
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = float(c["scale"])
    noise.inputs["Detail"].default_value = float(c["detail"])
    rough = noise.inputs.get("Roughness")
    if rough is not None:
        rough.default_value = 0.58
    nt.links.new(uv.outputs["Vector"], noise.inputs["Vector"])
    thr = cloud_threshold(float(c["coverage"]))
    soft = float(c["softness"])
    mask = _map_range(nt, noise.outputs["Fac"], thr - soft, thr + soft)
    mask.name = NODE_CLOUD_THRESH
    mask.label = NODE_CLOUD_THRESH
    # Fade into the horizon and keep the sun disc clear.
    horizon = _map_range(nt, sep.outputs["Z"], 0.02, 0.16)
    cos_clear = math.cos(math.radians(float(c["sun_clear_deg"])))
    cos_edge = math.cos(math.radians(float(c["sun_clear_deg"]) * 2.0))
    sun_clear = _map_range(nt, _sun_dot(nt, d, sun_vec), cos_edge, cos_clear, 1.0, 0.0)
    m1 = _math(nt, "MULTIPLY", mask.outputs["Result"], horizon.outputs["Result"])
    m2 = _math(nt, "MULTIPLY", m1.outputs[0], sun_clear.outputs["Result"])
    m3 = _math(nt, "MULTIPLY", m2.outputs[0], float(c["opacity"]))
    # Cloud colour: the sky's own luminance there x brightness x tint (lit by the same sky).
    bw = nt.nodes.new("ShaderNodeRGBToBW")
    nt.links.new(sky_color, bw.inputs["Color"])
    gain = _math(nt, "MULTIPLY", bw.outputs["Val"], float(c["brightness"]))
    tinted, tfac, ta, tb, tres = _mix_rgba(nt, "MULTIPLY")
    tfac.default_value = 1.0
    nt.links.new(gain.outputs[0], ta)
    tb.default_value = (*[float(x) for x in c["tint_rgb"]], 1.0)
    mix, mfac, ma, mb, mres = _mix_rgba(nt)
    mix.name = NODE_CLOUD_MIX
    mix.label = NODE_CLOUD_MIX
    nt.links.new(m3.outputs[0], mfac)
    nt.links.new(sky_color, ma)
    nt.links.new(tres, mb)
    return mres


def finish_world(nt: Any, color: Any, strength: float) -> Any:
    """``color -> tint (neutral) -> Background(strength) -> World Output``."""
    from blender_lib._compat import find_node_by_type, get_socket

    tint, tfac, ta, tb, tres = _mix_rgba(nt, "MULTIPLY")
    tint.name = NODE_TINT
    tint.label = NODE_TINT
    tfac.default_value = 1.0
    tb.default_value = (1.0, 1.0, 1.0, 1.0)
    nt.links.new(color, ta)
    bg = find_node_by_type(nt, "BACKGROUND") or nt.nodes.new("ShaderNodeBackground")
    bg.name = NODE_BG
    bg.label = NODE_BG
    nt.links.new(tres, get_socket(bg.inputs, "Color"))
    get_socket(bg.inputs, "Strength").default_value = float(strength)
    out = find_node_by_type(nt, "OUTPUT_WORLD") or nt.nodes.new("ShaderNodeOutputWorld")
    nt.links.new(get_socket(bg.outputs, "Background"), get_socket(out.inputs, "Surface"))
    return bg


def set_sun_direction(nt: Any, sun_vec: Sequence[float]) -> int:
    """Update every `NODE_SUN_DIR` vector (glow + sun-clear cone) after a per-shot sun cheat."""
    n = 0
    for node in nt.nodes:
        if node.name.startswith(NODE_SUN_DIR):
            for key, v in zip(("X", "Y", "Z"), sun_vec, strict=True):
                node.inputs[key].default_value = float(v)
            n += 1
    return n


def set_cloud_coverage(nt: Any, coverage: float, softness: float | None = None) -> bool:
    node = nt.nodes.get(NODE_CLOUD_THRESH)
    if node is None:
        return False
    lo = node.inputs["From Min"].default_value
    hi = node.inputs["From Max"].default_value
    soft = float(softness) if softness is not None else (hi - lo) / 2.0
    thr = cloud_threshold(coverage)
    node.inputs["From Min"].default_value = thr - soft
    node.inputs["From Max"].default_value = thr + soft
    return True


def set_world_tint(nt: Any, rgb: Sequence[float]) -> bool:
    from blender_lib._compat import get_socket

    node = nt.nodes.get(NODE_TINT)
    if node is None:
        return False
    get_socket(node.inputs, "B_Color", "B").default_value = (*[float(v) for v in rgb], 1.0)
    return True
