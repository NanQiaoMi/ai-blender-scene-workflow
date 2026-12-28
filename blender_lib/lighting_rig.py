"""Manifest-driven lighting rig, per-shot light plan and reference-matched tone solver (Q4/D5).

Replaces hand-written sky/fill/practical blocks in render scripts with one call that reads
``manifest["lighting"]["rig"]`` (schema: ``lighting.rig``)::

    rig = build_lighting_rig(manifest, scene, mood="day")
    for cam in manifest["cameras"]:
        apply_shot_lighting(scene, rig, cam)                  # sun/fills/practicals/haze per shot
        auto_expose_camera(scene, cam_obj, reference_image=ref, rig_info=rig)  # tone solver

Design rules (see docs/MODELING_CRAFT_GUIDE.md, "Q4 光影"):

* The sun is the Nishita sky's own sun disc — one physically consistent light, no SUN lamp
  stacked on top (that double-lights and flattens). EEVEE clay probes are the exception: the
  sky disc casts no shadow there, so `setup_clay_lighting` keys the clay with a SUN lamp under
  a *directional* analytic skylight (`sky_clouds`), calibrated against the sky's irradiance.
* Shadow fill comes from the sky. Cycles already bounces light (8 diffuse bounces), so bounce
  cards are **off by default**: a card is lit only for a camera whose
  ``shot_spec.lighting_targets.fill_lights`` names it with a written reason.
* Practicals are **off in daylight sun setups** (mood ``day`` with the sun above the horizon)
  unless the shot asks for them (``lighting_targets.practicals``); at dusk they scale with
  ``practicals_dusk_scale``.
* Haze (compositor mist / clay haze volume cube) appears only when the shot requests aerial
  perspective (``lighting_targets.aerial_perspective``).
* Foliage shadows come from real tree geometry: ``foliage_shadows: "geometry"`` (default)
  places a camera-invisible instance of a manifest tree on the sun ray; ``"gobo"`` keeps the
  procedural ellipse card as a fallback.
* Tone is measured, not typed: `auto_expose_camera` (mode ``solve_tone``) renders low-res
  previews and steps exposure, sky, sun, colour temperature and look with `tone_solver`.

Pure helpers (`dapple_gobo_alpha`, `rig_config`, `shot_light_plan`, `parse_kelvin`,
`pick_sun_candidate`, `tree_shadow_origin`, ...) import no `bpy` and are unit tested.
"""

from __future__ import annotations

import contextlib
import math
import re
import tempfile
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import numpy as np

from blender_lib._compat import ensure_collection, hex_to_rgba
from blender_lib.lighting_plan import exposure_step, resolve_sun, sun_vector
from blender_lib.tone_stats import tone_stats

RIG_COLLECTION = "05_Lights_Cam"
GOBO_COLLECTION = "06_Atmosphere"
CLAY_SUN_NAME = "Rig_ClaySun"
FOLIAGE_MODES = ("geometry", "gobo", "off")
MIN_FILL_REASON_CHARS = 8

DEFAULT_RIG: dict[str, Any] = {
    "sky": {
        "sun_intensity": 0.8,
        "strength": 1.0,
        "air_density": 1.45,
        "dust_density": 2.0,
        "ozone_density": 1.6,
        "kelvin": 6500.0,
        "clouds": {"coverage": 0.3},
    },
    "sun": {"kelvin": 4800.0},
    "practicals_day_scale": 0.25,
    "practicals_dusk_scale": 1.0,
    "bounce_cards": [],
    "gobos": [],
    "foliage_shadows": "geometry",
    "look": "AgX - Base Contrast",
    "clay": {},
    "aerial_mist_strength": 0.18,
    "exposure": {
        "mode": "solve_tone",
        "fallback_ev": -1.0,
        "target_p50": 0.14,
        "preview_scale": 0.25,
        "preview_samples": 16,
        "iterations": 3,
        "tolerance_stops": 0.15,
    },
    "tone_solver": {},
}


# Legacy uniform clay dome (pre-D5). Kept for `clay_sun_energy` callers; probe frames now use
# the directional skylight in `sky_clouds` (the uniform dome lit every face alike = haze).
CLAY_DOME_RGB: tuple[float, float, float] = (0.72, 0.80, 0.92)
CLAY_DOME_STRENGTH = 0.22
CLAY_SUN_TO_SKY_RATIO = 10.0


def clay_sun_energy(
    dome_rgb: Sequence[float] = CLAY_DOME_RGB,
    dome_strength: float = CLAY_DOME_STRENGTH,
    sun_to_sky_ratio: float = CLAY_SUN_TO_SKY_RATIO,
) -> float:
    """SUN lamp irradiance (W/m^2) giving ``sun_to_sky_ratio`` x a uniform dome's irradiance.

    A uniform background of radiance ``L`` lights an unoccluded horizontal plane with
    ``E = pi * L``; ``L`` is the Rec.709 luminance of ``dome_rgb`` times ``dome_strength``.
    """
    r, g, b = (float(c) for c in dome_rgb)
    luminance = 0.2126 * r + 0.7152 * g + 0.0722 * b
    return float(sun_to_sky_ratio) * math.pi * float(dome_strength) * luminance


def rig_config(lighting_cfg: dict[str, Any]) -> dict[str, Any]:
    """Merge ``lighting.rig`` over `DEFAULT_RIG` (one level deep for dict blocks)."""
    user = dict(lighting_cfg.get("rig") or {})
    merged: dict[str, Any] = {}
    for key, default in DEFAULT_RIG.items():
        val = user.get(key, default)
        if isinstance(default, dict) and isinstance(val, dict):
            val = {**default, **val}
        merged[key] = val
    for key, val in user.items():
        merged.setdefault(key, val)
    if "dusk" in user:
        merged["dusk"] = dict(user["dusk"])
    if merged.get("foliage_shadows") not in FOLIAGE_MODES:
        raise ValueError(f"lighting.rig.foliage_shadows must be one of {FOLIAGE_MODES}")
    return merged


_KELVIN_RE = re.compile(r"(\d{4,5})\s*K\b", re.IGNORECASE)


def parse_kelvin(text: str | None) -> float | None:
    """First ``NNNNK`` colour temperature in a free-text note (``"深琥珀 ~3000K"`` -> 3000)."""
    if not text:
        return None
    m = _KELVIN_RE.search(str(text))
    if not m:
        return None
    k = float(m.group(1))
    return k if 1500.0 <= k <= 15000.0 else None


def lighting_targets(camera_cfg: dict[str, Any] | None) -> dict[str, Any]:
    return dict(((camera_cfg or {}).get("shot_spec") or {}).get("lighting_targets") or {})


