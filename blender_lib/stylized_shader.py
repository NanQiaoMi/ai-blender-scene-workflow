"""Physical PBR weathering shaders, Fresnel wavy glass, sheer fabric, decals, and terrain."""

from __future__ import annotations

import contextlib
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from blender_lib._compat import ensure_node_tree, find_node_by_type, get_socket, hex_to_rgba


def compute_height_lerp_weight(
    h_base: float,
    h_overlay: float,
    mask: float,
    *,
    contrast: float = 0.15,
) -> float:
    """Compute height-contrast blend weight where peaks poke through overlays sharply."""
    c = max(1e-4, float(contrast))
    val = ((float(h_overlay) + float(mask)) - (float(h_base) + (1.0 - float(mask)))) / c + 0.5
    return max(0.0, min(1.0, float(val)))


def compute_interior_parallax_uv(
    uv_xy: Sequence[float],
    view_dir_tangent: Sequence[float],
    *,
    room_depth: float = 1.4,
) -> tuple[float, float]:
    """Compute analytical interior-room parallax UV offset for a unit window pane."""
    vz = float(view_dir_tangent[2])
    denom = abs(vz) if abs(vz) > 0.15 else 0.15
    u = float(uv_xy[0]) + (float(view_dir_tangent[0]) / denom) * 0.25 * max(0.05, float(room_depth))
    v = float(uv_xy[1]) + (float(view_dir_tangent[1]) / denom) * 0.25 * max(0.05, float(room_depth))
    return (max(0.0, min(1.0, u)), max(0.0, min(1.0, v)))


def compute_interior_box_uv(
    uv_xy: Sequence[float],
    view_dir_obj: Sequence[float],
    *,
    room_depth: float = 1.4,
    back_wall_inset: float = 0.18,
) -> tuple[float, float]:
    """Intersect ray with a 3D unit room box and project continuously onto a 1-pt room atlas.

    Eliminates black `CLIP` border artifacts at steep grazing angles (`±75°`) by mapping back wall
    hits to the inner atlas window and side/ceiling/floor hits to perspective border trapezoids.
    """
    u = max(1e-4, min(1.0 - 1e-4, float(uv_xy[0])))
    v = max(1e-4, min(1.0 - 1e-4, float(uv_xy[1])))
    vx, vy, vz = float(view_dir_obj[0]), float(view_dir_obj[1]), float(view_dir_obj[2])
    depth = max(0.1, float(room_depth))
    inset = max(0.05, min(0.35, float(back_wall_inset)))
    inner = 1.0 - 2.0 * inset

    # Ensure ray enters the room (+Y in local window-plane coordinates)
    if vy < 0.0:
        vx, vy, vz = -vx, -vy, -vz
    vy = max(vy, 1e-4)

    t_back = depth / vy
    t_x = ((1.0 - u) / vx) if vx > 1e-5 else ((-u / vx) if vx < -1e-5 else 1e9)
    t_z = ((1.0 - v) / vz) if vz > 1e-5 else ((-v / vz) if vz < -1e-5 else 1e9)
    t_hit = min(t_back, t_x, t_z)

    hit_x = max(0.0, min(1.0, u + vx * t_hit))
    hit_z = max(0.0, min(1.0, v + vz * t_hit))
    d_frac = max(0.0, min(1.0, t_hit / t_back))

    # Perspective contraction maps front glass [0, 1] -> back wall [inset, 1 - inset]
    s = inset * d_frac
    scale = 1.0 - 2.0 * s
    atlas_u = s + hit_x * scale if t_hit < t_x else (1.0 - s if vx > 0.0 else s)
    atlas_v = s + hit_z * scale if t_hit < t_z else (1.0 - s if vz > 0.0 else s)
    del inner
    return (max(0.01, min(0.99, float(atlas_u))), max(0.01, min(0.99, float(atlas_v))))


PHYSICAL_MATERIAL_PRESETS: dict[str, dict[str, Any]] = {
    "brick_masonry": {
        "roughness_range": (0.68, 0.92),
        "metallic": 0.0,
        "coat_weight": 0.0,
        "coat_roughness": 0.35,
        "sheen_weight": 0.05,
        "bevel_radius_m": 0.018,
        "top_dust_strength": 0.22,
        "rising_damp_strength": 0.34,
        "rain_streaks_strength": 0.26,
        "macro_grunge_strength": 0.24,
    },
    "painted_wood": {
        "roughness_range": (0.38, 0.72),
        "metallic": 0.0,
        "coat_weight": 0.18,
        "coat_roughness": 0.24,
        "sheen_weight": 0.02,
        "bevel_radius_m": 0.012,
        "top_dust_strength": 0.14,
        "rising_damp_strength": 0.16,
        "rain_streaks_strength": 0.12,
        "macro_grunge_strength": 0.16,
    },
    "bare_wood": {
        "roughness_range": (0.52, 0.84),
        "metallic": 0.0,
        "coat_weight": 0.0,
        "coat_roughness": 0.35,
        "sheen_weight": 0.04,
        "bevel_radius_m": 0.010,
        "top_dust_strength": 0.16,
        "rising_damp_strength": 0.14,
        "rain_streaks_strength": 0.08,
        "macro_grunge_strength": 0.18,
    },
    "aged_plaster": {
        "roughness_range": (0.64, 0.90),
        "metallic": 0.0,
        "coat_weight": 0.0,
        "coat_roughness": 0.40,
        "sheen_weight": 0.08,
        "bevel_radius_m": 0.016,
        "top_dust_strength": 0.18,
        "rising_damp_strength": 0.30,
        "rain_streaks_strength": 0.24,
        "macro_grunge_strength": 0.22,
    },
    "brushed_metal": {
        "roughness_range": (0.24, 0.56),
        # Bare metal is fully metallic (material_standards); 0.82 read as grey plastic.
        "metallic": 1.0,
        "coat_weight": 0.08,
        "coat_roughness": 0.18,
        "sheen_weight": 0.0,
        "bevel_radius_m": 0.008,
        "top_dust_strength": 0.12,
        "rising_damp_strength": 0.10,
        "rain_streaks_strength": 0.14,
        "macro_grunge_strength": 0.14,
    },
    "glazed_ceramic": {
        "roughness_range": (0.12, 0.34),
        "metallic": 0.0,
        "coat_weight": 0.65,
        "coat_roughness": 0.08,
        "sheen_weight": 0.0,
        "bevel_radius_m": 0.006,
        "top_dust_strength": 0.08,
        "rising_damp_strength": 0.12,
        "rain_streaks_strength": 0.06,
        "macro_grunge_strength": 0.08,
    },
    "cotton_fabric": {
        "roughness_range": (0.72, 0.95),
        "metallic": 0.0,
        "coat_weight": 0.0,
        "coat_roughness": 0.50,
        "sheen_weight": 0.48,
        "bevel_radius_m": 0.0,
        "top_dust_strength": 0.08,
        "rising_damp_strength": 0.05,
        "rain_streaks_strength": 0.0,
        "macro_grunge_strength": 0.10,
    },
    "concrete_aged": {
        "roughness_range": (0.66, 0.92),
        "metallic": 0.0,
        "coat_weight": 0.0,
        "coat_roughness": 0.45,
        "sheen_weight": 0.04,
        "bevel_radius_m": 0.018,
        "top_dust_strength": 0.24,
        "rising_damp_strength": 0.32,
        "rain_streaks_strength": 0.22,
        "macro_grunge_strength": 0.26,
    },
    "wet_asphalt": {
        "roughness_range": (0.18, 0.78),
        "metallic": 0.0,
        "coat_weight": 0.35,
        "coat_roughness": 0.10,
        "sheen_weight": 0.0,
        "bevel_radius_m": 0.012,
        "top_dust_strength": 0.10,
        "rising_damp_strength": 0.15,
        "rain_streaks_strength": 0.0,
        "macro_grunge_strength": 0.28,
    },
}


def _get_or_reset_material(name: str, *, with_bsdf: bool = True) -> Any:
    """Reuse an existing material in-place (preserving mesh slot links) and reset its nodes."""
    import bpy

    mat = bpy.data.materials.get(name)
    if mat is None:
        mat = bpy.data.materials.new(name=name)
    nt = ensure_node_tree(mat)
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    if with_bsdf:
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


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


