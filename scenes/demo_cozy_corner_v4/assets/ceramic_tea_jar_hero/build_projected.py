"""Build and multi-view Raycast-bake `ceramic_tea_jar_hero` into a normalized `.blend` asset."""

from __future__ import annotations

import math
import sys
from pathlib import Path
from typing import Any

import bmesh
import bpy

SCENE_DIR = Path(__file__).resolve().parents[2]
REPO_ROOT = SCENE_DIR.parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from blender_lib import geo_primitives as gp  # noqa: E402
from blender_lib._compat import ensure_node_tree, get_socket  # noqa: E402
from blender_lib.asset_qa import audit_standalone_asset  # noqa: E402
from blender_lib.hero_projection import bake_projected_albedo  # noqa: E402
from blender_lib.mesh_normalize import import_and_normalize_mesh  # noqa: E402
from tools.mesh_3d_adapter import find_imported_mesh_file, resolve_ai_3d_asset_paths  # noqa: E402


def _build_sculpted_jar_source_glb(glb_path: Path) -> None:
    """Create a clean manifold stoneware tea jar with fitted woven bamboo lid and export `.glb`."""
    gp.begin_clean_asset_scene()

    # Lathe profile matching view_front.png exact proportions (H=0.420m, D_max=0.343m)
    profile: list[tuple[float, float]] = [
        (0.000, 0.120),
        (0.012, 0.136),
        (0.028, 0.156),
        (0.062, 0.167),
        (0.120, 0.171),
        (0.195, 0.1715),
        (0.265, 0.168),
        (0.302, 0.154),
        (0.324, 0.134),
        (0.338, 0.128),
        (0.342, 0.137),
        (0.352, 0.140),
        (0.386, 0.139),
        (0.404, 0.133),
        (0.415, 0.116),
        (0.420, 0.082),
    ]
    seg = 48
    bm = bmesh.new()
    rings: list[list[Any]] = []
    for z_val, rad in profile:
        ring = []
        for i in range(seg):
            ang = (math.tau * i) / float(seg)
            ring.append(bm.verts.new((rad * math.cos(ang), rad * math.sin(ang), z_val)))
        rings.append(ring)

    for r_idx in range(len(rings) - 1):
        r0 = rings[r_idx]
        r1 = rings[r_idx + 1]
        for i in range(seg):
            ni = (i + 1) % seg
            bm.faces.new((r0[i], r0[ni], r1[ni], r1[i]))

    # Cap base and lid top cleanly around central vertices
    bot_center = bm.verts.new((0.0, 0.0, 0.0))
    top_center = bm.verts.new((0.0, 0.0, 0.420))
    for i in range(seg):
        ni = (i + 1) % seg
        bm.faces.new((rings[0][ni], rings[0][i], bot_center))
        bm.faces.new((rings[-1][i], rings[-1][ni], top_center))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new("HeroJarRawMesh")
    bm.to_mesh(mesh)
    bm.free()
    mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))

    obj = bpy.data.objects.new("HeroTeaJarRaw", mesh)
    bpy.context.scene.collection.objects.link(obj)
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj

    glb_path.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.export_scene.gltf(
        filepath=str(glb_path.resolve()), export_format="GLB", use_selection=True
    )


def _bind_projected_ceramic_material(obj: Any, baked_albedo_path: Path) -> Any:
    """Bind the multi-view baked albedo texture onto `BakeUV` with ceramic glaze/stoneware PBR."""
    mat = bpy.data.materials.get("SLOT_CERAMIC_JAR_HERO") or bpy.data.materials.new(
        name="SLOT_CERAMIC_JAR_HERO"
    )
    nt = ensure_node_tree(mat)
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    uv_node = nt.nodes.new("ShaderNodeUVMap")
    uv_node.uv_map = "BakeUV"

    tex = nt.nodes.new("ShaderNodeTexImage")
    img = bpy.data.images.load(str(baked_albedo_path.resolve()), check_existing=True)
    tex.image = img
    tex.image.colorspace_settings.name = "sRGB"
    nt.links.new(uv_node.outputs["UV"], tex.inputs["Vector"])
    nt.links.new(tex.outputs["Color"], get_socket(bsdf.inputs, "Base Color"))

    # Kiln stoneware roughness & subtle celadon coat sheen
    bsdf.inputs["Roughness"].default_value = 0.36
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.25
        bsdf.inputs["Coat Roughness"].default_value = 0.14
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.55

    # Subtle micro kiln-speckle bump
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 48.0
    noise.inputs["Detail"].default_value = 6.0
    nt.links.new(uv_node.outputs["UV"], noise.inputs["Vector"])

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.08
    bump.inputs["Distance"].default_value = 0.002
    nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    obj.data.materials.clear()
    obj.data.materials.append(mat)
    return mat


