"""Scene hooks for the vintage campus lookdev (loaded by blender_lib/lookdev_runtime.py).

Everything config cannot express, moved verbatim from the retired ``lookdev_and_render.py``:

- ``build_HeroMat_MountainBasinRidges``: slope/elevation-blended distant mountain shader;
- ``after_lookdev``: wall-seam weed tufts, courtyard fallen leaves, 24 fps keyframes;
- ``after_mood``: the 4-frame classroom dolly + fan-spin test strip after the day shots.

Seeds and draw order match the old script so the scatter lands on the same spots.
"""

from __future__ import annotations

import math
import random
from typing import Any

import bpy

from blender_lib._compat import ensure_collection, ensure_node_tree, find_node_by_type, get_socket
from blender_lib.scene_assembler import _load_instance_template_collection

HERO_CAMERA = "Cam_01_ClassroomHero"
FOLIAGE_COLLECTION = "04_Foliage"

# Wall-to-ground seams only; the main iron gate opening (x in [-12.2, -6.2]) stays clear.
WEED_ZONES = (
    (-24.0, -12.5, -20.95, -20.65),  # perimeter brick wall west of main gate
    (-5.8, 8.5, -20.95, -20.65),  # perimeter brick wall east of main gate
    (-4.3, -4.0, -4.5, 6.5),  # main school west plinth (facade kit face at x = -3.96)
    (-21.4, -5.0, 7.35, 7.55),  # adjacent school wing south base (facade kit face at y = 7.6)
    (-30.5, -13.5, -33.75, -33.50),  # south apartment block wall plinth seam
)
WEEDS_PER_ZONE = 14
# P6c-2: top of the yard lawn / footway / terrain pad (the kits put their origin z there).
GROUND_Z = -0.30
LEAF_COUNT = 140
# The old script drew the dust motes (lookdev.json atmosphere.motes, 95 x 4 uniforms) from the
# same Random(1988) before the leaves; burn those draws so the leaves land where they did.
MOTE_DRAWS = 95 * 4


def _instance(name: str, template: Any, location: tuple[float, float, float]) -> Any:
    inst = bpy.data.objects.new(name, None)
    inst.instance_type = "COLLECTION"
    inst.instance_collection = template
    inst.location = location
    ensure_collection(FOLIAGE_COLLECTION).objects.link(inst)
    return inst


def _scatter_weeds(ctx: Any) -> int:
    blend = ctx.scene_dir / "assets" / "foliage_grass_tuft_cluster" / "asset.blend"
    if not blend.is_file():
        ctx.report["warnings"].append("hooks: foliage_grass_tuft_cluster has no asset.blend")
        return 0
    template = _load_instance_template_collection("foliage_grass_tuft_cluster", blend, link=False)
    rng = random.Random(1991)
    idx = 0
    for x0, x1, y0, y1 in WEED_ZONES:
        for _ in range(WEEDS_PER_ZONE):
            inst = _instance(
                f"Scatter_WallWeed_{idx:03d}",
                template,
                (rng.uniform(x0, x1), rng.uniform(y0, y1), GROUND_Z),
            )
            inst.rotation_euler = (0.0, 0.0, rng.uniform(0.0, math.tau))
            sc = rng.uniform(0.65, 1.35)
            inst.scale = (sc, sc, sc * rng.uniform(0.65, 1.15))
            idx += 1
    return idx


def _scatter_fallen_leaves(ctx: Any) -> int:
    blend = ctx.scene_dir / "assets" / "foliage_fallen_leaf_geo" / "asset.blend"
    if not blend.is_file():
        ctx.report["warnings"].append("hooks: foliage_fallen_leaf_geo has no asset.blend")
        return 0
    template = _load_instance_template_collection("foliage_fallen_leaf_geo", blend, link=False)
    rng = random.Random(1988)
    for _ in range(MOTE_DRAWS):
        rng.random()
    for idx in range(LEAF_COUNT):
        inst = _instance(
            f"Scatter_FallenLeaf_{idx:03d}",
            template,
            (rng.uniform(-16.0, -4.5), rng.uniform(-18.0, 5.0), GROUND_Z + 0.01),
        )
        inst.rotation_euler = (0.0, 0.0, rng.uniform(0.0, math.tau))
        sc = rng.uniform(0.85, 1.45)
        inst.scale = (sc, sc, sc)
    return LEAF_COUNT


