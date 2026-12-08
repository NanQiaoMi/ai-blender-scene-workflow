"""Generic lookdev: plan resolution, object-level rules and the CLI (pure Python, no bpy)."""

from __future__ import annotations

import ast
import json
from pathlib import Path

import jsonschema
import pytest

from blender_lib.lookdev_plan import (
    LOOKDEV_SCHEMA_PATH,
    assign_rule_indices,
    bevel_width_for,
    mote_points,
    normalize_slot,
    plan_from_manifest_path,
    resolve_lookdev_plan,
    scatter_points,
)
from blender_lib.material_families import (
    FAMILY_DEFAULTS,
    color_to_hex,
    color_to_rgba,
    family_defaults,
    family_from_slot_name,
)
from tools import lookdev as lookdev_cli

REPO = Path(__file__).resolve().parent.parent
V4 = REPO / "scenes" / "demo_cozy_corner_v4" / "scene_manifest.json"
VINTAGE = REPO / "scenes" / "vintage_old_school" / "scene_manifest.json"


def _manifest(**extra):
    base = {
        "textures": [
            {
                "id": "brick_a",
                "slot_name": "SLOT_BRICK",
                "material_preset": "brick_masonry",
                "tile_size_m": 2.0,
            }
        ],
        "assets": [
            {
                "id": "wall_a",
                "collection": "01_Architecture",
                "dimensions_m": {"width_x": 4.0, "depth_y": 0.3, "height_z": 3.0},
                "transform": {"location_m": [0, 0, 0]},
                "material_slots": ["SLOT_BRICK", "SLOT_TRIM_PAINT"],
                "materials": ["brick_a", "brick_a"],
            },
            {
                "id": "sign_board",
                "collection": "03_Props",
                "dimensions_m": {"width_x": 1.0, "depth_y": 0.05, "height_z": 0.5},
                "transform": {"location_m": [0, -1, 1]},
                "material_slots": ["SLOT_SIGNBOARD"],
            },
        ],
        "cameras": [
            {
                "id": "Cam_01",
                "location_m": [0, -8, 1.6],
                "target_m": [0, 0, 1.5],
                "lens_mm": 35.0,
                "resolution": [1280, 720],
            }
        ],
    }
    base.update(extra)
    return base


def _plan(tmp_path: Path, config=None, **manifest_extra):
    (tmp_path / "refs" / "textures").mkdir(parents=True, exist_ok=True)
    return resolve_lookdev_plan(_manifest(**manifest_extra), tmp_path, config or {})


# --- families --------------------------------------------------------------------------------


def test_every_family_default_is_complete_and_known_to_the_schema() -> None:
    schema = json.loads(LOOKDEV_SCHEMA_PATH.read_text(encoding="utf-8"))
    enum = set(schema["$defs"]["material"]["properties"]["family"]["enum"])
    assert set(FAMILY_DEFAULTS) == enum
    for fam in FAMILY_DEFAULTS:
        params = family_defaults(fam)
        assert params["kind"] in schema["$defs"]["material"]["properties"]["kind"]["enum"]
        assert 0.0 <= params["roughness"] <= 1.0


def test_slot_keywords_never_guess_decals() -> None:
    assert family_from_slot_name("SLOT_SIGNBOARD") is None
    assert family_from_slot_name("SLOT_GLASS_WINDOW") == "glass"
    assert family_from_slot_name("SLOT_MOSSY_COBBLE") == "concrete_aged"
    assert family_from_slot_name("SLOT_IVY_LEAF") == "foliage"


def test_colour_helpers_round_trip() -> None:
    rgba = color_to_rgba("#808080")
    assert rgba[3] == 1.0 and abs(rgba[0] - 0.2159) < 1e-3
    assert color_to_hex(list(rgba), "#000000") == "#808080"
    assert color_to_rgba([0.1, 0.2, 0.3]) == (0.1, 0.2, 0.3, 1.0)
    assert color_to_hex(None, "#ABCDEF") == "#ABCDEF"


# --- plan --------------------------------------------------------------------------------------


