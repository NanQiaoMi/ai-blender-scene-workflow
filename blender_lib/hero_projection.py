"""Progressive multi-view camera projection baking with Blender 5.1 `ShaderNodeRaycast`."""

from __future__ import annotations

import contextlib
import math
from collections.abc import Sequence
from pathlib import Path
from typing import TYPE_CHECKING, Any

import numpy as np

from blender_lib._compat import ensure_node_tree, get_socket

if TYPE_CHECKING:
    from PIL import Image

# ---------------------------------------------------------------------------
# Pure-Python image dilation, repaint masking & camera pose helpers
# ---------------------------------------------------------------------------


def dilate_foreground_rgba(
    image: Image.Image,
    alpha_mask: Image.Image | None = None,
    *,
    erode_px: int = 1,
    dilate_px: int = 16,
) -> Image.Image:
    """Strip AI silhouette border halos and bleed foreground RGB outward by `dilate_px`.

    1. Extracts binary/soft foreground mask from `alpha_mask` or `image`'s Alpha channel.
    2. Erodes `erode_px` to eliminate 1-2px background gray fringes on rendered sprites.
    3. Iteratively expands foreground RGB values outward into transparent regions (`dilate_px`
       steps) while keeping the sharp eroded Alpha channel intact.
    """
    if erode_px < 0:
        raise ValueError("`erode_px` must be >= 0")
    if dilate_px < 0:
        raise ValueError("`dilate_px` must be >= 0")

    from PIL import Image, ImageFilter

    rgba = image.convert("RGBA")
    rgb = np.asarray(rgba, dtype=np.float32)[..., :3].copy()

    if alpha_mask is not None:
        a_img = alpha_mask.convert("L").resize(rgba.size, Image.Resampling.BILINEAR)
    elif image.mode == "RGBA":
        a_img = rgba.split()[3]
    else:
        a_img = Image.new("L", rgba.size, 255)

    if erode_px > 0:
        a_img = a_img.filter(ImageFilter.MinFilter(size=2 * int(erode_px) + 1))

    alpha_u8 = np.asarray(a_img, dtype=np.uint8)
    valid = alpha_u8 >= 128

    if dilate_px > 0 and np.any(valid) and not np.all(valid):
        h, w = valid.shape
        for _ in range(int(dilate_px)):
            if np.all(valid):
                break
            pad_v = np.pad(valid, 1, mode="constant", constant_values=False)
            pad_rgb = np.pad(rgb, ((1, 1), (1, 1), (0, 0)), mode="constant", constant_values=0.0)

            acc_rgb = np.zeros((h, w, 3), dtype=np.float32)
            acc_cnt = np.zeros((h, w), dtype=np.float32)
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    if dy == 0 and dx == 0:
                        continue
                    ys = slice(1 + dy, 1 + dy + h)
                    xs = slice(1 + dx, 1 + dx + w)
                    nbr_v = pad_v[ys, xs].astype(np.float32)
                    acc_cnt += nbr_v
                    acc_rgb += pad_rgb[ys, xs] * nbr_v[..., None]

            grow = (~valid) & (acc_cnt > 0.0)
            if not np.any(grow):
                break
            rgb[grow] = acc_rgb[grow] / acc_cnt[grow][..., None]
            valid[grow] = True

    out_rgb = np.clip(np.round(rgb), 0.0, 255.0).astype(np.uint8)
    out = np.dstack([out_rgb, alpha_u8])
    return Image.fromarray(out, mode="RGBA")


def compute_unpainted_mask(
    partial_render_rgba: Image.Image,
    *,
    alpha_threshold: int = 12,
) -> Image.Image:
    """Build an OpenAI `images.edit(mask=...)` RGBA mask marking unpainted pixels editable.

    Pixels already painted (`alpha >= alpha_threshold`) become `alpha=255` (locked), while
    unpainted areas (`alpha < alpha_threshold`) become `alpha=0` (transparent -> editable).
    """
    from PIL import Image

    rgba = partial_render_rgba.convert("RGBA")
    src_alpha = np.asarray(rgba, dtype=np.uint8)[..., 3]
    out_alpha = np.where(src_alpha >= int(alpha_threshold), 255, 0).astype(np.uint8)
    out = np.zeros((rgba.height, rgba.width, 4), dtype=np.uint8)
    out[..., 3] = out_alpha
    return Image.fromarray(out, mode="RGBA")


