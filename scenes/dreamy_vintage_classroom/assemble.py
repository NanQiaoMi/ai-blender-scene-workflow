"""Master scene assembly, LookDev, and Cycles renderer for `dreamy_vintage_classroom`."""

from __future__ import annotations

import importlib.util
import json
import math
import random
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
    """Clear scene objects/datablocks without unloading Blender-MCP addon."""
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
    for lib in list(bpy.data.libraries):
        bpy.data.libraries.remove(lib)


def build_all_assets(*, render_clay: bool = False) -> list[Path]:
    """Build all 9 standalone `.blend` assets (and optional EEVEE clay turnarounds)."""
    import bpy

    from blender_lib import clay_turntable

    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    exported: list[Path] = []
    for asset in manifest["assets"]:
        if asset["source"] != "bpy_script":
            continue
        aid = asset["id"]
        script_path = SCENE_DIR / "assets" / aid / "build.py"
        mod = _load_module_from_file(f"classroom_asset_{aid}", script_path)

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


def _make_simple_mat(
    name: str,
    hex_color: str,
    *,
    roughness: float = 0.72,
    metallic: float = 0.0,
    emission_hex: str | None = None,
    emission_strength: float = 0.0,
) -> Any:
    import bpy

    from blender_lib._compat import ensure_node_tree, find_node_by_type, get_socket, hex_to_rgba

    mat = bpy.data.materials.new(name)
    nt = ensure_node_tree(mat)
    bsdf = find_node_by_type(nt, "BSDF_PRINCIPLED") or nt.nodes.new("ShaderNodeBsdfPrincipled")
    base_in = get_socket(bsdf.inputs, "Base Color")
    rough_in = get_socket(bsdf.inputs, "Roughness")
    metal_in = get_socket(bsdf.inputs, "Metallic")
    if base_in is not None:
        base_in.default_value = hex_to_rgba(hex_color)
    if rough_in is not None:
        rough_in.default_value = roughness
    if metal_in is not None:
        metal_in.default_value = metallic
    if emission_hex and emission_strength > 0.0:
        em_col = get_socket(bsdf.inputs, "Emission Color")
        em_str = get_socket(bsdf.inputs, "Emission Strength")
        if em_col is not None:
            em_col.default_value = hex_to_rgba(emission_hex)
        if em_str is not None:
            em_str.default_value = emission_strength
    return mat


def _make_sheer_curtain_mat() -> Any:
    """Create luminous backlit translucent sheer curtain shader."""
    import bpy

    from blender_lib._compat import ensure_node_tree, find_node_by_type, get_socket, hex_to_rgba

    mat = bpy.data.materials.new("Mat_SheerCurtain")
    nt = ensure_node_tree(mat)
    out_node = find_node_by_type(nt, "OUTPUT_MATERIAL") or nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = find_node_by_type(nt, "BSDF_PRINCIPLED") or nt.nodes.new("ShaderNodeBsdfPrincipled")
    base_in = get_socket(bsdf.inputs, "Base Color")
    rough_in = get_socket(bsdf.inputs, "Roughness")
    alpha_in = get_socket(bsdf.inputs, "Alpha")
    if base_in is not None:
        base_in.default_value = hex_to_rgba("#FFF5E4")
    if rough_in is not None:
        rough_in.default_value = 0.85
    if alpha_in is not None:
        alpha_in.default_value = 0.62

    translucent = nt.nodes.new("ShaderNodeBsdfTranslucent")
    t_col = get_socket(translucent.inputs, "Color")
    if t_col is not None:
        t_col.default_value = hex_to_rgba("#FFE7BE")

    mix_sh = nt.nodes.new("ShaderNodeMixShader")
    fac = get_socket(mix_sh.inputs, "Fac")
    if fac is not None:
        fac.default_value = 0.55
    bsdf_out = get_socket(bsdf.outputs, "BSDF")
    t_out = get_socket(translucent.outputs, "BSDF")
    if bsdf_out is not None:
        nt.links.new(bsdf_out, mix_sh.inputs[1])
    if t_out is not None:
        nt.links.new(t_out, mix_sh.inputs[2])
    surf_in = get_socket(out_node.inputs, "Surface")
    mix_out = get_socket(mix_sh.outputs, "Shader")
    if surf_in is not None and mix_out is not None:
        nt.links.new(mix_out, surf_in)
    return mat


def _resolve_albedo(stem: str) -> Path:
    seamless = TEX_DIR / f"{stem}_albedo_seamless.png"
    if seamless.is_file():
        return seamless
    return TEX_DIR / f"{stem}_albedo.png"


