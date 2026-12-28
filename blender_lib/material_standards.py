"""Material-family standards: what a believable brick / plaster / metal / glass looks like.

``material_families.py`` gives each family *starting values*; this module says what values are
*allowed*, and checks resolved lookdev materials against it (pure Python + PIL, no ``bpy``):

* **albedo** — median sRGB luminance (0–255, Rec.709 weights) of the albedo map, or of the base
  colour when there is no map. Foliage is measured only where its alpha is solid; a ``tint`` is
  applied as Blender multiplies it in.
* **saturation** — median HSV saturation of the albedo map.
* **roughness** — median of the roughness map when there is one (the scalar is then ignored by
  the shader), else the scalar.
* **metallic** — dielectrics ≤ 0.1, metals ≥ 0.9. Half-metal reads as grey plastic.
* **relief** — families whose surface is visibly uneven need a normal or bump map.

Values that cannot be measured (image missing) are not judged here: the lookdev plan already
warns ``texture_missing``. ``custom`` / ``decal`` / ``emissive`` / ``hook`` materials are not
judged at all.

The same table also gives each family its **geometry group** (``masonry`` / ``wood`` / ...),
which ``detail_metrics`` uses for the Gate 3 per-family relief and bevel rules, so a slot whose
family is declared in ``lookdev.json`` is measured by the rules of that family.

A scene may excuse a material in ``lookdev.json``::

    "standards": {"exceptions": {"SLOT_METAL_IRON": {"codes": ["std_metallic"], "reason": "..."}}}

Excused findings drop to ``info``; an exception without a reason, or one that no longer
matches anything, is reported so stale exceptions get cleaned up.
"""

from __future__ import annotations

import copy
from collections.abc import Mapping
from functools import lru_cache
from pathlib import Path
from typing import Any

import numpy as np

# --------------------------------------------------------------------------- geometry groups

#: Keyword fallback for names no lookdev family is known for (Gate 3 runs per asset).
GEOMETRY_GROUP_KEYWORDS: dict[str, tuple[str, ...]] = {
    # Checked in order: ``SLOT_ROOF_TILE`` is a roof before it is a (floor) tile.
    "roof": ("roof", "shingle", "thatch"),
    "masonry": ("brick", "stone", "tile", "terrazzo", "cobble", "masonry", "plinth"),
    "wood": ("wood", "timber", "plank", "oak", "pine", "bamboo"),
    "metal": ("metal", "iron", "steel", "brass", "copper", "zinc", "chrome", "alumin"),
    "fabric": ("fabric", "cloth", "canvas", "curtain", "textile", "leather"),
    "glass": ("glass", "glazing", "window_pane"),
    "plaster": ("plaster", "stucco", "paint", "concrete", "cement", "render"),
    "bark": ("bark", "trunk"),
    "foliage": ("leaf", "foliage", "grass", "ivy", "hedge", "moss"),
}