def compute_projection_view_poses(
    bbox_min: Sequence[float],
    bbox_max: Sequence[float],
    *,
    num_azimuth: int = 6,
    elevation_deg: float = 18.0,
    include_top: bool = True,
    lens_mm: float = 50.0,
    margin: float = 1.35,
) -> list[dict[str, Any]]:
    """Compute balanced azimuth + optional top camera poses around an asset bounding box."""
    if num_azimuth < 3:
        raise ValueError("`num_azimuth` must be >= 3")

    cx = 0.5 * (float(bbox_min[0]) + float(bbox_max[0]))
    cy = 0.5 * (float(bbox_min[1]) + float(bbox_max[1]))
    cz = 0.5 * (float(bbox_min[2]) + float(bbox_max[2]))
    dx = max(0.05, float(bbox_max[0]) - float(bbox_min[0]))
    dy = max(0.05, float(bbox_max[1]) - float(bbox_min[1]))
    dz = max(0.05, float(bbox_max[2]) - float(bbox_min[2]))
    radius = 0.5 * math.sqrt(dx * dx + dy * dy + dz * dz)

    half_fov = math.atan(18.0 / max(10.0, float(lens_mm)))
    dist = (radius * float(margin)) / max(1e-3, math.sin(half_fov))
    elev = math.radians(elevation_deg)

    poses: list[dict[str, Any]] = []
    # Start at -90 deg (-Y front) so view_00 aligns with Blender canonical front
    base_az = -math.pi * 0.5
    for idx in range(num_azimuth):
        az = base_az + (math.tau * idx) / float(num_azimuth)
        horiz = dist * math.cos(elev)
        lx = cx + horiz * math.cos(az)
        ly = cy + horiz * math.sin(az)
        lz = cz + dist * math.sin(elev)
        poses.append(
            {
                "id": f"proj_view_{idx:02d}",
                "cam_location": (round(lx, 4), round(ly, 4), round(lz, 4)),
                "cam_target": (round(cx, 4), round(cy, 4), round(cz, 4)),
                "lens_mm": float(lens_mm),
            }
        )

    if include_top:
        poses.append(
            {
                "id": "proj_view_top",
                "cam_location": (round(cx, 4), round(cy - 0.05, 4), round(cz + dist, 4)),
                "cam_target": (round(cx, 4), round(cy, 4), round(cz, 4)),
                "lens_mm": float(lens_mm),
            }
        )
    return poses


# ---------------------------------------------------------------------------
# Blender 5.1 BakeUV, ShaderNodeRaycast multi-view projection & Cycles Bake
# ---------------------------------------------------------------------------


def _pack_box_atlas_bake_uv(mesh: Any, uv_name: str) -> None:
    """Headless fallback packing 6 directional projections into non-overlapping `[0,1]` tiles."""
    import bmesh

    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.normal_update()
    uv_layer = bm.loops.layers.uv.get(uv_name) or bm.loops.layers.uv.new(uv_name)

    xs = [v.co.x for v in bm.verts] or [0.0]
    ys = [v.co.y for v in bm.verts] or [0.0]
    zs = [v.co.z for v in bm.verts] or [0.0]
    min_x, max_x = min(xs), max(xs)
    min_y, max_y = min(ys), max(ys)
    min_z, max_z = min(zs), max(zs)
    span_x = max(1e-4, max_x - min_x)
    span_y = max(1e-4, max_y - min_y)
    span_z = max(1e-4, max_z - min_z)

    # 3x2 non-overlapping grid regions inside [0.02..0.98]
    pad = 0.02
    cw = (1.0 - 4.0 * pad) / 3.0
    ch = (1.0 - 3.0 * pad) / 2.0

    for face in bm.faces:
        n = face.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        if az >= ax and az >= ay:
            col_i, row_i = (0, 0) if n.z >= 0 else (1, 0)
            proj = "XY"
        elif ax >= ay:
            col_i, row_i = (2, 0) if n.x >= 0 else (0, 1)
            proj = "YZ"
        else:
            col_i, row_i = (1, 1) if n.y >= 0 else (2, 1)
            proj = "XZ"

        u0 = pad + col_i * (cw + pad)
        v0 = pad + row_i * (ch + pad)
        for loop in face.loops:
            co = loop.vert.co
            if proj == "XY":
                lu = (co.x - min_x) / span_x
                lv = (co.y - min_y) / span_y
            elif proj == "YZ":
                lu = (co.y - min_y) / span_y
                lv = (co.z - min_z) / span_z
            else:
                lu = (co.x - min_x) / span_x
                lv = (co.z - min_z) / span_z
            loop[uv_layer].uv = (u0 + lu * cw, v0 + lv * ch)

    bm.to_mesh(mesh)
    bm.free()
    mesh.update()