def shot_light_plan(
    camera_cfg: dict[str, Any] | None,
    rig: dict[str, Any],
    sun: dict[str, float],
    mood: str = "day",
) -> dict[str, Any]:
    """Resolve what one shot lights: sun cheat, fills, practicals, haze, clouds, kelvin.

    ``rig`` is `rig_config` output (or a `build_lighting_rig` info dict carrying ``config``);
    ``sun`` the mood's base sun. Pure: the Blender side only applies the result.
    """
    cfg = rig.get("config", rig)
    cam = camera_cfg or {}
    lt = lighting_targets(cam)
    rot = float(cam.get("sun_rotation_override_deg", sun["rotation_deg"]))
    elev = (
        float(lt.get("sun_elevation_deg", sun["elevation_deg"]))
        if mood == "day"
        else float(sun["elevation_deg"])
    )
    size = float(lt.get("sun_size_deg", sun.get("size_deg", 1.0)))
    daylight = mood == "day" and elev > 0.0

    # Fill lights: only those the shot names, with a reason, that the rig defines.
    cards = {str(c["name"]): c for c in cfg.get("bounce_cards") or []}
    fills: list[str] = []
    reasons: dict[str, str] = {}
    rejected: list[dict[str, str]] = []
    for item in lt.get("fill_lights") or []:
        name = str(item.get("name", ""))
        reason = str(item.get("reason", "")).strip()
        if name not in cards:
            rejected.append({"name": name, "why": "not in lighting.rig.bounce_cards"})
        elif len(reason) < MIN_FILL_REASON_CHARS:
            rejected.append({"name": name, "why": "missing written reason"})
        elif not daylight and cards[name].get("sun_driven"):
            rejected.append({"name": name, "why": "sun_driven card is off without sun"})
        else:
            fills.append(name)
            reasons[name] = reason
    # Practicals: auto = off in daylight sun setups, on otherwise.
    prac = dict(lt.get("practicals") or {})
    mode = str(prac.get("mode", "auto"))
    if mode == "on":
        on = bool(str(prac.get("reason", "")).strip()) or not daylight
    elif mode == "off":
        on = False
    else:
        on = not daylight
    scale_key = "practicals_day_scale" if mood == "day" else "practicals_dusk_scale"
    practical_scale = float(cfg.get(scale_key, 1.0)) if on else 0.0

    aerial = lt.get("aerial_perspective")
    if not cam.get("shot_spec"):
        haze: float | None = None  # no replication contract: leave the configured mist alone
    elif isinstance(aerial, dict):
        haze = float(aerial.get("strength", cfg.get("aerial_mist_strength", 0.18)))
    elif aerial is True:
        haze = float(cfg.get("aerial_mist_strength", 0.18))
    else:
        haze = 0.0

    sun_k = parse_kelvin(lt.get("key_color")) or float(
        dict(cfg.get("sun") or {}).get("kelvin", 4800.0)
    )
    sky = dict(cfg.get("sky") or {})
    clouds = dict(sky.get("clouds") or {})
    if "cloud_coverage" in lt:
        clouds["coverage"] = float(lt["cloud_coverage"])
    return {
        "sun_rotation_deg": rot,
        "sun_elevation_deg": elev,
        "sun_size_deg": size,
        "daylight": daylight,
        "fill_lights": fills,
        "fill_reasons": reasons,
        "fill_rejected": rejected,
        "practicals_on": on,
        "practical_scale": practical_scale,
        "aerial_perspective": None if haze is None else max(0.0, min(1.0, haze)),
        "practicals_rejected": mode == "on" and not on,
        "clouds": clouds,
        "sun_kelvin": float(sun_k),
        "key_kelvin": parse_kelvin(lt.get("key_color")),
        "sky_kelvin": float(sky.get("kelvin", 6500.0)),
        "sun_regions": dict(lt.get("sun_regions") or {}),
        "sun_search_deg": float(lt.get("sun_search_deg", 0.0)),
        "min_sun_lit_share": float(lt.get("min_sun_lit_share", 0.0)),
    }


def _circ(a: float, b: float) -> float:
    d = abs(float(a) - float(b)) % 360.0
    return min(d, 360.0 - d)


def sun_search_grid(
    base_rotation_deg: float,
    base_elevation_deg: float,
    window_deg: float,
    *,
    rotation_step_deg: float = 15.0,
    elevation_steps_deg: Sequence[float] = (0.0, 6.0, 12.0),
) -> list[tuple[float, float]]:
    """Candidate ``(rotation, elevation)`` pairs around the planned sun (planned one first)."""
    out: list[tuple[float, float]] = [(float(base_rotation_deg) % 360.0, float(base_elevation_deg))]
    n = int(float(window_deg) // float(rotation_step_deg))
    for de in elevation_steps_deg:
        for k in range(-n, n + 1):
            cand = (
                (float(base_rotation_deg) + k * float(rotation_step_deg)) % 360.0,
                min(70.0, float(base_elevation_deg) + float(de)),
            )
            if cand not in out:
                out.append(cand)
    return out


def pick_sun_candidate(
    samples: Sequence[dict[str, float]],
    base_rotation_deg: float,
    base_elevation_deg: float,
    min_lit_share: float,
) -> dict[str, float]:
    """Closest-to-plan sun whose ray-traced lit share reaches ``min_lit_share``.

    ``samples`` carry ``rotation_deg``, ``elevation_deg``, ``lit_share``. When none reaches the
    minimum, the brightest candidate wins (ties go to the smaller deviation from the plan).
    """
    if not samples:
        raise ValueError("no sun candidates")

    def dev(s: dict[str, float]) -> float:
        return _circ(s["rotation_deg"], base_rotation_deg) + 2.0 * abs(
            float(s["elevation_deg"]) - float(base_elevation_deg)
        )

    ok = [s for s in samples if float(s["lit_share"]) >= float(min_lit_share)]
    if ok:
        return dict(min(ok, key=lambda s: (s.get("region_error", 0.0), dev(s))))
    return dict(max(samples, key=lambda s: (round(float(s["lit_share"]), 4), -dev(s))))


def tree_shadow_origin(
    target: Sequence[float],
    sun_vec: Sequence[float],
    distance_m: float,
    canopy_center_height_m: float,
) -> tuple[float, float, float]:
    """Bottom-centre origin putting a tree's canopy centre ``distance_m`` up the sun ray."""
    c = [float(t) + float(s) * float(distance_m) for t, s in zip(target, sun_vec, strict=True)]
    return (c[0], c[1], c[2] - float(canopy_center_height_m))


def dapple_gobo_alpha(
    size_px: int = 512,
    *,
    seed: int = 7,
    density: float = 0.55,
    leaf_px: tuple[float, float] = (10.0, 26.0),
    soften_px: int = 2,
) -> np.ndarray:
    """Procedural foliage gobo (fallback for ``foliage_shadows: "gobo"``): float32 alpha.

    Elliptical leaves at random orientation are stamped until roughly ``density`` of the card
    is covered, then box-blurred a little so the shadow edge is not aliased. Clusters (twigs)
    keep the pattern from looking like uniform noise.
    """
    if not 0.0 < density < 1.0:
        raise ValueError("density must be in (0, 1)")
    rng = np.random.default_rng(int(seed))
    n = int(size_px)
    alpha = np.zeros((n, n), dtype=np.float32)
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32)
    lo, hi = leaf_px
    attempts = 0
    while float(alpha.mean()) < density and attempts < 20000:
        attempts += 1
        cx, cy = rng.uniform(0, n, size=2)
        for _ in range(int(rng.integers(3, 9))):  # a twig cluster of leaves
            a = float(rng.uniform(lo, hi))
            b = a * float(rng.uniform(0.35, 0.6))
            th = float(rng.uniform(0, math.pi))
            px = (cx + rng.normal(0, hi * 0.9)) % n
            py = (cy + rng.normal(0, hi * 0.9)) % n
            r = int(a) + 2
            x0, x1 = int(max(0, px - r)), int(min(n, px + r + 1))
            y0, y1 = int(max(0, py - r)), int(min(n, py + r + 1))
            if x0 >= x1 or y0 >= y1:
                continue
            dx, dy = xx[y0:y1, x0:x1] - px, yy[y0:y1, x0:x1] - py
            u = dx * math.cos(th) + dy * math.sin(th)
            v = -dx * math.sin(th) + dy * math.cos(th)
            inside = (u / a) ** 2 + (v / b) ** 2 <= 1.0
            alpha[y0:y1, x0:x1] = np.maximum(alpha[y0:y1, x0:x1], inside.astype(np.float32))
    if soften_px > 0:
        k = 2 * int(soften_px) + 1
        pad = np.pad(alpha, soften_px, mode="edge")
        csum = pad.cumsum(0).cumsum(1)
        csum = np.pad(csum, ((1, 0), (1, 0)))
        alpha = (csum[k:, k:] - csum[:-k, k:] - csum[k:, :-k] + csum[:-k, :-k]) / float(k * k)
    # Feather the card border so its square outline never prints on the floor.
    edge = np.minimum.reduce([xx, yy, n - 1 - xx, n - 1 - yy]) / (0.08 * n)
    return np.clip(alpha * np.clip(edge, 0.0, 1.0), 0.0, 1.0).astype(np.float32)


def shadow_cheat_targets(object_names: list[str], prefixes: Any) -> list[str]:
    """Objects whose name starts with one of ``prefixes`` (a shot's ``shadow_cheat_no_cast``)."""
    pre = tuple(str(p) for p in (prefixes or []) if str(p))
    if not pre:
        return []
    return [n for n in object_names if n.startswith(pre)]


def tree_asset_for(gobo: dict[str, Any], manifest: dict[str, Any]) -> str | None:
    """Tree asset a foliage-shadow entry uses: its ``tree_asset`` or the first ``tree_*``."""
    if gobo.get("tree_asset"):
        return str(gobo["tree_asset"])
    for asset in manifest.get("assets") or []:
        aid = str(asset.get("id", ""))
        if aid.startswith("tree_"):
            return aid
    return None


# --------------------------------------------------------------------------------------
# Blender-side helpers (lazy `bpy` imports)
# --------------------------------------------------------------------------------------


def _write_alpha_png(alpha: np.ndarray, path: Path) -> Path:
    import bpy

    path.parent.mkdir(parents=True, exist_ok=True)
    h, w = alpha.shape
    img = bpy.data.images.new(path.stem, width=w, height=h, alpha=True)
    rgba = np.zeros((h, w, 4), dtype=np.float32)
    rgba[..., 3] = alpha[::-1]  # Blender rows start at the bottom
    img.pixels.foreach_set(rgba.ravel())
    img.filepath_raw = str(path)
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)
    return path