#: Gate 3 rules per geometry group (merged on top of the tier budget for faces of that group).
#:
#: ``relief_m`` is the group's characteristic relief (brick joint recess, tile overlap, plank
#: gap, cloth fold). The relief rules (``min_faces_per_m2``, ``min_parts_per_m2``,
#: ``max_plain_area_ratio``) only apply when that relief is at least
#: ``relief_geometry_min_m`` (2 px at the closest camera, `screen_budget`): nearer, it must be
#: modelled; farther, a normal map carries it. ``displacement_satisfies`` lets a displacement
#: modifier/shader stand in for modelled units. ``requirement`` is the craft rule quoted in the
#: finding (docs/DETAIL_BUDGET.md, "v3 matrix").
GEOMETRY_RULES: dict[str, dict[str, Any]] = {
    "masonry": {
        "relief_m": 0.006,
        "min_faces_per_m2": 6.0,
        "min_parts_per_m2": 4.0,
        "max_plain_area_ratio": 0.3,
        "displacement_satisfies": True,
        "requirement": "individual bricks/stones, joints recessed >= 5 mm, per-unit offsets",
        "by_tier": {
            "hero": {
                "max_plain_area_ratio": 0.25,
                "min_parts_per_m2": 4.0,
                "min_faces_per_m2": 6.0,
            },
            "mid": {"max_plain_area_ratio": 0.40, "min_parts_per_m2": 2.0, "min_faces_per_m2": 4.0},
            "small": {
                "max_plain_area_ratio": 0.60,
                "min_parts_per_m2": None,
                "min_faces_per_m2": 4.0,
            },
        },
    },
    "roof": {
        "relief_m": 0.015,
        "min_faces_per_m2": 6.0,
        "min_parts_per_m2": 4.0,
        "displacement_satisfies": True,
        "requirement": "per-tile courses with overlap, uneven rows, chipped or missing tiles",
        "by_tier": {
            "hero": {"min_parts_per_m2": 4.0, "min_faces_per_m2": 6.0},
            "mid": {"min_parts_per_m2": 2.0, "min_faces_per_m2": 4.0},
            "small": {"min_parts_per_m2": None, "min_faces_per_m2": 4.0},
        },
    },
    "wood": {
        "relief_m": 0.003,
        "max_sharp_edge_ratio": 0.3,
        "max_plain_area_ratio": 0.5,
        "requirement": "boards split into planks with gaps, eased edges, end grain",
        "by_tier": {
            "hero": {"max_plain_area_ratio": 0.35, "max_sharp_edge_ratio": 0.25},
            "mid": {"max_plain_area_ratio": 0.50, "max_sharp_edge_ratio": 0.35},
            "small": {"max_plain_area_ratio": None, "max_sharp_edge_ratio": 0.45},
        },
    },
    "metal": {
        "requirement": "rolled/eased edges, seams, bolts or welds",
    },
    "fabric": {
        "relief_m": 0.02,
        "max_sharp_edge_ratio": 0.15,
        "max_plain_area_ratio": 0.2,
        "requirement": "sag under its own weight, folds and creases",
        "by_tier": {
            "hero": {"max_plain_area_ratio": 0.20, "max_sharp_edge_ratio": 0.15},
            "mid": {"max_plain_area_ratio": 0.35, "max_sharp_edge_ratio": 0.20},
            "small": {"max_plain_area_ratio": None, "max_sharp_edge_ratio": None},
        },
    },
    "glass": {
        "max_open_area_ratio": 0.5,
        "requirement": "pane with real thickness, seated in a frame",
    },
    "plaster": {
        "relief_m": 0.004,
        "requirement": "cracks, patches, drips and an uneven skim over the substrate",
        "by_tier": {
            "hero": {"max_plain_area_ratio": 0.30},
            "mid": {"max_plain_area_ratio": 0.50},
            "small": {"max_plain_area_ratio": None},
        },
    },
    "bark": {
        "requirement": "tapered, forked limbs with root flare",
    },
    "foliage": {
        "relief_m": 0.05,
        "max_part_area_m2": 1.5,
        "requirement": "leaf-level clusters on twigs, never one smooth blob",
        "by_tier": {
            "hero": {"max_part_area_m2": 0.25},
            "mid": {"max_part_area_m2": 0.50},
            "small": {"max_part_area_m2": 1.5},
        },
    },
}


def geometry_rules_for_tier(tier: str) -> dict[str, dict[str, Any]]:
    """Resolved per-group Gate 3 geometry rules for screen ``tier`` (strips ``by_tier``)."""
    out: dict[str, dict[str, Any]] = {}
    for group, base in GEOMETRY_RULES.items():
        rule = copy.deepcopy(base)
        by_tier = rule.pop("by_tier", None) or {}
        if tier in by_tier:
            rule.update(by_tier[tier])
        out[group] = rule
    return out


# --------------------------------------------------------------------------- family standards

_DIELECTRIC = "dielectric"
_METAL = "metal"

