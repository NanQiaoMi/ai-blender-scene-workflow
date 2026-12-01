"""Standalone asset builder: env_county_landmarks_tower (48.0 x 26.0 x 34.0 m).

Signature 1980s Chinese mountain-basin county-town skyline landmarks (山区小县城标志地标群):
1) Elevated octagonal red-brick & concrete county water tower (`县自来水塔`, height 22.8 m)
   with arched brick entry door, caged steel climbing ladder, cantilever walkway safety
   guardrails, crimson decorative tank band, vertical supply riser pipes & lightning rod;
2) Tall tapered red-brick county factory smokestack (`红砖厂房大烟囱`, height 29.0 m) with
   steel climbing rungs, tension rings, red-and-white aviation warning bands, brick flue
   tunnel & adjoining boiler hall with clerestory monitor roof vent & coal bunker;
3) Lattice steel TV & radio relay tower (`电视转播铁塔`, height 35.6 m) with continuous tapered
   corner legs, vertex-to-vertex X-bracing, microwave relay dishes & warning beacon.
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import bmesh  # noqa: E402
import bpy  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

from scenes.vintage_old_school.assets._geo_utils import (  # noqa: E402
    add_box,
    add_box_bottom,
    add_cylinder,
    add_lathe,
    add_sphere,
    build_mesh_object,
    run_build_and_save,
)

ASSET_ID = "env_county_landmarks_tower"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def _add_strut(
    bm: bmesh.types.BMesh,
    p0: tuple[float, float, float],
    p1: tuple[float, float, float],
    thickness: float,
    *,
    mat_idx: int = 3,
) -> None:
    """Create a square-section steel strut connecting `p0` to `p1` vertex-to-vertex."""
    v0 = Vector(p0)
    v1 = Vector(p1)
    diff = v1 - v0
    length = diff.length
    if length < 1e-4:
        return
    mid = (v0 + v1) * 0.5
    rot_q = Vector((0.0, 0.0, 1.0)).rotation_difference(diff.normalized())
    xf = Matrix.Translation(mid) @ rot_q.to_matrix().to_4x4()
    res = bmesh.ops.create_cube(bm, size=1.0)
    verts = res["verts"]
    for v in verts:
        v.co.x *= thickness
        v.co.y *= thickness
        v.co.z *= length
        v.co = xf @ v.co
    for f in {face for v in verts for face in v.link_faces}:
        f.material_index = mat_idx


def build() -> bpy.types.Object:
    # Material indices:
    # 0 = SLOT_BRICK_RED (red-brick water tower shaft, tank stripe, smokestack & boiler hall)
    # 1 = SLOT_CONCRETE_AGED (concrete water tank drum, rings, foundations, cap)
    # 2 = SLOT_WALL_PLASTER (white aviation warning bands & upper relay tower sections)
    # 3 = SLOT_METAL_IRON (steel tension bands, guardrails, ladders, riser pipes, X-bracing)
    # 4 = SLOT_ROOF_TILE (factory boiler hall pitched clay-tile roof & monitor vent roof)
    # 5 = SLOT_CHALKBOARD (dark recessed narrow tower windows, boiler glazing & coal heap)
    bm = bmesh.new()

    # --- 1. Elevated County Water Tower (`县自来水塔`, centered at x = -16.0, y = 0.0) ---
    wx, wy = -16.0, 0.0
    add_cylinder(bm, (wx, wy, 0.45), 3.1, 2.9, 0.90, segments=8, mat_idx=1)
    add_cylinder(bm, (wx, wy, 7.50), 2.55, 2.05, 13.2, segments=8, mat_idx=0)
    # Recessed iron access door + concrete lintel at shaft base (+Y face)
    add_box_bottom(bm, wx, wy + 2.52, 0.90, 0.96, 0.14, 1.98, mat_idx=3)
    add_box_bottom(bm, wx, wy + 2.58, 2.88, 1.18, 0.20, 0.20, mat_idx=1)

    for bz in (4.0, 8.2, 12.4):
        r_band = 2.55 - (bz / 14.0) * 0.45
        add_cylinder(bm, (wx, wy, bz), r_band + 0.14, r_band + 0.14, 0.30, segments=8, mat_idx=1)
    for wz in (3.0, 6.2, 9.6, 12.8):
        for ang_deg in (0.0, 90.0, 180.0, 270.0):
            ang = math.radians(ang_deg)
            rw = 2.30 - (wz / 14.0) * 0.35
            add_box(
                bm,
                (wx + rw * math.cos(ang), wy + rw * math.sin(ang), wz),
                (0.18, 0.48, 1.15),
                rot_deg=(0.0, 0.0, ang_deg),
                mat_idx=5,
            )

    # Corbeled concrete cantilever ring + ribbed tank drum + crimson architectural accent band
    add_lathe(
        bm,
        [(2.05, 13.8), (3.45, 14.7), (3.55, 15.1), (3.50, 19.2), (3.68, 19.5)],
        segments=16,
        center=(wx, wy, 0.0),
        close_top=True,
        mat_idx=1,
    )
    add_cylinder(bm, (wx, wy, 17.2), 3.56, 3.56, 0.56, segments=16, mat_idx=0)
    for ri in range(16):
        ang = (2.0 * math.pi * ri) / 16.0
        add_box(
            bm,
            (wx + 3.55 * math.cos(ang), wy + 3.55 * math.sin(ang), 17.2),
            (0.18, 0.22, 4.2),
            rot_deg=(0.0, 0.0, math.degrees(ang)),
            mat_idx=1,
        )

    # Cantilever walkway circular steel safety guardrail (`z = 14.9 .. 16.0 m`)
    guard_r = 3.58
    for gi in range(16):
        ang = (2.0 * math.pi * gi) / 16.0
        gx, gy = wx + guard_r * math.cos(ang), wy + guard_r * math.sin(ang)
        add_cylinder(bm, (gx, gy, 15.42), 0.035, 0.035, 1.05, segments=6, mat_idx=3)
    for rail_z in (15.48, 15.94):
        for gi in range(16):
            a0 = (2.0 * math.pi * gi) / 16.0
            a1 = (2.0 * math.pi * ((gi + 1) % 16)) / 16.0
            _add_strut(
                bm,
                (wx + guard_r * math.cos(a0), wy + guard_r * math.sin(a0), rail_z),
                (wx + guard_r * math.cos(a1), wy + guard_r * math.sin(a1), rail_z),
                0.045,
                mat_idx=3,
            )

    # Exterior steel caged climbing ladder (-X side) + vertical water supply/overflow pipes
    lx = wx - 2.65
    for sy_l in (-0.24, 0.24):
        add_cylinder(bm, (lx, wy + sy_l, 7.6), 0.03, 0.03, 13.4, segments=6, mat_idx=3)
    for rz_l in range(2, 15):
        add_box_bottom(bm, lx, wy, float(rz_l), 0.03, 0.48, 0.03, mat_idx=3)
    for py_off in (-0.52, 0.52):
        add_cylinder(bm, (wx + 2.15, wy + py_off, 7.4), 0.11, 0.11, 13.8, segments=10, mat_idx=3)

    add_lathe(
        bm,
        [(3.72, 19.45), (1.80, 20.65), (0.65, 21.15), (0.65, 21.70), (0.05, 22.15)],
        segments=16,
        center=(wx, wy, 0.0),
        close_top=True,
        mat_idx=1,
    )
    add_cylinder(bm, (wx, wy, 22.85), 0.04, 0.015, 1.50, segments=8, mat_idx=3)

    # --- 2. Red-Brick County Factory Smokestack & Boiler Workshop (x = +4.5, y = +2.5) ---
    cx, cy = 4.5, 2.5
    add_box_bottom(bm, cx, cy, 0.0, 3.2, 3.2, 4.5, bevel=0.03, mat_idx=0)
    add_box_bottom(bm, cx, cy, 4.4, 3.45, 3.45, 0.30, bevel=0.02, mat_idx=1)
    # Arched brick flue tunnel connecting boiler hall (x = +6.5) into stack pedestal (x = +4.5)
    add_box_bottom(bm, cx + 1.85, cy, 0.0, 2.4, 2.1, 2.65, bevel=0.02, mat_idx=0)
    add_box_bottom(bm, cx + 1.85, cy, 2.65, 2.4, 2.25, 0.22, mat_idx=1)
    stack_segs = (
        (4.5, 18.5, 1.42, 0.96, 0),
        (18.5, 21.0, 0.96, 0.88, 2),
        (21.0, 23.5, 0.88, 0.80, 0),
        (23.5, 26.0, 0.80, 0.72, 2),
        (26.0, 28.5, 0.72, 0.65, 0),
    )
    for z0, z1, r0, r1, m_idx in stack_segs:
        add_cylinder(bm, (cx, cy, 0.5 * (z0 + z1)), r0, r1, z1 - z0, segments=16, mat_idx=m_idx)
    for hz in (8.0, 12.0, 16.0, 20.0, 24.0, 28.3):
        frac = (hz - 4.5) / 24.0
        rh = 1.42 * (1.0 - frac) + 0.65 * frac + 0.07
        add_cylinder(bm, (cx, cy, hz), rh, rh, 0.14, segments=16, mat_idx=3)
    add_cylinder(bm, (cx, cy, 28.65), 0.78, 0.82, 0.35, segments=16, mat_idx=1)

    # Adjoining brick factory boiler hall with clerestory monitor vent & side coal bunker
    fx, fy = 12.5, 2.5
    add_box_bottom(bm, fx, fy, 0.0, 12.0, 8.2, 5.4, mat_idx=0)
    add_box_bottom(bm, fx, fy, 0.0, 12.3, 8.5, 0.45, mat_idx=1)
    for sx_g in (-1.0, 1.0):
        gx = fx + sx_g * 5.86
        for gi in range(5):
            frac = (gi + 0.5) / 5.0
            gd = 8.1 * (1.0 - frac * 0.92)
            gz = 5.4 + gi * (2.05 / 5.0)
            add_box_bottom(bm, gx, fy, gz, 0.28, gd, 2.05 / 5.0 + 0.04, mat_idx=0)
    for fxi in (-4.2, -1.4, 1.4, 4.2):
        for side_y in (-1.0, 1.0):
            add_box_bottom(bm, fx + fxi, fy + side_y * 4.12, 2.4, 1.85, 0.06, 2.1, mat_idx=5)
            add_box_bottom(bm, fx + fxi, fy + side_y * 4.15, 2.34, 1.98, 0.14, 0.10, mat_idx=1)
    for side in (-1.0, 1.0):
        add_box(
            bm,
            (fx, fy + side * 2.25, 6.55),
            (12.6, 4.85, 0.18),
            rot_deg=(-side * 24.0, 0.0, 0.0),
            mat_idx=4,
        )
    add_box_bottom(bm, fx, fy, 7.45, 12.7, 0.32, 0.22, mat_idx=4)
    # Raised clerestory monitor roof vent along boiler hall ridge (`屋顶气楼天窗`)
    add_box_bottom(bm, fx, fy, 7.25, 7.6, 2.1, 0.95, mat_idx=0)
    for side in (-1.0, 1.0):
        add_box_bottom(bm, fx, fy + side * 1.06, 7.45, 7.2, 0.05, 0.58, mat_idx=5)
        add_box(
            bm,
            (fx, fy + side * 0.65, 8.38),
            (8.0, 1.45, 0.12),
            rot_deg=(-side * 20.0, 0.0, 0.0),
            mat_idx=4,
        )
    # Concrete coal bunker with coal pile beside boiler hall (-Y wall)
    add_box_bottom(bm, fx - 2.4, fy - 5.1, 0.0, 4.2, 2.0, 1.05, mat_idx=1)
    add_box_bottom(bm, fx - 2.4, fy - 5.1, 0.35, 3.8, 1.6, 0.72, mat_idx=5)

    # --- 3. Lattice Steel TV & Radio Relay Tower (`电视转播铁塔`, x = -4.0, y = -8.5) ---
    tx, ty = -4.0, -8.5
    tower_h = 31.0
    levels = 7
    level_h = tower_h / levels
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            add_box_bottom(bm, tx + sx * 2.6, ty + sy * 2.6, 0.0, 0.72, 0.72, 0.65, mat_idx=1)

    for li in range(levels):
        z0 = li * level_h
        z1 = (li + 1) * level_h
        w0 = 2.6 * (1.0 - (li / levels) * 0.78)
        w1 = 2.6 * (1.0 - ((li + 1) / levels) * 0.78)
        m_sec = 0 if li % 2 == 0 else 2
        c0 = [
            (tx - w0, ty - w0, z0),
            (tx + w0, ty - w0, z0),
            (tx + w0, ty + w0, z0),
            (tx - w0, ty + w0, z0),
        ]
        c1 = [
            (tx - w1, ty - w1, z1),
            (tx + w1, ty - w1, z1),
            (tx + w1, ty + w1, z1),
            (tx - w1, ty + w1, z1),
        ]
        for k in range(4):
            _add_strut(bm, c0[k], c1[k], 0.16, mat_idx=m_sec)
        for k in range(4):
            kn = (k + 1) % 4
            _add_strut(bm, c1[k], c1[kn], 0.10, mat_idx=m_sec)
            _add_strut(bm, c0[k], c1[kn], 0.068, mat_idx=3)
            _add_strut(bm, c0[kn], c1[k], 0.068, mat_idx=3)

    add_box_bottom(bm, tx, ty, 22.0, 2.4, 2.4, 0.20, mat_idx=3)
    for dy_d, rot_z in ((-1.25, 0.0), (1.25, 180.0)):
        add_cylinder(
            bm,
            (tx, ty + dy_d, 23.1),
            0.72,
            0.58,
            0.34,
            segments=14,
            rot_deg=(90.0, 0.0, rot_z),
            mat_idx=2,
        )
    add_cylinder(bm, (tx, ty, 33.2), 0.09, 0.04, 4.6, segments=10, mat_idx=2)
    add_sphere(bm, (tx, ty, 35.6), 0.18, u_segments=10, v_segments=8, mat_idx=0)

    return build_mesh_object(
        ASSET_ID,
        bm,
        [
            "SLOT_BRICK_RED",
            "SLOT_CONCRETE_AGED",
            "SLOT_WALL_PLASTER",
            "SLOT_METAL_IRON",
            "SLOT_ROOF_TILE",
            "SLOT_CHALKBOARD",
        ],
        uv_scale=0.32,
    )


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
