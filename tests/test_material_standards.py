"""P2 material-family standards: ranges, measurements, exceptions, Gate 3 geometry groups."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import jsonschema
import numpy as np
import pytest
from PIL import Image

from blender_lib import stylized_shader
from blender_lib.detail_metrics import (
    compute_mesh_detail_metrics,
    material_family,
    resolve_detail_budget,
)
from blender_lib.lookdev_plan import (
    LOOKDEV_SCHEMA_PATH,
    plan_from_manifest_path,
    resolve_lookdev_plan,
    slot_families,
)
from blender_lib.material_families import FAMILY_DEFAULTS, family_defaults, family_from_slot_name
from blender_lib.material_standards import (
    STANDARDS,
    check_material,
    check_materials,
    geometry_group,
    image_stats,
)

REPO = Path(__file__).resolve().parent.parent
VINTAGE = REPO / "scenes" / "vintage_old_school" / "scene_manifest.json"
V4 = REPO / "scenes" / "demo_cozy_corner_v4" / "scene_manifest.json"


def _rec(family: str, **over):
    rec = {
        "name": over.pop("name", f"SLOT_{family.upper()}"),
        "family": family,
        "files": dict.fromkeys(("albedo", "normal", "bump", "roughness", "alpha")),
        "missing_maps": [],
        "flat_fallback": False,
        **family_defaults(family),
    }
    rec["kind"] = "solid" if rec["kind"] == "textured" else rec["kind"]
    rec.update(over)
    return rec


def _png(path: Path, rgb, size=(16, 16), mode="RGB") -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    arr = np.zeros((size[1], size[0], len(mode)), dtype=np.uint8)
    arr[...] = rgb
    Image.fromarray(arr.squeeze() if mode == "L" else arr, mode).save(path)
    return path.name


def _codes(issues):
    return sorted(i["code"] for i in issues if i["level"] == "error")


# --------------------------------------------------------------------------- table sanity


def test_every_default_passes_its_own_standard(tmp_path: Path) -> None:
    for family in FAMILY_DEFAULTS:
        if family not in STANDARDS:
            continue
        assert check_material(_rec(family), tmp_path) == [], family


def test_standard_table_is_well_formed() -> None:
    groups = {
        None,
        "masonry",
        "roof",
        "wood",
        "metal",
        "fabric",
        "glass",
        "plaster",
        "bark",
        "foliage",
    }
    for family, std in STANDARDS.items():
        assert family in FAMILY_DEFAULTS, family
        assert std["group"] in groups
        lo, hi = std["roughness"]
        assert 0.0 <= lo < hi <= 1.0
        if std["albedo_srgb"]:
            a, b = std["albedo_srgb"]
            assert 0 < a < b < 255


def test_legacy_physical_presets_sit_inside_the_standard() -> None:
    for family, cfg in stylized_shader.PHYSICAL_MATERIAL_PRESETS.items():
        std = STANDARDS[family]
        lo, hi = cfg["roughness_range"]
        assert std["roughness"][0] <= lo < hi <= std["roughness"][1], family
        if std["metallic"] == "metal":
            assert cfg["metallic"] >= 0.9, family
        else:
            assert cfg["metallic"] <= 0.1, family


def test_schema_family_enum_covers_every_family() -> None:
    schema = json.loads(LOOKDEV_SCHEMA_PATH.read_text(encoding="utf-8"))
    enum = set(schema["$defs"]["material"]["properties"]["family"]["enum"])
    assert set(FAMILY_DEFAULTS) <= enum


@pytest.mark.parametrize(
    ("slot", "family"),
    [
        ("SLOT_WROUGHT_IRON", "painted_metal"),
        ("SLOT_METAL_IRON", "painted_metal"),
        ("SLOT_RUSTY_GATE", "rusted_metal"),
        ("SLOT_STEEL_RAIL", "brushed_metal"),
        ("SLOT_BRASS_HANDLE", "brushed_metal"),
    ],
)
def test_metal_slot_keywords(slot: str, family: str) -> None:
    assert family_from_slot_name(slot) == family


# --------------------------------------------------------------------------- scalar checks


def test_half_metal_and_dark_bare_metal_are_errors(tmp_path: Path) -> None:
    rec = _rec("brushed_metal", metallic=0.55, base_color="#3A3A3C")
    assert _codes(check_material(rec, tmp_path)) == ["std_albedo_dark", "std_metallic"]
    painted = _rec("painted_metal", metallic=0.55)
    assert _codes(check_material(painted, tmp_path)) == ["std_metallic"]


def test_roughness_scalar_bounds(tmp_path: Path) -> None:
    assert _codes(check_material(_rec("brick_masonry", roughness=0.2), tmp_path)) == [
        "std_roughness_low"
    ]
    assert _codes(check_material(_rec("glass", roughness=0.4), tmp_path)) == ["std_roughness_high"]


def test_linear_base_colour_is_converted_to_srgb(tmp_path: Path) -> None:
    # Linear 0.18 grey is sRGB ~118: fine for plaster's lower bound (110), dark at 0.1 (~89).
    assert check_material(_rec("aged_plaster", base_color=[0.18, 0.18, 0.18]), tmp_path) == []
    dark = _rec("aged_plaster", base_color=[0.1, 0.1, 0.1])
    assert _codes(check_material(dark, tmp_path)) == ["std_albedo_dark"]


def test_unjudged_families_and_kinds(tmp_path: Path) -> None:
    assert check_material(_rec("custom", base_color="#000000"), tmp_path) == []
    assert check_material(_rec("emissive", base_color="#000000"), tmp_path) == []
    hook = _rec("brick_masonry", kind="hook", roughness=0.0)
    assert check_material(hook, tmp_path) == []


# --------------------------------------------------------------------------- map checks


def test_albedo_map_median_and_saturation(tmp_path: Path) -> None:
    tex = tmp_path / "refs" / "textures"
    name = _png(tex / "dark_albedo.png", (20, 15, 12))
    rec = _rec("brick_masonry", kind="textured", files={"albedo": f"refs/textures/{name}"})
    rec["files"]["normal"] = "refs/textures/n.png"
    assert _codes(check_material(rec, tmp_path)) == ["std_albedo_dark"]
    loud = _png(tex / "loud_albedo.png", (200, 20, 20))
    rec["files"]["albedo"] = f"refs/textures/{loud}"
    # Luma ~58 is inside brick's range, but saturation 0.9 is paint, not fired clay.
    assert _codes(check_material(rec, tmp_path)) == ["std_saturation"]


def test_tint_darkens_the_measured_albedo(tmp_path: Path) -> None:
    name = _png(tmp_path / "leaf.png", (120, 150, 90))
    rec = _rec("foliage", files={"albedo": name})
    assert check_material(rec, tmp_path) == []
    rec["tint"] = [0.02, 0.02, 0.02]
    assert _codes(check_material(rec, tmp_path)) == ["std_albedo_dark"]


def test_foliage_is_measured_inside_its_alpha(tmp_path: Path) -> None:
    arr = np.zeros((16, 16, 3), dtype=np.uint8)
    arr[:, :8] = (90, 140, 60)  # leaf
    arr[:, 8:] = (255, 255, 255)  # white card background, cut away
    Image.fromarray(arr, "RGB").save(tmp_path / "card.png")
    alpha = np.zeros((16, 16), dtype=np.uint8)
    alpha[:, :8] = 255
    Image.fromarray(alpha, "L").save(tmp_path / "card_alpha.png")
    stats = image_stats(tmp_path / "card.png", tmp_path / "card_alpha.png")
    assert stats is not None and stats["luma"] < 140
    rec = _rec("foliage", files={"albedo": "card.png", "alpha": "card_alpha.png"})
    assert check_material(rec, tmp_path) == []


def test_roughness_map_overrides_the_scalar(tmp_path: Path) -> None:
    _png(tmp_path / "r.png", 40, mode="L")  # ~0.16: polished, not brick
    rec = _rec("brick_masonry", roughness=0.85, files={"roughness": "r.png"})
    assert _codes(check_material(rec, tmp_path)) == ["std_roughness_low"]


def test_textured_masonry_needs_relief(tmp_path: Path) -> None:
    name = _png(tmp_path / "b.png", (140, 80, 60))
    rec = _rec("brick_masonry", kind="textured", files={"albedo": name})
    assert _codes(check_material(rec, tmp_path)) == ["std_relief_missing"]
    rec["files"]["bump"] = "b_bump.png"
    assert check_material(rec, tmp_path) == []


def test_missing_or_unreadable_maps_are_not_judged(tmp_path: Path) -> None:
    (tmp_path / "junk.png").write_bytes(b"not a png")
    rec = _rec("brick_masonry", kind="textured", files={"albedo": "junk.png", "bump": "x"})
    assert check_material(rec, tmp_path) == []
    # Flat fallback (albedo missing on this machine): family colour is not what the config means.
    flat = _rec("brick_masonry", base_color="#000000", flat_fallback=True, roughness=0.1)
    assert check_material(flat, tmp_path) == []
    rough_missing = _rec("glass", roughness=0.9, missing_maps=["roughness"])
    assert check_material(rough_missing, tmp_path) == []


# --------------------------------------------------------------------------- exceptions


def test_exceptions_downgrade_and_stale_ones_are_reported(tmp_path: Path) -> None:
    mats = {
        "SLOT_IRON": _rec("painted_metal", name="SLOT_IRON", metallic=0.55),
        "SLOT_OK": _rec("aged_plaster", name="SLOT_OK"),
    }
    issues, summary = check_materials(mats, tmp_path)
    assert _codes(issues) == ["std_metallic"] and summary["violations"] == 1

    cfg = {"exceptions": {"SLOT_IRON": {"codes": ["std_metallic"], "reason": "render parity"}}}
    issues, summary = check_materials(mats, tmp_path, cfg)
    assert _codes(issues) == [] and summary["excepted"] == 1
    assert issues[0]["level"] == "info" and issues[0]["excepted"] == "render parity"

    stale = {
        "SLOT_OK": {"codes": ["std_roughness_low"], "reason": "old"},
        "SLOT_GONE": {"codes": ["std_metallic"], "reason": "old"},
        "SLOT_IRON": {"codes": ["std_metallic"], "reason": " "},
    }
    issues, _ = check_materials(mats, tmp_path, {"exceptions": stale})
    levels = sorted((i["level"], i["code"]) for i in issues)
    assert ("error", "std_exception_no_reason") in levels
    assert ("error", "std_metallic") in levels  # no reason → not excused
    assert sum(1 for lv, c in levels if c == "std_exception_unused") == 2

    off, summary = check_materials(mats, tmp_path, {"enabled": False})
    assert off == [] and summary == {"enabled": False}


def test_plan_reports_standards_and_schema_accepts_them(tmp_path: Path) -> None:
    (tmp_path / "refs" / "textures").mkdir(parents=True)
    manifest = {
        "assets": [{"id": "rail", "material_slots": ["SLOT_STEEL_RAIL"]}],
        "cameras": [],
    }
    config = {"materials": {"SLOT_STEEL_RAIL": {"metallic": 0.5}}}
    plan = resolve_lookdev_plan(manifest, tmp_path, config)
    assert plan["summary"]["errors"] == 1
    assert [i["code"] for i in plan["issues"] if i["level"] == "error"] == ["std_metallic"]

    config["standards"] = {
        "exceptions": {"SLOT_STEEL_RAIL": {"codes": ["std_metallic"], "reason": "test parity"}}
    }
    jsonschema.validate(config, json.loads(LOOKDEV_SCHEMA_PATH.read_text(encoding="utf-8")))
    plan = resolve_lookdev_plan(manifest, tmp_path, config)
    assert plan["summary"]["errors"] == 0 and plan["standards"]["excepted"] == 1


def test_real_scenes_meet_the_standards() -> None:
    for path in (VINTAGE, V4):
        plan = plan_from_manifest_path(path)
        std_errors = [
            i for i in plan["issues"] if i["code"].startswith("std_") and i["level"] != "info"
        ]
        assert std_errors == [], (path.parent.name, std_errors)
    vintage = plan_from_manifest_path(VINTAGE)
    excepted = [i for i in vintage["issues"] if i.get("excepted")]
    # P6c-1 turned painted cast iron into a dielectric, so nothing needs an exception any more.
    assert excepted == []


# --------------------------------------------------------------------------- Gate 3 groups


def test_declared_family_picks_the_geometry_group() -> None:
    fmap = {"SLOT_DADO_GREEN": "painted_wood", "SLOT_MOSSY_COBBLE": "wet_asphalt"}
    assert material_family("SLOT_DADO_GREEN") is None
    assert material_family("SLOT_DADO_GREEN", fmap) == "wood"
    # A family without geometry rules keeps the group the name implies.
    assert geometry_group("SLOT_MOSSY_COBBLE", fmap) == "masonry"
    assert geometry_group("SLOT_UNKNOWN", fmap) is None


def test_family_map_reaches_mesh_metrics_and_budget(tmp_path: Path) -> None:
    verts = [(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)]
    faces = [(0, 1, 2, 3)]
    plain = compute_mesh_detail_metrics(verts, faces, face_materials=["SLOT_DADO_GREEN"])
    mapped = compute_mesh_detail_metrics(
        verts,
        faces,
        face_materials=["SLOT_DADO_GREEN"],
        family_map={"SLOT_DADO_GREEN": "bare_wood"},
    )
    assert "other" in plain["families"] and "wood" in mapped["families"]
    budget = resolve_detail_budget({"id": "a", "tier": "mid"}, {}, family_map={"S": "glass"})
    assert budget["family_map"] == {"S": "glass"}


def test_slot_families_follow_the_lookdev_plan() -> None:
    manifest = json.loads(VINTAGE.read_text(encoding="utf-8"))
    fmap = slot_families(manifest, VINTAGE.parent)
    assert fmap["SLOT_DADO_GREEN"] == "painted_wood"
    assert fmap["SLOT_METAL_IRON"] == "painted_metal"
    budget = resolve_detail_budget(manifest["assets"][0], manifest, scene_dir=VINTAGE.parent)
    assert budget["family_map"] == fmap


def test_image_stats_returns_none_without_pil(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from blender_lib.material_standards import _image_stats

    _image_stats.cache_clear()
    png = tmp_path / "img.png"
    _png(png, (120, 120, 120))
    monkeypatch.setitem(sys.modules, "PIL", None)
    assert image_stats(png) is None
    _image_stats.cache_clear()
