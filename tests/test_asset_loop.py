"""D4 asset loop: turnaround split, per-view silhouette scoring, parts check, fixes, ledger."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
from PIL import Image, ImageDraw

from blender_lib.asset_parts import dims_match, part_bboxes
from tools import asset_loop as al

BG = (136, 136, 136)


def _house(size=256, roof=True, porch=False) -> Image.Image:
    """Clay-grey house silhouette on a plain grey background."""
    im = Image.new("RGB", (size, size), BG)
    d = ImageDraw.Draw(im)
    d.rectangle((60, 120, 196, 230), fill=(205, 205, 205))
    if roof:
        d.polygon([(50, 122), (128, 50), (206, 122)], fill=(200, 200, 200))
    if porch:
        d.rectangle((196, 180, 236, 230), fill=(205, 205, 205))
    return im


def _rgba(im: Image.Image) -> Image.Image:
    """Render-like RGBA: background transparent."""
    rgba = im.convert("RGBA")
    px = rgba.load()
    for y in range(rgba.height):
        for x in range(rgba.width):
            if px[x, y][:3] == BG:
                px[x, y] = (0, 0, 0, 0)
    return rgba


def _sheet(panels: list[Image.Image], strip: bool = False) -> Image.Image:
    s = panels[0].width
    if strip:
        out = Image.new("RGB", (4 * s, s), BG)
        for i, p in enumerate(panels):
            out.paste(p, (i * s, 0))
    else:
        out = Image.new("RGB", (2 * s, 2 * s), BG)
        for i, p in enumerate(panels):
            out.paste(p, ((i % 2) * s, (i // 2) * s))
    return out


# ------------------------------------------------------------------ split / score


@pytest.mark.parametrize("strip", [False, True])
def test_split_turnaround_returns_the_four_panels_in_order(strip: bool) -> None:
    panels = [_house(), _house(roof=False), _house(porch=True), _house()]
    out = al.split_turnaround(_sheet(panels, strip=strip))
    assert list(out) == list(al.VIEWS)
    side = out["side"]
    assert al.score_view(side, _rgba(_house(roof=False)))["iou"] > 0.95
    assert al.score_view(out["back"], _rgba(_house(porch=True)))["iou"] > 0.95


def test_missing_roof_is_located_at_the_top_and_becomes_a_fix() -> None:
    ref, model = _house(), _rgba(_house(roof=False))
    s = al.score_view(ref, model)
    assert s["iou"] < 0.8
    assert max(s["missing_at"], key=s["missing_at"].get) == "top"
    report = {
        "asset": "a",
        "views": {"front": s},
        "proportions": [],
        "parts": {"rows": []},
        "issues": [],
    }
    fixes = al.fix_list(report)
    assert fixes and fixes[0]["metric"] == "silhouette_iou" and fixes[0]["view"] == "front"
    assert fixes[0]["direction"].startswith("add mass at the top")
    assert set(fixes[0]) == {"target", "metric", "view", "direction", "amount", "hint", "severity"}


def test_extra_mass_is_flagged_for_removal() -> None:
    s = al.score_view(_house(), _rgba(_house(porch=True)))
    assert s["extra_share"] > 0.01
    fixes = al.fix_list(
        {"asset": "a", "views": {"side": s}, "proportions": [], "parts": {}, "issues": []}
    )
    assert any(f["direction"].startswith("remove mass") for f in fixes) or s["iou"] >= al.IOU_PASS


def test_three_quarter_view_is_advisory() -> None:
    bad = al.score_view(_house(), _rgba(_house(roof=False)))
    good = al.score_view(_house(), _rgba(_house()))
    rep = {
        "views": {"front": good, "side": good, "back": good, "three_quarter": bad},
        "parts": {"ratio": None},
        "issues": [],
    }
    assert al.verdict(rep)["passed"] is True
    rep["views"]["side"] = bad
    assert al.verdict(rep)["passed"] is False


def test_proportions_compare_reference_and_model_with_the_manifest() -> None:
    views = {"front": {"ref_aspect": 1.0, "model_aspect": 1.5}}
    rows = al.proportion_checks(views, {"width_x": 2.0, "depth_y": 1.0, "height_z": 2.0})
    assert rows == [
        {
            "view": "front",
            "manifest": 1.0,
            "ref": 1.0,
            "ref_off": 0.0,
            "model": 1.5,
            "model_off": 0.5,
        }
    ]
    fixes = al.fix_list({"asset": "a", "views": {}, "proportions": rows, "parts": {}, "issues": []})
    assert fixes[0]["metric"] == "model_aspect" and "narrow" in fixes[0]["direction"]


# ------------------------------------------------------------------ parts


def _box(x0, y0, z0, x1, y1, z1, off):
    v = [(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]
    f = [[0, 1, 3, 2], [4, 6, 7, 5], [0, 4, 5, 1], [2, 3, 7, 6], [0, 2, 6, 4], [1, 5, 7, 3]]
    return v, [[i + off for i in face] for face in f]


def test_part_bboxes_and_orientation_free_dims_match() -> None:
    v1, f1 = _box(0, 0, 0, 1.2, 0.05, 0.8, 0)
    v2, f2 = _box(2, 0, 0, 2.03, 0.03, 0.9, 8)
    parts = part_bboxes(v1 + v2, f1 + f2)
    assert sorted(p["dims"] for p in parts) == [[0.03, 0.03, 0.9], [1.2, 0.05, 0.8]]
    assert dims_match([0.8, 1.2, 0.05], [1.2, 0.05, 0.8])
    assert dims_match([0.004, 1.0, 1.0], [0.012, 1.1, 0.95])  # thin axis: absolute tolerance
    assert not dims_match([0.5, 0.5, 0.5], [0.5, 0.5, 1.0])


def test_parts_check_statuses() -> None:
    parts = [{"dims": [1.2, 0.05, 0.8]}, {"dims": [0.03, 0.03, 0.9]}, {"dims": [0.03, 0.03, 0.9]}]
    bd = {
        "parts": [
            {"name": "door panel", "dims_m": [1.2, 0.8, 0.05]},
            {"name": "baluster", "dims_m": [0.03, 0.03, 0.9], "count": 4},
            {"name": "hinge"},
            {"name": "window unit", "asset_id": "x_window_unit"},
        ],
        "must_have": ["6-pane sash"],
    }
    res = al.parts_check(bd, parts)
    status = {r["name"]: r["status"] for r in res["rows"]}
    assert status == {
        "door panel": "ok",
        "baluster": "missing",
        "hinge": "unverified",
        "window unit": "own_asset",
    }
    assert res["checkable"] == 2 and res["ok"] == 1 and res["ratio"] == 0.5
    assert res["must_have"] == ["6-pane sash"]
    fixes = al.fix_list({"asset": "a", "views": {}, "proportions": [], "parts": res, "issues": []})
    assert fixes[0]["target"] == "a:baluster" and fixes[0]["amount"].startswith("2/4")


# ------------------------------------------------------------------ end to end + ledger


def _iter_dir(tmp: Path, roof: bool, issues=()) -> Path:
    d = tmp / f"iter_{'roof' if roof else 'flat'}"
    d.mkdir()
    for view in al.VIEWS:
        _rgba(_house(roof=roof)).save(d / f"clay_{view}.png")
    (d / "measure.json").write_text(
        json.dumps(
            {"status": "ok", "issues": list(issues), "parts": [], "bbox": {"dims": [1, 1, 1]}}
        )
    )
    return d


def test_score_iteration_end_to_end(tmp_path: Path) -> None:
    sheet = tmp_path / "clay_turnaround__t1.png"
    _sheet([_house()] * 4).save(sheet)
    asset = {"id": "house", "dimensions_m": {"width_x": 1.0, "depth_y": 1.0, "height_z": 1.0}}
    good = al.score_iteration(asset, _iter_dir(tmp_path, True), sheet)
    assert good["verdict"]["passed"], good["fixes"]
    assert (tmp_path / "iter_roof" / "overlay_front.png").is_file()
    bad = al.score_iteration(
        asset, _iter_dir(tmp_path, False, ["DETAIL_THIN_BEVEL[house]: x"]), sheet
    )
    v = bad["verdict"]
    assert not v["passed"] and not v["iou_ok"] and not v["detail_ok"]
    assert {f["metric"] for f in bad["fixes"]} >= {"silhouette_iou", "DETAIL_THIN_BEVEL"}


def test_no_reference_never_passes(tmp_path: Path) -> None:
    asset = {"id": "house"}
    rep = al.score_iteration(asset, _iter_dir(tmp_path, True), None)
    assert rep["verdict"] == {
        "passed": False,
        "target": "none",
        "has_refs": False,
        "iou_ok": False,
        "parts_ok": True,
        "features_ok": True,
        "detail_ok": True,
        "mean_ortho_iou": None,
        "features": None,
    }


def test_ledger_flags_regression_and_names_the_best_iteration(tmp_path: Path) -> None:
    def rep(iou: float) -> dict:
        views = {v: {"iou": iou} for v in al.ORTHO_VIEWS}
        r = {"asset": "house", "views": views, "parts": {"ratio": None}, "issues": []}
        r["verdict"] = al.verdict(r)
        r["fixes"] = []
        return r

    e1 = al.append_ledger(tmp_path, rep(0.70), "first", 1)
    e2 = al.append_ledger(tmp_path, rep(0.78), "roof added", 2)
    e3 = al.append_ledger(tmp_path, rep(0.71), "broke it", 3)
    assert e1["regression"] is None and e2["regression"] is None
    assert e3["regression"].startswith("REGRESSED") and "iter 2" in e3["regression"]
    lines = al.read_ledger(al.ledger_path(tmp_path, "house"))
    assert [h["iter"] for h in lines] == [1, 2, 3]
    text = al.ledger_path(tmp_path, "house").read_text()
    assert str(Path.home()) not in text  # committed: no machine paths


def test_picked_turnaround_takes_the_latest_version(tmp_path: Path) -> None:
    folder = tmp_path / "refs" / "assets" / "a"
    folder.mkdir(parents=True)
    for name in (
        "clay_turnaround__t1.png",
        "clay_turnaround__t3.png",
        "clay_turnaround__t2__v1.png",
    ):
        (folder / name).write_bytes(b"")
    assert al.picked_turnaround(tmp_path, "a").name == "clay_turnaround__t3.png"
    assert al.picked_turnaround(tmp_path, "b") is None


def test_queue_puts_split_parts_first_then_tier() -> None:
    manifest = {
        "assets": [
            {"id": "mid_prop", "tier": "mid", "source": "bpy_script"},
            {"id": "hero_prop", "tier": "hero", "source": "bpy_script"},
            {"id": "shop_roof", "tier": "mid", "source": "bpy_script", "split_of": "shop"},
            {"id": "card", "tier": "hero", "source": "image_card"},
        ]
    }
    rows = al.loop_queue(manifest, Path("/nonexistent"))
    assert [r["id"] for r in rows] == ["shop_roof", "hero_prop", "mid_prop"]


def test_bevel_hotspots_point_at_the_crisp_part() -> None:
    from blender_lib.asset_parts import bevel_hotspots
    from blender_lib.craft_kit import loft_mesh, rounded_box_rings

    axes = ((1, 0, 0), (0, 1, 0), (0, 0, 1))
    soft_v, soft_f = loft_mesh(rounded_box_rings((0, 0, 0.5), axes, (0.6, 0.6, 0.6), radius=0.02))
    hard_v, hard_f = _box(1.0, -0.3, 0.2, 1.6, 0.3, 0.8, len(soft_v))
    verts, faces = soft_v + hard_v, soft_f + hard_f
    rows = bevel_hotspots(verts, faces, ["SLOT_WOOD"] * len(faces), 0.008)
    assert rows[0]["center"] == [1.3, 0.0, 0.5] and rows[0]["crisp"] == 1.0
    assert rows[-1]["crisp"] < 0.2


# ------------------------------------------------------------------ Blender lookup + output


def _run_args(tmp_path: Path) -> list[str]:
    manifest = tmp_path / "scene_manifest.json"
    manifest.write_text(json.dumps({"assets": [{"id": "lamp"}]}), encoding="utf-8")
    return ["run", str(manifest), "--asset", "lamp"]


def test_run_finds_blender_through_blender_bin_only(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("BLENDER_BIN", sys.executable)
    monkeypatch.setenv("BLENDER", "/old/variable/is/ignored")
    seen = []

    def fake_run(cmd, **kwargs):
        seen.append(cmd[0])
        return al.subprocess.CompletedProcess(cmd, 1, "", "")

    monkeypatch.setattr(al.subprocess, "run", fake_run)
    assert al.main(_run_args(tmp_path)) == 2  # no measure.json: a failed build
    assert seen == [sys.executable]


def test_failed_build_reports_utf8_blender_output(tmp_path: Path, monkeypatch, capsys) -> None:
    """Real child process: UTF-8 text and a stray byte must not break the error report."""
    code = "import sys; sys.stdout.buffer.write('\u6784\u5efa\u5931\u8d25'.encode() + b'\\xff')"
    real_run = al.subprocess.run
    monkeypatch.setenv("BLENDER_BIN", sys.executable)
    monkeypatch.setattr(
        al.subprocess, "run", lambda cmd, **kw: real_run([sys.executable, "-c", code], **kw)
    )
    assert al.main(_run_args(tmp_path)) == 2
    assert "\u6784\u5efa\u5931\u8d25" in capsys.readouterr().err
