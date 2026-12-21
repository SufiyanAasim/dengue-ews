"""Static audit: forbidden imports, hardcoded arrays, mock responses, Lorem/TODO."""

from __future__ import annotations

import ast
from pathlib import Path

from dengue_ews.verification import scipy_checks  # noqa: F401  (just ensuring package imports)

FORBIDDEN_MODS = ("scipy", "sklearn", "scikit_learn", "statsmodels")
FORBIDDEN_NP_ATTRS = ("interp", "polyfit", "polyval", "trapz", "trapezoid", "gradient", "roots")


def main() -> None:
    for sub in ("numerics", "model", "forecast"):
        for py_file in Path(f"src/dengue_ews/{sub}").rglob("*.py"):
            tree = ast.parse(py_file.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        assert not alias.name.startswith(FORBIDDEN_MODS), (
                            f"Forbidden import {alias.name} in {py_file}"
                        )
                elif isinstance(node, ast.ImportFrom) and node.module:
                    assert not node.module.startswith(FORBIDDEN_MODS), (
                        f"Forbidden import {node.module} in {py_file}"
                    )
                elif isinstance(node, ast.Attribute) and node.attr in FORBIDDEN_NP_ATTRS:
                    if isinstance(node.value, ast.Name) and node.value.id in ("np", "numpy"):
                        raise AssertionError(f"Forbidden numpy.{node.attr} in {py_file}")

    for py_file in Path("src/dengue_ews/api").rglob("*.py"):
        tree = ast.parse(py_file.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.List | ast.Tuple) and len(node.elts) >= 4:
                all_num = all(
                    isinstance(el, ast.Constant) and isinstance(el.value, int | float)
                    for el in node.elts
                )
                assert not all_num, f"Hardcoded numeric array in {py_file}"

    for root in (Path("src"), Path("frontend/src")):
        for p in root.rglob("*"):
            if not p.is_file() or p.suffix not in {".py", ".ts", ".tsx"}:
                continue
            txt = p.read_text(encoding="utf-8", errors="ignore")
            for bad in ("Lorem ipsum", "TODO", "FIXME"):
                assert bad not in txt, f"Placeholder {bad!r} in {p}"

    print("Static audit passed: 0 forbidden imports, 0 hardcoded arrays, 0 placeholders.")


if __name__ == "__main__":
    main()
