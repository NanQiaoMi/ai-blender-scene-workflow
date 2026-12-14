"""Concurrent manifest/job-list `gpt-image` batch runner with SHA-256 cache reuse."""

from __future__ import annotations

import argparse
import json
import re
import sys
import tempfile
import threading
import time
from collections.abc import Callable, Sequence
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from tools.image_gen import (
    ImageGenConfig,
    ImageGenResult,
    _is_loopback_url,
    _is_retryable_error,
    edit_image,
    generate_image,
    load_config,
)

# Exit code when the image service stayed down longer than the outage budget. Nothing was
# marked failed for it: rerunning the same command resumes (finished images hit the cache).
EXIT_SERVICE_DOWN = 3
# Pause schedule (seconds) while the image service keeps failing; the last value repeats.
OUTAGE_COOLDOWNS_S: tuple[float, ...] = (60.0, 120.0, 300.0, 600.0, 900.0)
_VARIANT_SUFFIX_RE = re.compile(r"__v\d+$")


class ServiceDownError(RuntimeError):
    """The image service failed transiently for longer than the outage budget."""


class OutageGuard:
    """Pause-and-retry policy for a flaky image gateway (local proxies answer 503 for minutes).

    A transient failure (429 / 5xx / timeout / network, after `image_gen`'s own quick
    retries) no longer fails the job: the batch sleeps along `cooldowns_s` and retries the
    same job. Once the service has been failing for more than ``max_outage_s`` wall-clock
    seconds, `wait` raises `ServiceDownError` so the run stops cleanly. Any success resets.
    Thread-safe: concurrent workers share one outage clock.
    """

    def __init__(
        self,
        max_outage_s: float,
        *,
        cooldowns_s: Sequence[float] = OUTAGE_COOLDOWNS_S,
        sleep_fn: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
        log: Callable[[str], None] | None = None,
    ) -> None:
        if max_outage_s < 0:
            raise ValueError("max_outage_s must be >= 0")
        self.max_outage_s = float(max_outage_s)
        self.cooldowns_s = tuple(float(c) for c in cooldowns_s) or (60.0,)
        self.sleep_fn = sleep_fn
        self.clock = clock
        self.log = log
        self._lock = threading.Lock()
        self._since: float | None = None
        self._streak = 0
        self.total_waited_s = 0.0
        self.outages = 0

    def record_success(self) -> None:
        with self._lock:
            self._since = None
            self._streak = 0

    def wait(self, job_id: str, error: str) -> float:
        """Sleep before retrying ``job_id``; raise `ServiceDownError` past the budget."""
        with self._lock:
            now = self.clock()
            if self._since is None:
                self._since = now
                self.outages += 1
            down_for = now - self._since
            if down_for >= self.max_outage_s:
                raise ServiceDownError(
                    f"image service failing for {down_for / 60:.0f} min "
                    f"(budget {self.max_outage_s / 60:.0f} min); last error on {job_id}: {error}"
                )
            delay = self.cooldowns_s[min(self._streak, len(self.cooldowns_s) - 1)]
            delay = min(delay, max(1.0, self.max_outage_s - down_for))
            self._streak += 1
        if self.log is not None:
            self.log(
                f"[OUTAGE] {job_id}: {error[:160]} -> pausing {delay:.0f}s "
                f"(down {down_for / 60:.1f} min of {self.max_outage_s / 60:.0f})"
            )
        self.sleep_fn(delay)
        with self._lock:
            self.total_waited_s += delay
        return delay


def base_job_id(job_id: str) -> str:
    """Job-file entry id of a (possibly variant) batch job: ``a__v3`` -> ``a``."""
    return _VARIANT_SUFFIX_RE.sub("", job_id)


def resolve_safe_workers(
    requested_workers: int | None,
    config: ImageGenConfig | None = None,
) -> int:
    """Use single-worker serialization on local loopback proxies to avoid HTTP 503 overload."""
    if requested_workers is not None:
        if requested_workers < 1:
            raise ValueError("`workers` must be >= 1.")
        return requested_workers
    cfg = config or load_config()
    return 1 if _is_loopback_url(cfg.base_url) else 2


