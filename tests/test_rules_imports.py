"""AST-based guard enforcing standing rule (a): no ready-made solvers/optimisers/libraries."""

from __future__ import annotations

import ast
from pathlib import Path

SRC_ROOT = Path(__file__).resolve().parents[1] / "src" / "dengue_ews"
RESTRICTED_PACKAGES = ("numerics", "model", "forecast")

FORBIDDEN_TOP_LEVEL_IMPORTS = frozenset({"scipy", "sklearn", "statsmodels"})

FORBIDDEN_NUMPY_ATTRS = frozenset(
    {
        "interp",
        "polyfit",
        "polyval",
        "trapz",
        "trapezoid",
        "gradient",
        "roots",
    }
)

FORBIDDEN_NUMPY_LINALG_ATTRS = frozenset({"solve", "lstsq", "inv", "pinv"})


def _dotted_name(node: ast.AST) -> list[str] | None:
    """Return dotted attribute chain for Name/Attribute nodes, or None."""
    parts: list[str] = []
    cur: ast.AST | None = node
    while isinstance(cur, ast.Attribute):
        parts.append(cur.attr)
        cur = cur.value
    if isinstance(cur, ast.Name):
        parts.append(cur.id)
        parts.reverse()
        return parts
    return None


def find_rule_violations(path: Path) -> list[str]:
    """Parse a Python file and return any standing-rule (a) violations."""
    source = path.read_text(encoding="utf-8")
    tree = ast.parse(source, filename=str(path))

    violations: list[str] = []
    numpy_aliases: set[str] = set()
    linalg_aliases: set[str] = set()
    forbidden_direct_names: set[str] = set()

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                top = alias.name.split(".")[0]
                asname = alias.asname or alias.name.split(".")[0]
                if top in FORBIDDEN_TOP_LEVEL_IMPORTS:
                    violations.append(
                        f"{path.name}:{node.lineno}: forbidden import '{alias.name}'"
                    )
                if alias.name == "numpy":
                    numpy_aliases.add(asname)
                elif alias.name == "numpy.linalg":
                    linalg_aliases.add(asname)

        elif isinstance(node, ast.ImportFrom):
            module = node.module or ""
            top = module.split(".")[0]
            if top in FORBIDDEN_TOP_LEVEL_IMPORTS:
                violations.append(
                    f"{path.name}:{node.lineno}: forbidden import from '{module}'"
                )
            elif module == "numpy":
                for alias in node.names:
                    asname = alias.asname or alias.name
                    if alias.name in FORBIDDEN_NUMPY_ATTRS:
                        forbidden_direct_names.add(asname)
                        violations.append(
                            f"{path.name}:{node.lineno}: forbidden numpy import '{alias.name}'"
                        )
                    elif alias.name == "linalg":
                        linalg_aliases.add(asname)
            elif module == "numpy.linalg":
                for alias in node.names:
                    asname = alias.asname or alias.name
                    if alias.name in FORBIDDEN_NUMPY_LINALG_ATTRS:
                        forbidden_direct_names.add(asname)
                        violations.append(
                            f"{path.name}:{node.lineno}: forbidden numpy.linalg import "
                            f"'{alias.name}'"
                        )

    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            chain = _dotted_name(node.func)
            if not chain:
                continue
            if len(chain) == 1 and chain[0] in forbidden_direct_names:
                violations.append(
                    f"{path.name}:{node.lineno}: forbidden call '{chain[0]}'"
                )
            elif len(chain) == 2 and chain[0] in numpy_aliases:
                if chain[1] in FORBIDDEN_NUMPY_ATTRS:
                    violations.append(
                        f"{path.name}:{node.lineno}: forbidden call '{'.'.join(chain)}'"
                    )
            elif len(chain) == 3 and chain[0] in numpy_aliases and chain[1] == "linalg":
                if chain[2] in FORBIDDEN_NUMPY_LINALG_ATTRS:
                    violations.append(
                        f"{path.name}:{node.lineno}: forbidden call '{'.'.join(chain)}'"
                    )
            elif len(chain) == 2 and chain[0] in linalg_aliases:
                if chain[1] in FORBIDDEN_NUMPY_LINALG_ATTRS:
                    violations.append(
                        f"{path.name}:{node.lineno}: forbidden call '{'.'.join(chain)}'"
                    )

    return violations


def test_no_forbidden_imports_or_calls_in_core_packages() -> None:
    """Verify numerics/, model/, and forecast/ obey standing rule (a)."""
    all_violations: list[str] = []
    checked_files = 0
    for pkg in RESTRICTED_PACKAGES:
        pkg_dir = SRC_ROOT / pkg
        assert pkg_dir.is_dir(), f"Expected package directory missing: {pkg_dir}"
        for py_file in sorted(pkg_dir.rglob("*.py")):
            checked_files += 1
            all_violations.extend(find_rule_violations(py_file))

    assert checked_files >= len(RESTRICTED_PACKAGES)
    assert not all_violations, "Standing rule (a) violations:\n" + "\n".join(all_violations)
