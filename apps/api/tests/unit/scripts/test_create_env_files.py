import json
from pathlib import Path

from spendnice.scripts.create_env_files import REPO_ROOT, TARGETS, create_missing, fill_placeholders


def test_replaces_every_placeholder_with_a_fresh_key() -> None:
    template = (
        'APP_ENCRYPTION_KEYS={"k1":"change-me"}\nAUDIT_HASH_KEY=change-me\n# note\nENV=local\n'
    )
    first, second = fill_placeholders(template), fill_placeholders(template)
    assert "change-me" not in first
    assert first != second
    assert first.endswith("# note\nENV=local\n")
    json.loads(first.splitlines()[0].partition("=")[2])


def test_creates_missing_files_and_never_overwrites(tmp_path: Path) -> None:
    for example in TARGETS:
        path = tmp_path / example
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("ENV=local\n", encoding="utf-8")
    kept = tmp_path / "apps/api/.env"
    kept.write_text("MINE=1\n", encoding="utf-8")

    results = create_missing(tmp_path)

    assert results["apps/api/.env"] is False
    assert results["apps/web/.env.local"] is True
    assert kept.read_text(encoding="utf-8") == "MINE=1\n"


def test_examples_exist() -> None:
    assert all((REPO_ROOT / example).is_file() for example in TARGETS)