def _populate_extra_classroom_instances() -> None:
    """Instantiate rows of student desks, second ceiling fan, exterior cherry trees & petals."""
    import bmesh
    import bpy

    from blender_lib._compat import ensure_collection

    hero_col = ensure_collection("02_Hero")
    props_col = ensure_collection("03_Props")
    foliage_col = ensure_collection("04_Foliage")

    # 1. Duplicate student desks into classic 3 columns x 3 rows classroom arrangement
    desk_blend = SCENE_DIR / "assets" / "student_desk_chair_set" / "asset.blend"
    rng = random.Random(1992)
    extra_desk_positions = [
        # Left window column
        (-2.05, 1.35),
        (-2.05, -0.35),
        (-2.05, -2.05),
        # Center column (front & back; middle (-0.35, -0.45) is already placed by manifest)
        (-0.35, 1.35),
        (-0.35, -2.15),
        # Right aisle column
        (1.65, 1.35),
        (1.65, -0.45),
        (1.65, -2.15),
    ]
    if desk_blend.is_file():
        for idx, (dx, dy) in enumerate(extra_desk_positions):
            root = bpy.data.objects.new(f"student_desk_row_{idx:02d}_root", None)
            root.location = (dx + rng.uniform(-0.04, 0.04), dy + rng.uniform(-0.04, 0.04), 0.0)
            root.rotation_euler = (0.0, 0.0, math.radians(rng.uniform(-2.2, 2.2)))
            hero_col.objects.link(root)
            with bpy.data.libraries.load(str(desk_blend), link=False) as (df, dt):
                dt.objects = list(df.objects)
            for obj in dt.objects:
                if obj is None:
                    continue
                # Keep hanging schoolbag & open book unique to the foreground hero desk
                if idx > 1 and any(tag in obj.name for tag in ("Schoolbag", "OpenBook")):
                    bpy.data.objects.remove(obj, do_unlink=True)
                    continue
                hero_col.objects.link(obj)
                if obj.parent is None:
                    obj.parent = root

    # 2. Add second vintage ceiling fan on right ceiling
    fan_blend = SCENE_DIR / "assets" / "ceiling_fan_vintage" / "asset.blend"
    if fan_blend.is_file():
        root = bpy.data.objects.new("ceiling_fan_right_root", None)
        root.location = (1.85, 1.55, 2.84)
        root.rotation_euler = (0.0, 0.0, math.radians(52.0))
        props_col.objects.link(root)
        with bpy.data.libraries.load(str(fan_blend), link=False) as (df, dt):
            dt.objects = list(df.objects)
        for obj in dt.objects:
            if obj is not None:
                props_col.objects.link(obj)
                if obj.parent is None:
                    obj.parent = root

    # 3. Exterior sunlit spring cherry-blossom & green canopy outside left windows (-X)
    # Casts realistic dappled spring shadows & fills window view with warm pink/green bokeh!
    tree_mesh = bpy.data.meshes.new("Exterior_SpringBlossomTrees_mesh")
    bm = bmesh.new()
    canopy_blobs = [
        (-5.2, -1.8, 2.2, 1.05),
        (-5.5, -0.4, 2.6, 1.15),
        (-5.1, 0.9, 2.1, 0.95),
        (-5.4, 2.3, 2.5, 1.10),
        (-6.2, 0.3, 3.3, 1.35),
        (-4.8, 1.6, 1.6, 0.72),
    ]
    for cx, cy, cz, rad in canopy_blobs:
        ret = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=rad)
        for v in ret["verts"]:
            bump = 1.0 + 0.14 * math.sin(v.co.x * 6.0 + cy) * math.cos(v.co.z * 6.0)
            v.co.x = v.co.x * bump + cx
            v.co.y = v.co.y * bump + cy
            v.co.z = v.co.z * bump * 0.85 + cz
    bm.to_mesh(tree_mesh)
    bm.free()
    for poly in tree_mesh.polygons:
        poly.use_smooth = True
    tree_obj = bpy.data.objects.new("Exterior_SpringBlossomTrees", tree_mesh)
    foliage_col.objects.link(tree_obj)

    # 4. Scattered pink cherry blossom petals on the sunlit classroom floor
    petal_mesh = bpy.data.meshes.new("Floor_CherryPetals_mesh")
    bm = bmesh.new()
    for _ in range(36):
        px = rng.uniform(-2.6, 2.2)
        py = rng.uniform(-2.2, 2.8)
        ret = bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=rng.uniform(0.014, 0.024))
        ang = rng.uniform(0.0, math.tau)
        ca, sa = math.cos(ang), math.sin(ang)
        for v in ret["verts"]:
            rx = v.co.x * ca - v.co.y * sa
            ry = v.co.x * sa + v.co.y * ca
            v.co.x = rx + px
            v.co.y = ry + py
            v.co.z = 0.004
    bm.to_mesh(petal_mesh)
    bm.free()
    petal_obj = bpy.data.objects.new("Floor_CherryPetals", petal_mesh)
    foliage_col.objects.link(petal_obj)