def _wire_triplanar_whiteout_normal(
    nt: Any,
    vec_output: Any,
    normal_path: Path,
    *,
    box_blend: float = 0.25,
    normal_strength: float = 0.75,
) -> Any | None:
    """Blend three orthogonal flat normal samples in object space via Whiteout swizzling.

    Avoids the Cycles tangent-space mismatch caused by feeding `projection='BOX'` directly
    into a tangent-space `ShaderNodeNormalMap`.
    """
    img = _load_image_datablock(normal_path, non_color=True)
    geom = nt.nodes.new("ShaderNodeNewGeometry")

    vt_in = nt.nodes.new("ShaderNodeVectorTransform")
    vt_in.vector_type = "NORMAL"
    vt_in.convert_from = "WORLD"
    vt_in.convert_to = "OBJECT"
    nt.links.new(geom.outputs["Normal"], vt_in.inputs["Vector"])
    n_obj = vt_in.outputs["Vector"]

    sep_n = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(n_obj, sep_n.inputs["Vector"])

    # Compute normalized |N|^p triplanar blend weights
    sharpness = max(1.5, min(8.0, 1.5 / max(0.08, float(box_blend))))
    raw_weights: list[Any] = []
    for comp in ("X", "Y", "Z"):
        abs_m = nt.nodes.new("ShaderNodeMath")
        abs_m.operation = "ABSOLUTE"
        nt.links.new(sep_n.outputs[comp], abs_m.inputs[0])

        pow_m = nt.nodes.new("ShaderNodeMath")
        pow_m.operation = "POWER"
        nt.links.new(abs_m.outputs["Value"], pow_m.inputs[0])
        pow_m.inputs[1].default_value = sharpness
        raw_weights.append(pow_m.outputs["Value"])

    sum_xy = nt.nodes.new("ShaderNodeMath")
    sum_xy.operation = "ADD"
    nt.links.new(raw_weights[0], sum_xy.inputs[0])
    nt.links.new(raw_weights[1], sum_xy.inputs[1])

    sum_all = nt.nodes.new("ShaderNodeMath")
    sum_all.operation = "ADD"
    nt.links.new(sum_xy.outputs["Value"], sum_all.inputs[0])
    nt.links.new(raw_weights[2], sum_all.inputs[1])

    sum_safe = nt.nodes.new("ShaderNodeMath")
    sum_safe.operation = "MAXIMUM"
    nt.links.new(sum_all.outputs["Value"], sum_safe.inputs[0])
    sum_safe.inputs[1].default_value = 1e-5

    norm_weights: list[Any] = []
    for rw in raw_weights:
        div_m = nt.nodes.new("ShaderNodeMath")
        div_m.operation = "DIVIDE"
        nt.links.new(rw, div_m.inputs[0])
        nt.links.new(sum_safe.outputs["Value"], div_m.inputs[1])
        norm_weights.append(div_m.outputs["Value"])

    sep_uv = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(vec_output, sep_uv.inputs["Vector"])

    # Plane coordinate pairs: X uses (Y, Z), Y uses (X, Z), Z uses (X, Y)
    plane_defs = (
        ("Y", "Z", "X"),  # X-plane
        ("X", "Z", "Y"),  # Y-plane
        ("X", "Y", "Z"),  # Z-plane
    )
    weighted_vectors: list[Any] = []
    for idx, (u_comp, v_comp, axis_comp) in enumerate(plane_defs):
        comb_uv = nt.nodes.new("ShaderNodeCombineXYZ")
        nt.links.new(sep_uv.outputs[u_comp], comb_uv.inputs["X"])
        nt.links.new(sep_uv.outputs[v_comp], comb_uv.inputs["Y"])

        t_node = nt.nodes.new("ShaderNodeTexImage")
        t_node.image = img
        t_node.projection = "FLAT"
        nt.links.new(comb_uv.outputs["Vector"], t_node.inputs["Vector"])

        decode = nt.nodes.new("ShaderNodeVectorMath")
        decode.operation = "MULTIPLY_ADD"
        decode.inputs[1].default_value = (2.0, 2.0, 2.0)
        decode.inputs[2].default_value = (-1.0, -1.0, -1.0)
        nt.links.new(t_node.outputs["Color"], decode.inputs[0])

        sep_t = nt.nodes.new("ShaderNodeSeparateXYZ")
        nt.links.new(decode.outputs["Vector"], sep_t.inputs["Vector"])

        tx_scaled = nt.nodes.new("ShaderNodeMath")
        tx_scaled.operation = "MULTIPLY"
        tx_scaled.inputs[1].default_value = float(normal_strength)
        nt.links.new(sep_t.outputs["X"], tx_scaled.inputs[0])

        ty_scaled = nt.nodes.new("ShaderNodeMath")
        ty_scaled.operation = "MULTIPLY"
        ty_scaled.inputs[1].default_value = float(normal_strength)
        nt.links.new(sep_t.outputs["Y"], ty_scaled.inputs[0])

        tz_mul_n = nt.nodes.new("ShaderNodeMath")
        tz_mul_n.operation = "MULTIPLY"
        nt.links.new(sep_t.outputs["Z"], tz_mul_n.inputs[0])
        nt.links.new(sep_n.outputs[axis_comp], tz_mul_n.inputs[1])

        u_add = nt.nodes.new("ShaderNodeMath")
        u_add.operation = "ADD"
        nt.links.new(tx_scaled.outputs["Value"], u_add.inputs[0])
        nt.links.new(sep_n.outputs[u_comp], u_add.inputs[1])

        v_add = nt.nodes.new("ShaderNodeMath")
        v_add.operation = "ADD"
        nt.links.new(ty_scaled.outputs["Value"], v_add.inputs[0])
        nt.links.new(sep_n.outputs[v_comp], v_add.inputs[1])

        blended_plane = nt.nodes.new("ShaderNodeCombineXYZ")
        nt.links.new(u_add.outputs["Value"], blended_plane.inputs[u_comp])
        nt.links.new(v_add.outputs["Value"], blended_plane.inputs[v_comp])
        nt.links.new(tz_mul_n.outputs["Value"], blended_plane.inputs[axis_comp])

        scale_v = nt.nodes.new("ShaderNodeVectorMath")
        scale_v.operation = "SCALE"
        nt.links.new(blended_plane.outputs["Vector"], scale_v.inputs[0])
        nt.links.new(norm_weights[idx], scale_v.inputs["Scale"])
        weighted_vectors.append(scale_v.outputs["Vector"])

    add_01 = nt.nodes.new("ShaderNodeVectorMath")
    add_01.operation = "ADD"
    nt.links.new(weighted_vectors[0], add_01.inputs[0])
    nt.links.new(weighted_vectors[1], add_01.inputs[1])

    add_012 = nt.nodes.new("ShaderNodeVectorMath")
    add_012.operation = "ADD"
    nt.links.new(add_01.outputs["Vector"], add_012.inputs[0])
    nt.links.new(weighted_vectors[2], add_012.inputs[1])

    norm_obj = nt.nodes.new("ShaderNodeVectorMath")
    norm_obj.operation = "NORMALIZE"
    nt.links.new(add_012.outputs["Vector"], norm_obj.inputs[0])

    vt_out = nt.nodes.new("ShaderNodeVectorTransform")
    vt_out.vector_type = "NORMAL"
    vt_out.convert_from = "OBJECT"
    vt_out.convert_to = "WORLD"
    nt.links.new(norm_obj.outputs["Vector"], vt_out.inputs["Vector"])
    return vt_out.outputs["Vector"]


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
        if projection == "BOX":
            normal_out = _wire_triplanar_whiteout_normal(
                nt,
                vec_output,
                normal_path,
                box_blend=box_blend,
                normal_strength=normal_strength,
            )
        else:
            n_tex = nt.nodes.new("ShaderNodeTexImage")
            n_tex.image = _load_image_datablock(normal_path, non_color=True)
            n_tex.projection = projection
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
    normal_path: Path | None = None,
    bump_path: Path | None = None,
    roughness_path: Path | None = None,
    tile_size_m: float = 1.0,
    box_blend: float = 0.25,
    ao_tint_hex: str = "#3A2D28",
    ao_strength: float = 0.35,
    normal_strength: float = 0.75,
    bump_strength: float = 0.18,
    roughness_default: float = 0.72,
) -> Any:
    """Create a triplanar Box-Projected hand-painted material that avoids UV seams."""
    if tile_size_m <= 0.0:
        raise ValueError("`tile_size_m` must be > 0.0")

    mat = _get_or_reset_material(name)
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
            normal_path=normal_path,
            normal_strength=normal_strength,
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
    mat = _get_or_reset_material(name)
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
    if uv_scale[0] <= 0.0 or uv_scale[1] <= 0.0:
        raise ValueError("`uv_scale` components must be > 0.0")

    mat = _get_or_reset_material(name)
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
    roughness: float = 0.03,
    ior: float = 1.45,
    reflection_blend: float = 0.28,
    min_refl: float = 0.0,
    max_refl: float = 0.88,
    waviness_strength: float = 0.012,
) -> Any:
    """Create Cycles Fresnel reflective + wavy thin glass with `Is Shadow Ray` sunlight bypass."""
    del (
        reflection_blend
    )  # Retained in signature for backward compatibility; Fresnel IOR drives curve.
    mat = _get_or_reset_material(name, with_bsdf=False)
    nt = ensure_node_tree(mat)
    out_node = find_node_by_type(nt, "OUTPUT_MATERIAL") or nt.nodes.new("ShaderNodeOutputMaterial")

    transp_glass = nt.nodes.new("ShaderNodeBsdfTransparent")
    tg_col = get_socket(transp_glass.inputs, "Color")
    if tg_col is not None:
        tg_col.default_value = hex_to_rgba(tint_hex)

    glossy = nt.nodes.new("ShaderNodeBsdfGlossy")
    gl_col = get_socket(glossy.inputs, "Color")
    gl_rough = get_socket(glossy.inputs, "Roughness")
    if gl_col is not None:
        gl_col.default_value = (0.94, 0.98, 1.0, 1.0)
    if gl_rough is not None:
        gl_rough.default_value = max(0.0, min(1.0, float(roughness)))

    fresnel = nt.nodes.new("ShaderNodeFresnel")
    ior_in = get_socket(fresnel.inputs, "IOR")
    if ior_in is not None:
        ior_in.default_value = max(1.01, float(ior))

    # Subtle architectural float-glass surface waviness breaks flat CG mirror reflections
    if waviness_strength > 0.0:
        geom = nt.nodes.new("ShaderNodeNewGeometry")
        w_noise = nt.nodes.new("ShaderNodeTexNoise")
        scale_s = get_socket(w_noise.inputs, "Scale")
        det_s = get_socket(w_noise.inputs, "Detail")
        if scale_s is not None:
            scale_s.default_value = 1.8
        if det_s is not None:
            det_s.default_value = 2.0
        pos_out = get_socket(geom.outputs, "Position")
        vec_in = get_socket(w_noise.inputs, "Vector")
        if pos_out is not None and vec_in is not None:
            nt.links.new(pos_out, vec_in)

        bump = nt.nodes.new("ShaderNodeBump")
        b_str = get_socket(bump.inputs, "Strength")
        b_dist = get_socket(bump.inputs, "Distance")
        if b_str is not None:
            b_str.default_value = float(waviness_strength)
        if b_dist is not None:
            b_dist.default_value = 0.02
        fac_out = get_socket(w_noise.outputs, "Fac")
        h_in = get_socket(bump.inputs, "Height")
        if fac_out is not None and h_in is not None:
            nt.links.new(fac_out, h_in)
        b_norm = get_socket(bump.outputs, "Normal")
        gl_norm = get_socket(glossy.inputs, "Normal")
        fr_norm = get_socket(fresnel.inputs, "Normal")
        if b_norm is not None and gl_norm is not None:
            nt.links.new(b_norm, gl_norm)
        if b_norm is not None and fr_norm is not None:
            nt.links.new(b_norm, fr_norm)

    fres_out = get_socket(fresnel.outputs, "Fac")
    refl_socket = fres_out
    if min_refl > 0.0 and refl_socket is not None:
        clamp_lo = nt.nodes.new("ShaderNodeMath")
        clamp_lo.operation = "MAXIMUM"
        nt.links.new(refl_socket, clamp_lo.inputs[0])
        clamp_lo.inputs[1].default_value = max(0.0, min(1.0, float(min_refl)))
        refl_socket = clamp_lo.outputs["Value"]
    if max_refl < 1.0 and refl_socket is not None:
        clamp_hi = nt.nodes.new("ShaderNodeMath")
        clamp_hi.operation = "MINIMUM"
        nt.links.new(refl_socket, clamp_hi.inputs[0])
        clamp_hi.inputs[1].default_value = max(0.0, min(1.0, float(max_refl)))
        refl_socket = clamp_hi.outputs["Value"]

    surface_mix = nt.nodes.new("ShaderNodeMixShader")
    sm_fac = get_socket(surface_mix.inputs, "Fac")
    if refl_socket is not None and sm_fac is not None:
        nt.links.new(refl_socket, sm_fac)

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
    mat = _get_or_reset_material(name)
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

    # Backlit translucency mix (forward BSDF bump/normal into Translucent BSDF too)
    translucent = nt.nodes.new("ShaderNodeBsdfTranslucent")
    bsdf_norm_in = get_socket(bsdf.inputs, "Normal")
    tr_norm_in = get_socket(translucent.inputs, "Normal")
    if bsdf_norm_in is not None and bsdf_norm_in.is_linked and tr_norm_in is not None:
        nt.links.new(bsdf_norm_in.links[0].from_socket, tr_norm_in)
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


def _mix_rgba(
    nt: Any,
    blend_type: str,
    fac: float | Any,
    a_val: Any,
    b_val: Any,
) -> Any | None:
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.blend_type = blend_type
    f_sock = get_socket(mix.inputs, "Factor_Float", "Factor", "Fac")
    a_sock = get_socket(mix.inputs, "A_Color", "A")
    b_sock = get_socket(mix.inputs, "B_Color", "B")
    if f_sock is not None:
        if isinstance(fac, int | float):
            f_sock.default_value = max(0.0, min(1.0, float(fac)))
        else:
            nt.links.new(fac, f_sock)
    if a_sock is not None:
        if isinstance(a_val, tuple):
            a_sock.default_value = a_val
        else:
            nt.links.new(a_val, a_sock)
    if b_sock is not None:
        if isinstance(b_val, tuple):
            b_sock.default_value = b_val
        else:
            nt.links.new(b_val, b_sock)
    return get_socket(mix.outputs, "Result_Color", "Result")


def _mix_float(
    nt: Any,
    fac: float | Any,
    a_val: float | Any,
    b_val: float | Any,
) -> Any | None:
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "FLOAT"
    f_sock = get_socket(mix.inputs, "Factor_Float", "Factor", "Fac")
    a_sock = get_socket(mix.inputs, "A_Float", "A")
    b_sock = get_socket(mix.inputs, "B_Float", "B")
    if f_sock is not None:
        if isinstance(fac, int | float):
            f_sock.default_value = max(0.0, min(1.0, float(fac)))
        else:
            nt.links.new(fac, f_sock)
    if a_sock is not None:
        if isinstance(a_val, int | float):
            a_sock.default_value = float(a_val)
        else:
            nt.links.new(a_val, a_sock)
    if b_sock is not None:
        if isinstance(b_val, int | float):
            b_sock.default_value = float(b_val)
        else:
            nt.links.new(b_val, b_sock)
    return get_socket(mix.outputs, "Result_Float", "Result")


