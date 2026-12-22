"""Execute a lookdev plan inside Blender (4.x / 5.1): assemble, shade, dress, light, render.

All decisions are made by ``blender_lib/lookdev_plan.py`` (pure Python, checked on any machine
with ``uv run python -m tools.lookdev plan``). This module only turns the resolved plan into
Blender data, in this order:

1. reset the file and assemble the manifest (assets, instances, override instances, cameras);
2. instance the manifest ``scatter_systems``; hook ``after_assembly(ctx)``;
3. build one material per plan entry by its ``kind`` and bind every ``SLOT_*`` slot;
4. apply ``assign`` rules (decals included) in order, then render-time Bevel modifiers;
5. atmosphere: volume boxes, dust motes, extra lamps (each tagged with its moods);
   hook ``after_lookdev(ctx)``; report material slots left empty;
6. per mood: manifest lighting rig, hook ``before_mood(ctx, mood)``, mood visibility;
   per shot: shot sun, auto (or fixed) exposure, render ``<output_dir>/<output>``;
7. write ``<output_dir>/lookdev_report.json`` (scene-relative paths only).

The shader builders generalise the ones the vintage campus script was tuned with.
"""

from __future__ import annotations

import contextlib
import importlib.util
import json
import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import bmesh
import bpy

from blender_lib._compat import ensure_collection, ensure_node_tree, find_node_by_type, get_socket
from blender_lib.lookdev_plan import (
    assign_rule_indices,
    bevel_width_for,
    mote_points,
    normalize_slot,
    plan_from_manifest_path,
    resolve_rebuild_ids,
    scatter_points,
)
from blender_lib.material_families import color_to_hex, color_to_rgba

ATMOSPHERE_COLLECTION = "06_Atmosphere"
LIGHTS_COLLECTION = "05_Lights_Cam"
MOOD_PROP = "lookdev_moods"


@dataclass
class LookdevContext:
    """What hooks receive: the plan, the manifest, the scene and what the runtime built."""

    manifest_path: Path
    manifest: dict[str, Any]
    plan: dict[str, Any]
    scene_dir: Path
    texture_dir: Path
    scene: Any
    cameras: dict[str, Any] = field(default_factory=dict)
    materials: dict[str, Any] = field(default_factory=dict)
    report: dict[str, Any] = field(default_factory=dict)
    out_dir: Path | None = None
    cams: set[str] | None = None
    moods: set[str] | None = None
    render: bool = True
    rig: dict[str, Any] | None = None  # the current mood's lighting rig (None without one)

    def texture(self, rel: str | None) -> Path | None:
        """Scene-relative plan path → absolute path (None stays None)."""
        return self.scene_dir / rel if rel else None


# --- Shader building blocks ----------------------------------------------------------------


def _set(node: Any, name: str, value: Any, *alts: str) -> None:
    sock = get_socket(node.inputs, name, *alts)
    if sock is not None:
        sock.default_value = value


def _fresh_material(name: str) -> Any:
    mat = bpy.data.materials.new(name)
    ensure_node_tree(mat)
    return mat


def _bsdf(mat: Any) -> Any:
    return find_node_by_type(ensure_node_tree(mat), "BSDF_PRINCIPLED")


def _surface_link(nt: Any) -> tuple[Any, Any]:
    out = find_node_by_type(nt, "OUTPUT_MATERIAL") or nt.nodes.new("ShaderNodeOutputMaterial")
    surf = get_socket(out.inputs, "Surface")
    return out, surf


def _multiply_base_color(mat: Any, rgba: tuple[float, float, float, float]) -> None:
    """Multiply a colour over whatever drives Base Color (species tint on a shared albedo)."""
    nt = ensure_node_tree(mat)
    bsdf = _bsdf(mat)
    base_in = get_socket(bsdf.inputs, "Base Color") if bsdf else None
    if base_in is None:
        return
    if not base_in.is_linked:
        base_in.default_value = tuple(
            a * b for a, b in zip(base_in.default_value, rgba, strict=False)
        )
        return
    prev = base_in.links[0].from_socket
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.blend_type = "MULTIPLY"
    fac = get_socket(mix.inputs, "Factor_Float", "Factor", "Fac")
    a_s = get_socket(mix.inputs, "A_Color", "A")
    b_s = get_socket(mix.inputs, "B_Color", "B")
    res = get_socket(mix.outputs, "Result_Color", "Result")
    if fac is not None:
        fac.default_value = 1.0
    nt.links.new(prev, a_s)
    b_s.default_value = rgba
    nt.links.new(res, base_in)


def _add_translucency(mat: Any, factor: float, tint: tuple[float, float, float, float]) -> None:
    """Mix a Translucent BSDF (fed by the albedo when there is one) into the surface."""
    nt = ensure_node_tree(mat)
    out, surf = _surface_link(nt)
    bsdf = _bsdf(mat)
    if surf is None or not surf.is_linked or bsdf is None:
        return
    prev = surf.links[0].from_socket
    transl = nt.nodes.new("ShaderNodeBsdfTranslucent")
    col_in = get_socket(transl.inputs, "Color")
    base_in = get_socket(bsdf.inputs, "Base Color")
    if base_in is not None and base_in.is_linked:
        nt.links.new(base_in.links[0].from_socket, col_in)
    else:
        col_in.default_value = tint
    mix = nt.nodes.new("ShaderNodeMixShader")
    mix.inputs[0].default_value = factor
    nt.links.new(prev, mix.inputs[1])
    nt.links.new(transl.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], surf)


