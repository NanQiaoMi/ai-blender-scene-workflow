"""Modular 4-facade architecture grammar, LOD0/LOD1 builders, and instanced district layout.

Eliminates low-poly skyline boxes by assembling every close, mid-ground, and distant building from
articulated 4-sided facade modules (recessed windows, sills, eaves, balconies, AC units, downspouts,
signboards, outward-sloped pitched/hipped roofs, and rooftop clutter) paired with shared-mesh
instancing (`LOD0` <= 35 m, `LOD1` 35..150 m) to stay comfortably within an 8 GB VRAM budget.
"""

from __future__ import annotations

import math
import random
from collections.abc import Callable, Sequence
from typing import Any

from blender_lib import geo_primitives as gp

# Material slot indices shared across modular buildings:
# 0: wall plaster/brick, 1: timber trim, 2: stone plinth, 3: roof tile,
# 4: interior window, 5: wrought iron / metal, 6: accent awning / signboard
DEFAULT_MODULAR_ARCH_SLOTS: tuple[str, ...] = (
    "SLOT_WEATHERED_PLASTER",
    "SLOT_AGED_CEDAR",
    "SLOT_STONE_PLINTH",
    "SLOT_ROOF_TILE",
    "SLOT_INTERIOR_WINDOW",
    "SLOT_WROUGHT_IRON",
    "SLOT_AWNING_STRIPE",
)

BUILDING_STYLE_PRESETS: dict[str, dict[str, Any]] = {
    "machiya_townhouse": {
        "width_range": (4.2, 5.8),
        "depth_range": (3.4, 4.6),
        "floors_range": (2, 2),
        "floor_h": 2.55,
        "roof_style": "gable",
        "pitch_deg": 24.0,
        "has_balcony_prob": 0.45,
        "has_awning_prob": 0.35,
        "has_ac_prob": 0.65,
        "has_signboard_prob": 0.40,
        "slots": DEFAULT_MODULAR_ARCH_SLOTS,
    },
    "corner_shopfront": {
        "width_range": (4.8, 6.6),
        "depth_range": (4.0, 5.4),
        "floors_range": (2, 3),
        "floor_h": 2.65,
        "roof_style": "parapet_pitched",
        "pitch_deg": 21.0,
        "has_balcony_prob": 0.60,
        "has_awning_prob": 0.85,
        "has_ac_prob": 0.75,
        "has_signboard_prob": 0.80,
        "slots": (
            "SLOT_BRICK_WALL",
            "SLOT_AGED_CEDAR",
            "SLOT_STONE_PLINTH",
            "SLOT_ROOF_TILE",
            "SLOT_INTERIOR_WINDOW",
            "SLOT_WROUGHT_IRON",
            "SLOT_AWNING_STRIPE",
        ),
    },
    "brick_courtyard_house": {
        "width_range": (5.0, 7.0),
        "depth_range": (3.8, 5.0),
        "floors_range": (2, 3),
        "floor_h": 2.60,
        "roof_style": "hipped",
        "pitch_deg": 23.0,
        "has_balcony_prob": 0.40,
        "has_awning_prob": 0.20,
        "has_ac_prob": 0.60,
        "has_signboard_prob": 0.25,
        "slots": (
            "SLOT_BRICK_WALL",
            "SLOT_DARK_OAK",
            "SLOT_STONE_PLINTH",
            "SLOT_ROOF_TILE",
            "SLOT_INTERIOR_WINDOW",
            "SLOT_WROUGHT_IRON",
            "SLOT_AWNING_STRIPE",
        ),
    },
    "timber_inn": {
        "width_range": (5.4, 7.6),
        "depth_range": (4.2, 5.6),
        "floors_range": (2, 3),
        "floor_h": 2.70,
        "roof_style": "gable",
        "pitch_deg": 25.0,
        "has_balcony_prob": 0.80,
        "has_awning_prob": 0.55,
        "has_ac_prob": 0.50,
        "has_signboard_prob": 0.75,
        "slots": DEFAULT_MODULAR_ARCH_SLOTS,
    },
}

_FACADE_NAMES: tuple[str, ...] = ("front", "back", "left", "right")
_ROOF_CLUTTER_KINDS: tuple[str, ...] = ("chimney", "water_tank", "vent_box")


# ---------------------------------------------------------------------------
# Pure-Python grammar & layout engine (unit-testable offline without bpy)
# ---------------------------------------------------------------------------