def add_directional_weathering_stack(
    mat: Any,
    *,
    bevel_radius_m: float = 0.014,
    top_dust_strength: float = 0.18,
    rising_damp_strength: float = 0.22,
    rising_damp_height_m: float = 0.55,
    rain_streaks_strength: float = 0.15,
    edge_wear_strength: float = 0.12,
    macro_grunge_strength: float = 0.18,
    ground_z_m: float = 0.0,
    sync_roughness: bool = True,
    use_bevel_curvature: bool = True,
    use_raycast_occlusion: bool = True,
    eave_ray_length_m: float = 4.0,
    contact_moss_strength: float = 0.0,
    contact_ray_length_m: float = 0.18,
    allow_duplicate: bool = False,
) -> Any:
    """Layer micro-bevel, world grunge, Raycast occlusion rain/dust, contact moss & wear."""
    nt = ensure_node_tree(mat)
    if not allow_duplicate and (
        bool(mat.get("__weathering_stack_applied"))
        or any(getattr(n, "label", "") == "__WeatheringStackAnchor" for n in nt.nodes)
    ):
        return mat

    bsdf = find_node_by_type(nt, "BSDF_PRINCIPLED")
    if bsdf is None:
        return mat

    mat["__weathering_stack_applied"] = True

    # 1. Cycles raytraced micro-bevel edge rounding
    if bevel_radius_m > 0.0:
        bevel_node = nt.nodes.new("ShaderNodeBevel")
        bevel_node.samples = 4
        rad_in = get_socket(bevel_node.inputs, "Radius")
        if rad_in is not None:
            rad_in.default_value = float(bevel_radius_m)
        norm_in = get_socket(bsdf.inputs, "Normal")
        if norm_in is not None:
            if norm_in.is_linked:
                prev_norm = norm_in.links[0].from_socket
                bev_norm_in = get_socket(bevel_node.inputs, "Normal")
                if bev_norm_in is not None:
                    nt.links.new(prev_norm, bev_norm_in)
            bev_out = get_socket(bevel_node.outputs, "Normal")
            if bev_out is not None:
                nt.links.new(bev_out, norm_in)

    base_in = get_socket(bsdf.inputs, "Base Color")
    if base_in is None:
        return mat

    # Anchor Base Color to a socket so sequential weathering filters chain cleanly
    if base_in.is_linked:
        cur_col = base_in.links[0].from_socket
    else:
        rgb_node = nt.nodes.new("ShaderNodeRGB")
        col_out = get_socket(rgb_node.outputs, "Color")
        if col_out is not None:
            col_out.default_value = tuple(base_in.default_value)
            cur_col = col_out
        else:
            return mat

    geom = nt.nodes.new("ShaderNodeNewGeometry")
    geom.label = "__WeatheringStackAnchor"
    world_pos = geom.outputs["Position"]

    # 1b. Blender 5.1 Raycast sky-exposure occlusion (sheltered eaves/interiors stay rain-free)
    sky_exposed_out: Any | None = None
    ray_origin_out: Any | None = None
    if use_raycast_occlusion or contact_moss_strength > 0.0:
        nrm_eps = nt.nodes.new("ShaderNodeVectorMath")
        nrm_eps.operation = "SCALE"
        nrm_eps.inputs["Scale"].default_value = 0.005
        nt.links.new(geom.outputs["Normal"], nrm_eps.inputs[0])

        r_orig = nt.nodes.new("ShaderNodeVectorMath")
        r_orig.operation = "ADD"
        nt.links.new(world_pos, r_orig.inputs[0])
        nt.links.new(nrm_eps.outputs["Vector"], r_orig.inputs[1])
        ray_origin_out = r_orig.outputs["Vector"]

    # The Raycast node is 5.1+. On older Blender (the Mac previews) rain streaks lose the eave
    # shelter and contact moss is left out; everything else in the stack is the same.
    import bpy

    has_raycast = hasattr(bpy.types, "ShaderNodeRaycast")
    if use_raycast_occlusion and has_raycast:
        sky_rc = nt.nodes.new("ShaderNodeRaycast")
        sky_rc.only_local = False
        nt.links.new(ray_origin_out, sky_rc.inputs["Position"])
        sky_rc.inputs["Direction"].default_value = (0.0, 0.0, 1.0)
        sky_rc.inputs["Length"].default_value = max(0.1, float(eave_ray_length_m))

        sky_exp = nt.nodes.new("ShaderNodeMath")
        sky_exp.operation = "SUBTRACT"
        sky_exp.use_clamp = True
        sky_exp.inputs[0].default_value = 1.0
        nt.links.new(sky_rc.outputs["Is Hit"], sky_exp.inputs[1])
        sky_exposed_out = sky_exp.outputs["Value"]

    # 2. Macro world-space organic grunge (capped <= 1.0 to preserve PBR energy conservation)
    if macro_grunge_strength > 0.0:
        g_noise = nt.nodes.new("ShaderNodeTexNoise")
        g_noise.inputs["Scale"].default_value = 0.35
        g_noise.inputs["Detail"].default_value = 6.0
        g_noise.inputs["Roughness"].default_value = 0.65
        nt.links.new(world_pos, g_noise.inputs["Vector"])

        g_map = nt.nodes.new("ShaderNodeMapRange")
        g_map.clamp = True
        g_map.inputs["From Min"].default_value = 0.28
        g_map.inputs["From Max"].default_value = 0.74
        g_map.inputs["To Min"].default_value = max(0.35, 1.0 - macro_grunge_strength)
        g_map.inputs["To Max"].default_value = 1.0
        nt.links.new(g_noise.outputs["Fac"], g_map.inputs["Value"])
        mixed = _mix_rgba(nt, "MULTIPLY", 1.0, cur_col, g_map.outputs["Result"])
        if mixed is not None:
            cur_col = mixed

    # 3. Rising damp / bottom ground grime in world Z relative to ground_z_m
    damp_fac_out: Any | None = None
    if rising_damp_strength > 0.0 and rising_damp_height_m > 0.0:
        sep_pos = nt.nodes.new("ShaderNodeSeparateXYZ")
        nt.links.new(world_pos, sep_pos.inputs["Vector"])
        z_rel = nt.nodes.new("ShaderNodeMath")
        z_rel.operation = "SUBTRACT"
        nt.links.new(sep_pos.outputs["Z"], z_rel.inputs[0])
        z_rel.inputs[1].default_value = float(ground_z_m)

        damp_noise = nt.nodes.new("ShaderNodeTexNoise")
        damp_noise.inputs["Scale"].default_value = 3.2
        damp_noise.inputs["Detail"].default_value = 4.0
        nt.links.new(world_pos, damp_noise.inputs["Vector"])

        z_warp = nt.nodes.new("ShaderNodeMath")
        z_warp.operation = "MULTIPLY_ADD"
        z_warp.inputs[1].default_value = 0.25
        nt.links.new(damp_noise.outputs["Fac"], z_warp.inputs[0])
        nt.links.new(z_rel.outputs["Value"], z_warp.inputs[2])

        damp_map = nt.nodes.new("ShaderNodeMapRange")
        damp_map.clamp = True
        damp_map.inputs["From Min"].default_value = 0.0
        damp_map.inputs["From Max"].default_value = float(rising_damp_height_m)
        damp_map.inputs["To Min"].default_value = float(rising_damp_strength)
        damp_map.inputs["To Max"].default_value = 0.0
        nt.links.new(z_warp.outputs["Value"], damp_map.inputs["Value"])
        damp_fac_out = damp_map.outputs["Result"]

        mixed = _mix_rgba(
            nt,
            "MIX",
            damp_fac_out,
            cur_col,
            hex_to_rgba("#2B261E"),
        )
        if mixed is not None:
            cur_col = mixed

    # 4. Vertical rain streaks (world-Z stretched noise trickling down facades)
    if rain_streaks_strength > 0.0:
        r_map_coord = nt.nodes.new("ShaderNodeMapping")
        r_map_coord.inputs["Scale"].default_value = (4.5, 4.5, 0.35)
        nt.links.new(world_pos, r_map_coord.inputs["Vector"])
        r_noise = nt.nodes.new("ShaderNodeTexNoise")
        r_noise.inputs["Scale"].default_value = 2.2
        r_noise.inputs["Detail"].default_value = 5.0
        nt.links.new(r_map_coord.outputs["Vector"], r_noise.inputs["Vector"])

        r_range = nt.nodes.new("ShaderNodeMapRange")
        r_range.clamp = True
        r_range.inputs["From Min"].default_value = 0.56
        r_range.inputs["From Max"].default_value = 0.82
        r_range.inputs["To Min"].default_value = 0.0
        r_range.inputs["To Max"].default_value = float(rain_streaks_strength)
        nt.links.new(r_noise.outputs["Fac"], r_range.inputs["Value"])
        rain_fac_out = r_range.outputs["Result"]
        if sky_exposed_out is not None:
            rain_occ = nt.nodes.new("ShaderNodeMath")
            rain_occ.operation = "MULTIPLY"
            rain_occ.use_clamp = True
            nt.links.new(rain_fac_out, rain_occ.inputs[0])
            nt.links.new(sky_exposed_out, rain_occ.inputs[1])
            rain_fac_out = rain_occ.outputs["Value"]
        mixed = _mix_rgba(
            nt,
            "MIX",
            rain_fac_out,
            cur_col,
            hex_to_rgba("#38342E"),
        )
        if mixed is not None:
            cur_col = mixed

    # 5. Top-facing gravity dust (Normal.Z > 0.62, gated by sky exposure when active)
    dust_fac_out: Any | None = None
    if top_dust_strength > 0.0:
        sep_nrm = nt.nodes.new("ShaderNodeSeparateXYZ")
        nt.links.new(geom.outputs["Normal"], sep_nrm.inputs["Vector"])
        dust_range = nt.nodes.new("ShaderNodeMapRange")
        dust_range.clamp = True
        dust_range.inputs["From Min"].default_value = 0.62
        dust_range.inputs["From Max"].default_value = 0.92
        dust_range.inputs["To Min"].default_value = 0.0
        dust_range.inputs["To Max"].default_value = float(top_dust_strength)
        nt.links.new(sep_nrm.outputs["Z"], dust_range.inputs["Value"])
        dust_fac_out = dust_range.outputs["Result"]
        if sky_exposed_out is not None:
            dust_occ = nt.nodes.new("ShaderNodeMath")
            dust_occ.operation = "MULTIPLY"
            dust_occ.use_clamp = True
            nt.links.new(dust_fac_out, dust_occ.inputs[0])
            nt.links.new(sky_exposed_out, dust_occ.inputs[1])
            dust_fac_out = dust_occ.outputs["Value"]
        mixed = _mix_rgba(
            nt,
            "MIX",
            dust_fac_out,
            cur_col,
            hex_to_rgba("#B5AEA0"),
        )
        if mixed is not None:
            cur_col = mixed

    # 5b. Proximity contact moss via downward world-space Raycast against neighboring surfaces
    contact_fac_out: Any | None = None
    if contact_moss_strength > 0.0 and ray_origin_out is not None and has_raycast:
        c_rc = nt.nodes.new("ShaderNodeRaycast")
        c_rc.only_local = False
        nt.links.new(ray_origin_out, c_rc.inputs["Position"])
        c_rc.inputs["Direction"].default_value = (0.0, 0.0, -1.0)
        c_len = max(0.04, float(contact_ray_length_m))
        c_rc.inputs["Length"].default_value = c_len

        dist_map = nt.nodes.new("ShaderNodeMapRange")
        dist_map.clamp = True
        dist_map.inputs["From Min"].default_value = 0.0
        dist_map.inputs["From Max"].default_value = c_len
        dist_map.inputs["To Min"].default_value = float(contact_moss_strength)
        dist_map.inputs["To Max"].default_value = 0.0
        nt.links.new(c_rc.outputs["Hit Distance"], dist_map.inputs["Value"])

        c_mul = nt.nodes.new("ShaderNodeMath")
        c_mul.operation = "MULTIPLY"
        c_mul.use_clamp = True
        nt.links.new(c_rc.outputs["Is Hit"], c_mul.inputs[0])
        nt.links.new(dist_map.outputs["Result"], c_mul.inputs[1])
        contact_fac_out = c_mul.outputs["Value"]

        mixed = _mix_rgba(nt, "MIX", contact_fac_out, cur_col, hex_to_rgba("#2D3B21"))
        if mixed is not None:
            cur_col = mixed

    # 6. Convex edge wear highlight (clean un-bumped Bevel curvature preferred over Pointiness)
    if edge_wear_strength > 0.0:
        if use_bevel_curvature:
            curv_bevel = nt.nodes.new("ShaderNodeBevel")
            curv_bevel.samples = 4
            cb_rad = get_socket(curv_bevel.inputs, "Radius")
            if cb_rad is not None:
                cb_rad.default_value = max(0.012, float(bevel_radius_m) * 1.4)
            # Leave `curv_bevel.inputs["Normal"]` unlinked so surface bump does not pollute edges.
            dot_n = nt.nodes.new("ShaderNodeVectorMath")
            dot_n.operation = "DOT_PRODUCT"
            nt.links.new(geom.outputs["Normal"], dot_n.inputs[0])
            nt.links.new(curv_bevel.outputs["Normal"], dot_n.inputs[1])

            curv_amt = nt.nodes.new("ShaderNodeMath")
            curv_amt.operation = "SUBTRACT"
            curv_amt.inputs[0].default_value = 1.0
            nt.links.new(dot_n.outputs["Value"], curv_amt.inputs[1])

            edge_map = nt.nodes.new("ShaderNodeMapRange")
            edge_map.clamp = True
            edge_map.inputs["From Min"].default_value = 0.015
            edge_map.inputs["From Max"].default_value = 0.16
            edge_map.inputs["To Min"].default_value = 0.0
            edge_map.inputs["To Max"].default_value = float(edge_wear_strength)
            nt.links.new(curv_amt.outputs["Value"], edge_map.inputs["Value"])
        else:
            edge_map = nt.nodes.new("ShaderNodeMapRange")
            edge_map.clamp = True
            edge_map.inputs["From Min"].default_value = 0.52
            edge_map.inputs["From Max"].default_value = 0.64
            edge_map.inputs["To Min"].default_value = 0.0
            edge_map.inputs["To Max"].default_value = float(edge_wear_strength)
            nt.links.new(geom.outputs["Pointiness"], edge_map.inputs["Value"])
        mixed = _mix_rgba(
            nt,
            "SCREEN",
            edge_map.outputs["Result"],
            cur_col,
            hex_to_rgba("#D6CDBF"),
        )
        if mixed is not None:
            cur_col = mixed

    # 7. Sync Roughness with dust (0.92), damp (0.26) & contact moss (0.38)
    rough_in = get_socket(bsdf.inputs, "Roughness")
    if (
        sync_roughness
        and rough_in is not None
        and (dust_fac_out or damp_fac_out or contact_fac_out)
    ):
        cur_rough: float | Any = (
            rough_in.links[0].from_socket if rough_in.is_linked else float(rough_in.default_value)
        )
        if dust_fac_out is not None:
            r_dust = _mix_float(nt, dust_fac_out, cur_rough, 0.92)
            if r_dust is not None:
                cur_rough = r_dust
        if damp_fac_out is not None:
            r_damp = _mix_float(nt, damp_fac_out, cur_rough, 0.26)
            if r_damp is not None:
                cur_rough = r_damp
        if contact_fac_out is not None:
            r_moss = _mix_float(nt, contact_fac_out, cur_rough, 0.38)
            if r_moss is not None:
                cur_rough = r_moss
        if not isinstance(cur_rough, float):
            nt.links.new(cur_rough, rough_in)

    nt.links.new(cur_col, base_in)
    return mat


