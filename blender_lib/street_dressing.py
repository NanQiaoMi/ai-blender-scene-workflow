"""Instanced urban street-life dressing: lamps, tree grates, vending kiosks, bikes, and markings.

Eliminates empty bare asphalt/sidewalk slabs across large street districts by deterministically
distributing articulated street furniture along curbs with collision-free spacing and shared-mesh
instancing.
"""

from __future__ import annotations

import math
import random
from collections.abc import Sequence
from typing import Any

from blender_lib import env_details
from blender_lib import geo_primitives as gp

# ---------------------------------------------------------------------------
# Pure-Python street planning helpers (unit-testable offline without bpy)
# ---------------------------------------------------------------------------


def _in_clear_zones(
    x: float, y: float, clear_zones: Sequence[tuple[float, float, float, float]]
) -> bool:
    return any(z[0] <= x <= z[1] and z[2] <= y <= z[3] for z in clear_zones)


def plan_street_furniture_along_curbs(
    curb_segments: Sequence[tuple[float, ...]],
    *,
    lamp_spacing_m: float = 11.0,
    tree_spacing_m: float = 9.5,
    prop_spacing_m: float = 8.0,
    min_clearance_m: float = 1.35,
    clear_zones: Sequence[tuple[float, float, float, float]] = (),
    seed: int = 42,
) -> dict[str, list[dict[str, Any]]]:
    """Plan non-overlapping street lamps, tree grates, kiosks, bikes, guardrails, and drains."""
    rng = random.Random(int(seed))
    plan: dict[str, list[dict[str, Any]]] = {
        "lamps": [],
        "tree_grates": [],
        "vending_kiosks": [],
        "bicycles": [],
        "guardrails": [],
        "bollards": [],
        "storm_drains": [],
    }
    occupied_sidewalk: list[tuple[float, float]] = []
    min_c_sq = max(0.5, float(min_clearance_m)) ** 2

    def _can_place(px: float, py: float, check_clearance: bool = True) -> bool:
        if _in_clear_zones(px, py, clear_zones):
            return False
        if not check_clearance:
            return True
        return all((px - ox) ** 2 + (py - oy) ** 2 >= min_c_sq for ox, oy in occupied_sidewalk)

    for seg in curb_segments:
        if len(seg) < 4:
            continue
        x0, y0, x1, y1 = float(seg[0]), float(seg[1]), float(seg[2]), float(seg[3])
        dx, dy = x1 - x0, y1 - y0
        length = math.hypot(dx, dy)
        if length < 2.5:
            continue
        ux, uy = dx / length, dy / length
        if len(seg) >= 6:
            nx, ny = float(seg[4]), float(seg[5])
            nlen = max(1e-5, math.hypot(nx, ny))
            nx, ny = nx / nlen, ny / nlen
        else:
            nx, ny = -uy, ux

        yaw = math.degrees(math.atan2(dy, dx))
        # Orient lamp arm (+X) and kiosk front (-Y) outward toward road direction (-nx, -ny)
        lamp_yaw = math.degrees(math.atan2(-ny, -nx))
        front_yaw = math.degrees(math.atan2(-nx, ny))
        # Inward sidewalk position (0.55m onto sidewalk) & road-edge position (-0.42m onto road)
        lamp_step = max(4.0, float(lamp_spacing_m))
        d = 2.2
        while d <= length - 1.5:
            px = x0 + ux * d + nx * 0.48
            py = y0 + uy * d + ny * 0.48
            if _can_place(px, py):
                plan["lamps"].append(
                    {"x": round(px, 3), "y": round(py, 3), "yaw_deg": round(lamp_yaw, 2)}
                )
                occupied_sidewalk.append((px, py))
            d += lamp_step

        tree_step = max(4.0, float(tree_spacing_m))
        d = 5.0
        while d <= length - 1.8:
            px = x0 + ux * d + nx * 0.85
            py = y0 + uy * d + ny * 0.85
            if _can_place(px, py):
                plan["tree_grates"].append(
                    {"x": round(px, 3), "y": round(py, 3), "yaw_deg": round(yaw, 2)}
                )
                occupied_sidewalk.append((px, py))
            d += tree_step

        prop_step = max(3.5, float(prop_spacing_m))
        d = 3.4
        prop_idx = 0
        while d <= length - 1.6:
            px = x0 + ux * d + nx * 0.95
            py = y0 + uy * d + ny * 0.95
            if _can_place(px, py):
                kind_roll = prop_idx % 4
                if kind_roll == 0:
                    plan["vending_kiosks"].append(
                        {"x": round(px, 3), "y": round(py, 3), "yaw_deg": round(front_yaw, 2)}
                    )
                elif kind_roll == 1:
                    plan["bicycles"].append(
                        {
                            "x": round(px, 3),
                            "y": round(py, 3),
                            "yaw_deg": round(yaw + rng.uniform(-12.0, 12.0), 2),
                        }
                    )
                elif kind_roll == 2:
                    plan["guardrails"].append(
                        {
                            "x": round(x0 + ux * d + nx * 0.25, 3),
                            "y": round(y0 + uy * d + ny * 0.25, 3),
                            "yaw_deg": round(yaw, 2),
                        }
                    )
                else:
                    plan["bollards"].append(
                        {
                            "x": round(x0 + ux * d + nx * 0.28, 3),
                            "y": round(y0 + uy * d + ny * 0.28, 3),
                            "yaw_deg": round(yaw, 2),
                        }
                    )
                occupied_sidewalk.append((px, py))
            prop_idx += 1
            d += prop_step

        # Storm drain grates recessed along road gutter edge
        d = 4.0
        while d <= length - 2.0:
            gx = x0 + ux * d - nx * 0.36
            gy = y0 + uy * d - ny * 0.36
            if _can_place(gx, gy, check_clearance=False):
                plan["storm_drains"].append(
                    {"x": round(gx, 3), "y": round(gy, 3), "yaw_deg": round(yaw, 2)}
                )
            d += 12.0

    return plan