def generate_building_blueprint(
    seed: int,
    *,
    style: str = "machiya_townhouse",
    lod: str = "LOD0",
    width_x: float | None = None,
    depth_y: float | None = None,
    floors: int | None = None,
    floor_h: float | None = None,
    foundation_skirt_h: float = 0.0,
) -> dict[str, Any]:
    """Deterministically generate a 4-facade modular building blueprint (`LOD0` or `LOD1`)."""
    if style not in BUILDING_STYLE_PRESETS:
        raise ValueError(
            f"Unknown building style {style!r}; expected one of {tuple(BUILDING_STYLE_PRESETS)}"
        )
    if lod not in ("LOD0", "LOD1"):
        raise ValueError(f"Unknown LOD {lod!r}; expected 'LOD0' or 'LOD1'")

    preset = BUILDING_STYLE_PRESETS[style]
    rng = random.Random(int(seed))

    wx = (
        max(2.6, float(width_x))
        if width_x is not None
        else round(rng.uniform(*preset["width_range"]), 3)
    )
    dy = (
        max(2.4, float(depth_y))
        if depth_y is not None
        else round(rng.uniform(*preset["depth_range"]), 3)
    )
    f_lo, f_hi = preset["floors_range"]
    n_floors = max(1, int(floors)) if floors is not None else rng.randint(int(f_lo), int(f_hi))
    fh = max(2.2, float(floor_h)) if floor_h is not None else float(preset["floor_h"])

    facades: dict[str, dict[str, Any]] = {}
    for side in _FACADE_NAMES:
        wall_len = wx if side in ("front", "back") else dy
        n_bays = max(1, int(round(wall_len / 2.2)))
        floors_spec: list[list[str]] = []
        for fl_idx in range(n_floors):
            bay_kinds: list[str] = []
            for bay_idx in range(n_bays):
                if fl_idx == 0:
                    if side == "front":
                        kind = (
                            "shopfront"
                            if (bay_idx == 0 or style == "corner_shopfront")
                            else "lattice_window"
                        )
                    elif side == "back" and bay_idx == 0:
                        kind = "alley_door"
                    else:
                        kind = "lattice_window" if rng.random() < 0.72 else "recessed_window"
                else:
                    if side in ("front", "left", "right") and rng.random() < 0.65:
                        kind = "lattice_window"
                    elif side == "back" and rng.random() < 0.45:
                        kind = "clerestory_window"
                    else:
                        kind = "recessed_window"
                bay_kinds.append(kind)
            floors_spec.append(bay_kinds)

        has_balcony = (
            n_floors >= 2
            and side in ("front", "left", "right")
            and rng.random()
            < float(preset["has_balcony_prob"]) * (1.0 if side == "front" else 0.45)
        )
        has_eave = side == "front" or (n_floors >= 2 and rng.random() < 0.55)
        has_awning = (
            side == "front" and rng.random() < float(preset["has_awning_prob"]) and lod == "LOD0"
        )
        has_ac = side in ("back", "left", "right") and rng.random() < float(preset["has_ac_prob"])
        has_signboard = side == "front" and rng.random() < float(preset["has_signboard_prob"])
        facades[side] = {
            "wall_len_m": round(wall_len, 3),
            "bays": n_bays,
            "floors": floors_spec,
            "has_balcony": bool(has_balcony),
            "balcony_floor": 2 if has_balcony else None,
            "has_eave": bool(has_eave),
            "has_awning": bool(has_awning),
            "has_ac": bool(has_ac),
            "has_downspout": side in ("front", "back") or rng.random() < 0.5,
            "has_signboard": bool(has_signboard),
        }

    clutter_pick = [
        kind for kind in _ROOF_CLUTTER_KINDS if rng.random() < (0.65 if kind == "chimney" else 0.45)
    ]
    if not clutter_pick:
        clutter_pick = ["chimney"]

    return {
        "seed": int(seed),
        "style": style,
        "lod": lod,
        "width_x": wx,
        "depth_y": dy,
        "floors": n_floors,
        "floor_h": fh,
        "total_h": round(n_floors * fh, 3),
        "foundation_skirt_h": max(0.0, float(foundation_skirt_h)),
        "facades": facades,
        "roof": {
            "style": preset["roof_style"],
            "pitch_deg": float(preset["pitch_deg"]) + rng.uniform(-1.5, 1.5),
            "eave_overhang": 0.34 if lod == "LOD0" else 0.30,
            "ridge_cap_h": 0.10,
            "clutter": clutter_pick,
        },
        "slots": list(preset["slots"]),
    }


