"""Offline unit tests for PR 1 v2 environment pipeline upgrades."""

from __future__ import annotations

import ast
import base64
import json
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
from PIL import Image

from blender_lib import clay_turntable, lighting_env, scene_assembler, stylized_shader
from tools.batch_image_gen import load_batch_jobs, run_batch_jobs
from tools.batch_image_gen import main as batch_main
from tools.image_gen import ImageGenConfig
from tools.manifest_tool import scaffold_scene, summarize_manifest, validate_manifest
from tools.texture_maps import (
    derive_normal_map,
    derive_texture_set,
    extract_alpha_cutout,
)
from tools.texture_maps import (
    main as tex_main,
)

ROOT = Path(__file__).resolve().parent.parent

V2_MANIFEST: dict = {
    "schema_version": "2.0",
    "scene_id": "vintage_chinese_school",
    "title": "1980s 中国怀旧老校园",
    "master_concept": "refs/00_master_concept.png",
    "arch_grid": {
        "bay_width_m": 2.4,
        "floor_height_m": 3.6,
        "clear_ceiling_m": 3.3,
        "wall_thickness_m": 0.24,
        "corridor_width_m": 2.4,
        "window_opening_m": {
            "width_x": 1.8,
            "height_z": 1.8,
            "sill_z": 0.85,
            "lintel_z": 2.65,
        },
        "fps": 24,
        "preroll_start_frame": -40,
        "preroll_end_frame": 0,
    },
    "zones": [
        {"id": "zone1_classroom", "name": "Hero Classroom"},
        {"id": "zone4_courtyard", "name": "Courtyard & Gate"},
    ],
    "style": {
        "art_direction": "1980s Chinese nostalgic film stylized semi-realistic 3D",
        "palette": ["#3D6B59", "#B85C46", "#D9CBA3", "#E8C07D"],
        "texture_strategy": "handpainted_ai_first",
        "time_of_day": "late afternoon",
        "weather": "clear golden breeze",
    },
    "camera": {
        "resolution": [1920, 1080],
        "lens_mm": 35.0,
        "location_m": [2.8, -4.6, 1.5],
        "target_m": [0.0, 1.5, 1.2],
        "dof_fstop": 4.0,
    },
    "cameras": [
        {
            "id": "Cam_Classroom_Hero",
            "lens_mm": 35.0,
            "location_m": [2.8, -4.6, 1.5],
            "target_m": [0.0, 1.5, 1.2],
            "is_main": True,
        },
        {
            "id": "Cam_Courtyard_Wide",
            "lens_mm": 28.0,
            "location_m": [0.0, -18.0, 2.2],
            "target_m": [0.0, 0.0, 3.5],
        },
    ],
    "lighting": {
        "world_mood": "golden afternoon Nishita sky",
        "sky_type": "nishita",
        "nishita_sky": {
            "sun_elevation_deg": 20.0,
            "sun_rotation_deg": 42.0,
            "strength": 0.75,
        },
        "enable_rim_light": False,
        "key_light": {
            "type": "SUN",
            "color_hex": "#FFD6A0",
            "energy": 4.0,
            "rotation_deg": [68.0, 0.0, 42.0],
        },
        "atmosphere": {
            "volume_fog_density": 0.004,
            "dust_motes_enabled": True,
            "dust_mote_radius_range": [0.0018, 0.004],
            "mist_pass_enabled": True,
            "mist_start_m": 6.0,
            "mist_depth_m": 55.0,
        },
    },
    "textures": [
        {
            "id": "vintage_wood_desk",
            "slot_name": "SLOT_WOOD_DESK",
            "mapping": "uv_pbr",
            "uv_scale": [1.0, 1.0],
            "description": "Worn varnished classroom desk wood",
        },
        {
            "id": "window_glass",
            "slot_name": "SLOT_GLASS_CLEAR",
            "mapping": "thin_glass",
            "ior": 1.45,
            "description": "Thin architectural classroom window glass",
        },
        {
            "id": "sycamore_leaf",
            "slot_name": "SLOT_FOLIAGE_LEAF",
            "mapping": "alpha_foliage",
            "translucent_factor": 0.35,
            "description": "Backlit Chinese sycamore leaf cluster",
        },
        {
            "id": "cast_iron_frame",
            "slot_name": "SLOT_METAL_IRON",
            "mapping": "solid_pbr",
            "base_color_hex": "#2F3538",
            "roughness": 0.48,
            "metallic": 0.85,
            "description": "Painted dark iron frame",
        },
    ],
    "assets": [
        {
            "id": "student_desk",
            "name": "双人木课桌",
            "zone": "zone1_classroom",
            "tier": "hero",
            "collection": "02_Hero",
            "source": "bpy_script",
            "views_required": ["clay_ortho"],
            "dimensions_m": {"width_x": 1.1, "depth_y": 0.45, "height_z": 0.76},
            "transform": {
                "location_m": [0.0, 0.0, 0.0],
                "rotation_deg": [0.0, 0.0, 0.0],
                "scale": [1.0, 1.0, 1.0],
            },
            "materials": ["vintage_wood_desk"],
            "material_slots": ["SLOT_WOOD_DESK", "SLOT_METAL_IRON"],
            "rig_pivots": [
                {
                    "name": "PIVOT_DRAWER_L",
                    "location_m": [-0.25, -0.2, 0.65],
                    "axis": "Y",
                    "description": "Left student desk drawer slide",
                }
            ],
            "status": "planned",
        },
        {
            "id": "sycamore_leaf_cluster",
            "name": "梧桐叶簇",
            "zone": "zone4_courtyard",
            "tier": "foliage",
            "collection": "04_Foliage",
            "source": "bpy_script",
            "views_required": ["none"],
            "dimensions_m": {"width_x": 0.35, "depth_y": 0.35, "height_z": 0.12},
            "transform": {
                "location_m": [5.0, 3.0, 0.0],
                "rotation_deg": [0.0, 0.0, 0.0],
                "scale": [1.0, 1.0, 1.0],
            },
            "materials": ["sycamore_leaf"],
            "material_slots": ["SLOT_FOLIAGE_LEAF"],
        },
    ],
    "instances": [
        {
            "id": "desk_row1_col2",
            "asset_id": "student_desk",
            "zone": "zone1_classroom",
            "transform": {
                "location_m": [1.4, 0.0, 0.0],
                "rotation_deg": [0.0, 0.0, 0.0],
                "scale": [1.0, 1.0, 1.0],
            },
        }
    ],
    "override_instances": [
        {
            "id": "desk_hero_open_drawer",
            "asset_id": "student_desk",
            "zone": "zone1_classroom",
            "transform": {
                "location_m": [0.0, -1.2, 0.0],
                "rotation_deg": [0.0, 0.0, 5.0],
                "scale": [1.0, 1.0, 1.0],
            },
            "overrides": {
                "material_slots": {"SLOT_WOOD_DESK": "Wood_Dark_Hero"},
                "pivot_rotations_deg": {"PIVOT_DRAWER_L": [0.0, 0.0, 0.0]},
            },
        }
    ],
    "scatter_systems": [
        {
            "id": "courtyard_fallen_leaves",
            "name": "Fallen Sycamore Leaves",
            "zone": "zone4_courtyard",
            "asset_ids": ["sycamore_leaf_cluster"],
            "bounds_min_m": [-8.0, -8.0, 0.0],
            "bounds_max_m": [8.0, 8.0, 0.1],
            "count": 120,
            "seed": 1988,
            "scale_range": [0.7, 1.3],
        }
    ],
}