def plan_road_markings(
    south_road_y: tuple[float, float],
    west_road_x: tuple[float, float],
    *,
    extent_m: float = 48.0,
    dash_length_m: float = 2.6,
    dash_gap_m: float = 2.4,
) -> list[dict[str, float]]:
    """Plan center dashed lane lines and stop bars extending across both intersecting avenues."""
    sy0, sy1 = float(south_road_y[0]), float(south_road_y[1])
    wx0, wx1 = float(west_road_x[0]), float(west_road_x[1])
    south_mid_y = 0.5 * (sy0 + sy1)
    west_mid_x = 0.5 * (wx0 + wx1)
    ext = max(12.0, float(extent_m))
    step = max(1.0, float(dash_length_m) + float(dash_gap_m))

    markings: list[dict[str, float]] = []

    # Dashed lane divider along X (south avenue, skipping central intersection [wx0-2, wx1+2])
    pos_x = -ext + 2.0
    while pos_x <= ext - 2.0:
        if not (wx0 - 2.2 <= pos_x <= wx1 + 2.2):
            markings.append(
                {
                    "cx": round(pos_x, 3),
                    "cy": round(south_mid_y, 3),
                    "w": float(dash_length_m),
                    "l": 0.14,
                }
            )
        pos_x += step

    # Dashed lane divider along Y (west avenue, skipping central intersection [sy0-2, sy1+2])
    pos_y = -ext + 2.0
    while pos_y <= ext - 2.0:
        if not (sy0 - 2.2 <= pos_y <= sy1 + 2.2):
            markings.append(
                {
                    "cx": round(west_mid_x, 3),
                    "cy": round(pos_y, 3),
                    "w": 0.14,
                    "l": float(dash_length_m),
                }
            )
        pos_y += step

    # Stop bars flanking intersection
    markings.append(
        {
            "cx": round(wx1 + 2.5, 3),
            "cy": round(0.5 * (sy0 + south_mid_y), 3),
            "w": 0.34,
            "l": round(abs(south_mid_y - sy0) * 0.75, 3),
        }
    )
    markings.append(
        {
            "cx": round(wx0 - 2.5, 3),
            "cy": round(0.5 * (south_mid_y + sy1), 3),
            "w": 0.34,
            "l": round(abs(sy1 - south_mid_y) * 0.75, 3),
        }
    )
    markings.append(
        {
            "cx": round(0.5 * (wx0 + west_mid_x), 3),
            "cy": round(sy0 - 2.5, 3),
            "w": round(abs(west_mid_x - wx0) * 0.75, 3),
            "l": 0.34,
        }
    )
    markings.append(
        {
            "cx": round(0.5 * (west_mid_x + wx1), 3),
            "cy": round(sy1 + 2.5, 3),
            "w": round(abs(wx1 - west_mid_x) * 0.75, 3),
            "l": 0.34,
        }
    )
    return markings


