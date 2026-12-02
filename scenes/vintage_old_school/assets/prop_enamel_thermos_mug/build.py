"""Standalone asset builder: prop_enamel_thermos_mug (0.34 x 0.16 x 0.34 m).

Authentic 1980s Chinese teacher lectern tea set:
- Cream enamel tea mug with dark-blue rim ring, crimson stripe accent, domed lid &
  smooth curved C-strap handle;
- Tall woven-bamboo thermos flask (竹壳暖水瓶) standing beside the mug with bamboo
  reinforcing hoops, metal pouring spout & collar, red cork stopper, and smooth swept handle.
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
from mathutils import Vector  # noqa: E402

from scenes.vintage_old_school.assets._geo_utils import (  # noqa: E402
    add_cylinder,
    add_lathe,
    build_mesh_object,
    run_build_and_save,
)

ASSET_ID = "prop_enamel_thermos_mug"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def _add_swept_strap_handle(
    bm: bmesh.types.BMesh,
    pts: list[tuple[float, float, float]],
    half_w_y: float,
    half_t_rad: float,
    mat_idx: int,
) -> None:
    """Loft a smooth watertight rectangular strap handle along X-Z curve points."""
    rings: list[list[bmesh.types.BMVert]] = []
    n = len(pts)
    for idx, p in enumerate(pts):
        cur = Vector(p)
        prev = Vector(pts[max(0, idx - 1)])
        nxt = Vector(pts[min(n - 1, idx + 1)])
        tangent = nxt - prev
        tangent.y = 0.0
        if tangent.length < 1e-6:
            tangent = Vector((0.0, 0.0, 1.0))
        else:
            tangent.normalize()
        # Outward radial normal in X-Z plane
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
    bm = bmesh.new()

    # 1. Cream enamel tea mug at (0, 0, 0) with dark-blue rim ring & crimson body accent band
    add_lathe(
        bm,
        [
            (0.052, 0.0),
            (0.056, 0.008),
            (0.056, 0.136),
            (0.052, 0.136),
            (0.052, 0.012),
        ],
        segments=28,
        close_bottom=True,
        mat_idx=0,
    )
    # Subtle vintage crimson decorative band around upper-mid belly
    add_cylinder(bm, (0.0, 0.0, 0.095), 0.0568, 0.0568, 0.016, segments=28, mat_idx=3)
    add_lathe(
        bm,
        [
            (0.056, 0.136),
            (0.062, 0.146),
            (0.056, 0.150),
            (0.052, 0.146),
            (0.052, 0.136),
        ],
        segments=28,
        mat_idx=1,
    )
    # Domed lid + knob on top
    add_lathe(
        bm,
        [
            (0.060, 0.148),
            (0.058, 0.158),
            (0.036, 0.168),
            (0.010, 0.172),
            (0.014, 0.184),
            (0.011, 0.190),
        ],
        segments=28,
        close_top=True,
        mat_idx=0,
    )
    # Smooth curved C-strap mug handle (+X side)
    mug_pts: list[tuple[float, float, float]] = []
    for i in range(15):
        t = i / 14.0
        ang = math.radians(82.0 - 164.0 * t)
        hx = 0.052 + 0.036 * math.cos(ang)
        hz = 0.076 + 0.044 * math.sin(ang)
        mug_pts.append((hx, 0.0, hz))
    _add_swept_strap_handle(bm, mug_pts, 0.008, 0.0045, mat_idx=0)

    # 2. Classic 1980s woven-bamboo thermos flask (竹壳暖水瓶, h=0.34m) at x = -0.17, y = +0.02
    tx, ty = -0.17, 0.02
    add_lathe(
        bm,
        [
            (0.068, 0.0),
            (0.072, 0.022),
            (0.070, 0.235),
            (0.052, 0.275),
            (0.036, 0.295),
        ],
        segments=28,
        center=(tx, ty, 0.0),
        close_bottom=True,
        mat_idx=2,  # bamboo woven shell
    )
    # 3 raised split-bamboo reinforcing hoops binding the woven casing
    for hoop_z in (0.055, 0.145, 0.228):
        add_cylinder(bm, (tx, ty, hoop_z), 0.0725, 0.0725, 0.012, segments=28, mat_idx=2)

    # Metal pouring collar, flared pouring lip & red cork stopper
    add_cylinder(bm, (tx, ty, 0.298), 0.040, 0.046, 0.024, segments=24, mat_idx=4)
    add_cylinder(bm, (tx, ty, 0.312), 0.047, 0.042, 0.008, segments=24, mat_idx=4)
    add_cylinder(bm, (tx, ty, 0.326), 0.026, 0.030, 0.032, segments=18, mat_idx=3)

    # Smooth swept bamboo thermos strap handle on -X side with metal bracket ferrules
    thermos_pts: list[tuple[float, float, float]] = []
    for i in range(15):
        t = i / 14.0
        ang = math.radians(-78.0 + 156.0 * t)
        hx = tx - 0.068 - 0.036 * math.cos(ang)
        hz = 0.142 + 0.076 * math.sin(ang)
        thermos_pts.append((hx, ty, hz))
    _add_swept_strap_handle(bm, thermos_pts, 0.009, 0.0055, mat_idx=2)
    for collar_z in (0.068, 0.216):
        add_cylinder(
            bm,
            (tx - 0.072, ty, collar_z),
            0.011,
            0.011,
            0.022,
            segments=10,
            rot_deg=(0.0, 90.0, 0.0),
            mat_idx=4,
        )

    return build_mesh_object(
        ASSET_ID,
        bm,
        [
            "SLOT_WALL_PLASTER",
            "SLOT_CHALKBOARD",
            "SLOT_WOOD_DESK",
            "SLOT_FABRIC_CURTAIN",
            "SLOT_METAL_IRON",
        ],
        uv_scale=3.0,
        smooth_angle_deg=35.0,
    )


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