def _look_at(obj: Any, target: Sequence[float]) -> None:
    from mathutils import Vector

    direction = Vector(tuple(float(v) for v in target)) - obj.location
    obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def _sky_node(scene: Any) -> Any:
    world = scene.world
    if world is None or world.node_tree is None:
        return None
    return next((n for n in world.node_tree.nodes if n.type == "TEX_SKY"), None)


def set_view_look(scene: Any, look: str) -> str | None:
    """Set an AgX look, trying the 4.x ``"AgX - "`` spelling and the bare 5.x name."""
    vs = getattr(scene, "view_settings", None)
    if vs is None:
        return None
    bare = str(look).removeprefix("AgX - ")
    for cand in (look, bare, f"AgX - {bare}", "AgX - Base Contrast", "Base Contrast"):
        try:
            vs.look = cand
            return cand
        except TypeError:
            continue
    return getattr(vs, "look", None)


def _place_gobo(obj: Any, sun_rotation_deg: float, elevation_deg: float) -> None:
    """Put a gobo card / shadow tree ``distance`` along the sun ray from its target."""
    target = tuple(obj["gobo_target"])
    dist = float(obj["gobo_distance"])
    sv = sun_vector(elevation_deg, sun_rotation_deg)
    if obj.get("rig_role") == "shadow_tree":
        obj.location = tree_shadow_origin(target, sv, dist, float(obj["canopy_center_m"]))
        return
    obj.location = tuple(t + s * dist for t, s in zip(target, sv, strict=True))
    _look_at(obj, target)


def _setup_sky_world(scene: Any, sun: dict[str, float], sky: dict[str, Any]) -> Any:
    """Nishita sky (physical disc) + procedural cloud layer + neutral tint node."""
    from blender_lib import sky_clouds
    from blender_lib._compat import get_socket
    from blender_lib.lighting_env import setup_nishita_sky

    world = setup_nishita_sky(
        {
            "sun_elevation_deg": sun["elevation_deg"],
            "sun_rotation_deg": sun["rotation_deg"],
            "sun_size_deg": sun["size_deg"],
            "sun_disc": True,
            **{k: v for k, v in sky.items() if k not in ("clouds", "kelvin")},
        },
        scene=scene,
    )
    nt = world.node_tree
    tex = next(n for n in nt.nodes if n.type == "TEX_SKY")
    bg = next(n for n in nt.nodes if n.type == "BACKGROUND")
    color = get_socket(tex.outputs, "Color")
    clouds = dict(sky.get("clouds") or {})
    sv = sun_vector(sun["elevation_deg"], sun["rotation_deg"])
    if float(clouds.get("coverage", 0.0)) > 0.0:
        color = sky_clouds.insert_clouds(nt, color, sv, clouds)
    for link in list(nt.links):
        if link.to_node == bg:
            nt.links.remove(link)
    sky_clouds.finish_world(nt, color, float(sky.get("strength", 1.0)))
    return world


def build_lighting_rig(
    manifest: dict[str, Any],
    scene: Any | None = None,
    *,
    mood: str = "day",
    gobo_dir: Path | None = None,
) -> dict[str, Any]:
    """Create sky (+clouds), practicals, bounce cards and foliage shadows from the manifest.

    Every per-shot light starts in its default state (fills off, practicals off in daylight);
    `apply_shot_lighting` switches what a camera's ``shot_spec`` asks for.
    """
    import bpy

    scene = scene if scene is not None else bpy.context.scene
    lighting = manifest["lighting"]
    rig = rig_config(lighting)
    sun = resolve_sun(lighting)
    sky = dict(rig["sky"])
    if mood == "dusk" and rig.get("dusk"):
        dusk = dict(rig["dusk"])
        sky.update(dusk.get("sky", {}))
        sun = {
            **sun,
            "elevation_deg": float(dusk.get("sun_elevation_deg", sun["elevation_deg"])),
            "rotation_deg": float(dusk.get("sun_rotation_deg", sun["rotation_deg"])),
        }
    _setup_sky_world(scene, sun, sky)
    col = ensure_collection(RIG_COLLECTION)
    base_plan = shot_light_plan(None, rig, sun, mood)

    # Practicals: one source of truth (manifest); daylight auto-off, scaled by mood otherwise.
    practicals: list[str] = []
    for item in lighting.get("practical_lights", []):
        name = item["name"]
        obj = bpy.data.objects.get(name)
        if obj is None:
            data = bpy.data.lights.new(name, type=item["type"])
            obj = bpy.data.objects.new(name, data)
            col.objects.link(obj)
        data = obj.data
        data.color = hex_to_rgba(item["color_hex"])[:3]
        if "radius_m" in item and hasattr(data, "shadow_soft_size"):
            data.shadow_soft_size = float(item["radius_m"])
        obj.location = tuple(float(v) for v in item["location_m"])
        obj["rig_role"] = "practical"
        obj["base_energy"] = float(item["energy"])
        data.energy = float(item["energy"]) * base_plan["practical_scale"]
        practicals.append(name)

    # Bounce cards: defined once, dark until a shot's shot_spec names them with a reason.
    cards: list[str] = []
    for card in rig.get("bounce_cards", []):
        name = card["name"]
        obj = bpy.data.objects.get(name)
        if obj is None:
            data = bpy.data.lights.new(name, type="AREA")
            obj = bpy.data.objects.new(name, data)
            col.objects.link(obj)
        data = obj.data
        obj["base_energy"] = float(card["energy"])
        data.energy = 0.0
        data.size = float(card.get("size_m", 2.0))
        data.color = hex_to_rgba(card.get("color_hex", "#FFD9A8"))[:3]
        obj.location = tuple(float(v) for v in card["location_m"])
        _look_at(obj, card["target_m"])
        for attr in ("visible_camera", "visible_glossy"):
            if hasattr(obj, attr):
                setattr(obj, attr, False)
        obj["rig_role"] = "bounce"
        cards.append(name)

    gobos = _build_foliage_shadows(manifest, rig, sun, mood, gobo_dir)
    look = set_view_look(scene, rig["look"])
    base_tone = {
        "sky_strength": float(sky.get("strength", 1.0)),
        "sun_intensity": float(sky.get("sun_intensity", 1.0)),
        "look": rig["look"],
    }
    return {
        "base_tone": base_tone,
        "mood": mood,
        "sun": sun,
        "config": rig,
        "practicals": practicals,
        "practical_scale": base_plan["practical_scale"],
        "bounce_cards": cards,
        "gobos": gobos,
        "foliage_shadows": rig["foliage_shadows"],
        "look": look,
        "exposure": dict(rig["exposure"]),
        "tone_solver": dict(rig.get("tone_solver") or {}),
        "backend": "nishita",
    }


def _tree_template(asset_id: str) -> Any:
    """Shadow-only copies of a tree asset's meshes (instancing source for shadow trees).

    Camera visibility must sit on the meshes: an instancing empty does not pass its own on, and
    the street trees share the asset's library collection, so that one has to stay visible.
    """
    import bpy
    from mathutils import Matrix

    name = f"_RigShadowTree_{asset_id}"
    tmpl = bpy.data.collections.get(name)
    if tmpl is not None:
        return tmpl
    lib = bpy.data.collections.get(f"_InstLib_{asset_id}")
    if lib is not None:
        sources, inv = list(lib.all_objects), Matrix.Identity(4)
    else:
        root = bpy.data.objects.get(f"{asset_id}_root") or bpy.data.objects.get(asset_id)
        if root is None:
            return None
        sources, inv = [root, *root.children_recursive], root.matrix_world.inverted()
    tmpl = bpy.data.collections.new(name)
    for src in sources:
        if src.type != "MESH":
            continue
        dup = src.copy()  # linked duplicate: shares mesh data, no memory cost
        tmpl.objects.link(dup)
        dup.parent = None
        dup.matrix_world = inv @ src.matrix_world
        for attr in ("visible_camera", "visible_glossy", "visible_transmission"):
            if hasattr(dup, attr):
                setattr(dup, attr, False)
    return tmpl


def _collection_bounds(col: Any) -> tuple[float, float]:
    """(height, canopy-centre height) of a template collection in its own space."""
    from mathutils import Vector

    zs: list[float] = []
    for obj in col.all_objects:
        if obj.type != "MESH":
            continue
        for corner in obj.bound_box:
            zs.append((obj.matrix_world @ Vector(corner)).z)
    if not zs:
        return 6.0, 4.0
    top, bottom = max(zs), min(zs)
    return top - bottom, bottom + 0.65 * (top - bottom)


