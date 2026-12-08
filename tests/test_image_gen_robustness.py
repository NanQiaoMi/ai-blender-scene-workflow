"""Regression tests for `tools.image_gen` retry classification, param fallback and cache safety."""

from __future__ import annotations

import base64
import io
import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from PIL import Image

from tools.image_gen import (
    ImageGenConfig,
    _is_retryable_error,
    _is_unsupported_param_error,
    _run_with_retries,
    edit_image,
    generate_image,
)
from tools.manifest_tool import _build_parser as manifest_parser
from tools.scene_qa import _build_parser as scene_qa_parser


def _png_bytes(color: tuple[int, int, int] = (10, 20, 30)) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (8, 8), color).save(buf, format="PNG")
    return buf.getvalue()


def _b64_response(raw: bytes) -> SimpleNamespace:
    return SimpleNamespace(data=[SimpleNamespace(b64_json=base64.b64encode(raw).decode())])


class _StatusError(Exception):
    """Mimics `openai.APIStatusError`, which exposes `.status_code`."""

    def __init__(self, status_code: int, message: str) -> None:
        super().__init__(message)
        self.status_code = status_code


def _upload_bytes(upload: object) -> bytes:
    if isinstance(upload, tuple):
        return upload[1]
    return upload.read()  # type: ignore[attr-defined]


@pytest.mark.parametrize("subcmd", ["coverage", "validate"])
def test_manifest_tool_help_renders_on_all_pythons(subcmd: str) -> None:
    # A bare `%` in an argparse help string raises on Python >= 3.13 at parser build/format.
    parser = manifest_parser()
    with pytest.raises(SystemExit) as exc:
        parser.parse_args([subcmd, "--help"])
    assert exc.value.code == 0


def test_scene_qa_help_renders_on_all_pythons() -> None:
    with pytest.raises(SystemExit) as exc:
        scene_qa_parser().parse_args(["check-render", "--help"])
    assert exc.value.code == 0


def test_edit_param_fallback_resends_full_reference_bytes(tmp_path: Path) -> None:
    ref = tmp_path / "ref.png"
    mask = tmp_path / "mask.png"
    ref_bytes = _png_bytes((1, 2, 3))
    mask_bytes = _png_bytes((4, 5, 6))
    ref.write_bytes(ref_bytes)
    mask.write_bytes(mask_bytes)

    seen: list[tuple[bytes, bytes]] = []

    class _Images:
        def edit(self, **kwargs: object) -> SimpleNamespace:
            seen.append((_upload_bytes(kwargs["image"]), _upload_bytes(kwargs["mask"])))
            if "input_fidelity" in kwargs:
                raise _StatusError(400, "Error code: 400 - Unknown parameter: 'input_fidelity'")
            return _b64_response(_png_bytes())

    edit_image(
        "decal",
        [ref],
        tmp_path / "out.png",
        mask_path=mask,
        input_fidelity="high",
        client=SimpleNamespace(images=_Images()),
        config=ImageGenConfig(api_key="sk-test", max_retries=1),
    )
    assert len(seen) == 2
    # Second (fallback) attempt must upload the same full bytes. The current httpx-based SDK
    # happens to seek file handles back to 0, but clients that read the handle directly
    # (as this fake does) would get an exhausted handle; in-memory bytes are always safe.
    assert seen[1] == (ref_bytes, mask_bytes)


def test_edit_transient_retry_resends_full_reference_bytes(tmp_path: Path) -> None:
    ref = tmp_path / "ref.png"
    ref_bytes = _png_bytes((7, 8, 9))
    ref.write_bytes(ref_bytes)
    seen: list[bytes] = []

    class _Images:
        def edit(self, **kwargs: object) -> SimpleNamespace:
            seen.append(_upload_bytes(kwargs["image"]))
            if len(seen) == 1:
                raise _StatusError(502, "Bad gateway")
            return _b64_response(_png_bytes())

    edit_image(
        "clay",
        [ref],
        tmp_path / "out.png",
        client=SimpleNamespace(images=_Images()),
        config=ImageGenConfig(api_key="sk-test", max_retries=3),
        sleep_fn=lambda _s: None,
    )
    assert seen == [ref_bytes, ref_bytes]