def _setup_24fps_animation(scene: Any) -> int:
    """24 fps timeline 1..120; keyframe fan rotors and swing seats."""
    scene.render.fps = 24
    scene.frame_start = 1
    scene.frame_end = 120
    scene.frame_set(1)
    keyed = 0
    for obj in bpy.data.objects:
        if obj.name.startswith("PIVOT_FAN_BLADES_STAND"):
            # Standing fan rotor faces -Y (XZ plane): spin around local Y.
            obj.rotation_euler = (0.0, 0.0, 0.0)
            obj.keyframe_insert(data_path="rotation_euler", frame=1)
            obj.rotation_euler = (0.0, math.radians(1080.0), 0.0)
            obj.keyframe_insert(data_path="rotation_euler", frame=120)
        elif obj.name.startswith("PIVOT_FAN_BLADES"):
            # Ceiling fan rotor lies in XY: spin around local Z.
            obj.rotation_euler = (0.0, 0.0, 0.0)
            obj.keyframe_insert(data_path="rotation_euler", frame=1)
            obj.rotation_euler = (0.0, 0.0, math.radians(720.0))
            obj.keyframe_insert(data_path="rotation_euler", frame=120)
        elif obj.name.startswith("PIVOT_SWING_SEAT"):
            sign = 1.0 if obj.name.endswith("_L") else -1.0
            for frame, deg in ((1, 5.0 * sign), (60, -6.0 * sign), (120, 5.0 * sign)):
                obj.rotation_euler = (math.radians(deg), 0.0, 0.0)
                obj.keyframe_insert(data_path="rotation_euler", frame=frame)
        else:
            continue
        keyed += 1
    return keyed


def after_lookdev(ctx: Any) -> None:
    ctx.report["hooks"] = {
        "wall_weeds": _scatter_weeds(ctx),
        "fallen_leaves": _scatter_fallen_leaves(ctx),
        "animated_pivots": _setup_24fps_animation(ctx.scene),
    }


def after_mood(ctx: Any, mood: str) -> None:
    """After the day shots of a full run: 4-frame dolly + fan-spin test strip on Cam_01."""
    if mood != "day" or not ctx.render or ctx.cams is not None:
        return
    cam = ctx.cameras.get(HERO_CAMERA)
    logged = [e for e in ctx.report.get("exposure", {}).values() if e.get("camera") == HERO_CAMERA]
    if cam is None or not logged:
        return
    from blender_lib.lighting_rig import apply_shot_sun

    scene = ctx.scene
    cam_cfgs = {str(c.get("id")): c for c in ctx.manifest.get("cameras") or []}
    if ctx.rig is not None:
        apply_shot_sun(scene, ctx.rig, cam_cfgs.get(HERO_CAMERA, {}))
    scene.view_settings.exposure = float(logged[0]["ev"])
    scene.camera = cam
    scene.render.resolution_x = 640
    scene.render.resolution_y = 426
    scene.cycles.samples = 40
    base = cam.location.copy()
    frames = []
    for idx, frame_no in enumerate((1, 40, 80, 120)):
        scene.frame_set(frame_no)
        cam.location = (base.x - 0.14 * idx, base.y + 0.22 * idx, base.z)
        out = ctx.out_dir / f"05_anim_f{frame_no:03d}.png"
        scene.render.filepath = str(out)
        bpy.ops.render.render(write_still=True)
        frames.append(out.relative_to(ctx.scene_dir).as_posix())
    cam.location = base
    scene.frame_set(1)
    ctx.report["anim_strip"] = frames