def build_physical_pbr_material(
    name: str,
    albedo_path: Path,
    *,
    preset: str = "custom",
    normal_path: Path | None = None,
    bump_path: Path | None = None,
    roughness_path: Path | None = None,
    real_world_tile_m: float = 1.0,
    projection: str = "UV",
    box_blend: float = 0.25,
    roughness_range: tuple[float, float] | None = None,
    metallic: float | None = None,
    coat_weight: float | None = None,
    coat_roughness: float | None = None,
    sheen_weight: float | None = None,
    subsurface_weight: float = 0.0,
    subsurface_scale_m: float = 0.02,
    bevel_radius_m: float | None = None,
    weathering: dict[str, float] | None = None,
    apply_weathering: bool = True,
    ao_tint_hex: str = "#352A24",
    ao_strength: float = 0.30,
    bump_strength: float = 0.16,
    normal_strength: float = 0.78,
) -> Any:
    """Create a physically calibrated OpenPBR material with directional weathering."""
    if real_world_tile_m <= 0.0:
        raise ValueError("`real_world_tile_m` must be > 0.0")

    cfg = dict(PHYSICAL_MATERIAL_PRESETS.get(preset, {}))
    eff_rough_range = roughness_range or cfg.get("roughness_range", (0.45, 0.85))
    eff_metallic = float(cfg.get("metallic", 0.0) if metallic is None else metallic)
    eff_coat = float(cfg.get("coat_weight", 0.0) if coat_weight is None else coat_weight)
    eff_coat_r = float(
        cfg.get("coat_roughness", 0.18) if coat_roughness is None else coat_roughness
    )
    eff_sheen = float(cfg.get("sheen_weight", 0.0) if sheen_weight is None else sheen_weight)
    eff_bevel = float(
        cfg.get("bevel_radius_m", 0.014) if bevel_radius_m is None else bevel_radius_m
    )

    proj_upper = projection.strip().upper()
    uv_scale = 1.0 / float(real_world_tile_m)
    if proj_upper == "BOX":
        mat = build_box_projected_handpainted_material(
            name,
            albedo_path,
            bump_path=bump_path,
            roughness_path=roughness_path,
            tile_size_m=real_world_tile_m,
            box_blend=box_blend,
            ao_tint_hex=ao_tint_hex,
            ao_strength=ao_strength,
            bump_strength=bump_strength,
            roughness_default=0.5 * (eff_rough_range[0] + eff_rough_range[1]),
        )
    else:
        mat = build_uv_handpainted_material(
            name,
            albedo_path,
            normal_path=normal_path,
            bump_path=bump_path,
            roughness_path=roughness_path,
            uv_scale=(uv_scale, uv_scale),
            ao_tint_hex=ao_tint_hex,
            ao_strength=ao_strength,
            normal_strength=normal_strength,
            bump_strength=bump_strength,
            roughness_default=0.5 * (eff_rough_range[0] + eff_rough_range[1]),
            metallic=eff_metallic,
        )

    nt = ensure_node_tree(mat)
    bsdf = find_node_by_type(nt, "BSDF_PRINCIPLED")
    if bsdf is not None:
        for sock_name, val in (
            ("Metallic", eff_metallic),
            ("Coat Weight", eff_coat),
            ("Coat Roughness", eff_coat_r),
            ("Sheen Weight", eff_sheen),
            ("Subsurface Weight", float(subsurface_weight)),
            ("Subsurface Scale", float(subsurface_scale_m)),
        ):
            s = get_socket(bsdf.inputs, sock_name)
            if s is not None:
                with contextlib.suppress(TypeError):
                    s.default_value = float(val)

        # Remap derived roughness texture strictly inside physical material bounds
        rough_in = get_socket(bsdf.inputs, "Roughness")
        if rough_in is not None and rough_in.is_linked:
            src_sock = rough_in.links[0].from_socket
            r_map = nt.nodes.new("ShaderNodeMapRange")
            r_map.clamp = True
            r_map.inputs["From Min"].default_value = 0.0
            r_map.inputs["From Max"].default_value = 1.0
            r_map.inputs["To Min"].default_value = float(eff_rough_range[0])
            r_map.inputs["To Max"].default_value = float(eff_rough_range[1])
            nt.links.new(src_sock, r_map.inputs["Value"])
            nt.links.new(r_map.outputs["Result"], rough_in)

    w_cfg = weathering or {}
    if apply_weathering:
        add_directional_weathering_stack(
            mat,
            bevel_radius_m=eff_bevel,
            top_dust_strength=float(
                w_cfg.get("top_dust_strength", cfg.get("top_dust_strength", 0.16))
            ),
            rising_damp_strength=float(
                w_cfg.get("rising_damp_strength", cfg.get("rising_damp_strength", 0.20))
            ),
            rising_damp_height_m=float(w_cfg.get("rising_damp_height_m", 0.55)),
            rain_streaks_strength=float(
                w_cfg.get("rain_streaks_strength", cfg.get("rain_streaks_strength", 0.14))
            ),
            edge_wear_strength=float(w_cfg.get("edge_wear_strength", 0.10)),
            macro_grunge_strength=float(
                w_cfg.get("macro_grunge_strength", cfg.get("macro_grunge_strength", 0.16))
            ),
            ground_z_m=float(w_cfg.get("ground_z_m", 0.0)),
            use_raycast_occlusion=bool(w_cfg.get("use_raycast_occlusion", True)),
            contact_moss_strength=float(w_cfg.get("contact_moss_strength", 0.0)),
        )
    return mat


def build_sheer_fabric_material(
    name: str,
    albedo_path: Path,
    *,
    normal_path: Path | None = None,
    bump_path: Path | None = None,
    roughness_path: Path | None = None,
    uv_scale: tuple[float, float] = (2.4, 2.4),
    translucent_factor: float = 0.52,
    transparent_factor: float = 0.18,
    sheen_weight: float = 0.45,
    tint_hex: str = "#FFF2D6",
) -> Any:
    """Build OpenPBR cotton/linen sheer fabric with backlit Translucent + Transparent layers."""
    mat = build_uv_handpainted_material(
        name,
        albedo_path,
        normal_path=normal_path,
        bump_path=bump_path,
        roughness_path=roughness_path,
        uv_scale=uv_scale,
        ao_strength=0.14,
        bump_strength=0.14,
        normal_strength=0.65,
        roughness_default=0.84,
    )
    nt = ensure_node_tree(mat)
    out = find_node_by_type(nt, "OUTPUT_MATERIAL")
    bsdf = find_node_by_type(nt, "BSDF_PRINCIPLED")
    if out is None or bsdf is None:
        return mat

    sheen_s = get_socket(bsdf.inputs, "Sheen Weight")
    if sheen_s is not None:
        sheen_s.default_value = float(sheen_weight)

    transl = nt.nodes.new("ShaderNodeBsdfTranslucent")
    bsdf_norm_in = get_socket(bsdf.inputs, "Normal")
    tr_norm = get_socket(transl.inputs, "Normal")
    if bsdf_norm_in is not None and bsdf_norm_in.is_linked and tr_norm is not None:
        nt.links.new(bsdf_norm_in.links[0].from_socket, tr_norm)
    tr_col = get_socket(transl.inputs, "Color")
    base_in = get_socket(bsdf.inputs, "Base Color")
    if tr_col is not None:
        if base_in is not None and base_in.is_linked:
            nt.links.new(base_in.links[0].from_socket, tr_col)
        else:
            tr_col.default_value = hex_to_rgba(tint_hex)

    mix_tr = nt.nodes.new("ShaderNodeMixShader")
    mix_tr.inputs[0].default_value = max(0.0, min(1.0, float(translucent_factor)))
    nt.links.new(bsdf.outputs[0], mix_tr.inputs[1])
    nt.links.new(transl.outputs[0], mix_tr.inputs[2])

    if transparent_factor > 0.0:
        transp = nt.nodes.new("ShaderNodeBsdfTransparent")
        t_col = get_socket(transp.inputs, "Color")
        if t_col is not None:
            t_col.default_value = hex_to_rgba(tint_hex)
        mix_sheer = nt.nodes.new("ShaderNodeMixShader")
        mix_sheer.inputs[0].default_value = max(0.0, min(1.0, float(transparent_factor)))
        nt.links.new(mix_tr.outputs[0], mix_sheer.inputs[1])
        nt.links.new(transp.outputs[0], mix_sheer.inputs[2])
        nt.links.new(mix_sheer.outputs[0], out.inputs["Surface"])
    else:
        nt.links.new(mix_tr.outputs[0], out.inputs["Surface"])
    return mat


def build_decal_material(
    name: str,
    image_path: Path,
    *,
    axis: str = "XZ",
    flip_x: bool = False,
    roughness: float = 0.68,
    coat_weight: float = 0.0,
    emission_strength: float = 0.0,
    use_uv: bool = False,
    use_alpha: bool = True,
) -> Any:
    """Build an upright, distortion-free decal shader with optional RGBA Alpha transparency."""
    mat = _get_or_reset_material(name)
    nt = ensure_node_tree(mat)
    out = find_node_by_type(nt, "OUTPUT_MATERIAL") or nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = find_node_by_type(nt, "BSDF_PRINCIPLED") or nt.nodes.new("ShaderNodeBsdfPrincipled")

    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    mapping = nt.nodes.new("ShaderNodeMapping")
    if flip_x:
        mapping.inputs["Scale"].default_value = (-1.0, 1.0, 1.0)
        mapping.inputs["Location"].default_value = (1.0, 0.0, 0.0)

    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = _load_image_datablock(image_path, non_color=False)
    tex.extension = "EXTEND"

    if use_uv:
        nt.links.new(tex_coord.outputs["UV"], mapping.inputs["Vector"])
    else:
        sep = nt.nodes.new("ShaderNodeSeparateXYZ")
        comb = nt.nodes.new("ShaderNodeCombineXYZ")
        nt.links.new(tex_coord.outputs["Generated"], sep.inputs["Vector"])
        if axis.upper() == "YZ":
            nt.links.new(sep.outputs["Y"], comb.inputs["X"])
            nt.links.new(sep.outputs["Z"], comb.inputs["Y"])
        else:
            nt.links.new(sep.outputs["X"], comb.inputs["X"])
            nt.links.new(sep.outputs["Z"], comb.inputs["Y"])
        nt.links.new(comb.outputs["Vector"], mapping.inputs["Vector"])

    nt.links.new(mapping.outputs["Vector"], tex.inputs["Vector"])

    base_in = get_socket(bsdf.inputs, "Base Color")
    alpha_in = get_socket(bsdf.inputs, "Alpha")
    rough_in = get_socket(bsdf.inputs, "Roughness")
    coat_in = get_socket(bsdf.inputs, "Coat Weight")
    if base_in is not None:
        nt.links.new(tex.outputs["Color"], base_in)
    if use_alpha and alpha_in is not None:
        tex_alpha_out = get_socket(tex.outputs, "Alpha")
        if tex_alpha_out is not None:
            nt.links.new(tex_alpha_out, alpha_in)
    if rough_in is not None:
        rough_in.default_value = float(roughness)
    if coat_in is not None:
        with contextlib.suppress(TypeError):
            coat_in.default_value = float(coat_weight)
    if emission_strength > 0.0:
        em_col = get_socket(bsdf.inputs, "Emission Color")
        em_str = get_socket(bsdf.inputs, "Emission Strength")
        if em_col is not None:
            nt.links.new(tex.outputs["Color"], em_col)
        if em_str is not None:
            em_str.default_value = float(emission_strength)
    nt.links.new(bsdf.outputs[0], get_socket(out.inputs, "Surface"))
    return mat


def build_terrain_slope_material(
    name: str = "Terrain_Slope_Mat",
    *,
    low_color_hex: str = "#1E3314",
    mid_color_hex: str = "#16291A",
    peak_color_hex: str = "#2E424A",
    cliff_rock_hex: str = "#4A4640",
    max_elevation_m: float = 95.0,
) -> Any:
    """Build elevation- and slope-blended wooded foothill, misty peak & cliff rock shader."""
    mat = _get_or_reset_material(name)
    nt = ensure_node_tree(mat)
    bsdf = find_node_by_type(nt, "BSDF_PRINCIPLED")
    if bsdf is None:
        return mat

    geom = nt.nodes.new("ShaderNodeNewGeometry")
    sep_pos = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(geom.outputs["Position"], sep_pos.inputs["Vector"])
    sep_nrm = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(geom.outputs["Normal"], sep_nrm.inputs["Vector"])

    noise_macro = nt.nodes.new("ShaderNodeTexNoise")
    noise_macro.inputs["Scale"].default_value = 0.025
    noise_macro.inputs["Detail"].default_value = 8.0
    nt.links.new(geom.outputs["Position"], noise_macro.inputs["Vector"])

    noise_canopy = nt.nodes.new("ShaderNodeTexNoise")
    noise_canopy.inputs["Scale"].default_value = 0.22
    noise_canopy.inputs["Detail"].default_value = 7.0
    nt.links.new(geom.outputs["Position"], noise_canopy.inputs["Vector"])

    z_jit = nt.nodes.new("ShaderNodeMath")
    z_jit.operation = "MULTIPLY_ADD"
    z_jit.inputs[1].default_value = 24.0
    z_jit.inputs[2].default_value = -12.0
    nt.links.new(noise_macro.outputs["Fac"], z_jit.inputs[0])

    z_add = nt.nodes.new("ShaderNodeMath")
    z_add.operation = "ADD"
    nt.links.new(sep_pos.outputs["Z"], z_add.inputs[0])
    nt.links.new(z_jit.outputs["Value"], z_add.inputs[1])

    z_norm = nt.nodes.new("ShaderNodeMapRange")
    z_norm.clamp = True
    z_norm.inputs["From Min"].default_value = 2.0
    z_norm.inputs["From Max"].default_value = max(10.0, float(max_elevation_m))
    nt.links.new(z_add.outputs["Value"], z_norm.inputs["Value"])

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    cr = ramp.color_ramp
    cr.elements[0].position = 0.0
    cr.elements[0].color = hex_to_rgba(low_color_hex)
    cr.elements[1].position = 0.55
    cr.elements[1].color = hex_to_rgba(mid_color_hex)
    e_top = cr.elements.new(0.95)
    e_top.color = hex_to_rgba(peak_color_hex)
    nt.links.new(z_norm.outputs["Result"], ramp.inputs["Fac"])

    slope_mask = nt.nodes.new("ShaderNodeMapRange")
    slope_mask.clamp = True
    slope_mask.inputs["From Min"].default_value = 0.36
    slope_mask.inputs["From Max"].default_value = 0.58
    slope_mask.inputs["To Min"].default_value = 0.80
    slope_mask.inputs["To Max"].default_value = 0.0
    nt.links.new(sep_nrm.outputs["Z"], slope_mask.inputs["Value"])

    rock_mix = _mix_rgba(
        nt, "MIX", slope_mask.outputs["Result"], ramp.outputs["Color"], hex_to_rgba(cliff_rock_hex)
    )

    shade_map = nt.nodes.new("ShaderNodeMapRange")
    shade_map.inputs["From Min"].default_value = 0.22
    shade_map.inputs["From Max"].default_value = 0.78
    shade_map.inputs["To Min"].default_value = 0.58
    shade_map.inputs["To Max"].default_value = 1.25
    nt.links.new(noise_canopy.outputs["Fac"], shade_map.inputs["Value"])

    final_col = (
        _mix_rgba(nt, "MULTIPLY", 1.0, rock_mix, shade_map.outputs["Result"])
        if rock_mix is not None
        else None
    )
    base_in = get_socket(bsdf.inputs, "Base Color")
    if base_in is not None and final_col is not None:
        nt.links.new(final_col, base_in)

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.78
    bump.inputs["Distance"].default_value = 2.5
    nt.links.new(noise_canopy.outputs["Fac"], bump.inputs["Height"])
    norm_in = get_socket(bsdf.inputs, "Normal")
    if norm_in is not None:
        nt.links.new(bump.outputs["Normal"], norm_in)
    rough_in = get_socket(bsdf.inputs, "Roughness")
    if rough_in is not None:
        rough_in.default_value = 0.88
    return mat