def apply_classroom_materials() -> dict[str, str]:
    """Bind all 7 AI hand-painted materials, sheer backlit curtains, and vintage props."""
    import bpy

    from blender_lib import stylized_shader

    mats: dict[str, Any] = {}
    for stem, tile_size, ao_tint, bump_s in (
        ("vintage_wood_desk", 1.0, "#422714", 0.16),
        ("worn_wood_floor", 1.8, "#472C17", 0.14),
        ("vintage_plaster_wall", 2.0, "#7A6552", 0.10),
        ("sage_dado_wood", 1.4, "#2F3D2A", 0.14),
    ):
        albedo = _resolve_albedo(stem)
        if albedo.is_file():
            mats[stem] = stylized_shader.build_box_projected_handpainted_material(
                f"Mat_{stem}",
                albedo,
                bump_path=TEX_DIR / f"{stem}_bump.png",
                roughness_path=TEX_DIR / f"{stem}_roughness.png",
                tile_size_m=tile_size,
                ao_tint_hex=ao_tint,
                bump_strength=bump_s,
            )

    for stem, key in (
        ("chalkboard_surface", "chalkboard"),
        ("vintage_wall_clock_face", "clock_face"),
        ("wall_poster_mountain", "poster"),
    ):
        albedo = TEX_DIR / f"{stem}_albedo.png"
        if albedo.is_file():
            mats[key] = stylized_shader.build_ortho_projected_material(
                f"Mat_{stem}",
                albedo,
                bump_path=TEX_DIR / f"{stem}_bump.png",
                roughness_path=TEX_DIR / f"{stem}_roughness.png",
            )

    mats["curtain"] = _make_sheer_curtain_mat()
    mats["fan_mint"] = _make_simple_mat(
        "Mat_VintageFanMint", "#94AA92", roughness=0.42, metallic=0.35
    )
    mats["lamp_green"] = _make_simple_mat(
        "Mat_EnamelGreen", "#2E4F42", roughness=0.28, metallic=0.25
    )
    mats["bulb_glow"] = _make_simple_mat(
        "Mat_WarmBulb", "#FFE0A3", roughness=0.1, emission_hex="#FFC978", emission_strength=9.0
    )
    mats["brass"] = _make_simple_mat("Mat_AgedBrass", "#B68C48", roughness=0.36, metallic=0.82)
    mats["globe"] = _make_simple_mat("Mat_VintageGlobe", "#8CA69B", roughness=0.52)
    mats["pencil_case"] = _make_simple_mat(
        "Mat_TinPencilCase", "#496D56", roughness=0.38, metallic=0.4
    )
    mats["paper"] = _make_simple_mat("Mat_AgedPaper", "#EFE3CC", roughness=0.84)
    mats["canvas_bag"] = _make_simple_mat("Mat_CanvasSchoolbag", "#B89D7A", roughness=0.88)
    mats["terracotta"] = _make_simple_mat("Mat_Terracotta", "#B46748", roughness=0.76)
    mats["foliage"] = _make_simple_mat("Mat_IvyFoliage", "#5D8047", roughness=0.68)
    mats["blossom_tree"] = _make_simple_mat(
        "Mat_SpringBlossomTree",
        "#F5B8C4",
        roughness=0.75,
        emission_hex="#FFD5BE",
        emission_strength=0.45,
    )
    mats["petal"] = _make_simple_mat("Mat_CherryPetal", "#F2A2B4", roughness=0.65)
    mats["chalk"] = _make_simple_mat("Mat_WhiteChalk", "#F2EFE8", roughness=0.92)
    mats["dark_metal"] = _make_simple_mat("Mat_DarkIron", "#2B2B2E", roughness=0.45, metallic=0.65)
    book_palette = (
        _make_simple_mat("Mat_BookRust", "#9B4B39", roughness=0.78),
        _make_simple_mat("Mat_BookTeal", "#3F6973", roughness=0.78),
        _make_simple_mat("Mat_BookOchre", "#C59348", roughness=0.78),
        _make_simple_mat("Mat_BookOlive", "#5F744A", roughness=0.78),
    )

    assigned: dict[str, str] = {}
    for obj in bpy.data.objects:
        if obj.type != "MESH":
            continue
        name = obj.name
        chosen = mats.get("vintage_wood_desk")

        if "Classroom_Floor" in name or "Classroom_Ceiling" in name or "Classroom_Dais" in name:
            chosen = mats.get("worn_wood_floor", chosen)
        elif "Classroom_Plaster" in name:
            chosen = mats.get("vintage_plaster_wall", chosen)
        elif "Classroom_Dado" in name:
            chosen = mats.get("sage_dado_wood", chosen)
        elif "Curtain_Sheer" in name:
            chosen = mats["curtain"]
        elif (
            "Curtain_Rod" in name
            or "Clock_Hand" in name
            or "Clock_CenterPin" in name
            or "Lamp_Cord" in name
        ):
            chosen = mats["dark_metal"]
        elif "Chalkboard_Surface" in name and "chalkboard" in mats:
            stylized_shader.apply_planar_front_uv(obj)
            chosen = mats["chalkboard"]
        elif "Clock_DialFace" in name and "clock_face" in mats:
            stylized_shader.apply_planar_front_uv(obj)
            chosen = mats["clock_face"]
        elif "PosterCanvas" in name and "poster" in mats:
            stylized_shader.apply_planar_front_uv(obj)
            chosen = mats["poster"]
        elif "Chalkboard_Chalk" in name:
            chosen = mats["chalk"]
        elif "Globe_Brass" in name:
            chosen = mats["brass"]
        elif "Globe_Sphere" in name:
            chosen = mats["globe"]
        elif "Fan_" in name:
            chosen = mats["fan_mint"]
        elif "Lamp_EnamelShade" in name:
            chosen = mats["lamp_green"]
        elif "Lamp_BulbGlow" in name:
            chosen = mats["bulb_glow"]
        elif "PencilCase" in name:
            chosen = mats["pencil_case"]
        elif "OpenBook" in name:
            chosen = mats["paper"]
        elif "Schoolbag" in name:
            chosen = mats["canvas_bag"]
        elif "Terracotta" in name:
            chosen = mats["terracotta"]
        elif "FoliageLeaves" in name:
            chosen = mats["foliage"]
        elif "SpringBlossomTrees" in name:
            chosen = mats["blossom_tree"]
        elif "CherryPetals" in name:
            chosen = mats["petal"]
        elif "BookC" in name or "CubbyBook" in name or "Lectern_Book" in name:
            chosen = book_palette[sum(ord(ch) for ch in name) % len(book_palette)]

        if chosen is not None:
            stylized_shader.assign_material(obj, chosen)
            assigned[name] = chosen.name

    return assigned


