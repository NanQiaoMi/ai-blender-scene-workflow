"""Zero-shadow surface decal placement and raycast snapping onto 3D meshes."""

from __future__ import annotations

import math
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from blender_lib.stylized_shader import build_decal_material


def _normalize3(v: Sequence[float]) -> tuple[float, float, float]:
    x, y, z = float(v[0]), float(v[1]), float(v[2])
    length = math.sqrt(x * x + y * y + z * z)
    if length < 1e-8:
        raise ValueError("`surface_normal` must be a non-zero vector.")
    return (x / length, y / length, z / length)


def _cross3(
    a: tuple[float, float, float], b: tuple[float, float, float]
) -> tuple[float, float, float]:
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def _dot3(a: tuple[float, float, float], b: tuple[float, float, float]) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _rot_matrix_to_euler_xyz(
    rx: tuple[float, float, float],
    ry: tuple[float, float, float],
    rz: tuple[float, float, float],
) -> tuple[float, float, float]:
    """Convert orthonormal basis columns `(rx, ry, rz)` into XYZ Euler angles (radians)."""
    # R = [rx | ry | rz], column vectors
    m20 = rx[2]
    sy = max(-1.0, min(1.0, -m20))
    pitch = math.asin(sy)
    if abs(math.cos(pitch)) > 1e-6:
        roll = math.atan2(ry[2], rz[2])
        yaw = math.atan2(rx[1], rx[0])
    else:
        roll = math.atan2(-rz[1], ry[1])
        yaw = 0.0
    return (roll, pitch, yaw)


def compute_decal_transform(
    surface_point: Sequence[float],
    surface_normal: Sequence[float],
    *,
    offset_m: float = 0.002,
    roll_deg: float = 0.0,
) -> dict[str, tuple[float, float, float]]:
    """Compute offset location and XYZ Euler aligning quad `+Z` with `surface_normal`."""
    nx, ny, nz = _normalize3(surface_normal)
    loc = (
        float(surface_point[0]) + nx * float(offset_m),
        float(surface_point[1]) + ny * float(offset_m),
        float(surface_point[2]) + nz * float(offset_m),
    )

    up_hint = (0.0, 0.0, 1.0) if abs(nz) < 0.98 else (0.0, 1.0, 0.0)
    z_axis = (nx, ny, nz)
    x_axis = _normalize3(_cross3(up_hint, z_axis))
    y_axis = _normalize3(_cross3(z_axis, x_axis))

    if roll_deg != 0.0:
        ang = math.radians(roll_deg)
        ca, sa = math.cos(ang), math.sin(ang)
        rx = (
            x_axis[0] * ca + y_axis[0] * sa,
            x_axis[1] * ca + y_axis[1] * sa,
            x_axis[2] * ca + y_axis[2] * sa,
        )
        ry = (
            -x_axis[0] * sa + y_axis[0] * ca,
            -x_axis[1] * sa + y_axis[1] * ca,
            -x_axis[2] * sa + y_axis[2] * ca,
        )
        x_axis, y_axis = rx, ry

    euler_rad = _rot_matrix_to_euler_xyz(x_axis, y_axis, z_axis)
    return {"location_m": loc, "rotation_euler": euler_rad}


def place_surface_decal(
    name: str,
    image_path: Path,
    surface_point: Sequence[float],
    surface_normal: Sequence[float],
    *,
    width_m: float = 0.6,
    height_m: float = 0.6,
    offset_m: float = 0.002,
    roll_deg: float = 0.0,
    roughness: float = 0.68,
    collection: Any | None = None,
) -> Any:
    """Create an upright-UV alpha decal card hovering `offset_m` off a surface without shadows."""
    import bmesh
    import bpy

    if width_m <= 0.0 or height_m <= 0.0:
        raise ValueError("`width_m` and `height_m` must be > 0.0")

    xf = compute_decal_transform(
        surface_point, surface_normal, offset_m=offset_m, roll_deg=roll_deg
    )
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.verify()
    hw, hh = width_m * 0.5, height_m * 0.5
    corners = (
        (-hw, -hh, 0.0, 0.0, 0.0),
        (hw, -hh, 0.0, 1.0, 0.0),
        (hw, hh, 0.0, 1.0, 1.0),
        (-hw, hh, 0.0, 0.0, 1.0),
    )
    verts = [bm.verts.new((cx, cy, cz)) for cx, cy, cz, _, _ in corners]
    face = bm.faces.new(verts)
    for loop, (_, _, _, u, v) in zip(face.loops, corners, strict=True):
        loop[uv_layer].uv = (u, v)

    mesh = bpy.data.meshes.new(f"{name}_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    mat = build_decal_material(
        f"DecalMat_{name}",
        image_path,
        roughness=roughness,
        use_uv=True,
        use_alpha=True,
    )
    mesh.materials.append(mat)

    obj = bpy.data.objects.new(name, mesh)
    obj.location = xf["location_m"]
    obj.rotation_euler = xf["rotation_euler"]
    obj.visible_shadow = False  # Prevents floating hover shadows against wall/floor
    target_col = collection or bpy.context.scene.collection
    target_col.objects.link(obj)
    return obj


def snap_decal_to_mesh(
    name: str,
    image_path: Path,
    target_obj: Any,
    ray_origin: Sequence[float],
    ray_direction: Sequence[float],
    *,
    width_m: float = 0.6,
    height_m: float = 0.6,
    max_dist_m: float = 15.0,
    offset_m: float = 0.002,
    roll_deg: float = 0.0,
    roughness: float = 0.68,
    collection: Any | None = None,
) -> Any:
    """Raycast onto `target_obj` and spawn a flush zero-shadow surface decal at the hit point."""
    from mathutils import Vector

    if getattr(target_obj, "type", None) != "MESH":
        raise TypeError("`target_obj` must be a Blender MESH object.")

    mw = target_obj.matrix_world
    inv_mw = mw.inverted_safe()
    local_orig = inv_mw @ Vector(ray_origin)
    local_dir = (inv_mw.to_3x3() @ Vector(ray_direction)).normalized()

    hit, local_pt, local_nrm, _ = target_obj.ray_cast(
        local_orig, local_dir, distance=float(max_dist_m)
    )
    if not hit:
        raise RuntimeError(
            f"Decal ray from {tuple(ray_origin)} dir {tuple(ray_direction)} "
            f"missed `{target_obj.name}`."
        )

    world_pt = mw @ local_pt
    nmat = mw.to_3x3().inverted_safe().transposed()
    world_nrm = (nmat @ local_nrm).normalized()
    return place_surface_decal(
        name,
        image_path,
        (world_pt.x, world_pt.y, world_pt.z),
        (world_nrm.x, world_nrm.y, world_nrm.z),
        width_m=width_m,
        height_m=height_m,
        offset_m=offset_m,
        roll_deg=roll_deg,
        roughness=roughness,
        collection=collection,
    )
