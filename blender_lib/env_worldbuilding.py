"""Reusable AAA street-corner world-building engine (L1/L2/L3 streets, walls, poles, leaves)."""

from __future__ import annotations

import math
import random
from collections.abc import Sequence
from typing import Any

from blender_lib import geo_primitives as gp

# ---------------------------------------------------------------------------
# Pure-Python spatial layout & scatter helpers (unit-testable without bpy)
# ---------------------------------------------------------------------------


def compute_street_corner_layout(
    hero_sidewalk_xy: tuple[float, float, float, float] = (-2.8, 2.8, -2.4, 2.4),
    *,
    road_width_m: float = 8.0,
    outer_sidewalk_w: float = 3.2,
    extent_m: float = 32.0,
) -> dict[str, Any]:
    """Compute exact 360-deg street intersection, sidewalk aprons, crosswalks, and curb lines."""
    hx0, hx1, hy0, hy1 = (float(v) for v in hero_sidewalk_xy)
    rw = max(2.0, float(road_width_m))
    ext = max(max(abs(hx0), abs(hx1), abs(hy0), abs(hy1)) + rw + 4.0, float(extent_m))
    sw = max(1.0, float(outer_sidewalk_w))

    # Streets meet outside the hero corner's front (hy0) and left (hx0) curblines
    south_road_y1 = hy0
    south_road_y0 = hy0 - rw
    west_road_x1 = hx0
    west_road_x0 = hx0 - rw

    # Opposite / surrounding raised sidewalk slabs & continuous ground aprons (no horizon void)
    outer_blocks = [
        # Opposite sidewalk south of south avenue (extending out to -extent)
        {
            "id": "SouthOpp_Sidewalk",
            "x_min": hx0 - rw - sw,
            "x_max": ext,
            "y_min": -ext,
            "y_max": south_road_y0,
            "has_front_curb": "north",
        },
        # Opposite sidewalk west of west avenue
        {
            "id": "WestOpp_Sidewalk",
            "x_min": -ext,
            "x_max": west_road_x0,
            "y_min": south_road_y0,
            "y_max": ext,
            "has_front_curb": "east",
        },
        # Southwest far-corner sidewalk across the intersection
        {
            "id": "SouthWest_CornerBlock",
            "x_min": -ext,
            "x_max": west_road_x0,
            "y_min": -ext,
            "y_max": south_road_y0,
            "has_front_curb": "none",
        },
        # Eastward continuous courtyard / neighbor apron flush with hero corner sidewalk
        {
            "id": "East_NeighborApron",
            "x_min": hx1,
            "x_max": ext,
            "y_min": hy0,
            "y_max": ext,
            "has_front_curb": "south",
        },
        # Northward continuous backyard apron behind hero block
        {
            "id": "North_CourtyardApron",
            "x_min": hx0,
            "x_max": hx1,
            "y_min": hy1,
            "y_max": ext,
            "has_front_curb": "west",
        },
    ]

    # Zebra crosswalk stripes across south avenue (`x` around hero entrance) & west avenue
    crosswalks: list[dict[str, float]] = []
    # South street crosswalk (x in [-1.8, 1.4], bars along Y)
    for idx in range(5):
        cx = -1.6 + idx * 0.72
        crosswalks.append(
            {
                "cx": cx,
                "cy": 0.5 * (south_road_y0 + south_road_y1),
                "w": 0.38,
                "l": min(3.4, rw - 1.2),
            }
        )
    # West street crosswalk (y in [-1.2, 2.0], bars along X)
    for idx in range(5):
        cy = -1.0 + idx * 0.72
        crosswalks.append(
            {
                "cx": 0.5 * (west_road_x0 + west_road_x1),
                "cy": cy,
                "w": min(3.4, rw - 1.2),
                "l": 0.38,
            }
        )

    curb_segments = [
        (hx0, hy0, hx1 + 6.0, hy0, 0.0, 1.0),
        (hx0, hy0, hx0, hy1 + 6.0, 1.0, 0.0),
        (hx0 - 1.0, south_road_y0, hx1 + 6.0, south_road_y0, 0.0, -1.0),
        (west_road_x0, hy0 - 1.0, west_road_x0, hy1 + 6.0, -1.0, 0.0),
    ]
    return {
        "road_bounds": (-ext, ext, -ext, ext),
        "south_road_y": (south_road_y0, south_road_y1),
        "west_road_x": (west_road_x0, west_road_x1),
        "outer_blocks": outer_blocks,
        "crosswalks": crosswalks,
        "curb_segments": curb_segments,
    }


