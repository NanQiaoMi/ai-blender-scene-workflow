"""OpenAI-compatible `gpt-image` generation & image-edit CLI with SHA-256 disk cache."""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import mimetypes
import os
import re
import sys
import tempfile
import threading
import time
import urllib.parse
import urllib.request
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from openai import DefaultHttpxClient, OpenAI

_PLACEHOLDER_PREFIXES = ("sk-replace-", "your-", "replace-")
_LOG_WRITE_LOCK = threading.Lock()
_OPTIONAL_PARAM_DROP_ORDER = ("input_fidelity", "output_format", "background")
# HTTP statuses that will never succeed on a blind retry (bad request / auth / not found).
_NON_RETRYABLE_STATUSES = frozenset({400, 401, 403, 404, 422})
# Markers of a content-policy / moderation refusal: never strip params or retry on these.
_POLICY_REFUSAL_TOKENS = ("moderation", "content_policy", "content policy", "safety system")
# Markers that an optional request field is unknown to the server or SDK.
_UNSUPPORTED_PARAM_TOKENS = (
    "unknown parameter",
    "unexpected keyword",
    "unrecognized",
    "not supported",
    "unsupported",
)
_STATUS_IN_MESSAGE_RE = re.compile(r"(?:error code|status(?: code)?|http)\s*[:=]?\s*(\d{3})\b")


@dataclass(frozen=True)
class ImageGenConfig:
    """Runtime settings for OpenAI-compatible image generation."""

    api_key: str
    base_url: str = "https://api.openai.com/v1"
    model: str = "gpt-image-1"
    default_quality: str = "high"
    default_size: str = "1024x1024"
    max_retries: int = 3
    timeout_s: float = 240.0


@dataclass(frozen=True)
class ImageGenResult:
    """Result metadata returned by `generate_image` or `edit_image`."""

    output_path: Path
    cached: bool
    cache_key: str
    model: str
    size: str
    quality: str
    # Optional fields the server rejected and that were stripped before the image was produced
    # (e.g. `("background",)` means a requested transparent background was NOT honoured).
    dropped_params: tuple[str, ...] = field(default=())


def load_config() -> ImageGenConfig:
    """Load configuration from project `.env` (takes precedence over global env vars)."""
    if os.getenv("IMAGE_GEN_IGNORE_DOTENV") != "1":
        load_dotenv(override=True)
    return ImageGenConfig(
        api_key=os.getenv("OPENAI_API_KEY", "").strip(),
        base_url=os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1").strip(),
        model=os.getenv("OPENAI_IMAGE_MODEL", "gpt-image-1").strip(),
        default_quality=os.getenv("OPENAI_IMAGE_QUALITY", "high").strip(),
    )


def validate_api_key(api_key: str) -> None:
    """Fail fast with actionable setup guidance if the API key is missing or placeholder."""
    cleaned = api_key.strip()
    if not cleaned or any(cleaned.lower().startswith(p) for p in _PLACEHOLDER_PREFIXES):
        raise ValueError(
            "OPENAI_API_KEY is missing or still set to a placeholder value. "
            "Copy `.env.example` to `.env` and fill in your real API key "
            "(请复制 `.env.example` 为 `.env` 并填入真实的 `OPENAI_API_KEY`)."
        )


def compute_cache_key(
    *,
    mode: str,
    prompt: str,
    model: str,
    size: str,
    quality: str,
    ref_images: Sequence[Path] = (),
    background: str | None = None,
    output_format: str | None = None,
    mask_path: Path | None = None,
    input_fidelity: str | None = None,
) -> str:
    """Compute a deterministic SHA-256 cache key across request params and reference file bytes."""
    ref_digests: list[dict[str, str]] = []
    for ref_path in ref_images:
        digest = hashlib.sha256(ref_path.read_bytes()).hexdigest()
        ref_digests.append({"name": ref_path.name, "sha256": digest})

    payload: dict[str, Any] = {
        "mode": mode,
        "prompt": prompt,
        "model": model,
        "size": size,
        "quality": quality,
        "refs": ref_digests,
    }
    if background is not None:
        payload["background"] = background
    if output_format is not None:
        payload["output_format"] = output_format
    if input_fidelity is not None:
        payload["input_fidelity"] = input_fidelity
    if mask_path is not None:
        payload["mask"] = {
            "name": mask_path.name,
            "sha256": hashlib.sha256(mask_path.read_bytes()).hexdigest(),
        }
    encoded = json.dumps(payload, ensure_ascii=False, sort_keys=True).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _meta_path_for(output_path: Path) -> Path:
    return output_path.with_name(f"{output_path.name}.meta.json")


