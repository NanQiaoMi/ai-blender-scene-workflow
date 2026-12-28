"""Recording stand-in for ``bmesh``: build and measure kit pieces without Blender.

``craft_kit``'s loft/sweep helpers only call ``bm.verts.new(co)`` and ``bm.faces.new(verts)``
and set ``face.material_index``; :class:`RecordingBMesh` records exactly that. ``kit-expand``
uses it to write each generated asset's true ``dimensions_m``, and tests feed the result to
``detail_metrics.compute_mesh_detail_metrics`` — the same numbers Gate 3 computes in Blender.
"""

from __future__ import annotations

from typing import Any


class _Vert:
    __slots__ = ("co", "index")

    def __init__(self, co, index: int) -> None:
        self.co = tuple(float(c) for c in co)
        self.index = index


class _Face:
    __slots__ = ("verts", "material_index")

    def __init__(self, verts) -> None:
        self.verts = list(verts)
        self.material_index = 0


class _Verts(list):
    def new(self, co) -> _Vert:
        v = _Vert(co, len(self))
        self.append(v)
        return v


class _Faces(list):
    def new(self, verts) -> _Face:
        f = _Face(verts)
        self.append(f)
        return f


class RecordingBMesh:
    def __init__(self) -> None:
        self.verts = _Verts()
        self.faces = _Faces()

    def arrays(self) -> tuple[list[tuple[float, float, float]], list[list[int]], list[int]]:
        verts = [v.co for v in self.verts]
        faces = [[v.index for v in f.verts] for f in self.faces]
        mats = [f.material_index for f in self.faces]
        return verts, faces, mats

    def bounds(self) -> tuple[tuple[float, ...], tuple[float, ...]]:
        xs = [v.co for v in self.verts]
        lo = tuple(min(p[i] for p in xs) for i in range(3))
        hi = tuple(max(p[i] for p in xs) for i in range(3))
        return lo, hi


def measure(
    bm: RecordingBMesh, slots: list[str], family_map: dict[str, str] | None = None
) -> dict[str, Any]:
    from blender_lib.detail_metrics import compute_mesh_detail_metrics

    verts, faces, mats = bm.arrays()
    return compute_mesh_detail_metrics(
        verts, faces, face_materials=[slots[m] for m in mats], family_map=family_map
    )


FakeBMesh = RecordingBMesh  # historical name used by tests


def measure_piece(
    piece: str,
    params: dict[str, Any],
    roles: list[str],
    slots: list[str],
    family_map: dict[str, str] | None = None,
    *,
    include_metrics: bool = True,
) -> dict[str, Any]:
    """Build one piece offline; return its bbox (asset frame), size in mm and detail metrics."""
    from blender_lib.kits.pieces import build_piece

    bm = RecordingBMesh()
    build_piece(bm, piece, params, roles)
    lo, hi = bm.bounds()
    size = tuple(round(hi[i] - lo[i], 3) for i in range(3))
    center = tuple(round((hi[i] + lo[i]) / 2.0, 4) for i in range(2)) + (round(lo[2], 4),)
    return {
        "lo": lo,
        "hi": hi,
        "size": size,
        "bottom_center": center,
        "metrics": measure(bm, slots, family_map) if include_metrics else None,
    }