def generate_wet_leaf_scatter_points(
    curb_segments: Sequence[tuple[float, ...]],
    *,
    count_per_segment: int = 18,
    band_width_m: float = 0.45,
    seed: int = 42,
) -> list[dict[str, float]]:
    """Generate deterministic curb/wall-hugging leaf scatter points weighted near `offset=0`."""
    if count_per_segment <= 0:
        return []
    rng = random.Random(int(seed))
    pts: list[dict[str, float]] = []
    bw = max(0.05, float(band_width_m))

    for seg in curb_segments:
        if len(seg) < 4:
            continue
        x0, y0, x1, y1 = float(seg[0]), float(seg[1]), float(seg[2]), float(seg[3])
        dx, dy = x1 - x0, y1 - y0
        length = math.hypot(dx, dy)
        if length < 1e-4:
            continue
        if len(seg) >= 6:
            nx, ny = float(seg[4]), float(seg[5])
            nlen = max(1e-5, math.hypot(nx, ny))
            nx, ny = nx / nlen, ny / nlen
        else:
            nx, ny = -dy / length, dx / length

        for _ in range(int(count_per_segment)):
            t = rng.uniform(0.03, 0.97)
            # Quadratic concentration biases leaves tight against curb/wall base
            offset = (rng.random() ** 2.0) * bw
            px = x0 + dx * t + nx * offset
            py = y0 + dy * t + ny * offset
            pts.append(
                {
                    "x": round(px, 4),
                    "y": round(py, 4),
                    "t": round(t, 4),
                    "offset_m": round(offset, 4),
                    "yaw_deg": round(rng.uniform(0.0, 360.0), 2),
                    "pitch_deg": round(rng.uniform(-7.0, 7.0), 2),
                    "scale": round(rng.uniform(0.75, 1.35), 3),
                }
            )
    return pts


def compute_skyline_silhouette_ring(
    center_xy: tuple[float, float] = (0.0, 0.0),
    *,
    inner_radius_m: float = 18.0,
    outer_radius_m: float = 30.0,
    count: int = 18,
    height_range_m: tuple[float, float] = (5.5, 11.5),
    seed: int = 101,
) -> list[dict[str, Any]]:
    """Compute non-overlapping distant city/neighborhood silhouette building placements."""
    if count < 4:
        raise ValueError("`count` must be >= 4")
    rng = random.Random(int(seed))
    cx0, cy0 = float(center_xy[0]), float(center_xy[1])
    r_in = max(8.0, float(inner_radius_m))
    r_out = max(r_in + 1.0, float(outer_radius_m))
    h_min, h_max = float(height_range_m[0]), max(float(height_range_m[0]) + 0.5, height_range_m[1])

    specs: list[dict[str, Any]] = []
    for idx in range(int(count)):
        ang = (math.tau * idx) / float(count) + rng.uniform(-0.08, 0.08)
        rad = rng.uniform(r_in, r_out)
        bx = cx0 + rad * math.cos(ang)
        by = cy0 + rad * math.sin(ang)
        yaw = math.degrees(ang) + 90.0 + rng.uniform(-10.0, 10.0)
        specs.append(
            {
                "id": f"SkylineBlock_{idx:02d}",
                "cx": round(bx, 3),
                "cy": round(by, 3),
                "width_x": round(rng.uniform(4.4, 7.6), 3),
                "depth_y": round(rng.uniform(3.4, 5.4), 3),
                "height_z": round(rng.uniform(h_min, h_max), 3),
                "yaw_deg": round(yaw, 2),
                "has_pitched_roof": bool(idx % 3 != 0),
            }
        )
    return specs


# ---------------------------------------------------------------------------
# Blender 3D world-building builders
# ---------------------------------------------------------------------------