def _build_foliage_shadows(
    manifest: dict[str, Any],
    rig: dict[str, Any],
    sun: dict[str, float],
    mood: str,
    gobo_dir: Path | None,
) -> list[str]:
    """Shadow trees (geometry) or ellipse gobo cards (fallback) riding the sun ray."""
    import bpy

    from blender_lib.lighting_env import add_alpha_gobo_card

    for obj in bpy.data.objects:
        if obj.get("rig_role") in ("gobo", "shadow_tree"):
            obj.hide_render = True
    mode = rig["foliage_shadows"]
    if mood != "day" or mode == "off":
        return []
    out_dir = Path(gobo_dir) if gobo_dir else Path(tempfile.gettempdir()) / "ai_blender_gobos"
    made: list[str] = []
    for g in rig.get("gobos", []):
        target = tuple(float(v) for v in g["target_m"])
        dist = float(g.get("distance_m", 3.0))
        obj = None
        tmpl = None
        if mode == "geometry":
            tree_id = tree_asset_for(g, manifest)
            tmpl = _tree_template(tree_id) if tree_id else None
            if tmpl is None:
                print(f"[rig] {g['name']}: no tree geometry ({tree_id!r}); using the ellipse gobo")
        if tmpl is not None:
            name = f"{g['name']}_ShadowTree"
            obj = bpy.data.objects.get(name)
            if obj is None:
                obj = bpy.data.objects.new(name, None)
                obj.instance_type = "COLLECTION"
                obj.instance_collection = tmpl
                ensure_collection(GOBO_COLLECTION).objects.link(obj)
            height, canopy = _collection_bounds(tmpl)
            scale = float(g.get("scale", 1.0))
            obj.scale = (scale, scale, scale)
            rng = np.random.default_rng(int(g.get("seed", 7)))
            obj.rotation_euler = (0.0, 0.0, float(rng.uniform(0.0, 2.0 * math.pi)))
            obj["rig_role"] = "shadow_tree"
            obj["canopy_center_m"] = canopy * scale
        else:
            png = out_dir / f"{g['name']}.png"
            alpha = dapple_gobo_alpha(
                int(g.get("resolution_px", 512)),
                seed=int(g.get("seed", 7)),
                density=float(g.get("density", 0.55)),
            )
            _write_alpha_png(alpha, png)
            obj = bpy.data.objects.get(g["name"])
            if obj is None:
                obj = add_alpha_gobo_card(
                    g["name"],
                    png,
                    light_location=target,
                    target_location=(target[0], target[1], target[2] - 1.0),
                    distance_from_light_m=0.0,
                    size_m=float(g.get("size_m", 4.0)),
                    collection_name=GOBO_COLLECTION,
                )
            obj["rig_role"] = "gobo"
            for attr in ("visible_glossy", "visible_diffuse"):
                if hasattr(obj, attr):
                    setattr(obj, attr, False)
        obj.hide_render = False
        obj["gobo_target"] = list(target)
        obj["gobo_distance"] = dist
        _place_gobo(obj, sun["rotation_deg"], sun["elevation_deg"])
        made.append(obj.name)
    return made


def _apply_shadow_cheat(camera_cfg: dict[str, Any]) -> list[str]:
    """Stop the shot's ``shadow_cheat_no_cast`` objects casting shadows; restore the last shot's.

    A collection-instance empty passes its shadow visibility on to the instanced meshes, so
    naming an instance id works as well as naming a real object.
    """
    import bpy

    for obj in bpy.data.objects:
        if obj.get("shadow_cheat"):
            obj.visible_shadow = True
            del obj["shadow_cheat"]
    names = shadow_cheat_targets(
        [o.name for o in bpy.data.objects], camera_cfg.get("shadow_cheat_no_cast")
    )
    hidden: list[str] = []
    for name in names:
        obj = bpy.data.objects[name]
        if getattr(obj, "visible_shadow", False):
            obj.visible_shadow = False
            obj["shadow_cheat"] = True
            hidden.append(name)
    return hidden


def _compositor_trees(scene: Any) -> list[Any]:
    trees = []
    for attr in ("compositing_node_group", "node_tree"):
        tree = getattr(scene, attr, None)
        if tree is not None:
            trees.append(tree)
    return trees


def set_aerial_mist(scene: Any, strength: float) -> bool:
    """Set the compositor mist mix (`configure_cycles_and_compositor`) for this shot."""
    found = False
    for tree in _compositor_trees(scene):
        node = tree.nodes.get("AerialMistStrength")
        if node is not None:
            node.inputs[1].default_value = max(0.0, min(1.0, float(strength)))
            found = True
    return found


CLAY_HAZE_NAME = "Rig_ClayHaze"
CLAY_HAZE_DENSITY_PER_STRENGTH = 0.004  # 1/m extinction at strength 1.0
CLAY_HAZE_RADIUS_M = 300.0  # half-size of the volume cube around the camera
CLAY_HAZE_RGB: tuple[float, float, float] = (0.78, 0.84, 0.92)


def clay_haze_params(strength: float, radius_m: float = CLAY_HAZE_RADIUS_M) -> dict[str, float]:
    """Pure: clay haze volume for one shot (``density`` 0 = no haze object at all).

    The haze is a bounded cube centred on the camera, not a world volume: EEVEE Next (Blender
    4.2+) treats a world volume as infinite, so the sun lamp and the sky are fully absorbed
    before they reach the scene and the frame renders black at any density. ``volumetric_end``
    must reach the cube's far side or haze stops short (froxels end at ``volumetric_end``).
    """
    s = max(0.0, min(1.0, float(strength)))
    radius = max(1.0, float(radius_m))
    return {
        "strength": s,
        "density": CLAY_HAZE_DENSITY_PER_STRENGTH * s,
        "radius_m": radius,
        "volumetric_end_m": radius * math.sqrt(3.0),
    }


def _remove_clay_haze() -> None:
    import bpy

    obj = bpy.data.objects.get(CLAY_HAZE_NAME)
    if obj is not None:
        mesh = obj.data
        bpy.data.objects.remove(obj, do_unlink=True)
        if mesh is not None and mesh.users == 0:
            bpy.data.meshes.remove(mesh)
    mat = bpy.data.materials.get(CLAY_HAZE_NAME)
    if mat is not None and mat.users == 0:
        bpy.data.materials.remove(mat)


def _set_clay_haze(scene: Any, strength: float) -> dict[str, float]:
    """Clay frames: a faint haze volume only when the shot asks for aerial perspective.

    Never a world volume (see `clay_haze_params`). The cube is hidden in the viewport so
    `scene.ray_cast` (probe hits, sun reach) ignores it, and still renders.
    """
    import bpy

    params = clay_haze_params(strength)
    if scene.world is not None and scene.world.node_tree is not None:
        legacy = scene.world.node_tree.nodes.get("RigClayHaze")
        if legacy is not None:
            scene.world.node_tree.nodes.remove(legacy)
    if params["density"] <= 0.0:
        _remove_clay_haze()
        return params

    obj = bpy.data.objects.get(CLAY_HAZE_NAME)
    if obj is None:
        import bmesh

        mesh = bpy.data.meshes.new(CLAY_HAZE_NAME)
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=2.0)
        bm.to_mesh(mesh)
        bm.free()
        obj = bpy.data.objects.new(CLAY_HAZE_NAME, mesh)
        obj["rig_role"] = "clay_haze"
        scene.collection.objects.link(obj)
        for attr in ("visible_shadow", "visible_diffuse", "visible_glossy"):
            if hasattr(obj, attr):
                setattr(obj, attr, False)
        obj.hide_viewport = True
        obj.hide_select = True
    mat = bpy.data.materials.get(CLAY_HAZE_NAME)
    if mat is None:
        mat = bpy.data.materials.new(CLAY_HAZE_NAME)
        mat.use_nodes = True
        nt = mat.node_tree
        for node in list(nt.nodes):
            nt.nodes.remove(node)
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        vol = nt.nodes.new("ShaderNodeVolumeScatter")
        vol.name = "RigClayHaze"
        nt.links.new(vol.outputs[0], out.inputs["Volume"])
    if not obj.data.materials:
        obj.data.materials.append(mat)
    else:
        obj.data.materials[0] = mat
    vol = mat.node_tree.nodes["RigClayHaze"]
    vol.inputs["Density"].default_value = params["density"]
    vol.inputs["Color"].default_value = (*CLAY_HAZE_RGB, 1.0)

    cam = scene.camera
    obj.location = cam.matrix_world.translation.copy() if cam is not None else (0.0, 0.0, 0.0)
    obj.scale = (params["radius_m"],) * 3
    ee = scene.eevee
    if hasattr(ee, "volumetric_end") and ee.volumetric_end < params["volumetric_end_m"]:
        ee.volumetric_end = params["volumetric_end_m"]
    return params