def run_full_assembly(*, render_final: bool = True, samples: int = 64) -> dict[str, Any]:
    """Assemble vintage classroom, bind textures + golden lighting, and render Cycles."""
    import bpy

    from blender_lib import lighting_env, scene_assembler
    from blender_lib._compat import ensure_node_tree, find_node_by_type, get_socket

    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    master_blend = SCENE_DIR / "scene_master.blend"
    _reset_scene_in_place()
    bpy.ops.wm.save_as_mainfile(filepath=str(master_blend))

    report = scene_assembler.assemble_scene(MANIFEST_PATH, clear_existing=True, link=False)
    _populate_extra_classroom_instances()
    mat_map = apply_classroom_materials()

    lights = lighting_env.setup_four_layer_lighting(manifest)
    # Aim the two window golden portal AREA lights diagonally inward across the classroom!
    from blender_lib._compat import compute_look_at_rotation_euler

    for pname, target in (
        ("WindowGoldenPortal_Front", (1.2, 3.3, 1.2)),
        ("WindowGoldenPortal_Mid", (0.8, 0.4, 0.8)),
        ("CoolShadowBounce_Right", (-0.5, 1.5, 1.2)),
    ):
        pobj = bpy.data.objects.get(pname)
        if pobj is not None:
            pobj.rotation_euler = compute_look_at_rotation_euler(tuple(pobj.location), target)
            if hasattr(pobj.data, "size"):
                pobj.data.size = 1.6
    atmo = lighting_env.setup_atmosphere(manifest, bounds_m=(9.0, 9.5, 3.6))

    # Boost forward scattering anisotropy on FogVolume for dreamy Shinkai-style golden sunbeams!
    fog_mat = bpy.data.materials.get("FogVolume_Mat")
    if fog_mat is not None:
        nt = ensure_node_tree(fog_mat)
        vp = find_node_by_type(nt, "VOLUME_PRINCIPLED")
        if vp is not None:
            ani = get_socket(vp.inputs, "Anisotropy")
            if ani is not None:
                ani.default_value = 0.68

    cycles = lighting_env.configure_cycles_and_compositor(
        samples=samples,
        glare_threshold=1.05,
        glare_strength=0.42,
    )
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
    """Build standalone assets, assemble the dreamy vintage classroom, and render Cycles."""
    build_all_assets(render_clay=False)
    run_full_assembly(render_final=True, samples=64)


if __name__ == "__main__":
    main()