def build_seamless_street_intersection(
    name: str,
    *,
    hero_sidewalk_xy: tuple[float, float, float, float] = (-2.8, 2.8, -2.4, 2.4),
    sidewalk_z: float = 0.145,
    road_z: float = 0.0,
    extent_m: float = 32.0,
    road_width_m: float = 8.0,
    add_crosswalk: bool = True,
    add_manhole: bool = True,
    asphalt_slot: str = "SLOT_WET_ASPHALT",
    curb_slot: str = "SLOT_STONE_PLINTH",
    paint_slot: str = "SLOT_ROAD_PAINT",
    iron_slot: str = "SLOT_WROUGHT_IRON",
    collection: Any | None = None,
) -> list[Any]:
    """Build 360-deg wet asphalt intersection, raised outer sidewalks, granite curbs & manhole."""
    import bmesh
    import bpy

    target_col = collection or bpy.context.scene.collection
    layout = compute_street_corner_layout(
        hero_sidewalk_xy,
        road_width_m=road_width_m,
        extent_m=extent_m,
    )
    rx0, rx1, ry0, ry1 = layout["road_bounds"]
    span_x = rx1 - rx0
    span_y = ry1 - ry0
    created: list[Any] = []

    # 1. Subdivided wet asphalt road plane (`z = road_z`) spanning full intersection horizon
    bm_road = bmesh.new()
    bmesh.ops.create_grid(bm_road, x_segments=36, y_segments=36, size=0.5)
    for v in bm_road.verts:
        v.co.x = v.co.x * span_x + 0.5 * (rx0 + rx1)
        v.co.y = v.co.y * span_y + 0.5 * (ry0 + ry1)
        v.co.z = float(road_z)
    top_faces = list(bm_road.faces)
    res = bmesh.ops.extrude_face_region(bm_road, geom=top_faces)
    for ele in res["geom"]:
        if isinstance(ele, bmesh.types.BMVert):
            ele.co.z = float(road_z) - 0.12
    road_obj = gp.build_mesh_object(
        f"{name}_AsphaltRoad",
        bm_road,
        [asphalt_slot],
        collection=target_col,
        uv_scale=1.0,
        smooth_shading=True,
        auto_sharp_angle_deg=35.0,
    )
    created.append(road_obj)

    # 2. Outer opposite sidewalks & continuous neighbor courtyard aprons (`z = sidewalk_z`)
    bm_sw = bmesh.new()
    slab_h = max(0.06, float(sidewalk_z) - float(road_z))
    for blk in layout["outer_blocks"]:
        bx0, bx1 = blk["x_min"], blk["x_max"]
        by0, by1 = blk["y_min"], blk["y_max"]
        bw, bd = max(0.2, bx1 - bx0), max(0.2, by1 - by0)
        cx, cy = 0.5 * (bx0 + bx1), 0.5 * (by0 + by1)
        gp.add_box_bottom(
            bm_sw,
            cx,
            cy,
            float(road_z),
            bw,
            bd,
            slab_h,
            bevel=0.008,
            bevel_segments=2,
            mat_idx=0,
        )
        # Granite curb edge facing the avenue
        curb_side = blk.get("has_front_curb", "none")
        if curb_side == "north":
            gp.add_box_bottom(
                bm_sw,
                cx,
                by1 - 0.11,
                float(road_z),
                bw,
                0.22,
                slab_h + 0.014,
                bevel=0.01,
                mat_idx=0,
            )
        elif curb_side == "east":
            gp.add_box_bottom(
                bm_sw,
                bx1 - 0.11,
                cy,
                float(road_z),
                0.22,
                bd,
                slab_h + 0.014,
                bevel=0.01,
                mat_idx=0,
            )
        elif curb_side == "south":
            gp.add_box_bottom(
                bm_sw,
                cx,
                by0 + 0.11,
                float(road_z),
                bw,
                0.22,
                slab_h + 0.014,
                bevel=0.01,
                mat_idx=0,
            )

    sw_obj = gp.build_mesh_object(
        f"{name}_OuterSidewalks",
        bm_sw,
        [curb_slot],
        collection=target_col,
        uv_scale=1.0,
        smooth_shading=True,
        add_weighted_normals=True,
        auto_sharp_angle_deg=35.0,
    )
    created.append(sw_obj)

    # 3. Crosswalk zebra markings (2mm crisp stripes, zero shadow casting)
    if add_crosswalk:
        bm_cw = bmesh.new()
        for stripe in layout["crosswalks"]:
            gp.add_box_bottom(
                bm_cw,
                stripe["cx"],
                stripe["cy"],
                float(road_z) + 0.001,
                stripe["w"],
                stripe["l"],
                0.002,
                mat_idx=0,
            )
        cw_obj = gp.build_mesh_object(
            f"{name}_Crosswalk",
            bm_cw,
            [paint_slot],
            collection=target_col,
            uv_scale=1.0,
            smooth_shading=False,
        )
        cw_obj.visible_shadow = False
        created.append(cw_obj)

    # 4. Cast-iron street manhole cover near foreground intersection
    if add_manhole:
        hx0, _, hy0, _ = hero_sidewalk_xy
        mh_x, mh_y = hx0 + 1.4, hy0 - 1.75
        bm_mh = bmesh.new()
        gp.add_cylinder(
            bm_mh, (mh_x, mh_y, float(road_z) + 0.004), 0.36, 0.37, 0.008, segments=24, mat_idx=0
        )
        gp.add_cylinder(
            bm_mh, (mh_x, mh_y, float(road_z) + 0.009), 0.31, 0.31, 0.006, segments=24, mat_idx=0
        )
        for rx in (-0.18, -0.06, 0.06, 0.18):
            gp.add_box(bm_mh, (mh_x + rx, mh_y, float(road_z) + 0.013), (0.016, 0.42, 0.004))
        mh_obj = gp.build_mesh_object(
            f"{name}_Manhole",
            bm_mh,
            [iron_slot],
            collection=target_col,
            uv_scale=1.0,
            smooth_shading=True,
            add_weighted_normals=True,
        )
        created.append(mh_obj)

    return created