def _write_json(path: Path, data: object) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def test_arch_grid_doc_locks_contract_constants() -> None:
    doc = (ROOT / "docs" / "ARCH_GRID.md").read_text(encoding="utf-8")
    for token in (
        "2.40",
        "3.60",
        "3.30",
        "0.24",
        "1.80",
        "0.85",
        "2.65",
        "PIVOT_",
        "SLOT_",
        "24 fps",
        "-40",
    ):
        assert token in doc


def test_v2_manifest_validation_scaffold_and_summary(tmp_path: Path) -> None:
    manifest_path = _write_json(tmp_path / "school" / "scene_manifest.json", V2_MANIFEST)
    assert validate_manifest(manifest_path) == []

    # Semantic error checks for v2 fields
    bad_inst = deepcopy(V2_MANIFEST)
    bad_inst["instances"][0]["asset_id"] = "nonexistent_desk"
    bad_inst_path = _write_json(tmp_path / "bad_inst" / "scene_manifest.json", bad_inst)
    assert any("unknown asset_id" in err for err in validate_manifest(bad_inst_path))

    bad_zone = deepcopy(V2_MANIFEST)
    bad_zone["assets"][0]["zone"] = "zone99_mars"
    bad_zone_path = _write_json(tmp_path / "bad_zone" / "scene_manifest.json", bad_zone)
    assert any("unknown zone id" in err for err in validate_manifest(bad_zone_path))

    dup_pivot = deepcopy(V2_MANIFEST)
    dup_pivot["assets"][0]["rig_pivots"].append(deepcopy(dup_pivot["assets"][0]["rig_pivots"][0]))
    dup_pivot_path = _write_json(tmp_path / "dup_pivot" / "scene_manifest.json", dup_pivot)
    assert any("duplicate rig pivot" in err for err in validate_manifest(dup_pivot_path))

    # Scaffold uses headless-safe bmesh + UV + SLOT_*
    scaffold_scene(manifest_path)
    build_src = (tmp_path / "school" / "assets" / "student_desk" / "build.py").read_text(
        encoding="utf-8"
    )
    ast.parse(build_src)
    assert "import bmesh" in build_src
    assert "bm.normal_update()" in build_src
    assert "bm.loops.layers.uv.verify()" in build_src
    assert 'PRIMARY_SLOT = "SLOT_WOOD_DESK"' in build_src
    assert "bpy.ops.mesh." not in build_src

    # Summary counts uv_pbr + alpha_foliage (2 textures), excludes thin_glass + solid_pbr
    summary = summarize_manifest(manifest_path)
    assert "concept=1, asset_views=1, textures=2" in summary
    assert "**Zones**: 2" in summary
    assert "**Named Cameras**: 2" in summary
    assert "1 collection instances, 1 override instances" in summary
    assert "total count=120" in summary


