import json
from pathlib import Path

import pytest

from spendnice.scripts.export_openapi import main, openapi_json


def test_contract_is_complete_and_stable() -> None:
    contract = json.loads(openapi_json())
    assert openapi_json() == openapi_json()
    for path, operations in contract["paths"].items():
        assert path.startswith("/api/v1/")
        for operation in operations.values():
            assert "operationId" in operation
            statuses = operation["responses"].keys()
            assert {"4XX", "5XX"} <= statuses
            # 302 and 303: links the browser follows, such as a download or Google sign-in.
            assert any(status in statuses for status in ("200", "201", "202", "204", "302", "303"))


def test_writes_to_a_file_or_stdout(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    target = tmp_path / "openapi.json"
    main([str(target)])
    main([])
    assert target.read_text(encoding="utf-8") == capsys.readouterr().out == openapi_json()