@dataclass(frozen=True)
class BatchJob:
    """Single image generation or reference-conditioned edit job."""

    job_id: str
    mode: str  # "generate" | "edit"
    prompt: str
    output_path: Path
    ref_images: tuple[Path, ...] = ()
    size: str | None = None
    quality: str = "high"
    model: str | None = None
    background: str | None = None
    output_format: str | None = None
    mask_path: Path | None = None
    input_fidelity: str | None = None
    force: bool = False


@dataclass(frozen=True)
class BatchJobOutcome:
    """Outcome record for one executed `BatchJob`."""

    job_id: str
    output_path: Path
    status: str  # "cached" | "generated" | "failed" | "skipped"
    result: ImageGenResult | None = None
    error: str | None = None
    # True when the failure was transient (overload / 5xx / network), i.e. worth retrying.
    transient: bool = False


@dataclass(frozen=True)
class BatchRunSummary:
    """Aggregated summary of a concurrent batch image generation run."""

    total: int
    generated: int
    cached: int
    failed: int
    outcomes: tuple[BatchJobOutcome, ...]
    skipped: int = 0  # not attempted because the run stopped on a service outage
    service_down: str | None = None


def _resolve_path(raw: str, base_dir: Path) -> Path:
    p = Path(raw)
    if p.is_absolute():
        return p
    parts = p.parts
    if parts and parts[0].lower() == "scenes":
        cur = base_dir.resolve()
        for parent in (cur, *cur.parents):
            if parent.name.lower() == "scenes":
                return parent.parent / p
    return base_dir / p


MAX_VARIANTS = 12


def variant_path(path: Path, index: int) -> Path:
    """`refs/x.png` -> `refs/x__v3.png`: where candidate ``index`` (1-based) of a job lands."""
    return path.with_name(f"{path.stem}__v{index}{path.suffix}")


