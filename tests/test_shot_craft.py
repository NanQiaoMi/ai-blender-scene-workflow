"""A shot needs the right construction, texture resolution and directional light."""

from __future__ import annotations

import json

import pytest
from PIL import Image
from test_metric_textures import _plan
from test_screen_budget import _asset, _manifest
from test_staged_replication import REAL_PROBE, _scene

from blender_lib import lighting_rig as rig
from blender_lib.kits.facade import plan_facade
from blender_lib.kits.measure import RecordingBMesh, measure_piece
from blender_lib.kits.streetscape import FOOTWAY_Z, _worn_flag
from blender_lib.screen_budget import asset_screen_budget
from tools import replicate as rp
from tools.replicate_stages import preflight

REGIONS = {
    "left": {"region": [0, 0, 0.5, 1], "lit_range": [0.5, 1]},
    "right": {"region": [0.5, 0, 1, 1], "lit_range": [0, 0.2]},
}


def test_clipped_instance_drives_micro_detail_not_tier():
    asset = _asset("window", (2, 0.1, 2), tier="auto")
    # Only 5 mm of the nearest copy peeks in at the right edge.
    inst = {"asset_id": "window", "id": "edge", "transform": {"location_m": [2.02, -8, 0]}}
    m = _manifest(asset, instances=[inst])
    row = asset_screen_budget(asset, m)
    assert row["placement"] == "window"
    assert row["nearest_placement"] == "edge"
    assert row["texel_px_per_m"] > 470
    assert row["relief_geometry_min_m"] < 0.005
    m["cameras"] = [{**m["cameras"][0], "resolution": [2000, 2000]}]
    fine = asset_screen_budget(asset, m)
    assert fine["derived_tier"] == row["derived_tier"]
    assert fine["min_bevel_m"] == pytest.approx(row["min_bevel_m"] / 2, abs=0.0001)


def test_density_uses_actual_map_and_preflight_blocks_flat_material(tmp_path):
    folder = tmp_path / "refs/textures"
    folder.mkdir(parents=True)
    Image.new("RGB", (512, 512), (100, 100, 100)).save(folder / "stone_albedo.png")
    Image.new("RGB", (512, 64), (128, 128, 255)).save(folder / "stone_normal.png")
    plan = _plan(tmp_path, 1.0, projection="box")
    density = plan["materials"]["SLOT_STONE_DRESSED"]["density"]
    assert density["limiting_channel"] == "normal"
    assert density["channels_px_per_m"] == {"normal": 64.0, "albedo": 512.0}
    assert density["camera"] == "cam"
    mat = _plan(tmp_path, 1.0, projection="world")["materials"]["SLOT_STONE_DRESSED"]
    assert mat["density"]["limiting_channel"] == "albedo"
    from test_metric_textures import _manifest as texture_manifest

    m = texture_manifest(1.0)
    m["cameras"][0].update(
        reference_image="ref.png",
        shot_spec={"elements": [{"id": "wall", "priority": "P0", "assets": ["near_wall"]}]},
    )

    def codes():
        r = preflight(m, tmp_path, "cam", "material", texel={}, lookdev_plan=plan)
        return {i["code"] for i in r["findings"] if i["level"] == "error"}

    assert "LOOKDEV_texture_soft" in codes()
    (folder / "stone_albedo.png").unlink()
    plan = _plan(tmp_path, 1.0, projection="box")
    assert "FLAT_FALLBACK" in codes()


def test_sun_search_can_reject_well_lit_but_reversed_plan(monkeypatch):
    cam = {
        "shot_spec": {
            "lighting_targets": {
                "sun_regions": REGIONS,
                "min_sun_lit_share": 0.15,
                "sun_search_deg": 30,
            }
        }
    }
    info = {"sun": {"rotation_deg": 135, "elevation_deg": 20}, "mood": "day"}
    calls, applied = [], []
    monkeypatch.setattr(rig, "_sun_receivers", lambda *args: calls.append(args))

    def sample(scene, receivers, r, e, regions):
        return {
            "rotation_deg": r,
            "elevation_deg": e,
            "lit_share": 0.5,
            "region_error": 0.0 if r == 120 else 0.1,
        }

    monkeypatch.setattr(rig, "_sun_sample", sample)
    monkeypatch.setattr(rig, "apply_shot_lighting", lambda s, i, c: applied.append(c))
    report = rig.search_shot_sun(None, None, info, cam)
    assert len(calls) == 1
    assert report["chosen"]["rotation_deg"] == applied[0]["sun_rotation_override_deg"] == 120
    assert "sun_rotation_override_deg" not in cam