def _add_transparency(
    mat: Any, factor: float, tint: tuple[float, float, float, float] | None = None
) -> None:
    """Let ``factor`` of the light straight through (sheer curtains), optionally tinted."""
    nt = ensure_node_tree(mat)
    _, surf = _surface_link(nt)
    if surf is None or not surf.is_linked:
        return
    prev = surf.links[0].from_socket
    transp = nt.nodes.new("ShaderNodeBsdfTransparent")
    if tint is not None:
        transp.inputs["Color"].default_value = tint
    mix = nt.nodes.new("ShaderNodeMixShader")
    mix.inputs[0].default_value = factor
    nt.links.new(prev, mix.inputs[1])
    nt.links.new(transp.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], surf)
    with contextlib.suppress(AttributeError, TypeError):
        mat.blend_method = "HASHED"


def _add_emission(
    mat: Any, strength: float, color: tuple[float, float, float, float] | None
) -> None:
    bsdf = _bsdf(mat)
    if bsdf is None or strength <= 0.0:
        return
    nt = ensure_node_tree(mat)
    em_col = get_socket(bsdf.inputs, "Emission Color", "Emission")
    base_in = get_socket(bsdf.inputs, "Base Color")
    if em_col is not None:
        if color is not None:
            em_col.default_value = color
        elif base_in is not None and base_in.is_linked:
            nt.links.new(base_in.links[0].from_socket, em_col)
        elif base_in is not None:
            em_col.default_value = base_in.default_value
    _set(bsdf, "Emission Strength", strength)