#: Per family: geometry group, albedo median sRGB luminance range, max median saturation,
#: roughness range, metallic class, and whether a normal/bump map is required.
STANDARDS: dict[str, dict[str, Any]] = {
    "brick_masonry": {
        "group": "masonry",
        "albedo_srgb": (55, 170),
        "max_saturation": 0.8,
        "roughness": (0.6, 0.97),
        "metallic": _DIELECTRIC,
        "relief": True,
    },
    "concrete_aged": {
        "group": "plaster",
        "albedo_srgb": (80, 205),
        "max_saturation": 0.5,
        "roughness": (0.6, 0.97),
        "metallic": _DIELECTRIC,
        "relief": True,
    },
    "aged_plaster": {
        "group": "plaster",
        "albedo_srgb": (110, 236),
        "max_saturation": 0.6,
        "roughness": (0.55, 0.97),
        "metallic": _DIELECTRIC,
        "relief": True,
    },
    "painted_wood": {
        "group": "wood",
        "albedo_srgb": (35, 228),
        "max_saturation": 0.9,
        "roughness": (0.3, 0.85),
        "metallic": _DIELECTRIC,
        "relief": False,
    },
    "bare_wood": {
        "group": "wood",
        "albedo_srgb": (45, 185),
        "max_saturation": 0.85,
        "roughness": (0.35, 0.88),
        "metallic": _DIELECTRIC,
        "relief": True,
    },
    "brushed_metal": {
        "group": "metal",
        "albedo_srgb": (110, 245),
        "max_saturation": 0.6,
        "roughness": (0.12, 0.65),
        "metallic": _METAL,
        "relief": False,
    },
    "painted_metal": {
        "group": "metal",
        "albedo_srgb": (25, 225),
        "max_saturation": 0.9,
        "roughness": (0.3, 0.85),
        "metallic": _DIELECTRIC,
        "relief": False,
    },
    "rusted_metal": {
        "group": "metal",
        "albedo_srgb": (30, 150),
        "max_saturation": 0.85,
        "roughness": (0.6, 0.98),
        "metallic": _DIELECTRIC,
        "relief": True,
    },
    "glazed_ceramic": {
        "group": None,
        "albedo_srgb": (35, 240),
        "max_saturation": 0.9,
        "roughness": (0.03, 0.4),
        "metallic": _DIELECTRIC,
        "relief": False,
    },
    "cotton_fabric": {
        "group": "fabric",
        "albedo_srgb": (30, 236),
        "max_saturation": 0.9,
        "roughness": (0.65, 1.0),
        "metallic": _DIELECTRIC,
        "relief": False,
    },
    "sheer_fabric": {
        "group": "fabric",
        "albedo_srgb": (130, 246),
        "max_saturation": 0.6,
        "roughness": (0.55, 1.0),
        "metallic": _DIELECTRIC,
        "relief": False,
    },
    "wet_asphalt": {
        "group": None,
        "albedo_srgb": (12, 95),
        "max_saturation": 0.4,
        "roughness": (0.05, 0.85),
        "metallic": _DIELECTRIC,
        "relief": True,
    },
    "clay_tile": {
        "group": "roof",
        "albedo_srgb": (35, 165),
        "max_saturation": 0.8,
        "roughness": (0.55, 0.97),
        "metallic": _DIELECTRIC,
        "relief": True,
    },
    "slate": {
        "group": None,
        "albedo_srgb": (20, 115),
        "max_saturation": 0.5,
        "roughness": (0.5, 0.98),
        "metallic": _DIELECTRIC,
        "relief": False,
    },
    "polished_stone": {
        "group": "masonry",
        "albedo_srgb": (60, 228),
        "max_saturation": 0.6,
        "roughness": (0.06, 0.45),
        "metallic": _DIELECTRIC,
        "relief": False,
    },
    "bark": {
        "group": "bark",
        "albedo_srgb": (30, 165),
        "max_saturation": 0.7,
        "roughness": (0.7, 1.0),
        "metallic": _DIELECTRIC,
        "relief": True,
    },
    "foliage": {
        "group": "foliage",
        "albedo_srgb": (25, 170),
        "max_saturation": 0.95,
        "roughness": (0.3, 0.85),
        "metallic": _DIELECTRIC,
        "relief": False,
    },
    "glass": {
        "group": "glass",
        "albedo_srgb": None,
        "max_saturation": None,
        "roughness": (0.0, 0.12),
        "metallic": None,
        "relief": False,
    },
}