def _rects_overlap(
    a: tuple[float, float, float, float],
    b: tuple[float, float, float, float],
    *,
    pad: float = 0.0,
) -> bool:
    return not (
        a[1] + pad <= b[0] or b[1] + pad <= a[0] or a[3] + pad <= b[2] or b[3] + pad <= a[2]
    )


def plan_district_block_layout(
    center_xy: tuple[float, float] = (0.0, 0.0),
    *,
    inner_clear_rect: tuple[float, float, float, float] = (-6.0, 6.0, -5.5, 5.5),
    road_corridors: Sequence[tuple[float, float, float, float]] = (),
    ring_radii: Sequence[tuple[float, float, int]] = (
        (14.0, 26.0, 12),
        (28.0, 48.0, 16),
        (52.0, 82.0, 18),
    ),
    lod0_max_dist_m: float = 35.0,
    min_gap_m: float = 1.2,
    seed: int = 42,
) -> list[dict[str, Any]]:
    """Plan non-overlapping urban/suburban modular building plots around a hero district."""
    rng = random.Random(int(seed))
    cx0, cy0 = float(center_xy[0]), float(center_xy[1])
    style_names = tuple(BUILDING_STYLE_PRESETS.keys())

    accepted: list[dict[str, Any]] = []
    accepted_rects: list[tuple[float, float, float, float]] = []
    plot_idx = 0

    for ring_idx, (r_in, r_out, target_cnt) in enumerate(ring_radii):
        r_lo = max(6.0, float(r_in))
        r_hi = max(r_lo + 1.0, float(r_out))
        n_target = max(1, int(target_cnt))

        for slot_i in range(n_target):
            base_ang = (math.tau * slot_i) / float(n_target) + ring_idx * 0.21
            for _attempt in range(8):
                ang = base_ang + rng.uniform(-0.14, 0.14)
                rad = rng.uniform(r_lo, r_hi)
                px = cx0 + rad * math.cos(ang)
                py = cy0 + rad * math.sin(ang)

                style = style_names[(plot_idx + rng.randint(0, 3)) % len(style_names)]
                preset = BUILDING_STYLE_PRESETS[style]
                wx = round(rng.uniform(*preset["width_range"]), 3)
                dy = round(rng.uniform(*preset["depth_range"]), 3)
                f_lo, f_hi = preset["floors_range"]
                floors = rng.randint(int(f_lo), int(f_hi))

                # Snap orientation orthogonally toward center/nearest avenue with tiny variation
                inward_deg = math.degrees(math.atan2(-py + cy0, -px + cx0)) - 90.0
                snapped_deg = round(inward_deg / 90.0) * 90.0 + rng.uniform(-4.0, 4.0)

                # Conservative bounding square radius covering any rotation
                half_ext = 0.5 * math.hypot(wx, dy)
                rect = (px - half_ext, px + half_ext, py - half_ext, py + half_ext)

                if _rects_overlap(rect, inner_clear_rect, pad=min_gap_m):
                    continue
                if any(_rects_overlap(rect, cor, pad=min_gap_m * 0.6) for cor in road_corridors):
                    continue
                if any(_rects_overlap(rect, prev, pad=min_gap_m) for prev in accepted_rects):
                    continue

                dist_m = math.hypot(px - cx0, py - cy0)
                lod = "LOD0" if dist_m <= float(lod0_max_dist_m) else "LOD1"
                accepted.append(
                    {
                        "id": f"DistrictBlock_{plot_idx:03d}",
                        "cx": round(px, 3),
                        "cy": round(py, 3),
                        "width_x": wx,
                        "depth_y": dy,
                        "floors": floors,
                        "yaw_deg": round(snapped_deg, 2),
                        "style": style,
                        "lod": lod,
                        "dist_m": round(dist_m, 2),
                        "seed": int(seed) + plot_idx * 17 + 3,
                    }
                )
                accepted_rects.append(rect)
                plot_idx += 1
                break

    return accepted


# ---------------------------------------------------------------------------
# Blender 3D articulated geometry builders (bpy/bmesh deferred inside helpers)
# ---------------------------------------------------------------------------


def _facade_transform(
    side: str,
    width_x: float,
    depth_y: float,
    along: float,
    outward: float,
    z: float,
) -> tuple[tuple[float, float, float], float]:
    """Map facade-local `(along, outward, z)` coordinates to building-local `(x, y, z, yaw)`."""
    hx, hy = width_x * 0.5, depth_y * 0.5
    if side == "front":
        return ((along, -hy - outward, z), 0.0)
    if side == "back":
        return ((-along, hy + outward, z), 180.0)
    if side == "left":
        return ((-hx - outward, -along, z), -90.0)
    if side == "right":
        return ((hx + outward, along, z), 90.0)
    raise ValueError(f"Invalid facade side: {side!r}")