def test_defaults_derive_slots_from_manifest(tmp_path: Path) -> None:
    plan = _plan(tmp_path)
    brick = plan["materials"]["SLOT_BRICK"]
    assert brick["family"] == "brick_masonry" and brick["family_source"] == "material_preset"
    assert brick["uv_scale"] == pytest.approx(0.5)
    # No albedo on disk: falls back to a flat colour, with a warning.
    assert brick["kind"] == "solid"
    assert any(i["code"] == "texture_missing" for i in plan["issues"])
    trim = plan["materials"]["SLOT_TRIM_PAINT"]
    assert trim["texture"] == "brick_a" and trim["texture_source"] == "asset_materials"
    # Default: one day shot per camera.
    assert [s["output"] for s in plan["shots"]] == ["final_Cam_01.png"]
    assert plan["summary"]["errors"] == 0


def test_albedo_files_are_found_by_stem_and_seamless_wins(tmp_path: Path) -> None:
    tex = tmp_path / "refs" / "textures"
    tex.mkdir(parents=True)
    for name in ("brick_a_albedo.png", "brick_a_albedo_seamless.png", "brick_a_normal.png"):
        (tex / name).write_bytes(b"")
    plan = _plan(tmp_path)
    brick = plan["materials"]["SLOT_BRICK"]
    assert brick["kind"] == "textured"
    assert brick["files"]["albedo"] == "refs/textures/brick_a_albedo_seamless.png"
    assert brick["files"]["normal"] == "refs/textures/brick_a_normal.png"
    assert brick["files"]["roughness"] is None


def test_config_overrides_and_decals_expand(tmp_path: Path) -> None:
    (tmp_path / "refs" / "textures").mkdir(parents=True)
    (tmp_path / "refs" / "textures" / "sign.png").write_bytes(b"")
    config = {
        "materials": {"SLOT_BRICK": {"roughness": 0.5, "family": "clay_tile"}},
        "decals": [{"match": "sign_board", "image": "sign.png", "flip_x": True}],
    }
    plan = _plan(tmp_path, config)
    brick = plan["materials"]["SLOT_BRICK"]
    assert brick["family"] == "clay_tile" and brick["roughness"] == 0.5
    decal = plan["materials"]["Decal_sign_board"]
    assert decal["kind"] == "decal" and decal["flip_x"] is True
    assert plan["assign"] == [
        {"match": "sign_board", "material": "Decal_sign_board", "source": "decal", "index": 0}
    ]
    assert plan["summary"]["errors"] == 0


@pytest.mark.parametrize(
    ("config", "code"),
    [
        ({"assign": [{"match": "wall_a", "material": "Nope"}]}, "unknown_material"),
        ({"render": {"shots": [{"camera": "Cam_99"}]}}, "unknown_camera"),
        ({"materials": {"Globe": {"kind": "image_sphere"}}}, "image_missing"),
        ({"materials": {"X": {"kind": "hook", "builder": "x"}}}, "hooks_missing"),
        ({"hooks": "nope.py"}, "hooks_missing"),
        (
            {"render": {"shots": [{"camera": "Cam_01"}, {"camera": "Cam_01"}]}},
            "duplicate_output",
        ),
        (
            {"atmosphere": {"volumes": [{"name": "V", "min_m": [0, 0, 1], "max_m": [1, 1, 0]}]}},
            "bad_box",
        ),
    ],
)
def test_config_errors_are_reported(tmp_path: Path, config, code) -> None:
    plan = _plan(tmp_path, config)
    assert any(i["level"] == "error" and i["code"] == code for i in plan["issues"]), plan["issues"]
    assert plan["summary"]["errors"] >= 1


def test_assign_rule_matching_nothing_warns(tmp_path: Path) -> None:
    config = {
        "materials": {"Accent": {"base_color": "#FF0000"}},
        "assign": [{"match": "zzz", "material": "Accent"}],
    }
    plan = _plan(tmp_path, config)
    assert any(i["code"] == "match_nothing" for i in plan["issues"])