#: Families that are never judged (free-form or image-driven).
UNJUDGED_FAMILIES = frozenset({"custom", "decal", "emissive"})
UNJUDGED_KINDS = frozenset({"decal", "image_sphere", "hook"})

DIELECTRIC_MAX_METALLIC = 0.1
METAL_MIN_METALLIC = 0.9


def family_group(family: str | None) -> str | None:
    """Geometry group of a lookdev family (``None`` when it has no geometry rules)."""
    if not family:
        return None
    std = STANDARDS.get(family)
    return std["group"] if std else None


@lru_cache(maxsize=4096)
def keyword_group(name: str) -> str | None:
    """Geometry group guessed from a slot/material name (``SLOT_BRICK_RED`` → masonry)."""
    low = name.lower()
    for group, words in GEOMETRY_GROUP_KEYWORDS.items():
        if any(w in low for w in words):
            return group
    return None


def geometry_group(name: str, family_map: Mapping[str, str] | None = None) -> str | None:
    """Group for a face's material: its declared lookdev family first, then its name.

    A family without geometry rules (slate, asphalt, ceramic) does not remove the group the
    name implies, e.g. ``SLOT_MOSSY_COBBLE`` with an asphalt shader is still judged as masonry.
    """
    if family_map and name in family_map:
        # Weathered stone shares concrete's shader in the hillside scene. Its physical
        # joints and individual units still need the masonry construction checks.
        if family_map[name] == "concrete_aged" and name.upper().startswith("SLOT_STONE_"):
            return "masonry"
        group = family_group(family_map[name])
        if group:
            return group
    return keyword_group(name)


# --------------------------------------------------------------------------- measuring


def _srgb_to_linear(c: np.ndarray | float) -> np.ndarray | float:
    c = np.asarray(c, dtype=np.float64)
    out = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    return out


def _linear_to_srgb(c: float) -> float:
    c = max(0.0, min(1.0, float(c)))
    return c * 12.92 if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055


def _luma_srgb(rgb: np.ndarray) -> np.ndarray:
    return 0.2126 * rgb[..., 0] + 0.7152 * rgb[..., 1] + 0.0722 * rgb[..., 2]


@lru_cache(maxsize=256)
def _image_stats(path: str, mtime: float, alpha_path: str | None) -> dict[str, float] | None:
    from PIL import Image

    del mtime  # cache key only
    with Image.open(path) as img:
        rgba = np.asarray(img.convert("RGBA"), dtype=np.float32)
        has_alpha = "A" in img.getbands()
    mask = np.ones(rgba.shape[:2], dtype=bool)
    if alpha_path:
        with Image.open(alpha_path) as a_img:
            a = np.asarray(a_img.convert("L"), dtype=np.float32)
        if a.shape == mask.shape:
            mask = a > 127
    elif has_alpha:
        mask = rgba[..., 3] > 127
    if mask.sum() < 16:
        return None
    rgb = rgba[..., :3][mask]
    mx, mn = rgb.max(axis=-1), rgb.min(axis=-1)
    sat = np.where(mx > 0, (mx - mn) / np.maximum(mx, 1.0), 0.0)
    return {
        "luma": float(np.median(_luma_srgb(rgb))),
        "saturation": float(np.median(sat)),
        "gray_median": float(np.median(rgb.mean(axis=-1)) / 255.0),
    }


def image_stats(path: Path, alpha_path: Path | None = None) -> dict[str, float] | None:
    """Median luminance (sRGB 0–255), saturation and grey value of an image (masked by alpha)."""
    if not path.is_file():
        return None
    alpha = str(alpha_path) if alpha_path and alpha_path.is_file() else None
    try:
        return _image_stats(str(path), path.stat().st_mtime, alpha)
    except (OSError, ValueError, ImportError):  # unreadable / placeholder / no PIL inside Blender
        return None


