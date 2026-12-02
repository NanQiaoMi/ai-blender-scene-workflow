"""Standalone asset builder: prop_vintage_standing_fan (0.48 x 0.44 x 1.24 m).

Authentic 1980s Chinese mint-green metal oscillating standing electric fan (华生/菊花牌
老式落地摇头电风扇): heavy cast-iron round pedestal base with 4 piano-key speed buttons
(0-1-2-3), chrome telescoping stand pipe, ribbed bullet motor housing with oscillation
pull-knob, multi-ring radial steel safety grille cage, & 3 swept metal blades on
`PIVOT_FAN_BLADES_STAND`.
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
    add_pivot_empty,
    add_sphere,
    build_mesh_object,
    run_build_and_save,
)

ASSET_ID = "prop_vintage_standing_fan"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def _add_wire_ring_y(
    bm: bmesh.types.BMesh,
    center: tuple[float, float, float],
    radius: float,
    wire_r: float,
    *,
    segments: int = 24,
    mat_idx: int = 1,
) -> None:
    """Add a circular wire ring lying in the XZ plane (facing -Y/+Y)."""
    cx, cy, cz = center
    for i in range(segments):
        a0 = (2.0 * math.pi * i) / segments
        a1 = (2.0 * math.pi * (i + 1)) / segments
        am = 0.5 * (a0 + a1)
        x0, z0 = cx + radius * math.cos(a0), cz + radius * math.sin(a0)
        x1, z1 = cx + radius * math.cos(a1), cz + radius * math.sin(a1)
        seg_len = math.hypot(x1 - x0, z1 - z0)
        tilt_y = math.degrees(math.atan2(z1 - z0, x1 - x0))
        add_box(
            bm,
            (cx + radius * math.cos(am), cy, cz + radius * math.sin(am)),
            (seg_len * 1.05, wire_r * 2.0, wire_r * 2.0),
            rot_deg=(0.0, -tilt_y, 0.0),
            mat_idx=mat_idx,
        )


def build() -> bpy.types.Object:
    # Material indices:
    # 0 = SLOT_DADO_GREEN (rebound in lookdev -> vintage mint enamel fan body)
    # 1 = SLOT_METAL_IRON (chrome stand, wire cage, fasteners)
    # 2 = SLOT_WALL_PLASTER (cream piano speed keys & center emblem medallion)
    # 3 = SLOT_CHALKBOARD (black rubber cord, oscillation knob, rubber feet)
    bm = bmesh.new()

    # 1. Heavy domed cast-iron circular pedestal base (z = 0.00 .. 0.09 m) + 4 rubber feet
    add_lathe(
        bm,
        [
            (0.195, 0.010),
            (0.200, 0.028),
            (0.185, 0.055),
            (0.130, 0.080),
            (0.055, 0.095),
            (0.036, 0.115),
        ],
        segments=28,
        close_bottom=True,
        close_top=True,
        mat_idx=0,
    )
    for fi in range(4):
        ang = math.radians(45.0 + fi * 90.0)
        add_cylinder(
            bm,
            (0.165 * math.cos(ang), 0.165 * math.sin(ang), 0.006),
            0.016,
            0.018,
            0.012,
            segments=10,
            mat_idx=3,
        )

    # Raised front switch housing & 4 retro piano-key speed buttons (0-1-2-3)
    add_box_bottom(bm, 0.0, -0.115, 0.055, 0.135, 0.085, 0.042, bevel=0.006, mat_idx=0)
    for bi, bx in enumerate((-0.042, -0.014, 0.014, 0.042)):
        btn_h = 0.014 if bi == 0 else 0.022
        add_box_bottom(
            bm,
            bx,
            -0.125,
            0.095,
            0.020,
            0.036,
            btn_h,
            bevel=0.002,
            mat_idx=3 if bi == 0 else 2,
        )

    # 2. Telescoping lower painted column + height lock collar + chrome upper inner pole
    add_cylinder(bm, (0.0, 0.0, 0.38), 0.020, 0.019, 0.56, segments=16, mat_idx=0)
    add_cylinder(bm, (0.0, 0.0, 0.66), 0.028, 0.028, 0.045, segments=16, mat_idx=1)
    add_cylinder(bm, (0.0, 0.0, 0.80), 0.013, 0.013, 0.28, segments=14, mat_idx=1)

    # Tilt neck yoke, tightening thumbscrew & bullet motor housing (centered at z = 0.99 m)
    head_z = 0.99
    add_box_bottom(bm, 0.0, 0.0, 0.915, 0.046, 0.052, 0.058, bevel=0.004, mat_idx=0)
    add_cylinder(
        bm,
        (0.036, 0.0, 0.944),
        0.015,
        0.015,
        0.028,
        segments=10,
        rot_deg=(0.0, 90.0, 0.0),
        mat_idx=3,
    )

    # Bullet motor housing extending rearward (+Y = +0.02 .. +0.16)
    add_cylinder(
        bm,
        (0.0, 0.075, head_z),
        0.058,
        0.068,
        0.13,
        segments=20,
        rot_deg=(90.0, 0.0, 0.0),
        mat_idx=0,
    )
    add_sphere(bm, (0.0, 0.140, head_z), 0.056, u_segments=18, v_segments=12, mat_idx=0)
    # Top oscillation clutch pull-knob + rear carrying wire handle
    add_cylinder(bm, (0.0, 0.088, head_z + 0.078), 0.006, 0.006, 0.032, segments=8, mat_idx=1)
    add_cylinder(bm, (0.0, 0.088, head_z + 0.098), 0.012, 0.010, 0.016, segments=12, mat_idx=3)
    add_box_bottom(bm, 0.0, 0.055, head_z + 0.068, 0.072, 0.008, 0.040, mat_idx=1)

    # 3. Multi-ring circular wire safety cage (radius 0.23 m, depth y = -0.10 .. +0.03)
    cage_r = 0.228
    # Outer rim ring + front & back concentric safety rings
    _add_wire_ring_y(bm, (0.0, -0.035, head_z), cage_r, 0.0055, segments=28, mat_idx=1)
    for ring_r, ring_y in (
        (0.215, -0.072),
        (0.165, -0.086),
        (0.112, -0.094),
        (0.062, -0.098),
        (0.210, 0.005),
        (0.145, 0.022),
        (0.082, 0.030),
    ):
        _add_wire_ring_y(bm, (0.0, ring_y, head_z), ring_r, 0.0026, segments=24, mat_idx=1)

    # 16 radial front & rear cage spokes connecting domed center medallion to outer rim
    for si in range(16):
        ang = (2.0 * math.pi * si) / 16.0
        ca, sa = math.cos(ang), math.sin(ang)
        # Front radial wire pitched along the front dome from hub (-0.098) to rim (-0.045)
        for r0, y0, r1, y1 in ((0.044, -0.098, 0.145, -0.088), (0.145, -0.088, cage_r, -0.045)):
            v0 = Vector((ca * r0, y0, head_z + sa * r0))
            v1 = Vector((ca * r1, y1, head_z + sa * r1))
            diff = v1 - v0
            wlen = diff.length
            rot_q = Vector((1.0, 0.0, 0.0)).rotation_difference(diff.normalized())
            xf = Matrix.Translation((v0 + v1) * 0.5) @ rot_q.to_matrix().to_4x4()
            res = bmesh.ops.create_cube(bm, size=1.0)
            for v in res["verts"]:
                v.co.x *= wlen * 1.04
                v.co.y *= 0.004
                v.co.z *= 0.004
                v.co = xf @ v.co
            for f in {face for v in res["verts"] for face in v.link_faces}:
                f.material_index = 1
        # Rear radial wire
        add_box(
            bm,
            (ca * 0.142, 0.008, head_z + sa * 0.142),
            (0.170, 0.004, 0.004),
            rot_deg=(0.0, -math.degrees(ang), 0.0),
            mat_idx=1,
        )
        # Rim bridging clips every 4th spoke
        if si % 4 == 0:
            add_box(
                bm,
                (ca * cage_r, -0.035, head_z + sa * cage_r),
                (0.010, 0.082, 0.010),
                rot_deg=(0.0, -math.degrees(ang), 0.0),
                mat_idx=1,
            )

    # Front center round metal brand medallion ("华生")
    add_cylinder(
        bm,
        (0.0, -0.100, head_z),
        0.044,
        0.044,
        0.012,
        segments=18,
        rot_deg=(90.0, 0.0, 0.0),
        mat_idx=0,
    )
    add_cylinder(
        bm,
        (0.0, -0.107, head_z),
        0.034,
        0.034,
        0.006,
        segments=18,
        rot_deg=(90.0, 0.0, 0.0),
        mat_idx=2,
    )

    # Coiled black power cord exiting rear of base
    for ci in range(5):
        cx = 0.08 + ci * 0.035
        cy = 0.18 + 0.04 * math.sin(ci * 1.4)
        add_box_bottom(
            bm, cx, cy, 0.004, 0.042, 0.010, 0.009, rot_deg=(0.0, 0.0, ci * 18.0), mat_idx=3
        )

    body_obj = build_mesh_object(
        ASSET_ID,
        bm,
        ["SLOT_DADO_GREEN", "SLOT_METAL_IRON", "SLOT_WALL_PLASTER", "SLOT_CHALKBOARD"],
        uv_scale=2.0,
    )

    # 4. Animated 3-blade rotor inside the safety cage
    pivot = add_pivot_empty(
        "PIVOT_FAN_BLADES_STAND", (0.0, -0.035, head_z), parent=body_obj, axis_display_size=0.10
    )
    bm_rotor = bmesh.new()
    add_cylinder(
        bm_rotor,
        (0.0, -0.010, 0.0),
        0.030,
        0.022,
        0.044,
        segments=16,
        rot_deg=(90.0, 0.0, 0.0),
        mat_idx=1,
    )
    for bi in range(3):
        ang_deg = bi * 120.0 + 18.0
        ang_rad = math.radians(ang_deg)
        ca, sa = math.cos(ang_rad), math.sin(ang_rad)
        # Wide rounded retro paddle blade pitched 22 deg
        add_box(
            bm_rotor,
            (ca * 0.105, 0.0, sa * 0.105),
            (0.155, 0.006, 0.115),
            rot_deg=(22.0, -ang_deg, 0.0),
            bevel=0.004,
            mat_idx=0,
        )
    rotor_obj = build_mesh_object(
        f"{ASSET_ID}_Rotor", bm_rotor, ["SLOT_DADO_GREEN", "SLOT_METAL_IRON"], uv_scale=2.0
    )
    rotor_obj.parent = pivot
    return body_obj


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
