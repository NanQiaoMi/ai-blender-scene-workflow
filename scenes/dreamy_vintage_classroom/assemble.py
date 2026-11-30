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
    """Create realistic Fresnel transparent + backlit translucent sheer voile curtain shader."""
    import bpy

    from blender_lib._compat import ensure_node_tree, find_node_by_type, get_socket, hex_to_rgba

    mat = bpy.data.materials.new("Mat_SheerCurtain")
    nt = ensure_node_tree(mat)
    out_node = find_node_by_type(nt, "OUTPUT_MATERIAL") or nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = find_node_by_type(nt, "BSDF_PRINCIPLED") or nt.nodes.new("ShaderNodeBsdfPrincipled")
    base_in = get_socket(bsdf.inputs, "Base Color")
    rough_in = get_socket(bsdf.inputs, "Roughness")
    if base_in is not None:
        base_in.default_value = hex_to_rgba("#FBF0DF")
    if rough_in is not None:
        rough_in.default_value = 0.88

    # Backlit warm translucent cloth
    translucent = nt.nodes.new("ShaderNodeBsdfTranslucent")
    t_col = get_socket(translucent.inputs, "Color")
    if t_col is not None:
        t_col.default_value = hex_to_rgba("#FFE2B2")

    cloth_mix = nt.nodes.new("ShaderNodeMixShader")
    cloth_fac = get_socket(cloth_mix.inputs, "Fac")
    if cloth_fac is not None:
        cloth_fac.default_value = 0.62
    nt.links.new(get_socket(bsdf.outputs, "BSDF"), cloth_mix.inputs[1])
    nt.links.new(get_socket(translucent.outputs, "BSDF"), cloth_mix.inputs[2])

    # Fine sheer gauze transparency driven by Layer Weight (Facing):
    # Straight-on rays pass cleanly through the gauze; folded grazing edges look thicker & glowing!
    transparent = nt.nodes.new("ShaderNodeBsdfTransparent")
    tr_col = get_socket(transparent.inputs, "Color")
    if tr_col is not None:
        tr_col.default_value = hex_to_rgba("#FFF5E6")

    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw_blend = get_socket(lw.inputs, "Blend")
    if lw_blend is not None:
        lw_blend.default_value = 0.42

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (0.30, 0.30, 0.30, 1.0)
    ramp.color_ramp.elements[1].position = 1.0
    ramp.color_ramp.elements[1].color = (0.88, 0.88, 0.88, 1.0)
    nt.links.new(get_socket(lw.outputs, "Facing"), get_socket(ramp.inputs, "Fac"))

    sheer_mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(get_socket(ramp.outputs, "Color"), get_socket(sheer_mix.inputs, "Fac"))
    nt.links.new(get_socket(transparent.outputs, "BSDF"), sheer_mix.inputs[1])
    nt.links.new(get_socket(cloth_mix.outputs, "Shader"), sheer_mix.inputs[2])

    # Let sunlight shadow rays mostly pass through the sheer voile so crisp window sunbeams survive!
    lp = nt.nodes.new("ShaderNodeLightPath")
    shadow_mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(get_socket(lp.outputs, "Is Shadow Ray"), get_socket(shadow_mix.inputs, "Fac"))
    nt.links.new(get_socket(sheer_mix.outputs, "Shader"), shadow_mix.inputs[1])
    nt.links.new(get_socket(transparent.outputs, "BSDF"), shadow_mix.inputs[2])

    nt.links.new(get_socket(shadow_mix.outputs, "Shader"), get_socket(out_node.inputs, "Surface"))
    return mat


