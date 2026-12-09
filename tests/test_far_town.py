"""D4/D7 PR4: the distant town cluster rebuilt on ``blender_lib.kits.far_town``.

The old ``context_distant_town_roofs_3d`` was 99% raw boxes and only passed because its tier is
"small". The far-distance kit keeps its 24-block layout but builds real window openings, swept
roofs and modelled fixtures, cheap enough for six placements. Checked offline (``RecordingBMesh``)
against the manifest, the detail budget at the camera tier *and* at mid tier, and a poly ceiling
that keeps it a small share of the 8 GB scene budget.
"""

from __future__ import annotations

import importlib.util
import json
from functools import cache
from pathlib import Path

import pytest

from blender_lib.detail_metrics import evaluate_detail_budget, resolve_detail_budget
from blender_lib.kits import far_town
from blender_lib.screen_budget import effective_tier

REPO = Path(__file__).resolve().parents[1]
SCENE = REPO / "scenes" / "vintage_old_school"
AID = "context_distant_town_roofs_3d"
#: Six placements share the mesh; the asset_qa 8 GB gate allows 1.2M unique polys per scene.
MAX_POLYS = 250_000


@cache
def _manifest() -> dict:
    return json.loads((SCENE / "scene_manifest.json").read_text(encoding="utf-8"))


@cache
def _module():
    spec = importlib.util.spec_from_file_location(
        "far_cluster", SCENE / "assets" / AID / "build.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@cache
def _measured() -> dict:
    from scenes.vintage_old_school.assets._craft_prop import measure_parts

    return measure_parts(_module().PARTS)


def _asset() -> dict:
    return next(a for a in _manifest()["assets"] if a["id"] == AID)


def test_cluster_matches_the_manifest_and_is_bottom_centred() -> None:
    m = _measured()
    dims = _asset()["dimensions_m"]
    assert m["size"] == pytest.approx(
        (dims["width_x"], dims["depth_y"], dims["height_z"]), abs=0.006
    )
    assert m["bottom_center"] == pytest.approx((0.0, 0.0, 0.0), abs=0.01)


@pytest.mark.parametrize("tier", ["camera", "mid"])
def test_cluster_meets_the_detail_budget(tier: str) -> None:
    manifest, asset = _manifest(), _asset()
    t = effective_tier(asset, manifest) if tier == "camera" else tier
    budget = resolve_detail_budget({**asset, "tier": t}, manifest)
    assert evaluate_detail_budget(_measured()["metrics"], budget, label=AID) == []


def test_cluster_is_not_box_world_and_stays_cheap() -> None:
    met = _measured()["metrics"]
    assert met["box_area_ratio"] < 0.05  # the old cluster: 0.99
    assert met["sharp_edge_ratio"] < 0.25  # the old cluster: 0.95
    assert met["polys"] < MAX_POLYS


def test_layout_and_slots_are_the_old_clusters() -> None:
    mod = _module()
    blocks = mod.layout()
    assert len(blocks) == 24
    assert sum(b["wall"] == "render" for b in blocks) == 6  # ~25% stucco
    # lookdev.json assigns by index on this exact order (roof tile 1, glazing 3, ... lit 9)
    rules = json.loads((SCENE / "lookdev.json").read_text(encoding="utf-8"))["assign"]
    idx = {r["index"] for r in rules if r["match"] == AID}
    assert idx == {1, 3, 6, 7, 8, 9}
    assert mod.SLOTS[1] == "SLOT_ROOF_TILE" and mod.SLOTS[3] == "SLOT_CHALKBOARD"
    assert len(mod.SLOTS) == 10


def test_windows_are_real_openings() -> None:
    """Piers + spandrels leave exactly the window holes: wall pieces never cover a window."""
    b = {"x": 0.0, "y": 0.0, "w": 11.1, "d": 8.3, "floors": 3}
    xs = far_town.window_xs(b)
    assert len(xs) == max(3, int(11.1 / 2.6))
    half = far_town.WIN_W / 2
    assert all(xs[k + 1] - xs[k] > 2 * half for k in range(len(xs) - 1))  # holes never merge
    assert -b["w"] / 2 < xs[0] - half and xs[-1] + half < b["w"] / 2  # inside the facade