def ensure_bake_uv_layer(
    obj: Any,
    *,
    uv_name: str = "BakeUV",
    angle_limit_deg: float = 66.0,
    island_margin: float = 0.02,
) -> str:
    """Create or select non-overlapping `[0, 1]` `BakeUV` without disturbing `UVMap`."""
    import bpy

    if getattr(obj, "type", None) != "MESH":
        raise TypeError("`obj` must be a Blender MESH object.")

    mesh = obj.data
    uv_layer = mesh.uv_layers.get(uv_name)
    if uv_layer is None:
        uv_layer = mesh.uv_layers.new(name=uv_name)
    mesh.uv_layers.active = uv_layer
    uv_layer.active_render = False

    if len(mesh.polygons) == 0:
        return uv_name

    # Try Smart UV Project when context permits; always fall back safely in bare headless mode.
    try:
        bpy.context.view_layer.objects.active = obj
        obj.select_set(True)
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.smart_project(
            angle_limit=math.radians(angle_limit_deg),
            island_margin=island_margin,
        )
        bpy.ops.object.mode_set(mode="OBJECT")
    except Exception:  # noqa: BLE001
        if getattr(bpy.context, "mode", "OBJECT") != "OBJECT":
            with contextlib.suppress(Exception):
                bpy.ops.object.mode_set(mode="OBJECT")
        _pack_box_atlas_bake_uv(mesh, uv_name)

    return uv_name


def _cam_basis(
    cam_loc: Sequence[float],
    cam_target: Sequence[float],
) -> tuple[
    tuple[float, float, float],
    tuple[float, float, float],
    tuple[float, float, float],
]:
    from mathutils import Vector

    fwd = (Vector(cam_target) - Vector(cam_loc)).normalized()
    world_up = Vector((0.0, 0.0, 1.0))
    if abs(fwd.dot(world_up)) > 0.99:
        world_up = Vector((0.0, 1.0, 0.0))
    right = fwd.cross(world_up).normalized()
    up = right.cross(fwd).normalized()
    return (
        (float(right.x), float(right.y), float(right.z)),
        (float(up.x), float(up.y), float(up.z)),
        (float(fwd.x), float(fwd.y), float(fwd.z)),
    )