def build_height_lerp_puddle_material(
    name: str,
    base_albedo_path: Path,
    *,
    base_height_path: Path | None = None,
    base_normal_path: Path | None = None,
    base_roughness_path: Path | None = None,
    moss_albedo_path: Path | None = None,
    tile_size_m: float = 1.5,
    puddle_level: float = 0.38,
    puddle_roughness: float = 0.018,
    puddle_ripple_strength: float = 0.015,
    wetness_band_width: float = 0.14,
    height_contrast: float = 0.10,
    displacement_scale_m: float = 0.022,
    displacement_midlevel: float = 0.50,
    enable_displacement: bool = True,
) -> Any:
    """Build HeightLerp pavement shader with crevice moss, dark wet rims & mirror water puddles."""
    if tile_size_m <= 0.0:
        raise ValueError("`tile_size_m` must be > 0.0")

    mat = _get_or_reset_material(name)
    nt = ensure_node_tree(mat)
    bsdf = find_node_by_type(nt, "BSDF_PRINCIPLED")
    if bsdf is None:
        return mat

    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    mapping = nt.nodes.new("ShaderNodeMapping")
    scale = 1.0 / float(tile_size_m)
    mapping.inputs["Scale"].default_value = (scale, scale, scale)
    nt.links.new(tex_coord.outputs["UV"], mapping.inputs["Vector"])
    uv_vec = mapping.outputs["Vector"]

    alb_tex = nt.nodes.new("ShaderNodeTexImage")
    alb_tex.image = _load_image_datablock(base_albedo_path, non_color=False)
    nt.links.new(uv_vec, alb_tex.inputs["Vector"])
    cur_col: Any = alb_tex.outputs["Color"]

    # Height source (explicit height/bump map or procedural noise proxy)
    if base_height_path is not None and base_height_path.is_file():
        h_tex = nt.nodes.new("ShaderNodeTexImage")
        h_tex.image = _load_image_datablock(base_height_path, non_color=True)
        nt.links.new(uv_vec, h_tex.inputs["Vector"])
        h_out = h_tex.outputs["Color"]
    else:
        h_noise = nt.nodes.new("ShaderNodeTexNoise")
        h_noise.inputs["Scale"].default_value = 4.5
        h_noise.inputs["Detail"].default_value = 6.0
        nt.links.new(uv_vec, h_noise.inputs["Vector"])
        h_out = h_noise.outputs["Fac"]

    # Macro basin mask so puddles pool naturally in localized low pockets
    geom = nt.nodes.new("ShaderNodeNewGeometry")
    basin_noise = nt.nodes.new("ShaderNodeTexNoise")
    basin_noise.inputs["Scale"].default_value = 0.45
    basin_noise.inputs["Detail"].default_value = 4.0
    nt.links.new(geom.outputs["Position"], basin_noise.inputs["Vector"])

    # Height-contrast puddle threshold: `clamp((puddle_level + (0.6 - basin) - h) / contrast)`
    basin_bias = nt.nodes.new("ShaderNodeMapRange")
    basin_bias.clamp = True
    basin_bias.inputs["From Min"].default_value = 0.30
    basin_bias.inputs["From Max"].default_value = 0.70
    basin_bias.inputs["To Min"].default_value = float(puddle_level) + 0.18
    basin_bias.inputs["To Max"].default_value = max(0.0, float(puddle_level) - 0.18)
    nt.links.new(basin_noise.outputs["Fac"], basin_bias.inputs["Value"])

    puddle_diff = nt.nodes.new("ShaderNodeMath")
    puddle_diff.operation = "SUBTRACT"
    nt.links.new(basin_bias.outputs["Result"], puddle_diff.inputs[0])
    nt.links.new(h_out, puddle_diff.inputs[1])

    puddle_mask = nt.nodes.new("ShaderNodeMapRange")
    puddle_mask.clamp = True
    puddle_mask.inputs["From Min"].default_value = 0.0
    puddle_mask.inputs["From Max"].default_value = max(0.02, float(height_contrast))
    puddle_mask.inputs["To Min"].default_value = 0.0
    puddle_mask.inputs["To Max"].default_value = 1.0
    nt.links.new(puddle_diff.outputs["Value"], puddle_mask.inputs["Value"])
    p_mask_out = puddle_mask.outputs["Result"]

    # Wet saturation rim extending `wetness_band_width` above puddle edges
    wet_mask = nt.nodes.new("ShaderNodeMapRange")
    wet_mask.clamp = True
    wet_mask.inputs["From Min"].default_value = -float(wetness_band_width)
    wet_mask.inputs["From Max"].default_value = 0.02
    wet_mask.inputs["To Min"].default_value = 0.0
    wet_mask.inputs["To Max"].default_value = 1.0
    nt.links.new(puddle_diff.outputs["Value"], wet_mask.inputs["Value"])
    w_mask_out = wet_mask.outputs["Result"]

    if moss_albedo_path is not None and moss_albedo_path.is_file():
        m_tex = nt.nodes.new("ShaderNodeTexImage")
        m_tex.image = _load_image_datablock(moss_albedo_path, non_color=False)
        nt.links.new(uv_vec, m_tex.inputs["Vector"])
        m_mix = _mix_rgba(nt, "MIX", w_mask_out, cur_col, m_tex.outputs["Color"])
        if m_mix is not None:
            cur_col = m_mix

    # Darken wet stone albedo cleanly (`* 0.48`)
    wet_dark = _mix_rgba(nt, "MULTIPLY", w_mask_out, cur_col, (0.48, 0.48, 0.50, 1.0))
    if wet_dark is not None:
        cur_col = wet_dark
    puddle_tint = _mix_rgba(nt, "MIX", p_mask_out, cur_col, hex_to_rgba("#1E2326"))
    if puddle_tint is not None:
        cur_col = puddle_tint
    nt.links.new(cur_col, get_socket(bsdf.inputs, "Base Color"))

    # Roughness: base roughness -> wet rim 0.28 -> puddle 0.018
    if base_roughness_path is not None and base_roughness_path.is_file():
        r_tex = nt.nodes.new("ShaderNodeTexImage")
        r_tex.image = _load_image_datablock(base_roughness_path, non_color=True)
        nt.links.new(uv_vec, r_tex.inputs["Vector"])
        base_r: float | Any = r_tex.outputs["Color"]
    else:
        base_r = 0.78
    r_wet = _mix_float(nt, w_mask_out, base_r, 0.28)
    r_pud = _mix_float(nt, p_mask_out, r_wet if r_wet is not None else base_r, puddle_roughness)
    if r_pud is not None:
        nt.links.new(r_pud, get_socket(bsdf.inputs, "Roughness"))

    coat_in = get_socket(bsdf.inputs, "Coat Weight")
    if coat_in is not None:
        nt.links.new(p_mask_out, coat_in)

    # Normal: base normal flattened toward +Z with subtle wind ripples inside puddle
    _wire_bump_and_roughness(
        nt,
        bsdf,
        uv_vec,
        projection="FLAT",
        box_blend=0.0,
        normal_path=base_normal_path,
        bump_path=base_height_path,
        roughness_path=None,
        bump_strength=0.18,
        roughness_default=0.78,
    )
    bsdf_norm_in = get_socket(bsdf.inputs, "Normal")
    ripple_noise = nt.nodes.new("ShaderNodeTexNoise")
    ripple_noise.inputs["Scale"].default_value = 9.0
    ripple_noise.inputs["Detail"].default_value = 2.0
    nt.links.new(geom.outputs["Position"], ripple_noise.inputs["Vector"])

    ripple_bump = nt.nodes.new("ShaderNodeBump")
    ripple_bump.inputs["Strength"].default_value = float(puddle_ripple_strength)
    ripple_bump.inputs["Distance"].default_value = 0.005
    nt.links.new(ripple_noise.outputs["Fac"], ripple_bump.inputs["Height"])

    if bsdf_norm_in is not None:
        stone_norm = (
            bsdf_norm_in.links[0].from_socket if bsdf_norm_in.is_linked else geom.outputs["Normal"]
        )
        norm_mix = nt.nodes.new("ShaderNodeMix")
        norm_mix.data_type = "VECTOR"
        f_sock = get_socket(norm_mix.inputs, "Factor_Float", "Factor", "Fac")
        a_sock = get_socket(norm_mix.inputs, "A_Vector", "A")
        b_sock = get_socket(norm_mix.inputs, "B_Vector", "B")
        res_sock = get_socket(norm_mix.outputs, "Result_Vector", "Result")
        if f_sock and a_sock and b_sock and res_sock:
            nt.links.new(p_mask_out, f_sock)
            nt.links.new(stone_norm, a_sock)
            nt.links.new(ripple_bump.outputs["Normal"], b_sock)
            nt.links.new(res_sock, bsdf_norm_in)

    # Wire real adaptive micro-displacement (raised stones + flat puddle water level)
    out = find_node_by_type(nt, "OUTPUT_MATERIAL") or nt.nodes.new("ShaderNodeOutputMaterial")
    disp_in = get_socket(out.inputs, "Displacement")
    if enable_displacement and float(displacement_scale_m) > 0.0 and disp_in is not None:
        flat_h = _mix_float(nt, p_mask_out, h_out, float(displacement_midlevel))
        disp_node = nt.nodes.new("ShaderNodeDisplacement")
        disp_node.space = "OBJECT"
        mid_sock = get_socket(disp_node.inputs, "Midlevel")
        scale_sock = get_socket(disp_node.inputs, "Scale")
        h_sock = get_socket(disp_node.inputs, "Height")
        if mid_sock is not None:
            mid_sock.default_value = float(displacement_midlevel)
        if scale_sock is not None:
            scale_sock.default_value = float(displacement_scale_m)
        if h_sock is not None:
            nt.links.new(flat_h if flat_h is not None else h_out, h_sock)
        disp_out = get_socket(disp_node.outputs, "Displacement")
        if disp_out is not None:
            nt.links.new(disp_out, disp_in)
        if hasattr(mat, "displacement_method"):
            mat.displacement_method = "BOTH"
    return mat