def build_HeroMat_MountainBasinRidges(ctx: Any, spec: dict[str, Any]) -> Any:  # noqa: N802
    """Slope- and elevation-blended wooded foothill, rocky crag and misty peak shader."""
    mat = bpy.data.materials.new("HeroMat_MountainBasinRidges")
    nt = ensure_node_tree(mat)
    bsdf = find_node_by_type(nt, "BSDF_PRINCIPLED")
    if bsdf is None:
        return mat

    geom = nt.nodes.new("ShaderNodeNewGeometry")
    sep_pos = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(geom.outputs["Position"], sep_pos.inputs["Vector"])
    sep_nrm = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(geom.outputs["Normal"], sep_nrm.inputs["Vector"])

    # Multi-scale forest canopy clumps and rock strata breakup.
    noise_macro = nt.nodes.new("ShaderNodeTexNoise")
    noise_macro.inputs["Scale"].default_value = 0.024
    noise_macro.inputs["Detail"].default_value = 9.0
    noise_macro.inputs["Roughness"].default_value = 0.72
    nt.links.new(geom.outputs["Position"], noise_macro.inputs["Vector"])

    noise_canopy = nt.nodes.new("ShaderNodeTexNoise")
    noise_canopy.inputs["Scale"].default_value = 0.24
    noise_canopy.inputs["Detail"].default_value = 8.0
    noise_canopy.inputs["Roughness"].default_value = 0.78
    nt.links.new(geom.outputs["Position"], noise_canopy.inputs["Vector"])

    noise_rock = nt.nodes.new("ShaderNodeTexVoronoi")
    noise_rock.feature = "F1"
    noise_rock.inputs["Scale"].default_value = 0.09
    nt.links.new(geom.outputs["Position"], noise_rock.inputs["Vector"])

    # Perturb world Z with macro noise so the elevation bands weave across the slopes.
    z_jitter = nt.nodes.new("ShaderNodeMath")
    z_jitter.operation = "MULTIPLY_ADD"
    z_jitter.inputs[1].default_value = 28.0
    z_jitter.inputs[2].default_value = -14.0
    nt.links.new(noise_macro.outputs["Fac"], z_jitter.inputs[0])

    z_add = nt.nodes.new("ShaderNodeMath")
    z_add.operation = "ADD"
    nt.links.new(sep_pos.outputs["Z"], z_add.inputs[0])
    nt.links.new(z_jitter.outputs["Value"], z_add.inputs[1])

    z_norm = nt.nodes.new("ShaderNodeMapRange")
    z_norm.inputs["From Min"].default_value = 2.0
    z_norm.inputs["From Max"].default_value = 96.0
    z_norm.inputs["To Min"].default_value = 0.0
    z_norm.inputs["To Max"].default_value = 1.0
    nt.links.new(z_add.outputs["Value"], z_norm.inputs["Value"])

    # 4-stop palette: mossy foothill -> deep pine -> jade -> misty peak.
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    cr = ramp.color_ramp
    cr.elements[0].position = 0.0
    cr.elements[0].color = (0.08, 0.14, 0.05, 1.0)
    cr.elements[1].position = 0.34
    cr.elements[1].color = (0.05, 0.11, 0.06, 1.0)
    e_mid = cr.elements.new(0.68)
    e_mid.color = (0.07, 0.13, 0.11, 1.0)
    e_top = cr.elements.new(0.95)
    e_top.color = (0.13, 0.19, 0.22, 1.0)
    nt.links.new(z_norm.outputs["Result"], ramp.inputs["Fac"])

    # Rock only on steep faces (Normal.Z < 0.58).
    slope_mask = nt.nodes.new("ShaderNodeMapRange")
    slope_mask.inputs["From Min"].default_value = 0.36
    slope_mask.inputs["From Max"].default_value = 0.58
    slope_mask.inputs["To Min"].default_value = 0.78
    slope_mask.inputs["To Max"].default_value = 0.0
    nt.links.new(sep_nrm.outputs["Z"], slope_mask.inputs["Value"])

    rock_mix = nt.nodes.new("ShaderNodeMix")
    rock_mix.data_type = "RGBA"
    rock_mix.blend_type = "MIX"
    rfac = get_socket(rock_mix.inputs, "Factor_Float", "Factor", "Fac")
    ra = get_socket(rock_mix.inputs, "A_Color", "A")
    rb = get_socket(rock_mix.inputs, "B_Color", "B")
    rres = get_socket(rock_mix.outputs, "Result_Color", "Result")
    if rfac is not None:
        nt.links.new(slope_mask.outputs["Result"], rfac)
    if ra is not None:
        nt.links.new(ramp.outputs["Color"], ra)
    if rb is not None:
        rb.default_value = (0.20, 0.19, 0.17, 1.0)

    # Canopy light/shadow clumping so slopes never read flat.
    shade_map = nt.nodes.new("ShaderNodeMapRange")
    shade_map.inputs["From Min"].default_value = 0.22
    shade_map.inputs["From Max"].default_value = 0.78
    shade_map.inputs["To Min"].default_value = 0.56
    shade_map.inputs["To Max"].default_value = 1.28
    nt.links.new(noise_canopy.outputs["Fac"], shade_map.inputs["Value"])

    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.blend_type = "MULTIPLY"
    fac_s = get_socket(mix.inputs, "Factor_Float", "Factor", "Fac")
    a_s = get_socket(mix.inputs, "A_Color", "A")
    b_s = get_socket(mix.inputs, "B_Color", "B")
    res_s = get_socket(mix.outputs, "Result_Color", "Result")
    if fac_s is not None:
        fac_s.default_value = 1.0
    if a_s is not None and rres is not None:
        nt.links.new(rres, a_s)
    if b_s is not None:
        nt.links.new(shade_map.outputs["Result"], b_s)
    base_in = get_socket(bsdf.inputs, "Base Color")
    if base_in is not None and res_s is not None:
        nt.links.new(res_s, base_in)

    # Layered canopy + rock-ridge relief bump.
    bump_sum = nt.nodes.new("ShaderNodeMath")
    bump_sum.operation = "MULTIPLY_ADD"
    bump_sum.inputs[1].default_value = 0.65
    nt.links.new(noise_canopy.outputs["Fac"], bump_sum.inputs[0])
    nt.links.new(noise_rock.outputs["Distance"], bump_sum.inputs[2])

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.82
    bump.inputs["Distance"].default_value = 2.8
    nt.links.new(bump_sum.outputs["Value"], bump.inputs["Height"])
    norm_in = get_socket(bsdf.inputs, "Normal")
    if norm_in is not None:
        nt.links.new(bump.outputs["Normal"], norm_in)
    rough_in = get_socket(bsdf.inputs, "Roughness")
    if rough_in is not None:
        rough_in.default_value = 0.95
    return mat