def _append_facade_opening_bay(
    bm: Any,
    side: str,
    width_x: float,
    depth_y: float,
    along: float,
    cz: float,
    kind: str,
    *,
    is_lod0: bool,
) -> None:
    """Append a true 3D recessed window, lattice bay, shopfront, or alley door onto `side`."""
    bev = 0.004 if is_lod0 else 0.0
    if kind == "shopfront":
        bay_w, bay_h = 1.48, 1.85
    elif kind == "alley_door":
        bay_w, bay_h = 0.92, 1.98
    elif kind == "clerestory_window":
        bay_w, bay_h = 1.05, 0.58
    else:
        bay_w, bay_h = 1.14, 1.06

    # Projecting frame jambs & lintel/sill create true shadow relief on all 4 facades
    frame_pos, yaw = _facade_transform(side, width_x, depth_y, along, 0.035, cz)
    frame_t = 0.065
    inner_w = max(0.3, bay_w - 2.0 * frame_t)
    inner_h = max(0.3, bay_h - 2.0 * frame_t)

    # Perimeter timber casing
    for sx in (-1.0, 1.0):
        j_pos, _ = _facade_transform(
            side, width_x, depth_y, along + sx * (bay_w - frame_t) * 0.5, 0.035, cz
        )
        gp.add_box(bm, j_pos, (frame_t, 0.11, bay_h), rot_deg=(0.0, 0.0, yaw), bevel=bev, mat_idx=1)
    for sz in (-1.0, 1.0):
        h_pos, _ = _facade_transform(
            side, width_x, depth_y, along, 0.035, cz + sz * (bay_h - frame_t) * 0.5
        )
        gp.add_box(
            bm, h_pos, (inner_w, 0.11, frame_t), rot_deg=(0.0, 0.0, yaw), bevel=bev, mat_idx=1
        )

    # Projecting sill & header lintel
    sill_pos, _ = _facade_transform(side, width_x, depth_y, along, 0.065, cz - bay_h * 0.5 - 0.03)
    gp.add_box(
        bm,
        sill_pos,
        (bay_w + 0.14, 0.16, 0.065),
        rot_deg=(0.0, 0.0, yaw),
        bevel=bev,
        mat_idx=2,
    )
    lintel_pos, _ = _facade_transform(
        side, width_x, depth_y, along, 0.055, cz + bay_h * 0.5 + 0.045
    )
    gp.add_box(
        bm,
        lintel_pos,
        (bay_w + 0.12, 0.14, 0.085),
        rot_deg=(0.0, 0.0, yaw),
        bevel=bev,
        mat_idx=1,
    )

    if kind == "alley_door":
        door_pos, _ = _facade_transform(side, width_x, depth_y, along, 0.005, cz - 0.02)
        gp.add_box(
            bm, door_pos, (inner_w, 0.05, inner_h), rot_deg=(0.0, 0.0, yaw), bevel=bev, mat_idx=1
        )
        if is_lod0:
            pane_pos, _ = _facade_transform(
                side, width_x, depth_y, along, 0.02, cz + inner_h * 0.22
            )
            gp.add_box(
                bm,
                pane_pos,
                (inner_w * 0.52, 0.03, inner_h * 0.26),
                rot_deg=(0.0, 0.0, yaw),
                mat_idx=4,
            )
    else:
        # Recessed glowing/reflective window glass (`mat_idx=4`)
        glass_pos, _ = _facade_transform(side, width_x, depth_y, along, 0.004, cz)
        gp.add_box(bm, glass_pos, (inner_w, 0.04, inner_h), rot_deg=(0.0, 0.0, yaw), mat_idx=4)
        # Center mullion shared across LOD0/LOD1 for crisp window division
        gp.add_box(bm, frame_pos, (0.04, 0.06, inner_h), rot_deg=(0.0, 0.0, yaw), mat_idx=1)
        if is_lod0 and kind in ("lattice_window", "shopfront"):
            # Fine wooden koshi lattice slats in close/mid LOD0
            for m_off in (-inner_w * 0.28, inner_w * 0.28):
                bar_pos, _ = _facade_transform(side, width_x, depth_y, along + m_off, 0.05, cz)
                gp.add_box(bm, bar_pos, (0.03, 0.045, inner_h), rot_deg=(0.0, 0.0, yaw), mat_idx=1)