def build_interior_mapping_window_material(
    name: str,
    room_atlas_path: Path,
    *,
    room_depth: float = 1.4,
    emission_strength: float = 0.65,
    glass_ior: float = 1.50,
    glass_roughness: float = 0.03,
    grid_cols: int = 1,
    grid_rows: int = 1,
    randomize_per_object: bool = True,
) -> Any:
    """Build parallax Interior Mapping window shader with Fresnel outer glass reflection."""
    mat = _get_or_reset_material(name, with_bsdf=False)
    nt = ensure_node_tree(mat)
    out = find_node_by_type(nt, "OUTPUT_MATERIAL") or nt.nodes.new("ShaderNodeOutputMaterial")

    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    geom = nt.nodes.new("ShaderNodeNewGeometry")
    obj_info = nt.nodes.new("ShaderNodeObjectInfo")

    # Transform negated Incoming (surface -> view inverted to view -> room) into Object space
    neg_in = nt.nodes.new("ShaderNodeVectorMath")
    neg_in.operation = "SCALE"
    neg_in.inputs["Scale"].default_value = -1.0
    nt.links.new(geom.outputs["Incoming"], neg_in.inputs[0])

    vt = nt.nodes.new("ShaderNodeVectorTransform")
    vt.vector_type = "VECTOR"
    vt.convert_from = "WORLD"
    vt.convert_to = "OBJECT"
    nt.links.new(neg_in.outputs["Vector"], vt.inputs["Vector"])

    sep_in = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(vt.outputs["Vector"], sep_in.inputs["Vector"])

    # Compute parallax scale: depth_factor / max(|Incoming.Y|, 0.24)
    abs_y = nt.nodes.new("ShaderNodeMath")
    abs_y.operation = "ABSOLUTE"
    nt.links.new(sep_in.outputs["Y"], abs_y.inputs[0])

    safe_y = nt.nodes.new("ShaderNodeMath")
    safe_y.operation = "MAXIMUM"
    nt.links.new(abs_y.outputs["Value"], safe_y.inputs[0])
    safe_y.inputs[1].default_value = 0.24

    par_scale = nt.nodes.new("ShaderNodeMath")
    par_scale.operation = "DIVIDE"
    par_scale.inputs[0].default_value = max(0.05, float(room_depth)) * 0.20
    nt.links.new(safe_y.outputs["Value"], par_scale.inputs[1])

    dx = nt.nodes.new("ShaderNodeMath")
    dx.operation = "MULTIPLY"
    nt.links.new(sep_in.outputs["X"], dx.inputs[0])
    nt.links.new(par_scale.outputs["Value"], dx.inputs[1])

    dz = nt.nodes.new("ShaderNodeMath")
    dz.operation = "MULTIPLY"
    nt.links.new(sep_in.outputs["Z"], dz.inputs[0])
    nt.links.new(par_scale.outputs["Value"], dz.inputs[1])

    comb_off = nt.nodes.new("ShaderNodeCombineXYZ")
    nt.links.new(dx.outputs["Value"], comb_off.inputs["X"])
    nt.links.new(dz.outputs["Value"], comb_off.inputs["Y"])

    uv_shift = nt.nodes.new("ShaderNodeVectorMath")
    uv_shift.operation = "ADD"
    nt.links.new(tex_coord.outputs["UV"], uv_shift.inputs[0])
    nt.links.new(comb_off.outputs["Vector"], uv_shift.inputs[1])

    # Clamp U/V smoothly inside [0.02, 0.98] + EXTEND so grazing angles never clip black
    sep_uv = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(uv_shift.outputs["Vector"], sep_uv.inputs["Vector"])
    clamp_u = nt.nodes.new("ShaderNodeMapRange")
    clamp_u.clamp = True
    clamp_u.inputs["From Min"].default_value = 0.0
    clamp_u.inputs["From Max"].default_value = 1.0
    clamp_u.inputs["To Min"].default_value = 0.02
    clamp_u.inputs["To Max"].default_value = 0.98
    nt.links.new(sep_uv.outputs["X"], clamp_u.inputs["Value"])

    clamp_v = nt.nodes.new("ShaderNodeMapRange")
    clamp_v.clamp = True
    clamp_v.inputs["From Min"].default_value = 0.0
    clamp_v.inputs["From Max"].default_value = 1.0
    clamp_v.inputs["To Min"].default_value = 0.02
    clamp_v.inputs["To Max"].default_value = 0.98
    nt.links.new(sep_uv.outputs["Y"], clamp_v.inputs["Value"])

    clamped_uv = nt.nodes.new("ShaderNodeCombineXYZ")
    nt.links.new(clamp_u.outputs["Result"], clamped_uv.inputs["X"])
    nt.links.new(clamp_v.outputs["Result"], clamped_uv.inputs["Y"])
    room_uv = clamped_uv.outputs["Vector"]

    # Optional multi-tile room atlas subdivision
    if grid_cols > 1 or grid_rows > 1:
        tile_map = nt.nodes.new("ShaderNodeMapping")
        tile_map.inputs["Scale"].default_value = (
            1.0 / max(1, grid_cols),
            1.0 / max(1, grid_rows),
            1.0,
        )
        nt.links.new(room_uv, tile_map.inputs["Vector"])
        room_uv = tile_map.outputs["Vector"]

    room_tex = nt.nodes.new("ShaderNodeTexImage")
    room_tex.image = _load_image_datablock(room_atlas_path, non_color=False)
    room_tex.extension = "EXTEND"
    nt.links.new(room_uv, room_tex.inputs["Vector"])

    em_node = nt.nodes.new("ShaderNodeEmission")
    nt.links.new(room_tex.outputs["Color"], em_node.inputs["Color"])
    if randomize_per_object:
        em_var = nt.nodes.new("ShaderNodeMapRange")
        em_var.clamp = True
        em_var.inputs["From Min"].default_value = 0.0
        em_var.inputs["From Max"].default_value = 1.0
        em_var.inputs["To Min"].default_value = float(emission_strength) * 0.25
        em_var.inputs["To Max"].default_value = float(emission_strength) * 1.35
        nt.links.new(obj_info.outputs["Random"], em_var.inputs["Value"])
        nt.links.new(em_var.outputs["Result"], em_node.inputs["Strength"])
    else:
        em_node.inputs["Strength"].default_value = float(emission_strength)

    glossy = nt.nodes.new("ShaderNodeBsdfGlossy")
    glossy.inputs["Color"].default_value = (0.94, 0.98, 1.0, 1.0)
    glossy.inputs["Roughness"].default_value = max(0.0, min(1.0, float(glass_roughness)))

    fresnel = nt.nodes.new("ShaderNodeFresnel")
    fresnel.inputs["IOR"].default_value = max(1.01, float(glass_ior))

    glass_mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(fresnel.outputs["Fac"], glass_mix.inputs["Fac"])
    nt.links.new(em_node.outputs["Emission"], glass_mix.inputs[1])
    nt.links.new(glossy.outputs["BSDF"], glass_mix.inputs[2])

    # Shadow ray bypass so sunlight passes cleanly into interior rooms
    lp = nt.nodes.new("ShaderNodeLightPath")
    shadow_t = nt.nodes.new("ShaderNodeBsdfTransparent")
    sh_mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(lp.outputs["Is Shadow Ray"], sh_mix.inputs["Fac"])
    nt.links.new(glass_mix.outputs["Shader"], sh_mix.inputs[1])
    nt.links.new(shadow_t.outputs["BSDF"], sh_mix.inputs[2])
    nt.links.new(sh_mix.outputs["Shader"], out.inputs["Surface"])
    return mat


def add_detail_normal_and_object_variation(
    mat: Any,
    *,
    detail_scale: float = 14.0,
    detail_bump_strength: float = 0.10,
    hue_jitter: float = 0.018,
    value_jitter: float = 0.08,
    roughness_jitter: float = 0.06,
) -> Any:
    """Layer high-frequency micro-bump + `Object Info -> Random` color/roughness variation."""
    nt = ensure_node_tree(mat)
    bsdf = find_node_by_type(nt, "BSDF_PRINCIPLED")
    if bsdf is None:
        return mat

    geom = nt.nodes.new("ShaderNodeNewGeometry")
    obj_info = nt.nodes.new("ShaderNodeObjectInfo")

    # 1. Procedural high-frequency micro-detail bump chained onto BSDF.Normal
    norm_in = get_socket(bsdf.inputs, "Normal")
    if norm_in is not None and detail_bump_strength > 0.0:
        d_noise = nt.nodes.new("ShaderNodeTexNoise")
        d_noise.inputs["Scale"].default_value = float(detail_scale)
        d_noise.inputs["Detail"].default_value = 8.0
        d_noise.inputs["Roughness"].default_value = 0.6
        nt.links.new(geom.outputs["Position"], d_noise.inputs["Vector"])

        d_bump = nt.nodes.new("ShaderNodeBump")
        d_bump.inputs["Strength"].default_value = float(detail_bump_strength)
        d_bump.inputs["Distance"].default_value = 0.008
        nt.links.new(d_noise.outputs["Fac"], d_bump.inputs["Height"])
        if norm_in.is_linked:
            nt.links.new(norm_in.links[0].from_socket, d_bump.inputs["Normal"])
        nt.links.new(d_bump.outputs["Normal"], norm_in)

    # 2. Per-instance / per-object subtle HSV tint jitter via Object Info -> Random
    base_in = get_socket(bsdf.inputs, "Base Color")
    if base_in is not None and (hue_jitter > 0.0 or value_jitter > 0.0):
        hsv = nt.nodes.new("ShaderNodeHueSaturation")
        if base_in.is_linked:
            nt.links.new(base_in.links[0].from_socket, hsv.inputs["Color"])
        else:
            hsv.inputs["Color"].default_value = tuple(base_in.default_value)

        hue_map = nt.nodes.new("ShaderNodeMapRange")
        hue_map.inputs["From Min"].default_value = 0.0
        hue_map.inputs["From Max"].default_value = 1.0
        hue_map.inputs["To Min"].default_value = 0.5 - float(hue_jitter)
        hue_map.inputs["To Max"].default_value = 0.5 + float(hue_jitter)
        nt.links.new(obj_info.outputs["Random"], hue_map.inputs["Value"])
        nt.links.new(hue_map.outputs["Result"], hsv.inputs["Hue"])

        val_map = nt.nodes.new("ShaderNodeMapRange")
        val_map.inputs["From Min"].default_value = 0.0
        val_map.inputs["From Max"].default_value = 1.0
        val_map.inputs["To Min"].default_value = max(0.7, 1.0 - float(value_jitter))
        val_map.inputs["To Max"].default_value = min(1.25, 1.0 + float(value_jitter))
        nt.links.new(obj_info.outputs["Random"], val_map.inputs["Value"])
        nt.links.new(val_map.outputs["Result"], hsv.inputs["Value"])
        nt.links.new(hsv.outputs["Color"], base_in)

    # 3. Per-object Roughness jitter
    rough_in = get_socket(bsdf.inputs, "Roughness")
    if rough_in is not None and roughness_jitter > 0.0:
        r_off = nt.nodes.new("ShaderNodeMapRange")
        r_off.inputs["From Min"].default_value = 0.0
        r_off.inputs["From Max"].default_value = 1.0
        r_off.inputs["To Min"].default_value = -float(roughness_jitter)
        r_off.inputs["To Max"].default_value = float(roughness_jitter)
        nt.links.new(obj_info.outputs["Random"], r_off.inputs["Value"])

        r_add = nt.nodes.new("ShaderNodeMath")
        r_add.operation = "ADD"
        r_add.use_clamp = True
        if rough_in.is_linked:
            nt.links.new(rough_in.links[0].from_socket, r_add.inputs[0])
        else:
            r_add.inputs[0].default_value = float(rough_in.default_value)
        nt.links.new(r_off.outputs["Result"], r_add.inputs[1])
        nt.links.new(r_add.outputs["Value"], rough_in)

    return mat


def add_instance_palette_variation(
    mat: Any,
    *,
    palette_hexes: Sequence[str] = ("#C7B8A1", "#B5A58E", "#9C8F7E", "#C4A88B", "#8F8578"),
    tint_strength: float = 0.24,
    hue_jitter: float = 0.02,
    value_jitter: float = 0.10,
    roughness_jitter: float = 0.06,
) -> Any:
    """Apply zero-VRAM per-instance color palette & roughness jitter via `Object Info -> Random`."""
    nt = ensure_node_tree(mat)
    if nt.nodes.get("_V7_InstPaletteVar") is not None:
        return mat
    bsdf = find_node_by_type(nt, "BSDF_PRINCIPLED")
    if bsdf is None:
        return mat

    anchor = nt.nodes.new("ShaderNodeValue")
    anchor.name = "_V7_InstPaletteVar"
    anchor.outputs["Value"].default_value = 1.0

    obj_info = nt.nodes.new("ShaderNodeObjectInfo")
    base_in = get_socket(bsdf.inputs, "Base Color")
    if base_in is not None and palette_hexes:
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        cr = ramp.color_ramp
        # Configure palette stops evenly across [0, 1]
        n_pal = len(palette_hexes)
        if n_pal == 1:
            cr.elements[0].position = 0.0
            cr.elements[0].color = hex_to_rgba(palette_hexes[0])
            cr.elements[1].position = 1.0
            cr.elements[1].color = hex_to_rgba(palette_hexes[0])
        else:
            cr.elements[0].position = 0.0
            cr.elements[0].color = hex_to_rgba(palette_hexes[0])
            cr.elements[1].position = 1.0
            cr.elements[1].color = hex_to_rgba(palette_hexes[-1])
            for idx in range(1, n_pal - 1):
                elem = cr.elements.new(idx / float(n_pal - 1))
                elem.color = hex_to_rgba(palette_hexes[idx])
        nt.links.new(obj_info.outputs["Random"], ramp.inputs["Fac"])

        src_socket = base_in.links[0].from_socket if base_in.is_linked else None
        src_val = tuple(base_in.default_value) if src_socket is None else src_socket
        mixed = _mix_rgba(
            nt,
            "MIX",
            max(0.0, min(1.0, float(tint_strength))),
            src_val,
            ramp.outputs["Color"],
        )
        hsv = nt.nodes.new("ShaderNodeHueSaturation")
        if mixed is not None:
            nt.links.new(mixed, hsv.inputs["Color"])

        hue_map = nt.nodes.new("ShaderNodeMapRange")
        hue_map.inputs["From Min"].default_value = 0.0
        hue_map.inputs["From Max"].default_value = 1.0
        hue_map.inputs["To Min"].default_value = 0.5 - float(hue_jitter)
        hue_map.inputs["To Max"].default_value = 0.5 + float(hue_jitter)
        nt.links.new(obj_info.outputs["Random"], hue_map.inputs["Value"])
        nt.links.new(hue_map.outputs["Result"], hsv.inputs["Hue"])

        val_map = nt.nodes.new("ShaderNodeMapRange")
        val_map.inputs["From Min"].default_value = 0.0
        val_map.inputs["From Max"].default_value = 1.0
        val_map.inputs["To Min"].default_value = max(0.70, 1.0 - float(value_jitter))
        val_map.inputs["To Max"].default_value = min(1.30, 1.0 + float(value_jitter))
        nt.links.new(obj_info.outputs["Random"], val_map.inputs["Value"])
        nt.links.new(val_map.outputs["Result"], hsv.inputs["Value"])
        nt.links.new(hsv.outputs["Color"], base_in)

    rough_in = get_socket(bsdf.inputs, "Roughness")
    if rough_in is not None and roughness_jitter > 0.0:
        r_map = nt.nodes.new("ShaderNodeMapRange")
        r_map.inputs["From Min"].default_value = 0.0
        r_map.inputs["From Max"].default_value = 1.0
        r_map.inputs["To Min"].default_value = -float(roughness_jitter)
        r_map.inputs["To Max"].default_value = float(roughness_jitter)
        nt.links.new(obj_info.outputs["Random"], r_map.inputs["Value"])

        r_add = nt.nodes.new("ShaderNodeMath")
        r_add.operation = "ADD"
        r_add.use_clamp = True
        if rough_in.is_linked:
            nt.links.new(rough_in.links[0].from_socket, r_add.inputs[0])
        else:
            r_add.inputs[0].default_value = float(rough_in.default_value)
        nt.links.new(r_map.outputs["Result"], r_add.inputs[1])
        nt.links.new(r_add.outputs["Value"], rough_in)
    return mat


