"""Gate 3 detail budget: mesh metrics, budget resolution, texel density and CLI (no Blender)."""

from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
from PIL import Image

from blender_lib.detail_metrics import (
    DEFAULT_TIER_BUDGETS,
    compute_mesh_detail_metrics,
    evaluate_detail_budget,
    material_family,
    resolve_detail_budget,
)
from tools.detail_budget import audit_texel_density, summarize_detail_report
from tools.manifest_tool import main as manifest_main
from tools.manifest_tool import validate_manifest

ROOT = Path(__file__).resolve().parents[1]

# --------------------------------------------------------------------------------------
# Synthetic meshes
# --------------------------------------------------------------------------------------

_BOX_FACES = [
    [0, 3, 2, 1],
    [4, 5, 6, 7],
    [0, 1, 5, 4],
    [1, 2, 6, 5],
    [2, 3, 7, 6],
    [3, 0, 4, 7],
]


def _box(center, size):
    cx, cy, cz = center
    sx, sy, sz = (s / 2 for s in size)
    verts = [
        (cx - sx, cy - sy, cz - sz),
        (cx + sx, cy - sy, cz - sz),
        (cx + sx, cy + sy, cz - sz),
        (cx - sx, cy + sy, cz - sz),
        (cx - sx, cy - sy, cz + sz),
        (cx + sx, cy - sy, cz + sz),
        (cx + sx, cy + sy, cz + sz),
        (cx - sx, cy + sy, cz + sz),
    ]
    return verts, [list(f) for f in _BOX_FACES]


def _merge(*meshes):
    verts, faces = [], []
    for v, f in meshes:
        off = len(verts)
        verts.extend(v)
        faces.extend([[i + off for i in face] for face in f])
    return verts, faces


def _rounded_box(size=(1.0, 1.0, 1.0), seg=24, exponent=0.25):
    """Superellipsoid: box silhouette, every edge rounded (no raw 90 deg corners)."""
    verts, faces = [], []
    for i in range(seg + 1):
        th = math.pi * i / seg
        for j in range(seg):
            ph = 2 * math.pi * j / seg
            n = (math.sin(th) * math.cos(ph), math.sin(th) * math.sin(ph), math.cos(th))
            verts.append(
                tuple(
                    math.copysign(abs(c) ** exponent, c) * s / 2
                    for c, s in zip(n, size, strict=True)
                )
            )
    for i in range(seg):
        for j in range(seg):
            a = i * seg + j
            b = i * seg + (j + 1) % seg
            faces.append([a, b, b + seg, a + seg])
    return verts, faces


def _cylinder(radius=0.3, height=1.0, seg=24, center=(0.0, 0.0, 0.0)):
    cx, cy, cz = center
    verts = []
    for z in (cz - height / 2, cz + height / 2):
        for j in range(seg):
            a = 2 * math.pi * j / seg
            verts.append((cx + radius * math.cos(a), cy + radius * math.sin(a), z))
    faces = [[j, (j + 1) % seg, seg + (j + 1) % seg, seg + j] for j in range(seg)]
    faces.append(list(reversed(range(seg))))
    faces.append(list(range(seg, 2 * seg)))
    return verts, faces


def _grid_wall(width=2.0, height=2.0, nx=1, nz=1):
    """Flat wall in XZ subdivided nx*nz (faces/m^2 = nx*nz / (w*h))."""
    verts = [(width * i / nx, 0.0, height * k / nz) for k in range(nz + 1) for i in range(nx + 1)]
    faces = [
        [k * (nx + 1) + i, k * (nx + 1) + i + 1, (k + 1) * (nx + 1) + i + 1, (k + 1) * (nx + 1) + i]
        for k in range(nz)
        for i in range(nx)
    ]
    return verts, faces


# --------------------------------------------------------------------------------------
# Metrics
# --------------------------------------------------------------------------------------


def test_box_stack_is_detected_as_box_assembly_with_raw_edges() -> None:
    desk = _merge(
        _box((0, 0, 0.74), (1.2, 0.6, 0.04)),
        *[_box((x, y, 0.36), (0.05, 0.05, 0.72)) for x in (-0.55, 0.55) for y in (-0.25, 0.25)],
    )
    m = compute_mesh_detail_metrics(*desk)
    assert m["subparts"] == 5
    assert m["box_parts"] == 5
    assert m["box_area_ratio"] == 1.0
    assert m["sharp_edge_ratio"] == 1.0

    codes = {
        i.split("[")[0]
        for i in evaluate_detail_budget(
            m, resolve_detail_budget({"id": "desk", "tier": "mid"}), label="desk"
        )
    }
    assert {
        "DETAIL_LOW_POLY",
        "DETAIL_FEW_SUBPARTS",
        "DETAIL_BOX_ASSEMBLY",
        "DETAIL_HARD_EDGES",
    } <= codes