# ---------------------------------------------------------------------------
# Blender 3D shared-mesh prop template builders & instantiator
# ---------------------------------------------------------------------------


def _build_mesh_datablock(
    name: str, bm: Any, slots: Sequence[str], *, apply_uv: bool = True
) -> Any:
    import bmesh
    import bpy

    if apply_uv:
        gp.apply_box_uv(bm, uv_scale=1.0)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    gp.mark_sharp_edges_by_angle(bm, angle_deg=35.0)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    for slot in slots:
        mesh.materials.append(gp.ensure_slot_material(slot))
    if len(mesh.polygons) > 0:
        mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    return mesh


def _build_street_lamp_mesh(name: str, iron_slot: str, glass_slot: str) -> Any:
    import bmesh

    bm = bmesh.new()
    # Stepped cast-iron plinth + tapered post + smooth 9-pt gooseneck arm + 8-sided lantern
    gp.add_cylinder(bm, (0.0, 0.0, 0.25), 0.14, 0.11, 0.50, segments=12, mat_idx=0)
    gp.add_cylinder(bm, (0.0, 0.0, 1.95), 0.075, 0.052, 2.90, segments=12, mat_idx=0)
    gp.add_welded_tube(
        bm,
        [
            (0.0, 0.0, 3.30),
            (0.03, 0.0, 3.52),
            (0.11, 0.0, 3.70),
            (0.24, 0.0, 3.81),
            (0.38, 0.0, 3.85),
            (0.50, 0.0, 3.81),
            (0.59, 0.0, 3.72),
            (0.64, 0.0, 3.60),
        ],
        (0.034, 0.030, 0.027, 0.025, 0.024, 0.023, 0.022, 0.020),
        segments=10,
        mat_idx=0,
    )
    gp.add_welded_tube(
        bm,
        [(0.03, 0.0, 3.05), (0.14, 0.0, 3.24), (0.28, 0.0, 3.54), (0.38, 0.0, 3.82)],
        (0.016, 0.014, 0.013, 0.012),
        segments=6,
        mat_idx=0,
    )
    # 8-sided carriage lantern hood, finial, corner ribs, base cup & warm emissive diffuser
    gp.add_cylinder(bm, (0.64, 0.0, 3.55), 0.17, 0.04, 0.13, segments=8, mat_idx=0)
    gp.add_cylinder(bm, (0.64, 0.0, 3.63), 0.04, 0.015, 0.06, segments=8, mat_idx=0)
    gp.add_cylinder(bm, (0.64, 0.0, 3.36), 0.11, 0.15, 0.25, segments=8, mat_idx=1)
    for ri in range(4):
        ang = (math.tau * ri) / 4.0 + 0.35
        rx, ry = 0.64 + 0.135 * math.cos(ang), 0.135 * math.sin(ang)
        gp.add_cylinder(bm, (rx, ry, 3.36), 0.008, 0.008, 0.25, segments=6, mat_idx=0)
    gp.add_cylinder(bm, (0.64, 0.0, 3.21), 0.04, 0.11, 0.07, segments=8, mat_idx=0)
    return _build_mesh_datablock(name, bm, (iron_slot, glass_slot))