def load_batch_jobs(
    jobs_path: Path,
    *,
    default_quality: str = "high",
    default_size: str | None = None,
    default_model: str | None = None,
    default_variants: int | None = None,
) -> list[BatchJob]:
    """Load a JSON batch job list (`[...]` or `{"jobs": [...], "defaults": {...}}`).

    A job with ``variants: N`` (or ``defaults.variants``, or ``default_variants``) > 1 expands
    into N independent candidates ``<id>__v1..vN`` written to ``<out stem>__v1..vN<suffix>``;
    the plain ``out`` path is then never written. Each candidate caches on its own file, so a
    re-run only fills in missing ones and never re-draws an existing candidate.
    """
    raw = json.loads(jobs_path.read_text(encoding="utf-8"))
    defaults: dict[str, Any] = {}
    if isinstance(raw, list):
        items = raw
    elif isinstance(raw, dict) and isinstance(raw.get("jobs"), list):
        items = raw["jobs"]
        if isinstance(raw.get("defaults"), dict):
            defaults = raw["defaults"]
    else:
        raise ValueError(
            f"Batch jobs file must be a JSON array or an object with a `jobs` list: {jobs_path}"
        )

    base_dir = jobs_path.parent
    eff_default_quality = str(defaults.get("quality", default_quality))
    eff_default_size = defaults.get("size", default_size)
    eff_default_model = defaults.get("model", default_model)
    eff_default_bg = defaults.get("background")
    eff_default_fmt = defaults.get("output_format")
    eff_default_fid = defaults.get("input_fidelity")
    eff_default_variants = defaults.get("variants", default_variants)
    eff_default_candidate_suffix = bool(defaults.get("candidate_suffix", False))

    jobs: list[BatchJob] = []
    seen_outputs: set[Path] = set()
    for idx, entry in enumerate(items):
        if not isinstance(entry, dict):
            raise ValueError(f"Job at index {idx} must be a JSON object.")

        out_raw = entry.get("out") or entry.get("output_path")
        if not out_raw or not str(out_raw).strip():
            raise ValueError(f"Job at index {idx} is missing required `out` path.")
        output_path = _resolve_path(str(out_raw), base_dir)
        resolved_out = output_path.resolve()
        if resolved_out in seen_outputs:
            raise ValueError(
                f"Job at index {idx} duplicates output path `{output_path}`; "
                "each batch job must target a unique output file."
            )
        seen_outputs.add(resolved_out)

        prompt = str(entry.get("prompt", "")).strip()
        if not prompt and entry.get("prompt_file"):
            prompt_file = _resolve_path(str(entry["prompt_file"]), base_dir)
            prompt = prompt_file.read_text(encoding="utf-8").strip()
        if not prompt:
            raise ValueError(
                f"Job at index {idx} must specify non-empty `prompt` or `prompt_file`."
            )

        raw_refs = entry.get("refs") or entry.get("ref_images") or []
        if isinstance(raw_refs, str):
            raw_refs = [raw_refs]
        ref_images = tuple(_resolve_path(str(r), base_dir) for r in raw_refs)

        mode = str(entry.get("mode") or ("edit" if ref_images else "generate")).strip().lower()
        if mode not in {"generate", "edit"}:
            raise ValueError(
                f"Job at index {idx} has invalid mode `{mode}` (expected generate|edit)."
            )
        if mode == "edit" and not ref_images:
            raise ValueError(f"Job at index {idx} uses mode `edit` but has no `refs`.")

        raw_mask = entry.get("mask") or entry.get("mask_path")
        mask_path = _resolve_path(str(raw_mask), base_dir) if raw_mask else None
        job_id = str(entry.get("id") or f"{idx + 1:03d}_{output_path.stem}")
        raw_variants = entry.get("variants", eff_default_variants)
        if raw_variants is None:
            raw_variants = 1
        # bool is an int subclass; "3" / 2.5 are typos, not counts.
        if not isinstance(raw_variants, int) or isinstance(raw_variants, bool):
            raise ValueError(f"Job at index {idx} has non-integer `variants`.")
        variants = raw_variants
        if not 1 <= variants <= MAX_VARIANTS:
            raise ValueError(f"Job at index {idx}: `variants` must be 1..{MAX_VARIANTS}.")
        use_suffix = variants > 1 or bool(
            entry.get("candidate_suffix", eff_default_candidate_suffix)
        )
        targets = (
            [(f"{job_id}__v{i}", variant_path(output_path, i)) for i in range(1, variants + 1)]
            if use_suffix
            else [(job_id, output_path)]
        )
        for tid, tpath in targets:
            resolved_t = tpath.resolve()
            if tpath is not output_path and resolved_t in seen_outputs:
                raise ValueError(f"Job at index {idx}: candidate `{tpath}` is another job's out.")
            seen_outputs.add(resolved_t)
            jobs.append(
                BatchJob(
                    job_id=tid,
                    mode=mode,
                    prompt=prompt,
                    output_path=tpath,
                    ref_images=ref_images,
                    size=entry.get("size") or eff_default_size,
                    quality=str(entry.get("quality") or eff_default_quality),
                    model=entry.get("model") or eff_default_model,
                    background=entry.get("background") or eff_default_bg,
                    output_format=entry.get("output_format") or eff_default_fmt,
                    mask_path=mask_path,
                    input_fidelity=entry.get("input_fidelity") or eff_default_fid,
                    force=bool(entry.get("force", False)),
                )
            )
    return jobs