def build_layered_garden_wall_segment(
    bm: Any,
    start_xy: tuple[float, float],
    end_xy: tuple[float, float],
    *,
    z_bottom: float = 0.0,
    wall_h: float = 2.05,
    thickness: float = 0.34,
    plinth_h: float = 0.38,
    pier_spacing_m: float = 2.6,
    include_timber_gate_at: float | None = None,
    add_tile_coping: bool = True,
    add_weep_holes: bool = True,
    mat_wall: int = 0,
    mat_plinth: int = 1,
    mat_coping: int = 2,
    mat_wood: int = 3,
    mat_iron: int = 4,
) -> dict[str, Any]:
    """Append an articulated stone-plinth + pier + tile-coping + optional gate wall to `bm`."""
    sx, sy = float(start_xy[0]), float(start_xy[1])
    ex, ey = float(end_xy[0]), float(end_xy[1])
    dx, dy = ex - sx, ey - sy
    total_len = math.hypot(dx, dy)
    if total_len < 0.4:
        raise ValueError("Wall segment length must be >= 0.4m")

    ux, uy = dx / total_len, dy / total_len
    nx, ny = -uy, ux
    yaw_deg = math.degrees(math.atan2(dy, dx))
    zb = float(z_bottom)
    eff_plinth = min(float(plinth_h), float(wall_h) * 0.4)

    def _pt(along: float, lateral: float = 0.0) -> tuple[float, float]:
        return (sx + ux * along + nx * lateral, sy + uy * along + ny * lateral)

    gate_t = None
    gate_w = 1.24
    if include_timber_gate_at is not None and total_len >= 2.2:
        gate_t = max(0.95, min(total_len - 0.95, float(include_timber_gate_at) * total_len))

    # Wall spans split around optional courtyard wooden gate opening
    spans: list[tuple[float, float]] = []
    if gate_t is not None:
        g0, g1 = gate_t - gate_w * 0.5, gate_t + gate_w * 0.5
        spans.extend([(0.0, g0), (g1, total_len)])
    else:
        spans.append((0.0, total_len))

    for a0, a1 in spans:
        seg_len = a1 - a0
        if seg_len <= 0.05:
            continue
        cx, cy = _pt(0.5 * (a0 + a1))
        # Dressed granite lower plinth skirt
        gp.add_box_bottom(
            bm,
            cx,
            cy,
            zb,
            seg_len,
            thickness + 0.06,
            eff_plinth,
            bevel=0.008,
            rot_deg=(0.0, 0.0, yaw_deg),
            mat_idx=mat_plinth,
        )
        # Main masonry wall body above plinth
        gp.add_box_bottom(
            bm,
            cx,
            cy,
            zb + eff_plinth,
            seg_len,
            thickness,
            wall_h - eff_plinth,
            bevel=0.006,
            rot_deg=(0.0, 0.0, yaw_deg),
            mat_idx=mat_wall,
        )
        if add_tile_coping:
            gp.add_box_bottom(
                bm,
                cx,
                cy,
                zb + wall_h,
                seg_len + 0.02,
                thickness + 0.14,
                0.085,
                bevel=0.012,
                rot_deg=(0.0, 0.0, yaw_deg),
                mat_idx=mat_coping,
            )

    # Courtyard timber double gate with iron hinges & overhanging tiled gate eave
    if gate_t is not None:
        gx, gy = _pt(gate_t)
        gp.add_box_bottom(
            bm,
            gx,
            gy,
            zb,
            gate_w + 0.04,
            thickness,
            0.06,
            bevel=0.005,
            rot_deg=(0.0, 0.0, yaw_deg),
            mat_idx=mat_plinth,
        )
        # Left & right timber gate posts + recessed wood doors
        for side in (-1.0, 1.0):
            px, py = _pt(gate_t + side * (gate_w * 0.5 + 0.07))
            gp.add_box_bottom(
                bm,
                px,
                py,
                zb + 0.05,
                0.14,
                thickness + 0.08,
                wall_h + 0.34,
                bevel=0.006,
                rot_deg=(0.0, 0.0, yaw_deg),
                mat_idx=mat_wood,
            )
            lx, ly = _pt(gate_t + side * (gate_w * 0.24))
            gp.add_box_bottom(
                bm,
                lx,
                ly,
                zb + 0.065,
                gate_w * 0.46,
                0.06,
                wall_h - 0.16,
                bevel=0.004,
                rot_deg=(0.0, 0.0, yaw_deg),
                mat_idx=mat_wood,
            )
            # Forged iron strap hinges
            for hz in (zb + 0.42, zb + wall_h - 0.48):
                gp.add_box_bottom(
                    bm,
                    lx,
                    ly,
                    hz,
                    gate_w * 0.38,
                    0.078,
                    0.042,
                    bevel=0.003,
                    rot_deg=(0.0, 0.0, yaw_deg),
                    mat_idx=mat_iron,
                )
        # Gate header beam & small overhanging tiled canopy rooflet
        gp.add_box_bottom(
            bm,
            gx,
            gy,
            zb + wall_h - 0.06,
            gate_w + 0.28,
            thickness + 0.10,
            0.12,
            bevel=0.005,
            rot_deg=(0.0, 0.0, yaw_deg),
            mat_idx=mat_wood,
        )
        gp.add_box_bottom(
            bm,
            gx,
            gy,
            zb + wall_h + 0.28,
            gate_w + 0.56,
            thickness + 0.44,
            0.09,
            bevel=0.01,
            rot_deg=(0.0, 0.0, yaw_deg),
            mat_idx=mat_coping,
        )

    # Articulated stone/brick piers + stepped caps + weep holes
    pier_count = max(2, int(round(total_len / max(1.0, float(pier_spacing_m)))) + 1)
    piers_placed = 0
    for idx in range(pier_count):
        along = (total_len * idx) / float(pier_count - 1)
        if gate_t is not None and abs(along - gate_t) < (gate_w * 0.5 + 0.28):
            continue
        px, py = _pt(along)
        gp.add_box_bottom(
            bm,
            px,
            py,
            zb,
            0.46,
            thickness + 0.14,
            wall_h + 0.14,
            bevel=0.008,
            rot_deg=(0.0, 0.0, yaw_deg),
            mat_idx=mat_plinth if idx == 0 else mat_wall,
        )
        gp.add_box_bottom(
            bm,
            px,
            py,
            zb + wall_h + 0.14,
            0.54,
            thickness + 0.22,
            0.085,
            bevel=0.008,
            rot_deg=(0.0, 0.0, yaw_deg),
            mat_idx=mat_coping,
        )
        piers_placed += 1

        if add_weep_holes and idx < pier_count - 1:
            wx, wy = _pt(along + total_len / float(max(1, (pier_count - 1) * 2)))
            if gate_t is None or abs(along - gate_t) > gate_w:
                gp.add_box_bottom(
                    bm,
                    wx,
                    wy,
                    zb + eff_plinth * 0.45,
                    0.09,
                    thickness + 0.08,
                    0.07,
                    rot_deg=(0.0, 0.0, yaw_deg),
                    mat_idx=mat_iron,
                )

    return {"length_m": round(total_len, 3), "piers": piers_placed, "has_gate": gate_t is not None}