def _make_vintage_globe_mat() -> Any:
    """Create procedural antique parchment-and-ocean vintage terrestrial globe material."""
    import bpy

    from blender_lib._compat import ensure_node_tree, find_node_by_type, get_socket, hex_to_rgba

    mat = bpy.data.materials.new("Mat_VintageGlobe")
    nt = ensure_node_tree(mat)
    bsdf = find_node_by_type(nt, "BSDF_PRINCIPLED") or nt.nodes.new("ShaderNodeBsdfPrincipled")

    tc = nt.nodes.new("ShaderNodeTexCoord")
    noise = nt.nodes.new("ShaderNodeTexNoise")
    for name, val in (("Scale", 4.5), ("Detail", 8.0), ("Roughness", 0.58)):
        sock = get_socket(noise.inputs, name)
        if sock is not None:
            sock.default_value = val
    nt.links.new(get_socket(tc.outputs, "Object"), get_socket(noise.inputs, "Vector"))

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.44
    ramp.color_ramp.elements[0].color = hex_to_rgba("#597E87")  # Vintage ocean teal
    e_mid = ramp.color_ramp.elements.new(0.50)
    e_mid.color = hex_to_rgba("#C8AB78")  # Antique parchment coastline
    ramp.color_ramp.elements[2].position = 0.64
    ramp.color_ramp.elements[2].color = hex_to_rgba("#9B7A4B")  # Warm ochre continents
    nt.links.new(get_socket(noise.outputs, "Fac"), get_socket(ramp.inputs, "Fac"))

    nt.links.new(get_socket(ramp.outputs, "Color"), get_socket(bsdf.inputs, "Base Color"))
    rough_in = get_socket(bsdf.inputs, "Roughness")
    if rough_in is not None:
        rough_in.default_value = 0.34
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

    # 3. Exterior sunlit cherry-blossom canopy + golden sky backdrop outside (-X).
    # Shadow-transparent so real SUN passes freely while windows show dreamy spring glow.
    sky_mesh = bpy.data.meshes.new("Exterior_GoldenSkyCard_mesh")
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=7.5)
    for v in bm.verts:
        # Vertical plane facing +X at x = -8.2
        nx, ny, nz = 0.0, v.co.x, v.co.y
        v.co.x, v.co.y, v.co.z = nx, ny, nz
    bm.to_mesh(sky_mesh)
    bm.free()
    sky_obj = bpy.data.objects.new("Exterior_GoldenSkyCard", sky_mesh)
    sky_obj.location = (-8.2, 0.4, 2.2)
    sky_obj.visible_shadow = False
    foliage_col.objects.link(sky_obj)

    tree_mesh = bpy.data.meshes.new("Exterior_SpringBlossomTrees_mesh")
    bm = bmesh.new()
    canopy_blobs = [
        (-5.6, -2.0, 2.3, 0.95),
        (-6.0, -0.5, 2.8, 1.05),
        (-5.5, 1.0, 2.2, 0.90),
        (-5.9, 2.4, 2.6, 1.05),
    ]
    for cx, cy, cz, rad in canopy_blobs:
        ret = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=rad)
        for v in ret["verts"]:
            bump = 1.0 + 0.16 * math.sin(v.co.x * 7.0 + cy) * math.cos(v.co.z * 7.0)
            v.co.x = v.co.x * bump + cx
            v.co.y = v.co.y * bump + cy
            v.co.z = v.co.z * bump * 0.85 + cz
    bm.to_mesh(tree_mesh)
    bm.free()
    for poly in tree_mesh.polygons:
        poly.use_smooth = True
    tree_obj = bpy.data.objects.new("Exterior_SpringBlossomTrees", tree_mesh)
    tree_obj.visible_shadow = False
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
    mats["brass"] = _make_simple_mat("Mat_AgedBrass", "#B68C48", roughness=0.32, metallic=0.85)
    mats["globe"] = _make_vintage_globe_mat()
    mats["pencil_case"] = _make_simple_mat(
        "Mat_TinPencilCase", "#3F634D", roughness=0.35, metallic=0.42
    )
    mats["paper"] = _make_simple_mat("Mat_AgedPaper", "#EFE3CC", roughness=0.84)
    mats["book_cover"] = _make_simple_mat("Mat_OpenBookCover", "#4C5D4A", roughness=0.76)
    mats["canvas_bag"] = _make_simple_mat("Mat_CanvasSchoolbag", "#AE916D", roughness=0.88)
    mats["leather_strap"] = _make_simple_mat("Mat_LeatherStrap", "#5C3A22", roughness=0.58)
    mats["terracotta"] = _make_simple_mat("Mat_Terracotta", "#B46748", roughness=0.76)
    mats["soil"] = _make_simple_mat("Mat_PlantSoil", "#3A2B20", roughness=0.95)
    mats["foliage"] = _make_simple_mat("Mat_IvyFoliage", "#4F7839", roughness=0.56)
    mats["blossom_tree"] = _make_simple_mat(
        "Mat_SpringBlossomTree",
        "#F5B4C2",
        roughness=0.72,
        emission_hex="#FFD5BE",
        emission_strength=1.1,
    )
    mats["sky_card"] = _make_simple_mat(
        "Mat_GoldenSkyCard",
        "#FFE1B3",
        roughness=1.0,
        emission_hex="#FFD699",
        emission_strength=2.2,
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
        elif "OpenBook_Cover" in name:
            chosen = mats["book_cover"]
        elif "OpenBook" in name:
            chosen = mats["paper"]
        elif "BuckleBrass" in name:
            chosen = mats["brass"]
        elif "Schoolbag_Strap" in name or "Schoolbag_Handle" in name:
            chosen = mats["leather_strap"]
        elif "Schoolbag" in name:
            chosen = mats["canvas_bag"]
        elif "BagHook" in name or "RodRings" in name:
            chosen = mats["dark_metal"]
        elif "Terracotta" in name:
            chosen = mats["terracotta"]
        elif "Plant_Soil" in name:
            chosen = mats["soil"]
        elif "FoliageLeaves" in name:
            chosen = mats["foliage"]
        elif "SpringBlossomTrees" in name:
            chosen = mats["blossom_tree"]
        elif "GoldenSkyCard" in name:
            chosen = mats["sky_card"]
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
    # Aim the subtle right cool shadow bounce AREA light gently inward
    from blender_lib._compat import compute_look_at_rotation_euler

    pobj = bpy.data.objects.get("CoolShadowBounce_Right")
    if pobj is not None:
        pobj.rotation_euler = compute_look_at_rotation_euler(tuple(pobj.location), (-0.5, 1.5, 1.2))
        if hasattr(pobj.data, "size"):
            pobj.data.size = 2.4
    # Give worn wooden floor a warm sunlit satin sheen so window light pools shimmer across planks
    floor_mat = bpy.data.materials.get("Mat_worn_wood_floor")
    if floor_mat is not None:
        f_nt = ensure_node_tree(floor_mat)
        f_bsdf = find_node_by_type(f_nt, "BSDF_PRINCIPLED")
        if f_bsdf is not None:
            coat = get_socket(f_bsdf.inputs, "Coat Weight", "Clearcoat")
            if coat is not None:
                coat.default_value = 0.25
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
