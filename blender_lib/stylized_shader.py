"""Stylized hand-painted shader factory: Box Projection, Planar UV, AO & Foliage filters."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from blender_lib._compat import ensure_node_tree, find_node_by_type, get_socket, hex_to_rgba


def _load_image_datablock(path: Path, *, non_color: bool = False) -> Any:
    import bpy

    resolved = str(path.resolve())
    for existing in bpy.data.images:
        if getattr(existing, "filepath", "") == resolved:
            if non_color:
                existing.colorspace_settings.name = "Non-Color"
            return existing

    img = bpy.data.images.load(resolved)
    if non_color:
        img.colorspace_settings.name = "Non-Color"
    return img


def _wire_ao_tint(
    nt: Any,
    color_output: Any,
    bsdf: Any,
    *,
    ao_tint_hex: str,
    ao_strength: float,
    ao_samples: int = 8,
) -> None:
    base_in = get_socket(bsdf.inputs, "Base Color")
    if base_in is None:
        return
    if ao_strength <= 0.0:
        nt.links.new(color_output, base_in)
        return

    ao_node = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao_node.samples = max(1, int(ao_samples))
    dist_sock = get_socket(ao_node.inputs, "Distance")
    if dist_sock is not None:
        dist_sock.default_value = 0.35

    tint_mix = nt.nodes.new("ShaderNodeMix")
    tint_mix.data_type = "RGBA"
    tint_mix.blend_type = "MULTIPLY"
    fac_sock = get_socket(tint_mix.inputs, "Factor_Float", "Factor", "Fac")
    if fac_sock is not None:
        fac_sock.default_value = ao_strength

    a_sock = get_socket(tint_mix.inputs, "A_Color", "A")
    b_sock = get_socket(tint_mix.inputs, "B_Color", "B")
    if a_sock is not None:
        nt.links.new(color_output, a_sock)

    ao_color_mix = nt.nodes.new("ShaderNodeMix")
    ao_color_mix.data_type = "RGBA"
    ao_color_mix.blend_type = "MIX"
    ao_fac = get_socket(ao_color_mix.inputs, "Factor_Float", "Factor", "Fac")
    ao_a = get_socket(ao_color_mix.inputs, "A_Color", "A")
    ao_b = get_socket(ao_color_mix.inputs, "B_Color", "B")
    ao_out = get_socket(ao_node.outputs, "AO")
    if ao_out is not None and ao_fac is not None:
        nt.links.new(ao_out, ao_fac)
    if ao_a is not None:
        ao_a.default_value = hex_to_rgba(ao_tint_hex)
    if ao_b is not None:
        ao_b.default_value = (1.0, 1.0, 1.0, 1.0)

    ao_res = get_socket(ao_color_mix.outputs, "Result_Color", "Result")
    if ao_res is not None and b_sock is not None:
        nt.links.new(ao_res, b_sock)

    final_res = get_socket(tint_mix.outputs, "Result_Color", "Result")
    if final_res is not None:
        nt.links.new(final_res, base_in)


def _wire_bump_and_roughness(
    nt: Any,
    bsdf: Any,
    vec_output: Any,
    *,
    projection: str,
    box_blend: float,
    bump_path: Path | None,
    roughness_path: Path | None,
    bump_strength: float,
    roughness_default: float,
    normal_path: Path | None = None,
    normal_strength: float = 0.65,
    extension: str | None = None,
) -> None:
    rough_in = get_socket(bsdf.inputs, "Roughness")
    if roughness_path is not None and roughness_path.is_file():
        r_tex = nt.nodes.new("ShaderNodeTexImage")
        r_tex.image = _load_image_datablock(roughness_path, non_color=True)
        r_tex.projection = projection
        if projection == "BOX":
            r_tex.projection_blend = box_blend
        if extension is not None:
            r_tex.extension = extension
        r_vec = get_socket(r_tex.inputs, "Vector")
        if r_vec is not None:
            nt.links.new(vec_output, r_vec)
        r_out = get_socket(r_tex.outputs, "Color")
        if r_out is not None and rough_in is not None:
            nt.links.new(r_out, rough_in)
    elif rough_in is not None:
        rough_in.default_value = roughness_default

    normal_out: Any | None = None
    if normal_path is not None and normal_path.is_file():
        n_tex = nt.nodes.new("ShaderNodeTexImage")
        n_tex.image = _load_image_datablock(normal_path, non_color=True)
        n_tex.projection = projection
        if projection == "BOX":
            n_tex.projection_blend = box_blend
        if extension is not None:
            n_tex.extension = extension
        n_vec = get_socket(n_tex.inputs, "Vector")
        if n_vec is not None:
            nt.links.new(vec_output, n_vec)

        norm_node = nt.nodes.new("ShaderNodeNormalMap")
        n_str = get_socket(norm_node.inputs, "Strength")
        if n_str is not None:
            n_str.default_value = normal_strength
        n_col_out = get_socket(n_tex.outputs, "Color")
        n_col_in = get_socket(norm_node.inputs, "Color")
        if n_col_out is not None and n_col_in is not None:
            nt.links.new(n_col_out, n_col_in)
        normal_out = get_socket(norm_node.outputs, "Normal")

    bsdf_norm = get_socket(bsdf.inputs, "Normal")
    if bump_path is not None and bump_path.is_file():
        b_tex = nt.nodes.new("ShaderNodeTexImage")
        b_tex.image = _load_image_datablock(bump_path, non_color=True)
        b_tex.projection = projection
        if projection == "BOX":
            b_tex.projection_blend = box_blend
        if extension is not None:
            b_tex.extension = extension
        b_vec = get_socket(b_tex.inputs, "Vector")
        if b_vec is not None:
            nt.links.new(vec_output, b_vec)

        bump_node = nt.nodes.new("ShaderNodeBump")
        str_sock = get_socket(bump_node.inputs, "Strength")
        dist_sock = get_socket(bump_node.inputs, "Distance")
        if str_sock is not None:
            str_sock.default_value = bump_strength
        if dist_sock is not None:
            dist_sock.default_value = 0.02

        b_out = get_socket(b_tex.outputs, "Color")
        b_height = get_socket(bump_node.inputs, "Height")
        if b_out is not None and b_height is not None:
            nt.links.new(b_out, b_height)

        if normal_out is not None:
            bump_norm_in = get_socket(bump_node.inputs, "Normal")
            if bump_norm_in is not None:
                nt.links.new(normal_out, bump_norm_in)

        bump_out = get_socket(bump_node.outputs, "Normal")
        if bump_out is not None and bsdf_norm is not None:
            nt.links.new(bump_out, bsdf_norm)
    elif normal_out is not None and bsdf_norm is not None:
        nt.links.new(normal_out, bsdf_norm)


def build_box_projected_handpainted_material(
    name: str,
    albedo_path: Path,
    *,
    bump_path: Path | None = None,
    roughness_path: Path | None = None,
    tile_size_m: float = 1.0,
    box_blend: float = 0.25,
    ao_tint_hex: str = "#3A2D28",
    ao_strength: float = 0.35,
    bump_strength: float = 0.18,
    roughness_default: float = 0.72,
) -> Any:
    """Create a triplanar Box-Projected hand-painted material that avoids UV seams."""
    import bpy

    if tile_size_m <= 0.0:
        raise ValueError("`tile_size_m` must be > 0.0")

    existing = bpy.data.materials.get(name)
    if existing is not None:
        bpy.data.materials.remove(existing)

    mat = bpy.data.materials.new(name=name)
    nt = ensure_node_tree(mat)
    bsdf = find_node_by_type(nt, "BSDF_PRINCIPLED") or nt.nodes.new("ShaderNodeBsdfPrincipled")

    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    mapping = nt.nodes.new("ShaderNodeMapping")
    scale = 1.0 / tile_size_m
    scale_in = get_socket(mapping.inputs, "Scale")
    if scale_in is not None:
        scale_in.default_value = (scale, scale, scale)

    obj_out = get_socket(tex_coord.outputs, "Object")
    map_vec_in = get_socket(mapping.inputs, "Vector")
    if obj_out is not None and map_vec_in is not None:
        nt.links.new(obj_out, map_vec_in)

    map_vec_out = get_socket(mapping.outputs, "Vector")

    albedo_tex = nt.nodes.new("ShaderNodeTexImage")
    albedo_tex.image = _load_image_datablock(albedo_path, non_color=False)
    albedo_tex.projection = "BOX"
    albedo_tex.projection_blend = box_blend
    a_vec_in = get_socket(albedo_tex.inputs, "Vector")
    if map_vec_out is not None and a_vec_in is not None:
        nt.links.new(map_vec_out, a_vec_in)

    a_col_out = get_socket(albedo_tex.outputs, "Color")
    if a_col_out is not None:
        _wire_ao_tint(nt, a_col_out, bsdf, ao_tint_hex=ao_tint_hex, ao_strength=ao_strength)

    if map_vec_out is not None:
        _wire_bump_and_roughness(
            nt,
            bsdf,
            map_vec_out,
            projection="BOX",
            box_blend=box_blend,
            bump_path=bump_path,
            roughness_path=roughness_path,
            bump_strength=bump_strength,
            roughness_default=roughness_default,
        )
    return mat


def build_ortho_projected_material(
    name: str,
    albedo_path: Path,
    *,
    bump_path: Path | None = None,
    roughness_path: Path | None = None,
    ao_tint_hex: str = "#3A2D28",
    ao_strength: float = 0.2,
    bump_strength: float = 0.12,
    roughness_default: float = 0.68,
) -> Any:
    """Create a UV-mapped FLAT orthographic decal/facade hand-painted material."""
    import bpy

    existing = bpy.data.materials.get(name)
    if existing is not None:
        bpy.data.materials.remove(existing)

    mat = bpy.data.materials.new(name=name)
    nt = ensure_node_tree(mat)
    bsdf = find_node_by_type(nt, "BSDF_PRINCIPLED") or nt.nodes.new("ShaderNodeBsdfPrincipled")

    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    uv_out = get_socket(tex_coord.outputs, "UV")

    albedo_tex = nt.nodes.new("ShaderNodeTexImage")
    albedo_tex.image = _load_image_datablock(albedo_path, non_color=False)
    albedo_tex.projection = "FLAT"
    albedo_tex.extension = "CLIP"
    a_vec_in = get_socket(albedo_tex.inputs, "Vector")
    if uv_out is not None and a_vec_in is not None:
        nt.links.new(uv_out, a_vec_in)

    a_col_out = get_socket(albedo_tex.outputs, "Color")
    if a_col_out is not None:
        _wire_ao_tint(nt, a_col_out, bsdf, ao_tint_hex=ao_tint_hex, ao_strength=ao_strength)

    if uv_out is not None:
        _wire_bump_and_roughness(
            nt,
            bsdf,
            uv_out,
            projection="FLAT",
            box_blend=0.0,
            bump_path=bump_path,
            roughness_path=roughness_path,
            bump_strength=bump_strength,
            roughness_default=roughness_default,
        )
    return mat


def apply_planar_front_uv(obj: Any) -> None:
    """Headless planar front (-Y) UV projection mapping local (X, Z) bounds into [0, 1]."""
    import bmesh

    if getattr(obj, "type", None) != "MESH":
        return

    mesh = obj.data
    bm = bmesh.new()
    bm.from_mesh(mesh)
    uv_layer = bm.loops.layers.uv.verify()

    xs = [v.co.x for v in bm.verts]
    zs = [v.co.z for v in bm.verts]
    min_x, max_x = (min(xs), max(xs)) if xs else (0.0, 1.0)
    min_z, max_z = (min(zs), max(zs)) if zs else (0.0, 1.0)
    span_x = max(1e-5, max_x - min_x)
    span_z = max(1e-5, max_z - min_z)

    for face in bm.faces:
        for loop in face.loops:
            u = (loop.vert.co.x - min_x) / span_x
            v = (loop.vert.co.z - min_z) / span_z
            loop[uv_layer].uv = (u, v)

    bm.to_mesh(mesh)
    bm.free()
    mesh.update()


def apply_stylized_foliage_filter(
    material: Any,
    *,
    tint_hex: str = "#5A7A4C",
    tint_factor: float = 0.25,
    roughness_min: float = 0.55,
    saturation: float = 0.92,
) -> Any:
    """Harmonize realistic PolyHaven foliage materials to a stylized hand-painted palette."""
    nt = ensure_node_tree(material)
    bsdf = find_node_by_type(nt, "BSDF_PRINCIPLED")
    if bsdf is None:
        return material

    rough_in = get_socket(bsdf.inputs, "Roughness")
    if rough_in is not None and not rough_in.is_linked:
        rough_in.default_value = max(float(rough_in.default_value), roughness_min)

    base_in = get_socket(bsdf.inputs, "Base Color")
    if base_in is None:
        return material

    hsv = nt.nodes.new("ShaderNodeHueSaturation")
    sat_in = get_socket(hsv.inputs, "Saturation")
    if sat_in is not None:
        sat_in.default_value = saturation

    hsv_col_in = get_socket(hsv.inputs, "Color")
    if base_in.is_linked and hsv_col_in is not None:
        orig_link = base_in.links[0]
        from_sock = orig_link.from_socket
        nt.links.remove(orig_link)
        nt.links.new(from_sock, hsv_col_in)
    elif hsv_col_in is not None:
        hsv_col_in.default_value = tuple(base_in.default_value)

    tint_mix = nt.nodes.new("ShaderNodeMix")
    tint_mix.data_type = "RGBA"
    tint_mix.blend_type = "MIX"
    fac_sock = get_socket(tint_mix.inputs, "Factor_Float", "Factor", "Fac")
    a_sock = get_socket(tint_mix.inputs, "A_Color", "A")
    b_sock = get_socket(tint_mix.inputs, "B_Color", "B")
    if fac_sock is not None:
        fac_sock.default_value = tint_factor
    if b_sock is not None:
        b_sock.default_value = hex_to_rgba(tint_hex)

    hsv_out = get_socket(hsv.outputs, "Color")
    if hsv_out is not None and a_sock is not None:
        nt.links.new(hsv_out, a_sock)

    mix_out = get_socket(tint_mix.outputs, "Result_Color", "Result")
    if mix_out is not None:
        nt.links.new(mix_out, base_in)
    return material


def build_uv_handpainted_material(
    name: str,
    albedo_path: Path,
    *,
    normal_path: Path | None = None,
    bump_path: Path | None = None,
    roughness_path: Path | None = None,
    uv_scale: tuple[float, float] = (1.0, 1.0),
    ao_tint_hex: str = "#3A2D28",
    ao_strength: float = 0.28,
    ao_samples: int = 8,
    normal_strength: float = 0.65,
    bump_strength: float = 0.14,
    roughness_default: float = 0.72,
    metallic: float = 0.0,
) -> Any:
    """Create a repeating UV-mapped PBR/hand-painted material with Normal/Bump/Roughness/AO."""
    import bpy

    if uv_scale[0] <= 0.0 or uv_scale[1] <= 0.0:
        raise ValueError("`uv_scale` components must be > 0.0")

    existing = bpy.data.materials.get(name)
    if existing is not None:
        bpy.data.materials.remove(existing)

    mat = bpy.data.materials.new(name=name)
    nt = ensure_node_tree(mat)
    bsdf = find_node_by_type(nt, "BSDF_PRINCIPLED") or nt.nodes.new("ShaderNodeBsdfPrincipled")

    met_in = get_socket(bsdf.inputs, "Metallic")
    if met_in is not None:
        met_in.default_value = max(0.0, min(1.0, float(metallic)))

    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    mapping = nt.nodes.new("ShaderNodeMapping")
    scale_in = get_socket(mapping.inputs, "Scale")
    if scale_in is not None:
        scale_in.default_value = (float(uv_scale[0]), float(uv_scale[1]), 1.0)

    uv_out = get_socket(tex_coord.outputs, "UV")
    map_vec_in = get_socket(mapping.inputs, "Vector")
    if uv_out is not None and map_vec_in is not None:
        nt.links.new(uv_out, map_vec_in)

    map_vec_out = get_socket(mapping.outputs, "Vector")

    albedo_tex = nt.nodes.new("ShaderNodeTexImage")
    albedo_tex.image = _load_image_datablock(albedo_path, non_color=False)
    albedo_tex.projection = "FLAT"
    albedo_tex.extension = "REPEAT"
    a_vec_in = get_socket(albedo_tex.inputs, "Vector")
    if map_vec_out is not None and a_vec_in is not None:
        nt.links.new(map_vec_out, a_vec_in)

    a_col_out = get_socket(albedo_tex.outputs, "Color")
    if a_col_out is not None:
        _wire_ao_tint(
            nt,
            a_col_out,
            bsdf,
            ao_tint_hex=ao_tint_hex,
            ao_strength=ao_strength,
            ao_samples=ao_samples,
        )

    if map_vec_out is not None:
        _wire_bump_and_roughness(
            nt,
            bsdf,
            map_vec_out,
            projection="FLAT",
            box_blend=0.0,
            normal_path=normal_path,
            normal_strength=normal_strength,
            bump_path=bump_path,
            roughness_path=roughness_path,
            bump_strength=bump_strength,
            roughness_default=roughness_default,
            extension="REPEAT",
        )
    return mat


def build_thin_glass_material(
    name: str,
    *,
    tint_hex: str = "#DCE8E6",
    shadow_tint_hex: str = "#F5FAF9",
    roughness: float = 0.05,
    ior: float = 1.45,
    reflection_blend: float = 0.14,
) -> Any:
    """Create Cycles thin architectural glass with `Is Shadow Ray` sunlight bypass."""
    import bpy

    existing = bpy.data.materials.get(name)
    if existing is not None:
        bpy.data.materials.remove(existing)

    mat = bpy.data.materials.new(name=name)
    nt = ensure_node_tree(mat)
    for node in list(nt.nodes):
        if getattr(node, "type", None) != "OUTPUT_MATERIAL":
            nt.nodes.remove(node)
    out_node = find_node_by_type(nt, "OUTPUT_MATERIAL") or nt.nodes.new("ShaderNodeOutputMaterial")

    transp_glass = nt.nodes.new("ShaderNodeBsdfTransparent")
    tg_col = get_socket(transp_glass.inputs, "Color")
    if tg_col is not None:
        tg_col.default_value = hex_to_rgba(tint_hex)

    glossy = nt.nodes.new("ShaderNodeBsdfGlossy")
    gl_col = get_socket(glossy.inputs, "Color")
    gl_rough = get_socket(glossy.inputs, "Roughness")
    if gl_col is not None:
        gl_col.default_value = (1.0, 1.0, 1.0, 1.0)
    if gl_rough is not None:
        gl_rough.default_value = max(0.0, min(1.0, float(roughness)))

    layer_weight = nt.nodes.new("ShaderNodeLayerWeight")
    lw_blend = get_socket(layer_weight.inputs, "Blend")
    if lw_blend is not None:
        lw_blend.default_value = max(0.01, min(0.99, float(reflection_blend)))

    surface_mix = nt.nodes.new("ShaderNodeMixShader")
    fresnel_out = get_socket(layer_weight.outputs, "Facing", "Fresnel")
    sm_fac = get_socket(surface_mix.inputs, "Fac")
    if fresnel_out is not None and sm_fac is not None:
        nt.links.new(fresnel_out, sm_fac)

    tg_out = get_socket(transp_glass.outputs, "BSDF")
    gl_out = get_socket(glossy.outputs, "BSDF")
    if tg_out is not None:
        nt.links.new(tg_out, surface_mix.inputs[1])
    if gl_out is not None:
        nt.links.new(gl_out, surface_mix.inputs[2])

    # Shadow ray bypass: direct sunlight passes straight through thin window glass
    light_path = nt.nodes.new("ShaderNodeLightPath")
    shadow_transp = nt.nodes.new("ShaderNodeBsdfTransparent")
    st_col = get_socket(shadow_transp.inputs, "Color")
    if st_col is not None:
        st_col.default_value = hex_to_rgba(shadow_tint_hex)

    shadow_mix = nt.nodes.new("ShaderNodeMixShader")
    is_shadow = get_socket(light_path.outputs, "Is Shadow Ray")
    sh_fac = get_socket(shadow_mix.inputs, "Fac")
    if is_shadow is not None and sh_fac is not None:
        nt.links.new(is_shadow, sh_fac)

    sm_out = get_socket(surface_mix.outputs, "Shader")
    st_out = get_socket(shadow_transp.outputs, "BSDF")
    if sm_out is not None:
        nt.links.new(sm_out, shadow_mix.inputs[1])
    if st_out is not None:
        nt.links.new(st_out, shadow_mix.inputs[2])

    final_out = get_socket(shadow_mix.outputs, "Shader")
    surf_in = get_socket(out_node.inputs, "Surface")
    if final_out is not None and surf_in is not None:
        nt.links.new(final_out, surf_in)

    # Store IOR metadata on material custom property for downstream inspection
    mat["thin_glass_ior"] = float(ior)
    return mat


def build_alpha_foliage_material(
    name: str,
    albedo_path: Path,
    *,
    alpha_path: Path | None = None,
    normal_path: Path | None = None,
    bump_path: Path | None = None,
    roughness_path: Path | None = None,
    translucent_factor: float = 0.35,
    translucent_tint_hex: str = "#9CC462",
    roughness_default: float = 0.56,
    normal_strength: float = 0.45,
    bump_strength: float = 0.1,
    ao_tint_hex: str = "#2A3A1E",
    ao_strength: float = 0.15,
    ao_samples: int = 4,
) -> Any:
    """Create an alpha-cutout 3D foliage leaf material with backlit Translucent BSDF mix."""
    import bpy

    existing = bpy.data.materials.get(name)
    if existing is not None:
        bpy.data.materials.remove(existing)

    mat = bpy.data.materials.new(name=name)
    nt = ensure_node_tree(mat)
    bsdf = find_node_by_type(nt, "BSDF_PRINCIPLED") or nt.nodes.new("ShaderNodeBsdfPrincipled")
    out_node = find_node_by_type(nt, "OUTPUT_MATERIAL") or nt.nodes.new("ShaderNodeOutputMaterial")

    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    uv_out = get_socket(tex_coord.outputs, "UV")

    albedo_tex = nt.nodes.new("ShaderNodeTexImage")
    albedo_tex.image = _load_image_datablock(albedo_path, non_color=False)
    albedo_tex.projection = "FLAT"
    albedo_tex.extension = "CLIP"
    a_vec_in = get_socket(albedo_tex.inputs, "Vector")
    if uv_out is not None and a_vec_in is not None:
        nt.links.new(uv_out, a_vec_in)

    a_col_out = get_socket(albedo_tex.outputs, "Color")
    if a_col_out is not None:
        _wire_ao_tint(
            nt,
            a_col_out,
            bsdf,
            ao_tint_hex=ao_tint_hex,
            ao_strength=ao_strength,
            ao_samples=ao_samples,
        )

    if uv_out is not None:
        _wire_bump_and_roughness(
            nt,
            bsdf,
            uv_out,
            projection="FLAT",
            box_blend=0.0,
            normal_path=normal_path,
            normal_strength=normal_strength,
            bump_path=bump_path,
            roughness_path=roughness_path,
            bump_strength=bump_strength,
            roughness_default=roughness_default,
            extension="CLIP",
        )

    # Backlit translucency mix
    translucent = nt.nodes.new("ShaderNodeBsdfTranslucent")
    tr_col_in = get_socket(translucent.inputs, "Color")
    if a_col_out is not None and tr_col_in is not None:
        tint_mix = nt.nodes.new("ShaderNodeMix")
        tint_mix.data_type = "RGBA"
        tint_mix.blend_type = "MULTIPLY"
        t_fac = get_socket(tint_mix.inputs, "Factor_Float", "Factor", "Fac")
        t_a = get_socket(tint_mix.inputs, "A_Color", "A")
        t_b = get_socket(tint_mix.inputs, "B_Color", "B")
        if t_fac is not None:
            t_fac.default_value = 0.45
        if t_a is not None:
            nt.links.new(a_col_out, t_a)
        if t_b is not None:
            t_b.default_value = hex_to_rgba(translucent_tint_hex)
        t_res = get_socket(tint_mix.outputs, "Result_Color", "Result")
        if t_res is not None:
            nt.links.new(t_res, tr_col_in)
    elif tr_col_in is not None:
        tr_col_in.default_value = hex_to_rgba(translucent_tint_hex)

    leaf_mix = nt.nodes.new("ShaderNodeMixShader")
    lm_fac = get_socket(leaf_mix.inputs, "Fac")
    if lm_fac is not None:
        lm_fac.default_value = max(0.0, min(1.0, float(translucent_factor)))
    bsdf_out = get_socket(bsdf.outputs, "BSDF")
    tr_out = get_socket(translucent.outputs, "BSDF")
    if bsdf_out is not None:
        nt.links.new(bsdf_out, leaf_mix.inputs[1])
    if tr_out is not None:
        nt.links.new(tr_out, leaf_mix.inputs[2])

    # Alpha cutout: Transparent BSDF mixed with backlit leaf shader
    cutout_transp = nt.nodes.new("ShaderNodeBsdfTransparent")
    alpha_mix = nt.nodes.new("ShaderNodeMixShader")

    alpha_out: Any | None = None
    if alpha_path is not None and alpha_path.is_file():
        alpha_tex = nt.nodes.new("ShaderNodeTexImage")
        alpha_tex.image = _load_image_datablock(alpha_path, non_color=True)
        alpha_tex.projection = "FLAT"
        alpha_tex.extension = "CLIP"
        al_vec_in = get_socket(alpha_tex.inputs, "Vector")
        if uv_out is not None and al_vec_in is not None:
            nt.links.new(uv_out, al_vec_in)
        alpha_out = get_socket(alpha_tex.outputs, "Color")
    else:
        alpha_out = get_socket(albedo_tex.outputs, "Alpha")

    am_fac = get_socket(alpha_mix.inputs, "Fac")
    if alpha_out is not None and am_fac is not None:
        nt.links.new(alpha_out, am_fac)
    ct_out = get_socket(cutout_transp.outputs, "BSDF")
    lm_out = get_socket(leaf_mix.outputs, "Shader")
    if ct_out is not None:
        nt.links.new(ct_out, alpha_mix.inputs[1])
    if lm_out is not None:
        nt.links.new(lm_out, alpha_mix.inputs[2])

    final_out = get_socket(alpha_mix.outputs, "Shader")
    surf_in = get_socket(out_node.inputs, "Surface")
    if final_out is not None and surf_in is not None:
        nt.links.new(final_out, surf_in)
    return mat


def assign_material(obj: Any, material: Any, *, replace_all: bool = True) -> None:
    """Assign a material cleanly to a mesh object."""
    if getattr(obj, "type", None) != "MESH":
        return
    if replace_all:
        obj.data.materials.clear()
    obj.data.materials.append(material)
