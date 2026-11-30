"""Offline pure-Python unit tests for `blender_lib` (no `bpy` runtime required)."""

from __future__ import annotations

import json
import math
from pathlib import Path
from types import SimpleNamespace

import pytest

from blender_lib import (
    _compat,
    clay_turntable,
    lighting_env,
    scene_assembler,
    stylized_shader,
)


def _euler_xyz_forward_z_minus(rx: float, ry: float, rz: float) -> tuple[float, float, float]:
    """Compute world direction of local (0, 0, -1) under XYZ Euler rotation."""
    cx, sx = math.cos(rx), math.sin(rx)
    cy, sy = math.cos(ry), math.sin(ry)
    cz, sz = math.cos(rz), math.sin(rz)
    # Third column of Rz * Ry * Rx is local +Z; negate it for camera -Z forward.
    zx = cz * sy * cx + sz * sx
    zy = sz * sy * cx - cz * sx
    zz = cy * cx
    return (-zx, -zy, -zz)


def test_srgb_and_hex_to_rgba() -> None:
    assert _compat.srgb_to_linear(0.0) == 0.0
    assert _compat.srgb_to_linear(1.0) == pytest.approx(1.0)

    r, g, b, a = _compat.hex_to_rgba("#80FF00", alpha=0.5)
    assert 0.20 < r < 0.23
    assert g == pytest.approx(1.0)
    assert b == 0.0
    assert a == 0.5

    with pytest.raises(ValueError):
        _compat.hex_to_rgba("#FFF")


def test_compat_node_and_engine_helpers() -> None:
    # Blender 4.x mock datablock with use_nodes=False
    db_v4 = SimpleNamespace(use_nodes=False, node_tree="tree_v4")
    assert _compat.ensure_node_tree(db_v4) == "tree_v4"
    assert db_v4.use_nodes is True

    # Blender 5.x mock datablock without use_nodes attribute
    db_v5 = SimpleNamespace(node_tree="tree_v5")
    assert _compat.ensure_node_tree(db_v5) == "tree_v5"

    nodes = [
        SimpleNamespace(type="TEX_IMAGE", name="图像纹理"),
        SimpleNamespace(type="BSDF_PRINCIPLED", name="原理化 BSDF"),
    ]
    nt = SimpleNamespace(nodes=nodes)
    assert _compat.find_node_by_type(nt, "BSDF_PRINCIPLED").name == "原理化 BSDF"
    assert _compat.find_node_by_type(nt, "MISSING") is None

    sockets = [
        SimpleNamespace(identifier="Factor_Float", name="Factor", enabled=True),
        SimpleNamespace(identifier="A_Color", name="A", enabled=True),
    ]
    assert _compat.get_socket(sockets, "Factor_Float", "Factor").identifier == "Factor_Float"
    assert _compat.get_socket(sockets, "Missing", "A").identifier == "A_Color"

    # Engine fallback mock (Blender 4.x only accepts BLENDER_EEVEE_NEXT)
    class _Render4x:
        def __init__(self) -> None:
            self._engine = "CYCLES"

        @property
        def engine(self) -> str:
            return self._engine

        @engine.setter
        def engine(self, value: str) -> None:
            if value not in {"BLENDER_EEVEE_NEXT", "CYCLES"}:
                raise TypeError("invalid enum")
            self._engine = value

    scene_mock = SimpleNamespace(
        render=_Render4x(),
        view_settings=SimpleNamespace(view_transform="AgX"),
    )
    assert _compat.set_render_engine(scene_mock, "eevee") == "BLENDER_EEVEE_NEXT"
    assert _compat.set_render_engine(scene_mock, "cycles") == "CYCLES"
    assert _compat.set_view_transform_safe(scene_mock) == "AgX"


def test_compute_look_at_rotation_euler_aims_camera_at_target() -> None:
    cases = [
        ((0.0, -5.0, 1.0), (0.0, 0.0, 1.0)),
        ((4.2, -5.3, 2.6), (0.5, 0.2, 1.1)),
        ((0.0, 0.0, 6.0), (0.0, 0.0, 0.0)),
    ]
    for loc, tgt in cases:
        rx, ry, rz = _compat.compute_look_at_rotation_euler(loc, tgt)
        fwd = _euler_xyz_forward_z_minus(rx, ry, rz)
        dx, dy, dz = tgt[0] - loc[0], tgt[1] - loc[1], tgt[2] - loc[2]
        length = math.sqrt(dx * dx + dy * dy + dz * dz)
        expected = (dx / length, dy / length, dz / length)
        dot = fwd[0] * expected[0] + fwd[1] * expected[1] + fwd[2] * expected[2]
        assert dot == pytest.approx(1.0, abs=1e-6)


def test_compute_turntable_camera_views_shares_ortho_scale_and_center() -> None:
    views = clay_turntable.compute_turntable_camera_views((-1.0, -0.5, 0.0), (1.0, 0.5, 2.0))
    assert set(views) == {"front", "side", "back", "three_quarter"}
    scales = {views[k]["ortho_scale"] for k in ("front", "side", "back")}
    assert len(scales) == 1
    assert views["front"]["target"] == pytest.approx((0.0, 0.0, 1.0))
    assert views["three_quarter"]["type"] == "PERSP"


def test_plan_assembly_and_module_imports(tmp_path: Path) -> None:
    # Ensure all blender_lib modules remain safely importable outside Blender
    assert hasattr(stylized_shader, "build_box_projected_handpainted_material")
    assert hasattr(lighting_env, "configure_cycles_and_compositor")

    manifest_data = {
        "schema_version": "1.0",
        "scene_id": "mini_test",
        "title": "Mini Test",
        "style": {
            "art_direction": "Hand-painted stylized",
            "palette": ["#2C3E50", "#F39C12"],
            "texture_strategy": "handpainted_ai_first",
        },
        "camera": {
            "resolution": [1024, 1024],
            "lens_mm": 38.0,
            "location_m": [3.0, -4.0, 2.0],
            "target_m": [0.0, 0.0, 1.0],
        },
        "lighting": {
            "world_mood": "twilight",
            "key_light": {
                "type": "SUN",
                "color_hex": "#FFAA66",
                "energy": 2.0,
                "rotation_deg": [45.0, 0.0, 30.0],
            },
            "atmosphere": {"volume_fog_density": 0.01},
        },
        "assets": [
            {
                "id": "tea_table",
                "name": "木茶桌",
                "tier": "hero",
                "collection": "02_Hero",
                "source": "bpy_script",
                "dimensions_m": {"width_x": 1.2, "depth_y": 0.8, "height_z": 0.75},
                "transform": {
                    "location_m": [0.5, 0.0, 0.0],
                    "rotation_deg": [0.0, 0.0, 90.0],
                    "scale": [1.0, 1.0, 1.0],
                },
            }
        ],
    }
    manifest_path = tmp_path / "scene_manifest.json"
    manifest_path.write_text(json.dumps(manifest_data), encoding="utf-8")

    blend_path = scene_assembler.resolve_asset_blend_path(tmp_path, "tea_table")
    blend_path.parent.mkdir(parents=True, exist_ok=True)
    blend_path.write_bytes(b"BLENDER")

    plan = scene_assembler.plan_assembly(manifest_path)
    assert len(plan) == 1
    assert plan[0]["blend_exists"] is True
    assert plan[0]["rotation_rad"][2] == pytest.approx(math.pi / 2.0)