def test_shots_sort_by_mood_and_name_dusk_outputs(tmp_path: Path) -> None:
    config = {
        "render": {
            "shots": [{"camera": "Cam_01", "mood": "dusk"}, {"camera": "Cam_01", "samples": 8}]
        }
    }
    plan = _plan(tmp_path, config)
    assert [(s["mood"], s["output"]) for s in plan["shots"]] == [
        ("day", "final_Cam_01.png"),
        ("dusk", "final_Cam_01_dusk.png"),
    ]
    assert plan["moods"] == ["day", "dusk"]
    assert plan["shots"][0]["samples"] == 8


def test_single_camera_manifest_gets_one_shot(tmp_path: Path) -> None:
    plan = _plan(
        tmp_path, cameras=[], camera={"location_m": [0, -5, 1.6], "resolution": [640, 480]}
    )
    assert plan["shots"] == [
        {
            "camera": "camera",
            "mood": "day",
            "output": "final_camera.png",
            "resolution": [640, 480],
            "samples": 96,
            "start_ev": None,
            "exposure_ev": None,
        }
    ]


def test_bevel_fixed_width_and_filters(tmp_path: Path) -> None:
    config = {
        "bevel": {
            "enabled": True,
            "include_prefixes": ["wall_", "sign_"],
            "exclude_contains": ["sign"],
            "width_m": 0.01,
        }
    }
    plan = _plan(tmp_path, config)
    assert plan["bevel"]["assets"] == {"wall_a": 0.01}


def test_bevel_auto_width_is_clamped(tmp_path: Path) -> None:
    config = {
        "bevel": {
            "enabled": True,
            "include_collections": ["01_Architecture"],
            "min_width_m": 0.005,
            "max_width_m": 0.02,
        }
    }
    plan = _plan(tmp_path, config)
    width = plan["bevel"]["assets"]["wall_a"]
    assert 0.005 <= width <= 0.02


def test_bevel_matching_nothing_warns(tmp_path: Path) -> None:
    plan = _plan(tmp_path, {"bevel": {"enabled": True, "include_prefixes": ["zzz_"]}})
    assert any(i["code"] == "bevel_matches_nothing" for i in plan["issues"])


