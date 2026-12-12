"""Outage-tolerant batch runs, gateway probe and the pilot-first image queue (no API calls)."""

from __future__ import annotations

import base64
import io
import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from PIL import Image

from tools.batch_image_gen import (
    EXIT_SERVICE_DOWN,
    BatchJob,
    OutageGuard,
    ServiceDownError,
    base_job_id,
    filter_jobs,
    probe_service,
    run_batch_jobs,
)
from tools.image_gen import ImageGenConfig
from tools.image_queue import build_queue, parse_tiers, pilot_asset_shares

ROOT = Path(__file__).resolve().parents[1]
CFG = ImageGenConfig(api_key="sk-test-not-real", max_retries=1)


def _png() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (8, 8), (90, 90, 90)).save(buf, format="PNG")
    return buf.getvalue()


class _StatusError(Exception):
    def __init__(self, status_code: int, message: str) -> None:
        super().__init__(message)
        self.status_code = status_code


class _FlakyImages:
    """Fails with the queued errors first, then returns an image."""

    def __init__(self, errors: list[Exception]) -> None:
        self.errors = list(errors)
        self.calls = 0

    def generate(self, **_: object) -> SimpleNamespace:
        self.calls += 1
        if self.errors:
            raise self.errors.pop(0)
        return SimpleNamespace(data=[SimpleNamespace(b64_json=base64.b64encode(_png()).decode())])


class _Clock:
    def __init__(self) -> None:
        self.t = 0.0
        self.slept: list[float] = []

    def __call__(self) -> float:
        return self.t

    def sleep(self, s: float) -> None:
        self.slept.append(s)
        self.t += s


def _job(tmp: Path, jid: str) -> BatchJob:
    return BatchJob(job_id=jid, mode="generate", prompt=f"p {jid}", output_path=tmp / f"{jid}.png")


# ----------------------------------------------------------------------- outage guard


def test_guard_backs_off_and_raises_after_budget() -> None:
    clk = _Clock()
    g = OutageGuard(1000.0, cooldowns_s=(60, 120, 300), sleep_fn=clk.sleep, clock=clk)
    assert g.wait("a", "503") == 60
    assert g.wait("a", "503") == 120
    assert g.wait("a", "503") == 300
    assert g.wait("a", "503") == 300  # last cooldown repeats
    assert g.wait("a", "503") == pytest.approx(220)  # clipped to what is left of the budget
    with pytest.raises(ServiceDownError):
        g.wait("a", "503")
    assert g.outages == 1


def test_guard_success_resets_the_outage_clock() -> None:
    clk = _Clock()
    g = OutageGuard(200.0, cooldowns_s=(150,), sleep_fn=clk.sleep, clock=clk)
    g.wait("a", "503")
    g.record_success()
    assert g.wait("b", "503") == 150  # a fresh outage, not 50 s left of the old one
    assert g.outages == 2
    with pytest.raises(ValueError):
        OutageGuard(-1)


def test_batch_rides_out_a_503_streak(tmp_path: Path) -> None:
    clk = _Clock()
    images = _FlakyImages([_StatusError(503, "image tool error")] * 4)
    client = SimpleNamespace(images=images)
    guard = OutageGuard(3600, cooldowns_s=(60,), sleep_fn=clk.sleep, clock=clk)
    s = run_batch_jobs(
        [_job(tmp_path, "a"), _job(tmp_path, "b")],
        workers=1,
        client=client,
        config=CFG,
        outage_guard=guard,
    )
    assert (s.generated, s.failed, s.skipped) == (2, 0, 0)
    assert s.service_down is None
    assert clk.slept == [60, 60, 60, 60]
    assert (tmp_path / "a.png").is_file() and (tmp_path / "b.png").is_file()


def test_batch_stops_cleanly_when_service_stays_down(tmp_path: Path) -> None:
    clk = _Clock()
    images = _FlakyImages([_StatusError(503, "image tool error")] * 100)
    guard = OutageGuard(300, cooldowns_s=(60,), sleep_fn=clk.sleep, clock=clk)
    jobs = [_job(tmp_path, n) for n in ("a", "b", "c")]
    s = run_batch_jobs(
        jobs, workers=1, client=SimpleNamespace(images=images), config=CFG, outage_guard=guard
    )
    assert s.service_down and "budget" in s.service_down
    assert s.failed == 0 and s.skipped == 3  # nothing is marked failed: a rerun resumes
    assert sum(clk.slept) <= 300


def test_caller_errors_still_fail_fast_without_waiting(tmp_path: Path) -> None:
    clk = _Clock()
    images = _FlakyImages([_StatusError(400, "bad request")])
    guard = OutageGuard(3600, sleep_fn=clk.sleep, clock=clk)
    s = run_batch_jobs(
        [_job(tmp_path, "a"), _job(tmp_path, "b")],
        workers=1,
        client=SimpleNamespace(images=images),
        config=CFG,
        outage_guard=guard,
    )
    assert (s.failed, s.generated) == (1, 1)
    assert clk.slept == []
    failed = next(o for o in s.outcomes if o.status == "failed")
    assert failed.transient is False


def test_without_guard_old_behaviour_marks_failed(tmp_path: Path) -> None:
    images = _FlakyImages([_StatusError(503, "x")])
    s = run_batch_jobs(
        [_job(tmp_path, "a")], workers=1, client=SimpleNamespace(images=images), config=CFG
    )
    assert s.failed == 1 and s.outcomes[0].transient is True


# ----------------------------------------------------------------------- probe + filters


