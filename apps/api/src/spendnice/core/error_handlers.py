"""Turn exceptions into the error envelope. The one place errors are caught and logged."""

from collections.abc import Mapping, Sequence
from http import HTTPStatus
from typing import Any

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy.exc import IntegrityError
from starlette.exceptions import HTTPException
from starlette.requests import Request
from starlette.responses import Response

from spendnice.core.errors import (
    USER_MESSAGES,
    AppError,
    ErrorCode,
    FieldMessage,
    RateLimitError,
)
from spendnice.core.logging import get_logger
from spendnice.core.request_context import current_request_id

log = get_logger(__name__)

_NOTABLE_STATUSES = frozenset({401, 403, 429})
_CODE_BY_HTTP_STATUS = {
    401: ErrorCode.UNAUTHENTICATED,
    403: ErrorCode.FORBIDDEN,
    404: ErrorCode.NOT_FOUND,
    405: ErrorCode.NOT_FOUND,
    413: ErrorCode.PAYLOAD_TOO_LARGE,
    429: ErrorCode.RATE_LIMITED,
}
# Pydantic's own wording is written for developers. Our validators raise ValueErrors whose
# text is meant for users, so only those messages are passed on.
_MESSAGE_BY_PYDANTIC_TYPE = {
    "missing": "This field is required.",
    "extra_forbidden": "This field isn't allowed.",
}


class ErrorBody(BaseModel):
    code: ErrorCode
    message: str
    # Plain strings too: Pydantic's own checks have general messages.
    field_errors: dict[str, FieldMessage | str]
    request_id: str | None


class ErrorEnvelope(BaseModel):
    """The body of every non-2xx API response."""

    error: ErrorBody


def register_error_handlers(app: FastAPI) -> None:
    """Send every exception FastAPI sees through `response_for`."""

    async def handle(_: Request, exc: Exception) -> Response:
        return response_for(exc)

    for exception_type in (AppError, RequestValidationError, HTTPException, IntegrityError):
        app.add_exception_handler(exception_type, handle)


def response_for(exc: Exception) -> Response:
    """Log an exception at the right level and build its response."""
    match exc:
        case AppError():
            return _app_error(exc)
        case RequestValidationError():
            fields = _field_errors(exc.errors())
            log.info("request.validation_failed", fields=sorted(fields))
            return _envelope(422, ErrorCode.VALIDATION_FAILED, field_errors=fields)
        case HTTPException():
            return _http_exception(exc)
        case IntegrityError():
            # No exc_info: the driver's message quotes the conflicting values.
            constraint = getattr(exc.orig.__cause__, "constraint_name", None) if exc.orig else None
            log.error("request.integrity_error_untranslated", constraint=constraint)
            return _envelope(409, ErrorCode.CONFLICT)
        case _:
            log.error("request.failed", exc_info=exc)
            return _envelope(500, ErrorCode.INTERNAL)


def _app_error(exc: AppError) -> Response:
    if not exc.expose:
        log.error("request.failed", code=exc.code, reason=exc.message, exc_info=exc, **exc.meta)
        return _envelope(exc.status_code, ErrorCode(exc.code), message=USER_MESSAGES[exc.code])
    write = log.warning if exc.status_code in _NOTABLE_STATUSES else log.info
    write("request.rejected", code=exc.code, reason=exc.message, **exc.meta)
    headers = {"Retry-After": str(exc.retry_after)} if isinstance(exc, RateLimitError) else None
    return _envelope(
        exc.status_code,
        exc.code,
        message=exc.user_message,
        field_errors=exc.field_errors,
        headers=headers,
    )


def _http_exception(exc: HTTPException) -> Response:
    """Handle errors raised by the framework itself, such as an unknown route."""
    fallback = ErrorCode.INTERNAL if exc.status_code >= 500 else ErrorCode.VALIDATION_FAILED
    code = _CODE_BY_HTTP_STATUS.get(exc.status_code, fallback)
    log.info("request.rejected", code=code, reason=HTTPStatus(exc.status_code).phrase)
    return _envelope(exc.status_code, code, headers=exc.headers)


def _envelope(
    status_code: int,
    code: ErrorCode,
    *,
    message: str | None = None,
    field_errors: Mapping[str, str] | None = None,
    headers: Mapping[str, str] | None = None,
) -> Response:
    body = ErrorEnvelope(
        error=ErrorBody(
            code=code,
            message=message or USER_MESSAGES[code],
            field_errors=dict(field_errors or {}),
            request_id=current_request_id(),
        )
    )
    return JSONResponse(body.model_dump(mode="json"), status_code, headers=headers)


def _field_errors(errors: Sequence[Any]) -> dict[str, str]:
    # `Any`: FastAPI types validation errors as untyped dicts.
    result: dict[str, str] = {}
    for error in errors:
        # loc is ("body", "amount") or ("query", "page"); the first part is where it came from.
        name = ".".join(str(part) for part in error["loc"][1:]) or str(error["loc"][0])
        result.setdefault(name, _field_message(error))
    return result


def _field_message(error: Mapping[str, Any]) -> str:
    raised = error.get("ctx", {}).get("error")
    if error["type"] == "value_error" and isinstance(raised, ValueError):
        return str(raised)
    return _MESSAGE_BY_PYDANTIC_TYPE.get(error["type"], "Check this value.")