def apply_shot_lighting(
    scene: Any, rig_info: dict[str, Any], camera_cfg: dict[str, Any]
) -> dict[str, Any]:
    """Apply one camera's light plan: sun cheat, fills, practicals, haze, clouds, gobos.

    Also applies the shot's ``shadow_cheat_no_cast`` list (objects that must not throw their
    shadow into this frame, e.g. a wing standing on the sun ray in front of a hero facade).
    """
    import bpy

    from blender_lib import sky_clouds

    _apply_shadow_cheat(camera_cfg)
    plan = shot_light_plan(camera_cfg, rig_info, rig_info["sun"], rig_info["mood"])
    rot, elev = plan["sun_rotation_deg"], plan["sun_elevation_deg"]
    sv = sun_vector(elev, rot)
    node = _sky_node(scene)
    if node is not None:
        if hasattr(node, "sun_rotation"):
            node.sun_rotation = math.radians(rot)
        if hasattr(node, "sun_elevation"):
            node.sun_elevation = math.radians(elev)
        if hasattr(node, "sun_size"):
            node.sun_size = math.radians(plan["sun_size_deg"])
    nt = scene.world.node_tree if scene.world is not None else None
    if nt is not None:
        sky_clouds.set_sun_direction(nt, sv)
        if plan["clouds"]:
            sky_clouds.set_cloud_coverage(nt, float(plan["clouds"].get("coverage", 0.0)))
    clay_sun = bpy.data.objects.get(CLAY_SUN_NAME)
    if clay_sun is not None:
        from mathutils import Vector

        clay_sun.rotation_euler = Vector(sv).to_track_quat("Z", "Y").to_euler()
        clay_sun.data.angle = math.radians(plan["sun_size_deg"])

    for name in rig_info.get("bounce_cards", []):
        obj = bpy.data.objects.get(name)
        if obj is not None:
            on = name in plan["fill_lights"]
            obj.data.energy = float(obj.get("base_energy", 0.0)) if on else 0.0
    for name in rig_info.get("practicals", []):
        obj = bpy.data.objects.get(name)
        if obj is not None and obj.type == "LIGHT":
            obj.data.energy = float(obj.get("base_energy", 0.0)) * plan["practical_scale"]
    for name in rig_info.get("gobos", []):
        obj = bpy.data.objects.get(name)
        if obj is not None:
            _place_gobo(obj, rot, elev)
    _reset_tone(scene, rig_info)
    haze = plan["aerial_perspective"]
    if rig_info.get("backend") == "clay":
        _set_clay_haze(scene, haze or 0.0)
    elif haze is not None:
        set_aerial_mist(scene, haze)
    if plan["practicals_rejected"]:
        print("[rig] practicals mode 'on' in daylight needs a reason; left off")
    for rej in plan["fill_rejected"]:
        print(f"[rig] fill light {rej['name']!r} not lit: {rej['why']}")
    rig_info["shot"] = plan
    return plan


def _reset_tone(scene: Any, rig_info: dict[str, Any]) -> None:
    """Undo the previous shot's solved sky/sun/tint/look before this shot is set up."""
    import bpy

    from blender_lib import sky_clouds

    base = rig_info.get("base_tone")
    if not base:
        return
    nt = scene.world.node_tree if scene.world is not None else None
    if nt is not None:
        bg = nt.nodes.get(sky_clouds.NODE_BG)
        if bg is not None:
            bg.inputs["Strength"].default_value = base["sky_strength"]
        sky_clouds.set_world_tint(nt, (1.0, 1.0, 1.0))
    node = _sky_node(scene)
    if node is not None and hasattr(node, "sun_intensity") and "sun_intensity" in base:
        node.sun_intensity = base["sun_intensity"]
    lamp = bpy.data.objects.get(CLAY_SUN_NAME)
    if lamp is not None and "clay_sun_energy" in base:
        lamp.data.energy = base["clay_sun_energy"]
    set_view_look(scene, base["look"])
    rig_info.pop("tone_params", None)
    rig_info.pop("tone_start", None)


def apply_shot_sun(scene: Any, rig_info: dict[str, Any], camera_cfg: dict[str, Any]) -> float:
    """Backwards-compatible wrapper: `apply_shot_lighting`, returning the sun rotation."""
    return float(apply_shot_lighting(scene, rig_info, camera_cfg)["sun_rotation_deg"])


# ----------------------------------------------------------------------------- clay probes


def configure_eevee_preview(scene: Any) -> dict[str, Any]:
    """EEVEE settings that let sky light be occluded (no flat, fog-like ambient) + sun shadows.

    Blender 4.2+ (EEVEE Next): screen-space ray tracing with fast GI (horizon scan) gives
    contact occlusion of the world light; 4.1 and older use GTAO + soft shadows.
    """
    ee = scene.eevee
    applied: dict[str, Any] = {}
    for attr, val in (
        ("use_raytracing", True),
        ("ray_tracing_method", "SCREEN"),
        ("use_fast_gi", True),
        ("fast_gi_method", "GLOBAL_ILLUMINATION"),
        ("fast_gi_distance", 2.5),
        ("use_shadows", True),
        ("shadow_ray_count", 2),
        ("shadow_step_count", 8),
        ("use_gtao", True),
        ("gtao_distance", 2.5),
        ("use_soft_shadows", True),
        # Off: on Blender 4.5 EEVEE it made object volumes (the clay haze cube) render as if
        # absent; a faint uniform haze needs no self-shadowing.
        ("use_volumetric_shadows", False),
    ):
        if hasattr(ee, attr):
            try:
                setattr(ee, attr, val)
                applied[attr] = val
            except (TypeError, AttributeError, ValueError):
                continue
    opts = getattr(ee, "ray_tracing_options", None)
    if opts is not None and hasattr(opts, "resolution_scale"):
        with contextlib.suppress(TypeError):
            opts.resolution_scale = "2"
    return applied


def setup_clay_lighting(
    scene: Any, rig_info: dict[str, Any], camera_cfg: dict[str, Any]
) -> dict[str, Any]:
    """EEVEE clay key: directional analytic skylight (+clouds) and a calibrated SUN lamp.

    Call after `build_lighting_rig`; then `apply_shot_lighting` for the camera. The sun lamp
    strength is ``sun_to_sky_ratio`` x the sky's irradiance on the ground, so the sun always
    reads as a clear key with cast shadows instead of drowning in ambient.
    """
    import bpy

    from blender_lib import sky_clouds

    plan = shot_light_plan(camera_cfg, rig_info, rig_info["sun"], rig_info["mood"])
    sv = sun_vector(plan["sun_elevation_deg"], plan["sun_rotation_deg"])
    clay_cfg = sky_clouds.clay_sky_config(dict(rig_info["config"].get("clay") or {}))
    world = bpy.data.worlds.new("_RigClaySky")
    world.use_nodes = True
    nt = world.node_tree
    for node in list(nt.nodes):
        if node.type != "OUTPUT_WORLD":
            nt.nodes.remove(node)
    color = sky_clouds.build_clay_sky_color(nt, sv, clay_cfg)
    if float(plan["clouds"].get("coverage", 0.0)) > 0.0:
        color = sky_clouds.insert_clouds(nt, color, sv, plan["clouds"])
    sky_clouds.finish_world(nt, color, 1.0)
    scene.world = world

    sun_energy = sky_clouds.clay_sun_energy_for_sky(sv, clay_cfg)
    old = bpy.data.objects.get(CLAY_SUN_NAME)
    if old is not None:
        bpy.data.objects.remove(old, do_unlink=True)
    data = bpy.data.lights.new(CLAY_SUN_NAME, "SUN")
    data.energy = float(sun_energy)
    data.color = sky_clouds.lamp_color(plan["sun_kelvin"])
    data.angle = math.radians(plan["sun_size_deg"])
    if hasattr(data, "use_shadow"):
        data.use_shadow = True
    obj = bpy.data.objects.new(CLAY_SUN_NAME, data)
    obj["rig_role"] = "clay_sun"
    scene.collection.objects.link(obj)
    rig_info["backend"] = "clay"
    rig_info["clay"] = {"sky": clay_cfg, "sun_energy": float(sun_energy)}
    rig_info.setdefault("base_tone", {})
    rig_info["base_tone"].update({"sky_strength": 1.0, "clay_sun_energy": float(sun_energy)})
    eevee = configure_eevee_preview(scene)
    shot = apply_shot_lighting(scene, rig_info, camera_cfg)
    return {
        "lighting": "rig+clay_skylight+sun_lamp",
        "sun_rotation_deg": shot["sun_rotation_deg"],
        "sun_elevation_deg": shot["sun_elevation_deg"],
        "sun_lamp": {
            "energy": round(float(sun_energy), 4),
            "kelvin": plan["sun_kelvin"],
            "angle_deg": plan["sun_size_deg"],
        },
        "clay_sky": {
            "strength": clay_cfg["strength"],
            "sun_to_sky_ratio": clay_cfg["sun_to_sky_ratio"],
            "clouds": plan["clouds"],
        },
        "fill_lights": shot["fill_lights"],
        "practicals_on": shot["practicals_on"],
        "aerial_perspective": shot["aerial_perspective"] or 0.0,
        "eevee": eevee,
    }