def _atomic_write_bytes(path: Path, data: bytes) -> None:
    """Write via a same-directory temp file + `os.replace` so readers never see partial data."""
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
        os.replace(tmp_name, path)
    except BaseException:
        Path(tmp_name).unlink(missing_ok=True)
        raise


def _try_cache_hit(
    *,
    output_path: Path,
    cache_key: str,
    model: str,
    size: str,
    quality: str,
    force: bool,
) -> ImageGenResult | None:
    if force or not output_path.is_file():
        return None
    meta_path = _meta_path_for(output_path)
    if not meta_path.is_file():
        return None
    try:
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    if meta.get("cache_key") != cache_key:
        return None
    dropped = meta.get("dropped_params") or ()
    return ImageGenResult(
        output_path=output_path,
        cached=True,
        cache_key=cache_key,
        model=model,
        size=size,
        quality=quality,
        dropped_params=tuple(str(p) for p in dropped),
    )


def _upload_tuple(path: Path) -> tuple[str, bytes, str]:
    """`(filename, bytes, mime)` upload tuple accepted by the OpenAI SDK; safe to re-send."""
    mime = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    return (path.name, path.read_bytes(), mime)


def _extract_image_bytes(response: Any) -> bytes:
    data = getattr(response, "data", None)
    if not data:
        raise RuntimeError("Image API response contained empty `data` list.")
    item = data[0]
    b64_payload = getattr(item, "b64_json", None)
    if b64_payload:
        return base64.b64decode(b64_payload)
    image_url = getattr(item, "url", None)
    if image_url:
        with urllib.request.urlopen(image_url, timeout=60) as resp:  # noqa: S310
            return resp.read()
    raise RuntimeError("Image API response item had neither `b64_json` nor `url`.")


def _write_result_and_logs(
    *,
    output_path: Path,
    image_bytes: bytes,
    mode: str,
    cache_key: str,
    model: str,
    size: str,
    quality: str,
    prompt: str,
    ref_images: Sequence[Path],
    dropped_params: Sequence[str] = (),
) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    # Image first, sidecar meta last: the meta file is the cache "commit marker", so an
    # interrupted run can never leave a meta that vouches for a truncated image.
    _atomic_write_bytes(output_path, image_bytes)

    timestamp = datetime.now(UTC).isoformat()
    meta_payload: dict[str, Any] = {
        "cache_key": cache_key,
        "mode": mode,
        "model": model,
        "size": size,
        "quality": quality,
        "created_at": timestamp,
        "refs": [str(p) for p in ref_images],
    }
    if dropped_params:
        meta_payload["dropped_params"] = list(dropped_params)
    _atomic_write_bytes(
        _meta_path_for(output_path),
        json.dumps(meta_payload, ensure_ascii=False, indent=2).encode("utf-8"),
    )

    log_entry = {
        "timestamp": timestamp,
        "mode": mode,
        "output": str(output_path),
        "model": model,
        "size": size,
        "quality": quality,
        "cache_key": cache_key,
        "prompt_preview": prompt[:120],
    }
    if dropped_params:
        log_entry["dropped_params"] = list(dropped_params)
    log_path = output_path.parent / ".image_gen_log.jsonl"
    with _LOG_WRITE_LOCK, log_path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(log_entry, ensure_ascii=False) + "\n")


def _status_code_of(exc: BaseException) -> int | None:
    """Best-effort HTTP status of an API error (SDK attribute first, then message text)."""
    code = getattr(exc, "status_code", None)
    if isinstance(code, int):
        return code
    response = getattr(exc, "response", None)
    code = getattr(response, "status_code", None)
    if isinstance(code, int):
        return code
    match = _STATUS_IN_MESSAGE_RE.search(str(exc).lower())
    return int(match.group(1)) if match else None


def _is_policy_refusal(exc: BaseException) -> bool:
    msg = str(exc).lower()
    return any(tok in msg for tok in _POLICY_REFUSAL_TOKENS)


