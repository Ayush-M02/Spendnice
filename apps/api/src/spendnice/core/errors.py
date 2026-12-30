"""The error hierarchy and all user-facing error copy (ERROR_HANDLING_AND_LOGGING.md §1)."""

from collections.abc import Mapping
from enum import StrEnum
from typing import ClassVar, Final

from pydantic import GetJsonSchemaHandler
from pydantic.json_schema import JsonSchemaValue
from pydantic_core import CoreSchema


class ErrorCode(StrEnum):
    VALIDATION_FAILED = "VALIDATION_FAILED"
    UNAUTHENTICATED = "UNAUTHENTICATED"
    INVALID_CREDENTIALS = "INVALID_CREDENTIALS"
    LINK_EXPIRED = "LINK_EXPIRED"
    FORBIDDEN = "FORBIDDEN"
    NOT_FOUND = "NOT_FOUND"
    CONFLICT = "CONFLICT"
    EMAIL_TAKEN = "EMAIL_TAKEN"
    EMAIL_REGISTERED = "EMAIL_REGISTERED"
    SIGN_IN_TO_CONFIRM = "SIGN_IN_TO_CONFIRM"
    RATE_LIMITED = "RATE_LIMITED"
    PAYLOAD_TOO_LARGE = "PAYLOAD_TOO_LARGE"
    RECEIPT_STORAGE_FULL = "RECEIPT_STORAGE_FULL"
    EXPORT_TOO_LARGE = "EXPORT_TOO_LARGE"
    UNSUPPORTED_FILE = "UNSUPPORTED_FILE"
    IMPORT_PASSWORD_REQUIRED = "IMPORT_PASSWORD_REQUIRED"  # noqa: S105 - a code, not a password
    IMPORT_PASSWORD_WRONG = "IMPORT_PASSWORD_WRONG"  # noqa: S105
    IMPORT_NO_ROWS = "IMPORT_NO_ROWS"
    IMPORT_TOO_MANY_ROWS = "IMPORT_TOO_MANY_ROWS"
    IMPORT_IN_PROGRESS = "IMPORT_IN_PROGRESS"
    EXTERNAL_SERVICE = "EXTERNAL_SERVICE"
    INTERNAL = "INTERNAL"


class FieldMessage(StrEnum):
    """Text shown beside a form field. The web forms get it through the generated client."""

    EMAIL_INVALID = "Enter an email like name@example.com."
    EMAIL_UNCHANGED = "That's already your email."
    NAME_MISSING = "Enter your name."
    NAME_TOO_LONG = "Use 80 characters or fewer."
    PHONE_INVALID = "Use a 10-digit Indian mobile number."
    CITY_TOO_LONG = "Use 60 characters or fewer."
    CONTROL_CHARACTERS = "Remove any special control characters."
    PASSWORD_MISSING = "Enter your password."  # noqa: S105 - copy, not passwords
    PASSWORD_TOO_SHORT = "Use at least 12 characters."  # noqa: S105
    PASSWORD_TOO_LONG = "Use 128 characters or fewer."  # noqa: S105
    PASSWORD_WRONG = "That isn't your current password."  # noqa: S105
    PASSWORD_BREACHED = "This password has appeared in a data breach. Choose a different one."  # noqa: S105
    # Only the web form can check this one: the second password is never sent.
    PASSWORDS_DIFFER = "Passwords don't match."
    DELETE_NOT_CONFIRMED = "Type DELETE to confirm."
    # Manual entry (PRODUCT_SPEC.md §5.1)
    AMOUNT_MISSING = "Enter an amount."
    AMOUNT_INVALID = "Enter an amount like 450 or 450.50."
    AMOUNT_NOT_POSITIVE = "Amount must be more than ₹0."
    AMOUNT_TOO_LARGE = "That looks too large. Check the amount."
    CATEGORY_MISSING = "Choose a category."
    OTHER_NAME_TOO_LONG = "Use 40 characters or fewer."
    OTHER_NAME_NOT_ALLOWED = "Only Others and Other income take a name."
    PAYMENT_METHOD_MISSING = "Choose a payment method."
    DATE_MISSING = "Pick a date."
    DATE_IN_FUTURE = "Date can't be in the future."
    DATE_TOO_EARLY = "Date is too far back."
    DATE_RANGE_REVERSED = "The start date must be on or before the end date."

    @classmethod
    def __get_pydantic_json_schema__(
        cls, core_schema: CoreSchema, handler: GetJsonSchemaHandler
    ) -> JsonSchemaValue:
        # Names the generated constants: `FieldMessage.EMAIL_INVALID`.
        reference = handler(core_schema)
        schema = handler.resolve_ref_schema(reference)
        schema["x-enum-varnames"] = [message.name for message in cls]
        return reference


