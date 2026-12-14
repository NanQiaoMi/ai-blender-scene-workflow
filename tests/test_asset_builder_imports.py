"""Regression guard: cross-asset imports inside `scenes/*/assets/*/build.py` stay valid."""

from __future__ import annotations

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _top_level_exports(py_path: Path) -> set[str]:
    tree = ast.parse(py_path.read_text(encoding="utf-8"))
    exports: set[str] = set()
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            exports.add(node.name)
        elif isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name):
                    exports.add(target.id)
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            exports.add(node.target.id)
        elif isinstance(node, ast.ImportFrom):
            for alias in node.names:
                exports.add(alias.asname or alias.name)
    return exports


def test_cross_asset_builder_imports_exist() -> None:
    """Every `from scenes.<scene>.assets.<mod>... import <name>` must resolve cleanly."""
    broken: list[str] = []
    for build_py in sorted((ROOT / "scenes").glob("*/assets/*/build.py")):
        tree = ast.parse(build_py.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if not isinstance(node, ast.ImportFrom) or not node.module:
                continue
            parts = node.module.split(".")
            if len(parts) < 4 or parts[0] != "scenes" or parts[2] != "assets":
                continue
            target_file = ROOT.joinpath(*parts).with_suffix(".py")
            if not target_file.is_file():
                rel = build_py.relative_to(ROOT)
                broken.append(f"{rel}: missing module `{node.module}`")
                continue
            exports = _top_level_exports(target_file)
            for alias in node.names:
                if alias.name != "*" and alias.name not in exports:
                    rel = build_py.relative_to(ROOT)
                    broken.append(f"{rel}: `{alias.name}` missing from `{node.module}`")
    assert broken == [], "Broken cross-asset imports:\n" + "\n".join(broken)