def _is_unsupported_param_error(exc: BaseException, active_params: Sequence[str] = ()) -> bool:
    """True only when the server/SDK rejected an *optional field*, not the request content.

    A bare HTTP 400 / `invalid_request_error` is not enough: moderation refusals and bad
    prompts also come back as 400, and stripping `background`/`input_fidelity` for those
    would silently degrade the output while still failing.
    """
    if _is_policy_refusal(exc):
        return False
    msg = str(exc).lower()
    # Older SDKs raise TypeError locally for keyword arguments they do not know.
    if isinstance(exc, TypeError):
        return "unexpected keyword" in msg
    if _status_code_of(exc) not in (None, 400, 422):
        return False
    if any(tok in msg for tok in _UNSUPPORTED_PARAM_TOKENS):
        return True
    return _status_code_of(exc) is not None and any(
        f"'{p}'" in msg or f'"{p}"' in msg for p in active_params
    )


def _call_with_optional_param_fallback(
    api_fn: Callable[..., Any],
    base_kwargs: dict[str, Any] | Callable[[], dict[str, Any]],
    optional_kwargs: dict[str, Any],
) -> tuple[Any, tuple[str, ...]]:
    """Call the image API, stripping unsupported optional fields one at a time on HTTP 400.

    `base_kwargs` may be a factory so that every attempt gets fresh request arguments
    (file-like uploads cannot be re-sent once they have been read).

    Returns `(response, dropped_param_names)`.
    """
    active_opt = {k: v for k, v in optional_kwargs.items() if v is not None}
    dropped: list[str] = []
    while True:
        kwargs = base_kwargs() if callable(base_kwargs) else base_kwargs
        try:
            return api_fn(**kwargs, **active_opt), tuple(dropped)
        except Exception as exc:  # noqa: BLE001
            if not active_opt or not _is_unsupported_param_error(exc, tuple(active_opt)):
                raise
            msg_low = str(exc).lower()
            victim = next((k for k in active_opt if k in msg_low), None)
            if victim is None:
                victim = next(
                    (k for k in _OPTIONAL_PARAM_DROP_ORDER if k in active_opt),
                    next(iter(active_opt)),
                )
            active_opt.pop(victim, None)
            dropped.append(victim)


def _warn_dropped_params(output_path: Path, dropped: Sequence[str]) -> None:
    if dropped:
        print(
            f"[WARN] {output_path}: server rejected optional params {list(dropped)}; "
            "the image was generated WITHOUT them (e.g. no transparent background). "
            "Recorded in the .meta.json sidecar as `dropped_params`.",
            file=sys.stderr,
        )


def _is_rate_limit_or_overload_error(exc: BaseException) -> bool:
    code = _status_code_of(exc)
    if code is not None:
        return code in (429, 503)
    msg = str(exc).lower()
    tokens = ("rate limit", "too many requests", "service unavailable")
    return any(tok in msg for tok in tokens)


def _is_retryable_error(exc: BaseException) -> bool:
    """Transient failures (429 / 5xx / timeouts / network) are retried; caller errors are not."""
    if isinstance(exc, (TypeError, ValueError, FileNotFoundError, PermissionError)):
        return False
    if _is_policy_refusal(exc):
        return False
    code = _status_code_of(exc)
    return code not in _NON_RETRYABLE_STATUSES


def _run_with_retries(
    fn: Callable[[], Any],
    *,
    max_retries: int,
    sleep_fn: Callable[[float], None],
) -> Any:
    attempts = max(1, max_retries)
    for attempt in range(1, attempts + 1):
        try:
            return fn()
        except Exception as exc:  # noqa: BLE001
            if attempt >= attempts or not _is_retryable_error(exc):
                raise
            delay = float(2 ** (attempt - 1))
            if _is_rate_limit_or_overload_error(exc):
                delay = max(delay, 3.0 * attempt)
            sleep_fn(delay)
    raise AssertionError("unreachable")  # pragma: no cover


def _is_loopback_url(url: str) -> bool:
    host = (urllib.parse.urlparse(url).hostname or "").lower()
    return host in {"127.0.0.1", "localhost", "::1"}


def _resolve_client(client: Any | None, config: ImageGenConfig) -> Any:
    if client is not None:
        return client
    validate_api_key(config.api_key)
    kwargs: dict[str, Any] = {
        "api_key": config.api_key,
        "base_url": config.base_url,
        "timeout": config.timeout_s,
    }
    if _is_loopback_url(config.base_url):
        kwargs["http_client"] = DefaultHttpxClient(trust_env=False, timeout=config.timeout_s)
    return OpenAI(**kwargs)