def _execute_single_job(
    job: BatchJob,
    *,
    force_all: bool,
    model_override: str | None,
    quality_override: str | None,
    client: Any | None,
    config: ImageGenConfig | None,
) -> BatchJobOutcome:
    eff_quality = quality_override or job.quality
    eff_model = model_override or job.model
    eff_force = force_all or job.force
    try:
        if job.mode == "generate":
            res = generate_image(
                job.prompt,
                job.output_path,
                size=job.size,
                quality=eff_quality,
                model=eff_model,
                background=job.background,
                output_format=job.output_format,
                force=eff_force,
                client=client,
                config=config,
            )
        else:
            res = edit_image(
                job.prompt,
                job.ref_images,
                job.output_path,
                size=job.size,
                quality=eff_quality,
                model=eff_model,
                background=job.background,
                output_format=job.output_format,
                mask_path=job.mask_path,
                input_fidelity=job.input_fidelity,
                force=eff_force,
                client=client,
                config=config,
            )
        status = "cached" if res.cached else "generated"
        return BatchJobOutcome(
            job_id=job.job_id,
            output_path=job.output_path,
            status=status,
            result=res,
        )
    except Exception as exc:  # noqa: BLE001
        return BatchJobOutcome(
            job_id=job.job_id,
            output_path=job.output_path,
            status="failed",
            error=str(exc),
            transient=_is_retryable_error(exc),
        )


def run_batch_jobs(
    jobs: Sequence[BatchJob],
    *,
    workers: int = 2,
    force: bool = False,
    model: str | None = None,
    quality: str | None = None,
    client: Any | None = None,
    config: ImageGenConfig | None = None,
    progress_cb: Callable[[int, int, BatchJobOutcome], None] | None = None,
    outage_guard: OutageGuard | None = None,
) -> BatchRunSummary:
    """Execute `jobs` concurrently via `ThreadPoolExecutor` with SHA-256 cache reuse.

    With ``outage_guard``, transient failures pause and retry the same job instead of failing
    it; when the outage outlasts the guard's budget the run stops, remaining jobs are
    reported as ``skipped`` and ``summary.service_down`` holds the reason.
    """
    if workers < 1:
        raise ValueError("`workers` must be >= 1.")

    total = len(jobs)
    if total == 0:
        return BatchRunSummary(total=0, generated=0, cached=0, failed=0, outcomes=())

    seen_outputs: set[Path] = set()
    for job in jobs:
        resolved = job.output_path.resolve()
        if resolved in seen_outputs:
            raise ValueError(
                f"Duplicate output path `{job.output_path}` in batch jobs; "
                "concurrent writes to the same file are not allowed."
            )
        seen_outputs.add(resolved)

    outcomes_by_index: list[BatchJobOutcome | None] = [None] * total
    completed_count = 0
    progress_lock = threading.Lock()

    stop = threading.Event()
    down_reason: list[str] = []

    def _run_indexed(idx: int, job: BatchJob) -> tuple[int, BatchJobOutcome]:
        while True:
            if stop.is_set():
                skipped = BatchJobOutcome(job.job_id, job.output_path, "skipped")
                return idx, skipped
            outcome = _execute_single_job(
                job,
                force_all=force,
                model_override=model,
                quality_override=quality,
                client=client,
                config=config,
            )
            if outage_guard is None:
                return idx, outcome
            if outcome.status != "failed":
                outage_guard.record_success()
                return idx, outcome
            if not outcome.transient:
                return idx, outcome
            try:
                outage_guard.wait(job.job_id, outcome.error or "")
            except ServiceDownError as exc:
                if not stop.is_set():
                    down_reason.append(str(exc))
                    stop.set()
                return idx, BatchJobOutcome(job.job_id, job.output_path, "skipped")

    with ThreadPoolExecutor(max_workers=min(workers, total)) as pool:
        future_map = {pool.submit(_run_indexed, idx, job): idx for idx, job in enumerate(jobs)}
        for future in as_completed(future_map):
            idx, outcome = future.result()
            outcomes_by_index[idx] = outcome
            with progress_lock:
                completed_count += 1
                if progress_cb is not None:
                    progress_cb(completed_count, total, outcome)

    final_outcomes = tuple(o for o in outcomes_by_index if o is not None)
    generated = sum(1 for o in final_outcomes if o.status == "generated")
    cached = sum(1 for o in final_outcomes if o.status == "cached")
    failed = sum(1 for o in final_outcomes if o.status == "failed")
    skipped = sum(1 for o in final_outcomes if o.status == "skipped")
    return BatchRunSummary(
        total=total,
        generated=generated,
        cached=cached,
        failed=failed,
        outcomes=final_outcomes,
        skipped=skipped,
        service_down=down_reason[0] if down_reason else None,
    )


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m tools.batch_image_gen",
        description="Run concurrent gpt-image generation/edit job lists with SHA-256 caching.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_run = sub.add_parser("run", help="Execute a JSON batch job list.")
    p_run.add_argument("jobs", type=Path, help="Path to JSON batch jobs file.")
    p_run.add_argument(
        "--workers",
        type=int,
        default=None,
        help="Concurrent worker threads (auto: 1 for loopback proxies, 2 for remote endpoints).",
    )
    p_run.add_argument(
        "--quality",
        type=str,
        default=None,
        help="Override quality for all jobs (default per-job or 'high').",
    )
    p_run.add_argument("--model", type=str, default=None, help="Override image model for all jobs.")
    p_run.add_argument("--force", action="store_true", help="Bypass cache for all jobs.")
    p_run.add_argument(
        "--variants",
        type=int,
        default=None,
        help="Candidates per job when the job list does not say (writes <out>__v1..vN).",
    )
    p_run.add_argument(
        "--dry-run",
        action="store_true",
        help="List the jobs (and which are already cached on disk) without calling the API.",
    )
    p_run.add_argument(
        "--max-calls",
        type=int,
        default=None,
        help="Refuse to run (exit 2) when more than N images would be drawn; with --dry-run, "
        "fail the same way so the ceiling can be checked before spending.",
    )
    p_run.add_argument(
        "--max-outage-hours",
        type=float,
        default=6.0,
        help="When the image service keeps failing transiently (503/429/5xx/network), pause "
        "and retry the same job for up to this many hours, then stop with exit 3 (rerun "
        "resumes). 0 = old behaviour: mark the job failed and move on.",
    )
    p_run.add_argument(
        "--only",
        action="append",
        default=[],
        metavar="GLOB",
        help="Only jobs whose id (without the __vN variant suffix) matches; repeatable.",
    )

    p_probe = sub.add_parser(
        "probe",
        help="Draw ONE small low-quality image (no cache) to check the gateway before a big run.",
    )
    p_probe.add_argument("--model", type=str, default=None, help="Image model to probe.")
    p_probe.add_argument("--out", type=Path, default=None, help="Keep the probe image here.")
    return parser