def build_detailed_machiya_facade(
    name: str,
    location_xy: tuple[float, float],
    *,
    width_x: float = 4.8,
    depth_y: float = 3.4,
    floors: int = 2,
    floor_h: float = 2.55,
    z_bottom: float = 0.0,
    yaw_deg: float = 0.0,
    warm_window_floors: tuple[int, ...] = (1, 2),
    slots: Sequence[str] = (
        "SLOT_WEATHERED_PLASTER",
        "SLOT_AGED_CEDAR",
        "SLOT_STONE_PLINTH",
        "SLOT_ROOF_TILE",
        "SLOT_INTERIOR_WINDOW",
        "SLOT_WROUGHT_IRON",
    ),
    collection: Any | None = None,
) -> Any:
    """Build an articulated 2-story street house with stone skirt, window bays, and pitched roof."""
    import bmesh
    import bpy

    target_col = collection or bpy.context.scene.collection
    bm = bmesh.new()
    wx = max(2.2, float(width_x))
    dy = max(2.0, float(depth_y))
    n_floors = max(1, int(floors))
    total_h = n_floors * float(floor_h)

    # 0. Stone foundation plinth (`0..0.46m`) + plaster core massing
    gp.add_box_bottom(bm, 0.0, 0.0, 0.0, wx + 0.08, dy + 0.08, 0.46, bevel=0.01, mat_idx=2)
    gp.add_box_bottom(bm, 0.0, 0.0, 0.46, wx, dy, total_h - 0.46, bevel=0.01, mat_idx=0)

    # 1. Exterior timber posts (`hashira`), horizontal floor belt beams & vertical downspout
    post_xs = (-wx * 0.48, -wx * 0.16, wx * 0.16, wx * 0.48)
    for px in post_xs:
        gp.add_box_bottom(
            bm, px, -dy * 0.5, 0.46, 0.13, 0.12, total_h - 0.46, bevel=0.006, mat_idx=1
        )
    for fl in range(1, n_floors + 1):
        bz = fl * float(floor_h) - 0.08
        gp.add_box_bottom(
            bm, 0.0, -dy * 0.5 - 0.02, bz, wx + 0.12, 0.14, 0.11, bevel=0.005, mat_idx=1
        )
    gp.add_cylinder(
        bm,
        (-wx * 0.46, -dy * 0.5 - 0.05, total_h * 0.5),
        0.032,
        0.032,
        total_h,
        segments=10,
        mat_idx=5,
    )

    # 2. Architectural recessed front windows & wooden lattice grilles (`4` interior, `1` frame)
    front_y = -dy * 0.5
    for fl in range(1, n_floors + 1):
        win_z = (fl - 1) * float(floor_h) + float(floor_h) * 0.56
        is_warm = fl in warm_window_floors
        for wx_off in (-wx * 0.30, wx * 0.24):
            gp.add_box(
                bm, (wx_off, front_y - 0.02, win_z), (1.18, 0.14, 1.08), bevel=0.005, mat_idx=1
            )
            gp.add_box(
                bm, (wx_off, front_y + 0.02, win_z), (1.02, 0.04, 0.92), mat_idx=4 if is_warm else 5
            )
            # Wooden window lattice bars (`koshi`)
            for m_off in (-0.32, 0.0, 0.32):
                gp.add_box(
                    bm, (wx_off + m_off, front_y - 0.05, win_z), (0.035, 0.05, 0.94), mat_idx=1
                )
            gp.add_box(
                bm,
                (wx_off, front_y - 0.06, win_z - 0.48),
                (1.28, 0.18, 0.07),
                bevel=0.004,
                mat_idx=1,
            )

    # 3. Ground-floor overhanging timber/tile rain eave (`hisashi`)
    if n_floors >= 2:
        hz = float(floor_h) - 0.08
        gp.add_box(
            bm,
            (0.0, front_y - 0.32, hz),
            (wx + 0.16, 0.68, 0.08),
            rot_deg=(18.0, 0.0, 0.0),
            bevel=0.008,
            mat_idx=3,
        )
        for bx in (-wx * 0.38, 0.0, wx * 0.38):
            gp.add_box(
                bm,
                (bx, front_y - 0.24, hz - 0.14),
                (0.08, 0.42, 0.12),
                rot_deg=(28.0, 0.0, 0.0),
                mat_idx=1,
            )

    # 4. Outward-sloped clay pitched roof with rafters, fascia, and gable seal
    gp.add_safe_pitched_roof(
        bm,
        (0.0, 0.0),
        span_x=wx + 0.12,
        length_y=dy + 0.12,
        z_eave=total_h,
        pitch_deg=24.0,
        eave_overhang=0.28,
        thickness=0.12,
        ridge_cap_h=0.09,
        add_fascia=True,
        add_rafters=True,
        seal_gables=True,
        mat_roof=3,
        mat_trim=1,
        mat_gable=0,
    )

    obj = gp.build_mesh_object(
        name,
        bm,
        slots,
        collection=target_col,
        uv_scale=1.0,
        smooth_shading=True,
        add_weighted_normals=True,
        auto_sharp_angle_deg=35.0,
    )
    obj.location = (float(location_xy[0]), float(location_xy[1]), float(z_bottom))
    obj.rotation_euler = (0.0, 0.0, math.radians(float(yaw_deg)))
    return obj