def generate_image(
    prompt: str,
    output_path: Path,
    *,
    size: str | None = None,
    quality: str | None = None,
    model: str | None = None,
    background: str | None = None,
    output_format: str | None = None,
    force: bool = False,
    client: Any | None = None,
    config: ImageGenConfig | None = None,
    sleep_fn: Callable[[float], None] = time.sleep,
) -> ImageGenResult:
    """Generate an image from text prompt with hash caching, retry & param fallback."""
    cfg = config or load_config()
    eff_model = model or cfg.model
    eff_size = size or cfg.default_size
    eff_quality = quality or cfg.default_quality

    cache_key = compute_cache_key(
        mode="generate",
        prompt=prompt,
        model=eff_model,
        size=eff_size,
        quality=eff_quality,
        background=background,
        output_format=output_format,
    )
    hit = _try_cache_hit(
        output_path=output_path,
        cache_key=cache_key,
        model=eff_model,
        size=eff_size,
        quality=eff_quality,
        force=force,
    )
    if hit is not None:
        return hit

    active_client = _resolve_client(client, cfg)
    base_kwargs = {
        "model": eff_model,
        "prompt": prompt,
        "size": eff_size,
        "quality": eff_quality,
    }
    optional_kwargs = {
        "background": background,
        "output_format": output_format,
    }
    response, dropped = _run_with_retries(
        lambda: _call_with_optional_param_fallback(
            active_client.images.generate, base_kwargs, optional_kwargs
        ),
        max_retries=cfg.max_retries,
        sleep_fn=sleep_fn,
    )
    image_bytes = _extract_image_bytes(response)
    _warn_dropped_params(output_path, dropped)
    _write_result_and_logs(
        output_path=output_path,
        image_bytes=image_bytes,
        dropped_params=dropped,
        mode="generate",
        cache_key=cache_key,
        model=eff_model,
        size=eff_size,
        quality=eff_quality,
        prompt=prompt,
        ref_images=(),
    )
    return ImageGenResult(
        output_path=output_path,
        cached=False,
        cache_key=cache_key,
        model=eff_model,
        size=eff_size,
        quality=eff_quality,
        dropped_params=dropped,
    )


def edit_image(
    prompt: str,
    ref_images: Sequence[Path],
    output_path: Path,
    *,
    size: str | None = None,
    quality: str | None = None,
    model: str | None = None,
    background: str | None = None,
    output_format: str | None = None,
    mask_path: Path | None = None,
    input_fidelity: str | None = None,
    force: bool = False,
    client: Any | None = None,
    config: ImageGenConfig | None = None,
    sleep_fn: Callable[[float], None] = time.sleep,
) -> ImageGenResult:
    """Generate a conditioned breakdown/texture/inpaint image from reference image(s)."""
    if not ref_images:
        raise ValueError("`ref_images` must contain at least one reference image path.")
    for ref in ref_images:
        if not ref.is_file():
            raise FileNotFoundError(f"Reference image not found: {ref}")
    if mask_path is not None and not mask_path.is_file():
        raise FileNotFoundError(f"Mask image not found: {mask_path}")

    cfg = config or load_config()
    eff_model = model or cfg.model
    eff_size = size or cfg.default_size
    eff_quality = quality or cfg.default_quality

    cache_key = compute_cache_key(
        mode="edit",
        prompt=prompt,
        model=eff_model,
        size=eff_size,
        quality=eff_quality,
        ref_images=ref_images,
        background=background,
        output_format=output_format,
        mask_path=mask_path,
        input_fidelity=input_fidelity,
    )
    hit = _try_cache_hit(
        output_path=output_path,
        cache_key=cache_key,
        model=eff_model,
        size=eff_size,
        quality=eff_quality,
        force=force,
    )
    if hit is not None:
        return hit

    active_client = _resolve_client(client, cfg)

    # Read uploads into memory once: every API attempt (retry or optional-param fallback)
    # then sends the full bytes. Re-using an already-consumed file handle would upload an
    # empty image on the second attempt.
    ref_uploads = [_upload_tuple(ref) for ref in ref_images]
    mask_upload = _upload_tuple(mask_path) if mask_path is not None else None

    def _edit_base_kwargs() -> dict[str, Any]:
        image_arg: Any = ref_uploads[0] if len(ref_uploads) == 1 else list(ref_uploads)
        kwargs: dict[str, Any] = {
            "model": eff_model,
            "image": image_arg,
            "prompt": prompt,
            "size": eff_size,
            "quality": eff_quality,
        }
        if mask_upload is not None:
            kwargs["mask"] = mask_upload
        return kwargs

    optional_kwargs = {
        "background": background,
        "output_format": output_format,
        "input_fidelity": input_fidelity,
    }
    response, dropped = _run_with_retries(
        lambda: _call_with_optional_param_fallback(
            active_client.images.edit, _edit_base_kwargs, optional_kwargs
        ),
        max_retries=cfg.max_retries,
        sleep_fn=sleep_fn,
    )
    image_bytes = _extract_image_bytes(response)
    _warn_dropped_params(output_path, dropped)
    _write_result_and_logs(
        output_path=output_path,
        image_bytes=image_bytes,
        dropped_params=dropped,
        mode="edit",
        cache_key=cache_key,
        model=eff_model,
        size=eff_size,
        quality=eff_quality,
        prompt=prompt,
        ref_images=ref_images,
    )
    return ImageGenResult(
        output_path=output_path,
        cached=False,
        cache_key=cache_key,
        model=eff_model,
        size=eff_size,
        quality=eff_quality,
        dropped_params=dropped,
    )