def _build_tree_grate_and_guard_mesh(
    name: str, iron_slot: str, stone_slot: str, bark_slot: str, leaf_slot: str
) -> Any:
    import bmesh

    bm = bmesh.new()
    # Granite outer surround frame + radial iron tree grate
    gp.add_box_bottom(bm, 0.0, 0.0, 0.0, 1.18, 1.18, 0.04, bevel=0.005, mat_idx=1)
    gp.add_box_bottom(bm, 0.0, 0.0, 0.02, 1.02, 1.02, 0.02, bevel=0.003, mat_idx=0)
    for bar_x in (-0.36, -0.18, 0.18, 0.36):
        gp.add_box_bottom(bm, bar_x, 0.0, 0.032, 0.035, 0.96, 0.018, mat_idx=0)
    # Low iron protective guard posts around sapling trunk
    for sx in (-0.42, 0.42):
        for sy in (-0.42, 0.42):
            gp.add_cylinder(bm, (sx, sy, 0.32), 0.02, 0.02, 0.64, segments=8, mat_idx=0)
    for rz in (0.35, 0.60):
        gp.add_box(bm, (0.0, 0.42, rz), (0.86, 0.025, 0.025), mat_idx=0)
        gp.add_box(bm, (0.0, -0.42, rz), (0.86, 0.025, 0.025), mat_idx=0)
    # Organic S-curved street-tree trunk + 5 staggered multi-height primary limbs + sub-branches
    gp.add_welded_tube(
        bm,
        [
            (0.0, 0.0, 0.0),
            (0.05, -0.03, 0.90),
            (0.09, 0.05, 1.75),
            (-0.02, 0.08, 2.45),
            (0.03, 0.02, 3.05),
        ],
        (0.092, 0.074, 0.056, 0.038, 0.020),
        segments=8,
        mat_idx=2,
    )
    rng = random.Random(19)
    canopy_anchors: list[tuple[tuple[float, float, float], float]] = [((0.03, 0.02, 3.12), 1.0)]
    for bi in range(5):
        fork_z = 1.65 + bi * 0.16
        fork_x = 0.05 if bi % 2 == 0 else -0.01
        fork_y = 0.03 if bi < 3 else 0.06
        az = (math.tau * bi) / 5.0 + rng.uniform(-0.22, 0.22)
        reach = rng.uniform(0.95, 1.25)
        mid = (
            fork_x + math.cos(az) * reach * 0.52,
            fork_y + math.sin(az) * reach * 0.52,
            fork_z + rng.uniform(0.32, 0.52),
        )
        tip = (
            fork_x + math.cos(az + 0.12) * reach,
            fork_y + math.sin(az + 0.12) * reach,
            fork_z + rng.uniform(0.75, 1.15),
        )
        gp.add_welded_tube(
            bm, [(fork_x, fork_y, fork_z), mid, tip], (0.044, 0.028, 0.015), segments=6, mat_idx=2
        )
        canopy_anchors.append((mid, 0.78))
        canopy_anchors.append((tip, 1.0))
        for si in (-1.0, 1.0):
            s_az = az + si * 0.52
            sub_tip = (
                mid[0] + math.cos(s_az) * 0.62,
                mid[1] + math.sin(s_az) * 0.62,
                mid[2] + rng.uniform(0.28, 0.58),
            )
            gp.add_welded_tube(bm, [mid, sub_tip], (0.024, 0.012), segments=5, mat_idx=2)
            canopy_anchors.append((sub_tip, 0.88))

    gp.apply_box_uv(bm, uv_scale=1.0)
    for pt, rad_mul in canopy_anchors:
        for _ in range(4):
            cx = pt[0] + rng.uniform(-0.34, 0.34) * rad_mul
            cy = pt[1] + rng.uniform(-0.34, 0.34) * rad_mul
            cz = pt[2] + rng.uniform(-0.18, 0.28)
            env_details._add_curved_leaf_sprig(
                bm,
                (cx, cy, cz),
                rng.uniform(0.38, 0.56) * rad_mul,
                (rng.uniform(-38, 38), rng.uniform(-32, 32), rng.uniform(0, 360)),
                mat_idx=3,
            )
    return _build_mesh_datablock(
        name, bm, (iron_slot, stone_slot, bark_slot, leaf_slot), apply_uv=False
    )


def _build_vending_kiosk_mesh(name: str, paint_slot: str, glass_slot: str, iron_slot: str) -> Any:
    import bmesh

    bm = bmesh.new()
    # Leveling feet + steel cabinet body + top rain hood
    for sx in (-0.42, 0.42):
        for sy in (-0.28, 0.28):
            gp.add_cylinder(bm, (sx, sy, 0.03), 0.03, 0.03, 0.06, segments=8, mat_idx=2)
    gp.add_box_bottom(bm, 0.0, 0.0, 0.06, 1.04, 0.72, 1.78, bevel=0.012, mat_idx=0)
    gp.add_box_bottom(
        bm, 0.0, -0.04, 1.84, 1.08, 0.80, 0.07, rot_deg=(6.0, 0.0, 0.0), bevel=0.008, mat_idx=2
    )
    # Recessed lit drink display bay (`mat_idx=1`), 3 illuminated shelf strips & top fascia
    gp.add_box(bm, (0.0, -0.355, 1.24), (0.84, 0.05, 0.72), mat_idx=1)
    gp.add_box(bm, (0.0, -0.362, 1.70), (0.86, 0.04, 0.14), mat_idx=1)
    for shelf_z in (1.05, 1.24, 1.43):
        gp.add_box(bm, (0.0, -0.376, shelf_z), (0.80, 0.025, 0.022), mat_idx=2)
    gp.add_box(bm, (0.0, -0.36, 0.42), (0.76, 0.05, 0.24), bevel=0.005, mat_idx=2)
    gp.add_box(bm, (0.34, -0.365, 0.78), (0.14, 0.04, 0.28), mat_idx=2)
    return _build_mesh_datablock(name, bm, (paint_slot, glass_slot, iron_slot))