def _hit_is_see_through(obj: Any, poly_index: int) -> bool:
    """Glass / alpha-cut hits do not block the sun in the reach test."""
    try:
        poly = obj.data.polygons[poly_index]
        mat = obj.material_slots[poly.material_index].material if obj.material_slots else None
    except (AttributeError, IndexError):
        return False
    if mat is None:
        return False
    if "glass" in mat.name.lower():
        return True
    if mat.use_nodes and mat.node_tree is not None:
        for node in mat.node_tree.nodes:
            if node.type != "BSDF_PRINCIPLED":
                continue
            for key in ("Transmission Weight", "Transmission"):
                sock = node.inputs.get(key)
                if sock is not None and not sock.is_linked and sock.default_value > 0.5:
                    return True
    return False


def _placement_key(obj: Any, matrix: Any) -> tuple[Any, ...]:
    """One placed copy of an object. ``ray_cast`` names the object and its matrix, not the
    collection instance it came from."""
    return (obj.name, *(round(matrix[i][j], 3) for i in range(3) for j in range(4)))


def _placements_without(dg: Any, attr: str) -> set[tuple[Any, ...]]:
    """Every placed copy with ray visibility ``attr`` off, which ``ray_cast`` still hits:
    ``visible_shadow`` (``shadow_cheat_no_cast``) or ``visible_camera`` (shadow trees)."""
    keys = set()
    for inst in dg.object_instances:
        owners = [inst.object.original]
        if inst.is_instance and inst.parent is not None:
            owners.append(inst.parent.original)
        if not all(getattr(o, attr, True) for o in owners):
            keys.add(_placement_key(inst.object.original, inst.matrix_world))
    return keys


def _sun_receivers(scene: Any, camera_obj: Any, grid: int):
    """Trace the visible surfaces once. Image coordinates use the top left as origin."""
    import bpy

    dg = bpy.context.evaluated_depsgraph_get()
    frame = camera_obj.data.view_frame(scene=scene)
    mw = camera_obj.matrix_world
    origin = mw.translation
    unseen = _placements_without(dg, "visible_camera")
    points = []
    for i in range(grid):
        for j in range(grid):
            u, v = (i + 0.5) / grid, (j + 0.5) / grid
            p = frame[2] + (frame[1] - frame[2]) * u + (frame[3] - frame[2]) * v
            d = (mw @ p - origin).normalized()
            start = origin
            for _ in range(200):
                hit, loc, nrm, _, obj, matrix = scene.ray_cast(dg, start, d)
                if not (hit and unseen and _placement_key(obj.original, matrix) in unseen):
                    break
                start = loc + d * 0.01
            if hit:
                points.append((u, 1 - v, loc + nrm * 0.01, nrm))
    return dg, points, _placements_without(dg, "visible_shadow")


def _sun_visible(scene, dg, start, nrm, sv, no_shadow=frozenset()) -> bool:
    if nrm.dot(sv) <= 0.0:
        return False
    panes = 0
    for _ in range(200):  # a building that casts no shadow still has many faces to cross
        hit, loc, _, idx, obj, matrix = scene.ray_cast(dg, start, sv)
        if not hit:
            return True
        if not (no_shadow and _placement_key(obj.original, matrix) in no_shadow):
            panes += 1
            if panes > 4 or not _hit_is_see_through(obj, idx):
                return False
        start = loc + sv * 0.01
    return False


def sun_region_stats(hits, regions: dict[str, Any]) -> dict[str, Any]:
    """Score binary shadow rays, never albedo. Every named region gets an equal vote."""
    stats = {}
    for name, target in regions.items():
        x0, y0, x1, y1 = target["region"]
        lo, hi = target["lit_range"]
        if not (0 <= x0 < x1 <= 1 and 0 <= y0 < y1 <= 1 and 0 <= lo <= hi <= 1):
            raise ValueError(f"invalid sun region or lit range: {name}")
        values = [lit for x, y, lit in hits if x0 <= x < x1 and y0 <= y < y1]
        share = sum(values) / len(values) if len(values) >= 4 else None
        error = 1.0 if share is None else max(0.0, lo - share, share - hi)
        stats[name] = {
            "region": [x0, y0, x1, y1],
            "samples": len(values),
            "lit_share": share,
            "error": error,
            "lit_range": [lo, hi],
        }
    return stats


def _sun_sample(scene, receivers, rot, elev, regions):
    from mathutils import Vector

    dg, points, no_shadow = receivers
    sv = Vector(sun_vector(elev, rot))
    hits = [(x, y, _sun_visible(scene, dg, loc, nrm, sv, no_shadow)) for x, y, loc, nrm in points]
    share = sum(lit for _, _, lit in hits) / max(len(hits), 1)
    sample = {"rotation_deg": rot, "elevation_deg": elev, "lit_share": share}
    if regions:
        stats = sun_region_stats(hits, regions)
        sample["regions"] = stats
        sample["region_error"] = sum(r["error"] ** 2 for r in stats.values()) / len(stats)
    return sample


def sun_lit_share(
    scene: Any, camera_obj: Any, rotation_deg: float, elevation_deg: float, *, grid: int = 24
) -> float:
    """Ray-traced share of visible surfaces that see the sun directly."""
    receivers = _sun_receivers(scene, camera_obj, grid)
    return _sun_sample(scene, receivers, rotation_deg, elevation_deg, {})["lit_share"]


def measure_existing_sun(scene, camera_obj, regions):
    """Measure an opened scene without moving lights. Ambiguous keys cannot certify a shot."""
    from mathutils import Vector

    from blender_lib.lighting_plan import rotation_for_direction

    directions = []
    for obj in scene.objects:
        if obj.type != "LIGHT" or obj.data.type != "SUN" or obj.hide_render or obj.data.energy <= 0:
            continue
        v = obj.matrix_world.to_quaternion() @ Vector((0, 0, 1))
        directions.append(
            (rotation_for_direction(v.x, v.y), math.degrees(math.asin(max(-1, min(1, v.z)))))
        )
    world = scene.world
    if world and world.use_nodes and world.node_tree:
        # Only follow live links upstream of the active world output.
        stack = [
            n for n in world.node_tree.nodes if n.type == "OUTPUT_WORLD" and n.is_active_output
        ]
        seen = set()
        while stack:
            node = stack.pop()
            if node in seen:
                continue
            seen.add(node)
            if node.type == "TEX_SKY" and getattr(node, "sun_disc", False) and not node.mute:
                directions.append(
                    (math.degrees(node.sun_rotation) % 360, math.degrees(node.sun_elevation))
                )
            stack.extend(link.from_node for sock in node.inputs for link in sock.links)
    if len(directions) != 1 or directions[0][1] <= 0:
        return None
    receivers = _sun_receivers(scene, camera_obj, 32)
    return {"chosen": _sun_sample(scene, receivers, *directions[0], regions)}