def _tint_factor(tint: Any) -> float:
    """Luminance factor a linear RGB tint applies (Blender multiplies it in linear space)."""
    if tint is None:
        return 1.0
    if isinstance(tint, str):
        from blender_lib.material_families import hex_to_rgba

        r, g, b, _ = hex_to_rgba(tint)
    else:
        r, g, b = (float(v) for v in list(tint)[:3])
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def measure_material(rec: Mapping[str, Any], scene_dir: Path) -> dict[str, Any]:
    """What the standard judges, measured from a resolved plan material record."""
    from blender_lib.material_families import color_to_rgba

    files = rec.get("files") or {}
    missing = set(rec.get("missing_maps") or [])
    flat = bool(rec.get("flat_fallback"))
    out: dict[str, Any] = {"albedo_source": None, "roughness_source": "scalar"}
    alb = files.get("albedo")
    stats = None
    if alb:
        alpha = files.get("alpha")
        stats = image_stats(scene_dir / alb, scene_dir / alpha if alpha else None)
    if stats is not None:
        luma = stats["luma"]
        factor = _tint_factor(rec.get("tint"))
        if factor != 1.0:
            lin = float(_srgb_to_linear(luma / 255.0)) * factor
            luma = _linear_to_srgb(lin) * 255.0
        out.update(albedo_srgb=round(luma, 1), saturation=round(stats["saturation"], 3))
        out["albedo_source"] = "map"
    elif (
        not alb
        and not flat
        and "albedo" not in missing
        and rec.get("kind") in ("solid", "textured")
    ):
        r, g, b, _ = color_to_rgba(rec.get("base_color"), rec.get("base_color_hex", "#9A9389"))
        lum_lin = 0.2126 * r + 0.7152 * g + 0.0722 * b
        out["albedo_srgb"] = round(_linear_to_srgb(lum_lin) * 255.0, 1)
        out["albedo_source"] = "base_color"
    rough = files.get("roughness")
    r_stats = image_stats(scene_dir / rough) if rough else None
    if r_stats is not None:
        out["roughness"] = round(r_stats["gray_median"], 3)
        out["roughness_source"] = "map"
    elif rough or flat or "roughness" in missing:
        # A roughness map drives the shader but cannot be read on this machine.
        out["roughness_source"] = "unmeasured"
    else:
        out["roughness"] = float(rec.get("roughness", 0.5))
    out["metallic"] = float(rec.get("metallic", 0.0))
    out["has_relief_map"] = bool(files.get("normal") or files.get("bump"))
    return out


# --------------------------------------------------------------------------- checking


def _issue(level: str, code: str, message: str, **extra: Any) -> dict[str, Any]:
    return {"level": level, "code": code, "message": message, **extra}