def _add_edge_bevel_and_grunge(mat: Any, *, bevel_m: float, grunge: float, scale: float) -> None:
    """Cycles Bevel-node edge rounding + object-space multi-scale grunge over the albedo."""
    nt = ensure_node_tree(mat)
    bsdf = _bsdf(mat)
    if bsdf is None:
        return
    if bevel_m > 0.0:
        bevel = nt.nodes.new("ShaderNodeBevel")
        bevel.samples = 4
        _set(bevel, "Radius", bevel_m)
        norm_in = get_socket(bsdf.inputs, "Normal")
        if norm_in is not None:
            if norm_in.is_linked:
                nt.links.new(norm_in.links[0].from_socket, get_socket(bevel.inputs, "Normal"))
            nt.links.new(get_socket(bevel.outputs, "Normal"), norm_in)
    base_in = get_socket(bsdf.inputs, "Base Color")
    if grunge <= 0.0 or base_in is None or not base_in.is_linked:
        return
    prev = base_in.links[0].from_socket
    tcoord = nt.nodes.new("ShaderNodeTexCoord")
    noise = nt.nodes.new("ShaderNodeTexNoise")
    _set(noise, "Scale", scale)
    _set(noise, "Detail", 6.0)
    _set(noise, "Roughness", 0.65)
    nt.links.new(tcoord.outputs["Object"], noise.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeMapRange")
    _set(ramp, "From Min", 0.28)
    _set(ramp, "From Max", 0.74)
    _set(ramp, "To Min", 1.0 - grunge)
    _set(ramp, "To Max", 1.0 + grunge * 0.35)
    nt.links.new(noise.outputs["Fac"], ramp.inputs["Value"])
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.blend_type = "MULTIPLY"
    fac = get_socket(mix.inputs, "Factor_Float", "Factor", "Fac")
    if fac is not None:
        fac.default_value = 1.0
    nt.links.new(prev, get_socket(mix.inputs, "A_Color", "A"))
    nt.links.new(ramp.outputs["Result"], get_socket(mix.inputs, "B_Color", "B"))
    nt.links.new(get_socket(mix.outputs, "Result_Color", "Result"), base_in)


# --- Material kinds --------------------------------------------------------------------------


def _build_solid(name: str, rec: dict[str, Any]) -> Any:
    mat = _fresh_material(name)
    bsdf = _bsdf(mat)
    rgba = color_to_rgba(rec.get("base_color"), rec["base_color_hex"])
    if bsdf is not None:
        _set(bsdf, "Base Color", rgba)
        _set(bsdf, "Roughness", float(rec["roughness"]))
        _set(bsdf, "Metallic", float(rec["metallic"]))
        _set(bsdf, "Coat Weight", float(rec["coat"]), "Clearcoat")
    return mat


def _build_metric(name: str, rec: dict[str, Any], ctx: LookdevContext) -> Any:
    """Triplanar texture laid out in real metres, whatever the mesh UVs are (``projection``)."""
    from blender_lib.stylized_shader import build_box_projected_handpainted_material

    files = rec["files"]
    mat = build_box_projected_handpainted_material(
        name,
        ctx.texture(files["albedo"]),
        bump_path=ctx.texture(files["bump"]),
        roughness_path=ctx.texture(files["roughness"]),
        normal_path=ctx.texture(files["normal"]) if rec["projection"] == "box" else None,
        normal_strength=float(rec["normal"]),
        tile_size_m=1.0 / float(rec["uv_scale"]),
        ao_strength=float(rec["ao"]),
        bump_strength=float(rec["bump"]),
        roughness_default=float(rec["roughness"]),
    )
    bsdf = _bsdf(mat)
    _set(bsdf, "Metallic", float(rec["metallic"]))
    if float(rec["coat"]) > 0.0:
        _set(bsdf, "Coat Weight", float(rec["coat"]), "Clearcoat")
    nt = ensure_node_tree(mat)
    mapping = find_node_by_type(nt, "MAPPING")
    if rec["projection"] == "world":
        geom = nt.nodes.new("ShaderNodeNewGeometry")
        nt.links.new(geom.outputs["Position"], mapping.inputs["Vector"])
    else:
        # Shift the pattern per object, so ten copies of a pier do not share one stain.
        info = nt.nodes.new("ShaderNodeObjectInfo")
        shift = nt.nodes.new("ShaderNodeVectorMath")
        shift.operation = "SCALE"
        shift.inputs[0].default_value = (7.13, 3.71, 5.39)
        nt.links.new(info.outputs["Random"], shift.inputs["Scale"])
        nt.links.new(shift.outputs["Vector"], mapping.inputs["Location"])
    return mat


def _build_textured(name: str, rec: dict[str, Any], ctx: LookdevContext) -> Any:
    from blender_lib.stylized_shader import build_uv_handpainted_material

    if rec.get("projection") in ("box", "world"):
        return _build_metric(name, rec, ctx)
    files = rec["files"]
    s = float(rec["uv_scale"])
    mat = build_uv_handpainted_material(
        name,
        ctx.texture(files["albedo"]),
        normal_path=ctx.texture(files["normal"]),
        bump_path=ctx.texture(files["bump"]),
        roughness_path=ctx.texture(files["roughness"]),
        uv_scale=(s, s),
        ao_strength=float(rec["ao"]),
        normal_strength=float(rec["normal"]),
        bump_strength=float(rec["bump"]),
        roughness_default=float(rec["roughness"]),
        metallic=float(rec["metallic"]),
    )
    bsdf = _bsdf(mat)
    if bsdf is not None and float(rec["coat"]) > 0.0:
        _set(bsdf, "Coat Weight", float(rec["coat"]), "Clearcoat")
    return mat


def _build_glass(name: str, rec: dict[str, Any]) -> Any:
    """Fresnel reflection over a transparent body; shadow rays pass straight through."""
    mat = _fresh_material(name)
    nt = ensure_node_tree(mat)
    out = find_node_by_type(nt, "OUTPUT_MATERIAL") or nt.nodes.new("ShaderNodeOutputMaterial")
    for node in list(nt.nodes):
        if node != out:
            nt.nodes.remove(node)
    tint = color_to_rgba(rec.get("glass_tint"), rec.get("tint_hex", "#E6F5F2"))
    transp = nt.nodes.new("ShaderNodeBsdfTransparent")
    transp.inputs["Color"].default_value = tint
    glossy = nt.nodes.new("ShaderNodeBsdfGlossy")
    glossy.inputs["Color"].default_value = (0.94, 0.98, 1.0, 1.0)
    glossy.inputs["Roughness"].default_value = float(rec["roughness"])
    wav = float(rec.get("waviness", 0.0) or 0.0)
    if wav > 0.0:
        geom = nt.nodes.new("ShaderNodeNewGeometry")
        noise = nt.nodes.new("ShaderNodeTexNoise")
        _set(noise, "Scale", 1.8)
        _set(noise, "Detail", 2.0)
        nt.links.new(geom.outputs["Position"], noise.inputs["Vector"])
        bump = nt.nodes.new("ShaderNodeBump")
        _set(bump, "Strength", wav)
        _set(bump, "Distance", 0.02)
        nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
        nt.links.new(bump.outputs["Normal"], glossy.inputs["Normal"])
    lw = nt.nodes.new("ShaderNodeLayerWeight")
    _set(lw, "Blend", 0.30)
    fres = nt.nodes.new("ShaderNodeMapRange")
    _set(fres, "To Min", float(rec.get("min_refl", 0.14)))
    _set(fres, "To Max", float(rec.get("max_refl", 0.88)))
    nt.links.new(lw.outputs["Fresnel"], fres.inputs["Value"])
    mix_refl = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(fres.outputs["Result"], mix_refl.inputs["Fac"])
    nt.links.new(transp.outputs[0], mix_refl.inputs[1])
    nt.links.new(glossy.outputs[0], mix_refl.inputs[2])
    lp = nt.nodes.new("ShaderNodeLightPath")
    mix_sh = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(lp.outputs["Is Shadow Ray"], mix_sh.inputs["Fac"])
    nt.links.new(mix_refl.outputs[0], mix_sh.inputs[1])
    nt.links.new(transp.outputs[0], mix_sh.inputs[2])
    nt.links.new(mix_sh.outputs[0], out.inputs["Surface"])
    with contextlib.suppress(AttributeError, TypeError):
        mat.blend_method = "HASHED"
    return mat


def _build_foliage(name: str, rec: dict[str, Any], ctx: LookdevContext) -> Any:
    from blender_lib.stylized_shader import build_alpha_foliage_material

    files = rec["files"]
    tint_hex = color_to_hex(
        rec.get("translucency_tint"), rec.get("translucency_tint_hex", "#B5BD3A")
    )
    if not files["albedo"]:
        mat = _build_solid(name, rec)
        _add_translucency(mat, float(rec["translucency"]), color_to_rgba(tint_hex))
        return mat
    return build_alpha_foliage_material(
        name,
        ctx.texture(files["albedo"]),
        alpha_path=ctx.texture(files["alpha"]),
        normal_path=ctx.texture(files["normal"]),
        bump_path=ctx.texture(files["bump"]),
        roughness_path=ctx.texture(files["roughness"]),
        translucent_factor=float(rec["translucency"]),
        translucent_tint_hex=tint_hex,
        roughness_default=float(rec["roughness"]),
        ao_strength=float(rec["ao"]),
    )


def _load_image(path: Path) -> Any:
    img = bpy.data.images.load(str(path), check_existing=True)
    with contextlib.suppress(TypeError, AttributeError):
        img.colorspace_settings.name = "sRGB"
    return img


def _build_decal(name: str, rec: dict[str, Any], ctx: LookdevContext) -> Any:
    """Image filling the object's Generated XZ (or YZ) box once, clamped, optionally mirrored."""
    mat = _fresh_material(name)
    nt = ensure_node_tree(mat)
    bsdf = _bsdf(mat)
    _, surf = _surface_link(nt)
    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    comb = nt.nodes.new("ShaderNodeCombineXYZ")
    mapping = nt.nodes.new("ShaderNodeMapping")
    if rec.get("flip_x"):
        mapping.inputs["Scale"].default_value = (-1.0, 1.0, 1.0)
        mapping.inputs["Location"].default_value = (1.0, 0.0, 0.0)
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = _load_image(ctx.texture_dir / str(rec["image"]))
    tex.extension = "EXTEND"
    nt.links.new(tex_coord.outputs["Generated"], sep.inputs["Vector"])
    first = "Y" if rec.get("axis") == "YZ" else "X"
    nt.links.new(sep.outputs[first], comb.inputs["X"])
    nt.links.new(sep.outputs["Z"], comb.inputs["Y"])
    nt.links.new(comb.outputs["Vector"], mapping.inputs["Vector"])
    nt.links.new(mapping.outputs["Vector"], tex.inputs["Vector"])
    nt.links.new(tex.outputs["Color"], get_socket(bsdf.inputs, "Base Color"))
    _set(bsdf, "Roughness", float(rec["roughness"]))
    if not surf.is_linked:
        nt.links.new(bsdf.outputs[0], surf)
    return mat


def _build_image_sphere(name: str, rec: dict[str, Any], ctx: LookdevContext) -> Any:
    """Equirectangular image on a sphere (globes) via SPHERE projection of Generated coords."""
    mat = _build_solid(name, rec)
    nt = ensure_node_tree(mat)
    bsdf = _bsdf(mat)
    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = _load_image(ctx.texture_dir / str(rec["image"]))
    if hasattr(tex, "projection"):
        tex.projection = "SPHERE"
    nt.links.new(tex_coord.outputs["Generated"], tex.inputs["Vector"])
    nt.links.new(tex.outputs["Color"], get_socket(bsdf.inputs, "Base Color"))
    return mat


def build_material(name: str, rec: dict[str, Any], ctx: LookdevContext, hooks: Any) -> Any:
    """One plan material → a Blender material (kind builder + shared finishing layers)."""
    kind = rec["kind"]
    if kind == "hook":
        builder = getattr(hooks, f"build_{rec.get('builder') or name}", None)
        if builder is None:
            raise RuntimeError(f"{name}: hooks module has no build_{rec.get('builder') or name}")
        return builder(ctx, rec)
    if kind == "glass":
        return _build_glass(name, rec)
    if kind == "foliage":
        mat = _build_foliage(name, rec, ctx)
    elif kind == "decal":
        mat = _build_decal(name, rec, ctx)
    elif kind == "image_sphere":
        mat = _build_image_sphere(name, rec, ctx)
    elif kind == "textured":
        mat = _build_textured(name, rec, ctx)
    else:
        mat = _build_solid(name, rec)

    if rec.get("tint") is not None:
        _multiply_base_color(mat, color_to_rgba(rec["tint"]))
    if kind in ("textured", "solid"):
        _add_edge_bevel_and_grunge(
            mat,
            bevel_m=float(rec["bevel_m"]),
            grunge=float(rec["grunge"]),
            scale=float(rec["grunge_scale"]),
        )
        vary = float(rec.get("variation") or 0.0)
        if vary > 0.0:
            from blender_lib.stylized_shader import add_detail_normal_and_object_variation

            add_detail_normal_and_object_variation(
                mat,
                detail_scale=30.0,
                detail_bump_strength=0.2 * vary,
                hue_jitter=0.02 * vary,
                value_jitter=0.2 * vary,
                roughness_jitter=0.12 * vary,
            )
    emission = rec.get("emission")
    _add_emission(
        mat,
        float(rec["emission_strength"]),
        color_to_rgba(emission) if emission is not None else None,
    )
    if kind != "foliage" and float(rec["translucency"]) > 0.0:
        tint = color_to_rgba(
            rec.get("translucency_tint"), rec.get("translucency_tint_hex", "#FFF0C7")
        )
        _add_translucency(mat, float(rec["translucency"]), tint)
    if float(rec["transparency"]) > 0.0:
        ttint = rec.get("transparency_tint")
        _add_transparency(
            mat, float(rec["transparency"]), color_to_rgba(ttint) if ttint is not None else None
        )
    return mat


# --- Scene steps -----------------------------------------------------------------------------


def _reset_file() -> None:
    for coll in (
        bpy.data.objects,
        bpy.data.collections,
        bpy.data.meshes,
        bpy.data.materials,
        bpy.data.cameras,
        bpy.data.lights,
    ):
        for block in list(coll):
            coll.remove(block)


def _load_hooks(plan: dict[str, Any], scene_dir: Path) -> Any:
    if not plan.get("hooks"):
        return None
    path = scene_dir / str(plan["hooks"])
    spec = importlib.util.spec_from_file_location(f"lookdev_hooks_{scene_dir.name}", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _call_hook(hooks: Any, name: str, *args: Any) -> None:
    fn = getattr(hooks, name, None) if hooks is not None else None
    if callable(fn):
        print(f"[lookdev] hook {name}")
        fn(*args)


def _instance_scatter(ctx: LookdevContext) -> int:
    from blender_lib.scene_assembler import _load_instance_template_collection

    placed = 0
    for system in ctx.manifest.get("scatter_systems") or []:
        col = ensure_collection(str(system.get("collection") or "04_Foliage"))
        templates: dict[str, Any] = {}
        for aid in system["asset_ids"]:
            blend = ctx.scene_dir / "assets" / aid / "asset.blend"
            if blend.is_file():
                templates[aid] = _load_instance_template_collection(aid, blend, link=False)
            else:
                ctx.report["warnings"].append(f"scatter {system['id']}: {aid} has no asset.blend")
        for i, pt in enumerate(scatter_points(system)):
            tmpl = templates.get(pt["asset_id"])
            if tmpl is None:
                continue
            inst = bpy.data.objects.new(f"Scatter_{system['id']}_{i:03d}", None)
            inst.instance_type = "COLLECTION"
            inst.instance_collection = tmpl
            inst.location = pt["location_m"]
            inst.rotation_euler = (0.0, 0.0, pt["rotation_z_rad"])
            inst.scale = (pt["scale"],) * 3
            col.objects.link(inst)
            placed += 1
    return placed


def _mesh_objects() -> list[Any]:
    return [o for o in bpy.data.objects if o.type == "MESH" and o.data is not None]


def _slot_names(obj: Any) -> list[str]:
    return [s.material.name if s.material else "" for s in obj.material_slots]


def _bind_slots(ctx: LookdevContext) -> dict[str, int]:
    from blender_lib.scene_assembler import bind_material_library

    slot_mats = {n: m for n, m in ctx.materials.items() if n.startswith("SLOT_")}
    counts = bind_material_library(slot_mats)
    # Imported placeholders are now orphans: drop them and give library materials the clean name.
    # A library material no object uses yet has no users either; hooks may bind a second time.
    library = {mat.as_pointer() for mat in slot_mats.values()}
    for mat in list(bpy.data.materials):
        if mat.as_pointer() in library:
            continue
        if mat.users == 0 and normalize_slot(mat.name) in slot_mats:
            bpy.data.materials.remove(mat)
    for name, mat in slot_mats.items():
        mat.name = name
    return counts


def _apply_assign(ctx: LookdevContext, original: dict[str, list[str]]) -> list[dict[str, Any]]:
    hits: list[dict[str, Any]] = []
    objects = _mesh_objects()
    for rule in ctx.plan["assign"]:
        mat = ctx.materials.get(rule["material"])
        n = 0
        for obj in objects:
            slots = original.get(obj.name, _slot_names(obj))
            empty = [s.material is None for s in obj.material_slots]
            for idx in assign_rule_indices(rule, obj.name, slots, empty):
                if idx < len(obj.material_slots):
                    obj.material_slots[idx].material = mat
                    n += 1
        hits.append({"match": rule["match"], "material": rule["material"], "slots": n})
        if n == 0:
            ctx.report["warnings"].append(f"assign {rule['match']!r} replaced no material slot")
    return hits


def _root_ids(obj: Any) -> list[str]:
    out = []
    parent = obj.parent
    while parent is not None:
        if parent.name.endswith("_root"):
            out.append(parent.name[: -len("_root")])
        parent = parent.parent
    return out


def _apply_bevel(ctx: LookdevContext) -> int:
    bevel = ctx.plan["bevel"]
    if not bevel.get("enabled"):
        return 0
    n = 0
    for obj in _mesh_objects():
        width = bevel_width_for(obj.name, _root_ids(obj), bevel)
        if width is None or any(m.type == "BEVEL" for m in obj.modifiers):
            continue
        mod = obj.modifiers.new(name="LookdevSoftBevel", type="BEVEL")
        mod.width = width
        mod.segments = int(bevel["segments"])
        mod.limit_method = "ANGLE"
        mod.angle_limit = math.radians(float(bevel["angle_deg"]))
        mod.harden_normals = False
        n += 1
    return n


def _tag_moods(obj: Any, moods: list[str] | None) -> None:
    if moods:
        obj[MOOD_PROP] = ",".join(moods)


def _box_mesh(name: str, lo: list[float], hi: list[float]) -> Any:
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        for axis in range(3):
            v.co[axis] = lo[axis] if v.co[axis] < 0 else hi[axis]
    bm.to_mesh(mesh)
    bm.free()
    return mesh


def _add_atmosphere(ctx: LookdevContext, *, volumes: bool = True) -> dict[str, int]:
    atmo = ctx.plan["atmosphere"]
    col = ensure_collection(ATMOSPHERE_COLLECTION)
    vols = atmo["volumes"] if volumes else []
    for vol in vols:
        obj = bpy.data.objects.new(
            vol["name"], _box_mesh(f"{vol['name']}_Mesh", vol["min_m"], vol["max_m"])
        )
        mat = _fresh_material(f"{vol['name']}_Scatter")
        nt = ensure_node_tree(mat)
        out = find_node_by_type(nt, "OUTPUT_MATERIAL") or nt.nodes.new("ShaderNodeOutputMaterial")
        for node in list(nt.nodes):
            if node != out:
                nt.nodes.remove(node)
        scatter = nt.nodes.new("ShaderNodeVolumeScatter")
        scatter.inputs["Color"].default_value = color_to_rgba(vol.get("color"), "#FFF3DD")
        scatter.inputs["Density"].default_value = float(vol.get("density", 0.011))
        scatter.inputs["Anisotropy"].default_value = float(vol.get("anisotropy", 0.8))
        nt.links.new(scatter.outputs["Volume"], out.inputs["Volume"])
        obj.data.materials.append(mat)
        col.objects.link(obj)
        _tag_moods(obj, vol.get("moods"))
    for motes in atmo["motes"]:
        bm = bmesh.new()
        for x, y, z, r in mote_points(motes):
            res = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=r)
            for v in res["verts"]:
                v.co.x += x
                v.co.y += y
                v.co.z += z
        mesh = bpy.data.meshes.new(f"{motes['name']}_Mesh")
        bm.to_mesh(mesh)
        bm.free()
        obj = bpy.data.objects.new(motes["name"], mesh)
        mat = _fresh_material(f"{motes['name']}_Glow")
        bsdf = _bsdf(mat)
        _set(bsdf, "Emission Color", color_to_rgba(motes.get("color"), "#FFF0C4"), "Emission")
        _set(bsdf, "Emission Strength", float(motes.get("emission_strength", 1.15)))
        obj.data.materials.append(mat)
        col.objects.link(obj)
        _tag_moods(obj, motes.get("moods"))
    light_col = ensure_collection(LIGHTS_COLLECTION)
    for spec in atmo["lights"]:
        data = bpy.data.lights.new(spec["name"], type=spec["type"])
        data.energy = float(spec["energy"])
        data.color = color_to_rgba(spec.get("color"), "#FFFFFF")[:3]
        if "radius_m" in spec:
            data.shadow_soft_size = float(spec["radius_m"])
        if spec["type"] == "AREA" and "size_m" in spec:
            data.size = float(spec["size_m"])
        if spec["type"] == "SPOT":
            data.spot_size = math.radians(float(spec.get("spot_size_deg", 60.0)))
            data.spot_blend = float(spec.get("spot_blend", 0.15))
        obj = bpy.data.objects.new(spec["name"], data)
        obj.location = spec["location_m"]
        obj.rotation_euler = [math.radians(a) for a in spec.get("rotation_deg", (0.0, 0.0, 0.0))]
        light_col.objects.link(obj)
        _tag_moods(obj, spec.get("moods"))
    return {"volumes": len(vols), "motes": len(atmo["motes"]), "lights": len(atmo["lights"])}


def _set_mood_visibility(mood: str) -> None:
    for obj in bpy.data.objects:
        tag = obj.get(MOOD_PROP)
        if tag:
            hidden = mood not in str(tag).split(",")
            obj.hide_render = hidden
            obj.hide_viewport = hidden


def _camera_objects(info: dict[str, Any]) -> dict[str, Any]:
    cams = {name: bpy.data.objects.get(name) for name in info.get("cameras") or []}
    cams = {k: v for k, v in cams.items() if v is not None}
    active = bpy.data.objects.get(str(info.get("camera") or ""))
    if active is not None:
        cams.setdefault("camera", active)
    return cams


def _rel(path: Path, base: Path) -> str:
    try:
        return path.relative_to(base).as_posix()
    except ValueError:
        return path.name


def dress_scene(ctx: LookdevContext, hooks: Any, *, volumes: bool = True) -> None:
    """Turn an assembled scene (placeholder ``SLOT_*`` materials) into the lookdev'd one.

    Scatter, materials, slot binding, assign rules, bevel, atmosphere and the scene hooks: all
    of ``lookdev.json`` except lights per mood and rendering. Shared by the final render and
    the replication loop's preview, so both show the same surfaces. ``volumes=False`` leaves
    out the haze boxes (the probe's camera rays would hit them instead of the assets).
    """
    from blender_lib.scene_assembler import find_unbound_material_slots

    plan, report = ctx.plan, ctx.report
    if plan["atmosphere"].get("instance_scatter_systems", True):
        report["scatter_instances"] = _instance_scatter(ctx)
    _call_hook(hooks, "after_assembly", ctx)

    # Materials, SLOT binding, assign rules, bevel.
    original = {o.name: _slot_names(o) for o in _mesh_objects()}
    for name, rec in plan["materials"].items():
        ctx.materials[name] = build_material(name, rec, ctx, hooks)
    report["slots_bound"] = _bind_slots(ctx)
    report["assign"] = _apply_assign(ctx, original)
    report["bevel_objects"] = _apply_bevel(ctx)

    # Atmosphere, hook, empty slots.
    report["atmosphere"] = _add_atmosphere(ctx, volumes=volumes)
    _call_hook(hooks, "after_lookdev", ctx)
    report["none_slots"] = none_slots = find_unbound_material_slots()
    if none_slots:
        report["warnings"].append(f"{len(none_slots)} material slots are empty")
    print(f"[lookdev] NONE_SLOTS: {none_slots}")


def dress_for_preview(
    manifest_path: Path, info: dict[str, Any], camera: str, *, mood: str = "day"
) -> dict[str, Any]:
    """Apply ``lookdev.json`` to the scene ``assemble_scene`` just built (replication preview).

    Lights stay with the caller (the probe's rig), so the ``before_mood`` hook is not run.
    Raises on a broken lookdev plan: a preview without its materials must never be scored.
    """
    manifest_path = Path(manifest_path).resolve()
    scene_dir = manifest_path.parent
    plan = plan_from_manifest_path(manifest_path, validate=True)
    errors = [f"{i['code']}: {i['message']}" for i in plan["issues"] if i["level"] == "error"]
    if errors:
        raise RuntimeError("lookdev plan has errors: " + "; ".join(errors))
    report: dict[str, Any] = {"errors": [], "warnings": []}
    ctx = LookdevContext(
        manifest_path=manifest_path,
        manifest=json.loads(manifest_path.read_text(encoding="utf-8")),
        plan=plan,
        scene_dir=scene_dir,
        texture_dir=scene_dir / plan["texture_dir"],
        scene=bpy.context.scene,
        report=report,
        cams={camera},
        moods={mood},
        render=False,
    )
    ctx.cameras = _camera_objects(info)
    dress_scene(ctx, _load_hooks(plan, scene_dir), volumes=False)
    _set_mood_visibility(mood)
    slots = [r for r in plan["materials"].values() if r["is_slot"]]
    return {
        "materials": len(ctx.materials),
        "slots_bound": sum(report["slots_bound"].values()),
        "textured": sum(1 for r in slots if r["files"].get("albedo")),
        "slots": len(slots),
        "bevel_objects": report["bevel_objects"],
        "none_slots": len(report["none_slots"]),
        "warnings": report["warnings"][:20],
    }


def run_lookdev(
    manifest_path: Path,
    *,
    cams: set[str] | None = None,
    moods: set[str] | None = None,
    render: bool = True,
) -> dict[str, Any]:
    """Build and (optionally) render the scene described by its manifest + lookdev.json."""
    from blender_lib.lighting_env import configure_cycles_and_compositor
    from blender_lib.lighting_rig import (
        apply_shot_sun_searched,
        auto_expose_camera,
        build_lighting_rig,
    )
    from blender_lib.scene_assembler import (
        assemble_scene,
        find_stale_assets,
        rebuild_stale_assets,
    )

    manifest_path = Path(manifest_path).resolve()
    scene_dir = manifest_path.parent
    plan = plan_from_manifest_path(manifest_path, validate=True)
    report: dict[str, Any] = {"scene": scene_dir.name, "errors": [], "warnings": []}
    errors = [i for i in plan["issues"] if i["level"] == "error"]
    if errors:
        for issue in errors:
            print(f"[lookdev] ERROR {issue['code']}: {issue['message']}")
        report["errors"] = [i["message"] for i in errors]
        return report

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    out_dir = scene_dir / plan["render"]["output_dir"]
    out_dir.mkdir(parents=True, exist_ok=True)
    scene = bpy.context.scene
    ctx = LookdevContext(
        manifest_path=manifest_path,
        manifest=manifest,
        plan=plan,
        scene_dir=scene_dir,
        texture_dir=scene_dir / plan["texture_dir"],
        scene=scene,
        report=report,
        out_dir=out_dir,
        cams=cams,
        moods=moods,
        render=render,
    )
    hooks = _load_hooks(plan, scene_dir)

    # 1-2. Asset rebuild, assembly and scatter.
    rebuild = plan.get("rebuild_assets", "none")
    if rebuild != "none":
        _reset_file()
        stale_ids = [s["id"] for s in find_stale_assets(manifest_path)]
        report["rebuilt_assets"] = rebuild_stale_assets(
            manifest_path,
            force_all=rebuild == "all",
            ids=resolve_rebuild_ids(rebuild, stale_ids),
        )
        print(f"[lookdev] rebuilt {len(report['rebuilt_assets'])} assets")
    _reset_file()
    info = assemble_scene(manifest_path, clear_existing=True)
    ctx.cameras = _camera_objects(info)
    report["assembled"] = len(info["assembled_assets"])
    report["missing_assets"] = info["missing_assets"]
    dress_scene(ctx, hooks)

    # 6. Moods and shots.
    shots = [
        s
        for s in plan["shots"]
        if (cams is None or s["camera"] in cams) and (moods is None or s["mood"] in moods)
    ]
    cam_cfgs = {str(c.get("id") or c.get("name")): c for c in manifest.get("cameras") or []}
    cycles_kwargs = dict(plan["render"]["cycles"])
    configured = False
    exposure_log: dict[str, Any] = {}
    report["exposure"] = exposure_log  # filled per shot; hooks may read it (e.g. after_mood)
    for mood in [m for m in plan["moods"] if any(s["mood"] == m for s in shots)] or ["day"]:
        rig = None
        if manifest.get("lighting"):
            rig = build_lighting_rig(manifest, scene, mood=mood, gobo_dir=out_dir / "_gobo")
        ctx.rig = rig
        _call_hook(hooks, "before_mood", ctx, mood)
        _set_mood_visibility(mood)
        if not configured:
            look = (
                cycles_kwargs.pop("look", None) or (rig or {}).get("look") or "AgX - Base Contrast"
            )
            report["gpu"] = str(configure_cycles_and_compositor(scene, look=look, **cycles_kwargs))
            if plan["render"]["diffuse_bounces"] is not None:
                scene.cycles.diffuse_bounces = int(plan["render"]["diffuse_bounces"])
            scene.render.image_settings.file_format = "PNG"
            configured = True
        if rig is not None:
            scene.view_settings.exposure = float(rig["exposure"]["fallback_ev"])
        if plan["render"]["save_master_blend"] and mood == plan["moods"][0]:
            bpy.ops.wm.save_as_mainfile(filepath=str(scene_dir / "scene_master.blend"), copy=True)
        for shot in (s for s in shots if render and s["mood"] == mood):
            cam_obj = ctx.cameras.get(shot["camera"])
            if cam_obj is None:
                report["errors"].append(f"camera {shot['camera']!r} was not created")
                continue
            cam_cfg = cam_cfgs.get(shot["camera"], {"id": shot["camera"]})
            sun = None
            sun_info: dict[str, Any] = {}
            if rig is not None and shot["apply_sun"]:
                # Same sun search as the clay probe, so preview and final share one key light.
                sun_info = apply_shot_sun_searched(scene, cam_obj, rig, cam_cfg)
                sun = sun_info["sun_rotation_deg"]
                if sun_info["blocked"]:
                    msg = (
                        f"{shot['output']}: only {sun_info['lit_share']:.1%} of visible surfaces"
                        " see the sun (SUN_BLOCKED)"
                    )
                    report["warnings"].append(msg)
                    print(f"[lookdev] WARNING {msg}")
            if shot["resolution"]:
                scene.render.resolution_x, scene.render.resolution_y = shot["resolution"]
            scene.cycles.samples = int(shot["samples"])
            if shot["exposure_ev"] is not None or rig is None:
                ev = float(
                    shot["exposure_ev"]
                    if shot["exposure_ev"] is not None
                    else shot["start_ev"] or 0.0
                )
                scene.view_settings.exposure = ev
                exp = {"mode": "fixed", "ev": ev}
            else:
                ref = cam_cfg.get("reference_image")
                exp = auto_expose_camera(
                    scene,
                    cam_obj,
                    reference_image=scene_dir / ref if ref else None,
                    start_ev=shot["start_ev"],
                    exposure_cfg=rig["exposure"],
                    rig_info=rig,
                )
                src = str(exp.get("target_source", ""))
                if src and src != "target_p50":
                    exp["target_source"] = _rel(Path(src), scene_dir)
            exposure_log[shot["output"]] = {
                "camera": shot["camera"],
                "mood": mood,
                "sun_rotation_deg": sun,
                "sun_elevation_deg": sun_info.get("sun_elevation_deg"),
                "sun_lit_share": sun_info.get("lit_share"),
                **exp,
            }
            print(f"[lookdev] {shot['output']}: mood={mood} ev={exp['ev']:+.2f} ({exp['mode']})")
            scene.camera = cam_obj
            scene.render.filepath = str(out_dir / shot["output"])
            bpy.ops.render.render(write_still=True)
        _call_hook(hooks, "after_mood", ctx, mood)

    # 7. Report (scene-relative only: it may be committed next to the ledgers).
    report["renders"] = [_rel(out_dir / k, scene_dir) for k in exposure_log] if render else []
    (out_dir / "lookdev_report.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False, default=str) + "\n", encoding="utf-8"
    )
    print(
        f"[lookdev] done: assembled={report['assembled']} "
        f"slots={sum(report['slots_bound'].values())} "
        f"bevel={report['bevel_objects']} renders={len(report['renders'])} "
        f"warnings={len(report['warnings'])} errors={len(report['errors'])}"
    )
    return report