PROBE_PROMPT = "A plain grey ceramic cup on a white table, soft daylight, studio product photo."


def probe_service(
    *,
    model: str | None = None,
    out: Path | None = None,
    client: Any | None = None,
    config: ImageGenConfig | None = None,
    clock: Callable[[], float] = time.monotonic,
) -> dict[str, Any]:
    """One uncached low-quality generate call; reports ok / seconds / error / transient."""
    from dataclasses import replace

    cfg = replace(config or load_config(), max_retries=1)
    target = out or Path(tempfile.mkdtemp(prefix="image_probe_")) / "probe.png"
    start = clock()
    try:
        res = generate_image(
            PROBE_PROMPT,
            target,
            size="1024x1024",
            quality="low",
            model=model,
            force=True,
            client=client,
            config=cfg,
        )
    except Exception as exc:  # noqa: BLE001
        return {
            "ok": False,
            "seconds": round(clock() - start, 2),
            "error": str(exc),
            "transient": _is_retryable_error(exc),
            "base_url": cfg.base_url,
        }
    return {
        "ok": True,
        "seconds": round(clock() - start, 2),
        "model": res.model,
        "output": str(target),
        "base_url": cfg.base_url,
    }


def filter_jobs(jobs: Sequence[BatchJob], patterns: Sequence[str]) -> list[BatchJob]:
    """Jobs whose base id (variant suffix stripped) matches any glob in ``patterns``."""
    from fnmatch import fnmatchcase

    if not patterns:
        return list(jobs)
    return [j for j in jobs if any(fnmatchcase(base_job_id(j.job_id), p) for p in patterns)]


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint for `tools.batch_image_gen`."""
    parser = _build_parser()
    args = parser.parse_args(argv)
    if args.command == "probe":
        rep = probe_service(model=args.model, out=args.out)
        if rep["ok"]:
            print(f"[PROBE] OK {rep['seconds']}s model={rep['model']} via {rep['base_url']}")
            return 0
        kind = "transient (service down/overloaded)" if rep["transient"] else "caller error"
        print(f"[PROBE] FAIL {kind} via {rep['base_url']}: {rep['error']}", file=sys.stderr)
        return EXIT_SERVICE_DOWN if rep["transient"] else 1
    try:
        jobs = load_batch_jobs(
            args.jobs, default_quality=args.quality or "high", default_variants=args.variants
        )
    except Exception as exc:  # noqa: BLE001
        print(f"[ERROR] Failed to load batch jobs: {exc}", file=sys.stderr)
        return 1
    jobs = filter_jobs(jobs, args.only)

    have = sum(1 for j in jobs if j.output_path.is_file())
    to_call = len(jobs) - have
    missing_refs = sorted(
        {
            str(r)
            for j in jobs
            if not j.output_path.is_file()
            for r in j.ref_images
            if not r.is_file()
        }
    )
    if args.dry_run:
        for j in jobs:
            mark = "exists" if j.output_path.is_file() else "new"
            print(f"[{mark}] {j.job_id} ({j.mode}, refs={len(j.ref_images)}) -> {j.output_path}")
        for ref in missing_refs:
            print(f"[MISSING-REF] {ref}", file=sys.stderr)
        print(f"[DRY-RUN] jobs={len(jobs)} on_disk={have} to_call<={to_call}")
    if args.max_calls is not None and to_call > args.max_calls:
        print(
            f"[CEILING] {to_call} image calls > --max-calls {args.max_calls}; nothing run",
            file=sys.stderr,
        )
        return 2
    if args.dry_run:
        return 1 if missing_refs else 0

    def _print_progress(done: int, total: int, outcome: BatchJobOutcome) -> None:
        tag = outcome.status.upper()
        if outcome.status == "failed":
            msg = (
                f"[{done}/{total}] [{tag}] {outcome.job_id} -> "
                f"{outcome.output_path}: {outcome.error}"
            )
            print(msg, file=sys.stderr)
        else:
            print(f"[{done}/{total}] [{tag}] {outcome.job_id} -> {outcome.output_path}")
            dropped = outcome.result.dropped_params if outcome.result else ()
            if dropped:
                print(
                    f"[{done}/{total}] [WARN] {outcome.job_id}: generated WITHOUT "
                    f"unsupported params {list(dropped)}",
                    file=sys.stderr,
                )

    try:
        eff_workers = resolve_safe_workers(args.workers)
        guard = (
            OutageGuard(args.max_outage_hours * 3600.0, log=lambda m: print(m, file=sys.stderr))
            if args.max_outage_hours > 0
            else None
        )
        summary = run_batch_jobs(
            jobs,
            workers=eff_workers,
            force=args.force,
            model=args.model,
            quality=args.quality,
            progress_cb=_print_progress,
            outage_guard=guard,
        )
    except ValueError as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 1
    if summary.failed > 0:
        failed_ids = ", ".join(o.job_id for o in summary.outcomes if o.status == "failed")
        print(f"[FAILED JOBS] {failed_ids}", file=sys.stderr)
    print(
        f"[SUMMARY] total={summary.total}, generated={summary.generated}, "
        f"cached={summary.cached}, failed={summary.failed}, skipped={summary.skipped}"
    )
    if summary.service_down:
        print(f"[SERVICE DOWN] {summary.service_down}; rerun the same command to resume")
        return EXIT_SERVICE_DOWN
    return 0 if summary.failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