def check_material(rec: Mapping[str, Any], scene_dir: Path) -> list[dict[str, Any]]:
    """Standard violations of one resolved material (all ``error`` before exceptions)."""
    family = str(rec.get("family") or "custom")
    std = STANDARDS.get(family)
    if std is None or family in UNJUDGED_FAMILIES or rec.get("kind") in UNJUDGED_KINDS:
        return []
    name = str(rec["name"])
    m = measure_material(rec, scene_dir)
    out: list[dict[str, Any]] = []

    def bad(code: str, msg: str) -> None:
        out.append(_issue("error", code, f"{name} ({family}): {msg}", material=name))

    alb_range = std.get("albedo_srgb")
    if alb_range and m.get("albedo_srgb") is not None:
        lo, hi = alb_range
        v = m["albedo_srgb"]
        where = "albedo map" if m["albedo_source"] == "map" else "base colour"
        if v < lo:
            bad("std_albedo_dark", f"{where} median sRGB {v:.0f} < {lo} (too dark to be real)")
        elif v > hi:
            bad("std_albedo_bright", f"{where} median sRGB {v:.0f} > {hi} (too bright to be real)")
    max_sat = std.get("max_saturation")
    if max_sat is not None and m.get("saturation") is not None and m["saturation"] > max_sat:
        bad("std_saturation", f"albedo median saturation {m['saturation']:.2f} > {max_sat}")
    r_range = std.get("roughness")
    if r_range and m.get("roughness") is not None:
        lo, hi = r_range
        v = m["roughness"]
        src = "roughness map median" if m["roughness_source"] == "map" else "roughness"
        if v < lo:
            bad("std_roughness_low", f"{src} {v:.2f} < {lo}")
        elif v > hi:
            bad("std_roughness_high", f"{src} {v:.2f} > {hi}")
    met = m["metallic"]
    if std.get("metallic") == _DIELECTRIC and met > DIELECTRIC_MAX_METALLIC:
        bad(
            "std_metallic",
            f"metallic {met:.2f} on a non-metal family (≤ {DIELECTRIC_MAX_METALLIC}); "
            "half-metal reads as grey plastic",
        )
    elif std.get("metallic") == _METAL and met < METAL_MIN_METALLIC:
        bad(
            "std_metallic",
            f"metallic {met:.2f} on a bare-metal family (≥ {METAL_MIN_METALLIC}); use "
            "painted_metal / rusted_metal for coated or corroded iron",
        )
    if std.get("relief") and rec.get("kind") == "textured" and not m["has_relief_map"]:
        bad("std_relief_missing", "no normal or bump map: the surface will read as flat paint")
    return out


def apply_exceptions(
    findings: list[dict[str, Any]],
    exceptions: Mapping[str, Any] | None,
    material_names: set[str],
) -> list[dict[str, Any]]:
    """Downgrade excused findings to ``info``; report bad or stale exceptions."""
    exceptions = dict(exceptions or {})
    used: set[tuple[str, str]] = set()
    out: list[dict[str, Any]] = []
    for f in findings:
        exc = exceptions.get(f["material"])
        codes = set((exc or {}).get("codes") or [])
        reason = str((exc or {}).get("reason") or "").strip()
        if exc and reason and (f["code"] in codes or "*" in codes):
            used.add((f["material"], f["code"] if f["code"] in codes else "*"))
            out.append({**f, "level": "info", "excepted": reason})
        else:
            out.append(f)
    for mat, exc in exceptions.items():
        codes = list((exc or {}).get("codes") or [])
        if not str((exc or {}).get("reason") or "").strip():
            out.append(
                _issue(
                    "error",
                    "std_exception_no_reason",
                    f"standards.exceptions.{mat}: an exception needs a `reason`",
                    material=mat,
                )
            )
            continue
        if mat not in material_names:
            out.append(
                _issue(
                    "warning",
                    "std_exception_unused",
                    f"standards.exceptions.{mat}: no such material",
                    material=mat,
                )
            )
            continue
        for code in codes:
            if (mat, code) not in used:
                out.append(
                    _issue(
                        "warning",
                        "std_exception_unused",
                        f"standards.exceptions.{mat}: {code} no longer fires; remove it",
                        material=mat,
                    )
                )
    return out


def check_materials(
    materials: Mapping[str, Mapping[str, Any]],
    scene_dir: Path,
    standards_cfg: Mapping[str, Any] | None = None,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Check every resolved material; returns (issues, per-material measurements summary)."""
    cfg = dict(standards_cfg or {})
    if cfg.get("enabled", True) is False:
        return [], {"enabled": False}
    findings: list[dict[str, Any]] = []
    judged = 0
    for rec in materials.values():
        f = check_material(rec, scene_dir)
        fam = str(rec.get("family") or "custom")
        if fam in STANDARDS and rec.get("kind") not in UNJUDGED_KINDS:
            judged += 1
        findings.extend(f)
    issues = apply_exceptions(findings, cfg.get("exceptions"), set(materials))
    summary = {
        "enabled": True,
        "judged": judged,
        "violations": sum(1 for i in issues if i["level"] == "error"),
        "excepted": sum(1 for i in issues if i.get("excepted")),
    }
    return issues, summary