def build_utility_pole_and_wires(
    name: str,
    pole_locations_xy: Sequence[tuple[float, float]],
    *,
    z_bottom: float = 0.0,
    pole_height_m: float = 7.4,
    wire_sag_m: float = 0.38,
    add_transformer_on_first: bool = True,
    wood_slot: str = "SLOT_AGED_CEDAR",
    iron_slot: str = "SLOT_WROUGHT_IRON",
    collection: Any | None = None,
) -> list[Any]:
    """Build street utility poles with steel crossarms, insulators, and catenary wires."""
    import bmesh
    import bpy

    if len(pole_locations_xy) < 1:
        raise ValueError("`pole_locations_xy` must contain at least one pole coordinate.")

    target_col = collection or bpy.context.scene.collection
    bm = bmesh.new()
    h = max(3.5, float(pole_height_m))
    zb = float(z_bottom)
    wire_anchors: list[list[tuple[float, float, float]]] = []

    for idx, (px, py) in enumerate(pole_locations_xy):
        fx, fy = float(px), float(py)
        # Tapered timber/concrete pole body + steel ground collar
        gp.add_cylinder(bm, (fx, fy, zb + 0.16), 0.145, 0.135, 0.32, segments=12, mat_idx=1)
        gp.add_cylinder(bm, (fx, fy, zb + h * 0.5), 0.125, 0.088, h, segments=12, mat_idx=0)

        # Two steel crossarms with porcelain/iron insulator pins near top
        anchors: list[tuple[float, float, float]] = []
        for arm_z in (zb + h - 0.32, zb + h - 0.85):
            gp.add_box(bm, (fx, fy, arm_z), (1.32, 0.08, 0.08), bevel=0.004, mat_idx=1)
            for ix in (-0.52, 0.0, 0.52):
                gp.add_cylinder(
                    bm, (fx + ix, fy, arm_z + 0.07), 0.028, 0.020, 0.08, segments=8, mat_idx=1
                )
                anchors.append((fx + ix, fy, arm_z + 0.10))
        wire_anchors.append(anchors)

        if idx == 0 and add_transformer_on_first:
            gp.add_cylinder(
                bm, (fx + 0.24, fy, zb + h - 1.65), 0.19, 0.19, 0.54, segments=14, mat_idx=1
            )
            gp.add_box(bm, (fx + 0.12, fy, zb + h - 1.65), (0.24, 0.12, 0.08), mat_idx=1)

    # Catenary utility cables connecting consecutive poles
    for idx in range(len(wire_anchors) - 1):
        for a0, a1 in zip(wire_anchors[idx], wire_anchors[idx + 1], strict=True):
            gp.add_catenary_cable(
                bm, a0, a1, sag_m=float(wire_sag_m), radius=0.011, segments=16, mat_idx=1
            )

    obj = gp.build_mesh_object(
        name,
        bm,
        [wood_slot, iron_slot],
        collection=target_col,
        uv_scale=1.0,
        smooth_shading=True,
        add_weighted_normals=True,
    )
    return [obj]


