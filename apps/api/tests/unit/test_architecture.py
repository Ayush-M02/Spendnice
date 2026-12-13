"""Rules import-linter cannot express without listing every module by hand."""

import grimp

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
