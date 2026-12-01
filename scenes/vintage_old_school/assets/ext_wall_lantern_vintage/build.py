"""Standalone asset builder: ext_wall_lantern_vintage (0.34 x 0.28 x 0.42 m)."""

from __future__ import annotations

import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import bmesh  # noqa: E402
import bpy  # noqa: E402

from scenes.vintage_old_school.assets._geo_utils import (  # noqa: E402
    add_cylinder,
    add_lathe,
    add_sphere,
    build_mesh_object,
    run_build_and_save,
)

ASSET_ID = "ext_wall_lantern_vintage"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()

    # Wall backplate rosette on +X side mounting onto facade wall
    add_cylinder(
        bm, (0.15, 0.0, 0.22), 0.055, 0.055, 0.022, segments=16, rot_deg=(0.0, 90.0, 0.0), mat_idx=0
    )

    # Smooth continuous curved swan-neck iron conduit arm arching out from +X wall to -X shade
    rings = []
    tube_r = 0.011
    tube_segs = 10
    arc_steps = 14
    for i in range(arc_steps + 1):
        t = i / arc_steps
        ang = math.radians(-10.0 + 190.0 * t)
        cx = 0.042 + 0.108 * math.cos(ang)
        cz = 0.235 + 0.115 * math.sin(ang)
        # Radial normal in XZ plane
        nx, nz = math.cos(ang), math.sin(ang)
        ring = []
        for j in range(tube_segs):
            phi = (2.0 * math.pi * j) / tube_segs
            cp, sp = math.cos(phi), math.sin(phi)
            vx = cx + tube_r * cp * nx
            vy = tube_r * sp
            vz = cz + tube_r * cp * nz
            ring.append(bm.verts.new((vx, vy, vz)))
        rings.append(ring)
    for i in range(arc_steps):
        r0, r1 = rings[i], rings[i + 1]
        for j in range(tube_segs):
            k = (j + 1) % tube_segs
            f = bm.faces.new((r0[j], r0[k], r1[k], r1[j]))
            f.material_index = 0

    # Flared conical enamel porch shade & glass bulb hanging at x = -0.065
    add_lathe(
        bm,
        [(0.022, 0.24), (0.045, 0.21), (0.132, 0.145), (0.138, 0.135), (0.128, 0.135)],
        segments=24,
        center=(-0.065, 0.0, 0.0),
        close_top=True,
        mat_idx=0,
    )
    add_sphere(bm, (-0.065, 0.0, 0.105), 0.044, u_segments=16, v_segments=12, mat_idx=0)

    return build_mesh_object(ASSET_ID, bm, ["SLOT_METAL_IRON"], uv_scale=3.0, smooth_angle_deg=35.0)


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
