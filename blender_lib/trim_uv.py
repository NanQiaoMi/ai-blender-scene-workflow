"""Architectural Trim Sheet horizontal V-band UV mapping utilities."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

# Six canonical horizontal strips ordered top-to-bottom matching `trim_jobs.json`
STANDARD_TRIM_BANDS: tuple[str, ...] = (
    "plinth_stone",
    "cornice_wood",
    "gutter_metal",
    "window_sill",
    "stair_nosing",
    "iron_hardware",
)


def compute_trim_uv_rect(
    band_name: str,
    *,
    bands: Sequence[str] = STANDARD_TRIM_BANDS,
    inset_v: float = 0.006,
) -> tuple[float, float]:
    """Return `(v_min, v_max)` in `[0, 1]` UV space for the named horizontal trim strip."""
    band_list = list(bands)
    if band_name not in band_list:
        raise ValueError(f"Unknown trim band `{band_name}`; expected one of {band_list}")
    idx = band_list.index(band_name)
    count = len(band_list)
    band_h = 1.0 / float(count)
    # Band 0 sits at the top of image (V = 1.0 - band_h .. 1.0)
    raw_v_max = 1.0 - float(idx) * band_h
    raw_v_min = raw_v_max - band_h
    pad = max(0.0, min(band_h * 0.25, float(inset_v)))
    return (round(raw_v_min + pad, 6), round(raw_v_max - pad, 6))


def map_world_to_trim_uv(
    u_meters: float,
    v_frac: float,
    v_min: float,
    v_max: float,
    *,
    tile_u_m: float = 1.0,
) -> tuple[float, float]:
    """Map longitudinal meter coordinate and normalized cross-strip fraction into Trim UV space."""
    if tile_u_m <= 0.0:
        raise ValueError("`tile_u_m` must be > 0.0")
    vf = max(0.0, min(1.0, float(v_frac)))
    u = float(u_meters) / float(tile_u_m)
    v = float(v_min) + vf * (float(v_max) - float(v_min))
    return (u, v)


def apply_trim_band_uv(
    obj: Any,
    band_name: str,
    *,
    face_indices: Sequence[int] | None = None,
    tile_u_m: float = 1.0,
    uv_layer_name: str = "UVMap",
    inset_v: float = 0.006,
) -> tuple[float, float]:
    """Map selected faces (or all faces) of `obj` onto a horizontal Trim Sheet V-band."""
    import bmesh

    if getattr(obj, "type", None) != "MESH":
        raise TypeError("`obj` must be a Blender MESH object.")

    v_min, v_max = compute_trim_uv_rect(band_name, inset_v=inset_v)
    mesh = obj.data
    bm = bmesh.new()
    bm.from_mesh(mesh)
    uv_layer = bm.loops.layers.uv.get(uv_layer_name) or bm.loops.layers.uv.new(uv_layer_name)

    target_set = set(face_indices) if face_indices is not None else None
    target_faces = [f for f in bm.faces if target_set is None or f.index in target_set]
    if not target_faces:
        bm.free()
        return (v_min, v_max)

    xs = [loop.vert.co.x for f in target_faces for loop in f.loops]
    ys = [loop.vert.co.y for f in target_faces for loop in f.loops]
    zs = [loop.vert.co.z for f in target_faces for loop in f.loops]
    span_x = max(xs) - min(xs)
    span_y = max(ys) - min(ys)
    min_z, span_z = min(zs), max(1e-4, max(zs) - min(zs))
    use_x_u = span_x >= span_y

    for face in target_faces:
        for loop in face.loops:
            co = loop.vert.co
            u_m = co.x if use_x_u else co.y
            v_frac = (co.z - min_z) / span_z
            loop[uv_layer].uv = map_world_to_trim_uv(u_m, v_frac, v_min, v_max, tile_u_m=tile_u_m)

    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    return (v_min, v_max)