def build_multi_window_interior_material(
    name: str,
    *,
    room_atlas_path: Path | None = None,
    atlas_grid: tuple[int, int] = (1, 1),
    lit_ratio: float = 0.58,
    warm_hex: str = "#FFD08A",
    cool_dim_hex: str = "#21314A",
    emission_strength: float = 2.8,
    glass_ior: float = 1.50,
    glass_roughness: float = 0.06,
) -> Any:
    """Build per-bay & per-instance randomized warm/unlit twilight glass window shader."""
    mat = _get_or_reset_material(name)
    nt = ensure_node_tree(mat)
    for node in list(nt.nodes):
        if getattr(node, "type", None) != "OUTPUT_MATERIAL":
            nt.nodes.remove(node)
    out = find_node_by_type(nt, "OUTPUT_MATERIAL") or nt.nodes.new("ShaderNodeOutputMaterial")

    geom = nt.nodes.new("ShaderNodeNewGeometry")
    obj_info = nt.nodes.new("ShaderNodeObjectInfo")
    tex_coord = nt.nodes.new("ShaderNodeTexCoord")

    # Quantize world coordinates per window bay (~1.5m x 2.5m) + object random hash
    v_div = nt.nodes.new("ShaderNodeVectorMath")
    v_div.operation = "DIVIDE"
    nt.links.new(geom.outputs["Position"], v_div.inputs[0])
    v_div.inputs[1].default_value = (1.5, 1.5, 2.5)

    v_snap = nt.nodes.new("ShaderNodeVectorMath")
    v_snap.operation = "FLOOR"
    nt.links.new(v_div.outputs["Vector"], v_snap.inputs[0])

    wn = nt.nodes.new("ShaderNodeTexWhiteNoise")
    wn.noise_dimensions = "4D"
    nt.links.new(v_snap.outputs["Vector"], wn.inputs["Vector"])
    nt.links.new(obj_info.outputs["Random"], wn.inputs["W"])

    lit_thresh = nt.nodes.new("ShaderNodeMapRange")
    lit_thresh.clamp = True
    cutoff = max(0.05, min(0.95, 1.0 - float(lit_ratio)))
    lit_thresh.inputs["From Min"].default_value = max(0.0, cutoff - 0.04)
    lit_thresh.inputs["From Max"].default_value = min(1.0, cutoff + 0.04)
    lit_thresh.inputs["To Min"].default_value = 0.0
    lit_thresh.inputs["To Max"].default_value = 1.0
    nt.links.new(wn.outputs["Value"], lit_thresh.inputs["Value"])

    # Warm lit room color modulated by realistic UV curtains & ceiling-to-floor light falloff
    sep_uv = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tex_coord.outputs["UV"], sep_uv.inputs["Vector"])

    # Horizontal distance from window center (`|U - 0.5|`) frames left/right curtains
    u_off = nt.nodes.new("ShaderNodeMath")
    u_off.operation = "SUBTRACT"
    nt.links.new(sep_uv.outputs["X"], u_off.inputs[0])
    u_off.inputs[1].default_value = 0.5

    u_abs = nt.nodes.new("ShaderNodeMath")
    u_abs.operation = "ABSOLUTE"
    nt.links.new(u_off.outputs["Value"], u_abs.inputs[0])

    curtain_mask = nt.nodes.new("ShaderNodeMapRange")
    curtain_mask.clamp = True
    curtain_mask.inputs["From Min"].default_value = 0.24
    curtain_mask.inputs["From Max"].default_value = 0.44
    curtain_mask.inputs["To Min"].default_value = 1.0
    curtain_mask.inputs["To Max"].default_value = 0.22
    nt.links.new(u_abs.outputs["Value"], curtain_mask.inputs["Value"])

    # Soft ceiling-lit vertical gradient (`V` from sill 0 to lintel 1)
    v_grad = nt.nodes.new("ShaderNodeMapRange")
    v_grad.clamp = True
    v_grad.inputs["From Min"].default_value = 0.08
    v_grad.inputs["From Max"].default_value = 0.92
    v_grad.inputs["To Min"].default_value = 0.58
    v_grad.inputs["To Max"].default_value = 1.12
    nt.links.new(sep_uv.outputs["Y"], v_grad.inputs["Value"])

    room_shade = nt.nodes.new("ShaderNodeMath")
    room_shade.operation = "MULTIPLY"
    nt.links.new(curtain_mask.outputs["Result"], room_shade.inputs[0])
    nt.links.new(v_grad.outputs["Result"], room_shade.inputs[1])

    if room_atlas_path is not None and Path(room_atlas_path).is_file():
        room_tex = nt.nodes.new("ShaderNodeTexImage")
        room_tex.image = _load_image_datablock(Path(room_atlas_path), non_color=False)
        room_tex.extension = "EXTEND"
        cols = max(1, int(atlas_grid[0]))
        rows = max(1, int(atlas_grid[1]))
        n_tiles = cols * rows
        if n_tiles > 1:
            rand_shift = nt.nodes.new("ShaderNodeMath")
            rand_shift.operation = "ADD"
            nt.links.new(obj_info.outputs["Random"], rand_shift.inputs[0])
            rand_shift.inputs[1].default_value = 13.7

            wn_tile = nt.nodes.new("ShaderNodeTexWhiteNoise")
            wn_tile.noise_dimensions = "4D"
            nt.links.new(v_snap.outputs["Vector"], wn_tile.inputs["Vector"])
            nt.links.new(rand_shift.outputs["Value"], wn_tile.inputs["W"])

            tile_scale = nt.nodes.new("ShaderNodeMath")
            tile_scale.operation = "MULTIPLY"
            nt.links.new(wn_tile.outputs["Value"], tile_scale.inputs[0])
            tile_scale.inputs[1].default_value = float(n_tiles) - 1e-4

            tile_idx = nt.nodes.new("ShaderNodeMath")
            tile_idx.operation = "FLOOR"
            nt.links.new(tile_scale.outputs["Value"], tile_idx.inputs[0])

            col_mod = nt.nodes.new("ShaderNodeMath")
            col_mod.operation = "MODULO"
            nt.links.new(tile_idx.outputs["Value"], col_mod.inputs[0])
            col_mod.inputs[1].default_value = float(cols)

            row_div = nt.nodes.new("ShaderNodeMath")
            row_div.operation = "DIVIDE"
            nt.links.new(tile_idx.outputs["Value"], row_div.inputs[0])
            row_div.inputs[1].default_value = float(cols)

            row_idx = nt.nodes.new("ShaderNodeMath")
            row_idx.operation = "FLOOR"
            nt.links.new(row_div.outputs["Value"], row_idx.inputs[0])

            u_inset = nt.nodes.new("ShaderNodeMapRange")
            u_inset.clamp = True
            u_inset.inputs["To Min"].default_value = 0.025
            u_inset.inputs["To Max"].default_value = 0.975
            nt.links.new(sep_uv.outputs["X"], u_inset.inputs["Value"])

            v_inset = nt.nodes.new("ShaderNodeMapRange")
            v_inset.clamp = True
            v_inset.inputs["To Min"].default_value = 0.025
            v_inset.inputs["To Max"].default_value = 0.975
            nt.links.new(sep_uv.outputs["Y"], v_inset.inputs["Value"])

            u_sum = nt.nodes.new("ShaderNodeMath")
            u_sum.operation = "ADD"
            nt.links.new(u_inset.outputs["Result"], u_sum.inputs[0])
            nt.links.new(col_mod.outputs["Value"], u_sum.inputs[1])

            v_sum = nt.nodes.new("ShaderNodeMath")
            v_sum.operation = "ADD"
            nt.links.new(v_inset.outputs["Result"], v_sum.inputs[0])
            nt.links.new(row_idx.outputs["Value"], v_sum.inputs[1])

            u_out = nt.nodes.new("ShaderNodeMath")
            u_out.operation = "DIVIDE"
            nt.links.new(u_sum.outputs["Value"], u_out.inputs[0])
            u_out.inputs[1].default_value = float(cols)

            v_out = nt.nodes.new("ShaderNodeMath")
            v_out.operation = "DIVIDE"
            nt.links.new(v_sum.outputs["Value"], v_out.inputs[0])
            v_out.inputs[1].default_value = float(rows)

            comb = nt.nodes.new("ShaderNodeCombineXYZ")
            nt.links.new(u_out.outputs["Value"], comb.inputs["X"])
            nt.links.new(v_out.outputs["Value"], comb.inputs["Y"])
            nt.links.new(comb.outputs["Vector"], room_tex.inputs["Vector"])
        else:
            nt.links.new(tex_coord.outputs["UV"], room_tex.inputs["Vector"])
        lit_base: Any = room_tex.outputs["Color"]
    else:
        lit_base = hex_to_rgba(warm_hex)

    # Blend shaded curtains (#1B1F2E) over glowing interior room center
    curtain_tint = _mix_rgba(
        nt,
        "MIX",
        curtain_mask.outputs["Result"],
        (0.05, 0.05, 0.08, 1.0),
        lit_base,
    )
    warm_src = _mix_rgba(nt, "MULTIPLY", 1.0, curtain_tint, hex_to_rgba(warm_hex))

    col_mix = _mix_rgba(
        nt,
        "MIX",
        lit_thresh.outputs["Result"],
        hex_to_rgba(cool_dim_hex),
        warm_src if warm_src is not None else lit_base,
    )
    eff_lit = nt.nodes.new("ShaderNodeMath")
    eff_lit.operation = "MULTIPLY"
    nt.links.new(lit_thresh.outputs["Result"], eff_lit.inputs[0])
    nt.links.new(room_shade.outputs["Value"], eff_lit.inputs[1])

    str_map = nt.nodes.new("ShaderNodeMapRange")
    str_map.clamp = True
    str_map.inputs["From Min"].default_value = 0.0
    str_map.inputs["From Max"].default_value = 1.0
    str_map.inputs["To Min"].default_value = 0.06
    str_map.inputs["To Max"].default_value = float(emission_strength)
    nt.links.new(eff_lit.outputs["Value"], str_map.inputs["Value"])

    em_node = nt.nodes.new("ShaderNodeEmission")
    if col_mix is not None:
        nt.links.new(col_mix, em_node.inputs["Color"])
    nt.links.new(str_map.outputs["Result"], em_node.inputs["Strength"])

    glossy = nt.nodes.new("ShaderNodeBsdfGlossy")
    glossy.inputs["Color"].default_value = (0.94, 0.98, 1.0, 1.0)
    glossy.inputs["Roughness"].default_value = max(0.0, min(1.0, float(glass_roughness)))

    fresnel = nt.nodes.new("ShaderNodeFresnel")
    fresnel.inputs["IOR"].default_value = max(1.01, float(glass_ior))

    glass_mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(fresnel.outputs["Fac"], glass_mix.inputs["Fac"])
    nt.links.new(em_node.outputs["Emission"], glass_mix.inputs[1])
    nt.links.new(glossy.outputs["BSDF"], glass_mix.inputs[2])
    nt.links.new(glass_mix.outputs["Shader"], out.inputs["Surface"])
    return mat


