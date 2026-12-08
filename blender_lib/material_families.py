"""Material-family defaults for the generic lookdev (pure Python, no ``bpy``).

Every ``SLOT_*`` material in any scene resolves to one family. A family fixes the shader *kind*
(how the material is built) and physically sensible starting values; a scene's ``lookdev.json``
only overrides what it needs. The numbers are the ones the vintage campus was tuned with
(PR 6 lookdev), so a migrated scene starts where the hand-written script left off.

What values each family is *allowed* to have (albedo / roughness / metallic ranges, required
relief maps, Gate 3 geometry group) lives in ``material_standards.py``; every default here must
pass its own standard (tests check this). Keep the keys stable.
"""

from __future__ import annotations

import re
from typing import Any

# Shader kinds the Blender runtime knows how to build (blender_lib/lookdev_runtime.py).
KINDS = ("textured", "solid", "glass", "foliage", "decal", "image_sphere", "hook")

_BASE: dict[str, Any] = {
    "kind": "textured",
    "base_color_hex": "#9A9389",
    "roughness": 0.72,
    "metallic": 0.0,
    "coat": 0.0,
    "bump": 0.14,
    "normal": 0.70,
    "ao": 0.30,
    "bevel_m": 0.0,
    "grunge_scale": 0.55,
    "grunge": 0.0,
    "translucency": 0.0,
    "transparency": 0.0,
    "emission_strength": 0.0,
}

_MASONRY_WEATHER = {"bevel_m": 0.018, "grunge_scale": 0.35, "grunge": 0.26}
_FINE_WEATHER = {"bevel_m": 0.015, "grunge_scale": 0.55, "grunge": 0.16}

FAMILY_DEFAULTS: dict[str, dict[str, Any]] = {
    # The ten `textures[].material_preset` values of the manifest schema.
    "brick_masonry": {
        "base_color_hex": "#8A4A38",
        "roughness": 0.86,
        "bump": 0.24,
        "normal": 1.18,
        "ao": 0.38,
        **_MASONRY_WEATHER,
    },
    "concrete_aged": {
        "base_color_hex": "#8C8780",
        "roughness": 0.88,
        "bump": 0.20,
        "normal": 0.95,
        "ao": 0.36,
        **_MASONRY_WEATHER,
    },
    "aged_plaster": {
        "base_color_hex": "#D8CDB6",
        "roughness": 0.90,
        "bump": 0.15,
        "normal": 0.70,
        "ao": 0.36,
        **_FINE_WEATHER,
    },
    "painted_wood": {
        "base_color_hex": "#3F6B4E",
        "roughness": 0.62,
        "bump": 0.12,
        "normal": 0.65,
        "ao": 0.32,
        **_FINE_WEATHER,
    },
    "bare_wood": {
        "base_color_hex": "#6B4A30",
        "roughness": 0.70,
        "bump": 0.14,
        "normal": 0.75,
        "ao": 0.34,
        **_FINE_WEATHER,
    },
    # Bare metal is fully metallic with a light base colour (real steel/aluminium reflect
    # 55-65 %); coated or corroded iron is a dielectric (painted_metal / rusted_metal).
    "brushed_metal": {
        "base_color_hex": "#8E8D8A",
        "roughness": 0.38,
        "metallic": 1.0,
        "bump": 0.10,
        "normal": 0.55,
        "ao": 0.30,
        **_FINE_WEATHER,
    },
    "glazed_ceramic": {
        "base_color_hex": "#D9D2C2",
        "roughness": 0.22,
        "coat": 0.55,
        "bump": 0.05,
        "normal": 0.30,
        "ao": 0.20,
    },
    "cotton_fabric": {
        "base_color_hex": "#B9A98E",
        "roughness": 0.90,
        "bump": 0.14,
        "normal": 0.65,
        "ao": 0.15,
    },
    "wet_asphalt": {
        "base_color_hex": "#2E2F31",
        "roughness": 0.30,
        "bump": 0.20,
        "normal": 0.90,
        "ao": 0.30,
        "grunge_scale": 0.35,
        "grunge": 0.20,
    },
    "custom": {},
    # Families the presets do not cover.
    "clay_tile": {
        "base_color_hex": "#6E3F2E",
        "roughness": 0.80,
        "bump": 0.25,
        "normal": 1.25,
        "ao": 0.40,
        "bevel_m": 0.025,
        "grunge_scale": 0.35,
        "grunge": 0.26,
    },
    "slate": {
        "base_color_hex": "#2C332F",
        "roughness": 0.88,
        "bump": 0.08,
        "normal": 0.45,
        "ao": 0.20,
    },
    "polished_stone": {
        "base_color_hex": "#A8A39A",
        "roughness": 0.40,
        "bump": 0.08,
        "normal": 0.50,
        "ao": 0.22,
    },
    "bark": {
        "base_color_hex": "#5A4B3C",
        "roughness": 0.92,
        "bump": 0.25,
        "normal": 1.15,
        "ao": 0.35,
    },
    "sheer_fabric": {
        "base_color_hex": "#F2E8D2",
        "roughness": 0.85,
        "bump": 0.14,
        "normal": 0.65,
        "ao": 0.15,
        "translucency": 0.56,
        "translucency_tint_hex": "#FFF0C7",
        "transparency": 0.20,
    },
    "painted_metal": {
        "base_color_hex": "#3A3D3B",
        "roughness": 0.55,
        "bump": 0.12,
        "normal": 0.65,
        "ao": 0.30,
        **_FINE_WEATHER,
    },
    "rusted_metal": {
        "base_color_hex": "#6A4030",
        "roughness": 0.82,
        "bump": 0.22,
        "normal": 1.0,
        "ao": 0.34,
        **_FINE_WEATHER,
    },
    "glass": {
        "kind": "glass",
        "tint_hex": "#E6F5F2",
        "min_refl": 0.14,
        "max_refl": 0.88,
        "roughness": 0.028,
        "waviness": 0.012,
    },
    "foliage": {
        "kind": "foliage",
        "base_color_hex": "#5E8A3A",
        "roughness": 0.58,
        "ao": 0.28,
        "translucency": 0.45,
        "translucency_tint_hex": "#B5BD3A",
    },
    "emissive": {"base_color_hex": "#FFB060", "emission_strength": 2.0},
    "decal": {"kind": "decal", "roughness": 0.72},
}