def test_rotated_box_is_still_a_box() -> None:
    v, f = _box((0, 0, 0), (1.0, 0.4, 0.2))
    a = math.radians(33)
    rot = np.array([[math.cos(a), -math.sin(a), 0], [math.sin(a), math.cos(a), 0], [0, 0, 1]])
    m = compute_mesh_detail_metrics((np.asarray(v) @ rot.T).tolist(), f)
    assert m["box_parts"] == 1
    assert m["box_area_ratio"] == 1.0


def test_cylinder_and_rounded_box_are_not_boxes() -> None:
    cyl = compute_mesh_detail_metrics(*_cylinder())
    assert cyl["box_parts"] == 0
    rounded = compute_mesh_detail_metrics(*_rounded_box())
    assert rounded["box_parts"] == 0
    assert rounded["sharp_edge_ratio"] < 0.1


def test_bevelled_cuboid_is_not_raw_box_but_counts_as_cuboid() -> None:
    bevelled = _rounded_box(seg=24, exponent=0.05)
    m = compute_mesh_detail_metrics(*bevelled)
    assert m["box_parts"] == 0
    assert m["cuboid_parts"] == 1
    assert m["cuboid_part_ratio"] == 1.0

    # "Bevel every box" alone must not pass a hero budget: the cuboid-part share catches it.
    legs = [_rounded_box(size=(0.05, 0.05, 0.7), seg=24, exponent=0.05) for _ in range(12)]
    shifted = [([(x + i, y, z) for x, y, z in v], f) for i, (v, f) in enumerate(legs)]
    m = compute_mesh_detail_metrics(*_merge(*shifted))
    issues = evaluate_detail_budget(m, resolve_detail_budget({"id": "d", "tier": "hero"}))
    codes = {i.split("[")[0] for i in issues}
    assert "DETAIL_BOX_ASSEMBLY" not in codes
    assert "DETAIL_HARD_EDGES" not in codes
    assert "DETAIL_CUBOID_PARTS" in codes


def test_architecture_skips_cuboid_part_share() -> None:
    b = resolve_detail_budget({"id": "w", "tier": "hero", "collection": "01_Architecture"})
    assert b["max_cuboid_part_ratio"] is None


def test_tiny_parts_are_ignored_for_subpart_count() -> None:
    mesh = _merge(_box((0, 0, 0), (1, 1, 1)), _box((3, 0, 0), (0.001, 0.001, 0.001)))
    assert compute_mesh_detail_metrics(*mesh)["subparts"] == 1


def test_empty_mesh_is_safe() -> None:
    m = compute_mesh_detail_metrics([], [])
    assert m["polys"] == 0 and m["subparts"] == 0 and m["box_area_ratio"] == 0.0


def test_material_family_keywords() -> None:
    assert material_family("SLOT_RED_BRICK") == "masonry"
    assert material_family("classroom_wood_floor") == "wood"
    assert material_family("wall_plaster_aged") == "plaster"
    assert material_family("SLOT_UNKNOWN_THING") is None


def test_flat_masonry_needs_courses_or_displacement() -> None:
    flat = _grid_wall(nx=1, nz=1)
    m = compute_mesh_detail_metrics(*flat, face_materials=["SLOT_RED_BRICK"])
    budget = resolve_detail_budget({"id": "wall", "tier": "small"})
    issues = evaluate_detail_budget(m, budget, label="wall")
    assert any(i.startswith("DETAIL_FLAT_MASONRY[wall]") for i in issues)
    # A displacement modifier/material satisfies the masonry relief rule.
    issues = evaluate_detail_budget(m, budget, has_displacement=True, label="wall")
    assert not any(i.startswith("DETAIL_FLAT_MASONRY") for i in issues)
    # Modelled courses (8 x 12 faces over 4 m^2 = 24 faces/m^2) also satisfy it.
    courses = _grid_wall(nx=8, nz=12)
    m2 = compute_mesh_detail_metrics(*courses, face_materials=["SLOT_RED_BRICK"] * 96)
    assert not any(i.startswith("DETAIL_FLAT_MASONRY") for i in evaluate_detail_budget(m2, budget))


# --------------------------------------------------------------------------------------
# Budget resolution
# --------------------------------------------------------------------------------------