# User-facing error text lives only here and in FieldMessage. Copy matches PRODUCT_SPEC.md.
USER_MESSAGES: Final[Mapping[ErrorCode, str]] = {
    ErrorCode.VALIDATION_FAILED: "Check the highlighted fields.",
    ErrorCode.UNAUTHENTICATED: "Please sign in to continue.",
    ErrorCode.INVALID_CREDENTIALS: "Email or password is incorrect.",
    ErrorCode.LINK_EXPIRED: "This link has expired or was already used.",
    ErrorCode.FORBIDDEN: "You can't do that.",
    ErrorCode.NOT_FOUND: "We couldn't find that.",
    ErrorCode.CONFLICT: "That conflicts with something already saved. Refresh and try again.",
    ErrorCode.EMAIL_TAKEN: "Another account now uses this email, so we can't move yours to it.",
    ErrorCode.EMAIL_REGISTERED: "An account with this email already exists. Sign in instead.",
    ErrorCode.SIGN_IN_TO_CONFIRM: (
        "Sign in to the account that asked for this change, then open the link again."
    ),
    ErrorCode.RATE_LIMITED: "Too many attempts. Wait a little while and try again.",
    ErrorCode.PAYLOAD_TOO_LARGE: "That file is too large.",
    ErrorCode.RECEIPT_STORAGE_FULL: "Your receipt storage is full. Remove some receipts first.",
    ErrorCode.EXPORT_TOO_LARGE: (
        "There are too many transactions to export at once. Try a shorter date range."
    ),
    ErrorCode.UNSUPPORTED_FILE: "We can't read this type of file.",
    ErrorCode.IMPORT_PASSWORD_REQUIRED: "This PDF is password protected",
    ErrorCode.IMPORT_PASSWORD_WRONG: "This PDF is password protected",
    ErrorCode.IMPORT_NO_ROWS: "We couldn't find transactions in this file",
    ErrorCode.IMPORT_TOO_MANY_ROWS: "This statement has more than 5,000 rows",
    ErrorCode.IMPORT_IN_PROGRESS: "Another statement is still being read",
    ErrorCode.EXTERNAL_SERVICE: "Something went wrong. Please try again.",
    ErrorCode.INTERNAL: "Something went wrong. Please try again.",
}


class AppError(Exception):
    """Base for every error we raise on purpose. `message` is for logs, never for users."""

    status_code: ClassVar[int] = 500
    code: ErrorCode = ErrorCode.INTERNAL
    expose: ClassVar[bool] = False

    def __init__(
        self,
        message: str,
        *,
        code: ErrorCode | None = None,
        user_message: str | None = None,
        field_errors: Mapping[str, str] | None = None,
        meta: Mapping[str, object] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        if code is not None:
            self.code = code
        self.user_message = user_message or USER_MESSAGES[self.code]
        self.field_errors = dict(field_errors or {})
        self.meta = dict(meta or {})


class ValidationError(AppError):
    status_code = 422
    code = ErrorCode.VALIDATION_FAILED
    expose = True


class UnauthorizedError(AppError):
    status_code = 401
    code = ErrorCode.UNAUTHENTICATED
    expose = True


class ForbiddenError(AppError):
    status_code = 403
    code = ErrorCode.FORBIDDEN
    expose = True


class NotFoundError(AppError):
    status_code = 404
    code = ErrorCode.NOT_FOUND
    expose = True


class ConflictError(AppError):
    status_code = 409
    code = ErrorCode.CONFLICT
    expose = True


class LinkExpiredError(AppError):
    """An emailed link that is unknown, used or too old. Never says which."""

    status_code = 410
    code = ErrorCode.LINK_EXPIRED
    expose = True


class PayloadTooLargeError(AppError):
    status_code = 413
    code = ErrorCode.PAYLOAD_TOO_LARGE
    expose = True


class RateLimitError(AppError):
    status_code = 429
    code = ErrorCode.RATE_LIMITED
    expose = True

    def __init__(self, message: str, *, retry_after: int) -> None:
        super().__init__(message, meta={"retry_after": retry_after})
        self.retry_after = retry_after


class StatementImportError(AppError):
    """A problem with an uploaded file the user can fix. Always pass a specific `code`."""

    status_code = 422
    code = ErrorCode.IMPORT_NO_ROWS
    expose = True


class ExternalServiceError(AppError):
    status_code = 502
    code = ErrorCode.EXTERNAL_SERVICE


class ServiceUnavailableError(AppError):
    """Something this process needs is down. Hosts stop sending traffic on a 503."""

    status_code = 503
    code = ErrorCode.EXTERNAL_SERVICE