def build_wet_fallen_leaves_cluster(
    name: str,
    curb_segments: Sequence[tuple[float, ...]],
    *,
    z_ground: float = 0.148,
    count_per_segment: int = 20,
    band_width_m: float = 0.42,
    leaf_size_m: float = 0.068,
    seed: int = 707,
    leaf_slot: str = "SLOT_FOLIAGE_LEAF",
    collection: Any | None = None,
) -> Any:
    """Build gently arched wet fallen leaf cards hugging curb edges and wall bases."""
    import bmesh
    import bpy

    target_col = collection or bpy.context.scene.collection
    pts = generate_wet_leaf_scatter_points(
        curb_segments,
        count_per_segment=count_per_segment,
        band_width_m=band_width_m,
        seed=seed,
    )
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    base_sz = max(0.02, float(leaf_size_m))

    for p in pts:
        yaw = math.radians(p["yaw_deg"])
        cy_a, sy_a = math.cos(yaw), math.sin(yaw)
        l_half = 0.5 * base_sz * p["scale"]
        w_half = 0.34 * base_sz * p["scale"]
        arch_z = 0.004 * p["scale"]

        px, py = p["x"], p["y"]
        zg = float(z_ground)
        cos_w, cos_h = w_half * cy_a, w_half * sy_a
        sin_w, sin_h = l_half * cy_a, l_half * sy_a
        # Rectangular curved leaf card matching [0, 1] x [0, 1] single-leaf sheet
        v0 = bm.verts.new((px - cos_w + sin_h, py - cos_h - sin_w, zg + 0.001))
        v1 = bm.verts.new((px + cos_w + sin_h, py + cos_h - sin_w, zg + arch_z))
        v2 = bm.verts.new((px + cos_w - sin_h, py + cos_h + sin_w, zg + 0.0015))
        v3 = bm.verts.new((px - cos_w - sin_h, py - cos_h + sin_w, zg + arch_z * 0.9))
        face = bm.faces.new((v0, v1, v2, v3))
        for loop, uv in zip(
            face.loops, ((0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)), strict=True
        ):
            loop[uv_layer].uv = uv

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(f"{name}_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(gp.ensure_slot_material(leaf_slot))
    if len(mesh.polygons) > 0:
        mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))

    obj = bpy.data.objects.new(name, mesh)
    target_col.objects.link(obj)
    obj.visible_shadow = False
    return obj


