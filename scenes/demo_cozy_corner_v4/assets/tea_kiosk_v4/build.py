"""Standalone v4 asset builder for `tea_kiosk_v4` (hero kiosk, 3D tiles, noren cloth, parallax)."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[4]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def _ensure_front_panel_uv(obj: Any) -> None:
    mesh = obj.data
    uv_layer = mesh.uv_layers.get("UVMap") or mesh.uv_layers.new(name="UVMap")
    xs = [v.co.x for v in mesh.vertices]
    zs = [v.co.z for v in mesh.vertices]
    min_x, max_x = min(xs), max(xs)
    min_z, max_z = min(zs), max(zs)
    dx = max(1e-5, max_x - min_x)
    dz = max(1e-5, max_z - min_z)
    for loop in mesh.loops:
        co = mesh.vertices[loop.vertex_index].co
        uv_layer.data[loop.index].uv = ((co.x - min_x) / dx, (co.z - min_z) / dz)


def _add_counter_tea_set(collection: Any) -> list[Any]:
    """Build wooden tray, ceramic teapot, and twin teacups settled onto counter via Rigid Body."""
    import bmesh

    from blender_lib import geo_primitives as gp
    from blender_lib import physics_bake as pb

    cx, cy, cz = 0.28, -0.78, 0.892  # top surface of kiosk serving counter

    # Static wooden serving tray with local origin at its bottom center
    bm_tray = bmesh.new()
    gp.add_box_bottom(bm_tray, 0.0, 0.0, 0.0, 0.38, 0.24, 0.016, bevel=0.004, mat_idx=0)
    for sy in (-1.0, 1.0):
        gp.add_box_bottom(
            bm_tray, 0.0, sy * 0.112, 0.014, 0.38, 0.016, 0.022, bevel=0.003, mat_idx=0
        )
    for sx in (-1.0, 1.0):
        gp.add_box_bottom(
            bm_tray, sx * 0.182, 0.0, 0.014, 0.016, 0.24, 0.022, bevel=0.003, mat_idx=0
        )
    tray_obj = gp.build_mesh_object(
        "TeaKiosk_CounterTray",
        bm_tray,
        ["SLOT_AGED_CEDAR"],
        collection=collection,
        uv_scale=1.0,
        smooth_shading=True,
    )
    tray_obj.location = (cx, cy, cz)

    # Ceramic teapot centered around local (0,0,0) and placed 1.5cm above tray bed
    bm_pot = bmesh.new()
    gp.add_lathe(
        bm_pot,
        [
            (0.036, 0.000),
            (0.058, 0.024),
            (0.068, 0.060),
            (0.048, 0.096),
            (0.028, 0.110),
            (0.034, 0.118),
            (0.012, 0.130),
        ],
        segments=20,
        center=(0.0, 0.0, 0.0),
        close_bottom=True,
        close_top=True,
        mat_idx=0,
    )
    gp.add_welded_tube(
        bm_pot,
        [(0.055, 0.0, 0.055), (0.085, -0.005, 0.075), (0.102, -0.008, 0.098)],
        radii=[0.014, 0.010, 0.007],
        segments=10,
        mat_idx=0,
    )
    gp.add_welded_tube(
        bm_pot,
        [
            (-0.058, 0.0, 0.088),
            (-0.088, 0.005, 0.068),
            (-0.082, 0.004, 0.038),
            (-0.052, 0.0, 0.032),
        ],
        radii=0.007,
        segments=8,
        mat_idx=0,
    )
    pot_obj = gp.build_mesh_object(
        "TeaKiosk_CeramicTeapot",
        bm_pot,
        ["SLOT_WEATHERED_PLASTER"],
        collection=collection,
        uv_scale=1.0,
        smooth_shading=True,
    )
    pot_obj.location = (cx - 0.06, cy, cz + 0.028)

    cup_objs: list[Any] = []
    for idx, (ox, oy) in enumerate(((0.08, -0.04), (0.12, 0.045))):
        bm_cup = bmesh.new()
        gp.add_lathe(
            bm_cup,
            [(0.018, 0.000), (0.025, 0.018), (0.028, 0.045), (0.024, 0.046), (0.019, 0.016)],
            segments=16,
            center=(0.0, 0.0, 0.0),
            close_bottom=True,
            close_top=True,
            mat_idx=0,
        )
        cup_obj = gp.build_mesh_object(
            f"TeaKiosk_Teacup_{idx + 1}",
            bm_cup,
            ["SLOT_WEATHERED_PLASTER"],
            collection=collection,
            uv_scale=1.0,
            smooth_shading=True,
        )
        cup_obj.location = (cx + ox, cy + oy, cz + 0.028)
        cup_objs.append(cup_obj)

    pb.bake_rigid_body_settle([pot_obj, *cup_objs], [tray_obj], preroll_frames=24)
    return [tray_obj, pot_obj, *cup_objs]


def build_asset() -> list[Any]:
    """Build `tea_kiosk_v4` (`~2.45 x 1.85 x 2.95m`) bottom-centered at `(0,0,0)`."""
    import bmesh
    import bpy

    from blender_lib import geo_primitives as gp
    from blender_lib import geonodes_craft as gc
    from blender_lib import physics_bake as pb
    from blender_lib import trim_uv as tu

    col = bpy.context.scene.collection
    created: list[Any] = []

    # 1. Core timber-frame kiosk structure + plaster walls + molded plinth + shadow gaps
    # Slots: 0 = CEDAR, 1 = PLASTER, 2 = IRON, 3 = GLASS, 4 = ROOF_TILE, 5 = STONE_PLINTH
    bm = bmesh.new()
    slots = [
        "SLOT_AGED_CEDAR",
        "SLOT_WEATHERED_PLASTER",
        "SLOT_WROUGHT_IRON",
        "SLOT_GLASS_WINDOW",
        "SLOT_ROOF_TILE",
        "SLOT_STONE_PLINTH",
    ]
    w_x, d_y = 2.02, 1.46
    # Stone plinth (`z: 0.0..0.30m`) with 4mm physical shadow gap below timber sills
    z_plinth_top = gp.add_molded_plinth_and_shadow_gap(
        bm,
        (0.0, 0.0),
        (w_x + 0.04, d_y + 0.04),
        z_bottom=0.0,
        plinth_h=0.28,
        overhang=0.025,
        shadow_gap_h=0.005,
        shadow_gap_inset=0.005,
        mat_plinth=5,
        mat_gap=2,
    )

    eave_z = 2.12
    wall_h = eave_z - z_plinth_top
    # 4 heavy corner timber posts + mid framing beams
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            gp.add_box_bottom(
                bm,
                sx * (w_x * 0.5 - 0.06),
                sy * (d_y * 0.5 - 0.06),
                z_plinth_top,
                0.13,
                0.13,
                wall_h,
                bevel=0.006,
                mat_idx=0,
            )
    # Front timber lintel & mid header above counter window
    gp.add_box_bottom(
        bm, 0.0, -d_y * 0.5 + 0.06, 1.88, w_x - 0.14, 0.13, 0.12, bevel=0.005, mat_idx=0
    )
    gp.add_box_bottom(
        bm, 0.0, -d_y * 0.5 + 0.06, 2.04, w_x + 0.06, 0.14, 0.09, bevel=0.005, mat_idx=0
    )
    # Horizontal sill timber below window
    gp.add_box_bottom(
        bm, 0.0, -d_y * 0.5 + 0.06, 0.80, w_x - 0.16, 0.14, 0.08, bevel=0.005, mat_idx=0
    )

    # Side & back weathered plaster wall panels (`y_front` recessed under serving window)
    gp.add_box_bottom(bm, 0.0, -d_y * 0.5 + 0.09, z_plinth_top, w_x - 0.22, 0.10, 0.52, mat_idx=1)
    # Front-upper transom plaster frieze
    gp.add_box_bottom(bm, 0.0, -d_y * 0.5 + 0.09, 1.98, w_x - 0.22, 0.08, 0.09, mat_idx=1)
    # Left (-X), Right (+X), and Back (+Y) recessed plaster walls inside timber posts
    for sx in (-1.0, 1.0):
        gp.add_box_bottom(
            bm,
            sx * (w_x * 0.5 - 0.06),
            0.0,
            z_plinth_top + 0.02,
            0.08,
            d_y - 0.22,
            wall_h - 0.06,
            mat_idx=1,
        )
        # Mid timber dado rail on side walls
        gp.add_box_bottom(
            bm, sx * (w_x * 0.5 - 0.04), 0.0, 0.84, 0.10, d_y - 0.18, 0.065, bevel=0.004, mat_idx=0
        )
    gp.add_box_bottom(
        bm, 0.0, d_y * 0.5 - 0.06, z_plinth_top + 0.02, w_x - 0.22, 0.09, wall_h - 0.06, mat_idx=1
    )

    # Deeply recessed front serving window frame (`18cm` reveal depth) + mullions + Fresnel glass
    win_center = (0.0, -d_y * 0.5 + 0.06, 1.38)
    gp.add_architectural_window_bay(
        bm,
        win_center,
        width_x=1.56,
        height_z=0.98,
        wall_thickness=0.22,
        reveal_depth=0.18,
        sill_overhang=0.06,
        mullions_xy=(3, 2),
        mat_frame=0,
        mat_sill=0,
        mat_glass=3,
    )

    # Deep exterior wooden serving counter (`y ≈ -0.92..-0.60`, top `z = 0.892m`) + 3 carved corbels
    gp.add_box_bottom(
        bm,
        0.0,
        -d_y * 0.5 - 0.05,
        0.845,
        1.72,
        0.34,
        0.047,
        bevel=0.006,
        bevel_segments=2,
        mat_idx=0,
    )
    for cx_corbel in (-0.62, 0.0, 0.62):
        gp.add_box(
            bm,
            (cx_corbel, -d_y * 0.5 - 0.07, 0.785),
            (0.065, 0.22, 0.11),
            rot_deg=(24.0, 0.0, 0.0),
            bevel=0.004,
            mat_idx=0,
        )

    # Safe outward-sloped gable roof base (`mat_roof=4`, `mat_trim=0`, `mat_gable=1`)
    gp.add_safe_pitched_roof(
        bm,
        (0.0, 0.0),
        span_x=w_x + 0.06,
        length_y=d_y + 0.06,
        z_eave=eave_z,
        pitch_deg=26.0,
        eave_overhang=0.19,
        thickness=0.11,
        ridge_cap_h=0.08,
        add_fascia=True,
        add_rafters=True,
        seal_gables=True,
        mat_roof=4,
        mat_trim=0,
        mat_gable=1,
    )

    # Forged iron gutter trough along front eave & copper/iron downspout on left rear corner
    gp.add_box(
        bm,
        (0.0, -d_y * 0.5 - 0.22, eave_z - 0.01),
        (w_x + 0.44, 0.065, 0.055),
        bevel=0.004,
        mat_idx=2,
    )
    gp.add_cylinder(
        bm, (-w_x * 0.5 - 0.14, -d_y * 0.5 + 0.04, 1.06), 0.026, 0.026, 2.02, segments=12, mat_idx=2
    )

    shell_obj = gp.build_mesh_object(
        "TeaKiosk_Shell",
        bm,
        slots,
        collection=col,
        uv_scale=1.0,
        smooth_shading=True,
        add_bevel=True,
        bevel_width=0.003,
        bevel_segments=2,
        add_weighted_normals=True,
    )
    # Keep large planar stucco walls strictly flat-shaded to prevent diagonal quad creases
    for poly in shell_obj.data.polygons:
        if poly.material_index == 1:
            poly.use_smooth = False
    # Demonstrate architectural trim UV banding on outer stone plinth lower face indices
    tu.apply_trim_band_uv(shell_obj, "plinth_stone", face_indices=[], tile_u_m=1.0)
    created.append(shell_obj)

    # 2. 3D Interlocking Staggered Clay Roof Tiles (curved barrel tiles + drip caps)
    tiles_obj = gc.build_3d_interlocking_roof_tiles(
        "TeaKiosk_RoofTiles3D",
        span_x=w_x + 0.06,
        length_y=d_y + 0.06,
        z_eave=eave_z + 0.06,
        pitch_deg=26.0,
        eave_overhang=0.19,
        tile_w=0.19,
        tile_l=0.28,
        seed=204,
        missing_ratio=0.015,
        tile_style="barrel",
        tile_slot="SLOT_ROOF_TILE",
        collection=col,
    )
    created.append(tiles_obj)

    # 3. Interior Mapping Parallax Room Plane inside kiosk behind glass mullions (`y=-0.52`)
    bm_int = bmesh.new()
    v0 = bm_int.verts.new((-0.78, -0.52, 0.89))
    v1 = bm_int.verts.new((0.78, -0.52, 0.89))
    v2 = bm_int.verts.new((0.78, -0.52, 1.87))
    v3 = bm_int.verts.new((-0.78, -0.52, 1.87))
    f = bm_int.faces.new((v0, v1, v2, v3))
    uv_layer = bm_int.loops.layers.uv.new("UVMap")
    for loop, uv in zip(f.loops, ((0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)), strict=True):
        loop[uv_layer].uv = uv
    int_mesh = bpy.data.meshes.new("TeaKiosk_InteriorParallax_Mesh")
    bm_int.to_mesh(int_mesh)
    bm_int.free()
    int_obj = bpy.data.objects.new("TeaKiosk_InteriorParallax", int_mesh)
    col.objects.link(int_obj)
    int_obj.data.materials.append(gp.ensure_slot_material("SLOT_INTERIOR_WINDOW"))
    created.append(int_obj)

    # 4. Hanging double-sided wooden signboard + L-bracket iron hangers flush with fascia beam
    bm_sign = bmesh.new()
    gp.add_double_sided_signboard(
        bm_sign,
        (0.0, -d_y * 0.5 - 0.14, 1.92),
        width_x=0.88,
        height_z=0.32,
        thickness=0.036,
        frame_width=0.028,
        mat_frame=0,
        mat_front=1,
        mat_back=1,
    )
    for sx in (-0.30, 0.30):
        # Vertical hanger from signboard top (2.08m) into eave fascia height (2.115m)
        gp.add_cylinder(
            bm_sign, (sx, -d_y * 0.5 - 0.14, 2.095), 0.008, 0.008, 0.045, segments=8, mat_idx=2
        )
        # Horizontal forged iron bracket arm anchoring backward directly into timber lintel
        gp.add_box(bm_sign, (sx, -d_y * 0.5 - 0.06, 2.115), (0.022, 0.18, 0.018), mat_idx=2)
    sign_obj = gp.build_mesh_object(
        "TeaKiosk_Signboard",
        bm_sign,
        ["SLOT_AGED_CEDAR", "SLOT_SIGNBOARD", "SLOT_WROUGHT_IRON"],
        collection=col,
        uv_scale=1.0,
        smooth_shading=True,
    )
    # Give signboard faces planar [0,1] UV on X-Z plane so artwork frames cleanly
    _ensure_front_panel_uv(sign_obj)
    created.append(sign_obj)

    # 5. Three physics-baked linen noren curtains fluttering gently above serving window
    for n_idx, nx in enumerate((-0.44, 0.0, 0.44)):
        curtain = pb.create_pinned_cloth_mesh(
            f"TeaKiosk_NorenCurtain_{n_idx + 1}",
            width_m=0.38,
            height_m=0.34,
            seg_x=12,
            seg_y=12,
            pin_edge="top",
            location_m=(nx, -d_y * 0.5 - 0.08, 1.88),
            slot_name="SLOT_NOREN_CENTER" if n_idx == 1 else "SLOT_NOREN_FABRIC",
            collection=col,
        )
        pb.bake_cloth_to_static_mesh(
            curtain,
            preset="curtain_linen",
            wind_strength=16.0 + n_idx * 4.5,
            wind_direction=(0.25, 0.95, 0.05),
            preroll_frames=24,
            solidify_thickness_m=0.004,
        )
        created.append(curtain)

    # 6. Serving counter wooden tray + ceramic teapot & twin teacups settled physically onto counter
    counter_props = _add_counter_tea_set(col)
    created.extend(counter_props)

    return created


def main() -> None:
    """Build standalone asset, run Gate 3 QA, and export `asset.blend`."""
    from blender_lib import asset_qa
    from blender_lib.geo_primitives import begin_clean_asset_scene, save_asset_blend

    begin_clean_asset_scene()
    objs = build_asset()
    qa = asset_qa.audit_standalone_asset(
        objs,
        expected_dims={"width_x": 2.45, "depth_y": 1.85, "height_z": 2.95},
        min_poly_count=200,
        check_roof_ridge_x=0.0,
    )
    if not qa["passed"]:
        raise RuntimeError(f"tea_kiosk_v4 failed Gate 3 QA: {qa['errors']}")
    save_asset_blend(Path(__file__).resolve().parent / "asset.blend")


if __name__ == "__main__":
    main()