def _append_facade_attachments(
    bm: Any,
    side: str,
    spec: dict[str, Any],
    width_x: float,
    depth_y: float,
    floors: int,
    floor_h: float,
    *,
    is_lod0: bool,
) -> None:
    """Add rain eaves (`hisashi`), balconies, AC units, downspouts, awnings & signboards."""
    wall_len = float(spec["wall_len_m"])
    bev = 0.004 if is_lod0 else 0.0

    # Ground-floor projecting rain eave or striped shop awning
    if floors >= 2 and spec.get("has_eave"):
        ez = floor_h - 0.06
        eave_d = 0.66 if side == "front" else 0.48
        eave_pos, yaw = _facade_transform(side, width_x, depth_y, 0.0, eave_d * 0.45, ez)
        # Outward-tilted eave overhang
        tilt = (16.0, 0.0, yaw) if side in ("front", "back") else (0.0, 0.0, yaw)
        if side in ("front", "back"):
            gp.add_box(
                bm,
                eave_pos,
                (wall_len + 0.14, eave_d, 0.08),
                rot_deg=(16.0 if side == "front" else -16.0, 0.0, yaw),
                bevel=bev,
                mat_idx=6 if spec.get("has_awning") else 3,
            )
        else:
            gp.add_box(
                bm,
                eave_pos,
                (wall_len + 0.14, eave_d, 0.08),
                rot_deg=(0.0, 0.0, yaw),
                bevel=bev,
                mat_idx=3,
            )
            del tilt
        if is_lod0:
            for bx in (-wall_len * 0.36, 0.0, wall_len * 0.36):
                br_pos, _ = _facade_transform(side, width_x, depth_y, bx, 0.18, ez - 0.15)
                gp.add_box(
                    bm, br_pos, (0.08, 0.34, 0.14), rot_deg=(0.0, 0.0, yaw), bevel=bev, mat_idx=1
                )

    # Upper-floor slatted balcony railing on `LOD0` or solid parapet balcony on `LOD1`
    if floors >= 2 and spec.get("has_balcony"):
        bz = floor_h + 0.12
        bal_w = min(wall_len * 0.64, 2.8)
        deck_pos, yaw = _facade_transform(side, width_x, depth_y, 0.0, 0.34, bz)
        gp.add_box(bm, deck_pos, (bal_w, 0.68, 0.09), rot_deg=(0.0, 0.0, yaw), bevel=bev, mat_idx=1)
        rail_pos, _ = _facade_transform(side, width_x, depth_y, 0.0, 0.64, bz + 0.44)
        gp.add_box(bm, rail_pos, (bal_w, 0.06, 0.07), rot_deg=(0.0, 0.0, yaw), bevel=bev, mat_idx=1)
        for sx in (-bal_w * 0.46, bal_w * 0.46):
            post_pos, _ = _facade_transform(side, width_x, depth_y, sx, 0.64, bz + 0.22)
            gp.add_box(bm, post_pos, (0.06, 0.06, 0.44), rot_deg=(0.0, 0.0, yaw), mat_idx=1)
        if is_lod0:
            n_bars = max(4, int(bal_w / 0.24))
            for bi in range(n_bars):
                off = -bal_w * 0.40 + (bal_w * 0.80 * bi) / max(1, n_bars - 1)
                picket_pos, _ = _facade_transform(side, width_x, depth_y, off, 0.64, bz + 0.22)
                gp.add_box(bm, picket_pos, (0.032, 0.032, 0.40), rot_deg=(0.0, 0.0, yaw), mat_idx=1)

    # Exterior AC condenser box + steel wall brackets
    if spec.get("has_ac"):
        ac_z = floor_h * (1.28 if floors >= 2 else 0.72)
        ac_along = wall_len * 0.32
        ac_pos, yaw = _facade_transform(side, width_x, depth_y, ac_along, 0.18, ac_z)
        gp.add_box(bm, ac_pos, (0.68, 0.28, 0.48), rot_deg=(0.0, 0.0, yaw), bevel=bev, mat_idx=5)
        if is_lod0:
            grille_pos, _ = _facade_transform(side, width_x, depth_y, ac_along - 0.10, 0.325, ac_z)
            gp.add_cylinder(
                bm,
                grille_pos,
                0.17,
                0.17,
                0.02,
                segments=12,
                rot_deg=(90.0, 0.0, yaw),
                mat_idx=1,
            )

    # Vertical hanging signboard on front facade
    if spec.get("has_signboard"):
        sz = min(floors * floor_h - 0.6, floor_h * 1.15)
        sign_pos, yaw = _facade_transform(side, width_x, depth_y, wall_len * 0.40, 0.26, sz)
        gp.add_box(bm, sign_pos, (0.14, 0.42, 1.12), rot_deg=(0.0, 0.0, yaw), bevel=bev, mat_idx=6)

    # Exterior vertical rainwater downspout
    if spec.get("has_downspout"):
        pipe_h = floors * floor_h
        dp_pos, _ = _facade_transform(side, width_x, depth_y, -wall_len * 0.45, 0.055, pipe_h * 0.5)
        gp.add_cylinder(bm, dp_pos, 0.032, 0.032, pipe_h, segments=8 if is_lod0 else 6, mat_idx=5)