def test_dropped_params_are_recorded_and_surfaced_on_cache_hit(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    calls: list[dict] = []

    class _Images:
        def generate(self, **kwargs: object) -> SimpleNamespace:
            calls.append(dict(kwargs))
            if "background" in kwargs:
                raise _StatusError(400, "Error code: 400 - Unknown parameter: 'background'")
            return _b64_response(_png_bytes())

    client = SimpleNamespace(images=_Images())
    cfg = ImageGenConfig(api_key="sk-test", max_retries=1)
    out = tmp_path / "decal.png"

    res = generate_image("leaf", out, background="transparent", client=client, config=cfg)
    assert res.dropped_params == ("background",)
    assert "background" in capsys.readouterr().err
    meta = json.loads(out.with_name("decal.png.meta.json").read_text(encoding="utf-8"))
    assert meta["dropped_params"] == ["background"]

    hit = generate_image("leaf", out, background="transparent", client=client, config=cfg)
    assert hit.cached is True
    assert hit.dropped_params == ("background",)
    assert len(calls) == 2  # no extra API call on the cache hit


def test_moderation_refusal_is_not_treated_as_unsupported_param(tmp_path: Path) -> None:
    calls: list[dict] = []

    class _Images:
        def generate(self, **kwargs: object) -> SimpleNamespace:
            calls.append(dict(kwargs))
            raise _StatusError(
                400,
                "Error code: 400 - {'error': {'type': 'invalid_request_error', "
                "'code': 'moderation_blocked', 'message': 'Your request was rejected by the "
                "safety system.'}}",
            )

    with pytest.raises(_StatusError):
        generate_image(
            "x",
            tmp_path / "o.png",
            background="transparent",
            output_format="png",
            client=SimpleNamespace(images=_Images()),
            config=ImageGenConfig(api_key="sk-test", max_retries=3),
            sleep_fn=lambda _s: None,
        )
    # One call only: no param stripping, no blind retries of a policy refusal.
    assert len(calls) == 1
    assert calls[0]["background"] == "transparent"


@pytest.mark.parametrize(
    ("exc", "expected"),
    [
        (_StatusError(401, "Incorrect API key"), False),
        (_StatusError(403, "forbidden"), False),
        (_StatusError(400, "bad prompt"), False),
        (RuntimeError("Error code: 401 - invalid_api_key"), False),
        (TypeError("unexpected keyword argument 'foo'"), False),
        (_StatusError(429, "rate limit"), True),
        (_StatusError(500, "server error"), True),
        (_StatusError(503, "overloaded"), True),
        (RuntimeError("Connection reset by peer"), True),
        (RuntimeError("request timed out after 4000ms"), True),
    ],
)
def test_retry_classification(exc: Exception, expected: bool) -> None:
    assert _is_retryable_error(exc) is expected


def test_non_retryable_errors_fail_fast() -> None:
    sleeps: list[float] = []
    calls = {"n": 0}

    def _bad_key() -> None:
        calls["n"] += 1
        raise _StatusError(401, "Incorrect API key provided")

    with pytest.raises(_StatusError):
        _run_with_retries(_bad_key, max_retries=5, sleep_fn=sleeps.append)
    assert calls["n"] == 1
    assert sleeps == []


def test_unsupported_param_detection_is_specific() -> None:
    # "4000" in an unrelated message must not be mistaken for HTTP 400.
    assert not _is_unsupported_param_error(RuntimeError("timeout after 4000ms"), ("background",))
    assert not _is_unsupported_param_error(
        _StatusError(400, "invalid_request_error: prompt too long"), ("background",)
    )
    assert _is_unsupported_param_error(
        _StatusError(400, "Unknown parameter: 'input_fidelity'"), ("input_fidelity",)
    )
    assert _is_unsupported_param_error(
        _StatusError(400, "Invalid value for 'background'"), ("background",)
    )
    assert _is_unsupported_param_error(
        TypeError("Images.edit() got an unexpected keyword argument 'input_fidelity'")
    )
    assert not _is_unsupported_param_error(_StatusError(500, "unsupported upstream"), ("x",))


def test_failed_write_leaves_no_partial_or_tmp_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    class _Images:
        def generate(self, **kwargs: object) -> SimpleNamespace:
            return _b64_response(_png_bytes())

    def _boom(*_a: object, **_k: object) -> None:
        raise OSError("disk full")

    monkeypatch.setattr("tools.image_gen.os.replace", _boom)
    out_dir = tmp_path / "out"
    with pytest.raises(OSError):
        generate_image(
            "x",
            out_dir / "img.png",
            client=SimpleNamespace(images=_Images()),
            config=ImageGenConfig(api_key="sk-test", max_retries=1),
        )
    assert list(out_dir.iterdir()) == []
