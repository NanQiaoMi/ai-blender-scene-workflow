"""Pipeline adapter for complex organic AI Image-to-3D meshes (MCP `generate_3d` / local files)."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import Any

SUPPORTED_MESH_EXTS: tuple[str, ...] = (".glb", ".gltf", ".obj", ".fbx")


def resolve_ai_3d_asset_paths(scene_dir: Path, asset_id: str) -> dict[str, Path]:
    """Return canonical directory and output paths for an `ai_3d_mesh` asset."""
    root = scene_dir.resolve()
    asset_dir = root / "assets" / asset_id
    return {
        "asset_dir": asset_dir,
        "source_dir": asset_dir / "source_3d",
        "blend_path": asset_dir / "asset.blend",
        "baked_albedo": root / "refs" / "assets" / asset_id / "projected_albedo.png",
    }


def find_imported_mesh_file(asset_dir: Path) -> Path | None:
    """Locate the newest supported `.glb/.gltf/.obj/.fbx` mesh under `asset_dir`."""
    candidates: list[Path] = []
    for search_dir in (asset_dir / "source_3d", asset_dir):
        if not search_dir.is_dir():
            continue
        for ext in SUPPORTED_MESH_EXTS:
            candidates.extend(sorted(search_dir.glob(f"*{ext}")))
    if not candidates:
        return None
    return max(candidates, key=lambda p: p.stat().st_mtime)


def build_mcp_generate_3d_spec(
    asset: dict[str, Any],
    multiview_paths: Sequence[Path] = (),
    *,
    provider: str = "auto",
    quality: str = "high",
) -> dict[str, Any]:
    """Build exact parameter spec for Blender MCP `generate_3d` from a manifest asset entry."""
    aid = str(asset["id"])
    desc = str(asset.get("description") or asset.get("name") or aid).strip()
    dims = asset.get("dimensions_m") or {}
    wx = max(0.05, float(dims.get("width_x", 1.0)))
    dy = max(0.05, float(dims.get("depth_y", 1.0)))
    hz = max(0.05, float(dims.get("height_z", 1.0)))
    max_dim = max(wx, dy, hz)

    spec: dict[str, Any] = {
        "name": aid,
        "prompt": (
            f"{desc}, clean watertight manifold 3D prop, realistic bevels, zero base pedestal"
        ),
        "provider": provider,
        "quality": quality,
        "bbox_condition": [
            round(wx / max_dim, 3),
            round(dy / max_dim, 3),
            round(hz / max_dim, 3),
        ],
        "target_dimensions_m": {"width_x": wx, "depth_y": dy, "height_z": hz},
    }
    if multiview_paths:
        first = Path(multiview_paths[0]).resolve()
        spec["image"] = str(first.parent if len(multiview_paths) > 1 else first)
        spec["views"] = [str(Path(p).resolve()) for p in multiview_paths[:5]]
    return spec