def _append_rooftop_silhouette_props(
    bm: Any,
    width_x: float,
    depth_y: float,
    roof_eave_z: float,
    ridge_top_z: float,
    clutter: Sequence[str],
    *,
    is_lod0: bool,
) -> None:
    """Add chimneys, elevated water tanks, and rooftop vents so skyline silhouettes read richly."""
    bev = 0.008 if is_lod0 else 0.0
    if "chimney" in clutter:
        cx = -width_x * 0.28
        cy = depth_y * 0.22
        chim_h = max(0.75, (ridge_top_z - roof_eave_z) * 0.72 + 0.55)
        gp.add_box_bottom(bm, cx, cy, roof_eave_z - 0.05, 0.48, 0.48, chim_h, bevel=bev, mat_idx=2)
        gp.add_box_bottom(
            bm, cx, cy, roof_eave_z + chim_h - 0.05, 0.58, 0.58, 0.10, bevel=bev, mat_idx=3
        )
    if "water_tank" in clutter:
        # Articulated ridge vent dormer / cupola sitting cleanly across roof ridge (zero clipping)
        dx = width_x * 0.14
        dy = depth_y * 0.16
        cz = roof_eave_z + (ridge_top_z - roof_eave_z) * 0.56
        gp.add_box_bottom(bm, dx, dy, cz - 0.18, 0.72, 0.68, 0.74, bevel=bev, mat_idx=0)
        gp.add_box_bottom(bm, dx, dy, cz + 0.56, 0.92, 0.88, 0.10, bevel=bev, mat_idx=3)
        for sy in (-0.35, 0.35):
            gp.add_box(bm, (dx, dy + sy, cz + 0.24), (0.44, 0.04, 0.32), mat_idx=1)
    if "vent_box" in clutter:
        vx = 0.0
        vy = -depth_y * 0.24
        vz = roof_eave_z + (ridge_top_z - roof_eave_z) * 0.35
        gp.add_box_bottom(bm, vx, vy, vz, 0.54, 0.44, 0.34, bevel=bev, mat_idx=5)


