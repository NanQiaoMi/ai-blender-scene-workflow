"""asset.blend freshness is decided by content, never by file times (blender_lib/build_stamp.py)."""

from __future__ import annotations

import json
import os
import shutil
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from blender_lib import build_stamp as bs
from blender_lib import scene_assembler as assembler

REPO = Path(__file__).resolve().parents[1]
HILL = REPO / "scenes/hillside_approach/assets"


def _asset(folder: Path, build: str = "def build(): pass\n", blend: bytes = b"MODEL") -> Path:
    folder.mkdir(parents=True)
    (folder / "build.py").write_text(build, encoding="utf-8")
    path = folder / "asset.blend"
    path.write_bytes(blend)
    return path


def _reason(blend: Path) -> str | None:
    return bs.stale_reason(blend.with_name("build.py"), blend)


def _repo(tmp_path: Path, files: dict[str, str]) -> Path:
    for name, text in files.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    return tmp_path


def test_unzipped_old_model_with_a_newer_time_is_still_stale(tmp_path):
    """The migration failure: an old model whose file time says it is the newest file."""
    blend = _asset(tmp_path / "shop")
    os.utime(blend, (4e9, 4e9))
    assert _reason(blend) == "no_build_record"

    bs.write_stamp(blend)
    assert _reason(blend) is None
    blend.with_name("build.py").write_text("def build(): return 1\n", encoding="utf-8")
    os.utime(blend, (4e9, 4e9))
    assert _reason(blend) == "source_changed"


def test_file_times_and_location_do_not_make_a_model_stale(tmp_path):
    blend = _asset(tmp_path / "shop")
    bs.write_stamp(blend)
    os.utime(blend, (1.0, 1.0))
    assert _reason(blend) is None
    copy = shutil.copytree(blend.parent, tmp_path / "elsewhere" / "shop") / "asset.blend"
    assert _reason(copy) is None


def test_model_swapped_in_under_a_valid_record_is_stale(tmp_path):
    blend = _asset(tmp_path / "shop")
    bs.write_stamp(blend)
    blend.write_bytes(b"OTHER")
    assert _reason(blend) == "blend_changed"


def test_unreadable_or_foreign_record_is_stale_and_scriptless_model_is_kept(tmp_path):
    blend = _asset(tmp_path / "shop")
    for text in ("{", "[]", '{"version": 0}'):
        bs.stamp_path(blend).write_text(text, encoding="utf-8")
        assert _reason(blend) == "no_build_record"
    blend.with_name("build.py").unlink()
    assert _reason(blend) is None
    assert bs.write_stamp(blend) is None  # nothing to record without a script
    blend.unlink()
    assert _reason(blend) == "missing_blend"


def test_fingerprint_follows_indirect_and_function_level_imports(tmp_path):
    root = _repo(
        tmp_path,
        {
            "blender_lib/__init__.py": "",
            "blender_lib/a.py": "def f():\n    from blender_lib import b\n",
            "blender_lib/b.py": "from .c import X\n",
            "blender_lib/c.py": "X = 1\n",
            "blender_lib/unused.py": "Y = 1\n",
            "blender_lib/asset_qa.py": "Z = 1\n",
            "scenes/s/assets/x/build.py": (
                "import blender_lib.a\nfrom blender_lib import asset_qa\n"
            ),
        },
    )
    build = root / "scenes/s/assets/x/build.py"
    names = {p.name for p in bs.source_files(build, root)}
    assert names == {"build.py", "a.py", "b.py", "c.py"}

    before = bs.source_fingerprint(build, root)
    for name in ("unused.py", "asset_qa.py"):
        (root / "blender_lib" / name).write_text("CHANGED = True\n", encoding="utf-8")
    assert bs.source_fingerprint(build, root) == before
    # CRLF checkouts of the same commit match.
    (root / "blender_lib/c.py").write_bytes(b"X = 1\r\n")
    assert bs.source_fingerprint(build, root) == before
    (root / "blender_lib/c.py").write_text("X = 22\n", encoding="utf-8")
    assert bs.source_fingerprint(build, root) != before


@pytest.mark.parametrize(
    ("asset", "needs", "skips"),
    [
        ("shop1_roof", {"exterior.py", "porch.py", "craft_kit.py"}, {"nature.py", "approach.py"}),
        ("hill_stairs", {"approach.py", "stonework.py"}, {"exterior.py", "nature.py"}),
        ("land_conifer_1", {"nature.py", "tree_forms.py", "profile_resolution.py"}, set()),
    ],
)
def test_kit_shim_depends_on_its_own_piece_module(asset, needs, skips):
    names = {p.name for p in bs.source_files(HILL / asset / "build.py")}
    assert needs | {"build.py", "harness.py", "pieces.py", "geo_primitives.py"} <= names
    assert not names & (skips | {"asset_qa.py", "detail_metrics.py", "expand.py"})


def test_script_doing_more_than_one_kit_piece_gets_the_full_closure():
    """`part_spec` shims also import town_buildings, so the piece shortcut must not apply."""
    script = next(
        p
        for p in sorted((REPO / "scenes/vintage_old_school/assets").glob("*/build.py"))
        if "import part_spec" in p.read_text(encoding="utf-8")
    )
    names = {p.name for p in bs.source_files(script)}
    assert {"town_buildings.py", "building_parts.py", "streetscape.py", "nature.py"} <= names


def _scene(tmp_path: Path, build: str) -> tuple[Path, Path]:
    manifest = tmp_path / "scene_manifest.json"
    asset = {"id": "shop", "source": "bpy_script"}
    manifest.write_text(json.dumps({"assets": [asset], "camera": {}}), encoding="utf-8")
    return manifest, _asset(tmp_path / "assets" / "shop", build)


def _fake_bpy(monkeypatch, on_save=lambda: None):
    def save(filepath, copy):
        on_save()
        Path(filepath).write_bytes(b"REBUILT")

    wm = SimpleNamespace(save_as_mainfile=save)
    monkeypatch.setitem(sys.modules, "bpy", SimpleNamespace(ops=SimpleNamespace(wm=wm)))
    monkeypatch.setattr(assembler, "_clear_scene_objects", lambda: None)


def test_rebuild_records_the_build_and_keeps_a_hand_edited_model(tmp_path, monkeypatch):
    manifest, blend = _scene(tmp_path, "def build(): pass\n")
    _fake_bpy(monkeypatch)
    assert assembler.rebuild_stale_assets(manifest) == ["shop"]
    assert assembler.rebuild_stale_assets(manifest) == []

    blend.write_bytes(b"HAND EDITED")
    assert assembler.find_stale_assets(manifest)[0]["reason"] == "blend_changed"
    assert assembler.rebuild_stale_assets(manifest) == ["shop"]
    assert blend.read_bytes() == b"REBUILT"
    assert blend.with_name("asset.blend1").read_bytes() == b"HAND EDITED"


def test_source_edited_during_the_build_stays_stale(tmp_path, monkeypatch):
    manifest, blend = _scene(tmp_path, "def build(): pass\n")
    build_py = blend.with_name("build.py")
    _fake_bpy(monkeypatch, lambda: build_py.write_text("def build(): return 2\n"))
    assembler.rebuild_stale_assets(manifest)
    assert assembler.find_stale_assets(manifest)[0]["reason"] == "source_changed"