def build_multi_view_projection_material(
    name: str,
    views: Sequence[dict[str, Any]],
    *,
    self_occlusion_raycast: bool = True,
    angle_power: float = 4.0,
) -> Any:
    """Build a Cycles projection shader blending N views with Blender 5.1 Raycast visibility."""
    import bpy

    if not views:
        raise ValueError("`views` must contain at least one camera projection specification.")

    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name=name)
    nt = ensure_node_tree(mat)
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    geom = nt.nodes.new("ShaderNodeNewGeometry")
    pos_out = geom.outputs["Position"]
    nrm_out = geom.outputs["Normal"]

    # Offset raycast origin outward 2mm along normal to avoid self-intersection on origin face
    nrm_offset = nt.nodes.new("ShaderNodeVectorMath")
    nrm_offset.operation = "SCALE"
    nrm_offset.inputs["Scale"].default_value = 0.002
    nt.links.new(nrm_out, nrm_offset.inputs[0])

    ray_origin = nt.nodes.new("ShaderNodeVectorMath")
    ray_origin.operation = "ADD"
    nt.links.new(pos_out, ray_origin.inputs[0])
    nt.links.new(nrm_offset.outputs["Vector"], ray_origin.inputs[1])

    rgb_sum: Any | None = None
    weight_sum: Any | None = None

    for view in views:
        img_path = Path(view["image_path"]).resolve()
        if not img_path.is_file():
            raise FileNotFoundError(f"Projection view image not found: {img_path}")
        cam_loc = tuple(float(v) for v in view["cam_location"])
        cam_tgt = tuple(float(v) for v in view["cam_target"])
        right, up, fwd = _cam_basis(cam_loc, cam_tgt)

        delta = nt.nodes.new("ShaderNodeVectorMath")
        delta.operation = "SUBTRACT"
        nt.links.new(pos_out, delta.inputs[0])
        delta.inputs[1].default_value = cam_loc

        x_dot = nt.nodes.new("ShaderNodeVectorMath")
        x_dot.operation = "DOT_PRODUCT"
        nt.links.new(delta.outputs["Vector"], x_dot.inputs[0])
        x_dot.inputs[1].default_value = right

        y_dot = nt.nodes.new("ShaderNodeVectorMath")
        y_dot.operation = "DOT_PRODUCT"
        nt.links.new(delta.outputs["Vector"], y_dot.inputs[0])
        y_dot.inputs[1].default_value = up

        z_dot = nt.nodes.new("ShaderNodeVectorMath")
        z_dot.operation = "DOT_PRODUCT"
        nt.links.new(delta.outputs["Vector"], z_dot.inputs[0])
        z_dot.inputs[1].default_value = fwd

        ortho_scale = view.get("ortho_scale")
        if ortho_scale is not None:
            denom_val = float(ortho_scale)
            denom_sock = None
        else:
            lens_mm = float(view.get("lens_mm", 50.0))
            width_factor = 36.0 / max(10.0, lens_mm)
            z_safe = nt.nodes.new("ShaderNodeMath")
            z_safe.operation = "MAXIMUM"
            nt.links.new(z_dot.outputs["Value"], z_safe.inputs[0])
            z_safe.inputs[1].default_value = 1e-4

            denom_node = nt.nodes.new("ShaderNodeMath")
            denom_node.operation = "MULTIPLY"
            nt.links.new(z_safe.outputs["Value"], denom_node.inputs[0])
            denom_node.inputs[1].default_value = width_factor
            denom_val = 1.0
            denom_sock = denom_node.outputs["Value"]

        def _proj_coord(dot_out: Any, _ds: Any = denom_sock, _dv: float = denom_val) -> Any:
            div = nt.nodes.new("ShaderNodeMath")
            div.operation = "DIVIDE"
            nt.links.new(dot_out, div.inputs[0])
            if _ds is not None:
                nt.links.new(_ds, div.inputs[1])
            else:
                div.inputs[1].default_value = _dv

            add_half = nt.nodes.new("ShaderNodeMath")
            add_half.operation = "ADD"
            nt.links.new(div.outputs["Value"], add_half.inputs[0])
            add_half.inputs[1].default_value = 0.5
            return add_half.outputs["Value"]

        u_out = _proj_coord(x_dot.outputs["Value"])
        v_out = _proj_coord(y_dot.outputs["Value"])

        comb_uv = nt.nodes.new("ShaderNodeCombineXYZ")
        nt.links.new(u_out, comb_uv.inputs["X"])
        nt.links.new(v_out, comb_uv.inputs["Y"])

        tex = nt.nodes.new("ShaderNodeTexImage")
        img_db = next(
            (im for im in bpy.data.images if getattr(im, "filepath", "") == str(img_path)), None
        )
        if img_db is None:
            img_db = bpy.data.images.load(str(img_path))
        tex.image = img_db
        tex.extension = "CLIP"
        nt.links.new(comb_uv.outputs["Vector"], tex.inputs["Vector"])

        # Direction & distance from surface point toward projection camera
        to_cam = nt.nodes.new("ShaderNodeVectorMath")
        to_cam.operation = "SUBTRACT"
        to_cam.inputs[0].default_value = cam_loc
        nt.links.new(pos_out, to_cam.inputs[1])

        dist_cam = nt.nodes.new("ShaderNodeVectorMath")
        dist_cam.operation = "LENGTH"
        nt.links.new(to_cam.outputs["Vector"], dist_cam.inputs[0])

        dir_cam = nt.nodes.new("ShaderNodeVectorMath")
        dir_cam.operation = "NORMALIZE"
        nt.links.new(to_cam.outputs["Vector"], dir_cam.inputs[0])

        facing_dot = nt.nodes.new("ShaderNodeVectorMath")
        facing_dot.operation = "DOT_PRODUCT"
        nt.links.new(nrm_out, facing_dot.inputs[0])
        nt.links.new(dir_cam.outputs["Vector"], facing_dot.inputs[1])

        facing_pos = nt.nodes.new("ShaderNodeMath")
        facing_pos.operation = "MAXIMUM"
        nt.links.new(facing_dot.outputs["Value"], facing_pos.inputs[0])
        facing_pos.inputs[1].default_value = 0.0

        facing_pow = nt.nodes.new("ShaderNodeMath")
        facing_pow.operation = "POWER"
        nt.links.new(facing_pos.outputs["Value"], facing_pow.inputs[0])
        facing_pow.inputs[1].default_value = max(1.0, float(angle_power))

        cur_w: Any = facing_pow.outputs["Value"]

        # Gate to pixels in front of camera and inside [0, 1] x [0, 1] UV frame
        for val_sock, lo, hi in ((u_out, 0.0, 1.0), (v_out, 0.0, 1.0)):
            ge0 = nt.nodes.new("ShaderNodeMath")
            ge0.operation = "GREATER_THAN"
            nt.links.new(val_sock, ge0.inputs[0])
            ge0.inputs[1].default_value = lo

            le1 = nt.nodes.new("ShaderNodeMath")
            le1.operation = "LESS_THAN"
            nt.links.new(val_sock, le1.inputs[0])
            le1.inputs[1].default_value = hi

            gate = nt.nodes.new("ShaderNodeMath")
            gate.operation = "MULTIPLY"
            nt.links.new(ge0.outputs["Value"], gate.inputs[0])
            nt.links.new(le1.outputs["Value"], gate.inputs[1])

            mul_w = nt.nodes.new("ShaderNodeMath")
            mul_w.operation = "MULTIPLY"
            nt.links.new(cur_w, mul_w.inputs[0])
            nt.links.new(gate.outputs["Value"], mul_w.inputs[1])
            cur_w = mul_w.outputs["Value"]

        # Self-occlusion raycast against local mesh via Blender 5.1 ShaderNodeRaycast
        if self_occlusion_raycast:
            ray_len = nt.nodes.new("ShaderNodeMath")
            ray_len.operation = "SUBTRACT"
            nt.links.new(dist_cam.outputs["Value"], ray_len.inputs[0])
            ray_len.inputs[1].default_value = 0.015

            ray_len_safe = nt.nodes.new("ShaderNodeMath")
            ray_len_safe.operation = "MAXIMUM"
            nt.links.new(ray_len.outputs["Value"], ray_len_safe.inputs[0])
            ray_len_safe.inputs[1].default_value = 0.0

            rc = nt.nodes.new("ShaderNodeRaycast")
            rc.only_local = True
            nt.links.new(ray_origin.outputs["Vector"], rc.inputs["Position"])
            nt.links.new(dir_cam.outputs["Vector"], rc.inputs["Direction"])
            nt.links.new(ray_len_safe.outputs["Value"], rc.inputs["Length"])

            vis = nt.nodes.new("ShaderNodeMath")
            vis.operation = "SUBTRACT"
            vis.inputs[0].default_value = 1.0
            nt.links.new(rc.outputs["Is Hit"], vis.inputs[1])

            mul_vis = nt.nodes.new("ShaderNodeMath")
            mul_vis.operation = "MULTIPLY"
            nt.links.new(cur_w, mul_vis.inputs[0])
            nt.links.new(vis.outputs["Value"], mul_vis.inputs[1])
            cur_w = mul_vis.outputs["Value"]

        weighted_col = nt.nodes.new("ShaderNodeVectorMath")
        weighted_col.operation = "SCALE"
        nt.links.new(tex.outputs["Color"], weighted_col.inputs[0])
        nt.links.new(cur_w, weighted_col.inputs["Scale"])

        if rgb_sum is None:
            rgb_sum = weighted_col.outputs["Vector"]
            weight_sum = cur_w
        else:
            add_c = nt.nodes.new("ShaderNodeVectorMath")
            add_c.operation = "ADD"
            nt.links.new(rgb_sum, add_c.inputs[0])
            nt.links.new(weighted_col.outputs["Vector"], add_c.inputs[1])
            rgb_sum = add_c.outputs["Vector"]

            add_w = nt.nodes.new("ShaderNodeMath")
            add_w.operation = "ADD"
            nt.links.new(weight_sum, add_w.inputs[0])
            nt.links.new(cur_w, add_w.inputs[1])
            weight_sum = add_w.outputs["Value"]

    w_safe = nt.nodes.new("ShaderNodeMath")
    w_safe.operation = "MAXIMUM"
    nt.links.new(weight_sum, w_safe.inputs[0])
    w_safe.inputs[1].default_value = 1e-4

    inv_w = nt.nodes.new("ShaderNodeMath")
    inv_w.operation = "DIVIDE"
    inv_w.inputs[0].default_value = 1.0
    nt.links.new(w_safe.outputs["Value"], inv_w.inputs[1])

    norm_col = nt.nodes.new("ShaderNodeVectorMath")
    norm_col.operation = "SCALE"
    nt.links.new(rgb_sum, norm_col.inputs[0])
    nt.links.new(inv_w.outputs["Value"], norm_col.inputs["Scale"])

    nt.links.new(norm_col.outputs["Vector"], get_socket(bsdf.inputs, "Base Color"))
    return mat