def append_modular_building_to_bmesh(
    bm: Any,
    blueprint: dict[str, Any],
    *,
    offset_xyz: tuple[float, float, float] = (0.0, 0.0, 0.0),
    yaw_deg: float = 0.0,
) -> dict[str, int]:
    """Append an articulated 4-facade modular building into `bm` at `offset_xyz` and `yaw_deg`."""
    import bmesh
    from mathutils import Euler, Matrix, Vector

    wx = float(blueprint["width_x"])
    dy = float(blueprint["depth_y"])
    floors = int(blueprint["floors"])
    fh = float(blueprint["floor_h"])
    total_h = floors * fh
    skirt_h = max(0.0, float(blueprint.get("foundation_skirt_h", 0.0)))
    is_lod0 = blueprint.get("lod", "LOD0") == "LOD0"
    bev = 0.008 if is_lod0 else 0.0

    local_bm = bmesh.new()

    # 0. Downward slope-retaining foundation skirt + stepped granite plinth (`0..0.46m`)
    if skirt_h > 1e-4:
        gp.add_box_bottom(
            local_bm,
            0.0,
            0.0,
            -skirt_h,
            wx + 0.16,
            dy + 0.16,
            skirt_h + 0.04,
            bevel=bev,
            mat_idx=2,
        )
    gp.add_box_bottom(local_bm, 0.0, 0.0, 0.0, wx + 0.10, dy + 0.10, 0.46, bevel=bev, mat_idx=2)
    gp.add_box_bottom(local_bm, 0.0, 0.0, 0.46, wx, dy, total_h - 0.46, bevel=bev, mat_idx=0)

    # 1. Corner timber pilasters & perimeter floor belt beams wrapping ALL 4 facades
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            gp.add_box_bottom(
                local_bm,
                sx * (wx * 0.5),
                sy * (dy * 0.5),
                0.46,
                0.15,
                0.15,
                total_h - 0.46,
                bevel=bev * 0.6,
                mat_idx=1,
            )
    for fl in range(1, floors + 1):
        bz = fl * fh - 0.07
        gp.add_box_bottom(
            local_bm, 0.0, 0.0, bz, wx + 0.14, dy + 0.14, 0.11, bevel=bev * 0.5, mat_idx=1
        )

    # 2. All 4 facades: window/door/shopfront bays + balconies/eaves/AC/downspouts
    for side in _FACADE_NAMES:
        f_spec = blueprint["facades"][side]
        wall_len = float(f_spec["wall_len_m"])
        n_bays = max(1, int(f_spec["bays"]))
        usable = max(0.8, wall_len - 1.1)
        for fl_idx, bay_kinds in enumerate(f_spec["floors"]):
            z_base = fl_idx * fh
            for bay_i, kind in enumerate(bay_kinds):
                along = 0.0 if n_bays == 1 else -usable * 0.5 + (usable * bay_i) / float(n_bays - 1)
                cz = z_base + (0.98 if kind in ("alley_door", "shopfront") else fh * 0.56)
                _append_facade_opening_bay(local_bm, side, wx, dy, along, cz, kind, is_lod0=is_lod0)
        _append_facade_attachments(local_bm, side, f_spec, wx, dy, floors, fh, is_lod0=is_lod0)

    # 3. Articulated pitched/hipped roof (guaranteed outward-sloped via add_safe_pitched_roof)
    roof_cfg = blueprint["roof"]
    if roof_cfg["style"] == "parapet_pitched":
        gp.add_box_bottom(local_bm, 0.0, 0.0, total_h, wx + 0.12, 0.16, 0.36, bevel=bev, mat_idx=0)
        # Parapet front & back coping strips around pitched interior roof
        for sy in (-dy * 0.5, dy * 0.5):
            gp.add_box_bottom(
                local_bm, 0.0, sy, total_h, wx + 0.14, 0.16, 0.34, bevel=bev, mat_idx=2
            )
    ridge_top_z = gp.add_safe_pitched_roof(
        local_bm,
        (0.0, 0.0),
        span_x=wx + 0.10,
        length_y=dy + 0.10,
        z_eave=total_h,
        pitch_deg=float(roof_cfg["pitch_deg"]),
        eave_overhang=float(roof_cfg["eave_overhang"]),
        thickness=0.13,
        ridge_cap_h=float(roof_cfg["ridge_cap_h"]),
        add_fascia=True,
        add_rafters=is_lod0,
        seal_gables=True,
        mat_roof=3,
        mat_trim=1,
        mat_gable=0,
    )
    if roof_cfg["style"] == "hipped":
        # Hipped front/back sloped apron skirt for architectural silhouette variety
        for sy in (-1.0, 1.0):
            gp.add_box(
                local_bm,
                (0.0, sy * (dy * 0.44), total_h + 0.24),
                (wx * 0.88, 0.85, 0.12),
                rot_deg=(-sy * 22.0, 0.0, 0.0),
                bevel=bev,
                mat_idx=3,
            )

    _append_rooftop_silhouette_props(
        local_bm,
        wx,
        dy,
        total_h,
        ridge_top_z,
        roof_cfg.get("clutter", ()),
        is_lod0=is_lod0,
    )

    # Apply UV + transform local_bm into target bm
    gp.apply_box_uv(local_bm, uv_scale=1.0)
    bmesh.ops.recalc_face_normals(local_bm, faces=local_bm.faces)
    xf = (
        Matrix.Translation(Vector(tuple(float(v) for v in offset_xyz)))
        @ Euler((0.0, 0.0, math.radians(float(yaw_deg))), "XYZ").to_matrix().to_4x4()
    )
    bmesh.ops.transform(local_bm, matrix=xf, verts=local_bm.verts)

    uv_dst = bm.loops.layers.uv.verify()
    uv_src = local_bm.loops.layers.uv.verify()
    v_map: dict[Any, Any] = {}
    for v in local_bm.verts:
        v_map[v] = bm.verts.new(v.co)
    for f in local_bm.faces:
        nf = bm.faces.new([v_map[v] for v in f.verts])
        nf.material_index = f.material_index
        nf.smooth = f.smooth
        for l_src, l_dst in zip(f.loops, nf.loops, strict=True):
            l_dst[uv_dst].uv = l_src[uv_src].uv

    added_verts = len(local_bm.verts)
    added_faces = len(local_bm.faces)
    local_bm.free()
    return {"verts": added_verts, "faces": added_faces}


