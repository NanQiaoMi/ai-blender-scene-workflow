"""Build records: is an ``asset.blend`` the product of today's sources? (pure Python)

File times cannot answer that: copying, unzipping or checking out a branch rewrites them, so an
old model can look newer than the code it no longer matches. Each build therefore writes
``asset.build.json`` next to ``asset.blend`` with

* ``sources``: one hash over ``build.py`` and every repo module it imports, directly or not;
* ``blend_sha256``: the hash of the saved model, so a model swapped in from elsewhere shows up.

A model without a record counts as stale: nobody can say what it was built from.

The record describes the files on disk. Build in a fresh Blender process (every tool here does):
a long-lived session keeps modules it imported before an edit and would record the new files.
"""

from __future__ import annotations

import ast
import hashlib
import json
from collections.abc import Iterator
from functools import lru_cache
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
STAMP_NAME = "asset.build.json"
STAMP_VERSION = 1

_REPO_PACKAGES = ("blender_lib", "scenes", "tools")
#: Used only after the save (verdict, this record); never shape the mesh.
_REPORT_ONLY = {
    "blender_lib/asset_qa.py",
    "blender_lib/build_stamp.py",
    "blender_lib/detail_metrics.py",
}
_HARNESS = "blender_lib/kits/harness.py"
_PIECES = "blender_lib/kits/pieces.py"
#: Imports every outdoor kit just to fill the piece table (see ``_kit_piece``).
_REGISTRY_FN = "_register_outdoor"


def _module_file(root: Path, dotted: str) -> Path | None:
    base = root.joinpath(*dotted.split("."))
    for path in (base.with_suffix(".py"), base / "__init__.py"):
        if path.is_file():
            return path
    return None


def _walk(node: ast.AST, skip_fn: str | None) -> Iterator[ast.AST]:
    for child in ast.iter_child_nodes(node):
        if isinstance(child, ast.FunctionDef) and child.name == skip_fn:
            continue
        yield child
        yield from _walk(child, skip_fn)


def _source(path: Path) -> bytes:
    # Newlines normalised: the same commit checks out as CRLF or LF.
    return path.read_bytes().replace(b"\r\n", b"\n")


@lru_cache(maxsize=4096)
def _scan(
    path: Path, root: Path, skip_fn: str | None, size: int, mtime_ns: int
) -> tuple[str, frozenset[Path]]:
    """(content hash, repo files imported anywhere in ``path``, functions included)."""
    data = _source(path)
    names: set[str] = set()
    for node in _walk(ast.parse(data), skip_fn):
        if isinstance(node, ast.Import):
            names.update(a.name for a in node.names)
        elif isinstance(node, ast.ImportFrom):
            base = node.module or ""
            if node.level:
                folder = path.parents[node.level - 1].relative_to(root)
                base = ".".join([*folder.parts, *([base] if base else [])])
            for alias in node.names:
                # `from package import module` needs the module, not the whole package.
                full = f"{base}.{alias.name}"
                names.add(full if _module_file(root, full) else base)
    found = {_module_file(root, n) for n in names if n.split(".")[0] in _REPO_PACKAGES}
    return hashlib.sha256(data).hexdigest(), frozenset(p for p in found if p is not None)


def _load(path: Path, root: Path, skip_fn: str | None = None) -> tuple[str, frozenset[Path]]:
    st = path.stat()  # size and time only key the in-process cache
    return _scan(path, root, skip_fn, st.st_size, st.st_mtime_ns)


def _kit_piece(build_py: Path, root: Path) -> str | None:
    """The one kit piece a generated shim builds; ``None`` for scripts that do anything else."""
    if {p.relative_to(root).as_posix() for p in _load(build_py, root)[1]} != {_HARNESS}:
        return None
    for node in ast.parse(_source(build_py)).body:
        if (
            isinstance(node, ast.Assign)
            and [getattr(t, "id", None) for t in node.targets] == ["PIECE"]
            and isinstance(node.value, ast.Constant)
        ):
            return str(node.value.value)
    return None


def _piece_file(piece: str) -> Path | None:
    from blender_lib.kits import pieces

    pieces._register_outdoor()
    builder = pieces.PIECES.get(piece)
    return Path(builder.__code__.co_filename).resolve() if builder else None


def source_files(build_py: Path, root: Path = ROOT) -> list[Path]:
    """``build.py`` plus every repo module that can shape its mesh, sorted by path.

    A generated kit shim depends on the module of its own piece, not on every kit in the piece
    table; a hand-written script gets the full import closure.
    """
    build_py = build_py.resolve()
    root = root.resolve()
    todo = [build_py]
    skip: str | None = None
    # A script outside the repo (unit tests) has no repo-relative layout to narrow by.
    piece = _kit_piece(build_py, root)
    piece_file = _piece_file(piece) if piece else None
    if piece_file is not None:
        todo.append(piece_file)
        skip = _REGISTRY_FN
    seen: set[Path] = set()
    while todo:
        path = todo.pop()
        rel = path.relative_to(root).as_posix() if path.is_relative_to(root) else ""
        if path in seen or rel in _REPORT_ONLY:
            continue
        seen.add(path)
        todo.extend(_load(path, root, skip if rel == _PIECES else None)[1])
    return sorted(seen)


def source_fingerprint(build_py: Path, root: Path = ROOT) -> str:
    """One hash over the content of :func:`source_files`; independent of location and times."""
    build_py = build_py.resolve()
    root = root.resolve()
    digest = hashlib.sha256()
    for path in source_files(build_py, root):
        name = "build.py" if path == build_py else path.relative_to(root).as_posix()
        digest.update(f"{name}\0{_load(path, root)[0]}\n".encode())
    return digest.hexdigest()


def _file_sha256(path: Path) -> str:
    with path.open("rb") as fh:
        return hashlib.file_digest(fh, "sha256").hexdigest()


def stamp_path(blend_path: Path) -> Path:
    return blend_path.with_name(STAMP_NAME)


def write_stamp(blend_path: Path, sources: str | None = None) -> Path | None:
    """Record what ``blend_path`` was built from. No-op unless it is an asset with a script.

    Pass ``sources`` when the fingerprint was taken before the build started.
    """
    build_py = blend_path.with_name("build.py")
    if blend_path.name != "asset.blend" or not build_py.is_file():
        return None
    out = stamp_path(blend_path)
    record = {
        "version": STAMP_VERSION,
        "sources": sources or source_fingerprint(build_py),
        "blend_sha256": _file_sha256(blend_path),
    }
    out.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    return out


def _read_stamp(blend_path: Path) -> dict[str, Any] | None:
    try:
        data = json.loads(stamp_path(blend_path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) and data.get("version") == STAMP_VERSION else None


def stale_reason(build_py: Path, blend_path: Path) -> str | None:
    """Why ``blend_path`` must be rebuilt, or ``None`` when it matches its sources."""
    if not blend_path.is_file():
        return "missing_blend"
    if not build_py.is_file():
        return None
    stamp = _read_stamp(blend_path)
    if stamp is None:
        return "no_build_record"
    if stamp.get("sources") != source_fingerprint(build_py):
        return "source_changed"
    if stamp.get("blend_sha256") != _file_sha256(blend_path):
        return "blend_changed"
    return None
