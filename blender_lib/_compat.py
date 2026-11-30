"""Cross-version Blender 4.x/5.x helpers and pure-Python math utilities."""

from __future__ import annotations

import math
from collections.abc import Sequence
from typing import Any


def srgb_to_linear(value: float) -> float:
    """Convert an sRGB channel in [0, 1] to linear light space."""
    if value <= 0.04045:
        return value / 12.92
    return ((value + 0.055) / 1.055) ** 2.4


def hex_to_rgba(hex_color: str, alpha: float = 1.0) -> tuple[float, float, float, float]:
    """Convert `#RRGGBB` (or `RRGGBB`) hex string into linear RGBA floats for Blender."""
    cleaned = hex_color.strip().lstrip("#")
    if len(cleaned) != 6:
        raise ValueError(f"Expected 6-digit hex color, got `{hex_color}`")
    try:
        r = int(cleaned[0:2], 16) / 255.0
        g = int(cleaned[2:4], 16) / 255.0
        b = int(cleaned[4:6], 16) / 255.0
    except ValueError as exc:
        raise ValueError(f"Invalid hex color `{hex_color}`") from exc
    return (srgb_to_linear(r), srgb_to_linear(g), srgb_to_linear(b), float(alpha))


def ensure_node_tree(datablock: Any) -> Any:
    """Enable nodes when `use_nodes` exists (Blender 4.x) and return `node_tree`."""
    if hasattr(datablock, "use_nodes") and not datablock.use_nodes:
        datablock.use_nodes = True
    return datablock.node_tree


def find_node_by_type(node_tree: Any, node_type: str) -> Any | None:
    """Look up the first node matching `node.type == node_type` (locale-independent)."""
    for node in node_tree.nodes:
        if getattr(node, "type", None) == node_type:
            return node
    return None


def get_socket(sockets: Any, *candidate_names: str) -> Any | None:
    """Resolve a node socket by identifier first, then by display name."""
    socket_list = list(sockets)
    for target in candidate_names:
        for sock in socket_list:
            if getattr(sock, "identifier", None) == target and getattr(sock, "enabled", True):
                return sock
    for target in candidate_names:
        for sock in socket_list:
            if getattr(sock, "name", None) == target and getattr(sock, "enabled", True):
                return sock
    for target in candidate_names:
        for sock in socket_list:
            if getattr(sock, "identifier", None) == target or getattr(sock, "name", None) == target:
                return sock
    return None


def set_render_engine(scene: Any, prefer: str = "eevee") -> str:
    """Set scene render engine safely across Blender 4.x and 5.x identifiers."""
    key = prefer.strip().lower()
    if key == "eevee":
        candidates = ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT")
    elif key == "cycles":
        candidates = ("CYCLES",)
    else:
        candidates = (prefer,)

    last_err: Exception | None = None
    for engine_id in candidates:
        try:
            scene.render.engine = engine_id
            return str(scene.render.engine)
        except TypeError as exc:
            last_err = exc
    raise RuntimeError(f"Unable to set render engine `{prefer}` (tried {candidates}): {last_err}")


def set_view_transform_safe(
    scene: Any,
    preferred: Sequence[str] = ("AgX", "Filmic", "Standard"),
) -> str:
    """Apply the first supported view transform without crashing in headless builds."""
    for name in preferred:
        try:
            scene.view_settings.view_transform = name
            return str(scene.view_settings.view_transform)
        except TypeError:
            continue
    return str(getattr(scene.view_settings, "view_transform", ""))


def ensure_collection(name: str, parent: Any | None = None) -> Any:
    """Get or create a Blender Collection linked under `parent` (or scene root)."""
    import bpy

    target_parent = parent if parent is not None else bpy.context.scene.collection
    col = bpy.data.collections.get(name)
    if col is None:
        col = bpy.data.collections.new(name)
    if col.name not in target_parent.children:
        target_parent.children.link(col)
    return col


def _norm3(v: Sequence[float]) -> tuple[float, float, float]:
    length = math.sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2])
    if length < 1e-9:
        raise ValueError("Vector length is zero; cannot normalize.")
    return (v[0] / length, v[1] / length, v[2] / length)


def _cross3(a: Sequence[float], b: Sequence[float]) -> tuple[float, float, float]:
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def compute_look_at_rotation_euler(
    location: Sequence[float],
    target: Sequence[float],
) -> tuple[float, float, float]:
    """Compute XYZ Euler rotation (radians) so a Blender camera at `location` aims at `target`.

    Blender cameras point down local `-Z` with local `+Y` as camera-up.
    """
    dx = target[0] - location[0]
    dy = target[1] - location[1]
    dz = target[2] - location[2]
    fwd = _norm3((dx, dy, dz))
    cam_z = (-fwd[0], -fwd[1], -fwd[2])

    world_up = (0.0, 0.0, 1.0)
    dot_up = abs(fwd[0] * world_up[0] + fwd[1] * world_up[1] + fwd[2] * world_up[2])
    ref_up = (0.0, 1.0, 0.0) if dot_up > 0.995 else world_up

    cam_x = _norm3(_cross3(fwd, ref_up))
    cam_y = _norm3(_cross3(cam_z, cam_x))

    # Rotation matrix R has columns [cam_x, cam_y, cam_z].
    # For XYZ Euler: R = Rz(rz) @ Ry(ry) @ Rx(rx), so R[2][0] = -sin(ry).
    r00 = cam_x[0]
    r10, r11, r12 = cam_x[1], cam_y[1], cam_z[1]
    r20, r21, r22 = cam_x[2], cam_y[2], cam_z[2]

    sin_ry = max(-1.0, min(1.0, -r20))
    ry = math.asin(sin_ry)
    if abs(math.cos(ry)) > 1e-6:
        rx = math.atan2(r21, r22)
        rz = math.atan2(r10, r00)
    else:
        rx = math.atan2(-r12, r11)
        rz = 0.0
    return (rx, ry, rz)