def bake_projected_albedo(
    obj: Any,
    views: Sequence[dict[str, Any]],
    output_path: Path,
    *,
    resolution: int = 2048,
    bake_uv_name: str = "BakeUV",
    margin_px: int = 16,
    samples: int = 16,
    self_occlusion_raycast: bool = True,
) -> Path:
    """Bake blended multi-view projection into a single unique PNG (capped <= 2K for 8GB VRAM)."""
    import bpy

    if getattr(obj, "type", None) != "MESH":
        raise TypeError("`obj` must be a Blender MESH object.")
    eff_res = min(2048, max(64, int(resolution)))
    ensure_bake_uv_layer(obj, uv_name=bake_uv_name)

    proj_mat = build_multi_view_projection_material(
        f"__ProjBake_{obj.name}",
        views,
        self_occlusion_raycast=self_occlusion_raycast,
    )
    nt = proj_mat.node_tree
    bake_img = bpy.data.images.new(
        f"{obj.name}_ProjectedAlbedo", width=eff_res, height=eff_res, alpha=False
    )
    uv_node = nt.nodes.new("ShaderNodeUVMap")
    uv_node.uv_map = bake_uv_name
    target_node = nt.nodes.new("ShaderNodeTexImage")
    target_node.image = bake_img
    nt.links.new(uv_node.outputs["UV"], target_node.inputs["Vector"])
    nt.nodes.active = target_node

    orig_mats = list(obj.data.materials)
    scene = bpy.context.scene
    prev_engine = scene.render.engine
    prev_samples = getattr(scene.cycles, "samples", 16)
    try:
        obj.data.materials.clear()
        obj.data.materials.append(proj_mat)
        scene.render.engine = "CYCLES"
        scene.cycles.samples = int(samples)
        scene.cycles.bake_type = "DIFFUSE"
        scene.render.bake.use_pass_direct = False
        scene.render.bake.use_pass_indirect = False
        scene.render.bake.use_pass_color = True
        scene.render.bake.margin = int(margin_px)

        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.bake(type="DIFFUSE", pass_filter={"COLOR"}, margin=int(margin_px))

        output_path.parent.mkdir(parents=True, exist_ok=True)
        bake_img.filepath_raw = str(output_path.resolve())
        bake_img.file_format = "PNG"
        bake_img.save()
    finally:
        obj.data.materials.clear()
        for m in orig_mats:
            obj.data.materials.append(m)
        scene.render.engine = prev_engine
        if hasattr(scene.cycles, "samples"):
            scene.cycles.samples = prev_samples

    return output_path
