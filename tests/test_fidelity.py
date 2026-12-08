"""Quantitative likeness gates: tools.fidelity, manifest inventory, Gate 2.5 content audit."""

from __future__ import annotations

import copy
import json
from pathlib import Path

import numpy as np
import pytest
from PIL import Image, ImageDraw

from tools.fidelity import (
    audit_reference_image_content,
    check_silhouette_aspect,
    compare_fidelity,
    edge_alignment,
    expected_view_aspect,
    silhouette_iou,
    srgb_to_lab,
)
from tools.fidelity import main as fidelity_main
from tools.manifest_tool import (
    check_inventory,
    count_asset_placements,
    validate_manifest,
)
from tools.manifest_tool import main as manifest_main
from tools.scene_qa import audit_reference_content, run_gate25_audit
from tools.scene_qa import main as qa_main

ROOT = Path(__file__).resolve().parents[1]
OLD_SCHOOL = ROOT / "scenes" / "vintage_old_school"
SHOWCASE = ROOT / "docs" / "showcase" / "master"


# --------------------------------------------------------------------------------------
# Synthetic fixtures
# --------------------------------------------------------------------------------------


def _scene_image(seed: int = 7, size: tuple[int, int] = (768, 512)) -> Image.Image:
    """A structured 'shot': mid-tone blocks separated by dark structural lines."""
    rng = np.random.default_rng(seed)
    img = Image.new("RGB", size, (150, 130, 110))
    draw = ImageDraw.Draw(img)
    w, h = size
    for _ in range(14):
        x0, y0 = int(rng.integers(0, w - 120)), int(rng.integers(0, h - 90))
        x1, y1 = x0 + int(rng.integers(60, 220)), y0 + int(rng.integers(50, 180))
        fill = tuple(int(v) for v in rng.integers(70, 200, size=3))
        draw.rectangle([x0, y0, x1, y1], fill=fill, outline=(30, 25, 20), width=4)
    for x in range(0, w, 128):
        draw.line([(x, 0), (x, h)], fill=(40, 35, 30), width=3)
    return img


