"""Repository documentation, CI workflow, and scene manifest integrity checks."""

from __future__ import annotations

import re
from pathlib import Path

from tools.manifest_tool import validate_manifest

REPO_ROOT = Path(__file__).resolve().parent.parent

DOC_FILES = (
    "README.md",
    "AGENTS.md",
    "docs/WORKFLOW_SOP.md",
    "docs/ARCHITECTURE.md",
    "docs/MODELING_CRAFT_GUIDE.md",
)

_FENCE_RE = re.compile(r"```.*?```", re.DOTALL)
_IMG_SRC_RE = re.compile(r'<img\b[^>]*\bsrc=["\']([^"\']+)["\']', re.IGNORECASE)
_MD_LINK_RE = re.compile(r"!?\[[^\]]*\]\(([^)\s]+)\)")
_SKIP_PREFIXES = ("http://", "https://", "mailto:", "file://", "#")


def _iter_doc_targets(text: str) -> list[str]:
    stripped = _FENCE_RE.sub("", text)
    targets = _IMG_SRC_RE.findall(stripped)
    targets.extend(_MD_LINK_RE.findall(stripped))
    return targets


def _resolve_doc_target(doc_path: Path, raw_target: str) -> Path | None:
    target = raw_target.split("#", 1)[0].strip()
    if not target or target.startswith(_SKIP_PREFIXES):
        return None
    if any(ch in target for ch in ("<", ">", "{", "}", "*")):
        return None
    rel_to_doc = (doc_path.parent / target).resolve()
    if rel_to_doc.exists():
        return rel_to_doc
    rel_to_root = (REPO_ROOT / target).resolve()
    return rel_to_root


def test_all_scene_manifests_are_valid() -> None:
    manifests = sorted((REPO_ROOT / "scenes").glob("*/scene_manifest.json"))
    assert len(manifests) >= 3
    for manifest in manifests:
        errors = validate_manifest(manifest)
        assert not errors, f"{manifest.relative_to(REPO_ROOT)} failed validation: {errors}"


def test_ci_workflow_contains_required_gates() -> None:
    ci_path = REPO_ROOT / ".github" / "workflows" / "ci.yml"
    assert ci_path.is_file()
    ci_text = ci_path.read_text(encoding="utf-8")
    for token in (
        "concurrency:",
        "cancel-in-progress: true",
        "uv run ruff check .",
        "uv run ruff format --check .",
        "tools.manifest_tool validate",
        "uv run pytest -v",
    ):
        assert token in ci_text, f"Missing CI requirement `{token}` in {ci_path}"


def test_core_docs_links_and_images_resolve() -> None:
    broken: list[str] = []
    for rel_doc in DOC_FILES:
        doc_path = REPO_ROOT / rel_doc
        assert doc_path.is_file(), f"Missing core doc: {rel_doc}"
        text = doc_path.read_text(encoding="utf-8")
        for raw_target in _iter_doc_targets(text):
            resolved = _resolve_doc_target(doc_path, raw_target)
            if resolved is not None and not resolved.exists():
                broken.append(f"{rel_doc} -> `{raw_target}`")
    assert not broken, "Broken relative links/images found:\n" + "\n".join(broken)
