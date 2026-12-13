import logging

import pytest
from pydantic import TypeAdapter, ValidationError
from tests.support import ReadLogs, make_settings

from spendnice.core.config import Environment
from spendnice.core.logging import REDACTED, configure_logging, get_logger
from spendnice.core.request_context import current_request_id, current_user_id, log_context

SENSITIVE_KEYS = [
    "password",
    "pdf_password",
    "session_token",
    "client_secret",
    "Cookie",
    "Authorization",
    "email",
    "phone",
    "description",
    "amount_paise",
    "balance",
]


@pytest.mark.parametrize("key", SENSITIVE_KEYS)
def test_redacts_sensitive_keys_at_any_depth(key: str, log_lines: ReadLogs) -> None:
    get_logger("test").info("thing.happened", **{key: "leak-1"}, nested=[{"in": {key: "leak-2"}}])
    (line,) = log_lines()
    assert line[key] == REDACTED
    assert line["nested"] == [{"in": {key: REDACTED}}]


def test_lines_carry_standard_fields_and_context(log_lines: ReadLogs) -> None:
    with log_context(request_id="req-12345", user_id="u1", job_id=None):
        assert (current_request_id(), current_user_id()) == ("req-12345", "u1")
        get_logger("test").info("thing.happened", count=2)
    (line,) = log_lines()
    assert line | {"timestamp": ""} == {
        "event": "thing.happened",
        "level": "info",
        "logger": "test",
        "service": "api",
        "env": "test",
        "version": "dev",
        "request_id": "req-12345",
        "user_id": "u1",
        "count": 2,
        "timestamp": "",
    }
    assert current_request_id() is None


def test_library_logs_share_the_format(log_lines: ReadLogs) -> None:
    logging.getLogger("uvicorn.error").warning("something %s", "odd")
    logging.getLogger("uvicorn.access").warning("GET /secret?token=x")
    (line,) = log_lines()
    assert (line["event"], line["service"]) == ("something odd", "api")


def test_job_arguments_never_reach_the_logs(log_lines: ReadLogs) -> None:
    logging.getLogger("procrastinate.worker").error(
        "Job imports.extract[1](key='leak') failed", extra={"action": "job_error"}
    )
    (line,) = log_lines()
    assert line["event"] == "procrastinate.job_error"
    assert "leak" not in str(line)


def test_tracebacks_hide_messages_that_quote_data(log_lines: ReadLogs) -> None:
    try:
        try:
            TypeAdapter(int).validate_python("leak")
        except ValidationError as exc:
            raise RuntimeError("wrapper") from exc
    except RuntimeError as exc:
        get_logger("test").error("thing.failed", exc_info=exc)
    (line,) = log_lines()
    text = str(line["exception"])
    assert "leak" not in text.replace('validate_python("leak")', "")
    assert "[message hidden]" in text
    assert "RuntimeError: wrapper" in text


def test_local_logs_are_readable_text(capsys: pytest.CaptureFixture[str]) -> None:
    configure_logging(make_settings(env=Environment.LOCAL), service="worker")
    get_logger("test").info("thing.happened")
    out = capsys.readouterr().out
    assert "thing.happened" in out
    assert not out.startswith("{")
