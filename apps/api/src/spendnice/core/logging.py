"""One log format for our code, uvicorn, SQLAlchemy and Procrastinate, with redaction.

Rules on what may be logged: ERROR_HANDLING_AND_LOGGING.md §5.
"""

import logging
import re
import sys
import traceback
from typing import Literal

import structlog
from structlog.typing import EventDict, ExcInfo, Processor, WrappedLogger

from spendnice.core.config import Settings

REDACTED = "[REDACTED]"
_SENSITIVE_KEY = re.compile(
    r"password|token|secret|cookie|authorization|email|phone|description|amount|balance",
    re.IGNORECASE,
)
# Their messages quote the offending values: row contents, bound parameters, user input.
_MESSAGE_HIDDEN_MODULES = ("sqlalchemy", "asyncpg", "psycopg", "pydantic", "pydantic_core")


def get_logger(name: str) -> structlog.stdlib.BoundLogger:
    """Return a logger. Event names are dotted and past tense: `transaction.created`."""
    return structlog.stdlib.get_logger(name)


def configure_logging(settings: Settings, *, service: Literal["api", "worker"]) -> None:
    """Route all logging through structlog to stdout."""

    def add_service_fields(_: WrappedLogger, __: str, event_dict: EventDict) -> EventDict:
        event_dict["service"] = service
        event_dict["env"] = settings.env.value
        event_dict["version"] = settings.app_version
        return event_dict

    shared: list[Processor] = [
        structlog.contextvars.merge_contextvars,
        structlog.stdlib.add_logger_name,
        structlog.stdlib.add_log_level,
        structlog.processors.TimeStamper(fmt="iso", utc=True),
        add_service_fields,
        redact_sensitive,
        structlog.processors.ExceptionRenderer(format_exception),
    ]
    renderer: Processor = (
        structlog.processors.JSONRenderer()
        if settings.logs_json
        else structlog.dev.ConsoleRenderer()
    )
    structlog.configure(
        processors=[
            structlog.stdlib.filter_by_level,
            *shared,
            structlog.stdlib.ProcessorFormatter.wrap_for_formatter,
        ],
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=False,
    )
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(
        structlog.stdlib.ProcessorFormatter(
            foreign_pre_chain=[hide_job_arguments, *shared],
            processors=[structlog.stdlib.ProcessorFormatter.remove_processors_meta, renderer],
        )
    )
    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(settings.log_level)
    _tame_libraries()


def _tame_libraries() -> None:
    for name in ("uvicorn", "uvicorn.error", "uvicorn.access"):
        logger = logging.getLogger(name)
        logger.handlers = []
        logger.propagate = True
    # Our access log replaces uvicorn's, which would record raw paths and query strings.
    logging.getLogger("uvicorn.access").disabled = True
    # Likewise for WebSocket handshakes, which uvicorn logs with the address and raw path.
    logging.getLogger("uvicorn.error").addFilter(_is_not_websocket_access)
    # httpx and the AWS libraries log full URLs; Procrastinate logs job arguments.
    for name in ("procrastinate", "httpx", "botocore", "aiobotocore", "boto3", "urllib3"):
        logging.getLogger(name).setLevel(logging.WARNING)


def _is_not_websocket_access(record: logging.LogRecord) -> bool:
    return not str(record.msg).startswith('%s - "WebSocket %s"')


def redact_sensitive(_: WrappedLogger, __: str, event_dict: EventDict) -> EventDict:
    """Safety net: blank any value whose key looks sensitive, at any depth."""
    return {key: _redact(key, value) for key, value in event_dict.items()}


def _redact(key: object, value: object) -> object:
    if isinstance(key, str) and _SENSITIVE_KEY.search(key):
        return REDACTED
    if isinstance(value, dict):
        return {k: _redact(k, v) for k, v in value.items()}
    if isinstance(value, list | tuple):
        return [_redact(None, item) for item in value]
    return value


def hide_job_arguments(_: WrappedLogger, __: str, event_dict: EventDict) -> EventDict:
    """Replace Procrastinate's messages, which spell out every job argument."""
    record = event_dict.get("_record")
    if isinstance(record, logging.LogRecord) and record.name.startswith("procrastinate"):
        event_dict["event"] = f"procrastinate.{getattr(record, 'action', 'message')}"
    return event_dict


def format_exception(exc_info: ExcInfo) -> str:
    """Format a traceback, hiding messages from libraries that quote data in them."""
    parts: list[str] = []
    exc: BaseException | None = exc_info[1]
    seen: set[int] = set()
    while exc is not None and id(exc) not in seen:
        seen.add(id(exc))
        module = type(exc).__module__
        hidden = module.split(".")[0] in _MESSAGE_HIDDEN_MODULES
        message = "[message hidden]" if hidden else str(exc)
        frames = "".join(traceback.format_tb(exc.__traceback__))
        parts.append(f"{frames}{module}.{type(exc).__qualname__}: {message}")
        exc = exc.__cause__ or (None if exc.__suppress_context__ else exc.__context__)
    return "\ncaused:\n".join(reversed(parts))