def build_distant_skyline_ring(
    name: str,
    center_xy: tuple[float, float] = (0.0, 0.0),
    *,
    inner_radius_m: float = 18.0,
    outer_radius_m: float = 30.0,
    count: int = 18,
    z_bottom: float = 0.0,
    wall_slot: str = "SLOT_WEATHERED_PLASTER",
    roof_slot: str = "SLOT_ROOF_TILE",
    win_slot: str = "SLOT_INTERIOR_WINDOW",
    seed: int = 101,
    collection: Any | None = None,
) -> Any:
    """Build 360-deg L3 background silhouette blocks with recessed warm window slits."""
    import bmesh
    import bpy

    target_col = collection or bpy.context.scene.collection
    specs = compute_skyline_silhouette_ring(
        center_xy,
        inner_radius_m=inner_radius_m,
        outer_radius_m=outer_radius_m,
        count=count,
        seed=seed,
    )
    bm = bmesh.new()
    for sp in specs:
        cx, cy = sp["cx"], sp["cy"]
        wx, dy, hz = sp["width_x"], sp["depth_y"], sp["height_z"]
        yaw = sp["yaw_deg"]
        gp.add_box_bottom(
            bm, cx, cy, float(z_bottom), wx, dy, hz, bevel=0.02, rot_deg=(0.0, 0.0, yaw), mat_idx=0
        )
        # Pitched cap silhouette or flat parapet cap (`mat_idx=1`)
        if sp["has_pitched_roof"]:
            gp.add_box_bottom(
                bm,
                cx,
                cy,
                float(z_bottom) + hz,
                wx + 0.35,
                dy + 0.35,
                0.55,
                bevel=0.04,
                rot_deg=(0.0, 0.0, yaw),
                mat_idx=1,
            )
        else:
            gp.add_box_bottom(
                bm,
                cx,
                cy,
                float(z_bottom) + hz,
                wx + 0.14,
                dy + 0.14,
                0.22,
                rot_deg=(0.0, 0.0, yaw),
                mat_idx=1,
            )
        # Tiny recessed warm upper-floor evening window patch facing inward
        ang_rad = math.radians(yaw)
        in_x, in_y = -math.sin(ang_rad) * (dy * 0.5 + 0.02), math.cos(ang_rad) * (dy * 0.5 + 0.02)
        gp.add_box(
            bm,
            (cx - in_x, cy - in_y, float(z_bottom) + hz * 0.66),
            (0.95, 0.04, 0.65),
            rot_deg=(0.0, 0.0, yaw),
            mat_idx=2,
        )

    return gp.build_mesh_object(
        name,
        bm,
        [wall_slot, roof_slot, win_slot],
        collection=target_col,
        uv_scale=1.0,
        smooth_shading=True,
        auto_sharp_angle_deg=35.0,
    )