def test_missing_or_wrong_sun_patch_never_passes_light():
    spec = {"lighting_targets": {"sun_regions": REGIONS}}
    for hits, ok in [
        ([], False),
        ([(0.1, 0.1, False), (0.8, 0.8, True)] * 5, False),
        ([(0.1, 0.1, True), (0.8, 0.8, False)] * 5, True),
    ]:
        stats = rig.sun_region_stats(hits, REGIONS)
        card = {"passed": True, "fixes": [], "failures": []}
        probe = {"render": {"sun_reach": {"chosen": {"regions": stats}}}}
        rp.check_sun_regions(card, spec, probe, "material")
        assert card["passed"]
        rp.check_sun_regions(card, spec, probe, "light")
        assert card["passed"] == ok
        if not ok:
            assert card["fixes"][0]["kind"] == "sun_regions"
    with pytest.raises(ValueError):
        rig.sun_region_stats([], {"x": {"region": [1, 0, 0, 1], "lit_range": [0, 1]}})


def test_forced_diagnostic_cannot_advance_or_lock(tmp_path):
    path = _scene(tmp_path)
    probe = tmp_path / "probe.json"
    probe.write_text(json.dumps(REAL_PROBE))
    entry = rp.score_and_record(
        path, "Cam_A", tmp_path / "render.png", probe_path=probe, force=True, stage="light"
    )["entry"]
    assert entry["stage_forced"] and "status" not in entry and "advance_to" not in entry
    assert rp.current_stage([entry]) == "blockout"
    assert not rp.stage_passed({**entry, "passed": True}, "light")


def test_auto_scores_every_gate_but_renders_only_on_mode_change(monkeypatch, tmp_path):
    path = _scene(tmp_path)
    modes = []

    def run_probe(exe, manifest, cam, out_dir, **kwargs):
        modes.append(kwargs["render_mode"])
        file = out_dir / "probe.json"
        file.write_text(json.dumps(REAL_PROBE))
        return file, tmp_path / "render.png"

    monkeypatch.setattr(rp, "run_probe", run_probe)
    monkeypatch.setattr(rp, "find_blender", lambda b: "blender")
    checks = []

    def pf(m, d, c, stage):
        checks.append(stage)
        return {"passed": True}

    monkeypatch.setattr(rp, "preflight", pf)
    monkeypatch.setattr(rp, "_print_preflight", lambda x: None)
    rp.main(["auto", str(path), "--camera", "Cam_A", "--max-iter", "6"])
    assert modes == ["clay", "preview"]
    assert checks[:5] == list(rp.STAGES[:5])
    assert len(rp.read_ledger(rp.ledger_path(path.parent, "Cam_A"))) == len(checks)


def test_window_recess_moves_only_its_own_sashes_and_forms_a_drip():
    def shop(recess):
        return plan_facade(
            {
                "id": "shop",
                "params": {
                    "length": 8,
                    "depth": 8,
                    "floors": 1,
                    "sides": {
                        "north": "blank",
                        "west": "blank",
                        "east": "blank",
                        "south": {"bays": 1, "window_recess_m": recess},
                    },
                },
            }
        )

    assert shop(0.38).issues
    old, new = shop(0.02), shop(0.16)
    assert not new.issues

    def sash(plan):
        return next(p for p in plan.parts if p.piece == "sash")

    assert sash(new).location[1] - sash(old).location[1] == pytest.approx(0.14)
    wall = next(p for p in new.parts if p.part == "wall_south")

    def measure(metrics):
        return measure_piece(
            wall.piece, wall.params, wall.roles, wall.roles, include_metrics=metrics
        )

    fast, full = measure(False), measure(True)
    assert fast["size"] == full["size"] and fast["metrics"] is None
    assert full["hi"][1] > wall.params["thickness"] / 2 + 0.10