# Slot-name keywords → family, first match wins (decals are never guessed: they need an image).
# Only used when neither lookdev.json nor a
# manifest texture says which family a slot is.
_KEYWORDS: tuple[tuple[str, str], ...] = (
    (r"GLASS|WINDOW_PANE", "glass"),
    (r"LEAF|FOLIAGE|IVY|HEDGE|GRASS|MOSS(?!Y)", "foliage"),
    (r"CURTAIN|SHEER|VOILE|GAUZE", "sheer_fabric"),
    (r"ROOF|TILE", "clay_tile"),
    (r"BRICK", "brick_masonry"),
    (r"CHALKBOARD|SLATE|BLACKBOARD", "slate"),
    (r"TERRAZZO|MARBLE|POLISHED", "polished_stone"),
    # Road markings are worn off-white matte paint: plaster's look, not the asphalt under them.
    (r"ROAD_PAINT|ROAD_MARKING|LINE_PAINT", "aged_plaster"),
    (r"ASPHALT|ROAD", "wet_asphalt"),
    (r"CONCRETE|COBBLE|STONE|PLINTH|PAVING|CURB", "concrete_aged"),
    (r"BARK|TRUNK", "bark"),
    (r"RUST|CORRODED", "rusted_metal"),
    (r"IRON|CAST", "painted_metal"),
    (r"METAL|STEEL|BRASS|COPPER|ALUMIN|CHROME|ZINC", "brushed_metal"),
    (r"CERAMIC|ENAMEL|PORCELAIN|JAR|GLAZE", "glazed_ceramic"),
    (r"FABRIC|CLOTH|CANVAS|NOREN|LINEN|COTTON", "cotton_fabric"),
    (r"PLASTER|STUCCO|WALL", "aged_plaster"),
    (r"PAINT|DADO", "painted_wood"),
    (r"WOOD|CEDAR|DESK|PLANK|FLOOR|TIMBER", "bare_wood"),
    (r"LAMP|GLOW|NEON|EMISSI|LANTERN", "emissive"),
)


def family_from_slot_name(slot: str) -> str | None:
    """Best-guess family for ``SLOT_*`` name, or ``None`` when no keyword matches."""
    up = slot.upper()
    for pattern, family in _KEYWORDS:
        if re.search(pattern, up):
            return family
    return None


def family_defaults(family: str) -> dict[str, Any]:
    """Full default parameter set of ``family`` (unknown families fall back to ``custom``)."""
    out = dict(_BASE)
    out.update(FAMILY_DEFAULTS.get(family, {}))
    return out


def hex_to_rgba(value: str, alpha: float = 1.0) -> tuple[float, float, float, float]:
    """``#RRGGBB`` (sRGB) → linear RGBA, the space Blender colour sockets expect."""
    h = value.lstrip("#")
    if len(h) != 6:
        raise ValueError(f"expected #RRGGBB, got {value!r}")

    def _lin(c: float) -> float:
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    r, g, b = (int(h[i : i + 2], 16) / 255.0 for i in (0, 2, 4))
    return (_lin(r), _lin(g), _lin(b), float(alpha))


def color_to_rgba(value: Any, default_hex: str = "#9A9389") -> tuple[float, float, float, float]:
    """A config colour (``#RRGGBB`` sRGB or a linear list) → linear RGBA; None → default."""
    if value is None:
        return hex_to_rgba(default_hex)
    if isinstance(value, str):
        return hex_to_rgba(value)
    vals = [float(v) for v in value]
    return (vals[0], vals[1], vals[2], vals[3] if len(vals) > 3 else 1.0)


def color_to_hex(value: Any, default_hex: str) -> str:
    """A config colour → ``#RRGGBB`` sRGB (for library builders that take hex)."""
    if value is None:
        return default_hex
    if isinstance(value, str):
        return value

    def _srgb(c: float) -> int:
        c = max(0.0, min(1.0, float(c)))
        s = c * 12.92 if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055
        return round(s * 255)

    r, g, b = (_srgb(v) for v in list(value)[:3])
    return f"#{r:02X}{g:02X}{b:02X}"