def test_batch_image_gen_concurrency_cache_and_partial_failure(tmp_path: Path) -> None:
    png_bytes = base64.b64decode(
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
    )
    b64_png = base64.b64encode(png_bytes).decode("ascii")

    ref_img = tmp_path / "ref.png"
    ref_img.write_bytes(png_bytes)
    prompt_file = tmp_path / "p2.txt"
    prompt_file.write_text("Edit reference desk into clay ortho", encoding="utf-8")

    jobs_payload = {
        "defaults": {"size": "1024x1024"},
        "jobs": [
            {"id": "job_gen", "prompt": "1980s Chinese school courtyard", "out": "out/gen.png"},
            {
                "id": "job_edit",
                "prompt_file": "p2.txt",
                "refs": ["ref.png"],
                "out": "out/edit.png",
            },
            {
                "id": "job_fail",
                "mode": "edit",
                "prompt": "Should fail because ref missing",
                "refs": ["missing_ref.png"],
                "out": "out/fail.png",
            },
        ],
    }
    jobs_path = _write_json(tmp_path / "jobs.json", jobs_payload)
    jobs = load_batch_jobs(jobs_path)
    assert len(jobs) == 3
    assert jobs[0].quality == "high"
    assert jobs[0].mode == "generate"
    assert jobs[1].mode == "edit"

    call_log: list[tuple[str, str]] = []

    class _FakeImages:
        def generate(self, **kwargs):
            call_log.append(("generate", kwargs["quality"]))
            return SimpleNamespace(data=[SimpleNamespace(b64_json=b64_png)])

        def edit(self, **kwargs):
            call_log.append(("edit", kwargs["quality"]))
            return SimpleNamespace(data=[SimpleNamespace(b64_json=b64_png)])

    fake_client = SimpleNamespace(images=_FakeImages())
    cfg = ImageGenConfig(api_key="sk-live-test", model="gpt-image-2.6", max_retries=1)

    progress_events: list[tuple[int, int, str]] = []
    summary1 = run_batch_jobs(
        jobs,
        workers=2,
        client=fake_client,
        config=cfg,
        progress_cb=lambda done, total, out: progress_events.append((done, total, out.status)),
    )
    assert summary1.total == 3
    assert summary1.generated == 2
    assert summary1.cached == 0
    assert summary1.failed == 1
    assert len(progress_events) == 3
    assert all(q == "high" for _, q in call_log)

    # Second run of the 2 valid jobs hits SHA-256 cache with zero API calls
    call_log.clear()
    summary2 = run_batch_jobs(jobs[:2], workers=2, client=fake_client, config=cfg)
    assert summary2.cached == 2
    assert summary2.generated == 0
    assert call_log == []

    # Edge cases: empty list, invalid workers, duplicate output paths, null quality, & bad CLI args
    assert run_batch_jobs([], workers=2).total == 0
    with pytest.raises(ValueError):
        run_batch_jobs(jobs[:1], workers=0)
    with pytest.raises(ValueError, match="Duplicate output path"):
        run_batch_jobs([jobs[0], jobs[0]], workers=2)
    assert batch_main(["run", str(tmp_path / "does_not_exist.json")]) == 1
    assert batch_main(["run", str(jobs_path), "--workers", "0"]) == 1

    null_q_path = _write_json(
        tmp_path / "null_quality.json",
        [{"id": "q_null", "prompt": "Test null quality", "out": "out/q.png", "quality": None}],
    )
    assert load_batch_jobs(null_q_path)[0].quality == "high"

    dup_out_path = _write_json(
        tmp_path / "dup_out.json",
        [
            {"id": "a", "prompt": "First", "out": "out/same.png"},
            {"id": "b", "prompt": "Second", "out": "out/same.png"},
        ],
    )
    with pytest.raises(ValueError, match="duplicates output path"):
        load_batch_jobs(dup_out_path)


