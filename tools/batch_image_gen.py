"""Concurrent manifest/job-list `gpt-image` batch runner with SHA-256 cache reuse."""

from __future__ import annotations

import argparse
import json
import sys
import threading
from collections.abc import Callable, Sequence
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from tools.image_gen import (
    ImageGenConfig,
    ImageGenResult,
    _is_loopback_url,
    edit_image,
    generate_image,
    load_config,
)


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
    status: str  # "cached" | "generated" | "failed"
    result: ImageGenResult | None = None
    error: str | None = None


@dataclass(frozen=True)
class BatchRunSummary:
    """Aggregated summary of a concurrent batch image generation run."""

    total: int
    generated: int
    cached: int
    failed: int
    outcomes: tuple[BatchJobOutcome, ...]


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
        targets = (
            [(job_id, output_path)]
            if variants == 1
            else [(f"{job_id}__v{i}", variant_path(output_path, i)) for i in range(1, variants + 1)]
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
) -> BatchRunSummary:
    """Execute `jobs` concurrently via `ThreadPoolExecutor` with SHA-256 cache reuse."""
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

    def _run_indexed(idx: int, job: BatchJob) -> tuple[int, BatchJobOutcome]:
        outcome = _execute_single_job(
            job,
            force_all=force,
            model_override=model,
            quality_override=quality,
            client=client,
            config=config,
        )
        return idx, outcome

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
    return BatchRunSummary(
        total=total,
        generated=generated,
        cached=cached,
        failed=failed,
        outcomes=final_outcomes,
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
    return parser


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint for `tools.batch_image_gen`."""
    parser = _build_parser()
    args = parser.parse_args(argv)
    try:
        jobs = load_batch_jobs(
            args.jobs, default_quality=args.quality or "high", default_variants=args.variants
        )
    except Exception as exc:  # noqa: BLE001
        print(f"[ERROR] Failed to load batch jobs: {exc}", file=sys.stderr)
        return 1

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
        summary = run_batch_jobs(
            jobs,
            workers=eff_workers,
            force=args.force,
            model=args.model,
            quality=args.quality,
            progress_cb=_print_progress,
        )
    except ValueError as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 1
    if summary.failed > 0:
        failed_ids = ", ".join(o.job_id for o in summary.outcomes if o.status == "failed")
        print(f"[FAILED JOBS] {failed_ids}", file=sys.stderr)
    print(
        f"[SUMMARY] total={summary.total}, generated={summary.generated}, "
        f"cached={summary.cached}, failed={summary.failed}"
    )
    return 0 if summary.failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
