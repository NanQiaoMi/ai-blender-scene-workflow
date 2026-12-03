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
# 0: wall plaster/brick/charred timber, 1: timber trim, 2: stone plinth, 3: roof tile,
# 4: interior window, 5: wrought iron / metal, 6: awning stripe / greenery, 7: lit signboard,
# 8: warm porch lantern washi diffuser
DEFAULT_MODULAR_ARCH_SLOTS: tuple[str, ...] = (
    "SLOT_DISTRICT_PLASTER",
    "SLOT_AGED_CEDAR",
    "SLOT_STONE_PLINTH",
    "SLOT_ROOF_TILE",
    "SLOT_DISTRICT_WINDOW",
    "SLOT_WROUGHT_IRON",
    "SLOT_AWNING_STRIPE",
    "SLOT_LIT_SIGNBOX",
    "SLOT_LANTERN_WASHI",
)

BUILDING_STYLE_PRESETS: dict[str, dict[str, Any]] = {
    "machiya_townhouse": {
        "width_range": (4.4, 5.8),
        "depth_range": (3.4, 4.4),
        "floors_range": (2, 2),
        "floor_h": 2.55,
        "roof_style": "gable",
        "pitch_deg": 24.0,
        "has_balcony_prob": 0.45,
        "has_awning_prob": 0.30,
        "has_ac_prob": 0.60,
        "has_signboard_prob": 0.45,
        "slots": (
            "SLOT_YAKISUGI_CHARRED",
            "SLOT_AGED_CEDAR",
            "SLOT_STONE_PLINTH",
            "SLOT_ROOF_TILE",
            "SLOT_DISTRICT_WINDOW",
            "SLOT_WROUGHT_IRON",
            "SLOT_AWNING_STRIPE",
            "SLOT_LIT_SIGNBOX",
            "SLOT_LANTERN_WASHI",
        ),
    },
    "corner_shopfront": {
        "width_range": (5.0, 6.6),
        "depth_range": (4.0, 5.2),
        "floors_range": (2, 3),
        "floor_h": 2.65,
        "roof_style": "flat_parapet",
        "pitch_deg": 20.0,
        "has_balcony_prob": 0.55,
        "has_awning_prob": 0.90,
        "has_ac_prob": 0.70,
        "has_signboard_prob": 0.90,
        "slots": (
            "SLOT_DISTRICT_BRICK",
            "SLOT_DARK_OAK",
            "SLOT_STONE_PLINTH",
            "SLOT_ROOF_TILE",
            "SLOT_DISTRICT_WINDOW",
            "SLOT_WROUGHT_IRON",
            "SLOT_AWNING_STRIPE",
            "SLOT_LIT_SIGNBOX",
            "SLOT_LANTERN_WASHI",
        ),
    },
    "brick_courtyard_house": {
        "width_range": (5.0, 6.8),
        "depth_range": (3.8, 4.8),
        "floors_range": (2, 3),
        "floor_h": 2.60,
        "roof_style": "hipped",
        "pitch_deg": 23.0,
        "has_balcony_prob": 0.45,
        "has_awning_prob": 0.15,
        "has_ac_prob": 0.60,
        "has_signboard_prob": 0.25,
        "slots": (
            "SLOT_DISTRICT_BRICK",
            "SLOT_AGED_CEDAR",
            "SLOT_STONE_PLINTH",
            "SLOT_ROOF_TILE",
            "SLOT_DISTRICT_WINDOW",
            "SLOT_WROUGHT_IRON",
            "SLOT_AWNING_STRIPE",
            "SLOT_LIT_SIGNBOX",
            "SLOT_LANTERN_WASHI",
        ),
    },
    "timber_inn": {
        "width_range": (5.2, 7.2),
        "depth_range": (4.0, 5.2),
        "floors_range": (2, 3),
        "floor_h": 2.68,
        "roof_style": "gable",
        "pitch_deg": 25.0,
        "has_balcony_prob": 0.85,
        "has_awning_prob": 0.45,
        "has_ac_prob": 0.50,
        "has_signboard_prob": 0.80,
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
        # Corner-safe bay count keeps >= 0.80m margin at corners so adjacent wall windows clear
        n_bays = 1 if wall_len < 4.55 else (2 if wall_len < 6.30 else 3)
        # Restrict balconies to front facade (or wide back facades) so tight alleys stay clear
        has_balcony = n_floors >= 2 and (
            (side == "front" and rng.random() < float(preset["has_balcony_prob"]))
            or (side == "back" and wall_len >= 5.0 and rng.random() < 0.20)
        )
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
                elif fl_idx == 1 and has_balcony and bay_idx == n_bays // 2:
                    # Every balcony floor MUST open via a full-height sliding balcony door
                    kind = "balcony_door"
                else:
                    if side in ("front", "left", "right") and rng.random() < 0.65:
                        kind = "lattice_window"
                    elif side == "back" and rng.random() < 0.45:
                        kind = "clerestory_window"
                    else:
                        kind = "recessed_window"
                bay_kinds.append(kind)
            floors_spec.append(bay_kinds)

        has_eave = side == "front" or (n_floors >= 2 and rng.random() < 0.55)
        has_awning = (
            side == "front" and rng.random() < float(preset["has_awning_prob"]) and lod == "LOD0"
        )
        # Mount AC units cleanly on ground-level blank corner piers (never overlapping windows)
        has_ac = (
            side in ("back", "left", "right")
            and wall_len >= 3.2
            and rng.random() < float(preset["has_ac_prob"])
        )
        has_signboard = side == "front" and rng.random() < float(preset["has_signboard_prob"])
        has_porch_lantern = side == "front"
        has_meter_box = side in ("left", "right", "back") and lod == "LOD0"
        has_window_hoods = lod == "LOD0" and n_floors >= 2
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
            "has_porch_lantern": bool(has_porch_lantern),
            "has_meter_box": bool(has_meter_box),
            "has_window_hoods": bool(has_window_hoods),
        }

    clutter_pick = [
        kind for kind in _ROOF_CLUTTER_KINDS if rng.random() < (0.65 if kind == "chimney" else 0.45)
    ]
    if not clutter_pick:
        clutter_pick = ["chimney"]

    has_antenna = preset["roof_style"] == "flat_parapet" or (lod == "LOD0" and rng.random() < 0.45)
    has_tile_ribs = lod == "LOD0" and preset["roof_style"] != "flat_parapet"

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
            "has_antenna": bool(has_antenna),
            "has_tile_ribs": bool(has_tile_ribs),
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


def _subtract_intervals(
    span: tuple[float, float], cuts: Sequence[tuple[float, float]], *, min_len: float = 1.4
) -> list[tuple[float, float]]:
    """Split a 1D `[a, b]` wall span around open shopfront intervals, dropping tiny stubs."""
    spans = [(float(span[0]), float(span[1]))]
    for c0, c1 in cuts:
        next_spans: list[tuple[float, float]] = []
        for s0, s1 in spans:
            if c1 <= s0 or c0 >= s1:
                next_spans.append((s0, s1))
            else:
                if c0 > s0:
                    next_spans.append((s0, min(s1, c0)))
                if c1 < s1:
                    next_spans.append((max(s0, c1), s1))
        spans = next_spans
    return [(round(s0, 3), round(s1, 3)) for s0, s1 in spans if (s1 - s0) >= float(min_len)]


def plan_parcel_street_grid(
    *,
    hero_clear_rect: tuple[float, float, float, float] = (-10.8, 10.8, -3.5, 9.2),
    south_road_y: tuple[float, float] = (-10.2, -2.4),
    west_road_x: tuple[float, float] = (-10.6, -2.8),
    district_extent_m: float = 34.0,
    alley_gap_m: float = 1.1,
    wall_setback_m: float = 1.65,
    open_shopfront_gaps: bool = True,
    seed: int = 42,
) -> dict[str, Any]:
    """Plan street-front parcel rows lining a 4-way crossroad + set-back courtyard walls."""
    rng = random.Random(int(seed))
    ext = max(24.0, float(district_extent_m))
    gap = max(0.6, float(alley_gap_m))
    sy0, sy1 = float(south_road_y[0]), float(south_road_y[1])
    wx0, wx1 = float(west_road_x[0]), float(west_road_x[1])
    corridors = [
        (-ext - 12.0, ext + 12.0, sy0, sy1),
        (wx0, wx1, -ext - 12.0, ext + 12.0),
    ]
    style_cycle = (
        "corner_shopfront",
        "machiya_townhouse",
        "timber_inn",
        "brick_courtyard_house",
    )

    plots: list[dict[str, Any]] = []
    parcel_rects: list[tuple[float, float, float, float]] = []
    idx = 0

    def _try_add(cx: float, cy: float, yaw: float, preferred_style: str | None = None) -> bool:
        nonlocal idx
        style = preferred_style or style_cycle[idx % len(style_cycle)]
        preset = BUILDING_STYLE_PRESETS[style]
        wx = round(rng.uniform(*preset["width_range"]), 3)
        dy = round(rng.uniform(*preset["depth_range"]), 3)
        f_lo, f_hi = preset["floors_range"]
        floors = rng.randint(int(f_lo), int(f_hi))

        # Exact axis-aligned footprint under 0/90/180/270 deg snap
        rot_90 = int(round(yaw / 90.0)) % 2 != 0
        fx, fy = (dy, wx) if rot_90 else (wx, dy)
        rect = (cx - fx * 0.5, cx + fx * 0.5, cy - fy * 0.5, cy + fy * 0.5)

        if not (-ext <= rect[0] and rect[1] <= ext and -ext <= rect[2] and rect[3] <= ext):
            return False
        if _rects_overlap(rect, hero_clear_rect, pad=gap):
            return False
        if any(_rects_overlap(rect, cor, pad=1.35) for cor in corridors):
            return False
        if any(_rects_overlap(rect, prev, pad=gap) for prev in parcel_rects):
            return False

        dist_m = math.hypot(cx, cy)
        plots.append(
            {
                "id": f"ParcelBlock_{idx:03d}",
                "cx": round(cx, 3),
                "cy": round(cy, 3),
                "width_x": wx,
                "depth_y": dy,
                "floors": floors,
                "yaw_deg": float(round(yaw, 2)),
                "style": style,
                "lod": "LOD0" if dist_m <= 28.0 else "LOD1",
                "dist_m": round(dist_m, 2),
                "seed": int(seed) + idx * 19 + 5,
            }
        )
        parcel_rects.append(rect)
        idx += 1
        return True

    y_n0 = sy1 + 4.55
    y_n1 = y_n0 + 8.4
    y_n2 = y_n0 + 16.6
    y_n3 = y_n0 + 24.8
    y_s0 = sy0 - 4.55
    y_s1 = y_s0 - 8.4
    y_s2 = y_s0 - 16.6
    x_w0 = wx0 - 4.55
    x_w1 = x_w0 - 8.4
    x_w2 = x_w0 - 16.4
    x_e0 = wx1 + 4.55

    # 1. North-East Block (East of hero courtyard along South Ave + back rows north of hero)
    for x in (13.6, 20.6, 27.6):
        _try_add(x, y_n0, 0.0, "corner_shopfront" if x < 16.0 else None)
    for y in (y_n1 + 1.0, y_n2 + 0.8, y_n3):
        for x in (x_e0, x_e0 + 7.6, x_e0 + 15.4, x_e0 + 23.0):
            if y < y_n1 + 4.0 and x <= x_e0 + 1.0:
                _try_add(x, y, 90.0)
            else:
                _try_add(x, y, 0.0)

    # 2. North-West Block (Facing East onto West Ave + facing South onto South Ave + inner rows)
    for y in (y_n0, y_n1, y_n2, y_n3):
        _try_add(x_w0, y, 90.0, "corner_shopfront" if y <= y_n0 + 1.5 else None)
    for x in (x_w1, x_w2):
        _try_add(x, y_n0, 0.0)
    for y in (y_n1, y_n2, y_n3):
        for x in (x_w1, x_w2):
            _try_add(x, y, 0.0)

    # 3. South-East Block (Facing North onto South Ave + facing West onto West Ave + inner rows)
    for x in (x_e0, x_e0 + 7.6, x_e0 + 15.4, x_e0 + 23.2):
        _try_add(x, y_s0, 180.0, "corner_shopfront" if x <= x_e0 + 8.0 else None)
    for y in (y_s1, y_s2):
        _try_add(x_e0, y, -90.0)
        for x in (x_e0 + 8.6, x_e0 + 16.6, x_e0 + 24.4):
            _try_add(x, y, 180.0)

    # 4. South-West Block (Facing corner avenues + inner courtyard rows)
    for y in (y_s0, y_s1, y_s2):
        _try_add(x_w0, y, 90.0, "corner_shopfront" if y >= y_s0 - 1.5 else None)
    for x in (x_w1, x_w2):
        _try_add(x, y_s0, 180.0)
        for y in (y_s1, y_s2):
            _try_add(x, y, 180.0)

    # Perimeter garden/alley brick walls set back `>= 1.65m` from curbs + open shopfront portals
    setback = max(0.9, float(wall_setback_m))
    ne_wall_x0 = max(float(hero_clear_rect[1]) + 0.2, wx1 + setback)
    ne_west_y0 = float(hero_clear_rect[3]) + 0.3
    shop_rects = [
        r for p, r in zip(plots, parcel_rects, strict=True) if p.get("style") == "corner_shopfront"
    ]

    def _carve_h_wall(
        y_line: float, x0: float, x1: float
    ) -> list[tuple[float, float, float, float]]:
        if not open_shopfront_gaps:
            return [(x0, y_line, x1, y_line)] if (x1 - x0) >= 0.5 else []
        cuts = [
            (r[0] - 0.55, r[1] + 0.55)
            for r in shop_rects
            if min(abs(r[2] - y_line), abs(r[3] - y_line)) < 6.5
        ]
        return [(a, y_line, b, y_line) for a, b in _subtract_intervals((x0, x1), cuts, min_len=1.5)]

    def _carve_v_wall(
        x_line: float, y0: float, y1: float
    ) -> list[tuple[float, float, float, float]]:
        if not open_shopfront_gaps:
            return [(x_line, y0, x_line, y1)] if (y1 - y0) >= 0.5 else []
        cuts = [
            (r[2] - 0.55, r[3] + 0.55)
            for r in shop_rects
            if min(abs(r[0] - x_line), abs(r[1] - x_line)) < 6.5
        ]
        return [(x_line, a, x_line, b) for a, b in _subtract_intervals((y0, y1), cuts, min_len=1.5)]

    courtyard_wall_segments: list[tuple[float, float, float, float]] = [
        *_carve_h_wall(sy1 + setback, ne_wall_x0, ext - 2.5),
        *_carve_h_wall(sy1 + setback, -ext + 2.5, wx0 - setback),
        *_carve_h_wall(sy0 - setback, wx1 + setback, ext - 2.5),
        *_carve_h_wall(sy0 - setback, -ext + 2.5, wx0 - setback),
        *_carve_v_wall(wx0 - setback, sy1 + setback, ext - 2.5),
        *_carve_v_wall(wx0 - setback, -ext + 2.5, sy0 - setback),
        *_carve_v_wall(wx1 + setback, ne_west_y0, ext - 2.5),
        *_carve_v_wall(wx1 + setback, -ext + 2.5, sy0 - setback),
    ]
    courtyard_wall_specs: list[dict[str, Any]] = []
    for sx0, sy_0, sx1, sy_1 in courtyard_wall_segments:
        seg_len = math.hypot(sx1 - sx0, sy_1 - sy_0)
        courtyard_wall_specs.append(
            {
                "start_xy": (sx0, sy_0),
                "end_xy": (sx1, sy_1),
                "length_m": round(seg_len, 3),
                "gate_t": 0.5 if seg_len >= 5.2 else None,
            }
        )

    return {
        "plots": plots,
        "parcel_rects": parcel_rects,
        "courtyard_wall_segments": courtyard_wall_segments,
        "courtyard_wall_specs": courtyard_wall_specs,
        "road_corridors": corridors,
    }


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


def compute_vertical_face_uv_right(normal_xy: tuple[float, float]) -> tuple[float, float]:
    """Return horizontal right-hand tangent `(ux, uy)` when looking inward at a vertical face."""
    nx, ny = float(normal_xy[0]), float(normal_xy[1])
    nlen = math.hypot(nx, ny)
    if nlen <= 1e-6:
        return (1.0, 0.0)
    # Viewing toward `-N` from outside: viewer right = (-ny, nx)
    return (round(-ny / nlen, 6), round(nx / nlen, 6))


def _assign_uv_quad_box(
    bm: Any,
    faces: Sequence[Any],
    center: tuple[float, float, float],
    width: float,
    height: float,
    yaw_deg: float,
    *,
    orient_by_face_normal: bool = False,
) -> None:
    """Assign upright `[0, 1] x [0, 1]` local UVs to a window glass pane aligned by `yaw_deg`."""
    uv_layer = bm.loops.layers.uv.verify()
    ang = math.radians(float(yaw_deg))
    default_ux, default_uy = math.cos(ang), math.sin(ang)
    hw = max(0.05, float(width) * 0.5)
    hh = max(0.05, float(height) * 0.5)
    cx, cy, cz = float(center[0]), float(center[1]), float(center[2])

    for face in faces:
        ux, uy = default_ux, default_uy
        if orient_by_face_normal:
            face.normal_update()
            if abs(float(face.normal.z)) < 0.7:
                ux, uy = compute_vertical_face_uv_right(
                    (float(face.normal.x), float(face.normal.y))
                )
        for loop in face.loops:
            dx = loop.vert.co.x - cx
            dy = loop.vert.co.y - cy
            dz = loop.vert.co.z - cz
            u = max(0.0, min(1.0, (dx * ux + dy * uy + hw) / (2.0 * hw)))
            v = max(0.0, min(1.0, (dz + hh) / (2.0 * hh)))
            loop[uv_layer].uv = (u, v)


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
    has_hood: bool = False,
) -> None:
    """Append a true 3D recessed window, balcony door, shopfront, or alley door onto `side`."""
    bev = 0.004 if is_lod0 else 0.0
    if kind == "shopfront":
        bay_w, bay_h = 1.48, 1.85
    elif kind == "balcony_door":
        bay_w, bay_h = 1.32, 1.94
    elif kind == "alley_door":
        bay_w, bay_h = 0.92, 1.98
    elif kind == "clerestory_window":
        bay_w, bay_h = 1.05, 0.58
    else:
        bay_w, bay_h = 1.14, 1.06

    # Deep projecting frame jambs & lintel/sill create crisp shadow reveal on all 4 facades
    frame_pos, yaw = _facade_transform(side, width_x, depth_y, along, 0.055, cz)
    frame_t = 0.070
    frame_d = 0.15 if is_lod0 else 0.12
    inner_w = max(0.3, bay_w - 2.0 * frame_t)
    inner_h = max(0.3, bay_h - 2.0 * frame_t)

    # Perimeter timber casing
    for sx in (-1.0, 1.0):
        j_pos, _ = _facade_transform(
            side, width_x, depth_y, along + sx * (bay_w - frame_t) * 0.5, 0.060, cz
        )
        gp.add_box(
            bm, j_pos, (frame_t, frame_d, bay_h), rot_deg=(0.0, 0.0, yaw), bevel=bev, mat_idx=1
        )
    for sz in (-1.0, 1.0):
        h_pos, _ = _facade_transform(
            side, width_x, depth_y, along, 0.060, cz + sz * (bay_h - frame_t) * 0.5
        )
        gp.add_box(
            bm, h_pos, (inner_w, frame_d, frame_t), rot_deg=(0.0, 0.0, yaw), bevel=bev, mat_idx=1
        )

    # Projecting sill (windows only) & header lintel
    if kind not in ("alley_door", "balcony_door"):
        sill_pos, _ = _facade_transform(
            side, width_x, depth_y, along, 0.085, cz - bay_h * 0.5 - 0.032
        )
        gp.add_box(
            bm,
            sill_pos,
            (bay_w + 0.16, 0.18, 0.070),
            rot_deg=(0.0, 0.0, yaw),
            bevel=bev,
            mat_idx=2,
        )
    lintel_pos, _ = _facade_transform(
        side, width_x, depth_y, along, 0.072, cz + bay_h * 0.5 + 0.045
    )
    gp.add_box(
        bm,
        lintel_pos,
        (bay_w + 0.14, 0.16, 0.090),
        rot_deg=(0.0, 0.0, yaw),
        bevel=bev,
        mat_idx=1,
    )

    # Miniature tilted rain hood, corbels, shutter box & window planter on LOD0 upper windows
    if is_lod0 and has_hood and kind in ("lattice_window", "recessed_window"):
        hood_pos, _ = _facade_transform(
            side, width_x, depth_y, along, 0.14, cz + bay_h * 0.5 + 0.13
        )
        # Local -Y always points outward, so Rx(+18) slopes the hood downward on all 4 facades
        gp.add_box(
            bm,
            hood_pos,
            (bay_w + 0.24, 0.26, 0.045),
            rot_deg=(18.0, 0.0, yaw),
            bevel=bev,
            mat_idx=3,
        )
        for sx in (-1.0, 1.0):
            cor_pos, _ = _facade_transform(
                side, width_x, depth_y, along + sx * (bay_w * 0.44), 0.10, cz + bay_h * 0.5 + 0.05
            )
            gp.add_box(bm, cor_pos, (0.045, 0.16, 0.09), rot_deg=(0.0, 0.0, yaw), mat_idx=1)
        if bay_w <= 1.2:
            shutter_pos, _ = _facade_transform(
                side, width_x, depth_y, along + bay_w * 0.5 + 0.14, 0.055, cz
            )
            gp.add_box(
                bm,
                shutter_pos,
                (0.24, 0.11, bay_h + 0.02),
                rot_deg=(0.0, 0.0, yaw),
                bevel=bev,
                mat_idx=1,
            )
        if kind == "recessed_window":
            box_pos, _ = _facade_transform(
                side, width_x, depth_y, along, 0.135, cz - bay_h * 0.5 + 0.07
            )
            gp.add_box(
                bm,
                box_pos,
                (bay_w * 0.72, 0.16, 0.14),
                rot_deg=(0.0, 0.0, yaw),
                bevel=bev,
                mat_idx=1,
            )
            lip_pos, _ = _facade_transform(
                side, width_x, depth_y, along, 0.135, cz - bay_h * 0.5 + 0.145
            )
            gp.add_box(
                bm,
                lip_pos,
                (bay_w * 0.76, 0.18, 0.025),
                rot_deg=(0.0, 0.0, yaw),
                bevel=bev * 0.5,
                mat_idx=1,
            )
            for px_off in (-bay_w * 0.17, bay_w * 0.17):
                pot_pos, _ = _facade_transform(
                    side, width_x, depth_y, along + px_off, 0.135, cz - bay_h * 0.5 + 0.19
                )
                gp.add_cylinder(bm, pot_pos, 0.042, 0.056, 0.085, segments=10, mat_idx=2)

    if kind == "alley_door":
        door_pos, _ = _facade_transform(side, width_x, depth_y, along, 0.008, cz - 0.02)
        gp.add_box(
            bm, door_pos, (inner_w, 0.05, inner_h), rot_deg=(0.0, 0.0, yaw), bevel=bev, mat_idx=1
        )
        if is_lod0:
            pane_pos, _ = _facade_transform(
                side, width_x, depth_y, along, 0.024, cz + inner_h * 0.22
            )
            p_verts = gp.add_box(
                bm,
                pane_pos,
                (inner_w * 0.52, 0.03, inner_h * 0.26),
                rot_deg=(0.0, 0.0, yaw),
                mat_idx=4,
            )
            p_set = set(p_verts)
            _assign_uv_quad_box(
                bm,
                [f for f in bm.faces if all(v in p_set for v in f.verts)],
                pane_pos,
                inner_w * 0.52,
                inner_h * 0.26,
                yaw,
            )
    else:
        # Recessed glowing/reflective window glass (`mat_idx=4`) with explicit [0, 1] UVs
        glass_pos, _ = _facade_transform(side, width_x, depth_y, along, 0.006, cz)
        g_verts = gp.add_box(
            bm, glass_pos, (inner_w, 0.04, inner_h), rot_deg=(0.0, 0.0, yaw), mat_idx=4
        )
        g_set = set(g_verts)
        _assign_uv_quad_box(
            bm,
            [f for f in bm.faces if all(v in g_set for v in f.verts)],
            glass_pos,
            inner_w,
            inner_h,
            yaw,
        )
        # Center mullion / sliding-door stile shared across LOD0/LOD1
        gp.add_box(bm, frame_pos, (0.045, 0.06, inner_h), rot_deg=(0.0, 0.0, yaw), mat_idx=1)
        if kind == "shopfront" and is_lod0:
            step_pos, _ = _facade_transform(
                side, width_x, depth_y, along, 0.18, cz - bay_h * 0.5 - 0.04
            )
            gp.add_box(
                bm,
                step_pos,
                (bay_w + 0.16, 0.34, 0.09),
                rot_deg=(0.0, 0.0, yaw),
                bevel=bev,
                mat_idx=2,
            )
        if kind == "balcony_door":
            # Mid horizontal timber transom on balcony sliding door
            gp.add_box(
                bm,
                (frame_pos[0], frame_pos[1], cz - 0.16),
                (inner_w, 0.055, 0.05),
                rot_deg=(0.0, 0.0, yaw),
                mat_idx=1,
            )
        elif is_lod0 and kind in ("lattice_window", "shopfront"):
            # Fine wooden koshi lattice slats in close/mid LOD0
            for m_off in (-inner_w * 0.28, inner_w * 0.28):
                bar_pos, _ = _facade_transform(side, width_x, depth_y, along + m_off, 0.065, cz)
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
    """Add rain eaves, braced balconies, louvered AC+piping, framed signboards & micro-props."""
    wall_len = float(spec["wall_len_m"])
    bev = 0.004 if is_lod0 else 0.0

    has_balcony = floors >= 2 and bool(spec.get("has_balcony"))

    # Ground-floor rain eave/awning (omitted under balconies so decks never crush awnings)
    if floors >= 2 and spec.get("has_eave") and not has_balcony:
        ez = floor_h - 0.06
        eave_d = 0.68 if side == "front" else 0.50
        eave_pos, yaw = _facade_transform(side, width_x, depth_y, 0.0, eave_d * 0.45, ez)
        gp.add_box(
            bm,
            eave_pos,
            (wall_len + 0.14, eave_d, 0.08),
            rot_deg=(16.0, 0.0, yaw),
            bevel=bev,
            mat_idx=6 if (side == "front" and spec.get("has_awning")) else 3,
        )
        if is_lod0 and side == "front" and spec.get("has_awning"):
            val_pos, _ = _facade_transform(side, width_x, depth_y, 0.0, eave_d * 0.90, ez - 0.12)
            gp.add_box(
                bm, val_pos, (wall_len + 0.12, 0.03, 0.12), rot_deg=(0.0, 0.0, yaw), mat_idx=6
            )
        if is_lod0:
            for bx in (-wall_len * 0.36, 0.0, wall_len * 0.36):
                br_pos, _ = _facade_transform(side, width_x, depth_y, bx, 0.20, ez - 0.16)
                gp.add_box(
                    bm,
                    br_pos,
                    (0.08, 0.38, 0.14),
                    rot_deg=(0.0, 0.0, yaw),
                    bevel=bev,
                    mat_idx=5 if (side == "front" and spec.get("has_awning")) else 1,
                )

    # Upper-floor slatted balcony aligned over actual `balcony_door` bay with 45-deg braces
    if has_balcony:
        bz = floor_h + 0.02
        bal_w = min(2.05, max(1.65, wall_len * 0.42))
        n_bays = max(1, int(spec.get("bays", 1)))
        usable = max(0.8, wall_len - 2.80)
        fl2_bays = spec.get("floors", [[], []])[1] if len(spec.get("floors", [])) >= 2 else []
        door_idx = fl2_bays.index("balcony_door") if "balcony_door" in fl2_bays else n_bays // 2
        bal_center = 0.0 if n_bays == 1 else -usable * 0.5 + (usable * door_idx) / float(n_bays - 1)
        half_lim = max(0.2, wall_len * 0.5 - bal_w * 0.5 - 0.35)
        bal_center = max(-half_lim, min(half_lim, bal_center))

        deck_pos, yaw = _facade_transform(side, width_x, depth_y, bal_center, 0.34, bz)
        gp.add_box(bm, deck_pos, (bal_w, 0.68, 0.09), rot_deg=(0.0, 0.0, yaw), bevel=bev, mat_idx=1)
        rail_pos, _ = _facade_transform(side, width_x, depth_y, bal_center, 0.64, bz + 0.44)
        gp.add_box(bm, rail_pos, (bal_w, 0.06, 0.07), rot_deg=(0.0, 0.0, yaw), bevel=bev, mat_idx=1)
        for sx in (-bal_w * 0.42, 0.0, bal_w * 0.42):
            brace_pos, _ = _facade_transform(
                side, width_x, depth_y, bal_center + sx, 0.24, bz - 0.18
            )
            gp.add_box(
                bm,
                brace_pos,
                (0.065, 0.48, 0.065),
                rot_deg=(-42.0, 0.0, yaw),
                bevel=bev,
                mat_idx=1,
            )
        for sx in (-bal_w * 0.46, bal_w * 0.46):
            post_pos, _ = _facade_transform(
                side, width_x, depth_y, bal_center + sx, 0.64, bz + 0.22
            )
            gp.add_box(bm, post_pos, (0.06, 0.06, 0.44), rot_deg=(0.0, 0.0, yaw), mat_idx=1)
        if is_lod0:
            n_bars = max(4, int(bal_w / 0.24))
            for bi in range(n_bars):
                off = -bal_w * 0.40 + (bal_w * 0.80 * bi) / max(1, n_bars - 1)
                picket_pos, _ = _facade_transform(
                    side, width_x, depth_y, bal_center + off, 0.64, bz + 0.22
                )
                gp.add_box(bm, picket_pos, (0.032, 0.032, 0.40), rot_deg=(0.0, 0.0, yaw), mat_idx=1)
            pot_pos, _ = _facade_transform(
                side, width_x, depth_y, bal_center - bal_w * 0.30, 0.42, bz + 0.14
            )
            gp.add_cylinder(bm, pot_pos, 0.10, 0.13, 0.16, segments=10, mat_idx=2)
            soil_pos, _ = _facade_transform(
                side, width_x, depth_y, bal_center - bal_w * 0.30, 0.42, bz + 0.225
            )
            gp.add_cylinder(bm, soil_pos, 0.115, 0.115, 0.02, segments=10, mat_idx=1)

    # Exterior AC condenser on steel L-brackets, louvered fan grille & copper conduit pipe
    if spec.get("has_ac"):
        ac_z = 0.78
        ac_along = -wall_len * 0.5 + 0.50
        ac_pos, yaw = _facade_transform(side, width_x, depth_y, ac_along, 0.20, ac_z)
        gp.add_box(bm, ac_pos, (0.64, 0.28, 0.46), rot_deg=(0.0, 0.0, yaw), bevel=bev, mat_idx=5)
        for bx in (-0.22, 0.22):
            sup_pos, _ = _facade_transform(side, width_x, depth_y, ac_along + bx, 0.16, ac_z - 0.26)
            gp.add_box(bm, sup_pos, (0.04, 0.30, 0.05), rot_deg=(0.0, 0.0, yaw), mat_idx=5)
            leg_pos, _ = _facade_transform(side, width_x, depth_y, ac_along + bx, 0.03, ac_z - 0.36)
            gp.add_box(bm, leg_pos, (0.04, 0.04, 0.24), rot_deg=(0.0, 0.0, yaw), mat_idx=5)
        if is_lod0:
            grille_pos, _ = _facade_transform(side, width_x, depth_y, ac_along - 0.09, 0.345, ac_z)
            gp.add_cylinder(
                bm,
                grille_pos,
                0.15,
                0.15,
                0.02,
                segments=12,
                rot_deg=(90.0, 0.0, yaw),
                mat_idx=1,
            )
            for l_z in (-0.08, 0.0, 0.08):
                lv_pos, _ = _facade_transform(
                    side, width_x, depth_y, ac_along - 0.09, 0.358, ac_z + l_z
                )
                gp.add_box(bm, lv_pos, (0.30, 0.015, 0.022), rot_deg=(0.0, 0.0, yaw), mat_idx=5)
            pipe_h = max(0.8, floor_h - 0.35)
            pipe_pos, _ = _facade_transform(
                side, width_x, depth_y, ac_along + 0.34, 0.05, ac_z + pipe_h * 0.36
            )
            gp.add_cylinder(bm, pipe_pos, 0.024, 0.024, pipe_h, segments=8, mat_idx=5)

    # Framed wrought-iron cantilever shop signboard with explicit [0, 1] atlas UVs (`mat_idx=7`)
    if spec.get("has_signboard"):
        sz = min(floors * floor_h - 0.62, floor_h * 1.48)
        sign_along = wall_len * 0.5 - 0.34
        sign_pos, yaw = _facade_transform(side, width_x, depth_y, sign_along, 0.32, sz)
        for bz_off in (-0.42, 0.42):
            arm_pos, _ = _facade_transform(side, width_x, depth_y, sign_along, 0.14, sz + bz_off)
            gp.add_box(bm, arm_pos, (0.045, 0.28, 0.045), rot_deg=(0.0, 0.0, yaw), mat_idx=5)
        for bz_off in (-0.56, 0.56):
            cap_pos, _ = _facade_transform(side, width_x, depth_y, sign_along, 0.32, sz + bz_off)
            gp.add_box(
                bm, cap_pos, (0.14, 0.46, 0.04), rot_deg=(0.0, 0.0, yaw), bevel=bev, mat_idx=5
            )
        for dy_off in (-0.23, 0.23):
            st_pos, _ = _facade_transform(side, width_x, depth_y, sign_along, 0.32 + dy_off, sz)
            gp.add_box(
                bm, st_pos, (0.14, 0.04, 1.16), rot_deg=(0.0, 0.0, yaw), bevel=bev, mat_idx=5
            )
        sb_verts = gp.add_box(
            bm, sign_pos, (0.11, 0.42, 1.08), rot_deg=(0.0, 0.0, yaw), bevel=bev * 0.5, mat_idx=7
        )
        sb_set = set(sb_verts)
        _assign_uv_quad_box(
            bm,
            [f for f in bm.faces if all(v in sb_set for v in f.verts)],
            sign_pos,
            0.42,
            1.08,
            yaw + 90.0,
            orient_by_face_normal=True,
        )

    # Warm front porch wall lantern (`mat_idx=8` diffuser, `mat_idx=5` iron arm, `mat_idx=1` cap)
    if spec.get("has_porch_lantern"):
        lz = min(floor_h - 0.38, 2.02)
        l_along = -wall_len * 0.5 + 0.48
        arm_pos, yaw = _facade_transform(side, width_x, depth_y, l_along, 0.12, lz + 0.16)
        gp.add_box(bm, arm_pos, (0.04, 0.22, 0.04), rot_deg=(0.0, 0.0, yaw), mat_idx=5)
        cap_pos, _ = _facade_transform(side, width_x, depth_y, l_along, 0.20, lz + 0.12)
        gp.add_box(bm, cap_pos, (0.20, 0.20, 0.045), rot_deg=(0.0, 0.0, yaw), bevel=bev, mat_idx=1)
        glow_pos, _ = _facade_transform(side, width_x, depth_y, l_along, 0.20, lz - 0.02)
        gp.add_box(bm, glow_pos, (0.14, 0.14, 0.22), rot_deg=(0.0, 0.0, yaw), mat_idx=8)
        bot_pos, _ = _facade_transform(side, width_x, depth_y, l_along, 0.20, lz - 0.14)
        gp.add_box(bm, bot_pos, (0.17, 0.17, 0.035), rot_deg=(0.0, 0.0, yaw), mat_idx=5)

    # Utility meter box + conduit on alley/side walls
    if spec.get("has_meter_box"):
        m_along = wall_len * 0.5 - 0.48
        m_pos, yaw = _facade_transform(side, width_x, depth_y, m_along, 0.075, 1.46)
        gp.add_box(bm, m_pos, (0.26, 0.13, 0.34), rot_deg=(0.0, 0.0, yaw), bevel=bev, mat_idx=5)
        c_pos, _ = _facade_transform(side, width_x, depth_y, m_along, 0.035, 0.90)
        gp.add_cylinder(bm, c_pos, 0.018, 0.018, 1.15, segments=6, mat_idx=5)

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
    has_antenna: bool = False,
) -> None:
    """Add chimneys, ridge dormers, HVAC ducts, and Yagi TV antennas onto roofs."""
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
    if has_antenna:
        ax = width_x * 0.30
        ay = depth_y * 0.26
        az = ridge_top_z - 0.06
        gp.add_cylinder(bm, (ax, ay, az + 0.85), 0.018, 0.018, 1.75, segments=6, mat_idx=5)
        gp.add_box(bm, (ax, ay, az + 1.52), (0.92, 0.025, 0.025), mat_idx=5)
        for ex in (-0.38, -0.14, 0.12, 0.36):
            el_len = 0.68 - abs(ex) * 0.65
            gp.add_box(bm, (ax + ex, ay, az + 1.52), (0.02, el_len, 0.022), mat_idx=5)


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

    # 0. Slope-retaining foundation skirt + granite plinth + ground-floor timber wainscot dado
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
    gp.add_box_bottom(
        local_bm, 0.0, 0.0, 0.46, wx + 0.05, dy + 0.05, 0.72, bevel=bev * 0.5, mat_idx=1
    )
    gp.add_box_bottom(
        local_bm, 0.0, 0.0, 1.18, wx + 0.09, dy + 0.09, 0.055, bevel=bev * 0.5, mat_idx=1
    )

    # Compact single-story lean-to back annex breaking boxy massing on wide LOD0 townhouses
    if is_lod0 and floors >= 2 and wx >= 4.8 and dy >= 3.8:
        anx_w = wx * 0.54
        anx_d = 0.54
        anx_h = fh * 0.92
        anx_y = dy * 0.5 + anx_d * 0.5 - 0.02
        gp.add_box_bottom(
            local_bm, 0.0, anx_y, 0.0, anx_w + 0.08, anx_d + 0.08, 0.42, bevel=bev, mat_idx=2
        )
        gp.add_box_bottom(
            local_bm, 0.0, anx_y, 0.42, anx_w, anx_d, anx_h - 0.42, bevel=bev, mat_idx=0
        )
        gp.add_box(
            local_bm,
            (0.0, anx_y + 0.08, anx_h + 0.02),
            (anx_w + 0.22, anx_d + 0.22, 0.09),
            rot_deg=(-16.0, 0.0, 0.0),
            bevel=bev,
            mat_idx=3,
        )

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

    # 2. All 4 facades: deep window/door bays + hoods + braced balconies + framed signboards
    for side in _FACADE_NAMES:
        f_spec = blueprint["facades"][side]
        wall_len = float(f_spec["wall_len_m"])
        n_bays = max(1, int(f_spec["bays"]))
        usable = max(0.8, wall_len - 2.80)
        has_hood = bool(f_spec.get("has_window_hoods", False))
        for fl_idx, bay_kinds in enumerate(f_spec["floors"]):
            z_base = fl_idx * fh
            for bay_i, kind in enumerate(bay_kinds):
                along = 0.0 if n_bays == 1 else -usable * 0.5 + (usable * bay_i) / float(n_bays - 1)
                cz = z_base + (
                    0.99 if kind in ("alley_door", "shopfront", "balcony_door") else fh * 0.56
                )
                _append_facade_opening_bay(
                    local_bm,
                    side,
                    wx,
                    dy,
                    along,
                    cz,
                    kind,
                    is_lod0=is_lod0,
                    has_hood=has_hood and fl_idx >= 1,
                )
        _append_facade_attachments(local_bm, side, f_spec, wx, dy, floors, fh, is_lod0=is_lod0)

    # 3. Articulated pitched (with 3D tile ribs/gutters/gable framing), hipped, or commercial roof
    roof_cfg = blueprint["roof"]
    if roof_cfg["style"] == "flat_parapet":
        gp.add_box_bottom(
            local_bm, 0.0, 0.0, total_h, wx + 0.14, dy + 0.14, 0.14, bevel=bev, mat_idx=3
        )
        # Four articulated parapet walls + stone coping cap + inner safety railing around perimeter
        parapet_h = 0.56
        for sy in (-dy * 0.5, dy * 0.5):
            gp.add_box_bottom(
                local_bm, 0.0, sy, total_h + 0.12, wx + 0.14, 0.24, parapet_h, bevel=bev, mat_idx=0
            )
            gp.add_box_bottom(
                local_bm,
                0.0,
                sy,
                total_h + 0.12 + parapet_h,
                wx + 0.22,
                0.32,
                0.08,
                bevel=bev,
                mat_idx=2,
            )
            if is_lod0:
                gp.add_box(
                    local_bm,
                    (0.0, sy * 0.90, total_h + 0.86),
                    (wx * 0.92, 0.035, 0.035),
                    mat_idx=5,
                )
        for sx in (-wx * 0.5, wx * 0.5):
            gp.add_box_bottom(
                local_bm, sx, 0.0, total_h + 0.12, 0.24, dy + 0.14, parapet_h, bevel=bev, mat_idx=0
            )
            gp.add_box_bottom(
                local_bm,
                sx,
                0.0,
                total_h + 0.12 + parapet_h,
                0.32,
                dy + 0.22,
                0.08,
                bevel=bev,
                mat_idx=2,
            )
            if is_lod0:
                gp.add_box(
                    local_bm,
                    (sx * 0.90, 0.0, total_h + 0.86),
                    (0.035, dy * 0.92, 0.035),
                    mat_idx=5,
                )
        # Rooftop stair access penthouse + door + twin HVAC condensers & exhaust duct run
        gp.add_box_bottom(
            local_bm,
            -wx * 0.22,
            dy * 0.22,
            total_h + 0.12,
            1.65,
            1.45,
            1.28,
            bevel=bev,
            mat_idx=0,
        )
        gp.add_box(
            local_bm,
            (-wx * 0.22, dy * 0.22 - 0.74, total_h + 0.72),
            (0.76, 0.05, 1.12),
            mat_idx=1,
        )
        gp.add_box_bottom(
            local_bm,
            -wx * 0.22,
            dy * 0.22,
            total_h + 1.40,
            1.85,
            1.65,
            0.10,
            bevel=bev,
            mat_idx=3,
        )
        for idx_ac, ax_off in enumerate((-0.46, 0.34)):
            hx = wx * 0.18 + ax_off
            hy = -dy * 0.12
            gp.add_box_bottom(
                local_bm, hx, hy, total_h + 0.14, 0.68, 0.56, 0.62, bevel=bev, mat_idx=5
            )
            if is_lod0 and idx_ac == 0:
                gp.add_box(
                    local_bm,
                    (hx + 0.18, hy + 0.45, total_h + 0.34),
                    (0.24, 0.90, 0.22),
                    mat_idx=5,
                )
        ridge_top_z = total_h + 1.40
    else:
        if roof_cfg["style"] == "parapet_pitched":
            gp.add_box_bottom(
                local_bm, 0.0, 0.0, total_h, wx + 0.12, 0.16, 0.36, bevel=bev, mat_idx=0
            )
            for sy in (-dy * 0.5, dy * 0.5):
                gp.add_box_bottom(
                    local_bm, 0.0, sy, total_h, wx + 0.14, 0.16, 0.34, bevel=bev, mat_idx=2
                )
        pitch_deg = float(roof_cfg["pitch_deg"])
        eave_ov = float(roof_cfg["eave_overhang"])
        ridge_top_z = gp.add_safe_pitched_roof(
            local_bm,
            (0.0, 0.0),
            span_x=wx + 0.10,
            length_y=dy + 0.10,
            z_eave=total_h,
            pitch_deg=pitch_deg,
            eave_overhang=eave_ov,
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
            for sy in (-1.0, 1.0):
                gp.add_box(
                    local_bm,
                    (0.0, sy * (dy * 0.44), total_h + 0.24),
                    (wx * 0.88, 0.85, 0.12),
                    rot_deg=(-sy * 22.0, 0.0, 0.0),
                    bevel=bev,
                    mat_idx=3,
                )
        # 3D standing-seam roof tile ribs, eave tile caps, ridge finials, gutters & gable framing
        if roof_cfg.get("has_tile_ribs", False):
            pitch_rad = math.radians(pitch_deg)
            half_span = (wx + 0.10) * 0.5 + eave_ov
            slope_len = half_span / math.cos(pitch_rad)
            roof_len_y = (dy + 0.10) + 2.0 * eave_ov
            n_ribs = max(6, int(roof_len_y / 0.42))
            for side_s in (-1.0, 1.0):
                mid_x = side_s * half_span * 0.5
                mid_z = total_h + (half_span * 0.5) * math.tan(pitch_rad) + 0.145
                for ri in range(n_ribs):
                    ry = -roof_len_y * 0.48 + (roof_len_y * 0.96 * ri) / max(1, n_ribs - 1)
                    gp.add_box(
                        local_bm,
                        (mid_x, ry, mid_z),
                        (slope_len, 0.048, 0.045),
                        rot_deg=(0.0, side_s * pitch_deg, 0.0),
                        mat_idx=3,
                    )
                    gp.add_box(
                        local_bm,
                        (side_s * (half_span - 0.03), ry, total_h + 0.11),
                        (0.055, 0.16, 0.085),
                        rot_deg=(0.0, side_s * pitch_deg, 0.0),
                        mat_idx=3,
                    )
                # Metal rain gutter running cleanly along eave fascia
                gp.add_box(
                    local_bm,
                    (side_s * (half_span + 0.045), 0.0, total_h - 0.035),
                    (0.075, roof_len_y + 0.04, 0.065),
                    bevel=bev * 0.5,
                    mat_idx=5,
                )
            for sy in (-1.0, 1.0):
                # Ridge finial cap (onigawara) & exposed timber gable framing
                gp.add_box(
                    local_bm,
                    (0.0, sy * (roof_len_y * 0.5), ridge_top_z + 0.05),
                    (0.30, 0.14, 0.20),
                    bevel=bev,
                    mat_idx=3,
                )
                if roof_cfg["style"] == "gable":
                    gy = sy * ((dy + 0.10) * 0.5 + 0.015)
                    gp.add_box(
                        local_bm,
                        (0.0, gy, total_h + 0.05),
                        (wx + 0.04, 0.07, 0.09),
                        mat_idx=1,
                    )
                    kp_h = max(0.25, ((wx + 0.10) * 0.5) * math.tan(pitch_rad) - 0.10)
                    gp.add_box_bottom(
                        local_bm, 0.0, gy, total_h + 0.06, 0.09, 0.07, kp_h, mat_idx=1
                    )
                    for sx in (-1.0, 1.0):
                        gp.add_box(
                            local_bm,
                            (sx * (wx * 0.18), gy, total_h + 0.28),
                            (0.065, 0.06, max(0.30, kp_h * 0.65)),
                            rot_deg=(0.0, sx * 35.0, 0.0),
                            mat_idx=1,
                        )
                        gp.add_box(
                            local_bm,
                            (
                                sx * half_span * 0.5,
                                sy * (roof_len_y * 0.5 + 0.02),
                                total_h + (half_span * 0.5) * math.tan(pitch_rad) + 0.02,
                            ),
                            (slope_len + 0.06, 0.05, 0.14),
                            rot_deg=(0.0, sx * pitch_deg, 0.0),
                            mat_idx=1,
                        )

    _append_rooftop_silhouette_props(
        local_bm,
        wx,
        dy,
        total_h,
        ridge_top_z,
        roof_cfg.get("clutter", ()),
        is_lod0=is_lod0,
        has_antenna=bool(roof_cfg.get("has_antenna", False)),
    )

    # Apply 1m Box UV to shell while preserving explicit [0, 1] window (4) & signbox (7) UVs
    uv_src = local_bm.loops.layers.uv.verify()
    saved_atlas_uvs = {
        f: [tuple(lp[uv_src].uv) for lp in f.loops]
        for f in local_bm.faces
        if f.material_index in (4, 7)
    }
    gp.apply_box_uv(local_bm, uv_scale=1.0)
    uv_src = local_bm.loops.layers.uv.verify()
    for f, uvs in saved_atlas_uvs.items():
        for l_dst, uv in zip(f.loops, uvs, strict=True):
            l_dst[uv_src].uv = uv
    bmesh.ops.recalc_face_normals(local_bm, faces=local_bm.faces)
    xf = (
        Matrix.Translation(Vector(tuple(float(v) for v in offset_xyz)))
        @ Euler((0.0, 0.0, math.radians(float(yaw_deg))), "XYZ").to_matrix().to_4x4()
    )
    bmesh.ops.transform(local_bm, matrix=xf, verts=local_bm.verts)

    uv_dst = bm.loops.layers.uv.verify()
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
    max_mat_idx = max(0, len(slot_list) - 1)
    for face in bm.faces:
        if face.material_index > max_mat_idx:
            face.material_index = max_mat_idx
    is_lod0 = blueprint.get("lod", "LOD0") == "LOD0"
    uv_layer = bm.loops.layers.uv.verify()
    saved_atlas_uvs = [
        (fi, [tuple(lp[uv_layer].uv) for lp in face.loops])
        for fi, face in enumerate(bm.faces)
        if face.material_index in (4, 7)
    ]
    obj = gp.build_mesh_object(
        name,
        bm,
        slot_list,
        collection=collection or bpy.context.scene.collection,
        uv_scale=1.0,
        smooth_shading=True,
        add_weighted_normals=is_lod0,
        auto_sharp_angle_deg=35.0,
    )
    if saved_atlas_uvs and obj.data.uv_layers:
        dst_uv = obj.data.uv_layers.active.data
        for fi, uvs in saved_atlas_uvs:
            poly = obj.data.polygons[fi]
            if len(poly.loop_indices) == len(uvs):
                for li, uv in zip(poly.loop_indices, uvs, strict=True):
                    dst_uv[li].uv = uv
    return obj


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
            use_slots = slots if slots is not None else bp["slots"]
            tpl_obj = build_modular_building_mesh(
                tpl_name, bp, slots=use_slots, collection=target_col
            )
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