def test_texture_maps_normal_and_alpha_cutout(tmp_path: Path) -> None:
    # Flat image -> neutral tangent-space normal ~(128, 128, 255)
    flat = Image.new("RGB", (32, 32), (120, 120, 120))
    flat_n = np.asarray(derive_normal_map(flat, strength=2.0, blur_radius=0.0))
    assert flat_n.shape == (32, 32, 3)
    assert np.allclose(flat_n[..., 0], 128, atol=1)
    assert np.allclose(flat_n[..., 1], 128, atol=1)
    assert np.allclose(flat_n[..., 2], 255, atol=1)

    # Vertical gradient (dark at top -> bright at bottom = top slope of a bump):
    # OpenGL (+Y up) normal points UP (G > 128); DirectX (invert_y=True) points DOWN (G < 128).
    y = np.linspace(20, 235, 32, dtype=np.uint8)[:, None]
    grad = Image.fromarray(np.repeat(np.repeat(y, 32, axis=1)[..., None], 3, axis=-1), mode="RGB")
    n_gl = np.asarray(derive_normal_map(grad, strength=2.0, blur_radius=0.0, invert_y=False))
    n_dx = np.asarray(derive_normal_map(grad, strength=2.0, blur_radius=0.0, invert_y=True))
    assert int(n_gl[16, 16, 1]) > 128
    assert int(n_dx[16, 16, 1]) < 128

    # Raised bright disk bump: verify all 4 cardinal OpenGL normal directions
    yy, xx = np.mgrid[0:32, 0:32]
    bump_mask = (((xx - 16) ** 2 + (yy - 16) ** 2) <= 36).astype(np.uint8) * 220 + 20
    bump_img = Image.fromarray(np.repeat(bump_mask[..., None], 3, axis=-1), mode="RGB")
    n_bump = np.asarray(derive_normal_map(bump_img, strength=2.0, blur_radius=1.0, invert_y=False))
    assert int(n_bump[16, 10, 0]) < 128  # left slope points -X
    assert int(n_bump[16, 22, 0]) > 128  # right slope points +X
    assert int(n_bump[10, 16, 1]) > 128  # top slope points +Y (OpenGL up)
    assert int(n_bump[22, 16, 1]) < 128  # bottom slope points -Y (OpenGL down)

    # White-background leaf cutout
    leaf_arr = np.full((32, 32, 3), 255, dtype=np.uint8)
    leaf_arr[8:24, 8:24] = (60, 130, 50)
    leaf_img = Image.fromarray(leaf_arr, mode="RGB")
    alpha = extract_alpha_cutout(leaf_img, bg_threshold=240.0, feather=12.0)
    alpha_arr = np.asarray(alpha)
    assert alpha.mode == "L"
    assert int(alpha_arr[0, 0]) == 0
    assert int(alpha_arr[16, 16]) == 255

    # derive_texture_set + CLI flags --normal and --alpha-cutout
    albedo_path = tmp_path / "sycamore_leaf_albedo.png"
    leaf_img.save(albedo_path)
    out_dir = tmp_path / "derived"
    paths = derive_texture_set(
        albedo_path,
        out_dir,
        derive_normal=True,
        derive_alpha_cutout=True,
    )
    assert paths.normal_path == out_dir / "sycamore_leaf_normal.png"
    assert paths.alpha_path == out_dir / "sycamore_leaf_alpha.png"
    assert paths.normal_path.is_file()
    assert paths.alpha_path.is_file()

    cli_dir = tmp_path / "cli_derived"
    assert (
        tex_main(
            ["derive", str(albedo_path), "--out-dir", str(cli_dir), "--normal", "--alpha-cutout"]
        )
        == 0
    )
    assert (cli_dir / "sycamore_leaf_normal.png").is_file()
    assert (cli_dir / "sycamore_leaf_alpha.png").is_file()