def build_modular_building_mesh(
    name: str,
    blueprint: dict[str, Any],
    *,
    slots: Sequence[str] | None = None,
    collection: Any | None = None,
) -> Any:
    """Build a standalone articulated modular building mesh object from `blueprint`."""
    import bmesh
    import bpy

    bm = bmesh.new()
    append_modular_building_to_bmesh(bm, blueprint)
    slot_list = (
        list(slots)
        if slots is not None
        else list(blueprint.get("slots", DEFAULT_MODULAR_ARCH_SLOTS))
    )
    is_lod0 = blueprint.get("lod", "LOD0") == "LOD0"
    return gp.build_mesh_object(
        name,
        bm,
        slot_list,
        collection=collection or bpy.context.scene.collection,
        uv_scale=1.0,
        smooth_shading=True,
        add_weighted_normals=is_lod0,
        auto_sharp_angle_deg=35.0,
    )


def build_instanced_building_district(
    name: str,
    plot_specs: Sequence[dict[str, Any]],
    *,
    template_variants: int = 6,
    height_fn: Callable[[float, float], float] | None = None,
    slots: Sequence[str] | None = None,
    collection: Any | None = None,
) -> dict[str, Any]:
    """Spawn a VRAM-safe instanced architectural district using shared `LOD0`/`LOD1` Mesh pools."""
    import bpy

    target_col = collection or bpy.context.scene.collection
    n_variants = max(1, int(template_variants))
    mesh_pool: dict[tuple[str, int], Any] = {}
    created_objs: list[Any] = []
    lod0_count = 0
    lod1_count = 0

    terrain_skirt = 0.0
    if height_fn is not None and plot_specs:
        max_drop = 0.0
        for plot in plot_specs:
            pcx, pcy = float(plot["cx"]), float(plot["cy"])
            zc = float(height_fn(pcx, pcy))
            half_r = 0.5 * math.hypot(float(plot["width_x"]), float(plot["depth_y"])) + 0.65
            min_corner = min(
                float(height_fn(pcx + sx * half_r, pcy + sy * half_r))
                for sx in (-1.0, 1.0)
                for sy in (-1.0, 1.0)
            )
            max_drop = max(max_drop, zc - min_corner)
        terrain_skirt = round(max(2.0, max_drop + 0.45), 3)

    for idx, plot in enumerate(plot_specs):
        lod = str(plot.get("lod", "LOD0"))
        style = str(plot.get("style", "machiya_townhouse"))
        variant_idx = idx % n_variants
        pool_key = (f"{lod}_{style}", variant_idx)

        if pool_key not in mesh_pool:
            bp = generate_building_blueprint(
                int(plot.get("seed", idx + 10)),
                style=style,
                lod=lod,
                width_x=float(plot["width_x"]),
                depth_y=float(plot["depth_y"]),
                floors=int(plot["floors"]),
                foundation_skirt_h=terrain_skirt,
            )
            tpl_name = f"{name}_Tpl_{lod}_{style}_{variant_idx}"
            tpl_obj = build_modular_building_mesh(tpl_name, bp, slots=slots, collection=target_col)
            shared_mesh = tpl_obj.data
            bpy.data.objects.remove(tpl_obj, do_unlink=True)
            mesh_pool[pool_key] = shared_mesh

        shared_mesh = mesh_pool[pool_key]
        cx, cy = float(plot["cx"]), float(plot["cy"])
        z_ground = float(height_fn(cx, cy)) if height_fn is not None else 0.0

        inst = bpy.data.objects.new(str(plot.get("id", f"{name}_{idx:03d}")), shared_mesh)
        inst.location = (cx, cy, z_ground)
        inst.rotation_euler = (0.0, 0.0, math.radians(float(plot.get("yaw_deg", 0.0))))
        target_col.objects.link(inst)
        created_objs.append(inst)

        if lod == "LOD0":
            lod0_count += 1
        else:
            lod1_count += 1

    return {
        "objects": created_objs,
        "unique_meshes": len(mesh_pool),
        "instance_count": len(created_objs),
        "lod0_count": lod0_count,
        "lod1_count": lod1_count,
    }
