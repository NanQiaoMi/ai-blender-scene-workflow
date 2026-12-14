"""D3: prompt templates, zone plates + asset packs, prescreen/auto-pick, box-building split."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from blender_lib.scene_assembler import active_manifest, is_unbuilt_split_part
from tools import ref_packs as rp
from tools.asset_split import SPLITS, compose, split_manifest
from tools.manifest_tool import generate_image_jobs, validate_manifest

REPO = Path(__file__).resolve().parent.parent
CAM = {
    "id": "Cam_A",
    "resolution": [1000, 1000],
    "lens_mm": 36.0,
    "location_m": [0.0, -10.0, 1.0],
    "target_m": [0.0, 0.0, 1.0],
    "reference_image": "refs/cam_a.png",
}


def _asset(aid, dims, loc=(0.0, 0.0, 0.0), tier="auto", **extra) -> dict:
    return {
        "id": aid,
        "name": aid.replace("_", " "),
        "tier": tier,
        "collection": "03_Props",
        "source": "bpy_script",
        "zone": "zone_a",
        "dimensions_m": {"width_x": dims[0], "depth_y": dims[1], "height_z": dims[2]},
        "transform": {"location_m": list(loc), "rotation_deg": [0, 0, 0], "scale": [1, 1, 1]},
        "material_slots": ["SLOT_BRICK_RED", "SLOT_WOOD_DESK"],
        **extra,
    }


def _scene(tmp_path: Path, *assets: dict) -> tuple[dict, Path]:
    (tmp_path / "refs").mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (64, 64), (120, 100, 80)).save(tmp_path / "refs" / "cam_a.png")
    manifest = {
        "scene_id": "t",
        "title": "Test",
        "style": {"art_direction": "test style", "palette": ["#111111", "#eeeeee"]},
        "zones": [{"id": "zone_a", "name": "Zone A"}],
        "cameras": [CAM],
        "assets": list(assets),
    }
    return manifest, tmp_path


# --------------------------------------------------------------------------- templates


def test_every_prompt_template_is_found() -> None:
    keys = set(rp.load_templates())
    for key in ("00.main", "00b.A", "00b.D", "01.A", "01.B", "01.C", "01b.A1", "01b.B", "02.main"):
        assert key in keys
    assert {"03.A", "03.B", "03b.A", "03b.B"} <= keys


def test_compile_prompt_fills_template_and_appends_facts() -> None:
    text = rp.compile_prompt(
        "01.A", {"asset_name": "Lamp", "asset_description": "an iron lamp"}, ["Size: 1 m"]
    )
    assert "isolate ONLY the single complete object: Lamp (an iron lamp)" in text
    assert "{" not in text
    assert text.rstrip().endswith("- Size: 1 m")
    with pytest.raises(KeyError, match="asset_description"):
        rp.compile_prompt("01.A", {"asset_name": "Lamp"})


def test_swatches_always_six() -> None:
    assert len(rp.swatches([])) == 6
    sw = rp.swatches(["SLOT_BRICK_RED", "SLOT_BRICK_RED", "SLOT_ROOF_TILE"])
    assert len(sw) == 6 and sw[0].startswith("weathered red brick") and len(set(sw)) == 6


# --------------------------------------------------------------------------- selection / jobs


def test_pack_selection_rules(tmp_path: Path) -> None:
    m, _ = _scene(
        tmp_path,
        _asset("big_cabinet", (1.2, 0.5, 1.5)),  # ~0.15 of frame -> derived mid
        _asset("far_cup", (0.1, 0.1, 0.1), loc=(0.0, 30.0, 0.0)),  # tiny -> no pack
        _asset("declared_hero", (0.1, 0.1, 0.1), loc=(0.0, 30.0, 0.0), tier="hero"),
        _asset("ground", (60.0, 60.0, 0.2)),  # sprawl -> excluded unless declared
        _asset("cab_door", (0.1, 0.1, 0.1), loc=(0.0, 30.0, 0.0), split_of="big_cabinet"),
    )
    budget = rp.screen_budget_report(m)
    picked = {s["asset"]["id"]: s["reason"] for s in rp.select_pack_assets(m, budget)}
    assert set(picked) == {"big_cabinet", "declared_hero", "cab_door"}
    assert picked["cab_door"].startswith("split part")
    # a share threshold below the default pulls in smaller assets
    m["assets"].append(_asset("mug", (0.25, 0.25, 0.25)))
    budget = rp.screen_budget_report(m)
    assert "mug" not in {s["asset"]["id"] for s in rp.select_pack_assets(m, budget)}
    low = rp.select_pack_assets(m, budget, min_share=0.01)
    assert "mug" in {s["asset"]["id"] for s in low}


def test_draft_pack_jobs_q0_naming_and_contents(tmp_path: Path) -> None:
    m, scene = _scene(tmp_path, _asset("big_cabinet", (1.2, 0.5, 1.5), tier="hero"))
    res = rp.draft_pack_jobs(m, scene)
    jobs = {j["id"]: j for j in res["asset_doc"]["jobs"]}
    kinds = [j["kind"] for j in jobs.values()]
    assert kinds[:2] == ["isolated_color", "clay_turnaround"]
    assert sum(k.startswith("detail_") for k in kinds) == 4  # hero -> 4 close-ups
    assert kinds[-1] == "material_board"
    iso = jobs["big_cabinet__isolated_color"]
    assert iso["out"] == "assets/big_cabinet/isolated_color__t1.png"
    assert iso["refs"] == ["cam_a.png"] and iso["variants"] == 2 and iso["mode"] == "edit"
    assert jobs["big_cabinet__clay_turnaround"]["variants"] == 2
    assert all(
        j["variants"] == 1
        for j in jobs.values()
        if j["kind"].startswith("detail_") or j["kind"] == "material_board"
    )
    assert "Real-world size: 1.2 m wide x 0.5 m deep x 1.5 m tall" in iso["prompt"]
    assert "Strict orthographic FRONT view" in jobs["big_cabinet__clay_turnaround"]["prompt"]
    zone_jobs = res["zone_doc"]["jobs"]
    zone = [j["kind"] for j in zone_jobs]
    assert zone[:2] == ["mood", "material_board"] and zone[2].startswith("component_01")
    assert zone_jobs[0]["variants"] == 2 and zone_jobs[1]["variants"] == 2
    assert zone_jobs[2]["variants"] == 1
    assert res["calls"] == sum(j["variants"] for j in [*jobs.values(), *zone_jobs])


def test_tiered_variants_and_override(tmp_path: Path) -> None:
    m, scene = _scene(
        tmp_path,
        _asset("hero_cabinet", (1.2, 0.5, 1.5), tier="hero"),
        _asset("mid_table", (1.0, 0.6, 0.75), tier="mid"),
        _asset("small_mug", (0.1, 0.1, 0.12), tier="small"),
    )
    m["assets"][-1]["views_required"] = ["isolated_color"]
    res = rp.draft_pack_jobs(m, scene, min_share=0.0)
    by_id = {j["id"]: j for j in res["asset_doc"]["jobs"]}
    assert by_id["hero_cabinet__isolated_color"]["variants"] == 2
    assert by_id["hero_cabinet__clay_turnaround"]["variants"] == 2
    assert by_id["hero_cabinet__detail_01"]["variants"] == 1
    assert by_id["hero_cabinet__material_board"]["variants"] == 1
    assert by_id["mid_table__isolated_color"]["variants"] == 1
    assert by_id["mid_table__clay_turnaround"]["variants"] == 1
    assert by_id["small_mug__isolated_color"]["variants"] == 1

    # Explicit override applies uniformly across assets and zones
    ov = rp.draft_pack_jobs(m, scene, variants=4, min_share=0.0)
    assert all(j["variants"] == 4 for j in ov["asset_doc"]["jobs"] + ov["zone_doc"]["jobs"])

    # Prescreen still scans existing v1..v4 files on disk even when job["variants"] == 1
    rp.write_docs(scene, rp.draft_pack_jobs(m, scene, min_share=0.0))
    from tools.batch_image_gen import load_batch_jobs

    batch_jobs = load_batch_jobs(scene / "refs" / rp.ASSET_JOBS)
    mid_iso = next(j for j in batch_jobs if j.job_id.startswith("mid_table__isolated_color"))
    assert mid_iso.output_path.name == "isolated_color__t1__v1.png"
    folder = scene / "refs/assets/mid_table"
    folder.mkdir(parents=True)
    Image.new("RGB", (128, 128), (128, 128, 128)).save(folder / "isolated_color__t1__v1.png")
    _sharp(7).save(folder / "isolated_color__t1__v4.png")
    ps = rp.prescreen_packs(scene)
    row = next(r for r in ps["zones"]["zone_a"] if r["job"] == "mid_table__isolated_color")
    assert row["status"] == "picked_auto" and row["pick"] == 4


def test_picked_files_are_never_redrawn(tmp_path: Path) -> None:
    m, scene = _scene(tmp_path, _asset("big_cabinet", (1.2, 0.5, 1.5), tier="hero"))
    out = scene / "refs/assets/big_cabinet/isolated_color__t1.png"
    out.parent.mkdir(parents=True)
    Image.new("RGB", (8, 8)).save(out)
    res = rp.draft_pack_jobs(m, scene)
    ids = {j["id"] for j in res["asset_doc"]["jobs"]}
    assert "big_cabinet__isolated_color" not in ids
    assert any(r["status"] == "picked" for r in res["rows"])
    nv = rp.draft_pack_jobs(m, scene, new_version=True)
    iso = next(j for j in nv["asset_doc"]["jobs"] if j["kind"] == "isolated_color")
    assert iso["out"].endswith("isolated_color__t2.png")


def test_no_anchor_on_disk_skips_jobs(tmp_path: Path) -> None:
    m, scene = _scene(tmp_path, _asset("big_cabinet", (1.2, 0.5, 1.5), tier="hero"))
    (scene / "refs" / "cam_a.png").unlink()
    res = rp.draft_pack_jobs(m, scene)
    assert not res["asset_doc"]["jobs"] and res["calls"] == 0
    assert {r["status"] for r in res["rows"]} == {"no_anchor"}


def test_scene_without_zones_gets_one_scene_zone(tmp_path: Path) -> None:
    m, scene = _scene(tmp_path, _asset("big_cabinet", (1.2, 0.5, 1.5), tier="hero"))
    m.pop("zones")
    res = rp.draft_pack_jobs(m, scene)
    assert {j["zone"] for j in res["zone_doc"]["jobs"]} == {"scene"}
    assert {j["zone"] for j in res["asset_doc"]["jobs"]} == {"scene"}


# --------------------------------------------------------------------------- prescreen / pick


def _sharp(seed: int) -> Image.Image:
    rng = np.random.default_rng(seed)
    arr = np.full((128, 128, 3), 228, np.uint8)
    arr[32:96, 32:96] = rng.integers(0, 255, (64, 64, 3), dtype=np.uint8)
    return Image.fromarray(arr)


def test_prescreen_auto_picks_best_and_writes_zone_sheet(tmp_path: Path) -> None:
    m, scene = _scene(tmp_path, _asset("big_cabinet", (1.2, 0.5, 1.5), tier="hero"))
    rp.write_docs(scene, rp.draft_pack_jobs(m, scene))
    folder = scene / "refs/assets/big_cabinet"
    folder.mkdir(parents=True)
    Image.new("RGB", (128, 128), (128, 128, 128)).save(folder / "isolated_color__t1__v1.png")
    _sharp(1).save(folder / "isolated_color__t1__v2.png")
    res = rp.prescreen_packs(scene)
    row = next(r for r in res["zones"]["zone_a"] if r["kind"] == "isolated_color")
    assert row["status"] == "picked_auto" and row["pick"] == 2
    flags = {c["variant"]: c["flags"] for c in row["candidates"]}
    assert "BLURRY" in flags[1] and "GREY" in flags[1] and flags[2] == []
    assert (folder / "isolated_color__t1.png").is_file()
    assert (scene / res["sheets"]["zone_a"]).is_file()
    picks = rp.load_picks(scene)
    assert picks["refs/assets/big_cabinet/isolated_color__t1.png"]["by"] == "auto"

    # the user overrides the auto pick; a user pick then needs --force
    Image.new("RGB", (128, 128), (128, 128, 128)).save(folder / "isolated_color__t1__v3.png")
    rp.pick_pack(scene, "big_cabinet__isolated_color", variant=3)
    with pytest.raises(FileExistsError):
        rp.pick_pack(scene, "big_cabinet__isolated_color", variant=2)
    rp.pick_pack(scene, "big_cabinet__isolated_color", variant=2, force=True)
    # re-running prescreen never touches a pick
    again = rp.prescreen_packs(scene)
    row = next(r for r in again["zones"]["zone_a"] if r["kind"] == "isolated_color")
    assert row["status"] == "picked_user"


def test_all_flagged_candidates_need_review(tmp_path: Path) -> None:
    m, scene = _scene(tmp_path, _asset("big_cabinet", (1.2, 0.5, 1.5), tier="hero"))
    rp.write_docs(scene, rp.draft_pack_jobs(m, scene))
    folder = scene / "refs/assets/big_cabinet"
    folder.mkdir(parents=True)
    _sharp(3).save(folder / "clay_turnaround__t1__v1.png")  # coloured "clay"
    res = rp.prescreen_packs(scene)
    row = next(r for r in res["zones"]["zone_a"] if r["kind"] == "clay_turnaround")
    assert row["status"] == "needs_review"
    assert "COLOURED_CLAY" in row["candidates"][0]["flags"]
    assert not (folder / "clay_turnaround__t1.png").exists()


# --------------------------------------------------------------------------- split


def _load(scene: str) -> dict:
    return json.loads((REPO / "scenes" / scene / "scene_manifest.json").read_text("utf-8"))


def test_eight_buildings_are_split() -> None:
    # D3 listed 13; PR4 kept the bus stop, kiosks, tea kiosk and the distant-roof cluster whole
    # (rebuilt in place on craft_kit / blender_lib.kits.far_town), so 8 stay split.
    assert sum(len(v) for v in SPLITS.values()) == 8


@pytest.mark.parametrize("scene", sorted(SPLITS))
def test_split_is_applied_and_idempotent(scene: str) -> None:
    m = _load(scene)
    again, rep = split_manifest(m)
    assert again == m, "manifest is out of date: run manifest_tool split-assets --write"
    by_id = {a["id"]: a for a in m["assets"]}
    for parent, parts in SPLITS[scene].items():
        subs = by_id[parent]["breakdown"]["sub_assets"]
        assert subs == [f"{parent}_{p['suffix']}" for p in parts]
        n_parent = 1 + sum(
            1
            for k in ("instances", "override_instances")
            for i in m.get(k, [])
            if i["asset_id"] == parent
        )
        for part, sid in zip(parts, subs, strict=True):
            sub = by_id[sid]
            assert sub["split_of"] == parent
            # "planned" = scaffold only; any later status = rebuilt (D4/D7) and active.
            assert is_unbuilt_split_part(sub) == (sub["status"] == "planned")
            assert len(sub["subparts"]) >= 2
            n_inst = sum(1 for i in m["instances"] if i["asset_id"] == sid)
            assert n_inst == n_parent * len(part["placements"]) - 1
            assert (REPO / "scenes" / scene / "assets" / sid / "build.py").is_file()
    assert rep["instances"] == sum(1 for i in m["instances"] if i.get("split_of"))


def test_active_manifest_hides_unbuilt_parts() -> None:
    m = _load("vintage_old_school")
    # D4/D7 PR4 rebuilt every split part; put one back to "planned" to see it hidden.
    first = next(a["id"] for a in m["assets"] if a.get("split_of"))
    m = {
        **m,
        "assets": [{**a, "status": "planned"} if a["id"] == first else a for a in m["assets"]],
    }
    act = active_manifest(m)
    unbuilt = {a["id"] for a in m["assets"] if is_unbuilt_split_part(a)}
    assert unbuilt == {first}
    assert not unbuilt & {a["id"] for a in act["assets"]}
    assert not any(i["asset_id"] in unbuilt for i in act["instances"])
    # Rebuilt parts (any status after "planned") are placed like any other asset.
    rebuilt = {a["id"] for a in m["assets"] if a.get("split_of") and a["id"] not in unbuilt}
    assert rebuilt <= {a["id"] for a in act["assets"]}
    assert "env_vintage_apartment_block" in {a["id"] for a in act["assets"]}
    built = {
        **m,
        "assets": [{**a, "status": "blockout"} if a.get("split_of") else a for a in m["assets"]],
    }
    assert len(active_manifest(built)["assets"]) == len(m["assets"])


def test_compose_rotates_local_offsets_about_parent_z() -> None:
    tf = {"location_m": [10.0, 0.0, -0.3], "rotation_deg": [0, 0, 90], "scale": [1, 1, 1]}
    out = compose(tf, (2.0, -4.0, 1.0, 0.0))
    assert out["location_m"] == pytest.approx([14.0, 2.0, 0.7])
    assert out["rotation_deg"] == [0.0, 0.0, 90.0]
    assert compose(tf, (0, 0, 0, 180.0))["rotation_deg"][2] == -90.0
    scaled = compose({**tf, "rotation_deg": [0, 0, 0]}, (0, 0, 0, 0, (2.0, 1.0, 1.0)))
    assert scaled["scale"] == [2.0, 1.0, 1.0]
    with pytest.raises(ValueError):
        compose({**tf, "rotation_deg": [5, 0, 0]}, (0, 0, 0, 0))


# --------------------------------------------------------------------------- schema / gen-jobs


def test_breakdown_schema(tmp_path: Path) -> None:
    m = _load("demo_cozy_corner_v4")
    kiosk = next(a for a in m["assets"] if a["id"] == "tea_kiosk_v4")
    kiosk.setdefault("breakdown", {}).update(
        parts=[
            {
                "name": "eave rafter",
                "dims_m": [0.05, 0.6, 0.08],
                "material_family": "wood",
                "count": 14,
            }
        ],
        must_have=["rafter tails under the eaves"],
        weathering=[{"location": "roof drip line", "kind": "soot streaks"}],
        refs=["refs/assets/tea_kiosk_v4/isolated_color__t1.png"],
    )
    path = tmp_path / "scene_manifest.json"
    path.write_text(json.dumps(m), encoding="utf-8")
    assert validate_manifest(path) == []
    kiosk["breakdown"]["parts"][0]["colour"] = "red"
    path.write_text(json.dumps(m), encoding="utf-8")
    assert any("colour" in e for e in validate_manifest(path))


def test_gen_jobs_uses_templates_variants_and_keeps_chosen(tmp_path: Path) -> None:
    res = generate_image_jobs(REPO / "scenes/demo_cozy_corner_v4/scene_manifest.json")
    # master concept exists on disk -> chosen, not redrawn; still expected for coverage
    assert not any(j["id"] == "00_master_concept" for j in res["visual_bible_jobs"])
    assert any(p.name == "00_master_concept.png" for p in res["expected_outputs"])
    every = [j for k in ("asset_refs_jobs", "texture_jobs", "decal_jobs") for j in res[k]]
    assert every and all(j["variants"] == 2 for j in every)
    tex = res["texture_jobs"][0]["prompt"]
    assert "seamlessly tileable" in tex and "Real-world patch size" in tex
    assert all(j["out"].endswith(".png") and "__t" in j["out"] for j in res["asset_pack_jobs"])
    sheet = [j for j in res["asset_refs_jobs"] if j["id"].startswith("prop_sheet__")]
    for j in sheet:
        assert "maximum 6 items" in j["prompt"]


def test_batch_max_calls_ceiling(tmp_path: Path, capsys) -> None:
    from tools.batch_image_gen import main as batch_main

    Image.new("RGB", (8, 8)).save(tmp_path / "anchor.png")
    jobs = {
        "jobs": [
            {
                "id": "a",
                "mode": "edit",
                "refs": ["anchor.png"],
                "out": "a.png",
                "variants": 3,
                "prompt": "x",
            }
        ]
    }
    jf = tmp_path / "jobs.json"
    jf.write_text(json.dumps(jobs), encoding="utf-8")
    assert batch_main(["run", str(jf), "--dry-run", "--max-calls", "3"]) == 0
    assert batch_main(["run", str(jf), "--dry-run", "--max-calls", "2"]) == 2
    assert batch_main(["run", str(jf), "--max-calls", "2"]) == 2  # refuses before any call
    (tmp_path / "anchor.png").unlink()
    assert batch_main(["run", str(jf), "--dry-run"]) == 1  # missing reference image