def test_worn_flags_stay_inside_joints_and_below_grade():
    def flag(seed):
        bm = RecordingBMesh()
        _worn_flag(bm, 0, 0.6, 0, 0.4, seed, 2)
        v, f, m = bm.arrays()
        assert set(m) == {2} and len(f) > 20
        assert all(
            0 <= x <= 0.6 and abs(y) <= 0.2 and FOOTWAY_Z - 0.08 <= z <= FOOTWAY_Z for x, y, z in v
        )
        return v

    assert flag(4) == flag(4) != flag(5)


def test_matching_pixels_cannot_hide_bad_visible_kit(monkeypatch, tmp_path):
    from tools import replicate_stages

    def findings(manifest, scene_dir, ids):
        assert set(ids) == {"wall"}
        return {"wall": ["DETAIL_PLAIN_PANELS[wall]"]}

    monkeypatch.setattr(replicate_stages, "kit_detail_findings", findings)
    spec = {"elements": [{"assets": ["wall", "rear"], "priority": "P0"}]}
    probe = {"assets": {"wall": {"visible_fraction": 0.4}}}
    card = {"passed": True, "failures": [], "fixes": []}
    rp.check_kit_geometry(card, {"environments": [{}]}, tmp_path, spec, probe, "tertiary")
    assert not card["passed"] and card["fixes"][0]["target"] == ["wall"]


def test_curve_budget_refines_round_sections_at_higher_resolutions():
    from test_screen_budget import CAM

    from blender_lib.kits import plan_environments
    from blender_lib.kits.porch import tile_samples
    from blender_lib.kits.profile_resolution import round_segments

    def roof(size):
        env = {
            "id": "house",
            "kit": "facade",
            "params": {
                "length": 8,
                "depth": 6,
                "floors": 1,
                "curve_error_px": 0.2,
                "roof": {"tiles": "barrel"},
            },
        }
        cam = {**CAM, "location_m": [0, -10, 6], "target_m": [0, 0, 4], "resolution": [size, size]}
        plan = plan_environments({"environments": [env], "cameras": [cam]})[0]
        assert not plan.issues
        return next(p for p in plan.parts if p.piece == "roof")

    coarse, fine = roof(512), roof(4096)
    assert coarse.size == fine.size
    a, b = (p.params["curve_error_m"] for p in (coarse, fine))
    assert a == pytest.approx(8 * b, abs=8e-6)
    assert round_segments(0.08, b, 8) > round_segments(0.08, a, 8) >= 8
    assert round_segments(1, 1e-7, 8) == 64
    assert len(tile_samples(False, b)) > len(tile_samples(False, a))
    assert all(p.params["tiles"] == "barrel" for p in (coarse, fine))


def test_tree_resolution_keeps_scaled_rotated_anchors(monkeypatch):
    from test_screen_budget import CAM

    from blender_lib.kits import nature
    from blender_lib.kits.model import KitPart, KitPlan
    from blender_lib.kits.profile_resolution import refine_profiles

    p = KitPart(
        "tree",
        "tree_broadleaf",
        "oak",
        {"form": "natural"},
        ["bark", "leaf"],
        (2.0, 2.0, 4.0),
        (0.0, 0.0, 0.0),
        extra=[((0.0, -4.0, 0.0), 90.0, 1.5)],
    )
    plan = KitPlan("st", "street", [p], [])
    monkeypatch.setattr(
        nature,
        "trunk_offset",
        lambda kind, params: (0.1, 0, -0.1) if "curve_error_m" in params else (0, 0, 0),
    )
    monkeypatch.setattr(nature, "grown_size", lambda *args: p.size)
    refine_profiles(plan, {"params": {"curve_error_px": 0.25}}, {"cameras": [CAM]})
    assert p.params["curve_error_m"] == pytest.approx(0.25 * 4.5 / 1500, abs=1e-6)
    assert p.location == (-0.1, 0, 0.1)
    assert p.extra[0][0] == (0.0, -4.15, 0.15)
    refine_profiles(plan, {"params": {"curve_error_px": 0}}, {"cameras": [CAM]})
    assert plan.issues[0].code == "KIT_PARAM"


