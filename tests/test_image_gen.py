"""Offline unit tests for `tools.image_gen` with mocked OpenAI image responses."""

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
    compute_cache_key,
    edit_image,
    generate_image,
    main,
    validate_api_key,
)


def _png_bytes(color: tuple[int, int, int] = (200, 120, 60)) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (32, 32), color).save(buf, format="PNG")
    return buf.getvalue()


class _FakeImagesAPI:
    def __init__(self, payloads: list[AnyPayload]) -> None:
        self.payloads = list(payloads)
        self.generate_calls: list[dict] = []
        self.edit_calls: list[dict] = []

    def generate(self, **kwargs: object) -> SimpleNamespace:
        self.generate_calls.append(dict(kwargs))
        nxt = self.payloads.pop(0)
        if isinstance(nxt, Exception):
            raise nxt
        return nxt

    def edit(self, **kwargs: object) -> SimpleNamespace:
        self.edit_calls.append(dict(kwargs))
        nxt = self.payloads.pop(0)
        if isinstance(nxt, Exception):
            raise nxt
        return nxt


AnyPayload = SimpleNamespace | Exception


class _FakeClient:
    def __init__(self, payloads: list[AnyPayload]) -> None:
        self.images = _FakeImagesAPI(payloads)


def _b64_response(raw: bytes) -> SimpleNamespace:
    encoded = base64.b64encode(raw).decode("ascii")
    return SimpleNamespace(data=[SimpleNamespace(b64_json=encoded, url=None)])


def test_validate_api_key_rejects_missing_and_placeholder() -> None:
    with pytest.raises(ValueError):
        validate_api_key("")
    with pytest.raises(ValueError):
        validate_api_key("sk-replace-with-your-api-key")
    validate_api_key("sk-real-demo-key-123456")


def test_compute_cache_key_tracks_prompt_and_ref_bytes(tmp_path: Path) -> None:
    ref = tmp_path / "concept.png"
    ref.write_bytes(_png_bytes((10, 20, 30)))

    k1 = compute_cache_key(
        mode="edit",
        prompt="isolate tea pot",
        model="gpt-image-1",
        size="1024x1024",
        quality="medium",
        ref_images=[ref],
    )
    k2 = compute_cache_key(
        mode="edit",
        prompt="isolate tea pot v2",
        model="gpt-image-1",
        size="1024x1024",
        quality="medium",
        ref_images=[ref],
    )
    assert k1 != k2

    ref.write_bytes(_png_bytes((20, 30, 40)))
    k3 = compute_cache_key(
        mode="edit",
        prompt="isolate tea pot",
        model="gpt-image-1",
        size="1024x1024",
        quality="medium",
        ref_images=[ref],
    )
    assert k1 != k3


def test_generate_image_caches_writes_audit_log_and_respects_force(tmp_path: Path) -> None:
    raw = _png_bytes((180, 90, 40))
    client = _FakeClient([_b64_response(raw), _b64_response(raw)])
    cfg = ImageGenConfig(api_key="sk-test")
    out = tmp_path / "refs" / "master.png"

    res1 = generate_image("cozy tea shop", out, client=client, config=cfg)
    assert res1.cached is False
    assert out.read_bytes() == raw
    assert len(client.images.generate_calls) == 1

    log_path = out.parent / ".image_gen_log.jsonl"
    assert log_path.is_file()
    log_lines = log_path.read_text(encoding="utf-8").strip().splitlines()
    assert len(log_lines) == 1
    assert json.loads(log_lines[0])["mode"] == "generate"

    # Second call hits cache without calling API
    res2 = generate_image("cozy tea shop", out, client=client, config=cfg)
    assert res2.cached is True
    assert len(client.images.generate_calls) == 1

    # force=True calls API again
    res3 = generate_image("cozy tea shop", out, force=True, client=client, config=cfg)
    assert res3.cached is False
    assert len(client.images.generate_calls) == 2


def test_edit_image_retries_and_supports_url_fallback(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ref1 = tmp_path / "ref1.png"
    ref2 = tmp_path / "ref2.png"
    ref1.write_bytes(_png_bytes((1, 2, 3)))
    ref2.write_bytes(_png_bytes((4, 5, 6)))

    expected = _png_bytes((77, 88, 99))

    class _FakeResp:
        def __enter__(self) -> _FakeResp:
            return self

        def __exit__(self, *args: object) -> None:
            return None

        def read(self) -> bytes:
            return expected

    monkeypatch.setattr("urllib.request.urlopen", lambda url, timeout=60: _FakeResp())

    url_resp = SimpleNamespace(
        data=[SimpleNamespace(b64_json=None, url="https://example.com/a.png")]
    )
    client = _FakeClient([RuntimeError("transient 502"), url_resp])
    sleeps: list[float] = []
    cfg = ImageGenConfig(api_key="sk-test", max_retries=3)
    out = tmp_path / "out" / "clay.png"

    res = edit_image(
        "clay ortho sheet",
        [ref1, ref2],
        out,
        client=client,
        config=cfg,
        sleep_fn=sleeps.append,
    )
    assert res.cached is False
    assert out.read_bytes() == expected
    assert len(client.images.edit_calls) == 2
    assert sleeps == [1.0]


def test_image_gen_cli_returns_nonzero_without_valid_key(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("IMAGE_GEN_IGNORE_DOTENV", "1")
    monkeypatch.setenv("OPENAI_API_KEY", "sk-replace-with-your-api-key")
    out = tmp_path / "out.png"
    rc = main(["generate", "--prompt", "test", "--out", str(out)])
    assert rc == 1
