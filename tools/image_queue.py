"""Cross-scene, pilot-first image generation queue for the render machine.

The pending gpt-image work is thousands of calls spread over three scenes and three job
files each (shot targets, zone plates, asset reference packs). Run file by file, the pilot
cameras' assets would wait days behind everything else. This tool orders them::

    tier 1  shot targets            every camera (user picks one per camera)
    tier 2  pilot zone plates       zones the pilot cameras' assets live in
    tier 3  pilot asset packs       assets the pilot cameras see, largest screen share first
    tier 4  other zone plates
    tier 5  other asset packs

and runs the queue with `batch_image_gen`'s outage guard, so a flaky local gateway pauses
the run instead of failing it. Stop at any time; rerunning resumes (finished images are
on disk / in the SHA-256 cache)::

    uv run python -m tools.image_queue plan --pilot vintage_old_school:Cam_04_ExteriorFacadeWide \\
        --pilot hillside_approach:Cam_01_StairsUp --write qa/image_queue.json
    uv run python -m tools.image_queue status qa/image_queue.json
    uv run python -m tools.image_queue run qa/image_queue.json [--tiers 1-3] [--max-outage-hours 6]

`plan` and `status` never call the image API.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Iterable, Sequence
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SCENES = ("demo_cozy_corner_v4", "vintage_old_school", "hillside_approach")
JOB_FILES = {
    "targets": "refs/target_jobs.json",
    "zones": "refs/zone_plate_jobs.json",
    "assets": "refs/asset_pack_jobs.json",
}
TIER_NAMES = {
    1: "shot targets",
    2: "pilot zone plates",
    3: "pilot asset packs",
    4: "other zone plates",
    5: "other asset packs",
}


def _rel(path: Path) -> str:
    try:
        return path.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return path.as_posix()


def _load_entries(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    return list(data.get("jobs", []) if isinstance(data, dict) else data)


def pilot_asset_shares(
    manifest: dict[str, Any],
    probe: dict[str, Any] | None,
    camera_id: str,
    *,
    min_share: float = 0.0,
) -> dict[str, float]:
    """Assets a pilot camera needs, with their screen share (0 for spec-only ones).

    Sources: the camera's clay probe (visible assets), its shot_spec element assets, and the
    split-out sub-assets (``split_of``) of anything in that set. Probe assets covering less
    than ``min_share`` of the frame are left out (shot_spec assets always stay in).
    """
    shares: dict[str, float] = {}
    for aid, rec in ((probe or {}).get("assets") or {}).items():
        frac = float(rec.get("visible_fraction", 0.0))
        if frac > 0.0 and frac >= min_share and not aid.startswith("__"):
            shares[aid] = max(shares.get(aid, 0.0), frac)
    cam = next((c for c in manifest.get("cameras") or [] if c.get("id") == camera_id), {})
    for el in (cam.get("shot_spec") or {}).get("elements") or []:
        for aid in el.get("assets") or []:
            shares.setdefault(str(aid), 0.0)
    for asset in manifest.get("assets") or []:
        parent = asset.get("split_of")
        if parent and parent in shares:
            shares.setdefault(str(asset["id"]), shares[parent])
    return shares


def _asset_of(entry: dict[str, Any]) -> str:
    if entry.get("asset"):
        return str(entry["asset"])
    return str(entry.get("id", "")).split("__", 1)[0]


def build_queue(
    scenes: Sequence[tuple[str, dict[str, Any], dict[str, list[dict[str, Any]]]]],
    pilots: dict[str, dict[str, float]],
) -> list[dict[str, Any]]:
    """Ordered segments ``{tier, scene, kind, ids, calls}`` (pure; unit tested).

    ``scenes``: ``(scene_id, manifest, {"targets"|"zones"|"assets": entries})``;
    ``pilots``: scene_id -> asset id -> screen share (merged over that scene's pilot cams).
    """
    segs: dict[tuple[int, str, str], list[tuple[float, int, dict[str, Any]]]] = {}

    def add(tier: int, scene: str, kind: str, order: float, idx: int, e: dict[str, Any]) -> None:
        segs.setdefault((tier, scene, kind), []).append((order, idx, e))

    for scene_id, _manifest, files in scenes:
        shares = pilots.get(scene_id, {})
        pilot_zones = {
            str(e.get("zone"))
            for e in files.get("assets", [])
            if _asset_of(e) in shares and e.get("zone")
        }
        for i, e in enumerate(files.get("targets", [])):
            add(1, scene_id, "targets", 0.0, i, e)
        for i, e in enumerate(files.get("zones", [])):
            add(2 if str(e.get("zone")) in pilot_zones else 4, scene_id, "zones", 0.0, i, e)
        for i, e in enumerate(files.get("assets", [])):
            aid = _asset_of(e)
            if aid in shares:
                add(3, scene_id, "assets", -shares[aid], i, e)
            else:
                add(5, scene_id, "assets", 0.0, i, e)
    scene_order = {s[0]: n for n, s in enumerate(scenes)}
    out: list[dict[str, Any]] = []
    for (tier, scene_id, kind), items in sorted(
        segs.items(), key=lambda kv: (kv[0][0], scene_order[kv[0][1]])
    ):
        items.sort(key=lambda t: (t[0], t[1]))
        out.append(
            {
                "tier": tier,
                "tier_name": TIER_NAMES[tier],
                "scene": scene_id,
                "kind": kind,
                "jobs": f"scenes/{scene_id}/{JOB_FILES[kind]}",
                "ids": [str(e["id"]) for _, _, e in items],
                "calls": sum(int(e.get("variants", 1)) for _, _, e in items),
            }
        )
    return out


def parse_tiers(text: str | None) -> set[int]:
    """``"1-3"`` / ``"1,3,5"`` -> tier numbers; None = all."""
    if not text:
        return set(TIER_NAMES)
    tiers: set[int] = set()
    for part in str(text).split(","):
        part = part.strip()
        if "-" in part:
            lo, hi = (int(v) for v in part.split("-", 1))
            tiers.update(range(lo, hi + 1))
        elif part:
            tiers.add(int(part))
    bad = tiers - set(TIER_NAMES)
    if bad:
        raise ValueError(f"unknown tiers {sorted(bad)}; valid 1-5")
    return tiers


def _plan(args: argparse.Namespace) -> int:
    pilots_by_scene: dict[str, dict[str, float]] = {}
    for spec in args.pilot:
        scene_id, _, cam = spec.partition(":")
        mpath = ROOT / "scenes" / scene_id / "scene_manifest.json"
        manifest = json.loads(mpath.read_text(encoding="utf-8"))
        probe_path = mpath.parent / "refs" / "_layout" / f"{cam}.probe.json"
        probe = json.loads(probe_path.read_text(encoding="utf-8")) if probe_path.is_file() else None
        if probe is None:
            print(f"[WARN] no clay probe for {spec}; using shot_spec assets only", file=sys.stderr)
        shares = pilot_asset_shares(manifest, probe, cam, min_share=args.min_share)
        merged = pilots_by_scene.setdefault(scene_id, {})
        for aid, v in shares.items():
            merged[aid] = max(merged.get(aid, 0.0), v)
    scenes = []
    for scene_id in args.scenes or DEFAULT_SCENES:
        mpath = ROOT / "scenes" / scene_id / "scene_manifest.json"
        manifest = json.loads(mpath.read_text(encoding="utf-8"))
        files = {k: _load_entries(mpath.parent / rel) for k, rel in JOB_FILES.items()}
        for k, rel in JOB_FILES.items():
            if not files[k]:
                print(f"[WARN] {scene_id}: {rel} missing or empty", file=sys.stderr)
        scenes.append((scene_id, manifest, files))
    segments = build_queue(scenes, pilots_by_scene)
    queue = {
        "version": 1,
        "pilots": list(args.pilot),
        "segments": segments,
        "total_calls": sum(s["calls"] for s in segments),
    }
    for tier in sorted(TIER_NAMES):
        segs = [s for s in segments if s["tier"] == tier]
        jobs = sum(len(s["ids"]) for s in segs)
        calls = sum(s["calls"] for s in segs)
        print(f"[QUEUE] tier {tier} {TIER_NAMES[tier]:<18} jobs={jobs:<5} image calls<={calls}")
    print(f"[QUEUE] total image calls <= {queue['total_calls']}")
    if args.write:
        out = Path(args.write)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(queue, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"[OK] wrote {_rel(out)}")
    return 0


def _segment_jobs(seg: dict[str, Any]) -> list[Any]:
    from tools.batch_image_gen import base_job_id, load_batch_jobs

    wanted = set(seg["ids"])
    order = {jid: n for n, jid in enumerate(seg["ids"])}
    jobs = [j for j in load_batch_jobs(ROOT / seg["jobs"]) if base_job_id(j.job_id) in wanted]
    jobs.sort(key=lambda j: (order[base_job_id(j.job_id)], j.job_id))
    return jobs


def _iter_segments(queue: dict[str, Any], tiers: set[int]) -> Iterable[dict[str, Any]]:
    return (s for s in queue["segments"] if int(s["tier"]) in tiers)


def _status(args: argparse.Namespace) -> int:
    queue = json.loads(Path(args.queue).read_text(encoding="utf-8"))
    tiers = parse_tiers(args.tiers)
    grand_have = grand_all = 0
    for seg in _iter_segments(queue, tiers):
        jobs = _segment_jobs(seg)
        have = sum(1 for j in jobs if j.output_path.is_file())
        grand_have += have
        grand_all += len(jobs)
        print(
            f"[STATUS] tier {seg['tier']} {seg['scene']:<20} {seg['kind']:<8} "
            f"{have}/{len(jobs)} on disk"
        )
    print(f"[STATUS] total {grand_have}/{grand_all} on disk")
    return 0


def _run(args: argparse.Namespace) -> int:
    from tools.batch_image_gen import (
        EXIT_SERVICE_DOWN,
        OutageGuard,
        resolve_safe_workers,
        run_batch_jobs,
    )
    from tools.image_gen import load_config, validate_api_key

    try:
        validate_api_key(load_config().api_key)  # missing key: stop now, not once per job
    except Exception as exc:  # noqa: BLE001
        print(f"[ERROR] image API config: {exc}", file=sys.stderr)
        return 1
    queue = json.loads(Path(args.queue).read_text(encoding="utf-8"))
    tiers = parse_tiers(args.tiers)
    guard = (
        OutageGuard(args.max_outage_hours * 3600.0, log=lambda m: print(m, file=sys.stderr))
        if args.max_outage_hours > 0
        else None
    )
    workers = resolve_safe_workers(args.workers)
    failed_ids: list[str] = []
    for seg in _iter_segments(queue, tiers):
        jobs = _segment_jobs(seg)
        missing = sorted({str(r) for j in jobs for r in j.ref_images if not r.is_file()})
        if missing:
            print(
                f"[SKIP] tier {seg['tier']} {seg['scene']} {seg['kind']}: anchor images not on "
                f"disk: {', '.join(_rel(Path(m)) for m in missing[:4])}",
                file=sys.stderr,
            )
            continue
        todo = [j for j in jobs if not j.output_path.is_file()]
        label = f"tier {seg['tier']} {seg['scene']} {seg['kind']}"
        print(f"[RUN] {label}: {len(todo)} to draw ({len(jobs) - len(todo)} on disk)")
        if not todo:
            continue

        def _progress(done: int, total: int, outcome: Any, _label: str = label) -> None:
            tag = outcome.status.upper()
            line = f"[{_label} {done}/{total}] [{tag}] {outcome.job_id}"
            if outcome.status == "failed":
                print(f"{line}: {outcome.error}", file=sys.stderr)
            else:
                print(line)

        summary = run_batch_jobs(todo, workers=workers, progress_cb=_progress, outage_guard=guard)
        failed_ids += [o.job_id for o in summary.outcomes if o.status == "failed"]
        print(
            f"[SEGMENT] {label}: generated={summary.generated} cached={summary.cached} "
            f"failed={summary.failed} skipped={summary.skipped}"
        )
        if summary.service_down:
            print(f"[SERVICE DOWN] {summary.service_down}; rerun the same command to resume")
            return EXIT_SERVICE_DOWN
    if failed_ids:
        print(f"[FAILED JOBS] {', '.join(failed_ids)}", file=sys.stderr)
        return 1
    print("[DONE] queue finished")
    return 0


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="python -m tools.image_queue", description=__doc__.split("\n")[0]
    )
    sub = p.add_subparsers(dest="command", required=True)
    pp = sub.add_parser("plan", help="Order all scenes' job files pilot-first (no API calls).")
    pp.add_argument("--pilot", action="append", default=[], metavar="SCENE:CAMERA")
    pp.add_argument(
        "--scenes", nargs="*", default=None, help=f"Default: {' '.join(DEFAULT_SCENES)}"
    )
    pp.add_argument("--write", default=None, metavar="QUEUE_JSON")
    pp.add_argument(
        "--min-share",
        type=float,
        default=0.001,
        help="Pilot assets must cover at least this share of the frame (default 0.1%%).",
    )
    ps = sub.add_parser("status", help="How much of each tier is on disk (no API calls).")
    ps.add_argument("queue")
    ps.add_argument("--tiers", default=None, help='e.g. "1-3" or "1,3"; default all')
    pr = sub.add_parser("run", help="Draw the queue in order, pausing through gateway outages.")
    pr.add_argument("queue")
    pr.add_argument("--tiers", default=None, help='e.g. "1-3"; default all')
    pr.add_argument("--workers", type=int, default=None)
    pr.add_argument("--max-outage-hours", type=float, default=6.0)
    return p


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    if args.command == "plan":
        return _plan(args)
    if args.command == "status":
        return _status(args)
    return _run(args)


if __name__ == "__main__":
    raise SystemExit(main())
