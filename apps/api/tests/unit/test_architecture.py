"""Rules that import-linter and ruff cannot express."""

import ast
from pathlib import Path

import grimp

import spendnice

MODULES = "spendnice.modules"
# Alembic needs every model class, which modules do not re-export.
ALLOWED_IMPORTERS = {"spendnice.db.models"}


def owner(name: str) -> str | None:
    """Return `spendnice.modules.x` for anything inside it."""
    parts = name.split(".")
    return ".".join(parts[:3]) if name.startswith(f"{MODULES}.") else None


def test_modules_are_imported_only_through_their_package() -> None:
    graph = grimp.build_graph("spendnice")
    violations = [
        f"{importer} imports {module}"
        for module in graph.modules
        if owner(module) not in (None, module)
        for importer in graph.find_modules_that_directly_import(module)
        if owner(importer) != owner(module) and importer not in ALLOWED_IMPORTERS
    ]
    assert violations == []


def uses_of_float(tree: ast.AST) -> list[int]:
    """Return the lines that mention `float`, as a call or a type."""
    return sorted(
        node.lineno for node in ast.walk(tree) if isinstance(node, ast.Name) and node.id == "float"
    )


def test_modules_never_use_float() -> None:
    # Ruff's banned-api ignores builtins. Money is integer paise; ratios use core.money.
    root = Path(spendnice.__file__).parent / "modules"
    violations = [
        f"{path.relative_to(root)}:{line}"
        for path in root.rglob("*.py")
        for line in uses_of_float(ast.parse(path.read_text(encoding="utf-8")))
    ]
    assert violations == []


def test_float_check_catches_calls_and_types() -> None:
    assert uses_of_float(ast.parse("a = float('1')\nb: float = 1\nc = int(1)")) == [1, 2]
