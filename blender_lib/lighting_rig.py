"""Manifest-driven lighting rig + reference-matched auto exposure (Q4).

Replaces hand-written sky/fill/practical blocks in render scripts with one call that reads
``manifest["lighting"]["rig"]`` (schema: ``lighting.rig``)::

    rig = build_lighting_rig(manifest, scene, mood="day")
    for cam in manifest["cameras"]:
        apply_shot_sun(scene, rig, cam)               # per-shot sun cheat, gobos follow
        auto_expose_camera(scene, cam_obj, ref_png)   # match the reference median

Design rules (see docs/MODELING_CRAFT_GUIDE.md, "Q4 光影"):

* The sun is the Nishita sky's own sun disc — one physically consistent light, no SUN lamp
  stacked on top (that double-lights and flattens).
* Shadow fill comes from the sky dome (``sky.sun_intensity`` < 1 lifts shadows relative to the
  sun) and from explicit, camera-invisible bounce cards — never from dozens of always-on
  point lights. Practicals are scaled per mood (dim in daylight, full at dusk).
* Leaf dapple is a procedural alpha gobo card placed along the sun ray, so it stays aligned
  when a shot overrides the sun rotation.
* Exposure is measured, not typed: a low-res preview is rendered, its display median compared
  with the reference image, and EV updated with `lighting_plan.exposure_step`.

Pure helpers (`dapple_gobo_alpha`, `rig_config`) import no `bpy` and are unit tested.
"""

from __future__ import annotations

import math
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

DEFAULT_RIG: dict[str, Any] = {
    "sky": {
        "sun_intensity": 0.8,
        "strength": 1.0,
        "air_density": 1.45,
        "dust_density": 2.0,
        "ozone_density": 1.6,
    },
    "practicals_day_scale": 0.25,
    "practicals_dusk_scale": 1.0,
    "bounce_cards": [],
    "gobos": [],
    "look": "AgX - Base Contrast",
    "exposure": {
        "mode": "match_reference",
        "fallback_ev": -1.0,
        "target_p50": 0.14,
        "preview_scale": 0.25,
        "preview_samples": 16,
        "iterations": 3,
        "tolerance_stops": 0.15,
    },
}


# EEVEE clay probes: the Nishita sun disc casts no crisp shadow in EEVEE and its energy is
# smeared into the ambient dome, so auto-exposure ends near EV -3 and a separate sun lamp is
# drowned. Clay frames therefore swap the world for this weak uniform dome and key it with a
# SUN lamp calibrated to `CLAY_SUN_TO_SKY_RATIO` times the dome irradiance. The defaults
# reproduce the `build_zone1.py` clay setup (dome 0.22, sun 5.5) that reads window patches
# and cast shadows clearly on the render machine.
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
    return merged