def test_clay_turntable_top_view_and_bbox_scaled_lights() -> None:
    views = clay_turntable.compute_turntable_camera_views(
        (-1.0, -0.5, 0.0), (1.0, 0.5, 2.0), include_top=True
    )
    assert "top" in views
    assert views["top"]["type"] == "ORTHO"
    assert views["top"]["ortho_scale"] == views["front"]["ortho_scale"]
    assert views["top"]["location"][2] > views["top"]["target"][2]

    small_lights = clay_turntable.compute_clay_light_specs((-0.1, -0.1, 0.0), (0.1, 0.1, 0.2))
    large_lights = clay_turntable.compute_clay_light_specs((-5.0, -5.0, 0.0), (5.0, 5.0, 10.0))
    assert len(small_lights) == 3
    assert large_lights[0]["energy"] > small_lights[0]["energy"] * 10.0
    assert large_lights[0]["size"] > small_lights[0]["size"] * 5.0


def test_scene_assembler_slot_binding_and_v2_instance_planning(tmp_path: Path) -> None:
    assert scene_assembler.normalize_slot_name("SLOT_WOOD_DESK.001") == "SLOT_WOOD_DESK"
    assert scene_assembler.normalize_slot_name("SLOT_GLASS_CLEAR") == "SLOT_GLASS_CLEAR"

    lib_wood = SimpleNamespace(name="Mat_Wood_Final")
    lib_iron = SimpleNamespace(name="Mat_Iron_Final")
    mesh_obj = SimpleNamespace(
        type="MESH",
        data=SimpleNamespace(
            materials=[
                SimpleNamespace(name="SLOT_WOOD_DESK.002"),
                SimpleNamespace(name="SLOT_UNMAPPED"),
                SimpleNamespace(name="SLOT_METAL_IRON"),
            ]
        ),
    )
    empty_obj = SimpleNamespace(type="EMPTY", data=None)
    counts = scene_assembler.bind_material_library(
        {"SLOT_WOOD_DESK": lib_wood, "SLOT_METAL_IRON": lib_iron},
        objects=[mesh_obj, empty_obj],
    )
    assert counts == {"SLOT_WOOD_DESK": 1, "SLOT_METAL_IRON": 1}
    assert mesh_obj.data.materials[0] is lib_wood
    assert mesh_obj.data.materials[1].name == "SLOT_UNMAPPED"
    assert mesh_obj.data.materials[2] is lib_iron

    # v2 instance planning
    manifest_path = _write_json(tmp_path / "scene_manifest.json", V2_MANIFEST)
    inst_plan = scene_assembler.plan_instances(manifest_path)
    assert len(inst_plan["instances"]) == 1
    assert inst_plan["instances"][0]["asset_id"] == "student_desk"
    assert inst_plan["instances"][0]["collection"] == "02_Hero"
    assert len(inst_plan["override_instances"]) == 1
    assert (
        inst_plan["override_instances"][0]["overrides"]["material_slots"]["SLOT_WOOD_DESK"]
        == "Wood_Dark_Hero"
    )

    # Verify _apply_camera_config enables DOF when present and resets it when omitted
    cam_obj = SimpleNamespace(
        location=(0.0, 0.0, 0.0),
        rotation_euler=(0.0, 0.0, 0.0),
        data=SimpleNamespace(
            type="ORTHO",
            lens=50.0,
            dof=SimpleNamespace(use_dof=True, aperture_fstop=2.8, focus_distance=5.0),
        ),
    )
    scene_assembler._apply_camera_config(
        cam_obj,
        {"lens_mm": 35.0, "location_m": [0.0, -5.0, 1.5], "target_m": [0.0, 0.0, 1.5]},
    )
    assert cam_obj.data.type == "PERSP"
    assert cam_obj.data.lens == 35.0
    assert cam_obj.data.dof.use_dof is False

    # Verify new shader builders and camera/lighting exports exist
    assert hasattr(stylized_shader, "build_uv_handpainted_material")
    assert hasattr(stylized_shader, "build_thin_glass_material")
    assert hasattr(stylized_shader, "build_alpha_foliage_material")
    assert hasattr(scene_assembler, "setup_all_cameras")
    assert hasattr(lighting_env, "setup_nishita_sky")