def search_shot_sun(
    scene: Any, camera_obj: Any, rig_info: dict[str, Any], camera_cfg: dict[str, Any]
) -> dict[str, Any] | None:
    """Search shadow rays before rendering, retaining the planned light when it fits."""
    plan = shot_light_plan(camera_cfg, rig_info, rig_info["sun"], rig_info["mood"])
    rot, elev = plan["sun_rotation_deg"], plan["sun_elevation_deg"]
    regions = plan["sun_regions"] if plan["daylight"] else {}
    receivers = _sun_receivers(scene, camera_obj, 32 if regions else 24)
    base = _sun_sample(scene, receivers, rot, elev, regions)
    window, need = plan["sun_search_deg"], plan["min_sun_lit_share"]
    report = {"planned": base, "chosen": base}
    if window <= 0 or (base["lit_share"] >= need and not base.get("region_error")):
        return report
    from blender_lib.lighting_plan import INTENT_ALLOWED, classify_sun_angle, shot_sun_angle

    def allowed(r):
        intent = camera_cfg.get("lighting_intent")
        if (
            not intent
            or not regions
            or "location_m" not in camera_cfg
            or "target_m" not in camera_cfg
        ):
            return True
        angle = shot_sun_angle(camera_cfg["location_m"], camera_cfg["target_m"], r)
        return classify_sun_angle(angle) in INTENT_ALLOWED.get(intent, INTENT_ALLOWED["not_front"])

    samples = [base] if allowed(rot) else []
    for r, e in sun_search_grid(rot, elev, window)[1:]:
        if allowed(r):
            samples.append(_sun_sample(scene, receivers, r, e, regions))
    if not samples:
        return report
    best = pick_sun_candidate(samples, rot, elev, need)
    if regions and best["region_error"]:
        # Refine near the best direction without leaving the shot's rotation window.
        tested = {(s["rotation_deg"] % 360, s["elevation_deg"]) for s in samples}
        for dr in (-5, 0, 5):
            for de in (-3, 0, 3):
                r, e = (best["rotation_deg"] + dr) % 360, best["elevation_deg"] + de
                if (r, e) not in tested and _circ(r, rot) <= window and 1 <= e <= 70 and allowed(r):
                    samples.append(_sun_sample(scene, receivers, r, e, regions))
        best = pick_sun_candidate(samples, rot, elev, need)
    cfg = dict(camera_cfg)
    cfg["sun_rotation_override_deg"] = best["rotation_deg"]
    spec = dict(cfg.get("shot_spec") or {})
    lt = dict(spec.get("lighting_targets") or {})
    lt["sun_elevation_deg"] = best["elevation_deg"]
    spec["lighting_targets"] = lt
    cfg["shot_spec"] = spec
    apply_shot_lighting(scene, rig_info, cfg)
    if regions and rig_info.get("gobos"):
        # Shadow casters ride the selected sun ray. Verify the final placement too.
        receivers = _sun_receivers(scene, camera_obj, 32)
        best = _sun_sample(scene, receivers, best["rotation_deg"], best["elevation_deg"], regions)
    report["chosen"] = best
    report["searched"] = len(samples)
    return report


# Below this share of visible surfaces in sunlight the shot has no readable key light.
SUN_BLOCKED_SHARE = 0.02


def sun_reach_summary(reach: dict[str, Any] | None, planned_rotation_deg: float) -> dict[str, Any]:
    """Rotation / elevation / lit share the shot ends up with, plus a ``blocked`` flag."""
    chosen = dict((reach or {}).get("chosen") or {})
    lit = chosen.get("lit_share")
    return {
        "sun_rotation_deg": float(chosen.get("rotation_deg", planned_rotation_deg)),
        "sun_elevation_deg": chosen.get("elevation_deg"),
        "lit_share": lit,
        "blocked": lit is not None and float(lit) < SUN_BLOCKED_SHARE,
        "sun_reach": reach,
    }


def apply_shot_sun_searched(
    scene: Any, camera_obj: Any, rig_info: dict[str, Any], camera_cfg: dict[str, Any]
) -> dict[str, Any]:
    """`apply_shot_lighting` + the shot's ``sun_search_deg`` search, as the clay probe does.

    The lookdev final must light the frame with the same sun the probe chose; otherwise a
    shot whose planned sun is blocked is solved and rendered in full shade.
    """
    plan = apply_shot_lighting(scene, rig_info, camera_cfg)
    reach = search_shot_sun(scene, camera_obj, rig_info, camera_cfg)
    summary = sun_reach_summary(reach, float(plan["sun_rotation_deg"]))
    rig_info["sun_blocked"] = bool(summary["blocked"])
    return summary


# The written key colour bounds the solver: a ~3500 K golden hour stays within this of 3500 K.
KEY_KELVIN_WINDOW = 1000.0


def tone_solver_overrides(
    shot: dict[str, Any] | None,
    *,
    backend: str | None,
    sun_blocked: bool,
    kelvin_range: Sequence[float] = (2000.0, 9000.0),
) -> tuple[dict[str, Any], list[str]]:
    """E2 guards on the tone solver (pure): ``(config overrides, notes)``.

    * grey clay cannot match colour: kelvin does not chase warmth;
    * the sun is blocked: a warmth / brightness gap comes from missing sunlight, not colour
      temperature, so kelvin stays put (R25c drove every final to the 2000 K floor);
    * the shot writes a key colour (``~3500K``): sun kelvin stays within
      `KEY_KELVIN_WINDOW` of it.
    """
    over: dict[str, Any] = {}
    notes: list[str] = []
    if backend == "clay":
        over["gains"] = {"kelvin_per_warmth": 0.0}
    elif sun_blocked:
        over["gains"] = {"kelvin_per_warmth": 0.0}
        notes.append("SUN_BLOCKED: kelvin frozen; fix the sun direction / blockers first")
    key = (shot or {}).get("key_kelvin")
    if key:
        lo, hi = (float(v) for v in kelvin_range)
        k_lo = max(lo, float(key) - KEY_KELVIN_WINDOW)
        k_hi = min(hi, float(key) + KEY_KELVIN_WINDOW)
        if k_lo < k_hi:
            over["kelvin_range"] = [k_lo, k_hi]
            notes.append(f"sun kelvin kept within {k_lo:.0f}..{k_hi:.0f} K (key {key:.0f} K)")
    return over, notes


# ----------------------------------------------------------------------------- tone solver


def read_tone_params(scene: Any, rig_info: dict[str, Any]) -> dict[str, float]:
    """Current solver knobs read back from the scene (both clay and Nishita backends)."""
    import bpy

    from blender_lib import sky_clouds
    from blender_lib.tone_solver import look_index

    shot = rig_info.get("shot") or shot_light_plan(None, rig_info, rig_info["sun"], "day")
    nt = scene.world.node_tree
    bg = nt.nodes.get(sky_clouds.NODE_BG)
    sky_strength = float(bg.inputs["Strength"].default_value) if bg is not None else 1.0
    if rig_info.get("backend") == "clay":
        sun_strength = float(bpy.data.objects[CLAY_SUN_NAME].data.energy)
    else:
        node = _sky_node(scene)
        sun_i = float(getattr(node, "sun_intensity", 1.0)) if node is not None else 1.0
        sun_strength = sun_i * sky_strength
    params = rig_info.setdefault("tone_params", {})
    return {
        "ev": float(scene.view_settings.exposure),
        "sky_strength": sky_strength,
        "sun_strength": sun_strength,
        "sun_elevation_deg": float(shot["sun_elevation_deg"]),
        "sun_kelvin": float(params.get("sun_kelvin", shot["sun_kelvin"])),
        "sky_kelvin": float(params.get("sky_kelvin", shot["sky_kelvin"])),
        "look_index": float(look_index(getattr(scene.view_settings, "look", None))),
    }


def apply_tone_params(scene: Any, rig_info: dict[str, Any], params: dict[str, float]) -> None:
    """Push solver knobs into the scene (exposure, sky/sun strength, elevation, kelvin, look)."""
    import bpy
    from mathutils import Vector

    from blender_lib import sky_clouds
    from blender_lib.tone_solver import AGX_LOOKS

    shot = rig_info.get("shot") or {}
    start = rig_info.setdefault("tone_start", dict(params))
    scene.view_settings.exposure = float(params["ev"])
    nt = scene.world.node_tree
    bg = nt.nodes.get(sky_clouds.NODE_BG)
    if bg is not None:
        bg.inputs["Strength"].default_value = float(params["sky_strength"])
    rot = float(shot.get("sun_rotation_deg", rig_info["sun"]["rotation_deg"]))
    elev = float(params["sun_elevation_deg"])
    sv = sun_vector(elev, rot)
    sky_clouds.set_sun_direction(nt, sv)
    node = _sky_node(scene)
    if rig_info.get("backend") == "clay":
        lamp = bpy.data.objects[CLAY_SUN_NAME]
        lamp.data.energy = float(params["sun_strength"])
        lamp.data.color = sky_clouds.lamp_color(params["sun_kelvin"])
        lamp.rotation_euler = Vector(sv).to_track_quat("Z", "Y").to_euler()
        tint = sky_clouds.kelvin_tint(params["sky_kelvin"], start["sky_kelvin"])
        sky_clouds.set_world_tint(nt, tint)
    elif node is not None:
        if hasattr(node, "sun_intensity"):
            node.sun_intensity = float(params["sun_strength"]) / max(params["sky_strength"], 1e-4)
        if hasattr(node, "sun_elevation"):
            node.sun_elevation = math.radians(elev)
        # The physical sky has one colour; shift its white point by the sun's kelvin change.
        k = 6500.0 + (float(params["sun_kelvin"]) - float(start["sun_kelvin"]))
        sky_clouds.set_world_tint(nt, sky_clouds.kelvin_tint(k, 6500.0))
    for name in rig_info.get("gobos", []):
        obj = bpy.data.objects.get(name)
        if obj is not None:
            _place_gobo(obj, rot, elev)
    idx = int(round(params["look_index"]))
    set_view_look(scene, AGX_LOOKS[max(0, min(len(AGX_LOOKS) - 1, idx))])
    rig_info["tone_params"] = dict(params)
    if shot:
        shot["sun_elevation_deg"] = elev