def _build_parked_bicycle_mesh(name: str, iron_slot: str, wood_slot: str) -> Any:
    import bmesh

    bm = bmesh.new()
    # Front and rear tires (multi-segment octagonal rim + tread)
    for wx in (-0.52, 0.52):
        pts: list[tuple[float, float, float]] = []
        for si in range(17):
            ang = (math.tau * si) / 16.0
            pts.append((wx + 0.32 * math.cos(ang), 0.0, 0.32 + 0.32 * math.sin(ang)))
        gp.add_welded_tube(bm, pts, 0.028, segments=8, cap_ends=False, mat_idx=0)
        gp.add_cylinder(
            bm,
            (wx, 0.0, 0.32),
            0.032,
            0.032,
            0.09,
            segments=10,
            rot_deg=(90.0, 0.0, 0.0),
            mat_idx=0,
        )
    # Diamond frame tubes, fork, handlebars & saddle
    gp.add_welded_tube(
        bm,
        [
            (-0.52, 0.0, 0.32),
            (-0.05, 0.0, 0.36),
            (-0.16, 0.0, 0.78),
            (0.34, 0.0, 0.76),
            (-0.05, 0.0, 0.36),
        ],
        0.018,
        segments=6,
        mat_idx=0,
    )
    gp.add_welded_tube(
        bm, [(0.52, 0.0, 0.32), (0.34, 0.0, 0.76), (0.32, 0.0, 0.96)], 0.018, segments=6, mat_idx=0
    )
    gp.add_welded_tube(
        bm,
        [(0.32, -0.24, 0.96), (0.32, 0.0, 0.96), (0.32, 0.24, 0.96)],
        0.015,
        segments=6,
        mat_idx=0,
    )
    gp.add_box(bm, (-0.18, 0.0, 0.86), (0.22, 0.12, 0.05), bevel=0.008, mat_idx=1)
    # Wire basket over front wheel
    gp.add_box(bm, (0.44, 0.0, 0.78), (0.24, 0.30, 0.18), bevel=0.004, mat_idx=0)
    return _build_mesh_datablock(name, bm, (iron_slot, wood_slot))


def _build_guardrail_segment_mesh(name: str, iron_slot: str) -> Any:
    import bmesh

    bm = bmesh.new()
    for sx in (-0.85, 0.85):
        gp.add_cylinder(bm, (sx, 0.0, 0.42), 0.032, 0.032, 0.84, segments=8, mat_idx=0)
    for rz in (0.36, 0.76):
        gp.add_box(bm, (0.0, 0.0, rz), (1.84, 0.045, 0.045), bevel=0.005, mat_idx=0)
    return _build_mesh_datablock(name, bm, (iron_slot,))


def _build_bollard_mesh(name: str, iron_slot: str) -> Any:
    import bmesh

    bm = bmesh.new()
    gp.add_cylinder(bm, (0.0, 0.0, 0.36), 0.075, 0.068, 0.72, segments=12, mat_idx=0)
    gp.add_cylinder(bm, (0.0, 0.0, 0.74), 0.068, 0.030, 0.06, segments=12, mat_idx=0)
    return _build_mesh_datablock(name, bm, (iron_slot,))


def _build_storm_drain_mesh(name: str, iron_slot: str) -> Any:
    import bmesh

    bm = bmesh.new()
    gp.add_box_bottom(bm, 0.0, 0.0, 0.0, 0.92, 0.34, 0.018, bevel=0.003, mat_idx=0)
    for ix in range(-3, 4):
        gp.add_box_bottom(bm, ix * 0.11, 0.0, 0.018, 0.035, 0.26, 0.008, mat_idx=0)
    return _build_mesh_datablock(name, bm, (iron_slot,))