def test_lighting_env_enable_cycles_gpu_and_cpu_fallback() -> None:
    gpu_dev = SimpleNamespace(type="OPTIX", name="RTX 4090", use=False)
    cpu_dev = SimpleNamespace(type="CPU", name="Intel CPU", use=True)

    class _FakeCyclesPrefs:
        def __init__(self, supported: set[str], devices: list[SimpleNamespace]) -> None:
            self._supported = supported
            self.devices = devices
            self._backend = "NONE"

        @property
        def compute_device_type(self) -> str:
            return self._backend

        @compute_device_type.setter
        def compute_device_type(self, value: str) -> None:
            if value not in self._supported:
                raise TypeError(f"Unsupported backend {value}")
            self._backend = value

        def get_devices(self) -> None:
            return None

    scene_gpu = SimpleNamespace(cycles=SimpleNamespace(device="CPU"))
    prefs_gpu = _FakeCyclesPrefs({"CUDA", "OPTIX"}, [gpu_dev, cpu_dev])
    res_gpu = lighting_env.enable_cycles_gpu(scene_gpu, cycles_prefs=prefs_gpu)
    assert res_gpu["device"] == "GPU"
    assert res_gpu["backend"] == "OPTIX"
    assert scene_gpu.cycles.device == "GPU"
    assert gpu_dev.use is True
    assert cpu_dev.use is False

    # Exact backend matching: if OPTIX is supported as enum but only a CUDA device exists,
    # skip OPTIX and pick CUDA.
    cuda_dev = SimpleNamespace(type="CUDA", name="RTX 3080", use=False)
    scene_cuda = SimpleNamespace(cycles=SimpleNamespace(device="CPU"))
    prefs_cuda = _FakeCyclesPrefs({"OPTIX", "CUDA", "NONE"}, [cuda_dev, cpu_dev])
    res_cuda = lighting_env.enable_cycles_gpu(scene_cuda, cycles_prefs=prefs_cuda)
    assert res_cuda["device"] == "GPU"
    assert res_cuda["backend"] == "CUDA"
    assert cuda_dev.use is True

    # CPU fallback when no GPU devices exist resets compute_device_type to NONE
    scene_cpu = SimpleNamespace(cycles=SimpleNamespace(device="GPU"))
    prefs_cpu = _FakeCyclesPrefs(
        {"CUDA", "NONE"}, [SimpleNamespace(type="CPU", name="CPU", use=True)]
    )
    res_cpu = lighting_env.enable_cycles_gpu(scene_cpu, cycles_prefs=prefs_cpu)
    assert res_cpu["device"] == "CPU"
    assert res_cpu["backend"] is None
    assert scene_cpu.cycles.device == "CPU"
    assert prefs_cpu.compute_device_type == "NONE"