def test_budget_precedence_defaults_scene_asset() -> None:
    manifest = {
        "detail_budget": {
            "tiers": {"hero": {"min_polys": 9000}},
            "materials": {"masonry": {"min_faces_per_m2": 12.0}},
        }
    }
    asset = {
        "id": "a",
        "tier": "hero",
        "detail_budget": {"min_subparts": 2, "materials": {"wood": {"max_sharp_edge_ratio": 0.5}}},
    }
    b = resolve_detail_budget(asset, manifest)
    assert b["tier"] == "hero"
    assert b["min_polys"] == 9000
    assert b["min_subparts"] == 2
    assert b["max_box_area_ratio"] == DEFAULT_TIER_BUDGETS["hero"]["max_box_area_ratio"]
    assert b["material_rules"]["masonry"]["min_faces_per_m2"] == 12.0
    assert b["material_rules"]["masonry"]["displacement_satisfies"] is True
    assert b["material_rules"]["wood"]["max_sharp_edge_ratio"] == 0.5
    # Defaults are not mutated by overrides.
    assert (
        resolve_detail_budget({"id": "x", "tier": "hero"})["min_polys"]
        == (DEFAULT_TIER_BUDGETS["hero"]["min_polys"])
    )


def test_null_limit_disables_a_check() -> None:
    m = compute_mesh_detail_metrics(*_box((0, 0, 0), (1, 1, 1)))
    b = resolve_detail_budget(
        {
            "id": "a",
            "tier": "small",
            "detail_budget": {
                "min_polys": None,
                "min_subparts": None,
                "max_box_area_ratio": None,
                "max_cuboid_part_ratio": None,
                "max_sharp_edge_ratio": None,
            },
        }
    )
    assert evaluate_detail_budget(m, b) == []


def test_schema_accepts_detail_budget_blocks(tmp_path: Path) -> None:
    src = ROOT / "scenes" / "demo_cozy_corner_v4" / "scene_manifest.json"
    data = json.loads(src.read_text(encoding="utf-8"))
    data["detail_budget"] = {
        "tiers": {"hero": {"min_polys": 6000, "max_box_area_ratio": None}},
        "materials": {"masonry": {"min_faces_per_m2": 8, "displacement_satisfies": False}},
    }
    data["assets"][0]["detail_budget"] = {"min_subparts": 4, "materials": {"wood": {}}}
    out = tmp_path / "scene_manifest.json"
    out.write_text(json.dumps(data), encoding="utf-8")
    assert validate_manifest(out) == []

    data["detail_budget"]["tiers"]["hero"]["min_polys_typo"] = 1
    out.write_text(json.dumps(data), encoding="utf-8")
    assert any("min_polys_typo" in e for e in validate_manifest(out))


# --------------------------------------------------------------------------------------
# Texel density + report summary + CLI
# --------------------------------------------------------------------------------------


def _texel_scene(tmp_path: Path, px: int, tile_m: float, tier: str) -> dict:
    (tmp_path / "refs" / "textures").mkdir(parents=True)
    Image.new("RGB", (px, px), (128, 100, 90)).save(
        tmp_path / "refs" / "textures" / "brick_albedo.png"
    )
    return {
        "textures": [{"id": "brick", "mapping": "uv_pbr", "tile_size_m": tile_m}],
        "assets": [{"id": "facade", "tier": tier, "materials": ["brick"]}],
    }


def test_texel_density_flags_low_res_hero_texture(tmp_path: Path) -> None:
    manifest = _texel_scene(tmp_path, px=1254, tile_m=2.0, tier="hero")
    res = audit_texel_density(manifest, tmp_path)
    assert res["checked"] == 1
    assert res["rows"][0]["px_per_m"] == 627.0
    assert len(res["findings"]) == 1
    assert "TEXEL_DENSITY_LOW[brick]" in res["findings"][0]
    assert ">= 2048 px" in res["findings"][0]


def test_texel_density_passes_for_far_tier_and_skips_missing(tmp_path: Path) -> None:
    manifest = _texel_scene(tmp_path, px=1254, tile_m=2.0, tier="mid")
    manifest["textures"].append({"id": "ghost", "mapping": "uv_pbr"})
    manifest["assets"][0]["materials"].append("ghost")
    res = audit_texel_density(manifest, tmp_path)
    assert res["findings"] == []
    assert res["missing"] == ["ghost"]


def test_summarize_detail_report_counts_codes() -> None:
    report = {
        "assets": {
            "a": {
                "status": "ok",
                "tier": "hero",
                "issues": ["DETAIL_LOW_POLY[a]: x", "DETAIL_BOX_ASSEMBLY[a]: y"],
            },
            "b": {"status": "ok", "tier": "hero", "issues": []},
            "c": {"status": "build_error"},
        }
    }
    s = summarize_detail_report(report)
    assert s["per_tier"]["hero"] == {"audited": 2, "failed": 1, "passed": 1}
    assert s["per_tier"]["?"] == {"build_error": 1}
    assert s["codes"] == {"DETAIL_LOW_POLY": 1, "DETAIL_BOX_ASSEMBLY": 1}
    assert s["worst"] == [{"asset": "a", "findings": 2}]


