"""Standalone Blender build script for `window_corner_plant` (高精窗角盆栽与垂藤叶片).

Conventions:
- Units: real-world meters.
- Origin: bottom-center of terracotta pot at (0, 0, 0).
"""

from __future__ import annotations

import math
import random
from pathlib import Path

ASSET_ID = "window_corner_plant"
DIMENSIONS_M = (0.55, 0.45, 0.52)


def _add_curved_leaf(
    bm: object,
    origin: tuple[float, float, float],
    yaw: float,
    pitch: float,
    length: float,
    width: float,
) -> None:
    """Append a pointed, gently arched diamond/lanceolate leaf blade into `bm`."""
    # Local leaf vertices along +X (stem -> mid-left/right -> tip with downward arch)
    local_pts = [
        (0.0, 0.0, 0.0),
        (length * 0.35, -width * 0.5, length * 0.14),
        (length * 0.40, 0.0, length * 0.10),
        (length * 0.35, width * 0.5, length * 0.14),
        (length * 0.72, -width * 0.32, length * 0.06),
        (length * 0.72, width * 0.32, length * 0.06),
        (length, 0.0, -length * 0.12),
    ]
    cy, sy = math.cos(yaw), math.sin(yaw)
    cp, sp = math.cos(pitch), math.sin(pitch)

    verts = []
    for lx, ly, lz in local_pts:
        # Pitch around Y
        px = lx * cp + lz * sp
        py = ly
        pz = -lx * sp + lz * cp
        # Yaw around Z
        wx = px * cy - py * sy + origin[0]
        wy = px * sy + py * cy + origin[1]
        wz = pz + origin[2]
        verts.append(bm.verts.new((wx, wy, wz)))

    bm.faces.new((verts[0], verts[1], verts[2]))
    bm.faces.new((verts[0], verts[2], verts[3]))
    bm.faces.new((verts[1], verts[4], verts[2]))
    bm.faces.new((verts[2], verts[5], verts[3]))
    bm.faces.new((verts[2], verts[4], verts[6]))
    bm.faces.new((verts[2], verts[6], verts[5]))


def build_asset() -> object:
    """Build `window_corner_plant` with rimmed terracotta pot and 60+ arched ivy leaves."""
    import bmesh
    import bpy

    root = bpy.data.objects.new(ASSET_ID, None)
    root.empty_display_type = "PLAIN_AXES"
    bpy.context.scene.collection.objects.link(root)

    # 1. Rimmed terracotta flower pot + dark soil mound
    pot_mesh = bpy.data.meshes.new("Plant_TerracottaPot_mesh")
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=24, radius1=0.085, radius2=0.115, depth=0.17)
    ret_rim = bmesh.ops.create_cone(
        bm, cap_ends=True, segments=24, radius1=0.124, radius2=0.128, depth=0.036
    )
    for v in ret_rim["verts"]:
        v.co.z += 0.082
    bm.to_mesh(pot_mesh)
    bm.free()
    for poly in pot_mesh.polygons:
        poly.use_smooth = True
    pot = bpy.data.objects.new("Plant_TerracottaPot", pot_mesh)
    pot.location = (0.0, 0.0, 0.085)
    bpy.context.scene.collection.objects.link(pot)
    pot.parent = root

    soil_mesh = bpy.data.meshes.new("Plant_Soil_mesh")
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=20, radius1=0.108, radius2=0.105, depth=0.025)
    bm.to_mesh(soil_mesh)
    bm.free()
    soil = bpy.data.objects.new("Plant_Soil", soil_mesh)
    soil.location = (0.0, 0.0, 0.175)
    bpy.context.scene.collection.objects.link(soil)
    soil.parent = root

    # 2. 64 individual arched leaves in tiered rosette + 4 cascading trailing ivy vines
    leaves_mesh = bpy.data.meshes.new("Plant_FoliageLeaves_mesh")
    bm = bmesh.new()
    rng = random.Random(1988)

    # Upper & outer crown rosettes
    for tier_z, count, pitch_base, len_range in (
        (0.19, 22, -0.15, (0.11, 0.16)),
        (0.22, 18, 0.25, (0.09, 0.14)),
        (0.25, 12, 0.65, (0.07, 0.11)),
    ):
        for i in range(count):
            yaw = (i / count) * math.tau + rng.uniform(-0.18, 0.18)
            r_off = rng.uniform(0.01, 0.065)
            ox = r_off * math.cos(yaw)
            oy = r_off * math.sin(yaw)
            length = rng.uniform(*len_range)
            width = length * rng.uniform(0.45, 0.62)
            pitch = pitch_base + rng.uniform(-0.18, 0.18)
            _add_curved_leaf(bm, (ox, oy, tier_z), yaw, pitch, length, width)

    # Trailing ivy vines hanging gracefully over the front (-Y) edge of the bookshelf
    for vine_idx, vx in enumerate((-0.09, -0.02, 0.06, 0.12)):
        for step in range(5):
            vz = 0.17 - step * 0.055
            vy = -0.11 - step * 0.022 + rng.uniform(-0.01, 0.01)
            yaw = -math.pi * 0.5 + (0.45 if (step + vine_idx) % 2 == 0 else -0.45)
            _add_curved_leaf(
                bm,
                (vx + rng.uniform(-0.02, 0.02), vy, vz),
                yaw,
                -0.65 + rng.uniform(-0.15, 0.15),
                rng.uniform(0.065, 0.095),
                rng.uniform(0.042, 0.058),
            )

    bm.to_mesh(leaves_mesh)
    bm.free()
    for poly in leaves_mesh.polygons:
        poly.use_smooth = True
    leaves = bpy.data.objects.new("Plant_FoliageLeaves", leaves_mesh)
    bpy.context.scene.collection.objects.link(leaves)
    leaves.parent = root

    return root


def main() -> None:
    """Build `window_corner_plant` and save standalone `asset.blend`."""
    import bpy

    bpy.ops.wm.read_factory_settings(use_empty=True)
    build_asset()
    out_blend = Path(__file__).resolve().parent / "asset.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(out_blend))


if __name__ == "__main__":
    main()