def test_kit_generator_changes_invalidate_cached_blend(tmp_path, monkeypatch):
    from blender_lib import scene_assembler as assembler

    assert assembler._kit_source_time("facade_wall") > 0
    manifest = tmp_path / "scene_manifest.json"
    asset = {"id": "shop", "generated_by": {"piece": "facade_wall"}, "source": "bpy_script"}
    manifest.write_text(json.dumps({"assets": [asset]}))
    blend = assembler.resolve_asset_blend_path(tmp_path, "shop")
    blend.parent.mkdir(parents=True)
    (blend.parent / "build.py").touch()
    blend.touch()
    monkeypatch.setattr(assembler, "_kit_source_time", lambda piece: blend.stat().st_mtime + 1)
    assert assembler.find_stale_assets(manifest)[0]["reason"] == "kit_source_newer"
    monkeypatch.setattr(assembler, "_kit_source_time", lambda piece: 0)
    assert not assembler.find_stale_assets(manifest)


def test_previous_detail_gate_does_not_certify_new_detail_requirements():
    previous = {"gate_version": 2, "passed": True}
    for stage in ("primary", "secondary"):
        assert rp.stage_passed(dict(previous, stage=stage), stage)
    for stage in ("tertiary", "material", "light"):
        assert not rp.stage_passed(dict(previous, stage=stage), stage)


def test_sun_regions_reject_old_rectangle_and_report_solver_misses():
    stats = rig.sun_region_stats([(0.1, 0.1, True)] * 5, {"left": REGIONS["left"]})
    spec = {
        "lighting_targets": {
            "sun_regions": {"left": {"region": [0.25, 0, 0.5, 1], "lit_range": [0.5, 1]}}
        }
    }
    card = {"passed": True, "fixes": [], "failures": []}
    rp.check_sun_regions(
        card, spec, {"render": {"sun_reach": {"chosen": {"regions": stats}}}}, "light"
    )
    assert not card["passed"] and "stale" in card["failures"][0]
    card["fixes"][0]["auto"] = "lighting"
    assert any("sun_regions" in line for line in rp.edit_sheet(card))


def test_region_search_preserves_explicit_lighting_intent(monkeypatch):
    cam = {
        "location_m": [0, -10, 2],
        "target_m": [0, 0, 2],
        "lighting_intent": "not_front",
        "shot_spec": {"lighting_targets": {"sun_regions": REGIONS, "sun_search_deg": 45}},
    }
    info = {"sun": {"rotation_deg": 135, "elevation_deg": 20}, "mood": "day"}
    monkeypatch.setattr(rig, "_sun_receivers", lambda *args: [])
    monkeypatch.setattr(rig, "apply_shot_lighting", lambda *args: None)

    def sample(scene, receivers, r, e, regions):
        return {
            "rotation_deg": r,
            "elevation_deg": e,
            "lit_share": 0.6,
            "region_error": abs(155 - r) / 180,
        }

    monkeypatch.setattr(rig, "_sun_sample", sample)
    assert rig.search_shot_sun(None, None, info, cam)["chosen"]["rotation_deg"] == 140


def test_surface_options_reject_out_of_range_or_wrong_type():
    from blender_lib.kits.street import plan_street

    assert plan_street({"id": "lane", "params": {"worn_flags": "false"}}).issues
    for side in ({"render_course_m": 0.04}, {"render_course_m": 0.7}):
        assert plan_facade({"id": "house", "params": {"sides": {"south": side}}}).issues


def test_shared_concrete_shader_does_not_turn_stair_stones_into_plaster():
    from blender_lib.material_standards import geometry_group

    families = dict.fromkeys(["SLOT_STONE_STEP", "SLOT_RENDER"], "concrete_aged")
    assert geometry_group("SLOT_STONE_STEP", families) == "masonry"
    assert geometry_group("SLOT_RENDER", families) == "plaster"