def test_probe_reports_ok_and_transient_failures(tmp_path: Path) -> None:
    ok = probe_service(
        out=tmp_path / "p.png", client=SimpleNamespace(images=_FlakyImages([])), config=CFG
    )
    assert ok["ok"] and (tmp_path / "p.png").is_file()
    down = probe_service(
        out=tmp_path / "q.png",
        client=SimpleNamespace(images=_FlakyImages([_StatusError(503, "tool error")])),
        config=CFG,
    )
    assert not down["ok"] and down["transient"]
    bad = probe_service(
        out=tmp_path / "r.png",
        client=SimpleNamespace(images=_FlakyImages([_StatusError(401, "auth")])),
        config=CFG,
    )
    assert not bad["ok"] and not bad["transient"]
    assert EXIT_SERVICE_DOWN == 3


def test_base_job_id_and_only_filter(tmp_path: Path) -> None:
    assert base_job_id("ext_pier__material_board__v3") == "ext_pier__material_board"
    assert base_job_id("Cam_01__t1") == "Cam_01__t1"
    jobs = [_job(tmp_path, n) for n in ("ext_pier__a__v1", "ext_pier__a__v2", "tree__b__v1")]
    assert [j.job_id for j in filter_jobs(jobs, ["ext_pier__*"])] == [
        "ext_pier__a__v1",
        "ext_pier__a__v2",
    ]
    assert len(filter_jobs(jobs, [])) == 3


# ----------------------------------------------------------------------- queue


def test_pilot_asset_shares_merges_probe_spec_and_split_parts() -> None:
    manifest = {
        "cameras": [
            {
                "id": "Cam",
                "shot_spec": {"elements": [{"id": "e", "priority": "P0", "assets": ["gate"]}]},
            }
        ],
        "assets": [
            {"id": "facade"},
            {"id": "facade_window_unit", "split_of": "facade"},
            {"id": "other_part", "split_of": "far_town"},
        ],
    }
    probe = {
        "assets": {
            "facade": {"visible_fraction": 0.2},
            "pebble": {"visible_fraction": 0.0004},
            "__unmapped__": {"visible_fraction": 0.1},
            "far_town": {"visible_fraction": 0.0},
        }
    }
    shares = pilot_asset_shares(manifest, probe, "Cam", min_share=0.001)
    assert shares == {"facade": 0.2, "gate": 0.0, "facade_window_unit": 0.2}


def test_build_queue_orders_targets_then_pilots_then_rest() -> None:
    files = {
        "targets": [{"id": "Cam_01__t1", "variants": 6}],
        "zones": [
            {"id": "zone__z1__mood", "zone": "z1", "variants": 4},
            {"id": "zone__z2__mood", "zone": "z2", "variants": 4},
        ],
        "assets": [
            {"id": "small__color", "asset": "small", "zone": "z1", "variants": 4},
            {"id": "far__color", "asset": "far", "zone": "z2", "variants": 4},
            {"id": "big__color", "asset": "big", "zone": "z1", "variants": 4},
        ],
    }
    segs = build_queue([("s", {}, files)], {"s": {"big": 0.3, "small": 0.01}})
    assert [(g["tier"], g["kind"]) for g in segs] == [
        (1, "targets"),
        (2, "zones"),
        (3, "assets"),
        (4, "zones"),
        (5, "assets"),
    ]
    assert segs[1]["ids"] == ["zone__z1__mood"]
    assert segs[2]["ids"] == ["big__color", "small__color"]  # largest share first
    assert segs[4]["ids"] == ["far__color"]
    assert segs[0]["calls"] == 6 and segs[2]["calls"] == 8
    assert segs[0]["jobs"] == "scenes/s/refs/target_jobs.json"


def test_build_queue_keeps_scene_order_inside_a_tier() -> None:
    a = {"targets": [{"id": "A__t1"}], "zones": [], "assets": []}
    b = {"targets": [{"id": "B__t1"}], "zones": [], "assets": []}
    segs = build_queue([("first", {}, a), ("second", {}, b)], {})
    assert [g["scene"] for g in segs] == ["first", "second"]


def test_parse_tiers() -> None:
    assert parse_tiers(None) == {1, 2, 3, 4, 5}
    assert parse_tiers("1-3") == {1, 2, 3}
    assert parse_tiers("1,5") == {1, 5}
    with pytest.raises(ValueError):
        parse_tiers("0-2")


def test_plan_on_real_scenes_puts_pilot_assets_in_tier_3(tmp_path: Path) -> None:
    from tools.image_queue import main

    out = tmp_path / "q.json"
    assert (
        main(
            [
                "plan",
                "--pilot",
                "vintage_old_school:Cam_04_ExteriorFacadeWide",
                "--write",
                str(out),
            ]
        )
        == 0
    )
    q = json.loads(out.read_text(encoding="utf-8"))
    tier3 = [s for s in q["segments"] if s["tier"] == 3]
    assert tier3 and tier3[0]["scene"] == "vintage_old_school"
    ids = tier3[0]["ids"]
    assert any(i.startswith("ext_window_green_casement__") for i in ids)
    assert any(i.startswith("tree_sycamore_hero_a__") for i in ids)
    assert sum(s["calls"] for s in q["segments"] if s["tier"] == 1) > 0


def test_queue_run_stops_up_front_without_api_key(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    from tools import image_queue

    monkeypatch.setenv("IMAGE_GEN_IGNORE_DOTENV", "1")
    monkeypatch.setenv("OPENAI_API_KEY", "")
    q = tmp_path / "q.json"
    q.write_text(json.dumps({"segments": [{"tier": 1, "jobs": "nope.json", "ids": ["x"]}]}))
    assert image_queue.main(["run", str(q)]) == 1
    assert "OPENAI_API_KEY" in capsys.readouterr().err