def populate_street_ecosystem(
    name: str,
    plan: dict[str, list[dict[str, Any]]],
    *,
    road_markings: Sequence[dict[str, float]] = (),
    z_sidewalk: float = 0.145,
    z_road: float = 0.0,
    slots: dict[str, str] | None = None,
    collection: Any | None = None,
) -> dict[str, Any]:
    """Instantiate planned street furniture & road markings using shared Mesh datablocks."""
    import bmesh
    import bpy

    s_map = {
        "iron": "SLOT_WROUGHT_IRON",
        "stone": "SLOT_STONE_PLINTH",
        "wood": "SLOT_AGED_CEDAR",
        "bark": "SLOT_TREE_BARK",
        "leaf": "SLOT_FOLIAGE_LEAF",
        "glass": "SLOT_INTERIOR_WINDOW",
        "paint": "SLOT_ROAD_PAINT",
        "kiosk": "SLOT_WEATHERED_PLASTER",
    }
    if slots:
        s_map.update(slots)

    target_col = collection or bpy.context.scene.collection

    tpl_meshes = {
        "lamps": _build_street_lamp_mesh(f"{name}_LampTpl", s_map["iron"], s_map["glass"]),
        "tree_grates": _build_tree_grate_and_guard_mesh(
            f"{name}_TreeGrateTpl", s_map["iron"], s_map["stone"], s_map["bark"], s_map["leaf"]
        ),
        "vending_kiosks": _build_vending_kiosk_mesh(
            f"{name}_VendingTpl", s_map["kiosk"], s_map["glass"], s_map["iron"]
        ),
        "bicycles": _build_parked_bicycle_mesh(f"{name}_BikeTpl", s_map["iron"], s_map["wood"]),
        "guardrails": _build_guardrail_segment_mesh(f"{name}_GuardrailTpl", s_map["iron"]),
        "bollards": _build_bollard_mesh(f"{name}_BollardTpl", s_map["iron"]),
        "storm_drains": _build_storm_drain_mesh(f"{name}_DrainTpl", s_map["iron"]),
    }

    created_objs: list[Any] = []
    lamp_positions_xyz: list[tuple[float, float, float]] = []
    used_templates: set[str] = set()

    for category, items in plan.items():
        mesh = tpl_meshes.get(category)
        if mesh is None:
            continue
        is_road_lvl = category == "storm_drains"
        base_z = float(z_road) + 0.002 if is_road_lvl else float(z_sidewalk)
        for idx, item in enumerate(items):
            used_templates.add(category)
            inst = bpy.data.objects.new(f"{name}_{category}_{idx:03d}", mesh)
            px, py = float(item["x"]), float(item["y"])
            yaw_deg = float(item.get("yaw_deg", 0.0))
            inst.location = (px, py, base_z)
            inst.rotation_euler = (0.0, 0.0, math.radians(yaw_deg))
            target_col.objects.link(inst)
            created_objs.append(inst)

            if category == "lamps":
                ang = math.radians(yaw_deg)
                bulb_x = px + 0.64 * math.cos(ang)
                bulb_y = py + 0.64 * math.sin(ang)
                lamp_positions_xyz.append(
                    (round(bulb_x, 3), round(bulb_y, 3), round(base_z + 3.36, 3))
                )

    # Clean up unused template meshes so zero orphan 0-user datablocks accumulate
    for cat, mesh in tpl_meshes.items():
        if cat not in used_templates and mesh.users == 0:
            bpy.data.meshes.remove(mesh)

    # Dashed center lane markings & stop bars as one merged crisp non-shadow mesh
    if road_markings:
        bm_mk = bmesh.new()
        for mk in road_markings:
            gp.add_box_bottom(
                bm_mk,
                float(mk["cx"]),
                float(mk["cy"]),
                float(z_road) + 0.0015,
                float(mk["w"]),
                float(mk["l"]),
                0.002,
                mat_idx=0,
            )
        mk_obj = gp.build_mesh_object(
            f"{name}_RoadMarkings",
            bm_mk,
            [s_map["paint"]],
            collection=target_col,
            uv_scale=1.0,
            smooth_shading=False,
        )
        mk_obj.visible_shadow = False
        created_objs.append(mk_obj)
        used_templates.add("road_markings")

    return {
        "objects": created_objs,
        "unique_meshes": len(used_templates),
        "instance_count": len(created_objs),
        "lamp_positions_xyz": lamp_positions_xyz,
    }


def _point_to_segment_distance_xy(
    px: float, py: float, x0: float, y0: float, x1: float, y1: float
) -> float:
    vx, vy = x1 - x0, y1 - y0
    len_sq = vx * vx + vy * vy
    if len_sq <= 1e-8:
        return math.hypot(px - x0, py - y0)
    t = max(0.0, min(1.0, ((px - x0) * vx + (py - y0) * vy) / len_sq))
    return math.hypot(px - (x0 + t * vx), py - (y0 + t * vy))