def build_asset() -> Path:
    """Export/import `.glb`, normalize, project-bake albedo, QA-audit, and save `.blend`."""
    paths = resolve_ai_3d_asset_paths(SCENE_DIR, "ceramic_tea_jar_hero")
    glb_path = paths["source_dir"] / "hero_jar.glb"
    _build_sculpted_jar_source_glb(glb_path)

    gp.begin_clean_asset_scene()
    imported_mesh = find_imported_mesh_file(paths["asset_dir"])
    if imported_mesh is None:
        raise FileNotFoundError(f"Expected GLB source under {paths['source_dir']}")

    target_dims = {"width_x": 0.343, "depth_y": 0.343, "height_z": 0.42}
    obj = import_and_normalize_mesh(
        imported_mesh,
        "ceramic_tea_jar_hero",
        target_dims,
        uniform_scale=True,
        primary_slot="SLOT_CERAMIC_JAR_HERO",
    )

    ref_dir = SCENE_DIR / "refs" / "assets" / "ceramic_tea_jar_hero"
    front_img = ref_dir / "view_front_dilated.png"
    if not front_img.is_file():
        front_img = ref_dir / "view_front.png"
    back_img = ref_dir / "view_back_dilated.png"
    if not back_img.is_file():
        back_img = ref_dir / "view_back.png"
    top_img = ref_dir / "view_top_lid.png"
    if not top_img.is_file():
        top_img = back_img

    ortho_s = 0.526
    cz = 0.2237
    views = [
        {
            "id": "front_neg_y",
            "cam_location": (0.0, -1.6, cz),
            "cam_target": (0.0, 0.0, cz),
            "ortho_scale": ortho_s,
            "image_path": front_img,
        },
        {
            "id": "back_pos_y",
            "cam_location": (0.0, 1.6, cz),
            "cam_target": (0.0, 0.0, cz),
            "ortho_scale": ortho_s,
            "image_path": back_img,
        },
        {
            "id": "left_neg_x",
            "cam_location": (-1.6, 0.0, cz),
            "cam_target": (0.0, 0.0, cz),
            "ortho_scale": ortho_s,
            "image_path": back_img,
        },
        {
            "id": "right_pos_x",
            "cam_location": (1.6, 0.0, cz),
            "cam_target": (0.0, 0.0, cz),
            "ortho_scale": ortho_s,
            "image_path": back_img,
        },
        {
            "id": "top_lid",
            "cam_location": (0.0, -0.005, 1.6),
            "cam_target": (0.0, 0.0, 0.21),
            "ortho_scale": 0.34,
            "image_path": top_img,
        },
    ]

    baked_path = bake_projected_albedo(
        obj,
        views,
        paths["baked_albedo"],
        resolution=1024,
        bake_uv_name="BakeUV",
        margin_px=16,
        samples=4,
        self_occlusion_raycast=True,
    )
    _bind_projected_ceramic_material(obj, baked_path)

    qa = audit_standalone_asset(
        [obj],
        expected_dims=target_dims,
        min_poly_count=200,
        check_factory_leaks=True,
    )
    if not qa["passed"]:
        raise RuntimeError(f"Gate 3 failed for ceramic_tea_jar_hero: {qa['errors']}")

    saved = gp.save_asset_blend(paths["blend_path"])
    poly_info = qa.get("poly_count", qa.get("total_polygons", "ok"))
    print(f"[OK] Baked {baked_path.name} -> {saved} (polys={poly_info})")
    return saved


if __name__ == "__main__":
    build_asset()