def test_lookdev_config_field_and_default_file(tmp_path: Path) -> None:
    manifest = _manifest()
    (tmp_path / "scene_manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    assert plan_from_manifest_path(tmp_path / "scene_manifest.json")["config_path"] is None
    (tmp_path / "lookdev.json").write_text(json.dumps({"version": "1.0"}), encoding="utf-8")
    assert (
        plan_from_manifest_path(tmp_path / "scene_manifest.json")["config_path"] == "lookdev.json"
    )
    (tmp_path / "custom.json").write_text(json.dumps({"bogus": 1}), encoding="utf-8")
    manifest["lookdev_config"] = "custom.json"
    (tmp_path / "scene_manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(jsonschema.ValidationError):
        plan_from_manifest_path(tmp_path / "scene_manifest.json")


# --- object-level rules -----------------------------------------------------------------------


def test_normalize_slot() -> None:
    assert normalize_slot("SLOT_A.003") == "SLOT_A"
    assert normalize_slot("SLOT_A.B") == "SLOT_A.B"
    assert normalize_slot(None) == ""


def test_assign_rule_indices() -> None:
    slots = ["SLOT_WOOD", "SLOT_CHALKBOARD.001", "SLOT_WOOD"]
    empty = [False, False, True]
    assert assign_rule_indices({"match": "desk"}, "desk_Top", slots, empty) == [0, 1, 2]
    assert assign_rule_indices(
        {"match": "desk", "slot": "SLOT_CHALKBOARD"}, "desk_Top", slots, empty
    ) == [1]
    assert assign_rule_indices({"match": "desk", "index": 2}, "desk_Top", slots, empty) == [2]
    assert assign_rule_indices({"match": "desk", "index": 9}, "desk_Top", slots, empty) == []
    assert assign_rule_indices(
        {"match": "desk", "slot": "SLOT_WOOD", "only_if_empty": True}, "desk_Top", slots, empty
    ) == [2]
    assert (
        assign_rule_indices({"match": "desk", "exclude": ["_Top"]}, "desk_Top", slots, empty) == []
    )
    assert assign_rule_indices({"match": "chair"}, "desk_Top", slots, empty) == []


def test_bevel_width_for_object() -> None:
    bevel = {
        "enabled": True,
        "assets": {"ext_wall": 0.01, "ext_wall_bay": 0.02},
        "exclude_contains": ["flag"],
        "exclude_suffixes": ["_Glass"],
    }
    assert bevel_width_for("ext_wall_bay_Brick", [], bevel) == 0.02  # longest prefix wins
    assert bevel_width_for("ext_wall_Panel", [], bevel) == 0.01
    assert bevel_width_for("Panel.004", ["ext_wall"], bevel) == 0.01  # via <id>_root ancestor
    assert bevel_width_for("ext_wall_Glass", [], bevel) is None
    assert bevel_width_for("ext_wall_flag", [], bevel) is None
    assert bevel_width_for("other", [], bevel) is None
    assert bevel_width_for("ext_wall_Panel", [], {**bevel, "enabled": False}) is None


def test_scatter_and_motes_are_deterministic() -> None:
    system = {
        "id": "s",
        "asset_ids": ["a", "b"],
        "count": 5,
        "seed": 7,
        "bounds_min_m": [0, 0, 0],
        "bounds_max_m": [2, 3, 0],
        "scale_range": [0.5, 1.5],
    }
    pts = scatter_points(system)
    assert pts == scatter_points(system) and len(pts) == 5
    assert [p["asset_id"] for p in pts] == ["a", "b", "a", "b", "a"]
    for p in pts:
        assert 0 <= p["location_m"][0] <= 2 and 0 <= p["location_m"][1] <= 3
        assert 0.5 <= p["scale"] <= 1.5
    motes = mote_points({"name": "m", "min_m": [0, 0, 1], "max_m": [1, 1, 2], "count": 10})
    assert len(motes) == 10 and all(1 <= z <= 2 for _, _, z, _ in motes)


# --- real scenes + CLI -----------------------------------------------------------------------


def test_real_scenes_plan_without_errors() -> None:
    for manifest in (V4, VINTAGE):
        plan = plan_from_manifest_path(manifest)
        assert plan["summary"]["errors"] == 0, plan["issues"]
        assert plan["summary"]["slots"] > 0
        assert all(rec["kind"] != "decal" for rec in plan["materials"].values() if rec["is_slot"])


def test_cli_exit_codes(tmp_path: Path, capsys) -> None:
    out = tmp_path / "plan.json"
    assert lookdev_cli.main(["plan", str(V4), "--json", str(out)]) == 0
    assert json.loads(out.read_text(encoding="utf-8"))["summary"]["slots"] == 18
    assert "SLOT_WET_ASPHALT" in capsys.readouterr().out
    # v4 has textures with no files on disk yet: --strict turns those warnings into a failure.
    assert lookdev_cli.main(["plan", str(V4), "--strict"]) == 1
    bad = tmp_path / "scene"
    bad.mkdir()
    (bad / "scene_manifest.json").write_text(json.dumps(_manifest()), encoding="utf-8")
    (bad / "lookdev.json").write_text(
        json.dumps({"render": {"shots": [{"camera": "Cam_404"}]}}), encoding="utf-8"
    )
    assert lookdev_cli.main(["plan", str(bad / "scene_manifest.json")]) == 1


def test_runtime_module_only_uses_plan_and_compat_helpers() -> None:
    """The Blender runtime must not resolve anything itself: its blender_lib imports stay narrow."""
    src = (REPO / "blender_lib" / "lookdev_runtime.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    modules = {
        node.module
        for node in ast.walk(tree)
        if isinstance(node, ast.ImportFrom)
        and node.module
        and node.module.startswith("blender_lib")
    }
    assert modules <= {
        "blender_lib._compat",
        "blender_lib.lookdev_plan",
        "blender_lib.material_families",
        "blender_lib.stylized_shader",
        "blender_lib.scene_assembler",
        "blender_lib.lighting_env",
        "blender_lib.lighting_rig",
    }