def dapple_gobo_alpha(
    size_px: int = 512,
    *,
    seed: int = 7,
    density: float = 0.55,
    leaf_px: tuple[float, float] = (10.0, 26.0),
    soften_px: int = 2,
) -> np.ndarray:
    """Procedural foliage gobo: float32 ``(size, size)`` alpha, 1 = leaf (blocks the sun).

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


def _place_gobo(obj: Any, sun_rotation_deg: float, elevation_deg: float) -> None:
    """Put a gobo card ``distance`` along the sun ray from its target, facing the target."""
    target = tuple(obj["gobo_target"])
    dist = float(obj["gobo_distance"])
    sv = sun_vector(elevation_deg, sun_rotation_deg)
    obj.location = tuple(t + s * dist for t, s in zip(target, sv, strict=True))
    _look_at(obj, target)


def build_lighting_rig(
    manifest: dict[str, Any],
    scene: Any | None = None,
    *,
    mood: str = "day",
    gobo_dir: Path | None = None,
) -> dict[str, Any]:
    """Create sky sun, practicals, bounce cards and gobos from ``manifest['lighting']``."""
    import bpy

    from blender_lib.lighting_env import add_alpha_gobo_card, setup_nishita_sky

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

    setup_nishita_sky(
        {
            "sun_elevation_deg": sun["elevation_deg"],
            "sun_rotation_deg": sun["rotation_deg"],
            "sun_size_deg": sun["size_deg"],
            "sun_disc": True,
            **sky,
        },
        scene=scene,
    )
    col = ensure_collection(RIG_COLLECTION)

    # Practicals: one source of truth (manifest), energy scaled by mood.
    scale = float(rig["practicals_dusk_scale" if mood == "dusk" else "practicals_day_scale"])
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
        data.energy = float(item["energy"]) * scale
        practicals.append(name)

    # Bounce cards: camera-invisible soft area lights standing in for sunlit-floor bounce.
    cards: list[str] = []
    for card in rig.get("bounce_cards", []):
        name = card["name"]
        obj = bpy.data.objects.get(name)
        if obj is None:
            data = bpy.data.lights.new(name, type="AREA")
            obj = bpy.data.objects.new(name, data)
            col.objects.link(obj)
        data = obj.data
        # Sun-driven cards fake sunlit-floor/wall bounce: they die with the sun at dusk.
        sun_driven = bool(card.get("sun_driven", False))
        data.energy = 0.0 if (mood == "dusk" and sun_driven) else float(card["energy"])
        data.size = float(card.get("size_m", 2.0))
        data.color = hex_to_rgba(card.get("color_hex", "#FFD9A8"))[:3]
        obj.location = tuple(float(v) for v in card["location_m"])
        _look_at(obj, card["target_m"])
        for attr in ("visible_camera", "visible_glossy"):
            if hasattr(obj, attr):
                setattr(obj, attr, False)
        obj["rig_role"] = "bounce"
        cards.append(name)

    # Leaf-dapple gobos riding the sun ray (hidden when there is no direct sun).
    for obj in bpy.data.objects:
        if obj.get("rig_role") == "gobo":
            obj.hide_render = mood != "day"
    gobos: list[str] = []
    out_dir = Path(gobo_dir) if gobo_dir else Path(tempfile.gettempdir()) / "ai_blender_gobos"
    for g in rig.get("gobos", []) if mood == "day" else []:
        png = out_dir / f"{g['name']}.png"
        alpha = dapple_gobo_alpha(
            int(g.get("resolution_px", 512)),
            seed=int(g.get("seed", 7)),
            density=float(g.get("density", 0.55)),
        )
        _write_alpha_png(alpha, png)
        target = tuple(float(v) for v in g["target_m"])
        dist = float(g.get("distance_m", 3.0))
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
        obj.hide_render = False
        obj["gobo_target"] = list(target)
        obj["gobo_distance"] = dist
        for attr in ("visible_glossy", "visible_diffuse"):
            if hasattr(obj, attr):
                setattr(obj, attr, False)
        _place_gobo(obj, sun["rotation_deg"], sun["elevation_deg"])
        gobos.append(obj.name)

    if hasattr(scene, "view_settings"):
        for cand in (rig["look"], "AgX - Base Contrast", "AgX - Medium High Contrast"):
            try:
                scene.view_settings.look = cand
                break
            except TypeError:
                continue

    return {
        "mood": mood,
        "sun": sun,
        "practicals": practicals,
        "practical_scale": scale,
        "bounce_cards": cards,
        "gobos": gobos,
        "look": getattr(getattr(scene, "view_settings", None), "look", None),
        "exposure": dict(rig["exposure"]),
    }


def shadow_cheat_targets(object_names: list[str], prefixes: Any) -> list[str]:
    """Objects whose name starts with one of ``prefixes`` (a shot's ``shadow_cheat_no_cast``)."""
    pre = tuple(str(p) for p in (prefixes or []) if str(p))
    if not pre:
        return []
    return [n for n in object_names if n.startswith(pre)]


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


def apply_shot_sun(scene: Any, rig_info: dict[str, Any], camera_cfg: dict[str, Any]) -> float:
    """Apply a camera's ``sun_rotation_override_deg`` (or restore the rig sun); move gobos.

    Also applies the shot's ``shadow_cheat_no_cast`` list (objects that must not throw their
    shadow into this frame, e.g. a wing standing on the sun ray in front of a hero facade).
    """
    import bpy

    _apply_shadow_cheat(camera_cfg)

    sun = rig_info["sun"]
    rot = float(camera_cfg.get("sun_rotation_override_deg", sun["rotation_deg"]))
    node = _sky_node(scene)
    if node is not None and hasattr(node, "sun_rotation"):
        node.sun_rotation = math.radians(rot)
    for name in rig_info.get("gobos", []):
        obj = bpy.data.objects.get(name)
        if obj is not None:
            _place_gobo(obj, rot, sun["elevation_deg"])
    return rot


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


def auto_expose_camera(
    scene: Any,
    camera_obj: Any,
    *,
    reference_image: Path | None = None,
    start_ev: float | None = None,
    exposure_cfg: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Render low-res previews and solve ``view_settings.exposure`` to match the reference.

    Without a reference the target is ``exposure.target_p50`` (linear display median). Render
    settings are restored afterwards; only the exposure value is left changed.
    """
    cfg = {**DEFAULT_RIG["exposure"], **(exposure_cfg or {})}
    import bpy

    mode = str(cfg["mode"])
    ev = float(start_ev if start_ev is not None else cfg["fallback_ev"])
    if mode == "fixed":
        scene.view_settings.exposure = ev
        return {"mode": mode, "ev": ev, "iterations": 0}

    target_src = "target_p50"
    target = float(cfg["target_p50"])
    has_ref = reference_image is not None and Path(reference_image).is_file()
    if mode == "match_reference" and has_ref:
        target = tone_stats(_image_rgb(Path(reference_image)))["p50"]
        target_src = str(reference_image)

    r = scene.render
    saved = {
        "camera": scene.camera,
        "pct": r.resolution_percentage,
        "path": r.filepath,
        "fmt": r.image_settings.file_format,
        "samples": getattr(scene.cycles, "samples", None) if hasattr(scene, "cycles") else None,
    }
    scene.camera = camera_obj
    r.resolution_percentage = max(5, int(round(float(cfg["preview_scale"]) * 100)))
    r.image_settings.file_format = "PNG"
    if saved["samples"] is not None:
        scene.cycles.samples = int(cfg["preview_samples"])

    history: list[dict[str, float]] = []
    tmp = Path(tempfile.mkdtemp(prefix="autoexp_"))
    try:
        for i in range(int(cfg["iterations"])):
            scene.view_settings.exposure = ev
            r.filepath = str(tmp / f"preview_{i}.png")
            bpy.ops.render.render(write_still=True)
            measured = tone_stats(_image_rgb(Path(r.filepath)))["p50"]
            history.append({"ev": ev, "p50": measured})
            stops_off = math.log2(max(target, 1e-5) / max(measured, 1e-5))
            if abs(stops_off) <= float(cfg["tolerance_stops"]):
                break
            ev = exposure_step(measured, target, ev)
    finally:
        scene.camera = saved["camera"]
        r.resolution_percentage = saved["pct"]
        r.filepath = saved["path"]
        r.image_settings.file_format = saved["fmt"]
        if saved["samples"] is not None:
            scene.cycles.samples = saved["samples"]
    scene.view_settings.exposure = ev
    return {
        "mode": mode,
        "ev": ev,
        "target_p50": round(target, 5),
        "target_source": target_src,
        "iterations": len(history),
        "history": history,
    }
