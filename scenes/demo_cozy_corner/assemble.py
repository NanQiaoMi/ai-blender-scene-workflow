"""Master scene builder, LookDev material binder, and Cycles renderer for `demo_cozy_corner`."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from typing import Any

SCENE_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCENE_DIR.parent.parent
MANIFEST_PATH = SCENE_DIR / "scene_manifest.json"
TEX_DIR = SCENE_DIR / "refs" / "textures"
RENDERS_DIR = SCENE_DIR / "renders"

if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def _load_module_from_file(name: str, file_path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, file_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Unable to load module `{name}` from {file_path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _reset_scene_in_place() -> None:
    """Clear scene objects/datablocks without unloading active addons (safe for Blender-MCP)."""
    import bpy

    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for col in list(bpy.data.collections):
        bpy.data.collections.remove(col)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat)
    for light in list(bpy.data.lights):
        bpy.data.lights.remove(light)
    for cam in list(bpy.data.cameras):
        bpy.data.cameras.remove(cam)


def build_all_assets(*, render_clay: bool = False) -> list[Path]:
    """Execute every `bpy_script` asset build script and export standalone `asset.blend` files."""
    import bpy

    from blender_lib import clay_turntable

    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    exported: list[Path] = []
    for asset in manifest["assets"]:
        if asset["source"] != "bpy_script":
            continue
        aid = asset["id"]
        script_path = SCENE_DIR / "assets" / aid / "build.py"
        mod = _load_module_from_file(f"demo_asset_{aid}", script_path)

        _reset_scene_in_place()
        mod.build_asset()
        out_blend = script_path.parent / "asset.blend"
        bpy.ops.wm.save_as_mainfile(filepath=str(out_blend), copy=True)
        exported.append(out_blend)

        if render_clay and asset.get("views_required") != ["none"]:
            mesh_objs = [o for o in bpy.data.objects if o.type == "MESH"]
            clay_turntable.render_asset_clay_views(
                mesh_objs,
                script_path.parent / "clay_renders",
                resolution=(512, 512),
            )
    return exported


def _make_emissive_material(name: str, hex_color: str, strength: float) -> Any:
    import bpy

    from blender_lib._compat import ensure_node_tree, find_node_by_type, get_socket, hex_to_rgba

    mat = bpy.data.materials.new(name)
    nt = ensure_node_tree(mat)
    bsdf = find_node_by_type(nt, "BSDF_PRINCIPLED") or nt.nodes.new("ShaderNodeBsdfPrincipled")
    rgba = hex_to_rgba(hex_color)
    base_in = get_socket(bsdf.inputs, "Base Color")
    em_col = get_socket(bsdf.inputs, "Emission Color")
    em_str = get_socket(bsdf.inputs, "Emission Strength")
    if base_in is not None:
        base_in.default_value = rgba
    if em_col is not None:
        em_col.default_value = rgba
    if em_str is not None:
        em_str.default_value = strength
    return mat


def _make_matte_material(name: str, hex_color: str, roughness: float = 0.78) -> Any:
    import bpy

    from blender_lib._compat import ensure_node_tree, find_node_by_type, get_socket, hex_to_rgba

    mat = bpy.data.materials.new(name)
    nt = ensure_node_tree(mat)
    bsdf = find_node_by_type(nt, "BSDF_PRINCIPLED") or nt.nodes.new("ShaderNodeBsdfPrincipled")
    base_in = get_socket(bsdf.inputs, "Base Color")
    rough_in = get_socket(bsdf.inputs, "Roughness")
    if base_in is not None:
        base_in.default_value = hex_to_rgba(hex_color)
    if rough_in is not None:
        rough_in.default_value = roughness
    return mat


def _resolve_albedo(stem: str) -> Path:
    seamless = TEX_DIR / f"{stem}_albedo_seamless.png"
    if seamless.is_file():
        return seamless
    return TEX_DIR / f"{stem}_albedo.png"


def apply_demo_materials() -> dict[str, str]:
    """Create and bind all AI hand-painted materials and emissive story accents."""
    import bpy

    from blender_lib import stylized_shader

    materials: dict[str, Any] = {}
    for stem, tile_size, ao_tint in (
        ("aged_cedar_wood", 1.2, "#382419"),
        ("cream_plaster_wall", 1.5, "#6E5D4E"),
        ("mossy_cobblestone", 1.6, "#2D382B"),
    ):
        albedo = _resolve_albedo(stem)
        if albedo.is_file():
            materials[stem] = stylized_shader.build_box_projected_handpainted_material(
                f"Mat_{stem}",
                albedo,
                bump_path=TEX_DIR / f"{stem}_bump.png",
                roughness_path=TEX_DIR / f"{stem}_roughness.png",
                tile_size_m=tile_size,
                ao_tint_hex=ao_tint,
            )

    sign_albedo = TEX_DIR / "tea_kiosk_signboard_albedo.png"
    if sign_albedo.is_file():
        materials["signboard"] = stylized_shader.build_ortho_projected_material(
            "Mat_tea_kiosk_signboard",
            sign_albedo,
            bump_path=TEX_DIR / "tea_kiosk_signboard_bump.png",
            roughness_path=TEX_DIR / "tea_kiosk_signboard_roughness.png",
        )

    materials["roof_tile"] = _make_matte_material("Mat_RoofTile_Slate", "#3C4B5E", 0.74)
    materials["iron"] = _make_matte_material("Mat_WroughtIron", "#2B2D33", 0.48)
    materials["foliage"] = _make_matte_material("Mat_StylizedShrub", "#4E7344", 0.72)
    materials["blossom"] = _make_matte_material("Mat_WarmBlossom", "#F2B880", 0.65)
    materials["lantern_glow"] = _make_emissive_material("Mat_LanternGlow", "#FFA64D", 5.5)
    materials["window_glow"] = _make_emissive_material("Mat_WindowGlow", "#FFBD6E", 3.8)

    assigned: dict[str, str] = {}
    for obj in bpy.data.objects:
        if obj.type != "MESH":
            continue
        name = obj.name
        chosen = materials.get("aged_cedar_wood")
        if name.startswith("CobbleBase") or "Plinth" in name or "StoneBase" in name:
            chosen = materials.get("mossy_cobblestone", chosen)
        elif "Wall_" in name:
            chosen = materials.get("cream_plaster_wall", chosen)
        elif "Signboard" in name and "signboard" in materials:
            stylized_shader.apply_planar_front_uv(obj)
            chosen = materials["signboard"]
        elif "Roof" in name:
            chosen = materials["roof_tile"]
        elif "LanternGlow" in name:
            chosen = materials["lantern_glow"]
        elif "WindowGlow" in name:
            chosen = materials["window_glow"]
        elif any(tok in name for tok in ("Arm", "Brace", "Collar", "Hook")):
            chosen = materials["iron"]
        elif "ShrubFoliage" in name:
            chosen = materials["foliage"]
        elif "Blossoms" in name:
            chosen = materials["blossom"]

        if chosen is not None:
            stylized_shader.assign_material(obj, chosen)
            assigned[name] = chosen.name

    return assigned


def run_full_assembly(*, render_final: bool = True, samples: int = 64) -> dict[str, Any]:
    """Assemble all assets, apply hand-painted materials, 4-layer lighting, and render Cycles."""
    import bpy

    from blender_lib import lighting_env, scene_assembler

    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    master_blend = SCENE_DIR / "scene_master.blend"
    _reset_scene_in_place()
    bpy.ops.wm.save_as_mainfile(filepath=str(master_blend))
    report = scene_assembler.assemble_scene(MANIFEST_PATH, clear_existing=True, link=False)
    mat_map = apply_demo_materials()
    lights = lighting_env.setup_four_layer_lighting(manifest)
    atmo = lighting_env.setup_atmosphere(manifest)
    cycles = lighting_env.configure_cycles_and_compositor(samples=samples)

    master_blend = SCENE_DIR / "scene_master.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(master_blend))

    final_render: Path | None = None
    if render_final:
        RENDERS_DIR.mkdir(parents=True, exist_ok=True)
        final_render = RENDERS_DIR / "04_final_cycles.png"
        scene = bpy.context.scene
        scene.render.image_settings.file_format = "PNG"
        scene.render.filepath = str(final_render)
        bpy.ops.render.render(write_still=True)

    return {
        "assembly": report,
        "materials_bound": len(mat_map),
        "lights": lights,
        "atmosphere": atmo,
        "cycles": cycles,
        "master_blend": str(master_blend),
        "final_render": str(final_render) if final_render else None,
    }


def main() -> None:
    """Build standalone assets first, then run full assembly and Cycles render."""
    build_all_assets(render_clay=False)
    run_full_assembly(render_final=True, samples=64)


if __name__ == "__main__":
    main()
