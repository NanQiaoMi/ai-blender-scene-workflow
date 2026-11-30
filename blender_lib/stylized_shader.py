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
) -> None:
    base_in = get_socket(bsdf.inputs, "Base Color")
    if base_in is None:
        return
    if ao_strength <= 0.0:
        nt.links.new(color_output, base_in)
        return

    ao_node = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao_node.samples = 8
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
) -> None:
    rough_in = get_socket(bsdf.inputs, "Roughness")
    if roughness_path is not None and roughness_path.is_file():
        r_tex = nt.nodes.new("ShaderNodeTexImage")
        r_tex.image = _load_image_datablock(roughness_path, non_color=True)
        r_tex.projection = projection
        if projection == "BOX":
            r_tex.projection_blend = box_blend
        r_vec = get_socket(r_tex.inputs, "Vector")
        if r_vec is not None:
            nt.links.new(vec_output, r_vec)
        r_out = get_socket(r_tex.outputs, "Color")
        if r_out is not None and rough_in is not None:
            nt.links.new(r_out, rough_in)
    elif rough_in is not None:
        rough_in.default_value = roughness_default

    if bump_path is not None and bump_path.is_file():
        b_tex = nt.nodes.new("ShaderNodeTexImage")
        b_tex.image = _load_image_datablock(bump_path, non_color=True)
        b_tex.projection = projection
        if projection == "BOX":
            b_tex.projection_blend = box_blend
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

        bump_out = get_socket(bump_node.outputs, "Normal")
        bsdf_norm = get_socket(bsdf.inputs, "Normal")
        if bump_out is not None and bsdf_norm is not None:
            nt.links.new(bump_out, bsdf_norm)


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


def assign_material(obj: Any, material: Any, *, replace_all: bool = True) -> None:
    """Assign a material cleanly to a mesh object."""
    if getattr(obj, "type", None) != "MESH":
        return
    if replace_all:
        obj.data.materials.clear()
    obj.data.materials.append(material)