def _cell_box(img: Image.Image, row: int, col: int, grid: int = 3) -> tuple[int, int, int, int]:
    w, h = img.size
    return (col * w // grid, row * h // grid, (col + 1) * w // grid, (row + 1) * h // grid)


def _object_on_plate(
    size: tuple[int, int] = (512, 512),
    box: tuple[int, int, int, int] = (156, 106, 356, 406),
    notch: bool = False,
    bg: tuple[int, int, int] = (235, 235, 235),
) -> Image.Image:
    img = Image.new("RGB", size, bg)
    draw = ImageDraw.Draw(img)
    draw.rectangle(box, fill=(120, 80, 50))
    if notch:
        x0, y0, x1, y1 = box
        draw.rectangle([x0, y0 + (y1 - y0) // 2, x0 + (x1 - x0) * 2 // 3, y1], fill=bg)
    return img


def _codes(issues: list[str]) -> list[str]:
    return [i.split(":", 1)[0] for i in issues]


# --------------------------------------------------------------------------------------
# Full-frame likeness (Gate 2 / Gate 4)
# --------------------------------------------------------------------------------------


def test_srgb_to_lab_reference_points() -> None:
    lab = srgb_to_lab(np.array([[[1.0, 1.0, 1.0], [0.0, 0.0, 0.0]]]))
    assert lab[0, 0, 0] == pytest.approx(100.0, abs=0.5)
    assert abs(lab[0, 0, 1]) < 0.5 and abs(lab[0, 0, 2]) < 0.5
    assert lab[0, 1, 0] == pytest.approx(0.0, abs=0.5)


def test_identical_frames_are_clean_and_score_100() -> None:
    img = _scene_image()
    report = compare_fidelity(img, img.copy())
    assert report["issues"] == []
    assert report["passed"] is True
    assert report["score"] == pytest.approx(100.0, abs=0.1)
    assert report["metrics"]["edge"]["f1"] == pytest.approx(1.0)


def test_reframed_camera_is_flagged_as_edge_misalignment() -> None:
    ref = _scene_image()
    arr = np.roll(np.asarray(ref), 250, axis=1)
    shifted = Image.fromarray(arr)
    report = compare_fidelity(ref, shifted)
    assert "EDGE_MISALIGNED" in _codes(report["issues"])
    assert edge_alignment(np.asarray(ref) / 255.0, arr / 255.0)["f1"] < 0.28


def test_recoloured_region_names_the_right_cell() -> None:
    ref = _scene_image()
    ren = ref.copy()
    ImageDraw.Draw(ren).rectangle(_cell_box(ren, 2, 2), fill=(60, 110, 200))
    report = compare_fidelity(ref, ren)
    region_issues = [i for i in report["issues"] if i.startswith("REGION_COLOR_DRIFT")]
    assert region_issues, report["issues"]
    assert region_issues[0].startswith("REGION_COLOR_DRIFT[bottom-right]")
    assert report["metrics"]["worst_region"] == "bottom-right"
    assert "GLOBAL_GRADE_DRIFT" not in _codes(report["issues"])


def test_darkened_frame_is_a_global_grade_drift_not_a_region_drift() -> None:
    ref = _scene_image()
    dark = Image.fromarray((np.asarray(ref).astype(np.float32) * 0.6).astype(np.uint8))
    report = compare_fidelity(ref, dark)
    codes = _codes(report["issues"])
    assert "GLOBAL_GRADE_DRIFT" in codes
    assert not any(c.startswith("REGION_COLOR_DRIFT") for c in codes)
    assert "EDGE_MISALIGNED" not in codes
    assert "darker" in next(i for i in report["issues"] if i.startswith("GLOBAL"))


def test_aspect_mismatch_and_strict_mode() -> None:
    ref = _scene_image(size=(768, 512))
    ren = ref.resize((512, 512))
    report = compare_fidelity(ref, ren, strict=True)
    assert "ASPECT_MISMATCH" in _codes(report["issues"])
    assert report["passed"] is False


def test_fidelity_cli_exit_codes_heatmap_and_json(tmp_path: Path) -> None:
    ref = tmp_path / "ref.png"
    same = tmp_path / "same.png"
    drift = tmp_path / "drift.png"
    _scene_image().save(ref)
    _scene_image().save(same)
    Image.fromarray(np.roll(np.asarray(_scene_image()), 250, axis=1)).save(drift)

    assert fidelity_main(["compare", str(ref), str(same), "--strict"]) == 0
    assert fidelity_main(["compare", str(ref), str(drift)]) == 0  # advisory by default
    heat = tmp_path / "out" / "heat.png"
    js = tmp_path / "out" / "report.json"
    rc = fidelity_main(
        ["compare", str(ref), str(drift), "--strict", "--heatmap", str(heat), "--json", str(js)]
    )
    assert rc == 1
    assert heat.is_file() and Image.open(heat).size[0] > Image.open(ref).size[0]
    data = json.loads(js.read_text(encoding="utf-8"))
    assert data["passed"] is False and len(data["regions"]) == 9


def test_check_render_ref_reports_and_strict_fidelity_fails(tmp_path: Path) -> None:
    ref = tmp_path / "ref.png"
    ren = tmp_path / "render.png"
    _scene_image(seed=7).save(ref)
    _scene_image(seed=7).save(ren)
    base = qa_main(["check-render", str(ren)])
    assert qa_main(["check-render", str(ren), "--ref", str(ref), "--strict-fidelity"]) == base

    other = tmp_path / "other.png"
    Image.fromarray(np.roll(np.asarray(_scene_image(seed=7)), 250, axis=1)).save(other)
    # Advisory: likeness warnings do not change the exposure verdict...
    assert qa_main(["check-render", str(other), "--ref", str(ref)]) == base
    # ...but --strict-fidelity turns them into a failure.
    assert qa_main(["check-render", str(other), "--ref", str(ref), "--strict-fidelity"]) == 1


@pytest.mark.skipif(
    not (OLD_SCHOOL / "refs" / "01_classroom_golden_hour.png").is_file(),
    reason="old-school showcase refs not present",
)
def test_calibration_on_real_old_school_shots() -> None:
    """Matched ref/render pairs must out-score cross-shot pairs (threshold regression guard)."""
    refs = OLD_SCHOOL / "refs"
    classroom = refs / "01_classroom_golden_hour.png"
    facade = refs / "04_exterior_facade_wide.png"
    cam01 = SHOWCASE / "05_final_cam01_classroom_golden.jpg"
    cam04 = SHOWCASE / "05_final_cam04_exterior_facade.jpg"

    matched = compare_fidelity(classroom, cam01)
    crossed = compare_fidelity(classroom, cam04)
    assert matched["metrics"]["edge"]["f1"] > crossed["metrics"]["edge"]["f1"]
    assert matched["score"] > crossed["score"]
    assert "EDGE_MISALIGNED" not in _codes(matched["issues"])
    assert "EDGE_MISALIGNED" in _codes(crossed["issues"])
    assert len(matched["issues"]) < len(crossed["issues"])

    matched_f = compare_fidelity(facade, cam04)
    crossed_f = compare_fidelity(facade, cam01)
    assert matched_f["metrics"]["edge"]["f1"] > crossed_f["metrics"]["edge"]["f1"]
    assert matched_f["score"] > crossed_f["score"]


# --------------------------------------------------------------------------------------
# Gate 3 silhouettes
# --------------------------------------------------------------------------------------


def test_expected_view_aspect_axes() -> None:
    dims = {"width_x": 0.4, "depth_y": 0.8, "height_z": 0.6}
    assert expected_view_aspect(dims, "front") == pytest.approx(0.4 / 0.6)
    assert expected_view_aspect(dims, "left") == pytest.approx(0.8 / 0.6)
    assert expected_view_aspect(dims, "top") == pytest.approx(0.4 / 0.8)
    assert expected_view_aspect(dims, "iso") is None


def test_silhouette_aspect_against_manifest_dims() -> None:
    img = _object_on_plate(box=(156, 106, 356, 406))  # 201 x 301 px -> w/h ~ 0.67
    assert (
        check_silhouette_aspect(img, {"width_x": 0.4, "depth_y": 0.4, "height_z": 0.6}, "front")
        == []
    )
    issues = check_silhouette_aspect(
        img, {"width_x": 1.2, "depth_y": 0.4, "height_z": 0.6}, "front"
    )
    assert issues and issues[0].startswith("SILHOUETTE_ASPECT_MISMATCH(front)")


def test_silhouette_iou_is_scale_invariant_but_shape_sensitive() -> None:
    ref = _object_on_plate(box=(156, 106, 356, 406))
    scaled = _object_on_plate(box=(206, 181, 306, 331))  # same shape, half size, moved
    notched = _object_on_plate(box=(156, 106, 356, 406), notch=True)
    assert silhouette_iou(ref, scaled)["iou"] > 0.9
    assert silhouette_iou(ref, notched)["iou"] < 0.75


def test_silhouette_cli(tmp_path: Path) -> None:
    ref, good, bad = tmp_path / "ref.png", tmp_path / "good.png", tmp_path / "bad.png"
    _object_on_plate().save(ref)
    _object_on_plate().save(good)
    _object_on_plate(notch=True).save(bad)
    dims = ["0.4", "0.4", "0.6"]
    assert (
        fidelity_main(
            ["silhouette", str(ref), str(good), "--view", "front", "--dims", *dims, "--strict"]
        )
        == 0
    )
    assert fidelity_main(["silhouette", str(ref), str(bad), "--strict"]) == 1
    assert fidelity_main(["silhouette", str(ref), str(bad)]) == 0


# --------------------------------------------------------------------------------------
# Gate 2.5 reference content
# --------------------------------------------------------------------------------------


def test_reference_content_audit_flags_bad_generations(tmp_path: Path) -> None:
    clean = tmp_path / "clean.png"
    _object_on_plate().save(clean)
    assert audit_reference_image_content(clean) == []

    cluttered = tmp_path / "cluttered.png"
    noise = np.random.default_rng(1).integers(0, 255, size=(512, 512, 3), dtype=np.uint8)
    Image.fromarray(noise).save(cluttered)
    assert "BACKGROUND_NOT_CLEAN" in _codes(audit_reference_image_content(cluttered))

    cropped = tmp_path / "cropped.png"
    _object_on_plate(box=(200, 100, 511, 400)).save(cropped)
    codes = _codes(audit_reference_image_content(cropped))
    assert "SUBJECT_CROPPED" in codes
    # multi-panel sheets legitimately run panels to the edge
    assert "SUBJECT_CROPPED" not in _codes(audit_reference_image_content(cropped, multi_panel=True))

    speck = tmp_path / "speck.png"
    _object_on_plate(box=(250, 250, 262, 262)).save(speck)
    assert "SUBJECT_TOO_SMALL" in _codes(audit_reference_image_content(speck))

    empty = tmp_path / "empty.png"
    Image.new("RGB", (256, 256), (240, 240, 240)).save(empty)
    assert _codes(audit_reference_image_content(empty)) == ["SUBJECT_MISSING"]

    squat = tmp_path / "squat.png"
    _object_on_plate().save(squat)
    warns = audit_reference_image_content(
        squat, view="front", dims={"width_x": 1.5, "depth_y": 0.4, "height_z": 0.5}
    )
    assert any(w.startswith("SILHOUETTE_ASPECT_MISMATCH") for w in warns)


# --------------------------------------------------------------------------------------
# Inventory + Gate 2.5 wiring
# --------------------------------------------------------------------------------------


def _mini_manifest(scene_dir: Path) -> dict:
    refs = scene_dir / "refs"
    refs.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (512, 512), (120, 100, 80)).save(refs / "00_master_concept.png")
    transform = {
        "location_m": [0.0, 0.0, 0.0],
        "rotation_deg": [0.0, 0.0, 0.0],
        "scale": [1.0, 1.0, 1.0],
    }
    return {
        "schema_version": "2.0",
        "scene_id": "inventory_test",
        "title": "Inventory Test",
        "master_concept": "refs/00_master_concept.png",
        "style": {
            "art_direction": "Stylized physical",
            "palette": ["#A04030", "#406040"],
            "texture_strategy": "handpainted_ai_first",
        },
        "camera": {
            "resolution": [1280, 720],
            "lens_mm": 35.0,
            "location_m": [0.0, -5.0, 1.5],
            "target_m": [0.0, 0.0, 1.0],
        },
        "lighting": {
            "world_mood": "golden",
            "key_light": {
                "type": "SUN",
                "color_hex": "#FFD6A0",
                "energy": 3.0,
                "rotation_deg": [60.0, 0.0, 45.0],
            },
            "atmosphere": {"volume_fog_density": 0.0},
        },
        "assets": [
            {
                "id": "desk",
                "name": "Desk",
                "tier": "mid",
                "collection": "03_Props",
                "source": "bpy_script",
                "views_required": ["isolated_color"],
                "materials": ["oak_wood"],
                "dimensions_m": {"width_x": 1.2, "depth_y": 0.6, "height_z": 0.75},
                "transform": transform,
            }
        ],
        "instances": [
            {"id": f"desk_{i:02d}", "asset_id": "desk", "transform": transform} for i in range(3)
        ],
    }


def _write(path: Path, manifest: dict) -> Path:
    path.write_text(json.dumps(manifest), encoding="utf-8")
    return path


def test_count_asset_placements_mirrors_assembler() -> None:
    m = {
        "assets": [{"id": "a"}, {"id": "b"}],
        "instances": [{"asset_id": "a"}, {"asset_id": "a"}],
        "override_instances": [{"asset_id": "b"}],
        "scatter_systems": [{"asset_ids": ["a", "b"], "count": 5}],
    }
    assert count_asset_placements(m) == {"a": 1 + 2 + 3, "b": 1 + 1 + 3}


def test_inventory_gaps_and_validation(tmp_path: Path) -> None:
    scene = tmp_path / "scene"
    base = _mini_manifest(scene)

    no_inv = _write(scene / "scene_manifest.json", base)
    res = check_inventory(no_inv)
    assert res["declared"] is False and res["passed"] is True
    assert _codes(res["warnings"]) == ["NO_INVENTORY"]

    m = copy.deepcopy(base)
    m["inventory"] = {
        "props": [{"id": "inv_desks", "label": "school desks", "asset_id": "desk", "count_min": 6}],
        "surfaces": [
            {"id": "surf_desktop", "surface": "desk top", "material": "oak_wood"},
            {"id": "surf_desktop", "surface": "desk side", "material": "oak_wood"},
        ],
    }
    path = _write(scene / "scene_manifest.json", m)
    assert any("Duplicate inventory id" in e for e in validate_manifest(path))
    del m["inventory"]["surfaces"][1]
    path = _write(scene / "scene_manifest.json", m)
    assert validate_manifest(path) == []

    res = check_inventory(path)
    assert res["passed"] is False
    assert res["props"][0]["placed"] == 4
    assert any(w.startswith("INVENTORY_UNDERCOUNT[inv_desks]") for w in res["warnings"])
    assert res["surfaces"][0]["used_by"] == ["desk"]
    assert manifest_main(["inventory", str(path)]) == 0
    assert manifest_main(["inventory", str(path), "--strict"]) == 1

    m["instances"] += [
        {
            "id": f"desk_extra_{i}",
            "asset_id": "desk",
            "transform": base["instances"][0]["transform"],
        }
        for i in range(2)
    ]
    m["inventory"]["surfaces"].append({"id": "surf_wall", "surface": "wall", "material": "plaster"})
    m["textures"] = [
        {
            "id": "plaster",
            "mapping": "uv_pbr",
            "albedo_path": "refs/textures/plaster_albedo.png",
            "description": "Plaster",
        }
    ]
    path = _write(scene / "scene_manifest.json", m)
    res = check_inventory(path)
    assert not any(w.startswith("INVENTORY_UNDERCOUNT") for w in res["warnings"])
    assert _codes(res["warnings"]) == ["SURFACE_MATERIAL_UNUSED[surf_wall]"]

    bad = copy.deepcopy(m)
    bad["inventory"]["props"][0]["asset_id"] = "ghost_chair"
    bad["inventory"]["surfaces"][0]["material"] = "unobtanium"
    path = _write(scene / "scene_manifest.json", bad)
    errors = " ".join(validate_manifest(path))
    assert "ghost_chair" in errors and "unobtanium" in errors


def test_old_school_inventory_is_valid_and_fully_dressed() -> None:
    manifest = OLD_SCHOOL / "scene_manifest.json"
    assert validate_manifest(manifest) == []
    res = check_inventory(manifest)
    assert res["declared"] is True
    assert all(s["used_by"] for s in res["surfaces"])
    under = {w.split("]")[0] + "]" for w in res["warnings"] if w.startswith("INVENTORY_UNDERCOUNT")}
    assert not under  # the Cam_01 relayout dresses the classroom to its reference counts


def test_gate25_content_is_advisory_unless_strict(tmp_path: Path) -> None:
    scene = tmp_path / "scene"
    path = _write(scene / "scene_manifest.json", _mini_manifest(scene))
    iso = scene / "refs" / "assets" / "desk" / "isolated_color__t1.png"  # D3 Q0 pack name
    iso.parent.mkdir(parents=True)
    noise = np.random.default_rng(3).integers(0, 255, size=(512, 512, 3), dtype=np.uint8)
    Image.fromarray(noise).save(iso)

    content = audit_reference_content(path)
    assert content["checked"] == 1 and content["passed"] is False
    assert "BACKGROUND_NOT_CLEAN" in _codes(next(iter(content["findings"].values())))

    lenient = run_gate25_audit(path)
    strict = run_gate25_audit(path, strict_content=True)
    assert lenient["content"]["passed"] is False
    assert strict["passed"] is False
    assert lenient["passed"] == lenient["coverage"]["passed"] and lenient["albedo"]["passed"]

    _object_on_plate(size=(1024, 1024), box=(212, 362, 812, 737)).save(iso)  # 1.6 : 1 desk
    assert audit_reference_content(path)["passed"] is True
    assert qa_main(["gate25", str(path), "--strict-content"]) == (
        0 if lenient["coverage"]["passed"] else 1
    )