def plan_courtyard_micro_dressing(
    bounds_xy: tuple[float, float, float, float],
    *,
    building_rects: Sequence[tuple[float, float, float, float]] = (),
    road_corridors: Sequence[tuple[float, float, float, float]] = (),
    wall_segments: Sequence[tuple[float, ...]] = (),
    exclude_rects: Sequence[tuple[float, float, float, float]] = (),
    count: int = 28,
    min_spacing_m: float = 2.2,
    seed: int = 314,
) -> list[dict[str, Any]]:
    """Plan planter shrubs, stepping stones, wooden crates & lanterns inside courtyard pockets."""
    if count <= 0:
        return []
    bx0, bx1, by0, by1 = (float(v) for v in bounds_xy)
    rng = random.Random(int(seed))
    spacing_sq = max(0.5, float(min_spacing_m)) ** 2
    kinds = ("planter_shrub", "stepping_stones", "wooden_crates", "garden_lantern")
    items: list[dict[str, Any]] = []

    def _in_padded_rects(
        x: float, y: float, rects: Sequence[tuple[float, float, float, float]], pad: float
    ) -> bool:
        return any(
            (r[0] - pad) <= x <= (r[1] + pad) and (r[2] - pad) <= y <= (r[3] + pad) for r in rects
        )

    for _ in range(max(200, int(count) * 28)):
        if len(items) >= int(count):
            break
        px = rng.uniform(bx0, bx1)
        py = rng.uniform(by0, by1)
        if _in_padded_rects(px, py, building_rects, 0.80):
            continue
        if _in_padded_rects(px, py, road_corridors, 1.35):
            continue
        if _in_padded_rects(px, py, exclude_rects, 0.5):
            continue
        if any(
            _point_to_segment_distance_xy(px, py, s[0], s[1], s[2], s[3]) < 0.95
            for s in wall_segments
            if len(s) >= 4
        ):
            continue
        if any((px - p["x"]) ** 2 + (py - p["y"]) ** 2 < spacing_sq for p in items):
            continue

        kind = kinds[len(items) % len(kinds)]
        items.append(
            {
                "x": round(px, 3),
                "y": round(py, 3),
                "kind": kind,
                "yaw_deg": round(rng.uniform(0.0, 360.0), 2),
                "scale": round(rng.uniform(0.88, 1.15), 3),
            }
        )
    return items


def _build_planter_shrub_mesh(name: str, wood_slot: str, iron_slot: str, leaf_slot: str) -> Any:
    import bmesh

    bm = bmesh.new()
    gp.add_box_bottom(bm, 0.0, 0.0, 0.0, 0.78, 0.44, 0.36, bevel=0.008, mat_idx=0)
    gp.add_box_bottom(bm, 0.0, 0.0, 0.36, 0.84, 0.50, 0.045, bevel=0.006, mat_idx=0)
    for bz in (0.10, 0.28):
        gp.add_box(bm, (0.0, 0.0, bz), (0.80, 0.46, 0.025), mat_idx=1)
    rng = random.Random(314)
    for si in range(4):
        sx = -0.22 + si * 0.14
        gp.add_welded_tube(
            bm,
            [(sx, 0.0, 0.36), (sx * 1.15, rng.uniform(-0.08, 0.08), 0.74)],
            (0.02, 0.01),
            segments=5,
            mat_idx=0,
        )
    gp.apply_box_uv(bm, uv_scale=1.0)
    for _ in range(16):
        env_details._add_curved_leaf_sprig(
            bm,
            (rng.uniform(-0.32, 0.32), rng.uniform(-0.18, 0.18), rng.uniform(0.45, 0.84)),
            rng.uniform(0.24, 0.36),
            (rng.uniform(-35, 35), rng.uniform(-30, 30), rng.uniform(0, 360)),
            mat_idx=2,
        )
    return _build_mesh_datablock(name, bm, (wood_slot, iron_slot, leaf_slot), apply_uv=False)


def _build_stepping_stones_mesh(name: str, stone_slot: str) -> Any:
    import bmesh

    bm = bmesh.new()
    offsets = ((-0.35, -0.18, 0.52, 0.38), (0.12, -0.05, 0.46, 0.34), (-0.10, 0.32, 0.48, 0.36))
    for ox, oy, sw, sd in offsets:
        gp.add_box_bottom(bm, ox, oy, 0.0, sw, sd, 0.045, bevel=0.015, mat_idx=0)
    return _build_mesh_datablock(name, bm, (stone_slot,))