def build_biome_terrain_material(
    name: str,
    *,
    grass_hex: str = "#3E5233",
    soil_hex: str = "#4A3E32",
    rock_hex: str = "#55524E",
    slope_rock_start: float = 0.58,
    slope_rock_end: float = 0.84,
    altitude_forest_m: float = 1.2,
    ground_albedo_path: Path | None = None,
    ground_normal_path: Path | None = None,
    rock_albedo_path: Path | None = None,
    rock_normal_path: Path | None = None,
    tile_size_m: float = 6.0,
    strata_strength: float = 0.18,
) -> Any:
    """Build altitude + slope + strata rock/PBR-blended hill terrain shader (sRGB 30..240)."""
    mat = _get_or_reset_material(name)
    nt = ensure_node_tree(mat)
    bsdf = find_node_by_type(nt, "BSDF_PRINCIPLED")
    if bsdf is None:
        return mat

    geom = nt.nodes.new("ShaderNodeNewGeometry")
    sep_pos = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(geom.outputs["Position"], sep_pos.inputs["Vector"])
    sep_nrm = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(geom.outputs["Normal"], sep_nrm.inputs["Vector"])

    noise_forest = nt.nodes.new("ShaderNodeTexNoise")
    noise_forest.inputs["Scale"].default_value = 0.06
    noise_forest.inputs["Detail"].default_value = 8.0
    noise_forest.inputs["Roughness"].default_value = 0.62
    nt.links.new(geom.outputs["Position"], noise_forest.inputs["Vector"])

    noise_macro = nt.nodes.new("ShaderNodeTexNoise")
    noise_macro.inputs["Scale"].default_value = 0.32
    noise_macro.inputs["Detail"].default_value = 8.0
    nt.links.new(geom.outputs["Position"], noise_macro.inputs["Vector"])

    noise_micro = nt.nodes.new("ShaderNodeTexNoise")
    noise_micro.inputs["Scale"].default_value = 3.2
    noise_micro.inputs["Detail"].default_value = 7.0
    nt.links.new(geom.outputs["Position"], noise_micro.inputs["Vector"])

    # Low-frequency organically warped strata add subtle rock ledges without striped artifacts
    wave_strata = nt.nodes.new("ShaderNodeTexWave")
    wave_strata.wave_type = "BANDS"
    wave_strata.bands_direction = "Z"
    wave_strata.inputs["Scale"].default_value = 0.42
    wave_strata.inputs["Distortion"].default_value = 9.5
    wave_strata.inputs["Detail"].default_value = 6.0
    nt.links.new(geom.outputs["Position"], wave_strata.inputs["Vector"])

    alt_blend = nt.nodes.new("ShaderNodeMapRange")
    alt_blend.clamp = True
    alt_blend.inputs["From Min"].default_value = 0.0
    alt_blend.inputs["From Max"].default_value = max(0.3, float(altitude_forest_m))
    nt.links.new(sep_pos.outputs["Z"], alt_blend.inputs["Value"])

    # World-scaled coordinates for optional box-projected PBR soil & rock maps
    tex_scale = nt.nodes.new("ShaderNodeVectorMath")
    tex_scale.operation = "SCALE"
    tex_scale.inputs["Scale"].default_value = 1.0 / max(0.5, float(tile_size_m))
    nt.links.new(geom.outputs["Position"], tex_scale.inputs[0])

    # Rich 3-scale soil, forest moss, and exposed slope rock mottling
    grass_mix = _mix_rgba(
        nt,
        "MIX",
        alt_blend.outputs["Result"],
        hex_to_rgba(soil_hex),
        hex_to_rgba(grass_hex),
    )
    forest_mottle = _mix_rgba(
        nt,
        "MIX",
        noise_forest.outputs["Fac"],
        grass_mix if grass_mix is not None else hex_to_rgba(grass_hex),
        (0.03, 0.06, 0.025, 1.0),
    )
    grass_patch = _mix_rgba(
        nt,
        "MIX",
        noise_macro.outputs["Fac"],
        forest_mottle if forest_mottle is not None else hex_to_rgba(grass_hex),
        hex_to_rgba(soil_hex),
    )
    if ground_albedo_path is not None and Path(ground_albedo_path).is_file():
        g_tex = nt.nodes.new("ShaderNodeTexImage")
        g_tex.image = _load_image_datablock(Path(ground_albedo_path), non_color=False)
        g_tex.projection = "BOX"
        g_tex.projection_blend = 0.25
        g_tex.extension = "REPEAT"
        nt.links.new(tex_scale.outputs["Vector"], g_tex.inputs["Vector"])
        grass_patch = _mix_rgba(
            nt,
            "MIX",
            0.52,
            grass_patch if grass_patch is not None else hex_to_rgba(grass_hex),
            g_tex.outputs["Color"],
        )

    rock_base: Any = _mix_rgba(
        nt,
        "MIX",
        wave_strata.outputs["Fac"],
        hex_to_rgba(rock_hex),
        (0.11, 0.13, 0.09, 1.0),
    )
    if rock_albedo_path is not None and Path(rock_albedo_path).is_file():
        r_tex = nt.nodes.new("ShaderNodeTexImage")
        r_tex.image = _load_image_datablock(Path(rock_albedo_path), non_color=False)
        r_tex.projection = "BOX"
        r_tex.projection_blend = 0.25
        r_tex.extension = "REPEAT"
        nt.links.new(tex_scale.outputs["Vector"], r_tex.inputs["Vector"])
        rock_base = _mix_rgba(
            nt,
            "MIX",
            0.58,
            rock_base if rock_base is not None else hex_to_rgba(rock_hex),
            r_tex.outputs["Color"],
        )

    slope_mask = nt.nodes.new("ShaderNodeMapRange")
    slope_mask.clamp = True
    slope_mask.inputs["From Min"].default_value = float(slope_rock_start)
    slope_mask.inputs["From Max"].default_value = max(
        float(slope_rock_start) + 0.05, float(slope_rock_end)
    )
    slope_mask.inputs["To Min"].default_value = 1.0
    slope_mask.inputs["To Max"].default_value = 0.0
    nt.links.new(sep_nrm.outputs["Z"], slope_mask.inputs["Value"])

    final_col = _mix_rgba(
        nt,
        "MIX",
        slope_mask.outputs["Result"],
        grass_patch if grass_patch is not None else hex_to_rgba(grass_hex),
        rock_base if rock_base is not None else hex_to_rgba(rock_hex),
    )
    base_in = get_socket(bsdf.inputs, "Base Color")
    if base_in is not None and final_col is not None:
        nt.links.new(final_col, base_in)

    # Normal chain: optional PBR Box normal -> strata ledge bump -> macro bump -> micro bump
    prev_normal: Any | None = None
    norm_path_use = (
        rock_normal_path
        if rock_normal_path is not None and Path(rock_normal_path).is_file()
        else (
            ground_normal_path
            if ground_normal_path is not None and Path(ground_normal_path).is_file()
            else None
        )
    )
    if norm_path_use is not None:
        n_tex = nt.nodes.new("ShaderNodeTexImage")
        n_tex.image = _load_image_datablock(Path(norm_path_use), non_color=True)
        n_tex.projection = "BOX"
        n_tex.projection_blend = 0.25
        n_tex.extension = "REPEAT"
        nt.links.new(tex_scale.outputs["Vector"], n_tex.inputs["Vector"])
        n_map = nt.nodes.new("ShaderNodeNormalMap")
        n_map.inputs["Strength"].default_value = 0.65
        nt.links.new(n_tex.outputs["Color"], n_map.inputs["Color"])
        prev_normal = n_map.outputs["Normal"]

    strata_bump = nt.nodes.new("ShaderNodeBump")
    strata_bump.inputs["Strength"].default_value = max(0.0, min(1.0, float(strata_strength)))
    strata_bump.inputs["Distance"].default_value = 0.85
    nt.links.new(wave_strata.outputs["Fac"], strata_bump.inputs["Height"])
    if prev_normal is not None:
        nt.links.new(prev_normal, strata_bump.inputs["Normal"])

    bump_macro = nt.nodes.new("ShaderNodeBump")
    bump_macro.inputs["Strength"].default_value = 0.36
    bump_macro.inputs["Distance"].default_value = 0.65
    nt.links.new(noise_macro.outputs["Fac"], bump_macro.inputs["Height"])
    nt.links.new(strata_bump.outputs["Normal"], bump_macro.inputs["Normal"])

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.58
    bump.inputs["Distance"].default_value = 0.25
    nt.links.new(noise_micro.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump_macro.outputs["Normal"], bump.inputs["Normal"])

    norm_in = get_socket(bsdf.inputs, "Normal")
    if norm_in is not None:
        nt.links.new(bump.outputs["Normal"], norm_in)

    rough_map = nt.nodes.new("ShaderNodeMapRange")
    rough_map.clamp = True
    rough_map.inputs["From Min"].default_value = 0.25
    rough_map.inputs["From Max"].default_value = 0.75
    rough_map.inputs["To Min"].default_value = 0.72
    rough_map.inputs["To Max"].default_value = 0.92
    nt.links.new(noise_macro.outputs["Fac"], rough_map.inputs["Value"])
    rough_in = get_socket(bsdf.inputs, "Roughness")
    if rough_in is not None:
        nt.links.new(rough_map.outputs["Result"], rough_in)
    return mat


def build_atlas_signbox_material(
    name: str,
    atlas_path: Path | None = None,
    *,
    atlas_grid: tuple[int, int] = (2, 2),
    emission_strength: float = 1.45,
    roughness: float = 0.28,
    fallback_hex: str = "#F2C67E",
) -> Any:
    """Build per-instance 2x2 signboard atlas material with soft bezel edge vignette."""
    mat = _get_or_reset_material(name)
    nt = ensure_node_tree(mat)
    bsdf = find_node_by_type(nt, "BSDF_PRINCIPLED") or nt.nodes.new("ShaderNodeBsdfPrincipled")

    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    sep_uv = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tex_coord.outputs["UV"], sep_uv.inputs["Vector"])
    obj_info = nt.nodes.new("ShaderNodeObjectInfo")

    # Soft bezel vignette near frame edges (`|U-0.5|` or `|V-0.5|` > 0.38)
    u_off = nt.nodes.new("ShaderNodeMath")
    u_off.operation = "SUBTRACT"
    nt.links.new(sep_uv.outputs["X"], u_off.inputs[0])
    u_off.inputs[1].default_value = 0.5
    u_abs = nt.nodes.new("ShaderNodeMath")
    u_abs.operation = "ABSOLUTE"
    nt.links.new(u_off.outputs["Value"], u_abs.inputs[0])

    v_off = nt.nodes.new("ShaderNodeMath")
    v_off.operation = "SUBTRACT"
    nt.links.new(sep_uv.outputs["Y"], v_off.inputs[0])
    v_off.inputs[1].default_value = 0.5
    v_abs = nt.nodes.new("ShaderNodeMath")
    v_abs.operation = "ABSOLUTE"
    nt.links.new(v_off.outputs["Value"], v_abs.inputs[0])

    edge_max = nt.nodes.new("ShaderNodeMath")
    edge_max.operation = "MAXIMUM"
    nt.links.new(u_abs.outputs["Value"], edge_max.inputs[0])
    nt.links.new(v_abs.outputs["Value"], edge_max.inputs[1])

    bezel_vig = nt.nodes.new("ShaderNodeMapRange")
    bezel_vig.clamp = True
    bezel_vig.inputs["From Min"].default_value = 0.36
    bezel_vig.inputs["From Max"].default_value = 0.50
    bezel_vig.inputs["To Min"].default_value = 1.0
    bezel_vig.inputs["To Max"].default_value = 0.38
    nt.links.new(edge_max.outputs["Value"], bezel_vig.inputs["Value"])

    if atlas_path is not None and Path(atlas_path).is_file():
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = _load_image_datablock(Path(atlas_path), non_color=False)
        tex.extension = "EXTEND"
        cols = max(1, int(atlas_grid[0]))
        rows = max(1, int(atlas_grid[1]))
        n_tiles = cols * rows
        if n_tiles > 1:
            t_scale = nt.nodes.new("ShaderNodeMath")
            t_scale.operation = "MULTIPLY"
            nt.links.new(obj_info.outputs["Random"], t_scale.inputs[0])
            t_scale.inputs[1].default_value = float(n_tiles) - 1e-4

            t_idx = nt.nodes.new("ShaderNodeMath")
            t_idx.operation = "FLOOR"
            nt.links.new(t_scale.outputs["Value"], t_idx.inputs[0])

            col_mod = nt.nodes.new("ShaderNodeMath")
            col_mod.operation = "MODULO"
            nt.links.new(t_idx.outputs["Value"], col_mod.inputs[0])
            col_mod.inputs[1].default_value = float(cols)

            row_div = nt.nodes.new("ShaderNodeMath")
            row_div.operation = "DIVIDE"
            nt.links.new(t_idx.outputs["Value"], row_div.inputs[0])
            row_div.inputs[1].default_value = float(cols)

            row_idx = nt.nodes.new("ShaderNodeMath")
            row_idx.operation = "FLOOR"
            nt.links.new(row_div.outputs["Value"], row_idx.inputs[0])

            u_in = nt.nodes.new("ShaderNodeMapRange")
            u_in.clamp = True
            u_in.inputs["To Min"].default_value = 0.03
            u_in.inputs["To Max"].default_value = 0.97
            nt.links.new(sep_uv.outputs["X"], u_in.inputs["Value"])

            v_in = nt.nodes.new("ShaderNodeMapRange")
            v_in.clamp = True
            v_in.inputs["To Min"].default_value = 0.03
            v_in.inputs["To Max"].default_value = 0.97
            nt.links.new(sep_uv.outputs["Y"], v_in.inputs["Value"])

            u_sum = nt.nodes.new("ShaderNodeMath")
            u_sum.operation = "ADD"
            nt.links.new(u_in.outputs["Result"], u_sum.inputs[0])
            nt.links.new(col_mod.outputs["Value"], u_sum.inputs[1])

            v_sum = nt.nodes.new("ShaderNodeMath")
            v_sum.operation = "ADD"
            nt.links.new(v_in.outputs["Result"], v_sum.inputs[0])
            nt.links.new(row_idx.outputs["Value"], v_sum.inputs[1])

            u_out = nt.nodes.new("ShaderNodeMath")
            u_out.operation = "DIVIDE"
            nt.links.new(u_sum.outputs["Value"], u_out.inputs[0])
            u_out.inputs[1].default_value = float(cols)

            v_out = nt.nodes.new("ShaderNodeMath")
            v_out.operation = "DIVIDE"
            nt.links.new(v_sum.outputs["Value"], v_out.inputs[0])
            v_out.inputs[1].default_value = float(rows)

            comb = nt.nodes.new("ShaderNodeCombineXYZ")
            nt.links.new(u_out.outputs["Value"], comb.inputs["X"])
            nt.links.new(v_out.outputs["Value"], comb.inputs["Y"])
            nt.links.new(comb.outputs["Vector"], tex.inputs["Vector"])
        else:
            nt.links.new(tex_coord.outputs["UV"], tex.inputs["Vector"])
        panel_src: Any = tex.outputs["Color"]
    else:
        panel_src = hex_to_rgba(fallback_hex)

    lit_col = _mix_rgba(
        nt,
        "MIX",
        bezel_vig.outputs["Result"],
        (0.08, 0.06, 0.04, 1.0),
        panel_src,
    )
    base_in = get_socket(bsdf.inputs, "Base Color")
    if base_in is not None and lit_col is not None:
        nt.links.new(lit_col, base_in)
    em_in = get_socket(bsdf.inputs, "Emission Color")
    if em_in is not None and lit_col is not None:
        nt.links.new(lit_col, em_in)
    em_str = get_socket(bsdf.inputs, "Emission Strength")
    if em_str is not None:
        em_str.default_value = float(emission_strength)
    rough_in = get_socket(bsdf.inputs, "Roughness")
    if rough_in is not None:
        rough_in.default_value = max(0.0, min(1.0, float(roughness)))
    return mat