def _image_rgb(path: Path) -> np.ndarray:
    """Load an 8-bit PNG/JPEG through Blender as display-referred sRGB floats (H, W, 3)."""
    import bpy

    img = bpy.data.images.load(str(path), check_existing=False)
    try:
        w, h = img.size
        buf = np.empty(w * h * 4, dtype=np.float32)
        img.pixels.foreach_get(buf)
        return buf.reshape(h, w, 4)[::-1, :, :3]
    finally:
        bpy.data.images.remove(img)


class _PreviewRender:
    """Low-res preview renders with the scene's render settings restored afterwards."""

    def __init__(self, scene: Any, camera_obj: Any, scale: float, samples: int) -> None:
        self.scene, self.camera_obj, self.scale, self.samples = scene, camera_obj, scale, samples
        self.tmp = Path(tempfile.mkdtemp(prefix="autoexp_"))
        self.i = 0

    def __enter__(self) -> _PreviewRender:
        sc, r = self.scene, self.scene.render
        self.saved = {
            "camera": sc.camera,
            "pct": r.resolution_percentage,
            "path": r.filepath,
            "fmt": r.image_settings.file_format,
            "samples": getattr(sc.cycles, "samples", None) if hasattr(sc, "cycles") else None,
            "taa": getattr(getattr(sc, "eevee", None), "taa_render_samples", None),
        }
        sc.camera = self.camera_obj
        r.resolution_percentage = max(5, int(round(float(self.scale) * 100)))
        r.image_settings.file_format = "PNG"
        if self.saved["samples"] is not None:
            sc.cycles.samples = int(self.samples)
        if self.saved["taa"] is not None:
            sc.eevee.taa_render_samples = min(int(self.saved["taa"]), int(self.samples))
        return self

    def render(self) -> dict[str, float]:
        import bpy

        self.scene.render.filepath = str(self.tmp / f"preview_{self.i}.png")
        self.i += 1
        bpy.ops.render.render(write_still=True)
        return tone_stats(_image_rgb(Path(self.scene.render.filepath)))

    def __exit__(self, *exc: Any) -> None:
        sc, r, s = self.scene, self.scene.render, self.saved
        sc.camera = s["camera"]
        r.resolution_percentage = s["pct"]
        r.filepath = s["path"]
        r.image_settings.file_format = s["fmt"]
        if s["samples"] is not None:
            sc.cycles.samples = s["samples"]
        if s["taa"] is not None:
            sc.eevee.taa_render_samples = s["taa"]


def solve_camera_tone(
    scene: Any,
    camera_obj: Any,
    rig_info: dict[str, Any],
    reference_image: Path,
    *,
    start_ev: float | None = None,
    solver_cfg: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Multi-parameter tone solve against a reference; keeps the best preview's parameters."""
    from blender_lib.tone_solver import param_bounds, solve_step, solver_config, tone_error

    user = {**dict(rig_info.get("tone_solver") or {}), **dict(solver_cfg or {})}
    over, guard_notes = tone_solver_overrides(
        rig_info.get("shot"),
        backend=rig_info.get("backend"),
        sun_blocked=bool(rig_info.get("sun_blocked")),
        kelvin_range=solver_config(user)["kelvin_range"],
    )
    if "gains" in over:
        user["gains"] = {**dict(user.get("gains") or {}), **over["gains"]}
    if "kelvin_range" in over and "kelvin_range" not in user:
        user["kelvin_range"] = over["kelvin_range"]
    for note in guard_notes:
        print(f"[tone] {note}")
    cfg = solver_config(user)
    ref = tone_stats(_image_rgb(Path(reference_image)))
    rig_info.pop("tone_start", None)
    rig_info.pop("tone_params", None)
    params = read_tone_params(scene, rig_info)
    if start_ev is not None:
        params["ev"] = float(start_ev)
    apply_tone_params(scene, rig_info, params)
    bounds = param_bounds(params, cfg)
    if (rig_info.get("shot") or {}).get("sun_regions"):
        # Tone adjustments must not undo the verified shadow pattern.
        bounds["sun_elevation_deg"] = (params["sun_elevation_deg"],) * 2
    history: list[dict[str, Any]] = []
    best: tuple[float, dict[str, float]] | None = None
    with _PreviewRender(scene, camera_obj, cfg["preview_scale"], cfg["preview_samples"]) as pr:
        for _ in range(int(cfg["iterations"])):
            stats = pr.render()
            err = tone_error(ref, stats)
            if best is None or err < best[0]:
                best = (err, dict(params))
            step = solve_step(ref, stats, params, bounds, cfg)
            history.append(
                {
                    "params": {k: round(v, 4) for k, v in params.items()},
                    "error": round(err, 3),
                    "deltas": step["deltas"],
                    "actions": [list(a) for a in step["actions"]],
                }
            )
            if step["converged"]:
                break
            params = step["params"]
            apply_tone_params(scene, rig_info, params)
    assert best is not None
    apply_tone_params(scene, rig_info, best[1])
    return {
        "mode": "solve_tone",
        "ev": round(best[1]["ev"], 4),
        "params": {k: round(v, 4) for k, v in best[1].items()},
        "error": round(best[0], 3),
        "target_source": str(reference_image),
        "reference_stats": ref,
        "iterations": len(history),
        "history": history,
        "guards": guard_notes,
    }


def auto_expose_camera(
    scene: Any,
    camera_obj: Any,
    *,
    reference_image: Path | None = None,
    start_ev: float | None = None,
    exposure_cfg: dict[str, Any] | None = None,
    rig_info: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Solve the shot's tone from low-res previews.

    ``mode: solve_tone`` with a reference and ``rig_info`` runs the multi-parameter
    `solve_camera_tone`; otherwise (or as fallback) exposure alone is solved so the display
    median matches the reference (``match_reference``) or ``exposure.target_p50``.
    """
    cfg = {**DEFAULT_RIG["exposure"], **(exposure_cfg or {})}
    mode = str(cfg["mode"])
    ev = float(start_ev if start_ev is not None else cfg["fallback_ev"])
    if mode == "fixed":
        scene.view_settings.exposure = ev
        return {"mode": mode, "ev": ev, "iterations": 0}

    has_ref = reference_image is not None and Path(reference_image).is_file()
    if mode == "solve_tone" and has_ref and rig_info is not None:
        return solve_camera_tone(scene, camera_obj, rig_info, Path(reference_image), start_ev=ev)

    target_src = "target_p50"
    target = float(cfg["target_p50"])
    if mode in ("match_reference", "solve_tone") and has_ref:
        target = tone_stats(_image_rgb(Path(reference_image)))["p50"]
        target_src = str(reference_image)

    history: list[dict[str, float]] = []
    with _PreviewRender(scene, camera_obj, cfg["preview_scale"], cfg["preview_samples"]) as pr:
        for _ in range(int(cfg["iterations"])):
            scene.view_settings.exposure = ev
            measured = pr.render()["p50"]
            history.append({"ev": ev, "p50": measured})
            stops_off = math.log2(max(target, 1e-5) / max(measured, 1e-5))
            if abs(stops_off) <= float(cfg["tolerance_stops"]):
                break
            ev = exposure_step(measured, target, ev)
    scene.view_settings.exposure = ev
    return {
        "mode": "match_reference" if target_src != "target_p50" else mode,
        "ev": ev,
        "target_p50": round(target, 5),
        "target_source": target_src,
        "iterations": len(history),
        "history": history,
    }