def _build_wooden_crates_mesh(name: str, wood_slot: str, iron_slot: str) -> Any:
    import bmesh

    bm = bmesh.new()
    gp.add_box_bottom(bm, -0.14, 0.0, 0.0, 0.52, 0.40, 0.34, bevel=0.006, mat_idx=0)
    gp.add_box_bottom(
        bm, 0.26, 0.06, 0.0, 0.40, 0.36, 0.30, bevel=0.006, rot_deg=(0, 0, 14.0), mat_idx=0
    )
    gp.add_box_bottom(
        bm, -0.04, 0.02, 0.34, 0.38, 0.34, 0.28, bevel=0.006, rot_deg=(0, 0, -18.0), mat_idx=0
    )
    gp.add_box(bm, (-0.14, 0.0, 0.17), (0.54, 0.42, 0.03), mat_idx=1)
    return _build_mesh_datablock(name, bm, (wood_slot, iron_slot))


def _build_garden_lantern_mesh(name: str, stone_slot: str, wood_slot: str, glass_slot: str) -> Any:
    import bmesh

    bm = bmesh.new()
    gp.add_box_bottom(bm, 0.0, 0.0, 0.0, 0.34, 0.34, 0.22, bevel=0.01, mat_idx=0)
    gp.add_box_bottom(bm, 0.0, 0.0, 0.22, 0.16, 0.16, 0.48, bevel=0.006, mat_idx=1)
    gp.add_box_bottom(bm, 0.0, 0.0, 0.70, 0.22, 0.22, 0.26, mat_idx=2)
    gp.add_box_bottom(bm, 0.0, 0.0, 0.96, 0.38, 0.38, 0.08, bevel=0.01, mat_idx=0)
    return _build_mesh_datablock(name, bm, (stone_slot, wood_slot, glass_slot))


def populate_courtyard_dressing(
    name: str,
    items: Sequence[dict[str, Any]],
    *,
    z_ground: float = 0.145,
    slots: dict[str, str] | None = None,
    collection: Any | None = None,
) -> dict[str, Any]:
    """Instantiate planter shrubs, stepping stones, crates & lanterns via shared meshes."""
    import bpy

    s_map = {
        "stone": "SLOT_STONE_PLINTH",
        "wood": "SLOT_AGED_CEDAR",
        "iron": "SLOT_WROUGHT_IRON",
        "leaf": "SLOT_FOLIAGE_LEAF",
        "glass": "SLOT_LANTERN_WASHI",
    }
    if slots:
        s_map.update(slots)

    target_col = collection or bpy.context.scene.collection
    tpl_meshes = {
        "planter_shrub": _build_planter_shrub_mesh(
            f"{name}_PlanterTpl", s_map["wood"], s_map["iron"], s_map["leaf"]
        ),
        "stepping_stones": _build_stepping_stones_mesh(f"{name}_StonesTpl", s_map["stone"]),
        "wooden_crates": _build_wooden_crates_mesh(
            f"{name}_CratesTpl", s_map["wood"], s_map["iron"]
        ),
        "garden_lantern": _build_garden_lantern_mesh(
            f"{name}_LanternTpl", s_map["stone"], s_map["wood"], s_map["glass"]
        ),
    }

    created_objs: list[Any] = []
    used: set[str] = set()
    for idx, item in enumerate(items):
        kind = str(item.get("kind", "planter_shrub"))
        mesh = tpl_meshes.get(kind)
        if mesh is None:
            continue
        used.add(kind)
        inst = bpy.data.objects.new(f"{name}_{kind}_{idx:03d}", mesh)
        inst.location = (float(item["x"]), float(item["y"]), float(z_ground))
        inst.rotation_euler = (0.0, 0.0, math.radians(float(item.get("yaw_deg", 0.0))))
        sc = float(item.get("scale", 1.0))
        inst.scale = (sc, sc, sc)
        target_col.objects.link(inst)
        created_objs.append(inst)

    for kind, mesh in tpl_meshes.items():
        if kind not in used and mesh.users == 0:
            bpy.data.meshes.remove(mesh)

    return {
        "objects": created_objs,
        "unique_meshes": len(used),
        "instance_count": len(created_objs),
    }