def test_detail_budget_cli_strict(tmp_path: Path, capsys) -> None:
    src = ROOT / "scenes" / "demo_cozy_corner_v4" / "scene_manifest.json"
    scene = tmp_path / "scene"
    scene.mkdir()
    data = json.loads(src.read_text(encoding="utf-8"))
    data["textures"] = []
    (scene / "scene_manifest.json").write_text(json.dumps(data), encoding="utf-8")
    report = tmp_path / "detail.json"
    report.write_text(
        json.dumps(
            {
                "assets": {"a": {"status": "ok", "tier": "mid", "issues": []}},
                "summary": {"build_errors": []},
            }
        ),
        encoding="utf-8",
    )
    args = ["detail-budget", str(scene / "scene_manifest.json"), "--report", str(report)]
    assert manifest_main([*args, "--strict"]) == 0
    assert "mid" in capsys.readouterr().out

    report.write_text(
        json.dumps(
            {"assets": {"a": {"status": "ok", "tier": "mid", "issues": ["DETAIL_LOW_POLY[a]: x"]}}}
        ),
        encoding="utf-8",
    )
    assert manifest_main(args) == 0
    assert manifest_main([*args, "--strict"]) == 1
    assert (
        manifest_main(
            [
                "detail-budget",
                str(scene / "scene_manifest.json"),
                "--report",
                str(tmp_path / "nope.json"),
            ]
        )
        == 1
    )


def test_coverage_help_renders() -> None:
    """Python 3.13+ argparse rejects bare `%` in help strings."""
    from tools.manifest_tool import _build_parser

    _build_parser().format_help()
    for action in _build_parser()._subparsers._group_actions[0].choices.values():
        action.format_help()


def test_collection_adjustments() -> None:
    arch = resolve_detail_budget({"id": "w", "tier": "hero", "collection": "01_Architecture"})
    assert arch["max_box_area_ratio"] == 0.85
    assert arch["min_polys"] == DEFAULT_TIER_BUDGETS["hero"]["min_polys"]

    leaf = resolve_detail_budget({"id": "l", "tier": "hero", "collection": "04_Foliage"})
    assert leaf["min_polys"] == 300 and leaf["min_subparts"] is None

    far = resolve_detail_budget(
        {"id": "h", "tier": "mid", "collection": "07_Horizon"},
        {"detail_budget": {"materials": {"masonry": {"min_faces_per_m2": 20}}}},
    )
    assert far["max_box_area_ratio"] is None and far["max_sharp_edge_ratio"] is None
    assert far["material_rules"] == {}
    flat_roofs = compute_mesh_detail_metrics(*_grid_wall(), face_materials=["SLOT_ROOF_TILE"])
    assert not any("FLAT" in i for i in evaluate_detail_budget(flat_roofs, far))

    # An explicit per-asset override still wins over the collection adjustment.
    pinned = resolve_detail_budget(
        {
            "id": "w2",
            "tier": "hero",
            "collection": "01_Architecture",
            "detail_budget": {"max_box_area_ratio": 0.5},
        }
    )
    assert pinned["max_box_area_ratio"] == 0.5


def test_texture_tile_m_reads_manifest_tile_with_fallback() -> None:
    from blender_lib.detail_metrics import texture_tile_m

    manifest = {
        "textures": [
            {"id": "a", "tile_size_m": 1.2},
            {"id": "b", "real_world_tile_m": 0.5, "tile_size_m": 3.0},
            {"id": "c"},
        ]
    }
    assert texture_tile_m(manifest, "a") == 1.2
    assert texture_tile_m(manifest, "b") == 0.5
    assert texture_tile_m(manifest, "c") == 1.0
    assert texture_tile_m(manifest, "c", default=None) is None
    assert texture_tile_m(manifest, "missing", default=None) is None


def test_vintage_hero_tiling_textures_meet_texel_budget_at_1k() -> None:
    """Generator tops out near 1k (1254 px): hero tiling textures must tile <= 1.22 m."""
    from blender_lib.detail_metrics import texture_tile_m

    root = Path(__file__).resolve().parents[1]
    manifest = json.loads(
        (root / "scenes/vintage_old_school/scene_manifest.json").read_text(encoding="utf-8")
    )
    for tid in (
        "wall_plaster_aged",
        "dado_green_paint",
        "classroom_wood_floor",
        "corridor_terrazzo",
        "facade_red_brick",
        "exterior_stucco_wash",
        "roof_clay_tiles",
        "concrete_courtyard",
    ):
        assert 1254 / texture_tile_m(manifest, tid) >= 1024, tid
