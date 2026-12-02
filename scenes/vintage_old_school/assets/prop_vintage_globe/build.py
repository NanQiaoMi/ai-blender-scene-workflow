"""Standalone asset builder: prop_vintage_globe (0.36 x 0.36 x 0.48 m)."""

from __future__ import annotations

import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import bmesh  # noqa: E402
import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402

from scenes.vintage_old_school.assets._geo_utils import (  # noqa: E402
    add_box,
    add_cylinder,
    add_lathe,
    add_pivot_empty,
    add_sphere,
    build_mesh_object,
    run_build_and_save,
)

ASSET_ID = "prop_vintage_globe"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def _add_swept_arc_ribbon(
    bm: bmesh.types.BMesh,
    pts: list[tuple[float, float, float]],
    half_w_y: float,
    half_t_rad: float,
    mat_idx: int,
) -> None:
    """Loft a smooth continuous curved brass ribbon along X-Z curve points."""
    rings: list[list[bmesh.types.BMVert]] = []
    n = len(pts)
    for idx, p in enumerate(pts):
        cur = Vector(p)
        prev = Vector(pts[max(0, idx - 1)])
        nxt = Vector(pts[min(n - 1, idx + 1)])
        tangent = nxt - prev
        tangent.y = 0.0
        tangent = Vector((0.0, 0.0, 1.0)) if tangent.length < 1e-6 else tangent.normalized()
        out_xz = Vector((tangent.z, 0.0, -tangent.x)).normalized()
        up_y = Vector((0.0, 1.0, 0.0))
        corners = (
            cur - up_y * half_w_y - out_xz * half_t_rad,
            cur + up_y * half_w_y - out_xz * half_t_rad,
            cur + up_y * half_w_y + out_xz * half_t_rad,
            cur - up_y * half_w_y + out_xz * half_t_rad,
        )
        rings.append([bm.verts.new(c) for c in corners])
    faces: list[bmesh.types.BMFace] = []
    for r in range(len(rings) - 1):
        a, b = rings[r], rings[r + 1]
        for k in range(4):
            kn = (k + 1) % 4
            faces.append(bm.faces.new((a[k], a[kn], b[kn], b[k])))
    faces.append(bm.faces.new((rings[0][3], rings[0][2], rings[0][1], rings[0][0])))
    faces.append(bm.faces.new((rings[-1][0], rings[-1][1], rings[-1][2], rings[-1][3])))
    for f in faces:
        f.material_index = mat_idx


def build() -> bpy.types.Object:
    bm_stand = bmesh.new()

    # 1. Turned stepped circular wooden base (z = 0.00 .. 0.095, mat_idx 0 = SLOT_WOOD_DESK)
    add_lathe(
        bm_stand,
        [
            (0.095, 0.0),
            (0.095, 0.016),
            (0.082, 0.028),
            (0.068, 0.038),
            (0.028, 0.056),
            (0.022, 0.088),
            (0.034, 0.098),
        ],
        segments=28,
        close_bottom=True,
        close_top=True,
        mat_idx=0,
    )

    # 2. Turned brass mounting collar & bolt neck solidly bridging base -> meridian arm (zero gap!)
    center_z = 0.285
    arc_r = 0.172
    meridian_bot_z = center_z - arc_r  # 0.113 m
    add_lathe(
        bm_stand,
        [
            (0.026, 0.096),
            (0.026, 0.105),
            (0.015, 0.112),
            (0.018, 0.122),
            (0.010, 0.126),
        ],
        segments=20,
        close_bottom=True,
        close_top=True,
        mat_idx=1,
    )
    add_box(bm_stand, (0.0, 0.0, meridian_bot_z + 0.004), (0.022, 0.024, 0.018), mat_idx=1)

    # 3. Continuous smooth lofted brass meridian C-arm from bottom (-188°) -> top (+23.5°)
    segs = 28
    a_start = math.radians(23.5)
    a_end = math.radians(-188.0)
    arc_pts: list[tuple[float, float, float]] = []
    for i in range(segs + 1):
        am = a_start + (a_end - a_start) * (i / segs)
        arc_pts.append((arc_r * math.sin(am), 0.0, center_z + arc_r * math.cos(am)))
    _add_swept_arc_ribbon(bm_stand, arc_pts, 0.0085, 0.0055, mat_idx=1)

    # Pole mounting ferrules + tilted steel axis spindle (23.5 deg)
    add_cylinder(
        bm_stand,
        (0.0, 0.0, center_z),
        0.0055,
        0.0055,
        0.352,
        segments=12,
        rot_deg=(0.0, 23.5, 0.0),
        mat_idx=1,
    )
    for sign_p in (-1.0, 1.0):
        px = sign_p * 0.166 * math.sin(math.radians(23.5))
        pz = center_z + sign_p * 0.166 * math.cos(math.radians(23.5))
        add_cylinder(
            bm_stand,
            (px, 0.0, pz),
            0.011,
            0.011,
            0.018,
            segments=12,
            rot_deg=(0.0, 23.5, 0.0),
            mat_idx=1,
        )

    stand_obj = build_mesh_object(
        ASSET_ID,
        bm_stand,
        ["SLOT_WOOD_DESK", "SLOT_METAL_IRON"],
        uv_scale=2.5,
        smooth_angle_deg=38.0,
    )
    pivot = add_pivot_empty(
        "PIVOT_GLOBE_SPIN", (0.0, 0.0, center_z), parent=stand_obj, axis_display_size=0.08
    )

    bm_sphere = bmesh.new()
    add_sphere(bm_sphere, (0.0, 0.0, 0.0), 0.155, u_segments=36, v_segments=24, mat_idx=0)
    # Subtle brass equatorial seam ring (mat_idx 1)
    add_cylinder(bm_sphere, (0.0, 0.0, 0.0), 0.1575, 0.1575, 0.005, segments=36, mat_idx=1)
    sphere_obj = build_mesh_object(
        f"{ASSET_ID}_Sphere",
        bm_sphere,
        ["SLOT_WOOD_DESK", "SLOT_METAL_IRON"],
        uv_scale=1.0,
        smooth_angle_deg=45.0,
    )
    sphere_obj.rotation_euler = (0.0, math.radians(23.5), 0.0)
    sphere_obj.parent = pivot
    return stand_obj


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