def _read_prompt(prompt: str | None, prompt_file: Path | None) -> str:
    if prompt is not None and prompt.strip():
        return prompt.strip()
    if prompt_file is not None:
        return prompt_file.read_text(encoding="utf-8").strip()
    raise ValueError("Provide either --prompt or --prompt-file.")


def _add_common_flags(subparser: argparse.ArgumentParser) -> None:
    prompt_group = subparser.add_mutually_exclusive_group(required=True)
    prompt_group.add_argument("--prompt", type=str, help="Prompt string.")
    prompt_group.add_argument("--prompt-file", type=Path, help="Path to a text/markdown prompt.")
    subparser.add_argument("--out", type=Path, required=True, help="Output PNG path.")
    subparser.add_argument("--size", type=str, default=None, help="e.g. 1024x1024, 1536x1024")
    subparser.add_argument("--quality", type=str, default=None, help="low / medium / high / auto")
    subparser.add_argument("--model", type=str, default=None, help="Override OPENAI_IMAGE_MODEL")
    subparser.add_argument(
        "--background",
        type=str,
        default=None,
        help="Optional background mode: transparent | opaque | auto",
    )
    subparser.add_argument(
        "--output-format",
        type=str,
        default=None,
        help="Optional output format: png | webp | jpeg",
    )
    subparser.add_argument("--force", action="store_true", help="Bypass cache and force API call.")


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m tools.image_gen",
        description="Call gpt-image API (generate or reference-conditioned edit) with caching.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_gen = sub.add_parser("generate", help="Generate a master concept image from text prompt.")
    _add_common_flags(p_gen)

    p_edit = sub.add_parser(
        "edit",
        help="Generate an isolated object, clay sheet, or texture conditioned on ref image(s).",
    )
    _add_common_flags(p_edit)
    p_edit.add_argument(
        "--ref",
        type=Path,
        action="append",
        required=True,
        help="Reference image path (repeat flag for multiple refs).",
    )
    p_edit.add_argument(
        "--mask",
        type=Path,
        default=None,
        help="Optional RGBA PNG inpainting mask path (alpha=0 marks editable pixels).",
    )
    p_edit.add_argument(
        "--input-fidelity",
        type=str,
        default=None,
        help="Optional input fidelity hint (high | low); safely stripped if unsupported.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint for `tools.image_gen`."""
    parser = _build_parser()
    args = parser.parse_args(argv)
    try:
        prompt_text = _read_prompt(args.prompt, args.prompt_file)
        if args.command == "generate":
            res = generate_image(
                prompt_text,
                args.out,
                size=args.size,
                quality=args.quality,
                model=args.model,
                background=args.background,
                output_format=args.output_format,
                force=args.force,
            )
        else:
            res = edit_image(
                prompt_text,
                args.ref,
                args.out,
                size=args.size,
                quality=args.quality,
                model=args.model,
                background=args.background,
                output_format=args.output_format,
                mask_path=args.mask,
                input_fidelity=args.input_fidelity,
                force=args.force,
            )
    except Exception as exc:  # noqa: BLE001
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 1

    if res.cached and res.dropped_params:
        _warn_dropped_params(res.output_path, res.dropped_params)
    status = "CACHE HIT" if res.cached else "GENERATED"
    print(
        f"[{status}] {res.output_path} (model={res.model}, size={res.size}, quality={res.quality})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
